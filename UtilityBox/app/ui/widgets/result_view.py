"""Shows a ToolResult: status, per-item results with Open buttons, tables, text, HTML, swatches, preview."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
                               QPlainTextEdit, QPushButton, QTableWidget, QTableWidgetItem, QTextBrowser,
                               QVBoxLayout, QWidget)

from ...core import platform_utils as pu
from ...core.tool_api import ToolResult
from ..icons import icon
from ..themes.theme import manager
from .common import clear_layout, label


def _copy(text: str) -> None:
    QGuiApplication.clipboard().setText(text)


def _contrast(hex_color: str) -> str:
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return "#000000" if (r * 299 + g * 587 + b * 114) / 1000 > 150 else "#FFFFFF"


class ResultView(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(0, 0, 0, 0)
        self.v.setSpacing(14)
        self.clear()

    def clear(self, hint: str = "Results appear here after the tool runs.") -> None:
        clear_layout(self.v)
        self.v.addWidget(label(hint, "Muted", wrap=True))
        self.v.addStretch(1)

    def _reset(self) -> None:
        clear_layout(self.v)

    def set_error(self, message: str) -> None:
        self._reset()
        box = QFrame()
        box.setObjectName("Banner")
        h = QHBoxLayout(box)
        ic = QLabel()
        ic.setPixmap(icon("alert", manager.colors["danger"], 20).pixmap(20, 20))
        h.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)
        h.addWidget(label(message, "Bad", wrap=True), 1)
        self.v.addWidget(box)
        self.v.addStretch(1)

    def set_result(self, res: ToolResult, output_dir: Path | None = None) -> None:
        self._reset()
        ok_color = manager.colors["success"]
        if res.message:
            self.v.addWidget(label(res.message, "H2", wrap=True))
        if res.preview_png:
            pm = QPixmap()
            pm.loadFromData(res.preview_png)
            pl = QLabel()
            pl.setPixmap(pm.scaled(280, 280, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            pl.setAlignment(Qt.AlignmentFlag.AlignLeft)
            self.v.addWidget(pl)
        for it in res.items:
            row = QFrame()
            row.setObjectName("Panel")
            h = QHBoxLayout(row)
            h.setContentsMargins(12, 10, 12, 10)
            ic = QLabel()
            name = "check" if it.ok else "alert"
            ic.setPixmap(icon(name, ok_color if it.ok else manager.colors["danger"], 18).pixmap(18, 18))
            h.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)
            col = QVBoxLayout()
            col.setSpacing(2)
            col.addWidget(label(it.name, "H3", wrap=True))
            if it.message:
                col.addWidget(label(it.message, "Bad" if not it.ok else "Muted", wrap=True))
            if it.outputs:
                out = it.outputs[0]
                col.addWidget(label(str(out), "Muted", wrap=True))
            h.addLayout(col, 1)
            if it.outputs:
                btns = QVBoxLayout()
                b1 = QPushButton("Open")
                b1.setProperty("flat", True)
                b1.clicked.connect(lambda _=False, p=it.outputs[0]: pu.open_path(p))
                b2 = QPushButton("Folder")
                b2.setProperty("flat", True)
                b2.clicked.connect(lambda _=False, p=it.outputs[0]: pu.open_path(p.parent))
                btns.addWidget(b1)
                btns.addWidget(b2)
                h.addLayout(btns)
            self.v.addWidget(row)
        if output_dir and res.outputs:
            self.v.addWidget(label(f"Saved to: {output_dir}", "Muted", wrap=True))
        for t in res.tables:
            self.v.addWidget(label(t.title, "H3"))
            tbl = QTableWidget(len(t.rows), len(t.headers))
            tbl.setHorizontalHeaderLabels(t.headers)
            tbl.verticalHeader().setVisible(False)
            tbl.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            tbl.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            for r, row in enumerate(t.rows):
                for c, val in enumerate(row):
                    tbl.setItem(r, c, QTableWidgetItem(val))
            tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            tbl.setMinimumHeight(min(360, 40 + 28 * max(1, len(t.rows))))
            self.v.addWidget(tbl)
        if res.swatches:
            self.v.addWidget(label("Palette", "H3"))
            grid = QGridLayout()
            grid.setSpacing(8)
            for i, (hx, text) in enumerate(res.swatches):
                b = QPushButton(text)
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                b.setToolTip("Click to copy HEX")
                b.setStyleSheet(f"background:{hx}; color:{_contrast(hx)}; border:1px solid {manager.colors['border']};"
                                f"border-radius:8px; padding:10px; text-align:left; font-family: monospace;")
                b.clicked.connect(lambda _=False, h=hx: _copy(h))
                grid.addWidget(b, i // 2, i % 2)
            self.v.addLayout(grid)
        if res.html:
            br = QTextBrowser()
            br.setHtml(res.html)
            br.setMinimumHeight(260)
            self.v.addWidget(br)
        if res.text:
            tb = QPlainTextEdit(res.text)
            tb.setReadOnly(True)
            tb.setMinimumHeight(140)
            self.v.addWidget(tb)
            cp = QPushButton("Copy text")
            cp.setMaximumWidth(140)
            cp.clicked.connect(lambda: _copy(res.text))
            self.v.addWidget(cp, 0, Qt.AlignmentFlag.AlignLeft)
        self.v.addStretch(1)
