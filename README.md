# docx-preview-mcp

<p align="center">
  <strong>English</strong> | <a href="README_zh.md">简体中文</a>
</p>

<p align="center">
  <strong>Preview <code>.docx</code> files natively inside AI desktop side panes via MCP Apps (<code>SEP-1865</code> + Antigravity <code>aux_pane</code>) with zero localhost HTTP ports — plus offline Web viewer, 1:1 Word-rendered PNG pages, vertically stitched long image, and static HTML.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Version-0.3.0-0EA5E9" alt="Version 0.3.0" />
  <img src="https://img.shields.io/badge/Python-%3E%3D3.10-3776AB?logo=python&logoColor=white" alt="Python >= 3.10" />
  <img src="https://img.shields.io/badge/MCP-App%20%28SEP--1865%29-10B981" alt="MCP App SEP-1865" />
  <img src="https://img.shields.io/badge/Agent-Skill-6366F1" alt="Agent Skill" />
  <img src="https://img.shields.io/badge/License-MIT-blue" alt="MIT License" />
</p>

---

## Why This Exists

When an AI agent generates or edits a Word (`.docx`) document inside a desktop AI app (Antigravity, Claude Desktop, Cursor, etc.), the built-in preview pane typically shows **"Preview is not available"**, and opening local `.html` files often displays raw HTML source instead of rendered pages.

### Before → After

| Before (`Preview is not available`) | 1:1 PNG Page (`mode="png"`) | Vertically Stitched (`stitch=True`) |
| :---: | :---: | :---: |
| <img src="docs/images/pain-point.png" alt="Preview is not available" width="280" /> | <img src="docs/images/demo-page-1.png" alt="1:1 Word rendered PNG page" width="260" /> | <img src="docs/images/demo-stitched.png" alt="Vertically stitched long PNG" width="165" /> |

---

## Install in Antigravity (1-Minute Verification)

