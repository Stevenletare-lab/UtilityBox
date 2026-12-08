from __future__ import annotations

import shutil

from pypdf import PdfWriter

from ...core.file_manager import atomic_output, safe_filename, temp_workdir
from ...core.tool_api import Param, Table, ToolContext, ToolResult, ToolSpec, as_paths, run_batch
from ...core.util import human_size
from ._pdfutil import open_pdf, pdf_info

MIN_SAVING = 0.02  # below 2% we do not call it meaningful


def run(p: dict, ctx: ToolContext) -> ToolResult:
    rows: list[list[str]] = []

    def one(f):
        r = open_pdf(f)
        w = PdfWriter(clone_from=r)
        for page in w.pages:
            page.compress_content_streams()
        try:  # pypdf >= 5 names
            w.compress_identical_objects(remove_duplicates=True, remove_unreferenced=True)
        except TypeError:  # pypdf 4.x names
            w.compress_identical_objects(remove_identicals=True, remove_orphans=True)
        if p["recompress"]:
            for page in w.pages:
                for img in page.images:
                    try:
                        img.replace(img.image, quality=int(p["quality"]))
                    except Exception:  # noqa: BLE001 - unsupported image kinds stay untouched
                        pass
        before = f.stat().st_size
        with temp_workdir() as td:
            tmp = td / "out.pdf"
            with open(tmp, "wb") as fh:
                w.write(fh)
            after = tmp.stat().st_size
            if after >= before * (1 - MIN_SAVING):
                rows.append([f.name, human_size(before), human_size(after), "no change"])
                hint = " Enable 'Recompress images' for stronger (lossy) compression." if not p["recompress"] else ""
                return [], f"No meaningful reduction possible ({human_size(before)} → {human_size(after)}). " \
                           f"Nothing was written; the original is unchanged.{hint}"
            with atomic_output(ctx.output_dir / f"{safe_filename(f.stem)}_compressed.pdf") as o:
                shutil.copyfile(tmp, o.tmp)
        rows.append([f.name, human_size(before), human_size(after), f"-{(1 - after / before) * 100:.0f}%"])
        return [o.final], f"{human_size(before)} → {human_size(after)}"

    res = run_batch(as_paths(p["files"]), one, ctx, "Compressing")
    res.tables.append(Table("Before / after", ["File", "Before", "After", "Change"], rows))
    return res


SPEC = ToolSpec(
    id="pdf-compressor", name="PDF Compressor", category="Documents", icon="minimize",
    description="Lossless PDF size reduction. Lossy image recompression only if you turn it on.",
    keywords=("pdf", "compress", "reduce", "size", "smaller", "optimize"),
    accepts=("pdf",), batch=True, run=run, run_label="Compress PDFs", file_info=pdf_info,
    params=[
        Param("files", "PDF files", "files", filters=("pdf",)),
        Param("recompress", "Recompress embedded JPEG images (lossy)", "bool", False,
              help="Off by default so document quality is never reduced silently."),
        Param("quality", "JPEG quality", "int", 70, min=10, max=95, show_if={"recompress": True}),
    ],
)
