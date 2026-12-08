"""Safe file output: never overwrite, atomic writes, filename validation, temp handling."""
from __future__ import annotations

import contextlib
import os
import re
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Iterator

_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
_BAD_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
MAX_NAME = 180


class UnsafeNameError(ValueError):
    pass


def safe_filename(name: str, fallback: str = "output") -> str:
    """Make a string usable as one filename on Windows and Linux (no paths, no reserved names)."""
    name = _BAD_CHARS.sub("_", (name or "").strip()).strip(" .")
    if not name:
        name = fallback
    if name.split(".")[0].upper() in _RESERVED:
        name = "_" + name
    return name[:MAX_NAME]


def validate_new_name(name: str) -> str:
    """Strict check for user-typed target names (renamer). Returns '' if fine, else a reason."""
    if not name or not name.strip():
        return "Empty name"
    if _BAD_CHARS.search(name):
        return "Contains characters not allowed in filenames"
    if name != name.strip() or name.endswith("."):
        return "Cannot start/end with spaces or end with a dot"
    if name.split(".")[0].upper() in _RESERVED:
        return "Reserved system name"
    if len(name) > 255:
        return "Name too long"
    return ""


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    if not os.access(path, os.W_OK):
        raise PermissionError(f"Cannot write to folder: {path}")
    return path


def _reserve(path: Path) -> bool:
    """Atomically create an empty placeholder; False if the name is taken."""
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o666)
    except FileExistsError:
        return False
    os.close(fd)
    return True


@contextlib.contextmanager
def atomic_output(wanted: Path) -> Iterator[Path]:
    """Yield a temp path in the same folder. On success it is moved to a unique final name
    (never overwriting anything). The final path is available as `.final` on the yielded object's parent
    via the returned context's attribute `result_path`."""
    wanted = Path(wanted)
    ensure_dir(wanted.parent)
    tmp = wanted.parent / f".{uuid.uuid4().hex[:10]}.ub-tmp{wanted.suffix}"
    holder = _Out(tmp)
    try:
        yield holder  # type: ignore[misc]
        if not tmp.exists():
            raise FileNotFoundError("The tool did not produce an output file.")
        final = _claim_unique(wanted)
        try:
            os.replace(tmp, final)
        except OSError:
            with contextlib.suppress(OSError):
                final.unlink()
            raise
        holder.final = final
    finally:
        with contextlib.suppress(OSError):
            if tmp.exists():
                tmp.unlink()


class _Out(os.PathLike):
    def __init__(self, tmp: Path):
        self.tmp = tmp
        self.final: Path | None = None

    def __fspath__(self) -> str:
        return str(self.tmp)

    def __str__(self) -> str:
        return str(self.tmp)


def _claim_unique(wanted: Path) -> Path:
    stem, suffix = wanted.stem, wanted.suffix
    cand = wanted
    n = 0
    while not _reserve(cand):
        n += 1
        cand = wanted.with_name(f"{stem} ({n}){suffix}")
        if n > 9999:
            raise OSError("Could not find a free filename.")
    return cand


def unique_path(wanted: Path) -> Path:
    """Non-reserving variant for planning/preview: first free name next to `wanted`."""
    cand, n = wanted, 0
    while cand.exists():
        n += 1
        cand = wanted.with_name(f"{wanted.stem} ({n}){wanted.suffix}")
    return cand


def write_bytes(wanted: Path, data: bytes) -> Path:
    with atomic_output(wanted) as out:
        Path(out.tmp).write_bytes(data)
    return out.final  # type: ignore[return-value]


def write_text(wanted: Path, text: str, encoding: str = "utf-8") -> Path:
    return write_bytes(wanted, text.encode(encoding))


def move_unique(src: Path, dest_dir: Path) -> Path:
    """Move a file into dest_dir without overwriting. Used by manual duplicate handling."""
    ensure_dir(dest_dir)
    final = _claim_unique(dest_dir / src.name)
    try:
        shutil.move(str(src), str(final))  # replaces our empty placeholder only
    except OSError:
        with contextlib.suppress(OSError):
            final.unlink()
        raise
    return final


@contextlib.contextmanager
def temp_workdir() -> Iterator[Path]:
    """Private temp folder, always removed afterwards (only files UtilityBox created inside it)."""
    d = Path(tempfile.mkdtemp(prefix="utilitybox-"))
    try:
        yield d
    finally:
        shutil.rmtree(d, ignore_errors=True)


def cleanup_stale_temp(folder: Path) -> int:
    """Remove leftover '.xxxx.ub-tmp*' files from an output folder (our own naming only)."""
    n = 0
    try:
        for p in folder.iterdir():
            if p.is_file() and ".ub-tmp" in p.name and p.name.startswith("."):
                with contextlib.suppress(OSError):
                    p.unlink()
                    n += 1
    except OSError:
        pass
    return n
