import html as html_lib
from pathlib import Path


def to_html(docx_path: Path, out_dir: Path) -> Path:
    import mammoth

    out_path = out_dir / f"{docx_path.stem}_preview.html"
    with docx_path.open("rb") as f:
        result = mammoth.convert_to_html(f)

    title = html_lib.escape(docx_path.name)
    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <title>{title} 预览</title>
  <style>
    body {{
      font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
      max-width: 860px;
      margin: 24px auto;
      padding: 0 20px;
      line-height: 1.7;
      color: #1f2328;
    }}
    table {{ border-collapse: collapse; width: 100%; margin: 12px 0; }}
    th, td {{ border: 1px solid #d0d7de; padding: 6px 10px; }}
    img {{ max-width: 100%; height: auto; }}
  </style>
</head>
<body>
{result.value}
</body>
</html>
"""
    out_path.write_text(html, encoding="utf-8")
    return out_path


def stitch_pngs(
    png_paths: list[Path],
    out_path: Path,
    gap: int = 20,
    bg_color: tuple[int, int, int] = (245, 246, 248),
) -> Path:
    from PIL import Image

    images = [Image.open(p).convert("RGB") for p in png_paths]
    if not images:
        raise ValueError("没有可拼接的图片")

    try:
        max_width = max(img.width for img in images)
        total_height = sum(img.height for img in images) + gap * (len(images) - 1)

        canvas = Image.new("RGB", (max_width, total_height), bg_color)
        y_offset = 0
        for img in images:
            x_offset = (max_width - img.width) // 2
            canvas.paste(img, (x_offset, y_offset))
            y_offset += img.height + gap

        canvas.save(out_path, optimize=True)
    finally:
        for img in images:
            img.close()

    return out_path


def to_png_pages(
    docx_path: Path,
    out_dir: Path,
    pages: list[int] | None = None,
    dpi: int = 150,
    stitch: bool = False,
) -> list[Path]:
    import pymupdf
    from docx2pdf import convert

    pdf_path = out_dir / f"{docx_path.stem}_preview.pdf"
    convert(str(docx_path), str(pdf_path))

    doc = pymupdf.open(str(pdf_path))
    saved_paths: list[Path] = []
    try:
        target_indices = (
            [p - 1 for p in pages if 1 <= p <= len(doc)]
            if pages
            else list(range(len(doc)))
        )

        zoom = dpi / 72
        matrix = pymupdf.Matrix(zoom, zoom)

        for idx in target_indices:
            page = doc[idx]
            pix = page.get_pixmap(matrix=matrix)
            img_path = out_dir / f"{docx_path.stem}_page_{idx + 1}.png"
            pix.save(str(img_path))
            saved_paths.append(img_path)
    finally:
        doc.close()

    if stitch and len(saved_paths) > 1:
        stitched_path = out_dir / f"{docx_path.stem}_stitched.png"
        stitch_pngs(saved_paths, stitched_path)
        return [stitched_path, *saved_paths]

    return saved_paths
