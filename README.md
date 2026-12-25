# docx-preview-mcp

<p align="center">
  <strong>English</strong> | <a href="README_zh.md">简体中文</a>
</p>

<p align="center">
  <strong>Preview <code>.docx</code> files directly in AI desktop apps via an offline high-fidelity paginated Web viewer (<code>docx-preview.js</code>), 1:1 Word-rendered PNG pages, a vertically stitched long image, or static HTML — via MCP Server &amp; Agent Skills.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Version-0.2.1-0EA5E9" alt="Version 0.2.1" />
  <img src="https://img.shields.io/badge/Python-%3E%3D3.10-3776AB?logo=python&logoColor=white" alt="Python >= 3.10" />
  <img src="https://img.shields.io/badge/MCP-Server-10B981" alt="MCP Server" />
  <img src="https://img.shields.io/badge/Agent-Skill-6366F1" alt="Agent Skill" />
  <img src="https://img.shields.io/badge/License-MIT-blue" alt="MIT License" />
</p>

---

## Why This Exists

When an AI agent generates or edits a Word (`.docx`) document inside a desktop AI app (Antigravity, Claude Desktop, Cursor, etc.), the built-in preview pane typically shows **"Preview is not available"**, and clicking a local `.html` file often opens raw HTML source code instead of rendered pages.

### Before → After

| Before (`Preview is not available`) | 1:1 PNG Page (`mode="png"`) | Vertically Stitched (`stitch=True`) |
| :---: | :---: | :---: |
| <img src="docs/images/pain-point.png" alt="Preview is not available" width="280" /> | <img src="docs/images/demo-page-1.png" alt="1:1 Word rendered PNG page" width="260" /> | <img src="docs/images/demo-stitched.png" alt="Vertically stitched long PNG" width="165" /> |

---

## What's New in v0.2.0 (`mode="web"`)

- **100% Offline, Zero Word Dependency**: Bundled with `jszip.min.js` and `docx-preview.min.js` for instant client-side `.docx` rendering on Windows, macOS, and Linux—no external CDN and no Microsoft Word installation required.
- **Built-in Localhost Server & Clean Short URLs**: Starts a lightweight singleton daemon server bound strictly to `127.0.0.1` on an ephemeral port (`port=0`), returning a concise URL (`http://127.0.0.1:<port>/viewer?file=<token>`) with no noisy URL-encoded query strings.
- **Unicode Filename via `X-Docx-Name` Header**: Sends the percent-encoded original filename in the `X-Docx-Name` response header on `GET /api/docx/<token>`, decoded cleanly in the viewer to display Chinese/Unicode filenames in the toolbar and browser tab title.
- **Auto Fit-Width & Reading Controls**: Automatically fits page width to narrow sidebars via `ResizeObserver`, with **Fit Width**, zoom controls (`− / 100% / +`, `Ctrl + / - / 0`), **Refresh** (`Cache-Control: no-store`), page count badge, paper shadows, headers/footers, text selection/copy, and `Ctrl+F` search.
- **Token-Scoped Security & Strict CSP**: Maps 128-bit random tokens (`secrets.token_urlsafe(16)`, LRU capped at 50) to validated `.docx` regular files (<= 50 MB, ZIP magic bytes, no symlinks), enforces strict `Host` header checks (`127.0.0.1`/`localhost`) and strict Content-Security-Policy on `/viewer` with `Cache-Control: no-store`.

### Offline `web` Mode Architecture

```text
Agent calls preview_docx(path, mode="web")
   │
   ▼
web_server.py (daemon thread bound to 127.0.0.1:<ephemeral-port>)
   ├── GET /viewer?file=<token>   ──▶ Serves bundled static/index.html
   ├── GET /static/*.min.js       ──▶ Serves bundled jszip + docx-preview
   └── GET /api/docx/<token>      ──▶ Validates token, streams .docx + X-Docx-Name header
                                          │
                                          ▼
                            Browser docx.renderAsync() paginated rendering + Fit Width
```

---

## Preview Modes Comparison

| Mode | Default | Requires Word | Engine | Best For |
| :--- | :---: | :---: | :--- | :--- |
| **`web`** | ✅ | No | Local HTTP + bundled `docx-preview.js` | Instant sidebar paginated reading, text copy, search, Fit Width & live Refresh |
| **`png`** | — | Yes (Win/Mac) | `docx2pdf` + `PyMuPDF` (+ `Pillow`) | Pixel-exact 1:1 print layout checks, selective page export, stitched overview & image annotation |
| **`html`** | — | No | `mammoth` | Exporting lightweight standalone static HTML (fallback) |

---

## Prerequisites

- Python >= 3.10 and [`uv`](https://docs.astral.sh/uv/)
- **Microsoft Word** is only required for `mode="png"` (`web` and `html` modes have zero Word dependency)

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

---

## MCP Client Configuration

Add the following to your MCP client configuration (e.g., Antigravity plugin `mcp_config.json`, Claude Desktop `claude_desktop_config.json`, or Cursor MCP settings), replacing the directory path with your local clone path:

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

> Windows example: `"C:/develop/P/docx-preview-mcp"` (forward slashes recommended to avoid JSON escaping issues).

## Agent Skill Integration

Copy `skills/docx-preview/` into your Agent Skills directory (or plugin `skills/` folder) alongside the MCP server above. Whenever an agent creates or edits a `.docx` document, it automatically calls `preview_docx(mode="web")` and returns a clean clickable Markdown link.

---

## MCP Tool Reference: `preview_docx`

| Parameter | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `file_path` | `string` | Required | Absolute or relative path to the `.docx` file |
| `mode` | `"web" \| "png" \| "html"` | `"web"` | `web` for offline paginated viewer; `png` for 1:1 page/stitched images; `html` for static HTML |
| `pages` | `list[int] \| null` | `null` | `png` mode only: 1-based page numbers (e.g., `[1, 7]`); omit for all pages |
| `stitch` | `boolean` | `false` | `png` mode only: also output a vertically stitched long PNG |
| `dpi` | `integer` | `150` | `png` mode only: output DPI |
| `out_dir` | `string \| null` | `null` | `png` / `html` mode only: output directory (defaults to `.preview/` next to the source file) |

Example `web` mode response:

```json
{
  "ok": true,
  "mode": "web",
  "url": "http://127.0.0.1:59586/viewer?file=o7cKSf5zz3w"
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
└── src/
    └── docx_preview/
        ├── __init__.py
        ├── converter.py
        ├── server.py
        ├── web_server.py
        └── static/
            ├── index.html
            ├── viewer.js
            ├── jszip.min.js
            └── docx-preview.min.js
```

---

## Credits & License

- Client-side `.docx` rendering powered by [docx-preview](https://github.com/VolodymyrBaydalka/docxjs) (MIT) and [JSZip](https://stuk.github.io/jszip/) (MIT).
- Licensed under the [MIT License](LICENSE).
