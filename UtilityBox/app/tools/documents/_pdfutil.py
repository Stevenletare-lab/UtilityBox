from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from ...core.tool_api import ToolError


def open_pdf(path: Path) -> PdfReader:
    try:
        r = PdfReader(str(path), strict=False)
        if r.is_encrypted:
            try:
                ok = r.decrypt("")
            except Exception:  # noqa: BLE001 - missing crypto backend etc.
                ok = 0
            if not ok:
                raise ToolError(f"{path.name} is password-protected. Remove the password first.")
        len(r.pages)  # force parsing of the page tree
        return r
    except ToolError:
        raise
    except (PyPdfError, OSError, ValueError, KeyError, AttributeError, RecursionError) as e:
        raise ToolError(f"{path.name} is not a valid or readable PDF ({type(e).__name__}).")


def pdf_info(path: Path) -> str:
    try:
        r = PdfReader(str(path), strict=False)
        if r.is_encrypted:
            return "encrypted"
        n = len(r.pages)
        return f"{n} page{'s' if n != 1 else ''}"
    except Exception:  # noqa: BLE001
        return "unreadable"
