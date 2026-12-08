"""Background job queue on Qt's thread pool. Heavy work never touches the GUI thread."""
from __future__ import annotations

import itertools
import logging
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from .history import History
from .tool_api import Cancelled, ToolContext, ToolError, ToolResult, ToolSpec

log = logging.getLogger("utilitybox")

WAITING, PROCESSING, COMPLETED, FAILED, CANCELLED = "Waiting", "Processing", "Completed", "Failed", "Cancelled"
FINISHED = {COMPLETED, FAILED, CANCELLED}


@dataclass
class Job:
    id: int
    tool_id: str
    tool_name: str
    inputs: list[str]
    output_dir: Path
    status: str = WAITING
    progress: float = 0.0
    message: str = ""
    error: str = ""
    result: ToolResult | None = None
    created: float = field(default_factory=time.time)
    cancel: threading.Event = field(default_factory=threading.Event)

    @property
    def outputs(self) -> list[Path]:
        return self.result.outputs if self.result else []

    @property
    def is_finished(self) -> bool:
        return self.status in FINISHED


class _Signals(QObject):
    started = Signal(int)
    progress = Signal(int, float, str)
    done = Signal(int, str, object, str)  # id, status, ToolResult|None, error


class _Worker(QRunnable):
    def __init__(self, job: Job, fn: Callable[[ToolContext], ToolResult], ffmpeg: str | None, sig: _Signals):
        super().__init__()
        self.setAutoDelete(False)
        self.job, self.fn, self.ffmpeg, self.sig = job, fn, ffmpeg, sig

    def run(self) -> None:  # runs in a pool thread
        j = self.job
        if j.cancel.is_set():
            self.sig.done.emit(j.id, CANCELLED, None, "")
            return
        self.sig.started.emit(j.id)
        ctx = ToolContext(j.output_dir, self.ffmpeg,
                          progress=lambda f, m: self.sig.progress.emit(j.id, f, m), cancel=j.cancel)
        try:
            res = self.fn(ctx)
            self.sig.done.emit(j.id, COMPLETED, res, "")
        except Cancelled as c:
            partial = ToolResult(items=c.partial) if c.partial else None
            self.sig.done.emit(j.id, CANCELLED, partial, "")
        except ToolError as e:
            self.sig.done.emit(j.id, FAILED, None, str(e))
        except PermissionError as e:
            self.sig.done.emit(j.id, FAILED, None, f"Permission denied: {e.filename or e}")
        except Exception as e:  # noqa: BLE001
            log.exception("Job %s crashed", j.id)
            self.sig.done.emit(j.id, FAILED, None, f"{type(e).__name__}: {e}")


class JobManager(QObject):
    job_added = Signal(object)
    job_updated = Signal(object)
    job_finished = Signal(object)

    def __init__(self, history: History | None = None, max_parallel: int = 2, parent: QObject | None = None):
        super().__init__(parent)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(max_parallel)
        self.history = history
        self._ids = itertools.count(1)
        self._jobs: dict[int, Job] = {}
        self._workers: dict[int, _Worker] = {}
        self._sig = _Signals(self)
        self._sig.started.connect(self._on_started)
        self._sig.progress.connect(self._on_progress)
        self._sig.done.connect(self._on_done)

    # ---- submit ----
    def submit(self, spec: ToolSpec, params: dict[str, Any], output_dir: Path, ffmpeg: str | None,
               inputs: list[str] | None = None) -> Job:
        if spec.run is None:
            raise ValueError(f"{spec.name} has no run function")
        run = spec.run
        return self.submit_fn(spec.id, spec.name, inputs or _inputs_of(params), output_dir, ffmpeg,
                              lambda ctx: run(params, ctx))

    def submit_fn(self, tool_id: str, tool_name: str, inputs: list[str], output_dir: Path,
                  ffmpeg: str | None, fn: Callable[[ToolContext], ToolResult]) -> Job:
        job = Job(next(self._ids), tool_id, tool_name, [str(i) for i in inputs], Path(output_dir))
        w = _Worker(job, fn, ffmpeg, self._sig)
        self._jobs[job.id] = job
        self._workers[job.id] = w
        self.job_added.emit(job)
        self.pool.start(w)
        return job

    # ---- control ----
    def cancel(self, job_id: int) -> None:
        job = self._jobs.get(job_id)
        if not job or job.is_finished:
            return
        job.cancel.set()
        w = self._workers.get(job_id)
        if job.status == WAITING and w and self.pool.tryTake(w):
            self._on_done(job_id, CANCELLED, None, "")
        else:
            job.message = "Cancelling..."
            self.job_updated.emit(job)

    def cancel_all(self) -> None:
        for j in list(self._jobs.values()):
            self.cancel(j.id)

    def clear_finished(self) -> None:
        for jid in [j.id for j in self._jobs.values() if j.is_finished]:
            self._jobs.pop(jid, None)
            self._workers.pop(jid, None)

    def jobs(self) -> list[Job]:
        return sorted(self._jobs.values(), key=lambda j: j.id, reverse=True)

    def get(self, job_id: int) -> Job | None:
        return self._jobs.get(job_id)

    def active_count(self) -> int:
        return sum(1 for j in self._jobs.values() if not j.is_finished)

    def shutdown(self, wait_ms: int = 5000) -> bool:
        """Cancel everything and wait briefly. Returns True if the pool drained."""
        self.cancel_all()
        return self.pool.waitForDone(wait_ms)

    # ---- slots (GUI thread) ----
    def _on_started(self, jid: int) -> None:
        if (j := self._jobs.get(jid)):
            j.status = PROCESSING
            self.job_updated.emit(j)

    def _on_progress(self, jid: int, frac: float, msg: str) -> None:
        if (j := self._jobs.get(jid)) and not j.is_finished:
            j.progress, j.message = frac, msg
            self.job_updated.emit(j)

    def _on_done(self, jid: int, status: str, result: Any, error: str) -> None:
        j = self._jobs.get(jid)
        if not j or j.is_finished:
            return
        j.status, j.result, j.error = status, result, error
        if status == COMPLETED:
            j.progress = 1.0
            j.message = result.message if result else ""
            # all items failed => the job as a whole failed
            if result and result.items and not result.succeeded:
                j.status = FAILED
                j.error = result.failed[0].message
        elif status == CANCELLED:
            j.message = "Cancelled by user"
        else:
            j.message = error
        if self.history:
            try:
                self.history.add(j.tool_id, j.tool_name, j.inputs, [str(o) for o in j.outputs], j.status,
                                 j.error or j.message)
            except Exception:  # noqa: BLE001 - history must never break a job
                log.exception("History write failed")
        self.job_updated.emit(j)
        self.job_finished.emit(j)


def _inputs_of(params: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for v in params.values():
        if isinstance(v, Path):
            out.append(str(v))
        elif isinstance(v, list) and v and all(isinstance(x, Path) for x in v):
            out.extend(str(x) for x in v)
    return out
