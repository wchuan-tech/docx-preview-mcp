---
name: docx-preview
description: Automatically trigger on any task that creates, generates, adapts, edits, polishes, or inspects a .docx Word document (even when the user does not explicitly mention "preview"). After writing or modifying a .docx file, automatically call preview_docx(mode="web") and return a clean paginated preview link.
---

# Docx Preview Auto-Trigger Rules

1. **Mandatory Final Step**: Whenever a turn **creates or modifies any `.docx` file** (e.g., drafting a report, filling tables, editing a paper), you **must automatically call** `preview_docx(file_path=<generated.docx>, mode="web")` before replying to the user.
2. **Clean Link Output**: Return a concise clickable Markdown link in your reply (e.g., `[Preview generated document](http://127.0.0.1:<port>/viewer?file=<token>)`). Do not repeat the raw `http://...` URL, wrap it in backticks, or explain internal conversion mechanics.
3. **Final Artifact Only**: When inputs include reference templates or task briefs alongside a newly generated document, only preview the **final generated `.docx`** to avoid clutter.
4. **1:1 Print Verification (On Demand)**: When the user explicitly asks to inspect exact print layout, page breaks, or annotate specific pages, call `preview_docx(file_path=..., mode="png")` (optionally with `pages=[...]` or `stitch=True`) and return the generated `.png` link(s).
