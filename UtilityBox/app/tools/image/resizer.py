from __future__ import annotations

from PIL import Image

from ...core.file_manager import atomic_output, safe_filename
from ...core.tool_api import Param, ToolContext, ToolError, ToolResult, ToolSpec, as_paths, run_batch
from ...core.util import ext_of
from ._imgutil import IN_EXTS, open_image, save_image

PRESETS = {
    "Custom": (0, 0), "Thumbnail 256×256": (256, 256), "Small 640×480": (640, 480),
    "HD 1280×720": (1280, 720), "Full HD 1920×1080": (1920, 1080), "QHD 2560×1440": (2560, 1440),
    "4K 3840×2160": (3840, 2160), "Square post 1080×1080": (1080, 1080), "Banner 1500×500": (1500, 500),
}
MAX_PIXELS = 200_000_000


def target_size(ow: int, oh: int, p: dict) -> tuple[int, int]:
    if p["mode"] == "Percent":
        f = float(p["percent"]) / 100
        w, h = round(ow * f), round(oh * f)
    else:
        bw, bh = PRESETS[p["preset"]] if p["preset"] != "Custom" else (int(p["width"]), int(p["height"]))
        if bw <= 0 and bh <= 0:
            raise ToolError("Set a width, a height, or both.")
        if p["lock"]:
            scale = min(bw / ow, bh / oh) if bw > 0 and bh > 0 else (bw / ow if bw > 0 else bh / oh)
            w, h = round(ow * scale), round(oh * scale)
        else:
            w, h = (bw or ow), (bh or oh)
    w, h = max(1, w), max(1, h)
    if w * h > MAX_PIXELS:
        raise ToolError(f"Target size {w}×{h} is too large.")
    return w, h


def run(p: dict, ctx: ToolContext) -> ToolResult:
    def one(f):
        img = open_image(f)
        w, h = target_size(img.width, img.height, p)
        out = img.resize((w, h), Image.Resampling.LANCZOS)
        ext = {"jpeg": "jpg", "jfif": "jpg", "tif": "tiff", "gif": "png"}.get(ext_of(f), ext_of(f))
        if p["format"] != "Same as original":
            ext = p["format"].lower()
        with atomic_output(ctx.output_dir / f"{safe_filename(f.stem)}_{w}x{h}.{ext}") as o:
            save_image(out, o.tmp, ext, int(p["quality"]))
        return [o.final], f"{img.width}×{img.height} → {w}×{h}"

    return run_batch(as_paths(p["files"]), one, ctx, "Resizing")


SPEC = ToolSpec(
    id="image-resizer", name="Image Resizer", category="Image", icon="maximize",
    description="Resize by pixels or percent, with aspect-ratio lock and common presets. Batch supported.",
    keywords=("resize", "scale", "dimension", "width", "height", "thumbnail", "shrink", "enlarge"),
    accepts=IN_EXTS, batch=True, run=run, run_label="Resize",
    chain=(IN_EXTS, "any"),
    params=[
        Param("files", "Images", "files", filters=IN_EXTS),
        Param("mode", "Resize by", "choice", "Pixels", choices=["Pixels", "Percent"]),
        Param("preset", "Preset", "choice", "Custom", choices=list(PRESETS), show_if={"mode": "Pixels"}),
        Param("width", "Width (px, 0 = auto)", "int", 1280, min=0, max=30000,
              show_if={"mode": "Pixels", "preset": "Custom"}),
        Param("height", "Height (px, 0 = auto)", "int", 0, min=0, max=30000,
              show_if={"mode": "Pixels", "preset": "Custom"}),
        Param("lock", "Lock aspect ratio (fit inside the size)", "bool", True, show_if={"mode": "Pixels"}),
        Param("percent", "Scale (%)", "int", 50, min=1, max=1000, show_if={"mode": "Percent"}),
        Param("format", "Output format", "choice", "Same as original",
              choices=["Same as original", "PNG", "JPG", "WEBP"]),
        Param("quality", "Quality (JPG / WEBP)", "int", 90, min=1, max=100, show_if={"format": ["JPG", "WEBP", "Same as original"]}),
    ],
)
