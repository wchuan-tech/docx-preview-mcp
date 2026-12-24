from pathlib import Path

try:
    from mcp.server.mcpserver import MCPServer
except ImportError:
    from mcp.server.fastmcp import FastMCP as MCPServer

from docx_preview.converter import to_html, to_png_pages
from docx_preview.web_server import serve_docx

mcp = MCPServer("docx-preview")


@mcp.tool()
def preview_docx(
    file_path: str,
    mode: str = "web",
    pages: list[int] | None = None,
    stitch: bool = False,
    dpi: int = 150,
    out_dir: str | None = None,
) -> dict:
    """将 .docx 文件转换为可在 AI 桌面端直接预览的高保真分页网页、1:1 PNG 图片或静态 HTML。

    Args:
        file_path: .docx 文件的绝对或相对路径
        mode: 预览模式，可选：
            - "web"（默认，推荐）：启动仅监听 127.0.0.1 的离线本地预览服务，通过内置
              docx-preview.js 在侧栏内置浏览器中直接渲染高保真分页、纸张阴影、页眉页脚与表格，
              支持文字复制、搜索、缩放与一键刷新，完全离线且不依赖本机 Microsoft Word。
            - "png"：调用本机 Word + PyMuPDF 生成 1:1 打印级逐页 PNG（支持局部页码与纵向拼接长图），
              适合核对精确打印排版或在客户端图片预览中进行框选批注。
            - "html"：使用 mammoth 导出轻量静态 HTML 文件（备用）。
        pages: 仅 png 模式生效，指定页码列表（从 1 开始），如 [1, 7]；不传则导出全部页
        stitch: 仅 png 模式生效，设为 True 时额外生成一张纵向拼接的长图
        dpi: 仅 png 模式生效，清晰度默认 150
        out_dir: 仅 png / html 模式生效，输出目录（默认放在原文件同级的 .preview 文件夹下）
    """
    docx_path = Path(file_path).resolve()
    if not docx_path.exists():
        return {"ok": False, "error": f"文件不存在: {docx_path}"}

    if mode not in ("web", "png", "html"):
        return {
            "ok": False,
            "error": f"不支持的预览模式: {mode}（仅支持 'web'、'png' 或 'html'）",
        }

    try:
        if mode == "web":
            url = serve_docx(docx_path)
            return {"ok": True, "mode": "web", "url": url}

        target_dir = Path(out_dir).resolve() if out_dir else docx_path.parent / ".preview"
        target_dir.mkdir(parents=True, exist_ok=True)

        if mode == "html":
            out = to_html(docx_path, target_dir)
            return {"ok": True, "mode": "html", "files": [str(out)]}

        outputs = to_png_pages(docx_path, target_dir, pages=pages, dpi=dpi, stitch=stitch)
        return {
            "ok": True,
            "mode": "png",
            "stitched": stitch and len(outputs) > 1,
            "files": [str(p) for p in outputs],
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
