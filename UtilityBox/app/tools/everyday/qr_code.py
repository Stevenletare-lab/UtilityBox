from __future__ import annotations

import io
import re

import segno

from ...core.file_manager import atomic_output, safe_filename
from ...core.tool_api import ItemResult, Param, ToolContext, ToolError, ToolResult, ToolSpec

EC = {"Low (7%)": "L", "Medium (15%)": "M", "Quartile (25%)": "Q", "High (30%)": "H"}
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def make_qr(text: str, ec: str):
    try:
        return segno.make(text, error=EC[ec], micro=False)
    except Exception as e:  # noqa: BLE001 - segno raises several types for too-long data
        raise ToolError(f"Cannot create a QR code from this text: {e}")


def run(p: dict, ctx: ToolContext) -> ToolResult:
    text = (p["text"] or "").strip()
    if not text:
        raise ToolError("Enter some text or a URL.")
    dark, light = p["dark"].strip(), p["light"].strip()
    for c in (dark, light):
        if not _HEX.match(c):
            raise ToolError(f"'{c}' is not a valid color. Use a HEX value like #000000.")
    if dark.lower() == light.lower():
        raise ToolError("Foreground and background colors must differ.")
    qr = make_qr(text, p["error_correction"])
    scale, border = int(p["scale"]), int(p["border"])
    buf = io.BytesIO()
    qr.save(buf, kind="png", scale=scale, border=border, dark=dark, light=light)
    png = buf.getvalue()
    stem = safe_filename(p["name"] or "qrcode", "qrcode")
    items = []
    fmt = p["format"]
    if fmt in ("PNG", "PNG + SVG"):
        with atomic_output(ctx.output_dir / f"{stem}.png") as o:
            o.tmp.write_bytes(png)
        items.append(ItemResult(o.final.name, True, "", [o.final]))
    if fmt in ("SVG", "PNG + SVG"):
        with atomic_output(ctx.output_dir / f"{stem}.svg") as o:
            qr.save(str(o.tmp), kind="svg", scale=scale, border=border, dark=dark, light=light)
        items.append(ItemResult(o.final.name, True, "", [o.final]))
    return ToolResult(items=items, message=f"QR code created (version {qr.version})", preview_png=png)


SPEC = ToolSpec(
    id="qr-generator", name="QR Code Generator", category="Everyday", icon="qr-code",
    description="Make QR codes from text or URLs. Preview instantly, export PNG and SVG.",
    keywords=("qr", "qrcode", "barcode", "url", "link", "wifi", "generate"),
    run=run, run_label="Generate QR code",
    params=[
        Param("text", "Text or URL", "multiline", "https://"),
        Param("format", "Export", "choice", "PNG + SVG", choices=["PNG", "SVG", "PNG + SVG"]),
        Param("error_correction", "Error correction", "choice", "Medium (15%)", choices=list(EC)),
        Param("scale", "Module size (px)", "int", 10, min=1, max=50),
        Param("border", "Quiet zone (modules)", "int", 4, min=0, max=20),
        Param("dark", "Foreground", "text", "#000000"),
        Param("light", "Background", "text", "#FFFFFF"),
        Param("name", "File name", "text", "qrcode"),
    ],
)
