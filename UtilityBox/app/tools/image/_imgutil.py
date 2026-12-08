"""Pillow helpers shared by the image tools."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from ...core.tool_api import ToolError

IN_EXTS = ("png", "jpg", "jpeg", "jfif", "webp", "bmp", "tif", "tiff", "gif")
FORMAT_EXT = {"PNG": "png", "JPG": "jpg", "WEBP": "webp", "BMP": "bmp", "TIFF": "tiff"}
_PIL_FMT = {"png": "PNG", "jpg": "JPEG", "jpeg": "JPEG", "webp": "WEBP", "bmp": "BMP", "tif": "TIFF", "tiff": "TIFF"}


def open_image(path: Path) -> Image.Image:
    try:
        img = Image.open(path)
        img.load()
    except UnidentifiedImageError:
        raise ToolError(f"{path.name} is not a supported image file.")
    except Image.DecompressionBombError:
        raise ToolError(f"{path.name} is too large to process safely.")
    except (OSError, ValueError, SyntaxError) as e:
        raise ToolError(f"Cannot read {path.name}: {e}")
    return ImageOps.exif_transpose(img)


def has_alpha(img: Image.Image) -> bool:
    return img.mode in ("RGBA", "LA", "PA") or (img.mode == "P" and "transparency" in img.info)


def flatten(img: Image.Image, bg: tuple[int, int, int] = (255, 255, 255)) -> Image.Image:
    """RGB copy; transparency is composited onto white."""
    if has_alpha(img):
        rgba = img.convert("RGBA")
        base = Image.new("RGB", rgba.size, bg)
        base.paste(rgba, mask=rgba.getchannel("A"))
        return base
    return img.convert("RGB")


def save_image(img: Image.Image, target: Path, ext: str, quality: int = 90, keep_metadata: bool = False) -> None:
    fmt = _PIL_FMT[ext.lower()]
    kw: dict = {}
    exif = None
    if keep_metadata:
        e = img.getexif()
        exif = e.tobytes() if e else None
    if fmt == "JPEG":
        img = flatten(img)
        kw = dict(quality=quality, optimize=True, progressive=True)
        if exif:
            kw["exif"] = exif
    elif fmt == "WEBP":
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGBA" if has_alpha(img) else "RGB")
        kw = dict(quality=quality, method=4)
        if exif:
            kw["exif"] = exif
    elif fmt == "PNG":
        if img.mode == "CMYK":
            img = img.convert("RGB")
        kw = dict(optimize=True)
    elif fmt == "BMP":
        img = flatten(img) if img.mode not in ("1", "L", "RGB") else img
    elif fmt == "TIFF":
        kw = dict(compression="tiff_lzw") if img.mode != "1" else {}
    img.save(target, format=fmt, **kw)
