from __future__ import annotations

from PIL import Image

from ...core.file_manager import atomic_output, safe_filename, temp_workdir
from ...core.tool_api import ItemResult, Param, ToolContext, ToolError, ToolResult, ToolSpec, as_paths
from ..image._imgutil import IN_EXTS, flatten, open_image
from pypdf import PdfWriter

PAGES_MM = {"A3": (297, 420), "A4": (210, 297), "A5": (148, 210), "Letter": (215.9, 279.4), "Legal": (215.9, 355.6)}
FIT = "Fit to image"


def page_pixels(page: str, orient: str, img_w: int, img_h: int, dpi: int) -> tuple[int, int]:
    w_mm, h_mm = PAGES_MM[page]
    pw, ph = round(w_mm / 25.4 * dpi), round(h_mm / 25.4 * dpi)
    landscape = (img_w > img_h) if orient == "Auto" else orient == "Landscape"
    return (ph, pw) if landscape else (pw, ph)


def run(p: dict, ctx: ToolContext) -> ToolResult:
    files = as_paths(p["files"])
    if not files:
        raise ToolError("Add at least one image.")
    dpi = int(p["dpi"])
    w = PdfWriter()
    with temp_workdir() as td:
        for i, f in enumerate(files):
            ctx.check_cancel()
            ctx.progress(i / len(files), f"Adding {f.name}")
            img = flatten(open_image(f))
            if p["page_size"] != FIT:
                pw, ph = page_pixels(p["page_size"], p["orientation"], img.width, img.height, dpi)
                m = round(float(p["margin"]) / 25.4 * dpi)
                bw, bh = max(1, pw - 2 * m), max(1, ph - 2 * m)
                s = min(bw / img.width, bh / img.height)
                nw, nh = max(1, round(img.width * s)), max(1, round(img.height * s))
                canvas = Image.new("RGB", (pw, ph), "white")
                canvas.paste(img.resize((nw, nh), Image.Resampling.LANCZOS), ((pw - nw) // 2, (ph - nh) // 2))
                img = canvas
            part = td / f"{i}.pdf"
            img.save(part, format="PDF", resolution=float(dpi))
            w.append(str(part))
        name = safe_filename(p["output_name"] or "images", "images")
        if not name.lower().endswith(".pdf"):
            name += ".pdf"
        with atomic_output(ctx.output_dir / name) as o:
            with open(o.tmp, "wb") as fh:
                w.write(fh)
    ctx.progress(1.0, "Done")
    return ToolResult(items=[ItemResult(o.final.name, True, f"{len(files)} page(s)", [o.final])],
                      message=f"Created a {len(files)}-page PDF")


SPEC = ToolSpec(
    id="image-to-pdf", name="Image to PDF", category="Documents", icon="file-image",
    description="Turn one or many images into a PDF. Choose page size and orientation; proportions are kept.",
    keywords=("image", "pdf", "photo", "scan", "convert", "jpg", "png", "page"),
    accepts=IN_EXTS, run=run, run_label="Create PDF",
    params=[
        Param("files", "Images (in page order)", "files", filters=IN_EXTS),
        Param("page_size", "Page size", "choice", "A4", choices=[FIT, *PAGES_MM]),
        Param("orientation", "Orientation", "choice", "Auto", choices=["Auto", "Portrait", "Landscape"],
              show_if={"page_size": list(PAGES_MM)}),
        Param("margin", "Margin (mm)", "int", 10, min=0, max=50, show_if={"page_size": list(PAGES_MM)}),
        Param("dpi", "Resolution (DPI)", "choice", "200", choices=["150", "200", "300"]),
        Param("output_name", "Output name", "text", "images"),
    ],
)
