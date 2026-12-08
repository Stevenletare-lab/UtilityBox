"""Recent Activity: local processing history (file names and output paths only, never file contents)."""
from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QHeaderView, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QWidget

from ..widgets.common import label, page_header
from .base import BasePage


class HistoryPage(BasePage):
    def build(self) -> None:
        head = QHBoxLayout()
        head.addWidget(page_header("Recent Activity", "What you processed recently. Stored only on this computer."), 1)
        clear = QPushButton("Clear history")
        clear.setProperty("danger", True)
        clear.clicked.connect(self._clear)
        head.addWidget(clear)
        w = QWidget()
        w.setLayout(head)
        self.lay.addWidget(w)
        hist = self.win.ctx.history
        if hist is None or not hist.enabled:
            self.lay.addWidget(label("History is turned off or unavailable. Turn it on in Settings → Privacy.", "Warn", wrap=True))
            return
        entries = hist.recent(200)
        cols = ["Time", "Tool", "Input", "Output", "Status", "Message"]
        t = QTableWidget(len(entries), len(cols))
        t.setHorizontalHeaderLabels(cols)
        t.verticalHeader().setVisible(False)
        t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        t.setMinimumHeight(360)
        for r, e in enumerate(entries):
            vals = [e.ts.replace("T", " "), e.tool_name, ", ".join(e.inputs[:3]), ", ".join(e.outputs[:1]),
                    e.status, e.message]
            for c, v in enumerate(vals):
                t.setItem(r, c, QTableWidgetItem(v))
        self.lay.addWidget(t, 1)
        if not entries:
            self.lay.addWidget(label("Nothing here yet.", "Muted"))

    def _clear(self) -> None:
        if QMessageBox.question(self, "Clear history", "Delete all processing history on this computer?\n"
                                "Your processed files are not affected.") != QMessageBox.StandardButton.Yes:
            return
        if self.win.ctx.history:
            self.win.ctx.history.clear()
        self.refresh()
