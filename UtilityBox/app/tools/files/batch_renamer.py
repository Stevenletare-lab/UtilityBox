"""Batch rename: pure planning + safe apply + undo log. The UI page drives these functions."""
from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from ...core import platform_utils as pu
from ...core.file_manager import validate_new_name
from ...core.tool_api import ItemResult, ToolContext, ToolError, ToolResult, ToolSpec


@dataclass
class RenameOptions:
    prefix: str = ""
    suffix: str = ""
    find: str = ""
    replace: str = ""
    case_sensitive: bool = True
    numbering: str = "None"        # None | Prefix | Suffix | Replace name
    start: int = 1
    step: int = 1
    padding: int = 3
    separator: str = "_"
    keep_extension: bool = True


@dataclass
class PlanItem:
    src: Path
    new_name: str
    status: str = "OK"             # OK | Unchanged | Conflict | Invalid
    detail: str = ""

    @property
    def dest(self) -> Path:
        return self.src.with_name(self.new_name)

    @property
    def will_rename(self) -> bool:
        return self.status == "OK"


def _replace(text: str, find: str, repl: str, case_sensitive: bool) -> str:
    if not find:
        return text
    if case_sensitive:
        return text.replace(find, repl)
    out, low, fl, i = [], text.lower(), find.lower(), 0
    while (j := low.find(fl, i)) != -1:
        out += [text[i:j], repl]
        i = j + len(find)
    out.append(text[i:])
    return "".join(out)


def new_name_for(src: Path, index: int, o: RenameOptions) -> str:
    stem, ext = (src.stem, src.suffix) if o.keep_extension else (src.name, "")
    stem = _replace(stem, o.find, o.replace, o.case_sensitive)
    num = str(o.start + index * o.step).zfill(max(0, o.padding))
    if o.numbering == "Replace name":
        stem = num
    elif o.numbering == "Prefix":
        stem = num + o.separator + stem
    elif o.numbering == "Suffix":
        stem = stem + o.separator + num
    return f"{o.prefix}{stem}{o.suffix}{ext}"


def plan_renames(files: list[Path], o: RenameOptions) -> list[PlanItem]:
    """Preview of every rename. Flags invalid names, duplicates within the batch and clashes with
    existing files that are NOT part of the batch."""
    items = [PlanItem(f, new_name_for(f, i, o)) for i, f in enumerate(files)]
    batch_srcs = {_key(i.src) for i in items}
    seen: dict[str, int] = {}
    for it in items:
        k = _key(it.dest)
        seen[k] = seen.get(k, 0) + 1
    for it in items:
        if (why := validate_new_name(it.new_name)):
            it.status, it.detail = "Invalid", why
        elif it.new_name == it.src.name:
            it.status, it.detail = "Unchanged", ""
        elif seen[_key(it.dest)] > 1:
            it.status, it.detail = "Conflict", "Another file in this batch gets the same name"
        elif it.dest.exists() and _key(it.dest) not in batch_srcs:
            it.status, it.detail = "Conflict", "A file with this name already exists"
    return items


def _key(p: Path) -> str:
    return os.path.normcase(str(p))


@dataclass
class ApplyOutcome:
    renamed: list[tuple[Path, Path]] = field(default_factory=list)  # (old, new)
    failed: list[tuple[Path, str]] = field(default_factory=list)
    undo_log: Path | None = None


def undo_dir() -> Path:
    return pu.data_dir() / "rename_undo"


