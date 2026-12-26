# docx-preview-mcp

<p align="center">
  <a href="README.md">English</a> | <strong>简体中文</strong>
</p>

<p align="center">
  <strong>基于 MCP Apps（<code>SEP-1865</code> + Antigravity <code>aux_pane</code>）在桌面端 AI 右侧分屏原生预览 <code>.docx</code>，零本地 HTTP 端口监听；同时向下兼容离线 <code>web</code> 分页预览、1:1 逐页 PNG / 纵向拼接长图与静态 HTML。</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Version-0.3.0-0EA5E9" alt="Version 0.3.0" />
  <img src="https://img.shields.io/badge/Python-%3E%3D3.10-3776AB?logo=python&logoColor=white" alt="Python >= 3.10" />
  <img src="https://img.shields.io/badge/MCP-App%20%28SEP--1865%29-10B981" alt="MCP App SEP-1865" />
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

## Antigravity 一键安装与 1 分钟验收

前置仅需 Python >= 3.10 与 [`uv`](https://docs.astral.sh/uv/)（运行期无需 Node.js；仅可选 `mode="png"` 需要本机 Microsoft Word）：

```bash
# 通过 Antigravity CLI 一键从 GitHub 安装插件
agy plugin install https://github.com/wchuan-tech/docx-preview-mcp

# （可选）严格校验插件清单与组件
agy plugin validate --strict https://github.com/wchuan-tech/docx-preview-mcp
```

**1 分钟快速验收**：
1. 在工作区中直接点击任意 `.docx` 文件，即可通过 `type: "file"` 自定义文件视图在侧栏原生渲染（零本地 HTTP 端口）。
2. 或在对话中输入“帮我生成一个示例 `.docx` 并预览”，`preview_docx(mode="app")` 将自动在右侧分屏打开/刷新 **Docx Preview** 标签页，并支持 Fit Width、缩放、刷新、用 Word 打开及定位文件夹。

## 安全与隐私说明

- **100% 本地离线**：所有 `.docx` 解析与渲染均在 Antigravity 隔离沙箱 iframe（默认 `default-src 'none'`）内本地完成，零外网 CDN 请求、零遥测、零云端上传。
- **严格文件校验**：每次访问均强制校验常规文件（拒绝符号链接）、`.docx` 后缀、ZIP 魔数（`PK\x03\x04`）与 `<= 50 MB` 体积上限，并在读取期复检防范 TOCTOU。
- **Token 隔离的本机动作**：App-only 工具（`app_fetch_docx`、`app_open_external`、`app_reveal_in_folder`）仅接受 128 位随机 LRU Token（最多 50 条），绝不接受任意路径、绝不使用 `shell=True`。
- **零 `innerHTML` 防 XSS**：所有动态文件名、路径、页数与错误信息均使用 `textContent` 与 `replaceChildren()` 渲染。

---

## v0.3.0 新特性：原生侧栏 MCP App（`aux_pane` + `type: "file"` 点击即看）

- **直接点击 `.docx` 文件即看（`type: "file"` Custom File Viewer）**：额外注册专用文件视图入口 `view_docx_file`（声明 `extensions: [".docx"]`），在 Antigravity 中直接点击任意 `.docx` 文件即可在原生标签页中离线渲染（通过宿主不透明 `antigravity-file://` 资源读取，零端口、不暴露真实路径；超出宿主 10 MiB 限制时自动提示改用对话调用 `preview_docx` 支持高达 50 MB）。
- **零本地 HTTP 端口监听（`mode="app"`，默认）**：通过 MCP Resource 暴露单文件完全离线 HTML（`ui://docx-preview/viewer.html`，约 700 KB，内置 `@modelcontextprotocol/ext-apps` + `jszip` + `docx-preview`）。`mode="app"` 下完全不启动 HTTP 线程、不监听任何本地端口，用户运行 Python 包也无需 Node 环境。
- **原生右侧分屏标签页（`aux_pane`）**：在 Antigravity 中调用 `preview_docx` 后自动打开或刷新右侧 **Docx Preview** 标签页，并支持从右侧 `+` 号菜单直接打开查看最近预览文档。
- **宿主主题融合与精修工具栏**：自动同步 Antigravity 浅色/深色主题变量（`applyHostStyleVariables`），顶部路径栏自动缩写 `~\` 并中间省略优先保留末尾目录与文件名（悬浮看全路径、点击一键复制并提示 `Copied`），纸张采用 `transform-origin: top center` 顶部居中缩放避免低倍率遮挡，提供自动 **Fit Width**、缩放控制（`− / 100% / +`、`Ctrl +/-/0`）、**刷新**、**用本机 Word 打开**与**打开所在文件夹**（`file` 模式下自动隐藏路径栏与本机路径按钮保持简洁）。
- **安全边界与防 1 MiB 轨迹超限**：
  - `preview_docx` 仅返回轻量元数据（`token`、`filename`、`path`、`size_bytes`）；前端 iframe 通过隐藏的 App-only 工具 `app_fetch_docx`（`visibility: ["app"]`）按需分块拉取 `.docx` 二进制流。
  - 公共 `security.py` 统一执行 `.docx` 后缀、ZIP 魔数（`b"PK\x03\x04"`）、拒绝符号链接、`<= 50 MB` 体积上限与读取期 TOCTOU 复检；128 位随机 Token（`secrets.token_urlsafe(16)`）由线程安全 LRU 表管理（最多 50 条）。
  - `app_open_external` 与 `app_reveal_in_folder` **仅接受已注册且通过校验的 token**，绝不接收任意路径，也不拼接 shell 命令。
  - 前端运行于 Antigravity 原生隔离 iframe（默认 `default-src 'none'` 沙箱），全量使用 `textContent` / `replaceChildren()`，零 `innerHTML`。

### 原生 MCP App 架构（`aux_pane` 与 `type: "file"` 双模式）

```text
1) 对话自动预览 (aux_pane)                     2) 直接点击 .docx 文件 (type: "file")
Agent 调用 preview_docx(path, mode="app")      用户点击 *.docx -> view_docx_file({file})
   │                                              │
   ├──▶ 校验 .docx + 注册 128-bit LRU token        └──▶ 宿主传入不透明 antigravity-file:// URI
   └──▶ 返回轻量 structuredContent                        │
          │                                               │
          ▼                                               ▼
