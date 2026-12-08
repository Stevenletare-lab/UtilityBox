"""Small dialogs: Smart Drop Zone chooser and a generic confirm helper."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QDialog, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from ..icons import icon
from ..themes.theme import manager
from .common import label


class SmartDropDialog(QDialog):
    """Shows only tools that accept the dropped file types. Nothing runs until the user picks a tool."""

    def __init__(self, files: list[Path], tools: list, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Dropped files")
        self.setModal(True)
        self.chosen: str | None = None
        self.resize(460, 120 + 52 * max(1, len(tools)))
        v = QVBoxLayout(self)
        v.setContentsMargins(20, 18, 20, 18)
        v.setSpacing(10)
        names = ", ".join(f.name for f in files[:3]) + (f" and {len(files) - 3} more" if len(files) > 3 else "")
        v.addWidget(label(f"{len(files)} file(s): {names}", "H2", wrap=True))
        if not tools:
            v.addWidget(label("No tool accepts these file types yet.", "Muted", wrap=True))
        else:
            v.addWidget(label("Choose what to do with them:", "Muted"))
        for t in tools:
            b = QPushButton(f"  {t.name}")
            b.setIcon(icon(t.icon, manager.colors["accent"], 18))
            b.setStyleSheet("text-align:left; padding:10px 12px;")
            b.setToolTip(t.description)
            b.clicked.connect(lambda _=False, tid=t.id: self._pick(tid))
            v.addWidget(b)
        row = QHBoxLayout()
        row.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        v.addLayout(row)

    def _pick(self, tid: str) -> None:
        self.chosen = tid
        self.accept()
