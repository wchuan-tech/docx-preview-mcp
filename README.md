# docx-preview-mcp

<p align="center">
  <strong>Preview <code>.docx</code> files directly in AI desktop apps via an offline high-fidelity paginated Web viewer (<code>docx-preview.js</code>), 1:1 Word-rendered PNG pages, a vertically stitched long image, or static HTML — via MCP Server &amp; Agent Skills.</strong>
  <br />
  让桌面端 AI 工具（Antigravity、Claude Desktop、Cursor 等）直接预览 <code>.docx</code>：支持内置离线 <code>docx-preview.js</code> 高保真分页网页预览（<code>mode="web"</code>）、1:1 逐页 PNG / 纵向拼接长图（<code>mode="png"</code>）与静态 HTML（<code>mode="html"</code>），MCP + Agent Skill 双模式开箱即用。
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Version-0.2.0-0EA5E9" alt="Version 0.2.0" />
  <img src="https://img.shields.io/badge/Python-%3E%3D3.10-3776AB?logo=python&logoColor=white" alt="Python >= 3.10" />
  <img src="https://img.shields.io/badge/MCP-Server-10B981" alt="MCP Server" />
  <img src="https://img.shields.io/badge/Agent-Skill-6366F1" alt="Agent Skill" />
  <img src="https://img.shields.io/badge/License-MIT-blue" alt="MIT License" />
</p>

<p align="center">
  <a href="#中文说明">中文说明</a> · <a href="#english">English</a>
</p>

---

## 为什么需要它？ / Why This Exists

在桌面端 AI 应用中让 Agent 生成或修改 Word（`.docx`）文档时，右侧预览区通常无法直接渲染 `.docx` 二进制文件，只能看到 **"Preview is not available"**，而直接点本地 `.html` 文件又常被编辑器当源码打开。

When an AI agent generates or edits a `.docx` document inside a desktop AI app, the built-in preview pane typically shows **"Preview is not available"**, and opening local `.html` files often displays raw source code instead of rendered pages.

### Before → After 效果对比

| 痛点 / Before (`Preview is not available`) | 逐页 1:1 PNG / After (`mode="png"`) | 纵向拼接长图 / Stitched (`stitch=True`) |
| :---: | :---: | :---: |
| <img src="docs/images/pain-point.png" alt="Preview is not available" width="280" /> | <img src="docs/images/demo-page-1.png" alt="1:1 Word rendered PNG page" width="260" /> | <img src="docs/images/demo-stitched.png" alt="Vertically stitched long PNG" width="165" /> |

---

<a id="中文说明"></a>
## 中文说明

### v0.2.0 新特性：`mode="web"` 离线高保真分页预览

- **零 Word 依赖、完全离线**：内置打包了 `jszip.min.js` 与 `docx-preview.min.js`，在浏览器端直接解析 `.docx` 原文件，Windows / macOS / Linux 均可秒开，无需外网 CDN，也无需安装 Microsoft Word。
- **内置浏览器直接渲染**：MCP Server 内置轻量单例 HTTP 服务（仅绑定 `127.0.0.1` 随机空闲端口），返回 `http://127.0.0.1:<port>/viewer?file=<token>&name=<文件名>`，在 Antigravity 等桌面端侧栏点击即由内置浏览器渲染，不再被当成源码打开。
- **安全 Token 隔离**：通过内存映射 `token -> Path`（`secrets.token_urlsafe(8)`）提供文件流，彻底隔离路径遍历风险；响应附带 `Cache-Control: no-store`，编辑文档后点击顶部**刷新**按钮即可实时加载最新内容。
- **接近原生 Word 的阅读体验**：支持纸张边框与阴影、分页间隔、页眉页脚、表格样式、文字自由复制与 `Ctrl+F` 搜索、以及顶部 `- / 100% / +` 缩放控制。

#### `web` 模式离线架构

```text
Agent 调用 preview_docx(path, mode="web")
   │
   ▼
web_server.py (仅监听 127.0.0.1:<空闲端口> 的守护线程)
   ├── GET /viewer?file=<token>   ──▶ 返回本地 static/index.html 预览器
   ├── GET /static/*.min.js       ──▶ 返回离线打包的 jszip + docx-preview
   └── GET /api/docx/<token>      ──▶ 校验 token，实时读取 .docx 二进制流
                                          │
                                          ▼
                            浏览器端 docx.renderAsync() 高保真分页渲染
```

### 三种预览模式对比

| 模式 | 默认 | 依赖本机 Word | 渲染引擎 | 适用场景 |
| :--- | :---: | :---: | :--- | :--- |
| **`web`** | ✅ | 不需要 | 本地 HTTP + 离线 `docx-preview.js` | 侧栏内置浏览器高保真分页阅读、复制文字、搜索与实时刷新 |
| **`png`** | — | 需要（Win/Mac） | `docx2pdf` + `PyMuPDF` (+ `Pillow`) | 1:1 打印级排版核对、指定页码导出、纵向拼接长图、图片框选批注 |
| **`html`** | — | 不需要 | `mammoth` | 导出轻量静态 HTML 文件用于外部浏览器查看（备用） |

