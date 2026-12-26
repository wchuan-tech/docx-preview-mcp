"""MCP server for docx-preview-mcp (SEP-1865 MCP App + aux_pane, web fallback, 1:1 PNG & HTML)."""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from mcp import types

try:
    from mcp.server.mcpserver import MCPServer
except ImportError:
    from mcp.server.fastmcp import FastMCP as MCPServer

from docx_preview.converter import to_html, to_png_pages
from docx_preview.security import (
    MAX_DOCX_SIZE_BYTES,
    REGISTRY,
    read_docx_bytes,
    validate_docx_file,
)
from docx_preview.web_server import serve_docx

APP_RESOURCE_URI = "ui://docx-preview/viewer.html"
APP_VIEWER_HTML_PATH = (Path(__file__).resolve().parent / "static" / "app_viewer.html").resolve()
DEFAULT_CHUNK_BYTES = 3 * 1024 * 1024  # 3 MiB raw (~4 MiB base64 per chunk)
MAX_CHUNK_BYTES = 6 * 1024 * 1024

PREVIEW_TOOL_META: dict[str, Any] = {
    "ui": {"resourceUri": APP_RESOURCE_URI},
    "com.google.antigravity/ui": {
        "entrypoints": [
            {"type": "aux_pane", "title": "Docx Preview"},
        ]
    },
}

FILE_VIEWER_META: dict[str, Any] = {
    "ui": {
        "resourceUri": APP_RESOURCE_URI,
        "visibility": ["app"],
    },
    "com.google.antigravity/ui": {
        "entrypoints": [
            {
                "type": "file",
                "title": "Docx Preview",
                "extensions": [".docx"],
            }
        ]
    },
}

APP_ONLY_META: dict[str, Any] = {
    "ui": {"visibility": ["app"]},
}

mcp = MCPServer("docx-preview")


def _tool_result(payload: dict[str, Any], *, is_error: bool = False) -> types.CallToolResult:
    """Return both human/model-readable text content and structuredContent for MCP Apps."""
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=json.dumps(payload, ensure_ascii=False))],
        structured_content=payload,
        is_error=is_error,
    )


@mcp.resource(
    APP_RESOURCE_URI,
    name="Docx Preview App",
    description="Offline self-contained MCP App for high-fidelity paginated .docx preview.",
    mime_type="text/html;profile=mcp-app",
    meta={"ui": {"prefersBorder": False}},
)
def get_app_viewer_html() -> str:
    """Serve the bundled single-file offline MCP App HTML document."""
    if not APP_VIEWER_HTML_PATH.is_file():
        raise FileNotFoundError(f"Bundled MCP App UI missing: {APP_VIEWER_HTML_PATH}")
    return APP_VIEWER_HTML_PATH.read_text(encoding="utf-8")


@mcp.tool(
    name="preview_docx",
    title="Docx Preview",
    meta=PREVIEW_TOOL_META,
    structured_output=False,
)
def preview_docx(
    file_path: str | None = None,
    mode: str = "app",
    pages: list[int] | None = None,
    stitch: bool = False,
    dpi: int = 150,
    out_dir: str | None = None,
) -> types.CallToolResult:
    """Preview a .docx file natively in the Antigravity side pane (MCP App), via localhost web viewer, 1:1 PNG pages, or static HTML.

    Args:
        file_path: Absolute or relative path to the .docx file. Optional when launched from the side pane '+' button.
        mode: Preview mode:
            - "app" (default, recommended in Antigravity): Opens/updates the native side-pane MCP App tab directly
              with zero localhost HTTP port listening, automatic Fit Width, theme sync, refresh, Open in Word,
              and Reveal in Folder.
            - "web": Starts a hardened 127.0.0.1 HTTP preview server and returns a clean short URL (fallback for
              clients without MCP Apps support such as Cursor or Claude Desktop).
            - "png": Uses local Microsoft Word + PyMuPDF to render 1:1 print-accurate PNG pages (supports
              selective `pages` and vertical `stitch=True`).
            - "html": Exports a lightweight standalone static HTML file via mammoth (fallback).
        pages: png mode only — 1-based page numbers (e.g. [1, 7]); omit for all pages.
        stitch: png mode only — also generate a vertically stitched long PNG.
        dpi: png mode only — output resolution (default 150).
        out_dir: png / html mode only — output directory (defaults to .preview/ next to the source file).
    """
    if mode not in ("app", "web", "png", "html"):
        return _tool_result(
            {
                "ok": False,
                "error": f"Unsupported preview mode: {mode} (expected 'app', 'web', 'png', or 'html')",
            },
            is_error=True,
        )

    # Support empty invocation `{}` from side pane '+' entrypoint
    if not file_path or not file_path.strip():
        if mode == "app":
            return _tool_result(
                {
                    "ok": True,
                    "mode": "app",
                    "empty": True,
                    "recent": REGISTRY.list_recent(),
                }
            )
        return _tool_result(
            {"ok": False, "error": "file_path is required for mode=" + mode},
            is_error=True,
        )

    try:
        docx_path = validate_docx_file(Path(file_path))

        if mode == "app":
            token, resolved = REGISTRY.register(docx_path)
            size_bytes = resolved.stat().st_size
            return _tool_result(
                {
                    "ok": True,
                    "mode": "app",
                    "token": token,
                    "filename": resolved.name,
                    "path": str(resolved),
                    "size_bytes": size_bytes,
                }
            )

        if mode == "web":
            url = serve_docx(docx_path)
            return _tool_result(
                {
                    "ok": True,
                    "mode": "web",
                    "url": url,
                    "filename": docx_path.name,
                    "path": str(docx_path),
                }
            )

        target_dir = Path(out_dir).resolve() if out_dir else docx_path.parent / ".preview"
        target_dir.mkdir(parents=True, exist_ok=True)

        if mode == "html":
            out = to_html(docx_path, target_dir)
            return _tool_result({"ok": True, "mode": "html", "files": [str(out)]})

        outputs = to_png_pages(docx_path, target_dir, pages=pages, dpi=dpi, stitch=stitch)
        return _tool_result(
            {
                "ok": True,
                "mode": "png",
                "stitched": stitch and len(outputs) > 1,
                "files": [str(p) for p in outputs],
            }
        )
    except Exception as exc:
        return _tool_result({"ok": False, "error": str(exc)}, is_error=True)


