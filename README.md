# docx-preview-mcp

<p align="center">
  <strong>Preview <code>.docx</code> files directly in AI desktop apps as 1:1 Word-rendered PNG pages, a vertically stitched long image, or HTML — via MCP Server &amp; Agent Skills.</strong>
  <br />
  让桌面端 AI 工具（Antigravity、Claude Desktop、Cursor 等）在右侧预览面板直接查看 <code>.docx</code> 1:1 排版效果（逐页 PNG / 纵向拼接长图 / HTML），支持 MCP + Agent Skill 双模式。
</p>

<p align="center">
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

在桌面端 AI 应用中让 Agent 生成或修改 Word（`.docx`）文档时，右侧预览区通常无法直接渲染 `.docx` 二进制文件，只能看到 **"Preview is not available"**，每次核对排版都得切出客户端手动打开 Word。

When an AI agent generates or edits a `.docx` document inside a desktop AI app, the built-in preview pane typically displays **"Preview is not available"**—forcing you to leave the app and open Microsoft Word manually on every iteration.

### Before → After 效果对比

| 痛点 / Before (`Preview is not available`) | 逐页 1:1 PNG / After (`mode="png"`) | 纵向拼接长图 / Stitched (`stitch=True`) |
| :---: | :---: | :---: |
| <img src="docs/images/pain-point.png" alt="Preview is not available" width="280" /> | <img src="docs/images/demo-page-1.png" alt="1:1 Word rendered PNG page" width="260" /> | <img src="docs/images/demo-stitched.png" alt="Vertically stitched long PNG" width="165" /> |

> 你可以随时用自己的客户端截图替换 `docs/images/pain-point.png`。

---

<a id="中文说明"></a>
## 中文说明

### 核心特性

- **1:1 逐页 PNG（默认）**：基于 `docx2pdf` + `PyMuPDF` 还原 Word 原始字体、表格、页眉页脚与分页；支持传入 `pages=[1, 7]` 仅渲染修改过的局部页码，方便右侧预览与框选批注。
- **纵向拼接长图（`stitch=True`）**：基于 `Pillow` 将多页 PNG 自动拼接为单张带留白分隔的长图，一屏总览全文排版。
- **HTML 极速预览（`mode="html"`）**：基于 `mammoth` 快速导出结构化 HTML，无需安装 Word 即可核对文本与表格。
- **MCP + Agent Skill 双模式**：
  - **MCP Server**：暴露标准工具 `preview_docx`，兼容 `mcp 2.x`（`MCPServer`）与 `mcp 1.x`（`FastMCP`）。
  - **Agent Skill**：内置 [skills/docx-preview/SKILL.md](skills/docx-preview/SKILL.md)，当 Agent 创建、修改或展示 `.docx` 时自动触发预览并附上可点击链接。

### 前置条件

- Python >= 3.10 与 [`uv`](https://docs.astral.sh/uv/)
- `png` 模式依赖 `docx2pdf`，Windows / macOS 需本机安装 **Microsoft Word**（仅使用 `html` 模式无需 Word）

### 快速开始

```bash
git clone https://github.com/<your-username>/docx-preview-mcp.git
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

将仓库中的 `skills/docx-preview/` 复制到你的 Agent Skills 目录（或对应插件的 `skills/` 目录），并保持上方 `docx-preview` MCP Server 开启。此后只要在对话中生成、修改或提及 `.docx` 文档，Agent 会自动调用 `preview_docx` 并在回复中附上 `.png` 预览链接。

### MCP 工具参考：`preview_docx`

| 参数 | 类型 | 默认值 | 说明 |
| :--- | :--- | :--- | :--- |
| `file_path` | `string` | 必填 | `.docx` 文件路径（绝对或相对路径） |
| `mode` | `"png" \| "html"` | `"png"` | `png` 为 1:1 Word 排版预览；`html` 为轻量网页预览 |
| `pages` | `list[int] \| null` | `null` | 仅 `png` 模式生效，指定页码（从 1 开始，如 `[1, 7]`）；不传则导出全部页 |
| `stitch` | `boolean` | `false` | 仅 `png` 模式生效，设为 `true` 时额外生成一张纵向拼接长图 |
| `dpi` | `integer` | `150` | 仅 `png` 模式生效，PNG 输出分辨率 |
| `out_dir` | `string \| null` | `null` | 输出目录，默认生成在原文件同级的 `.preview/` 目录 |

返回示例：

```json
{
  "ok": true,
  "mode": "png",
  "stitched": true,
  "files": [
    "/path/to/.preview/report_stitched.png",
    "/path/to/.preview/report_page_1.png",
    "/path/to/.preview/report_page_2.png"
  ]
}
```

---

<a id="english"></a>
## English

### Features

- **1:1 Per-Page PNG (Default)**: Uses `docx2pdf` + `PyMuPDF` to preserve exact Word typography, tables, and pagination. Supports partial page rendering via `pages=[1, 7]`.
- **Vertically Stitched Long Image (`stitch=True`)**: Uses `Pillow` to stitch multi-page PNGs into a single scrollable overview image with clean page dividers.
- **Fast HTML Preview (`mode="html"`)**: Uses `mammoth` for quick text & table inspection in a browser (no Microsoft Word required).
- **Dual Mode (MCP Server + Agent Skill)**:
  - **MCP Server**: Exposes the `preview_docx` tool (compatible with both `mcp 2.x` `MCPServer` and `mcp 1.x` `FastMCP`).
  - **Agent Skill**: Includes [skills/docx-preview/SKILL.md](skills/docx-preview/SKILL.md) so AI agents automatically render and link PNG previews whenever creating or editing `.docx` files.

### Prerequisites

- Python >= 3.10 and [`uv`](https://docs.astral.sh/uv/)
- **Microsoft Word** installed on Windows or macOS for `png` mode (via `docx2pdf`). Not required if you only use `mode="html"`.

### Installation

```bash
git clone https://github.com/<your-username>/docx-preview-mcp.git
cd docx-preview-mcp
uv sync
uv run python -c "import docx_preview.server; print('OK')"
```

### MCP Client Configuration

Add the following entry to your MCP client configuration file (e.g., Antigravity plugin `mcp_config.json`, Claude Desktop, or Cursor):

```json
{
  "mcpServers": {
    "docx-preview": {
      "command": "uv",
      "args": [
        "--directory",
        "/absolute/path/to/docx-preview-mcp",
        "run",
        "docx-preview-mcp"
      ]
    }
  }
}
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
        └── server.py
```

---

## License

Licensed under the [MIT License](LICENSE).
