from pathlib import Path

try:
    from mcp.server.mcpserver import MCPServer
except ImportError:
    from mcp.server.fastmcp import FastMCP as MCPServer

from docx_preview.converter import to_html, to_png_pages

mcp = MCPServer("docx-preview")


@mcp.tool()
def preview_docx(
    file_path: str,
    mode: str = "png",
    pages: list[int] | None = None,
    stitch: bool = False,
    dpi: int = 150,
    out_dir: str | None = None,
) -> dict:
    """将 .docx 文件转换为可直接预览的 PNG 图片（默认）或 HTML 文件。

    Args:
        file_path: .docx 文件的绝对或相对路径
        mode: "png"（1:1 Word 排版，推荐）或 "html"（快速纯文本/浏览器预览）
        pages: 仅 png 模式生效，指定页码列表（从 1 开始），如 [1, 7]；不传则导出全部页
        stitch: 仅 png 模式生效，设为 True 时额外生成一张纵向拼接的长图
        dpi: png 清晰度，默认 150
        out_dir: 输出目录，默认放在原文件同级的 .preview 文件夹下
    """
    docx_path = Path(file_path).resolve()
    if not docx_path.exists():
        return {"ok": False, "error": f"文件不存在: {docx_path}"}

    if mode not in ("png", "html"):
        return {"ok": False, "error": f"不支持的预览模式: {mode}（仅支持 'png' 或 'html'）"}

    target_dir = Path(out_dir).resolve() if out_dir else docx_path.parent / ".preview"
    target_dir.mkdir(parents=True, exist_ok=True)

    try:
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