### 前置条件

- Python >= 3.10 与 [`uv`](https://docs.astral.sh/uv/)
- 仅 `png` 模式需要本机安装 **Microsoft Word**（`web` 与 `html` 模式完全不需要 Word）

### 快速开始

```bash
git clone https://github.com/wchuan-tech/docx-preview-mcp.git
cd docx-preview-mcp
uv sync
```

验证安装：

```bash
uv run python -c "import docx_preview.server; print('OK')"
```

### MCP 客户端配置

将以下配置添加到客户端的 MCP 配置文件（例如 Antigravity 插件 `mcp_config.json`、Claude Desktop `claude_desktop_config.json` 或 Cursor MCP 设置），并将路径替换为你的实际绝对路径：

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

> Windows 路径示例：`"C:/develop/P/docx-preview-mcp"`（推荐使用正斜杠 `/` 避免 JSON 转义问题）。

### Agent Skill 接入

将仓库中的 `skills/docx-preview/` 复制到你的 Agent Skills 目录（或对应插件的 `skills/` 目录），并保持上方 `docx-preview` MCP Server 开启。此后只要在对话中生成、修改或提及 `.docx` 文档：
- 日常阅读 / 复制 / 分页预览：Agent 优先调用 `mode="web"` 并附上可点击的 `http://127.0.0.1:...` 链接；
- 核对打印级排版 / 框选批注：Agent 调用 `mode="png"`（可配合 `pages` 或 `stitch=True`）并附上 `.png` 文件链接。

### MCP 工具参考：`preview_docx`

| 参数 | 类型 | 默认值 | 说明 |
| :--- | :--- | :--- | :--- |
| `file_path` | `string` | 必填 | `.docx` 文件路径（绝对或相对路径） |
| `mode` | `"web" \| "png" \| "html"` | `"web"` | `web` 为离线分页网页预览；`png` 为 1:1 逐页/长图；`html` 为静态 HTML |
| `pages` | `list[int] \| null` | `null` | 仅 `png` 模式生效，指定页码（从 1 开始，如 `[1, 7]`）；不传则导出全部页 |
| `stitch` | `boolean` | `false` | 仅 `png` 模式生效，设为 `true` 时额外生成一张纵向拼接长图 |
| `dpi` | `integer` | `150` | 仅 `png` 模式生效，PNG 输出分辨率 |
| `out_dir` | `string \| null` | `null` | 仅 `png` / `html` 模式生效，默认输出在原文件同级 `.preview/` |

`web` 模式返回示例：

```json
{
  "ok": true,
  "mode": "web",
  "url": "http://127.0.0.1:54321/viewer?file=AbCd1234EfG&name=report.docx"
}
```

---

<a id="english"></a>
## English

### What's New in v0.2.0 (`mode="web"`)

- **Offline High-Fidelity Paginated Web Viewer (`mode="web"`, default)**: Bundled with `jszip.min.js` and `docx-preview.min.js` for 100% offline client-side `.docx` rendering—no external CDN and no Microsoft Word required.
- **Built-in Localhost Server**: Runs a lightweight singleton daemon server bound strictly to `127.0.0.1` on an ephemeral port (`port=0`), returning a clickable `http://127.0.0.1:<port>/viewer?file=<token>&name=<file>` URL that opens cleanly inside AI desktop sidebars instead of showing raw HTML source.
- **Token-Scoped Security**: Maps random tokens (`secrets.token_urlsafe(8)`) to registered `.docx` paths in memory to prevent arbitrary path traversal, serving fresh bytes with `Cache-Control: no-store`.
- **Full Reading Controls**: Paper frames & shadows, page breaks, headers & footers, tables, text selection/copy, search (`Ctrl+F`), zoom controls (`- / 100% / +`), and a one-click **Reload** button.

### All Three Modes

- **`mode="web"` (default)**: Offline paginated web preview via `docx-preview.js` (no Word needed).
- **`mode="png"`**: 1:1 Word-rendered PNG pages via `docx2pdf` + `PyMuPDF`, with optional `pages=[1, 7]` and vertical long-image stitching (`stitch=True`).
- **`mode="html"`**: Lightweight static HTML export via `mammoth`.

### Installation

```bash
git clone https://github.com/wchuan-tech/docx-preview-mcp.git
cd docx-preview-mcp
uv sync
uv run python -c "import docx_preview.server; print('OK')"
```

### Project Structure

```text
docx-preview-mcp/
├── pyproject.toml
├── LICENSE
├── README.md
├── .gitignore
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
            ├── jszip.min.js
            └── docx-preview.min.js
```

---

## Credits & License

- Client-side `.docx` rendering powered by [docx-preview](https://github.com/VolodymyrBaydalka/docxjs) (MIT) and [JSZip](https://stuk.github.io/jszip/) (MIT).
- Licensed under the [MIT License](LICENSE).
