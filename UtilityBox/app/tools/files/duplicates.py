from __future__ import annotations

import hashlib
import os
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from ...core.tool_api import ItemResult, ToolContext, ToolError, ToolResult, ToolSpec

PARTIAL = 64 * 1024
CHUNK = 1024 * 1024


@dataclass
class DupGroup:
    size: int
    digest: str
    files: list[Path]


def _walk(root: Path, ctx: ToolContext, skipped: list[str]):
    """Yield regular files. Symlinks are not followed; unreadable folders are recorded, not fatal."""
    stack = [root]
    seen_dirs: set[tuple[int, int]] = set()
    while stack:
        ctx.check_cancel()
        d = stack.pop()
        try:
            st = d.stat()
            key = (st.st_dev, st.st_ino)
            if st.st_ino and key in seen_dirs:
                continue
            seen_dirs.add(key)
            with os.scandir(d) as it:
                for e in it:
                    try:
                        if e.is_symlink() or getattr(e, "is_junction", lambda: False)():
                            continue
                        if e.is_dir(follow_symlinks=False):
                            stack.append(Path(e.path))
                        elif e.is_file(follow_symlinks=False):
                            yield Path(e.path), e.stat(follow_symlinks=False)
                    except OSError as ex:
                        skipped.append(f"{e.path}: {ex.strerror}")
        except OSError as ex:
            skipped.append(f"{d}: {ex.strerror}")


def _hash(path: Path, limit: int | None = None) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        if limit:
            h.update(fh.read(limit))
        else:
            while c := fh.read(CHUNK):
                h.update(c)
    return h.hexdigest()


def find_duplicates(folders: list[Path], ctx: ToolContext, min_size: int = 1) -> tuple[list[DupGroup], list[str]]:
    """Group by size -> first 64 KB -> full SHA-256. Hard links to the same file are not duplicates."""
    skipped: list[str] = []
    by_size: dict[int, list[Path]] = defaultdict(list)
    inodes: set[tuple[int, int]] = set()
    n = 0
    for root in folders:
        for path, st in _walk(root, ctx, skipped):
            n += 1
            if n % 200 == 0:
                ctx.progress(0.05, f"Scanning… {n} files")
            if st.st_size < min_size:
                continue
            if st.st_ino:
                key = (st.st_dev, st.st_ino)
                if key in inodes:
                    continue
                inodes.add(key)
            by_size[st.st_size].append(path)
    cands = [(s, ps) for s, ps in by_size.items() if len(ps) > 1]
    total = sum(s * len(ps) for s, ps in cands) or 1
    done = 0
    groups: list[DupGroup] = []
    for size, paths in cands:
        by_head: dict[str, list[Path]] = defaultdict(list)
        for p in paths:
            ctx.check_cancel()
            try:
                by_head[_hash(p, PARTIAL)].append(p)
            except OSError as ex:
                skipped.append(f"{p}: {ex.strerror}")
        for same in by_head.values():
            if len(same) < 2:
                continue
            by_full: dict[str, list[Path]] = defaultdict(list)
            for p in same:
                ctx.check_cancel()
                ctx.progress(0.1 + 0.9 * done / total, f"Hashing {p.name}")
                try:
                    by_full[_hash(p)].append(p)
                except OSError as ex:
                    skipped.append(f"{p}: {ex.strerror}")
                done += size
            groups += [DupGroup(size, d, sorted(ps)) for d, ps in by_full.items() if len(ps) > 1]
    groups.sort(key=lambda g: -g.size * (len(g.files) - 1))
    return groups, skipped


def run_scan(folders: list[Path], min_size: int, ctx: ToolContext) -> ToolResult:
    if not folders:
        raise ToolError("Choose a folder to scan.")
    groups, skipped = find_duplicates(folders, ctx, min_size)
    res = ToolResult(items=[ItemResult("Scan", True, f"{len(groups)} duplicate group(s)")],
                     message=f"{len(groups)} duplicate group(s) found" + (f"; {len(skipped)} item(s) skipped" if skipped else ""))
    res.data = (groups, skipped)
    return res


SPEC = ToolSpec(
    id="duplicate-finder", name="Duplicate File Finder", category="Files", icon="copy",
    description="Find identical files by content (SHA-256). Nothing is ever deleted automatically.",
    keywords=("duplicate", "duplicates", "same", "identical", "clean", "disk", "space", "copies"),
    custom_page="duplicates", run_label="Scan",
)