@mcp.tool(
    name="view_docx_file",
    title="Docx Preview",
    meta=FILE_VIEWER_META,
    structured_output=False,
)
def view_docx_file(file: dict[str, Any] | None = None) -> types.CallToolResult:
    """Custom file viewer entrypoint: opens clicked .docx files directly via host antigravity-file:// resource."""
    if not file or not isinstance(file, dict):
        return _tool_result({"ok": True, "mode": "file", "empty": True})

    resource_uri = str(file.get("resourceUri") or "").strip()
    name = str(file.get("name") or "document.docx").strip() or "document.docx"

    if not resource_uri.startswith("antigravity-file://"):
        return _tool_result(
            {"ok": False, "error": "Invalid file resource URI (expected antigravity-file://)"},
            is_error=True,
        )

    return _tool_result(
        {
            "ok": True,
            "mode": "file",
            "file": {
                "name": name,
                "resourceUri": resource_uri,
            },
        }
    )


@mcp.tool(
    name="app_fetch_docx",
    meta=APP_ONLY_META,
    structured_output=False,
)
def app_fetch_docx(
    token: str,
    offset: int = 0,
    max_bytes: int = DEFAULT_CHUNK_BYTES,
) -> types.CallToolResult:
    """App-only tool: read a validated registered .docx file in base64 chunks by token."""
    docx_path = REGISTRY.resolve(token)
    if docx_path is None:
        return _tool_result({"ok": False, "error": "Invalid or expired document token"}, is_error=True)

    if offset < 0:
        return _tool_result({"ok": False, "error": "Invalid chunk offset"}, is_error=True)

    chunk_limit = max(64 * 1024, min(int(max_bytes), MAX_CHUNK_BYTES))

    try:
        validated, data = read_docx_bytes(docx_path, max_size_bytes=MAX_DOCX_SIZE_BYTES)
    except Exception as exc:
        return _tool_result({"ok": False, "error": str(exc)}, is_error=True)

    total = len(data)
    if offset > total:
        offset = total
    end = min(offset + chunk_limit, total)
    chunk = data[offset:end]
    encoded = base64.b64encode(chunk).decode("ascii")

    return _tool_result(
        {
            "ok": True,
            "token": token,
            "filename": validated.name,
            "path": str(validated),
            "size_bytes": total,
            "offset": offset,
            "next_offset": end,
            "has_more": end < total,
            "data_base64": encoded,
        }
    )


@mcp.tool(
    name="app_open_external",
    meta=APP_ONLY_META,
    structured_output=False,
)
def app_open_external(token: str) -> types.CallToolResult:
    """App-only tool: open a validated registered .docx with the OS default application (Word/WPS)."""
    docx_path = REGISTRY.resolve(token)
    if docx_path is None:
        return _tool_result({"ok": False, "error": "Invalid or expired document token"}, is_error=True)

    try:
        validated = validate_docx_file(docx_path)
        if sys.platform == "win32":
            os.startfile(str(validated))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(validated)], shell=False)
        else:
            subprocess.Popen(["xdg-open", str(validated)], shell=False)
    except Exception as exc:
        return _tool_result({"ok": False, "error": f"Failed to open document: {exc}"}, is_error=True)

    return _tool_result({"ok": True, "filename": validated.name})


@mcp.tool(
    name="app_reveal_in_folder",
    meta=APP_ONLY_META,
    structured_output=False,
)
def app_reveal_in_folder(token: str) -> types.CallToolResult:
    """App-only tool: reveal and select a validated registered .docx in the OS file manager."""
    docx_path = REGISTRY.resolve(token)
    if docx_path is None:
        return _tool_result({"ok": False, "error": "Invalid or expired document token"}, is_error=True)

    try:
        validated = validate_docx_file(docx_path)
        if sys.platform == "win32":
            subprocess.Popen(["explorer.exe", f"/select,{str(validated)}"], shell=False)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(validated)], shell=False)
        else:
            subprocess.Popen(["xdg-open", str(validated.parent)], shell=False)
    except Exception as exc:
        return _tool_result({"ok": False, "error": f"Failed to reveal document: {exc}"}, is_error=True)

    return _tool_result({"ok": True, "filename": validated.name})


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
