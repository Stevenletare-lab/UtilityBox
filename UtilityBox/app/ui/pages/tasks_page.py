"""Task Center: every job of this session with status, progress, output and cancel."""
from __future__ import annotations

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (QHeaderView, QHBoxLayout, QProgressBar, QPushButton, QTableWidget,
                               QTableWidgetItem, QWidget)

from ...core import platform_utils as pu
from ...core.job_manager import FINISHED, WAITING
from ..widgets.common import label, page_header, status_color
from .base import BasePage

COLS = ["Tool", "Input", "Output", "Progress", "Status", "Details", ""]


class TasksPage(BasePage):
    def __init__(self, win):
        super().__init__(win)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(150)
        self._timer.timeout.connect(self._render)
        win.ctx.jobs.job_updated.connect(self._schedule)

    def _schedule(self, *_) -> None:
        if self.isVisible() and not self._timer.isActive():
            self._timer.start()

    def build(self) -> None:
        head = QHBoxLayout()
        head.addWidget(page_header("Task Center", "Jobs run in the background. The window stays responsive while they work."), 1)
        cancel_all = QPushButton("Cancel all")
        cancel_all.setProperty("danger", True)
        cancel_all.clicked.connect(self.win.ctx.jobs.cancel_all)
        clear = QPushButton("Clear finished")
        clear.clicked.connect(self._clear)
        head.addWidget(cancel_all, 0, Qt.AlignmentFlag.AlignTop)
        head.addWidget(clear, 0, Qt.AlignmentFlag.AlignTop)
        w = QWidget()
        w.setLayout(head)
        self.lay.addWidget(w)
        self.table = QTableWidget(0, len(COLS))
        self.table.setHorizontalHeaderLabels(COLS)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setMinimumHeight(360)
        self.lay.addWidget(self.table, 1)
        self.empty = label("No jobs yet. Run a tool and it will appear here.", "Muted")
        self.lay.addWidget(self.empty)
        self._render()

    def _clear(self) -> None:
        self.win.ctx.jobs.clear_finished()
        self._render()

    def _render(self) -> None:
        if not hasattr(self, "table"):
            return
        jobs = self.win.ctx.jobs.jobs()
        self.table.setRowCount(len(jobs))
        self.empty.setVisible(not jobs)
        for r, j in enumerate(jobs):
            first_in = j.inputs[0].split("/")[-1].split("\\")[-1] if j.inputs else "-"
            if len(j.inputs) > 1:
                first_in += f"  (+{len(j.inputs) - 1})"
            out = str(j.outputs[0].parent) if j.outputs else str(j.output_dir)
            self.table.setItem(r, 0, QTableWidgetItem(j.tool_name))
            self.table.setItem(r, 1, QTableWidgetItem(first_in))
            self.table.setItem(r, 2, QTableWidgetItem(out))
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(int(j.progress * 100))
            bar.setTextVisible(False)
            bar.setMaximumHeight(8)
            self.table.setCellWidget(r, 3, bar)
            st = QTableWidgetItem(j.status)
            st.setForeground(_brush(status_color(j.status)))
            self.table.setItem(r, 4, st)
            self.table.setItem(r, 5, QTableWidgetItem(j.error or j.message))
            cell = QWidget()
            h = QHBoxLayout(cell)
            h.setContentsMargins(4, 0, 4, 0)
            if not j.is_finished:
                b = QPushButton("Cancel")
                b.setProperty("flat", True)
                b.clicked.connect(lambda _=False, jid=j.id: self.win.ctx.jobs.cancel(jid))
                h.addWidget(b)
            elif j.outputs:
                b = QPushButton("Open")
                b.setProperty("flat", True)
                b.clicked.connect(lambda _=False, p=j.outputs[0]: pu.open_path(p.parent))
                h.addWidget(b)
            self.table.setCellWidget(r, 6, cell)
            self.table.setRowHeight(r, 40)

    def refresh(self) -> None:
        self._render()


def _brush(hex_color: str):
    from PySide6.QtGui import QBrush, QColor
    return QBrush(QColor(hex_color))
