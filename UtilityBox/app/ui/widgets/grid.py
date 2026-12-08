"""Responsive card grid: re-flows its children when the window width changes."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QWidget

MIN_CARD = 250


class FlowGrid(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._items: list[QWidget] = []
        self._cols = 0
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(14)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)

    def set_items(self, items: list[QWidget]) -> None:
        while self.grid.count():
            self.grid.takeAt(0)
        for w in self._items:
            w.hide()
            w.setParent(None)
            w.deleteLater()
        self._items = list(items)
        for w in self._items:
            w.setParent(self)
        self._cols = 0
        self._relayout()

    def resizeEvent(self, e) -> None:  # noqa: N802
        super().resizeEvent(e)
        self._relayout()

    def _relayout(self) -> None:
        cols = max(1, self.width() // (MIN_CARD + 14)) if self.width() > 0 else 3
        if cols == self._cols and self.grid.count() == len(self._items):
            return
        self._cols = cols
        while self.grid.count():
            self.grid.takeAt(0)
        for i, w in enumerate(self._items):
            self.grid.addWidget(w, i // cols, i % cols)
            w.show()
        for c in range(cols):
            self.grid.setColumnStretch(c, 1)
