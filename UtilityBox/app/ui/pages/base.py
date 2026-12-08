"""Base for every page: a scrollable body that can rebuild itself (used for theme changes)."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QScrollArea, QVBoxLayout, QWidget

from ...core.job_manager import Job
from ..widgets.common import clear_layout


class BasePage(QScrollArea):
    stateful = False  # stateful pages restyle in place instead of rebuilding, so user input survives

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.body = QWidget()
        self.body.setObjectName("Page")
        self.setWidget(self.body)
        self.lay = QVBoxLayout(self.body)
        self.lay.setContentsMargins(28, 24, 28, 28)
        self.lay.setSpacing(16)
        self.lay.setAlignment(Qt.AlignmentFlag.AlignTop)

    def refresh(self) -> None:
        if self.stateful:
            self.restyle()
            return
        clear_layout(self.lay)
        self.build()

    def build(self) -> None:  # pragma: no cover - overridden
        pass

    def restyle(self) -> None:
        """Re-create theme-dependent pixmaps without touching user input."""

    def watch(self, job: Job, cb: Callable[[Job], None]) -> None:
        """Call cb once, on the GUI thread, when this job finishes."""
        jobs = self.win.ctx.jobs

        def handler(j: Job) -> None:
            if j.id == job.id:
                try:
                    jobs.job_finished.disconnect(handler)
                except (RuntimeError, TypeError):
                    pass
                cb(j)

        jobs.job_finished.connect(handler)
