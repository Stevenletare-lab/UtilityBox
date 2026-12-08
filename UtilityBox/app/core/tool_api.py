"""The contract every tool follows. A tool = ToolSpec (metadata + parameters) + a run() function.

The UI builds the form from `params`, so most tools need no widget code at all."""
from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

log = logging.getLogger("utilitybox")


class Cancelled(Exception):
    """Raised inside a running tool when the user cancels the job."""

    def __init__(self, partial: "list[ItemResult] | None" = None):
        super().__init__("Cancelled")
        self.partial = partial or []


class ToolError(Exception):
    """An expected, user-readable failure (bad input, missing dependency...). Message is shown as-is."""


@dataclass
class Param:
    key: str
    label: str
    kind: str  # files | file | folder | text | multiline | int | float | choice | bool
    default: Any = None
    choices: list[str] | dict[str, list[str]] | None = None  # dict => depends on param `parent`
    parent: str | None = None
    min: float | None = None
    max: float | None = None
    help: str = ""
    filters: tuple[str, ...] = ()       # file extensions without dot
    optional: bool = False              # for file/folder
    show_if: dict[str, Any] | None = None  # {"key": value | [values]}


@dataclass
class ItemResult:
    name: str
    ok: bool = True
    message: str = ""
    outputs: list[Path] = field(default_factory=list)


@dataclass
class Table:
    title: str
    headers: list[str]
    rows: list[list[str]]


@dataclass
class ToolResult:
    items: list[ItemResult] = field(default_factory=list)
    message: str = ""
    text: str = ""
    html: str = ""
    tables: list[Table] = field(default_factory=list)
    swatches: list[tuple[str, str]] = field(default_factory=list)  # (hex, label)
    preview_png: bytes | None = None
    data: object = None  # tool-specific payload for custom pages (e.g. duplicate groups)

    @property
    def outputs(self) -> list[Path]:
        return [o for i in self.items for o in i.outputs]

    @property
    def failed(self) -> list[ItemResult]:
        return [i for i in self.items if not i.ok]

    @property
    def succeeded(self) -> list[ItemResult]:
        return [i for i in self.items if i.ok]


class ToolContext:
    def __init__(self, output_dir: Path, ffmpeg: str | None = None,
                 progress: Callable[[float, str], None] | None = None,
                 cancel: threading.Event | None = None):
        self.output_dir = Path(output_dir)
        self.ffmpeg = ffmpeg
        self.cancel = cancel or threading.Event()
        self._progress = progress or (lambda f, m: None)

    def progress(self, fraction: float, message: str = "") -> None:
        self._progress(max(0.0, min(1.0, fraction)), message)

    def check_cancel(self) -> None:
        if self.cancel.is_set():
            raise Cancelled()

    def require_ffmpeg(self) -> str:
        if not self.ffmpeg:
            from . import platform_utils as pu
            raise ToolError("FFmpeg was not found. " + pu.ffmpeg_install_hint())
        return self.ffmpeg


RunFn = Callable[[dict[str, Any], ToolContext], ToolResult]


@dataclass
class ToolSpec:
    id: str
    name: str
    category: str
    description: str
    icon: str
    run: RunFn | None = None
    params: list[Param] = field(default_factory=list)
    keywords: tuple[str, ...] = ()
    accepts: tuple[str, ...] = ()             # input extensions, for Smart Drop Zone
    needs_ffmpeg: bool = False
    batch: bool = False
    chain: tuple[tuple[str, ...], str] | None = None  # (input exts, output ext) for workflow recipes
    custom_page: str | None = None                    # key of a hand-written UI page (see ui/pages)
    file_info: Callable[[Path], str] | None = None    # extra text per file in the list (e.g. page count)
    estimate: Callable[[dict[str, Any], str | None], str] | None = None  # live hint: (params, ffmpeg) -> text
    run_label: str = "Run"


def run_batch(files: Iterable[Path], fn: Callable[[Path], list[Path] | tuple[list[Path], str]],
              ctx: ToolContext, verb: str = "Processing") -> ToolResult:
    """Run fn on each file. One failure never stops the others. fn returns outputs or (outputs, message)."""
    files = list(files)
    if not files:
        raise ToolError("Add at least one file first.")
    items: list[ItemResult] = []
    for i, f in enumerate(files):
        try:
            ctx.check_cancel()
        except Cancelled:
            raise Cancelled(items)
        ctx.progress(i / len(files), f"{verb} {f.name} ({i + 1}/{len(files)})")
        try:
            r = fn(f)
            outs, msg = (r if isinstance(r, tuple) else (r, ""))
            items.append(ItemResult(f.name, True, msg, list(outs)))
        except Cancelled:
            raise Cancelled(items)
        except ToolError as e:
            items.append(ItemResult(f.name, False, str(e)))
        except PermissionError as e:
            items.append(ItemResult(f.name, False, f"Permission denied: {e.filename or f}"))
        except FileNotFoundError as e:
            items.append(ItemResult(f.name, False, f"File not found: {e.filename or f}"))
        except Exception as e:  # noqa: BLE001 - a bad file must not kill the batch
            log.exception("Item failed: %s", f.name)
            items.append(ItemResult(f.name, False, f"{type(e).__name__}: {e}"))
    ctx.progress(1.0, "Done")
    ok = sum(1 for i in items if i.ok)
    msg = f"{ok} of {len(items)} succeeded" + (f", {len(items) - ok} failed" if ok != len(items) else "")
    return ToolResult(items=items, message=msg)


def as_paths(value: Any) -> list[Path]:
    if not value:
        return []
    if isinstance(value, (str, Path)):
        return [Path(value)]
    return [Path(v) for v in value]
