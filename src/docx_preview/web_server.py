"""Built-in lightweight localhost HTTP preview server (127.0.0.1 ephemeral port, fallback for mode='web')."""

from __future__ import annotations

import mimetypes
import threading
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from docx_preview.security import (
    MAX_DOCX_SIZE_BYTES,
    MAX_TOKENS,
    REGISTRY,
    ZIP_MAGIC,
    read_docx_bytes,
    validate_docx_file,
)

STATIC_DIR = (Path(__file__).resolve().parent / "static").resolve()
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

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

_SERVER_LOCK = threading.Lock()
_SERVER: ThreadingHTTPServer | None = None
_SERVER_THREAD: threading.Thread | None = None
_SERVER_PORT: int | None = None


def _resolve_static_file(filename: str) -> Path | None:
    """Only allow reading regular files directly inside STATIC_DIR."""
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
        # Silence access logs to keep MCP stdio clean
        return

    def _is_valid_host(self) -> bool:
        """Enforce Host header == 127.0.0.1:<port> or localhost:<port> against DNS rebinding."""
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

        # 1. GET /viewer -> Serve offline web viewer with strict CSP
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

        # 2. GET /static/<filename> -> Serve bundled JS/CSS assets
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

        # 3. GET /api/docx/<token> -> Resolve token, re-validate file, stream bytes
        if path.startswith("/api/docx/"):
            token = urllib.parse.unquote(path[len("/api/docx/") :]).strip()
            docx_path = REGISTRY.resolve(token)
            if not docx_path:
                self._send_text(HTTPStatus.NOT_FOUND, "Invalid or expired document token")
                return

            try:
                validated, data = read_docx_bytes(docx_path, max_size_bytes=MAX_DOCX_SIZE_BYTES)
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


def is_server_running() -> bool:
    with _SERVER_LOCK:
        return _SERVER is not None and _SERVER_PORT is not None


def serve_docx(docx_path: Path) -> str:
    """Validate and register .docx in shared LRU registry, start localhost HTTP server lazily, return short URL."""
    token, _ = REGISTRY.register(docx_path)
    with _SERVER_LOCK:
        port = _ensure_server_started()
    return f"http://127.0.0.1:{port}/viewer?file={token}"


def stop_server() -> None:
    """Shut down localhost HTTP server and clear token registry (for tests / explicit cleanup)."""
    global _SERVER, _SERVER_THREAD, _SERVER_PORT
    with _SERVER_LOCK:
        server = _SERVER
        _SERVER = None
        _SERVER_THREAD = None
        _SERVER_PORT = None
    REGISTRY.clear()
    if server is not None:
        server.shutdown()
        server.server_close()


__all__ = [
    "DOCX_MIME",
    "MAX_DOCX_SIZE_BYTES",
    "MAX_TOKENS",
    "REGISTRY",
    "STATIC_DIR",
    "VIEWER_CSP",
    "ZIP_MAGIC",
    "is_server_running",
    "serve_docx",
    "stop_server",
    "validate_docx_file",
]
