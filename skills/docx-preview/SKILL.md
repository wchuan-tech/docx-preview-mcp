---
name: docx-preview
description: Automatically trigger on any task that creates, generates, adapts, edits, polishes, or inspects a .docx Word document (even when the user does not explicitly mention "preview"). After writing or modifying a .docx file, automatically call preview_docx(mode="app") to open or refresh the native side-pane preview.
---

# Docx Preview Auto-Trigger Rules

1. **Mandatory Final Step (Native Side Pane)**: Whenever a turn **creates or modifies any `.docx` file** (e.g., drafting a report, filling tables, editing a paper), you **must automatically call** `preview_docx(file_path=<generated.docx>, mode="app")` before replying to the user. In Antigravity, this automatically opens or refreshes the native **Docx Preview** side-pane tab with zero localhost HTTP ports—do not print any `http://127.0.0.1` URL or explain internal conversion mechanics. Users can also click any `.docx` file directly in Antigravity to open it via the bundled custom file viewer (`type: "file"`, supports files up to Antigravity's 10 MiB direct file limit; larger files up to 50 MB can be opened via `preview_docx(mode="app")`).
2. **Final Artifact Only**: When inputs include reference templates or task briefs alongside a newly generated document, only preview the **final generated `.docx`** to avoid clutter.
3. **Fallback Web Mode (Non-MCP-App Clients)**: Only use `mode="web"` when running in a client without MCP Apps support (e.g., Cursor or Claude Desktop) or when the user explicitly requests a browser link; return a concise clickable Markdown link (e.g., `[Preview document](http://127.0.0.1:<port>/viewer?file=<token>)`) without repeating the raw URL.
4. **1:1 Print Verification (On Demand)**: When the user explicitly asks to verify pixel-exact print layout, page breaks, or annotate specific pages, call `preview_docx(file_path=..., mode="png")` (optionally with `pages=[...]` or `stitch=True`) and return the generated `.png` link(s).
