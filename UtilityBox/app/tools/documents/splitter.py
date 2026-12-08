from __future__ import annotations

from pypdf import PdfWriter

from ...core.file_manager import atomic_output, safe_filename
from ...core.tool_api import ItemResult, Param, ToolContext, ToolError, ToolResult, ToolSpec, as_paths
from ...core.util import parse_pages
from ._pdfutil import open_pdf, pdf_info

M_EXTRACT = "Extract pages into one PDF"
M_RANGES = "Split into one PDF per range"
M_EACH = "Every page as its own PDF"
M_EVERY = "Split every N pages"


def plan(mode: str, total: int, ranges_text: str, n: int) -> list[tuple[int, int]]:
    """List of 1-based inclusive (start, end) chunks. Raises ValueError for bad input."""
    if mode in (M_EXTRACT, M_RANGES):
        return parse_pages(ranges_text, total)
    if mode == M_EACH:
        return [(i, i) for i in range(1, total + 1)]
    if n < 1:
        raise ValueError("N must be at least 1.")
    return [(s, min(s + n - 1, total)) for s in range(1, total + 1, n)]


def _write(reader, chunks: list[tuple[int, int]], dest) -> object:
    w = PdfWriter()
    for a, b in chunks:
        for i in range(a - 1, b):
            w.add_page(reader.pages[i])
    with atomic_output(dest) as o:
        with open(o.tmp, "wb") as fh:
            w.write(fh)
    return o.final


def run(p: dict, ctx: ToolContext) -> ToolResult:
    files = as_paths(p["file"])
    if not files:
        raise ToolError("Choose a PDF first.")
    f = files[0]
    r = open_pdf(f)
    try:
        chunks = plan(p["mode"], len(r.pages), p["ranges"], int(p["n"]))
    except ValueError as e:
        raise ToolError(str(e))
    stem = safe_filename(f.stem)
    items: list[ItemResult] = []
    if p["mode"] == M_EXTRACT:
        label = ",".join(f"{a}-{b}" if a != b else str(a) for a, b in chunks)
        out = _write(r, chunks, ctx.output_dir / f"{stem}_pages_{label}.pdf")
        items.append(ItemResult(out.name, True, f"{sum(b - a + 1 for a, b in chunks)} pages", [out]))
    else:
        for i, (a, b) in enumerate(chunks):
            ctx.check_cancel()
            ctx.progress(i / len(chunks), f"Writing part {i + 1}/{len(chunks)}")
            suffix = f"page_{a:03d}" if a == b else f"pages_{a:03d}-{b:03d}"
            out = _write(r, [(a, b)], ctx.output_dir / f"{stem}_{suffix}.pdf")
            items.append(ItemResult(out.name, True, "", [out]))
    ctx.progress(1.0, "Done")
    return ToolResult(items=items, message=f"Created {len(items)} file(s) from {len(r.pages)} pages")


SPEC = ToolSpec(
    id="pdf-splitter", name="PDF Splitter", category="Documents", icon="scissors",
    description="Extract pages or split a PDF by range, every page, or every N pages.",
    keywords=("pdf", "split", "extract", "pages", "range", "separate"),
    accepts=("pdf",), run=run, run_label="Split PDF", file_info=pdf_info,
    params=[
        Param("file", "PDF file", "file", filters=("pdf",)),
        Param("mode", "Mode", "choice", M_EXTRACT, choices=[M_EXTRACT, M_RANGES, M_EACH, M_EVERY]),
        Param("ranges", "Pages (e.g. 1-3, 5, 8-)", "text", "1", show_if={"mode": [M_EXTRACT, M_RANGES]}),
        Param("n", "Pages per file", "int", 10, min=1, max=100000, show_if={"mode": M_EVERY}),
    ],
)
