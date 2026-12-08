"""Small helpers shared by core, tools and UI. No Qt imports here."""
from __future__ import annotations

import re
from pathlib import Path


def human_size(n: float, binary: bool = False) -> str:
    base = 1024.0 if binary else 1000.0
    units = ["B", "KiB", "MiB", "GiB", "TiB"] if binary else ["B", "KB", "MB", "GB", "TB"]
    n = float(n)
    for u in units:
        if abs(n) < base or u == units[-1]:
            return f"{int(n)} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= base
    return f"{n:.1f} {units[-1]}"


def parse_pages(text: str, total: int) -> list[tuple[int, int]]:
    """Parse '1-3, 5, 8-' into 1-based inclusive ranges. Raises ValueError with a readable message."""
    if total < 1:
        raise ValueError("The PDF has no pages.")
    text = (text or "").strip()
    if not text:
        raise ValueError("Enter a page range, for example: 1-3, 5, 8-")
    out: list[tuple[int, int]] = []
    for part in re.split(r"[,;]", text):
        part = part.strip()
        if not part:
            continue
        m = re.fullmatch(r"(\d*)\s*-\s*(\d*)", part)
        if m and (m.group(1) or m.group(2)):
            a = int(m.group(1)) if m.group(1) else 1
            b = int(m.group(2)) if m.group(2) else total
        elif part.isdigit():
            a = b = int(part)
        else:
            raise ValueError(f"'{part}' is not a valid page or range.")
        if a < 1 or b < 1:
            raise ValueError("Page numbers start at 1.")
        if a > b:
            raise ValueError(f"Range '{part}' is backwards (start is after end).")
        if b > total:
            raise ValueError(f"Page {b} is out of range. The document has {total} page(s).")
        out.append((a, b))
    if not out:
        raise ValueError("Enter a page range, for example: 1-3, 5, 8-")
    return out


def ext_of(path: Path | str) -> str:
    return Path(path).suffix.lower().lstrip(".")