def apply_plan(plan: list[PlanItem], ctx: ToolContext | None = None) -> ApplyOutcome:
    """Rename in two phases (to temp names, then final) so swaps and chains work. Nothing is overwritten:
    any conflicting plan is refused up-front. Writes an undo log before touching anything."""
    todo = [i for i in plan if i.will_rename]
    if any(i.status in ("Conflict", "Invalid") for i in plan):
        raise ToolError("Fix the conflicts and invalid names before renaming.")
    out = ApplyOutcome()
    if not todo:
        return out
    tag = uuid.uuid4().hex[:8]
    temps: list[tuple[PlanItem, Path]] = []
    undo_dir().mkdir(parents=True, exist_ok=True)
    log = undo_dir() / f"rename-{datetime.now():%Y%m%d-%H%M%S}-{tag}.json"
    log.write_text(json.dumps({"created": datetime.now().isoformat(timespec="seconds"),
                               "pairs": [[str(i.src), str(i.dest)] for i in todo]}, indent=1), encoding="utf-8")
    out.undo_log = log
    for n, it in enumerate(todo):
        if ctx:
            ctx.check_cancel()
            ctx.progress(n / (2 * len(todo)), f"Preparing {it.src.name}")
        tmp = it.src.with_name(f".ub-{tag}-{n}.tmp")
        try:
            os.rename(it.src, tmp)
            temps.append((it, tmp))
        except OSError as e:
            out.failed.append((it.src, e.strerror or str(e)))
    for n, (it, tmp) in enumerate(temps):
        if ctx:
            ctx.progress((len(todo) + n) / (2 * len(todo)), f"Renaming to {it.new_name}")
        try:
            if it.dest.exists():           # re-check right before the move: never overwrite
                raise FileExistsError("target appeared")
            os.rename(tmp, it.dest)
            out.renamed.append((it.src, it.dest))
        except OSError as e:
            try:
                os.rename(tmp, it.src)     # restore original name
            except OSError:
                pass
            out.failed.append((it.src, e.strerror or str(e)))
    _rewrite_log(log, out)
    return out


def _rewrite_log(log: Path, out: ApplyOutcome) -> None:
    log.write_text(json.dumps({"created": datetime.now().isoformat(timespec="seconds"),
                               "pairs": [[str(a), str(b)] for a, b in out.renamed]}, indent=1), encoding="utf-8")


def latest_undo_log() -> Path | None:
    d = undo_dir()
    logs = sorted(d.glob("rename-*.json")) if d.is_dir() else []
    return logs[-1] if logs else None


def undo(log: Path) -> ApplyOutcome:
    """Reverse a rename batch. Skips items whose current file is missing or whose old name is taken."""
    data = json.loads(log.read_text(encoding="utf-8"))
    pairs = [(Path(a), Path(b)) for a, b in data["pairs"]]
    out = ApplyOutcome()
    tag = uuid.uuid4().hex[:8]
    temps = []
    for n, (old, new) in enumerate(pairs):
        if not new.exists():
            out.failed.append((new, "File no longer exists"))
            continue
        tmp = new.with_name(f".ub-undo-{tag}-{n}.tmp")
        try:
            os.rename(new, tmp)
            temps.append((old, new, tmp))
        except OSError as e:
            out.failed.append((new, e.strerror or str(e)))
    for old, new, tmp in temps:
        try:
            if old.exists():
                raise FileExistsError("original name is taken")
            os.rename(tmp, old)
            out.renamed.append((new, old))
        except OSError as e:
            try:
                os.rename(tmp, new)
            except OSError:
                pass
            out.failed.append((new, e.strerror or str(e)))
    if not out.failed:
        log.rename(log.with_suffix(".undone"))
    return out


def run_apply(plan: list[PlanItem], ctx: ToolContext) -> ToolResult:
    o = apply_plan(plan, ctx)
    items = [ItemResult(b.name, True, f"{a.name} → {b.name}", [b]) for a, b in o.renamed]
    items += [ItemResult(a.name, False, why) for a, why in o.failed]
    return ToolResult(items=items, message=f"Renamed {len(o.renamed)} file(s)" +
                      (f", {len(o.failed)} failed" if o.failed else ""))


SPEC = ToolSpec(
    id="batch-renamer", name="Batch Renamer", category="Files", icon="pen-line",
    description="Rename many files at once with preview, conflict detection, and one-click undo.",
    keywords=("rename", "batch", "prefix", "suffix", "number", "sequence", "replace", "files"),
    accepts=("*",), custom_page="renamer", run_label="Rename",
)
