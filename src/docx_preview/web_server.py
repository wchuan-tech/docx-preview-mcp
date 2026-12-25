"""Built-in lightweight localhost HTTP preview server (127.0.0.1 ephemeral port, token-scoped, hardened)."""

from __future__ import annotations

import mimetypes
import secrets
import stat
import threading
import urllib.parse
from collections import OrderedDict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

STATIC_DIR = (Path(__file__).resolve().parent / "static").resolve()
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
ZIP_MAGIC = b"PK\x03\x04"
MAX_DOCX_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB
MAX_TOKENS = 50

VIEWER_CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "font-src 'self' data:; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "frame-ancestors 'none'"
)

_LOCK = threading.Lock()
_TOKEN_TO_PATH: OrderedDict[str, Path] = OrderedDict()
_PATH_TO_TOKEN: dict[Path, str] = {}
_SERVER: ThreadingHTTPServer | None = None
_SERVER_THREAD: threading.Thread | None = None
_SERVER_PORT: int | None = None


def validate_docx_file(file_path: Path, max_size_bytes: int = MAX_DOCX_SIZE_BYTES) -> Path:
    """校验输入必须为非符号链接的常规 .docx 文件、体积不超过上限且以 ZIP 魔数开头。"""
    raw = Path(file_path)
    if raw.is_symlink():
        raise ValueError(f"拒绝访问符号链接文件: {raw}")

    try:
        lstat_res = raw.lstat()
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"文件不存在: {raw}") from exc

    if not stat.S_ISREG(lstat_res.st_mode):
        raise ValueError(f"目标不是常规文件: {raw}")

    resolved = raw.resolve()
    if resolved.is_symlink() or not resolved.is_file():
        raise ValueError(f"目标文件无效: {raw}")

    if resolved.suffix.lower() != ".docx":
        raise ValueError(f"仅支持 .docx 文件，当前后缀: {resolved.suffix or '(无)'}")

    file_size = lstat_res.st_size
    if file_size <= 0:
        raise ValueError(f"文件为空，不是有效的 .docx 文档: {resolved.name}")
    if file_size > max_size_bytes:
        limit_mb = max_size_bytes // (1024 * 1024)
        raise ValueError(f"文件体积超出上限（{limit_mb} MB）: {resolved.name}")

    with resolved.open("rb") as fp:
        magic = fp.read(4)
    if magic != ZIP_MAGIC:
        raise ValueError(f"文件头校验失败（非有效 ZIP/.docx 格式）: {resolved.name}")

    return resolved


def _resolve_static_file(filename: str) -> Path | None:
    """仅允许读取 STATIC_DIR 根目录下的常规静态文件，禁止路径遍历与符号链接。"""
    if not filename or "/" in filename or "\\" in filename or filename in (".", ".."):
        return None
    raw_candidate = STATIC_DIR / filename
    if raw_candidate.is_symlink():
        return None
    candidate = raw_candidate.resolve()
    if candidate.parent != STATIC_DIR or not candidate.is_file():
        return None
    return candidate


def _guess_mime(file_path: Path) -> str:
    suffix = file_path.suffix.lower()
    if suffix == ".js":
        return "application/javascript; charset=utf-8"
    if suffix == ".html":
        return "text/html; charset=utf-8"
    if suffix == ".css":
        return "text/css; charset=utf-8"
    guessed, _ = mimetypes.guess_type(str(file_path))
    return guessed or "application/octet-stream"


