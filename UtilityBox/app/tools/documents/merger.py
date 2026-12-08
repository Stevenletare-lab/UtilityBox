from __future__ import annotations

from pypdf import PdfWriter

from ...core.file_manager import atomic_output, safe_filename
from ...core.tool_api import ItemResult, Param, ToolContext, ToolError, ToolResult, ToolSpec, as_paths
from ._pdfutil import open_pdf, pdf_info


def run(p: dict, ctx: ToolContext) -> ToolResult:
    files = as_paths(p["files"])
    if len(files) < 2:
        raise ToolError("Add at least two PDF files to merge.")
    w = PdfWriter()
    pages = 0
    for i, f in enumerate(files):
        ctx.check_cancel()
        ctx.progress(i / len(files), f"Reading {f.name}")
        r = open_pdf(f)
        pages += len(r.pages)
        w.append(r)
    ctx.progress(0.9, "Writing merged PDF")
    name = safe_filename(p["output_name"] or "merged", "merged")
    if not name.lower().endswith(".pdf"):
        name += ".pdf"
    with atomic_output(ctx.output_dir / name) as o:
        with open(o.tmp, "wb") as fh:
            w.write(fh)
    ctx.progress(1.0, "Done")
    return ToolResult(items=[ItemResult(o.final.name, True, f"{pages} pages from {len(files)} files", [o.final])],
                      message=f"Merged {len(files)} PDFs ({pages} pages)")


SPEC = ToolSpec(
    id="pdf-merger", name="PDF Merger", category="Documents", icon="layers",
    description="Combine several PDFs into one. Reorder the list before merging.",
    keywords=("pdf", "merge", "combine", "join", "append"),
    accepts=("pdf",), run=run, run_label="Merge PDFs", file_info=pdf_info,
    params=[
        Param("files", "PDF files (in merge order)", "files", filters=("pdf",)),
        Param("output_name", "Output name", "text", "merged"),
    ],
)