Antigravity 侧栏渲染 ui://docx-preview/viewer.html（隔离沙箱 iframe，零本地 HTTP 端口）
   ├── aux_pane 模式：app_fetch_docx(token) / app_open_external / app_reveal_in_folder
   └── file 模式：    宿主 resources/read(antigravity-file://...) + 刷新
```

---

## 四种预览模式对比

| 模式 | 默认 | 本地 HTTP 端口 | 依赖本机 Word | 渲染引擎 | 适用场景 |
| :--- | :---: | :---: | :---: | :--- | :--- |
| **`app`** | ✅ | **无** | 不需要 | MCP App（`ui://` + `docx-preview.js`） | Antigravity 原生侧栏标签页预览、主题融合、Fit Width、刷新、用 Word 打开与定位文件夹 |
| **`web`** | — | `127.0.0.1` | 不需要 | 加固 `ThreadingHTTPServer` + CSP + `docx-preview.js` | Cursor / Claude Desktop 等暂不支持 MCP Apps 客户端的浏览器短链兜底 |
| **`png`** | — | 无 | 需要（Win/Mac） | `docx2pdf` + `PyMuPDF` (+ `Pillow`) | 1:1 打印级排版核对、指定页码导出、纵向拼接长图、图片框选批注 |
| **`html`** | — | 无 | 不需要 | `mammoth` | 导出轻量静态 HTML 文件（备用） |

---

## 前置条件

- Python >= 3.10 与 [`uv`](https://docs.astral.sh/uv/)（运行期不需要 Node.js，`app_viewer.html` 已预打包）
- 仅 `png` 模式需要本机安装 **Microsoft Word**（`app`、`web`、`html` 模式均不依赖 Word）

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

（可选，仅修改前端 UI 时需要）重新构建 `src/docx_preview/static/app_viewer.html`：

```bash
cd ui-src && npm install && npm run build
```

---

## 插件与 MCP 客户端配置

### Antigravity 官方插件格式（推荐）

仓库根目录已包含标准 `plugin.json`、`mcp_config.json`（使用 `${PLUGIN_ROOT}`，无硬编码路径）、`assets/logo.svg` 与 `skills/docx-preview/SKILL.md`：

```bash
agy plugin install https://github.com/wchuan-tech/docx-preview-mcp
agy plugin validate --strict .
```

### 通用 MCP 客户端配置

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

## MCP 工具参考：`preview_docx`

| 参数 | 类型 | 默认值 | 说明 |
| :--- | :--- | :--- | :--- |
| `file_path` | `string \| null` | `null` | `.docx` 文件路径（从侧栏 `+` 号打开时可留空） |
| `mode` | `"app" \| "web" \| "png" \| "html"` | `"app"` | `app` 为原生侧栏 MCP App；`web` 为本地短链兜底；`png` 为 1:1 逐页/长图；`html` 为静态 HTML |
| `pages` | `list[int] \| null` | `null` | 仅 `png` 模式生效，指定页码（从 1 开始，如 `[1, 7]`） |
| `stitch` | `boolean` | `false` | 仅 `png` 模式生效，设为 `true` 时额外生成纵向拼接长图 |
| `dpi` | `integer` | `150` | 仅 `png` 模式生效，PNG 输出分辨率 |
| `out_dir` | `string \| null` | `null` | 仅 `png` / `html` 模式生效，默认输出在原文件同级 `.preview/` |

`app` 模式返回示例：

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
├── ui-src/                     # 仅开发构建期使用的 MCP App 前端源码
│   ├── package.json
│   ├── build.mjs
│   └── src/
│       ├── template.html
│       └── app.js
└── src/
    └── docx_preview/
        ├── __init__.py
        ├── security.py         # 公共 .docx 校验与 128-bit LRU token 注册表
        ├── converter.py
        ├── server.py           # MCP 工具与 ui://docx-preview/viewer.html 资源
        ├── web_server.py       # 加固版 localhost HTTP 兜底（mode="web"）
        └── static/
            ├── app_viewer.html # 预打包的完全离线单文件 MCP App
            ├── index.html
            ├── viewer.js
            ├── jszip.min.js
            └── docx-preview.min.js
```

---

## 致谢与开源协议

- 浏览器端 `.docx` 渲染由 [docx-preview](https://github.com/VolodymyrBaydalka/docxjs)（MIT）、[JSZip](https://stuk.github.io/jszip/)（MIT）与 [@modelcontextprotocol/ext-apps](https://github.com/modelcontextprotocol/ext-apps) 提供支持。
- 本项目基于 [MIT License](LICENSE) 开源。