class _PreviewRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: object) -> None:
        # 静音访问日志，避免污染 MCP stdio/stderr
        return

    def _is_valid_host(self) -> bool:
        """校验 Host 请求头必须严格匹配 127.0.0.1:<port> 或 localhost:<port>，防范 DNS Rebinding。"""
        host = (self.headers.get("Host") or "").strip().lower()
        port = int(self.server.server_address[1])
        return host in (f"127.0.0.1:{port}", f"localhost:{port}")

    def _send_bytes(
        self,
        status: int,
        body: bytes,
        content_type: str,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _send_text(self, status: int, message: str) -> None:
        self._send_bytes(
            status,
            message.encode("utf-8"),
            "text/plain; charset=utf-8",
            {"Cache-Control": "no-store"},
        )

    def do_GET(self) -> None:
        if not self._is_valid_host():
            self._send_text(HTTPStatus.FORBIDDEN, "Forbidden: invalid Host header")
            return

        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path

        # 1. GET /viewer -> 返回离线前端预览器 index.html（附加严格 CSP）
        if path in ("/viewer", "/"):
            index_path = _resolve_static_file("index.html")
            if not index_path:
                self._send_text(HTTPStatus.INTERNAL_SERVER_ERROR, "index.html missing")
                return
            self._send_bytes(
                HTTPStatus.OK,
                index_path.read_bytes(),
                "text/html; charset=utf-8",
                {
                    "Cache-Control": "no-store",
                    "Content-Security-Policy": VIEWER_CSP,
                    "Referrer-Policy": "no-referrer",
                },
            )
            return

        # 2. GET /static/<filename> -> 返回打包的本地 JS/CSS 静态资源
        if path.startswith("/static/"):
            raw_name = urllib.parse.unquote(path[len("/static/") :])
            static_file = _resolve_static_file(raw_name)
            if not static_file:
                self._send_text(HTTPStatus.NOT_FOUND, "Static asset not found")
                return
            self._send_bytes(
                HTTPStatus.OK,
                static_file.read_bytes(),
                _guess_mime(static_file),
                {"Cache-Control": "public, max-age=3600"},
            )
            return

        # 3. GET /api/docx/<token> -> 校验 token 并复检文件合法性后返回二进制流
        if path.startswith("/api/docx/"):
            token = urllib.parse.unquote(path[len("/api/docx/") :]).strip()
            with _LOCK:
                docx_path = _TOKEN_TO_PATH.get(token)
                if docx_path is not None:
                    _TOKEN_TO_PATH.move_to_end(token)
            if not docx_path:
                self._send_text(HTTPStatus.NOT_FOUND, "Invalid or expired document token")
                return

            try:
                validated = validate_docx_file(docx_path)
                with validated.open("rb") as fp:
                    data = fp.read(MAX_DOCX_SIZE_BYTES + 1)
                if len(data) > MAX_DOCX_SIZE_BYTES:
                    self._send_text(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "File exceeds size limit")
                    return
                if not data.startswith(ZIP_MAGIC):
                    self._send_text(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Invalid .docx file header")
                    return
            except FileNotFoundError:
                self._send_text(HTTPStatus.NOT_FOUND, "Source file no longer exists")
                return
            except ValueError as exc:
                self._send_text(HTTPStatus.BAD_REQUEST, str(exc))
                return
            except OSError as exc:
                self._send_text(HTTPStatus.INTERNAL_SERVER_ERROR, f"Failed to read file: {exc}")
                return

            encoded_name = urllib.parse.quote(validated.name)
            self._send_bytes(
                HTTPStatus.OK,
                data,
                DOCX_MIME,
                {
                    "Cache-Control": "no-store",
                    "X-Docx-Name": encoded_name,
                    "Content-Disposition": f"inline; filename=\"preview.docx\"; filename*=UTF-8''{encoded_name}",
                },
            )
            return

        self._send_text(HTTPStatus.NOT_FOUND, "Not Found")


def _ensure_server_started() -> int:
    global _SERVER, _SERVER_THREAD, _SERVER_PORT
    if _SERVER is not None and _SERVER_PORT is not None:
        return _SERVER_PORT

    server = ThreadingHTTPServer(("127.0.0.1", 0), _PreviewRequestHandler)
    server.daemon_threads = True
    port = int(server.server_address[1])

    thread = threading.Thread(
        target=server.serve_forever,
        name="docx-preview-web-server",
        daemon=True,
    )
    thread.start()

    _SERVER = server
    _SERVER_THREAD = thread
    _SERVER_PORT = port
    return port


def serve_docx(docx_path: Path) -> str:
    """校验并注册 .docx 文件到 LRU token 表（最多 50 条），返回本地短链接。"""
    resolved = validate_docx_file(docx_path)

    with _LOCK:
        port = _ensure_server_started()
        token = _PATH_TO_TOKEN.get(resolved)
        if token is not None and token in _TOKEN_TO_PATH:
            _TOKEN_TO_PATH.move_to_end(token)
        else:
            token = secrets.token_urlsafe(16)
            _TOKEN_TO_PATH[token] = resolved
            _PATH_TO_TOKEN[resolved] = token
            while len(_TOKEN_TO_PATH) > MAX_TOKENS:
                evicted_token, evicted_path = _TOKEN_TO_PATH.popitem(last=False)
                if _PATH_TO_TOKEN.get(evicted_path) == evicted_token:
                    _PATH_TO_TOKEN.pop(evicted_path, None)

    return f"http://127.0.0.1:{port}/viewer?file={token}"


def stop_server() -> None:
    """关闭本地预览服务（供测试或显式清理使用）。"""
    global _SERVER, _SERVER_THREAD, _SERVER_PORT
    with _LOCK:
        server = _SERVER
        _SERVER = None
        _SERVER_THREAD = None
        _SERVER_PORT = None
        _TOKEN_TO_PATH.clear()
        _PATH_TO_TOKEN.clear()
    if server is not None:
        server.shutdown()
        server.server_close()
