from __future__ import annotations

from PIL import Image

from ...core.file_manager import atomic_output, safe_filename
from ...core.tool_api import ItemResult, Param, Table, ToolContext, ToolResult, ToolSpec, as_paths
from ._imgutil import IN_EXTS, open_image


def extract_colors(path, n: int) -> list[tuple[tuple[int, int, int], float]]:
    """Dominant colors via median cut on a small copy. Returns [((r,g,b), share 0..1)] sorted by share.
    Fully transparent pixels are ignored when counting shares."""
    img = open_image(path)
    img.thumbnail((256, 256))
    rgba = img.convert("RGBA")
    mask = rgba.getchannel("A").point(lambda a: 255 if a > 16 else 0)
    q = rgba.convert("RGB").quantize(colors=n, method=Image.Quantize.MEDIANCUT)
    hist = q.histogram(mask=mask)[:n]
    pal = q.getpalette() or []
    total = sum(hist) or 1
    out = [((pal[i * 3], pal[i * 3 + 1], pal[i * 3 + 2]), c / total) for i, c in enumerate(hist) if c > 0]
    out.sort(key=lambda x: -x[1])
    return out


def run(p: dict, ctx: ToolContext) -> ToolResult:
    (f,) = as_paths(p["file"]) or [None]
    if f is None:
        from ...core.tool_api import ToolError
        raise ToolError("Choose an image first.")
    colors = extract_colors(f, int(p["count"]))
    swatches, rows = [], []
    for (r, g, b), share in colors:
        hx = f"#{r:02X}{g:02X}{b:02X}"
        swatches.append((hx, f"{hx}  rgb({r}, {g}, {b})  {share * 100:.0f}%"))
        rows.append([hx, f"{r}, {g}, {b}", f"{share * 100:.1f}%"])
    res = ToolResult(items=[ItemResult(f.name, True, f"{len(colors)} colors")], message=f"{len(colors)} dominant colors",
                     swatches=swatches, tables=[Table("Palette", ["HEX", "RGB", "Share"], rows)])
    res.text = "\n".join(f"{h}  rgb({rgb})" for h, rgb, _ in rows)
    if p["save_palette"]:
        w = 120
        strip = Image.new("RGB", (w * len(colors), w))
        for i, ((r, g, b), _) in enumerate(colors):
            strip.paste((r, g, b), (i * w, 0, (i + 1) * w, w))
        with atomic_output(ctx.output_dir / f"{safe_filename(f.stem)}_palette.png") as o:
            strip.save(o.tmp, format="PNG")
        res.items[0].outputs.append(o.final)
    return res


SPEC = ToolSpec(
    id="color-extractor", name="Color Extractor", category="Image", icon="palette",
    description="Pull the dominant colors out of an image. HEX and RGB values, one click to copy.",
    keywords=("color", "colour", "palette", "hex", "rgb", "dominant", "swatch"),
    accepts=IN_EXTS, run=run, run_label="Extract colors",
    params=[
        Param("file", "Image", "file", filters=IN_EXTS),
        Param("count", "Number of colors", "int", 6, min=2, max=16),
        Param("save_palette", "Also save a palette image (PNG)", "bool", False),
    ],
)
