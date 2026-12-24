"""内置轻量本地 HTTP 静态预览服务（仅监听 127.0.0.1 空闲端口，使用随机 token 防止路径遍历）。"""

from __future__ import annotations

import mimetypes
import secrets
import threading
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

STATIC_DIR = (Path(__file__).resolve().parent / "static").resolve()
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

_LOCK = threading.Lock()
_TOKEN_TO_PATH: dict[str, Path] = {}
_PATH_TO_TOKEN: dict[Path, str] = {}
_SERVER: ThreadingHTTPServer | None = None
_SERVER_THREAD: threading.Thread | None = None
_SERVER_PORT: int | None = None


def _resolve_static_file(filename: str) -> Path | None:
    """仅允许读取 STATIC_DIR 根目录下的静态文件，禁止路径遍历。"""
    if not filename or "/" in filename or "\\" in filename or filename in (".", ".."):
        return None
    candidate = (STATIC_DIR / filename).resolve()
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
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path

        # 1. GET /viewer -> 返回离线前端预览器 index.html
        if path in ("/viewer", "/"):
            index_path = _resolve_static_file("index.html")
            if not index_path:
                self._send_text(HTTPStatus.INTERNAL_SERVER_ERROR, "index.html 缺失")
                return
            self._send_bytes(
                HTTPStatus.OK,
                index_path.read_bytes(),
                "text/html; charset=utf-8",
                {"Cache-Control": "no-store"},
            )
            return

        # 2. GET /static/<filename> -> 返回打包的本地 JS/CSS/HTML 静态资源
        if path.startswith("/static/"):
            raw_name = urllib.parse.unquote(path[len("/static/") :])
            static_file = _resolve_static_file(raw_name)
            if not static_file:
                self._send_text(HTTPStatus.NOT_FOUND, "静态资源不存在")
                return
            self._send_bytes(
                HTTPStatus.OK,
                static_file.read_bytes(),
                _guess_mime(static_file),
                {"Cache-Control": "public, max-age=3600"},
            )
            return

        # 3. GET /api/docx/<token> -> 校验 token 后实时读取 .docx 二进制流
        if path.startswith("/api/docx/"):
            token = urllib.parse.unquote(path[len("/api/docx/") :]).strip()
            with _LOCK:
                docx_path = _TOKEN_TO_PATH.get(token)
            if not docx_path:
                self._send_text(HTTPStatus.NOT_FOUND, "无效或已过期的文档 token")
                return
            if not docx_path.is_file():
                self._send_text(HTTPStatus.NOT_FOUND, f"源文件已不存在: {docx_path.name}")
                return
            try:
                data = docx_path.read_bytes()
            except OSError as exc:
                self._send_text(HTTPStatus.INTERNAL_SERVER_ERROR, f"读取文件失败: {exc}")
                return

            encoded_name = urllib.parse.quote(docx_path.name)
            self._send_bytes(
                HTTPStatus.OK,
                data,
                DOCX_MIME,
                {
                    "Cache-Control": "no-store",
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
    """注册 .docx 文件到内存 token 表，确保本地预览服务已启动，并返回完整可点击 URL。"""
    resolved = docx_path.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"文件不存在: {resolved}")

    with _LOCK:
        port = _ensure_server_started()
        token = _PATH_TO_TOKEN.get(resolved)
        if token is None:
            token = secrets.token_urlsafe(8)
            _TOKEN_TO_PATH[token] = resolved
            _PATH_TO_TOKEN[resolved] = token

    encoded_name = urllib.parse.quote(resolved.name)
    return f"http://127.0.0.1:{port}/viewer?file={token}&name={encoded_name}"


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
