# docx-preview-mcp

<p align="center">
  <a href="README.md">English</a> | <strong>简体中文</strong>
</p>

<p align="center">
  <strong>让桌面端 AI 工具（Antigravity、Claude Desktop、Cursor 等）直接预览 <code>.docx</code>：支持内置离线 <code>docx-preview.js</code> 高保真分页网页预览（<code>mode="web"</code>）、1:1 逐页 PNG / 纵向拼接长图（<code>mode="png"</code>）与静态 HTML（<code>mode="html"</code>），MCP + Agent Skill 双模式开箱即用。</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Version-0.2.1-0EA5E9" alt="Version 0.2.1" />
  <img src="https://img.shields.io/badge/Python-%3E%3D3.10-3776AB?logo=python&logoColor=white" alt="Python >= 3.10" />
  <img src="https://img.shields.io/badge/MCP-Server-10B981" alt="MCP Server" />
  <img src="https://img.shields.io/badge/Agent-Skill-6366F1" alt="Agent Skill" />
  <img src="https://img.shields.io/badge/License-MIT-blue" alt="MIT License" />
</p>

---

## 为什么需要它？

在桌面端 AI 应用中让 Agent 生成或修改 Word（`.docx`）文档时，右侧预览区通常无法直接渲染 `.docx` 二进制文件，只能看到 **"Preview is not available"**，而直接点本地 `.html` 文件又常被编辑器当源码打开。

### Before → After 效果对比

| 痛点 / Before (`Preview is not available`) | 逐页 1:1 PNG (`mode="png"`) | 纵向拼接长图 (`stitch=True`) |
| :---: | :---: | :---: |
| <img src="docs/images/pain-point.png" alt="Preview is not available" width="280" /> | <img src="docs/images/demo-page-1.png" alt="1:1 Word rendered PNG page" width="260" /> | <img src="docs/images/demo-stitched.png" alt="Vertically stitched long PNG" width="165" /> |

---

## v0.2.0 新特性：`mode="web"` 离线高保真分页预览

- **零 Word 依赖、完全离线**：内置打包了 `jszip.min.js` 与 `docx-preview.min.js`，在浏览器端直接解析 `.docx` 原文件，Windows / macOS / Linux 均可秒开，无需外网 CDN，也无需安装 Microsoft Word。
- **内置本地服务与简洁短链接**：MCP Server 内置轻量单例 HTTP 服务（仅绑定 `127.0.0.1` 随机空闲端口），返回极简短链 `http://127.0.0.1:<port>/viewer?file=<token>`，告别冗长的 URL 编码后缀，在 Antigravity 等桌面端侧栏点击即由内置浏览器渲染。
- **`X-Docx-Name` 响应头传递中文文件名**：`GET /api/docx/<token>` 通过 `X-Docx-Name` 响应头传递 URL 编码后的真实文件名，前端自动解码并更新顶部工具栏标题与浏览器标签页标题。
- **自动适应宽度与完整阅读体验**：基于 `ResizeObserver` 自动适应窄侧栏宽度（**Fit Width**），支持纸张边框与阴影、分页间隔、页眉页脚、表格样式、页数徽标、自由复制文字、`Ctrl+F` 搜索、`− / 100% / +` 缩放与一键 **Refresh** 实时刷新。
- **安全隔离与严格 CSP**：仅校验通过的常规 `.docx` 文件（<= 50 MB、ZIP 魔数、拒绝符号链接）可注册到 128 位随机 Token LRU 映射表（`secrets.token_urlsafe(16)`，最多保留 50 条）；强制校验 `Host` 请求头（仅放行 `127.0.0.1`/`localhost`），`/viewer` 启用严格 CSP 策略并分离外部脚本，阻断恶意文档外联请求，响应附带 `Cache-Control: no-store`。

### `web` 模式离线架构

```text
Agent 调用 preview_docx(path, mode="web")
   │
   ▼
web_server.py (仅监听 127.0.0.1:<空闲端口> 的守护线程)
   ├── GET /viewer?file=<token>   ──▶ 返回本地 static/index.html 预览器
   ├── GET /static/*.min.js       ──▶ 返回离线打包的 jszip + docx-preview
   └── GET /api/docx/<token>      ──▶ 校验 token，实时读取 .docx 二进制流 + X-Docx-Name 响应头
                                          │
                                          ▼
                            浏览器端 docx.renderAsync() 高保真分页渲染 + 自动适应宽度
```

---

## 三种预览模式对比

| 模式 | 默认 | 依赖本机 Word | 渲染引擎 | 适用场景 |
| :--- | :---: | :---: | :--- | :--- |
| **`web`** | ✅ | 不需要 | 本地 HTTP + 离线 `docx-preview.js` | 侧栏内置浏览器高保真分页阅读、自动适应宽度、复制文字、搜索与实时刷新 |
| **`png`** | — | 需要（Win/Mac） | `docx2pdf` + `PyMuPDF` (+ `Pillow`) | 1:1 打印级排版核对、指定页码导出、纵向拼接长图、图片框选批注 |
| **`html`** | — | 不需要 | `mammoth` | 导出轻量静态 HTML 文件用于外部浏览器查看（备用） |

---

## 前置条件

- Python >= 3.10 与 [`uv`](https://docs.astral.sh/uv/)
- 仅 `png` 模式需要本机安装 **Microsoft Word**（`web` 与 `html` 模式完全不需要 Word）

## 快速开始

```bash
git clone https://github.com/wchuan-tech/docx-preview-mcp.git
cd docx-preview-mcp
uv sync
```

验证安装：

```bash
uv run python -c "import docx_preview.server; print('OK')"
```

---

## MCP 客户端配置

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

## Agent Skill 接入

将仓库中的 `skills/docx-preview/` 复制到你的 Agent Skills 目录（或对应插件的 `skills/` 目录），并保持上方 `docx-preview` MCP Server 开启。此后只要在对话中生成或修改 `.docx` 文档，Agent 就会在收尾时自动调用 `preview_docx(mode="web")` 并附上简洁的可点击 Markdown 预览链接。

---

## MCP 工具参考：`preview_docx`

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
  "url": "http://127.0.0.1:59586/viewer?file=o7cKSf5zz3w"
}
```

---

## 目录结构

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

## 致谢与开源协议

- 浏览器端 `.docx` 渲染由 [docx-preview](https://github.com/VolodymyrBaydalka/docxjs)（MIT）与 [JSZip](https://stuk.github.io/jszip/)（MIT）提供支持。
- 本项目基于 [MIT License](LICENSE) 开源。