Requires Python >= 3.10 and [`uv`](https://docs.astral.sh/uv/) (zero Node.js runtime dependency; Microsoft Word is only needed for optional `mode="png"`).

```bash
# Install directly from GitHub via Antigravity CLI
agy plugin install https://github.com/wchuan-tech/docx-preview-mcp

# (Optional) Verify plugin manifest & components strictly
agy plugin validate --strict https://github.com/wchuan-tech/docx-preview-mcp
```

**Verify in 60 seconds**:
1. Click any `.docx` file in your workspace — it opens natively in the side pane via the custom file viewer (`type: "file"`, zero local HTTP ports).
2. Or ask the agent: *"Create a sample .docx report and preview it"* — `preview_docx(mode="app")` automatically opens/refreshes the **Docx Preview** side-pane tab with Fit Width, zoom, Refresh, Open in Word, and Reveal in Folder.

## Security & Privacy

- **100% Local & Offline**: All `.docx` parsing and rendering run locally inside Antigravity's sandboxed iframe (`default-src 'none'`). Zero external CDN requests, zero telemetry, and zero document uploads.
- **Strict File Validation**: Every file access validates regular-file status (rejects symlinks), `.docx` extension, ZIP archive magic header (`PK\x03\x04`), and a 50 MB upper bound, with TOCTOU re-validation on every read.
- **Token-Scoped OS Actions**: App-only tools (`app_fetch_docx`, `app_open_external`, `app_reveal_in_folder`) accept only 128-bit random LRU tokens (`secrets.token_urlsafe(16)`, max 50 entries)—never arbitrary file paths and never `shell=True`.
- **Zero `innerHTML` XSS Surface**: All dynamic filenames, paths, page counts, and error states render strictly via `textContent` and `replaceChildren()`.

---

## What's New in v0.3.0: Native MCP App (`aux_pane` + Custom File Viewer)

- **Click-to-Open `.docx` Custom File Viewer (`type: "file"`)**: Registers a dedicated `view_docx_file` entrypoint for `.docx` extensions so clicking any `.docx` file directly in Antigravity renders it natively in a side-pane tab via the host's opaque `antigravity-file://` resource (`resources/read`), with zero local HTTP ports and zero filesystem path exposure.
- **Zero Localhost HTTP Ports (`mode="app"`, default)**: Serves a single bundled offline HTML resource (`ui://docx-preview/viewer.html`, ~700 KB) over MCP (`text/html;profile=mcp-app`). Calling `preview_docx(mode="app")` never opens any TCP port or background HTTP thread.
- **Native Side-Pane Tab (`aux_pane`)**: In Antigravity, calling `preview_docx` automatically opens or refreshes a dedicated **Docx Preview** tab right inside the side pane—and you can also open it directly from the side pane **`+`** menu (showing recently previewed documents).
- **Host Theme Sync & Polished Toolbar**: Syncs automatically with Antigravity light/dark theme variables (`applyHostStyleVariables`), featuring middle-truncated clickable file path (`~\...\parent\file.docx` with hover tooltip & click-to-copy `Copied` toast), top-center scaled **Fit Width** (`transform-origin: top center`, `ResizeObserver`), zoom controls (`− / 100% / +`, `Ctrl +/-/0`), **Refresh**, **Open in Word**, and **Reveal in Folder** (automatically hidden in opaque `file` mode).
- **Trajectory-Safe Chunked Transfer**: `preview_docx` returns only lightweight metadata (`token`, `filename`, `path`, `size_bytes`), staying well under the 1 MiB trajectory cap; the isolated app iframe fetches the `.docx` payload on demand via a hidden app-only tool (`app_fetch_docx`, `visibility: ["app"]`) supporting files up to 50 MB (while `type: "file"` direct clicks smoothly handle files up to Antigravity's 10 MiB host resource limit).
- **Hardened Security Boundary**:
  - Shared `validate_docx_file()` enforces `.docx` suffix, ZIP magic header (`b"PK\x03\x04"`), regular files only (rejects symlinks), `<= 50 MB` limit, and TOCTOU re-validation on every read.
  - 128-bit random tokens (`secrets.token_urlsafe(16)`) stored in a thread-safe LRU registry (max 50 entries).
  - App-only tools (`app_fetch_docx`, `app_open_external`, `app_reveal_in_folder`) accept **only registered tokens**—never arbitrary paths and never `shell=True`.
  - Runs inside Antigravity's isolated iframe with default `default-src 'none'` sandbox and zero `innerHTML` usage in app code.

### Native MCP App Architecture (`aux_pane` & `type: "file"`)

```text
1) Chat Auto-Preview (aux_pane)                2) Click Any .docx File (type: "file")
Agent calls preview_docx(path, mode="app")     User clicks *.docx -> view_docx_file({file})
   │                                              │
   ├──▶ Validates .docx + 128-bit LRU token       └──▶ Host provides opaque antigravity-file:// URI
   └──▶ Returns lightweight structuredContent             │
          │                                               │
          ▼                                               ▼
Antigravity Side Pane renders ui://docx-preview/viewer.html (sandboxed iframe, zero HTTP port)
   ├── aux_pane: app_fetch_docx(token) / app_open_external / app_reveal_in_folder
   └── file:     host resources/read(antigravity-file://...) + Refresh
```

---

## Preview Modes Comparison

| Mode | Default | Local HTTP Port | Requires Word | Engine | Best For |
| :--- | :---: | :---: | :---: | :--- | :--- |
| **`app`** | ✅ | **No** | No | MCP App (`ui://` + `docx-preview.js`) | Native Antigravity side-pane tab with theme sync, Fit Width, Refresh, Open in Word & Reveal in Folder |
| **`web`** | — | `127.0.0.1` | No | Hardened `ThreadingHTTPServer` + CSP + `docx-preview.js` | Fallback browser preview for clients without MCP Apps support (Cursor, Claude Desktop, etc.) |
| **`png`** | — | No | Yes (Win/Mac) | `docx2pdf` + `PyMuPDF` (+ `Pillow`) | Pixel-exact 1:1 print layout verification, selective page export & stitched long image |
| **`html`** | — | No | No | `mammoth` | Exporting lightweight standalone static HTML (fallback) |

---

## Prerequisites

- Python >= 3.10 and [`uv`](https://docs.astral.sh/uv/) (no Node.js needed at runtime; `app_viewer.html` is pre-bundled)
- **Microsoft Word** is only required for `mode="png"` (`app`, `web`, and `html` modes need zero Word installation)

## Quick Start

```bash
git clone https://github.com/wchuan-tech/docx-preview-mcp.git
cd docx-preview-mcp
uv sync
```

Verify installation:

```bash
uv run python -c "import docx_preview.server; print('OK')"
```

*(Optional, frontend development only)* Rebuild `src/docx_preview/static/app_viewer.html`:

```bash
cd ui-src && npm install && npm run build
```

---

## MCP Client / Plugin Configuration

### Antigravity Plugin (Recommended)

This repository ships a standard `plugin.json`, `mcp_config.json` (using `${PLUGIN_ROOT}`), `assets/logo.svg`, and `skills/docx-preview/SKILL.md`:

```bash
agy plugin install https://github.com/wchuan-tech/docx-preview-mcp
agy plugin validate --strict .
```

### Generic MCP Client (`mcp_config.json`)

```json
{
  "mcpServers": {
    "docx-preview": {
      "command": "uv",
      "args": [
        "--directory",
        "/path/to/docx-preview-mcp",
        "run",
        "docx-preview-mcp"
      ]
    }
  }
}
```

---

## MCP Tool Reference: `preview_docx`

| Parameter | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `file_path` | `string \| null` | `null` | Path to `.docx` file (optional when launched from side-pane `+` button) |
| `mode` | `"app" \| "web" \| "png" \| "html"` | `"app"` | `app` for native MCP App side pane; `web` for localhost short-URL fallback; `png` for 1:1 images; `html` for static HTML |
| `pages` | `list[int] \| null` | `null` | `png` mode only: 1-based page numbers (e.g., `[1, 7]`) |
| `stitch` | `boolean` | `false` | `png` mode only: also output a vertically stitched long PNG |
| `dpi` | `integer` | `150` | `png` mode only: output DPI |
| `out_dir` | `string \| null` | `null` | `png` / `html` mode only: output directory (defaults to `.preview/` next to source file) |

Example `app` mode response:

```json
{
  "ok": true,
  "mode": "app",
  "token": "fpOZPtshJy5eBn2ILTZ7ww",
  "filename": "report.docx",
  "path": "/path/to/report.docx",
  "size_bytes": 42180
}
```

---

## Project Structure

```text
docx-preview-mcp/
├── plugin.json
├── mcp_config.json
├── pyproject.toml
├── LICENSE
├── README.md
├── README_zh.md
├── .gitignore
├── assets/
│   └── logo.svg
├── docs/
│   └── images/
│       ├── pain-point.png
│       ├── demo-page-1.png
│       └── demo-stitched.png
├── skills/
│   └── docx-preview/
│       └── SKILL.md
├── ui-src/                     # Dev-only frontend source for app_viewer.html
│   ├── package.json
│   ├── build.mjs
│   └── src/
│       ├── template.html
│       └── app.js
└── src/
    └── docx_preview/
        ├── __init__.py
        ├── security.py         # Shared .docx validation + 128-bit LRU token registry
        ├── converter.py
        ├── server.py           # MCP tools + ui://docx-preview/viewer.html resource
        ├── web_server.py       # Hardened localhost HTTP fallback (mode="web")
        └── static/
            ├── app_viewer.html # Pre-bundled offline single-file MCP App
            ├── index.html
            ├── viewer.js
            ├── jszip.min.js
            └── docx-preview.min.js
```

---

## Credits & License

- Client-side `.docx` rendering powered by [docx-preview](https://github.com/VolodymyrBaydalka/docxjs) (MIT), [JSZip](https://stuk.github.io/jszip/) (MIT), and [@modelcontextprotocol/ext-apps](https://github.com/modelcontextprotocol/ext-apps).
- Licensed under the [MIT License](LICENSE).
