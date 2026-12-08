from __future__ import annotations

from ...core.file_manager import atomic_output, safe_filename
from ...core.tool_api import Param, Table, ToolContext, ToolError, ToolResult, ToolSpec, as_paths, run_batch
from ...core.util import ext_of, human_size
from ._imgutil import IN_EXTS, open_image, save_image


def run(p: dict, ctx: ToolContext) -> ToolResult:
    rows: list[list[str]] = []
    fmt = p["format"]

    def one(f):
        src = ext_of(f)
        if fmt == "Keep original format":
            ext = {"jpeg": "jpg", "jfif": "jpg"}.get(src, src)
            if ext not in ("png", "jpg", "webp"):
                raise ToolError(f"'{src}' cannot be kept; choose JPG or WEBP as the output format.")
        else:
            ext = fmt.lower()
        img = open_image(f)
        if ext == "png" and p["reduce_colors"]:
            img = img.convert("RGBA").quantize(colors=256, method=2)  # FASTOCTREE keeps alpha
        with atomic_output(ctx.output_dir / f"{safe_filename(f.stem)}_compressed.{ext}") as o:
            save_image(img, o.tmp, ext, int(p["quality"]), not p["strip_metadata"])
        before, after = f.stat().st_size, o.final.stat().st_size
        pct = (1 - after / before) * 100 if before else 0
        change = f"-{pct:.0f}%" if pct >= 0 else f"+{-pct:.0f}% (larger)"
        rows.append([f.name, human_size(before), human_size(after), change])
        note = "" if after < before else "Output is not smaller; the original is already well compressed."
        return [o.final], note

    res = run_batch(as_paths(p["files"]), one, ctx, "Compressing")
    res.tables.append(Table("Before / after", ["File", "Before", "After", "Change"], rows))
    return res


SPEC = ToolSpec(
    id="image-compressor", name="Image Compressor", category="Image", icon="minimize",
    description="Shrink image file size with adjustable quality. Originals are never touched.",
    keywords=("compress", "reduce", "size", "optimize", "smaller", "jpg", "png", "webp"),
    accepts=IN_EXTS, batch=True, run=run, run_label="Compress",
    chain=(IN_EXTS, "any"),
    params=[
        Param("files", "Images", "files", filters=IN_EXTS),
        Param("format", "Output format", "choice", "Keep original format",
              choices=["Keep original format", "JPG", "WEBP"]),
        Param("quality", "Quality (JPG / WEBP)", "int", 75, min=1, max=100,
              help="Lower = smaller file, more visible loss. PNG is always lossless unless colors are reduced."),
        Param("reduce_colors", "PNG: reduce to 256 colors (lossy, much smaller)", "bool", False),
        Param("strip_metadata", "Remove metadata (EXIF, location)", "bool", True),
    ],
)
