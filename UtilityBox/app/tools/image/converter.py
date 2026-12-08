from __future__ import annotations

from ...core.file_manager import atomic_output, safe_filename
from ...core.tool_api import Param, ToolContext, ToolResult, ToolSpec, as_paths, run_batch
from ._imgutil import FORMAT_EXT, IN_EXTS, open_image, save_image


def run(p: dict, ctx: ToolContext) -> ToolResult:
    ext = FORMAT_EXT[p["format"]]

    def one(f):
        img = open_image(f)
        with atomic_output(ctx.output_dir / f"{safe_filename(f.stem)}.{ext}") as o:
            save_image(img, o.tmp, ext, int(p["quality"]), bool(p["keep_metadata"]))
        return [o.final]

    return run_batch(as_paths(p["files"]), one, ctx, "Converting")


SPEC = ToolSpec(
    id="image-converter", name="Image Converter", category="Image", icon="refresh",
    description="Convert images between PNG, JPG, WEBP, BMP and TIFF. Batch supported.",
    keywords=("png", "jpg", "jpeg", "webp", "bmp", "tiff", "convert", "format", "picture", "photo"),
    accepts=IN_EXTS, batch=True, run=run, run_label="Convert",
    chain=(IN_EXTS, "any"),
    params=[
        Param("files", "Images", "files", filters=IN_EXTS),
        Param("format", "Convert to", "choice", "WEBP", choices=list(FORMAT_EXT)),
        Param("quality", "Quality (JPG / WEBP)", "int", 90, min=1, max=100,
              show_if={"format": ["JPG", "WEBP"]}),
        Param("keep_metadata", "Keep metadata (EXIF, may include location)", "bool", False,
              show_if={"format": ["JPG", "WEBP"]}),
    ],
)
