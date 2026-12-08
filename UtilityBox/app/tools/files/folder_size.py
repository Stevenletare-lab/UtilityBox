from __future__ import annotations

import os
from pathlib import Path

from ...core.tool_api import ItemResult, Param, Table, ToolContext, ToolError, ToolResult, ToolSpec, as_paths
from ...core.util import human_size


def scan(root: Path, ctx: ToolContext) -> dict:
    """Iterative walk. Symlinks/junctions are not followed; each directory is visited once; errors are counted."""
    sizes: dict[str, int] = {}      # top-level child name -> bytes
    top_files: list[tuple[int, Path]] = []
    total = files = dirs = errors = links = 0
    err_samples: list[str] = []
    seen: set[tuple[int, int]] = set()
    stack: list[tuple[Path, str]] = [(root, "")]
    while stack:
        ctx.check_cancel()
        d, top = stack.pop()
        try:
            st = d.stat()
            if st.st_ino:
                k = (st.st_dev, st.st_ino)
                if k in seen:
                    continue
                seen.add(k)
            with os.scandir(d) as it:
                for e in it:
                    try:
                        name = top or e.name
                        if e.is_symlink() or getattr(e, "is_junction", lambda: False)():
                            links += 1
                            continue
                        if e.is_dir(follow_symlinks=False):
                            dirs += 1
                            stack.append((Path(e.path), name))
                            sizes.setdefault(name, 0)
                        elif e.is_file(follow_symlinks=False):
                            s = e.stat(follow_symlinks=False).st_size
                            files += 1
                            total += s
                            sizes[name] = sizes.get(name, 0) + s
                            top_files.append((s, Path(e.path)))
                            if len(top_files) > 2000:
                                top_files.sort(key=lambda x: -x[0])
                                del top_files[200:]
                    except OSError as ex:
                        errors += 1
                        if len(err_samples) < 5:
                            err_samples.append(f"{e.path}: {ex.strerror}")
        except OSError as ex:
            errors += 1
            if len(err_samples) < 5:
                err_samples.append(f"{d}: {ex.strerror}")
        if (files + dirs) % 500 < 3:
            ctx.progress(0.5, f"Scanning… {files} files, {dirs} folders")
    top_files.sort(key=lambda x: -x[0])
    return dict(total=total, files=files, dirs=dirs, errors=errors, links=links, sizes=sizes,
                largest=top_files[:20], err_samples=err_samples)


def run(p: dict, ctx: ToolContext) -> ToolResult:
    fl = as_paths(p["folder"])
    if not fl:
        raise ToolError("Choose a folder first.")
    root = fl[0]
    if not root.is_dir():
        raise ToolError(f"Not a folder: {root}")
    r = scan(root, ctx)
    t = r["total"] or 1
    top_n = int(p["top"])
    rows = [[n, human_size(s), f"{s / t * 100:.1f}%"] for n, s in sorted(r["sizes"].items(), key=lambda x: -x[1])[:top_n]]
    big = [[str(f.relative_to(root)), human_size(s)] for s, f in r["largest"][:top_n]]
    summary = (f"{human_size(r['total'])} in {r['files']} files and {r['dirs']} folders"
               + (f" · {r['links']} link(s) not followed" if r["links"] else "")
               + (f" · {r['errors']} item(s) could not be read" if r["errors"] else ""))
    res = ToolResult(items=[ItemResult(root.name or str(root), True, summary)], message=summary,
                     tables=[Table("Largest items (top level)", ["Name", "Size", "Share"], rows),
                             Table("Largest files", ["File", "Size"], big)])
    if r["err_samples"]:
        res.text = "Could not read:\n" + "\n".join(r["err_samples"])
    return res


SPEC = ToolSpec(
    id="folder-size", name="Folder Size Analyzer", category="Files", icon="pie-chart",
    description="See what takes up space: size per subfolder and the largest files. Links are not followed.",
    keywords=("folder", "size", "disk", "space", "usage", "analyze", "largest", "storage"),
    run=run, run_label="Analyze",
    params=[
        Param("folder", "Folder", "folder"),
        Param("top", "Rows to show", "int", 20, min=5, max=200),
    ],
)
