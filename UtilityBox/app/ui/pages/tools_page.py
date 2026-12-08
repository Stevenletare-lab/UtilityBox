"""All Tools (with category chips and search) and Favorites."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QPushButton, QWidget

from ...core.tool_registry import CATEGORIES
from ..widgets.common import ToolCard, label, page_header
from ..widgets.grid import FlowGrid
from .base import BasePage


class ToolsPage(BasePage):
    def __init__(self, win, favorites_only: bool = False):
        self.favorites_only = favorites_only
        self.query = ""
        self.category = "All"
        super().__init__(win)

    def build(self) -> None:
        if self.favorites_only:
            self.lay.addWidget(page_header("Favorites", "Tools you starred. Click the star on any card to change this list."))
        else:
            self.lay.addWidget(page_header("All Tools", "Twenty tools for images, documents, media, developers and files."))
            self.search = QLineEdit(self.query)
            self.search.setPlaceholderText("Filter by name, keyword or description…")
            self.search.textChanged.connect(self._on_query)
            self.lay.addWidget(self.search)
            chips = QHBoxLayout()
            for name in ["All", *CATEGORIES]:
                b = QPushButton(name)
                b.setProperty("chip", True)
                b.setCheckable(True)
                b.setChecked(name == self.category)
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                b.clicked.connect(lambda _=False, n=name: self._set_category(n))
                chips.addWidget(b)
            chips.addStretch(1)
            w = QWidget()
            w.setLayout(chips)
            self.lay.addWidget(w)
        self.grid = FlowGrid()
        self.lay.addWidget(self.grid)
        self.empty = label("", "Muted", wrap=True)
        self.lay.addWidget(self.empty)
        self.lay.addStretch(1)
        self._render()

    def _on_query(self, text: str) -> None:
        self.query = text
        self._render()

    def _set_category(self, name: str) -> None:
        self.category = name
        self.refresh()

    def _render(self) -> None:
        reg, settings = self.win.ctx.registry, self.win.ctx.settings
        if self.favorites_only:
            specs = [reg.get(i) for i in settings.get("favorites") if reg.get(i)]
        else:
            specs = reg.search(self.query)
            if self.category != "All":
                specs = [s for s in specs if s.category == self.category]
        cards = []
        for s in specs:
            c = ToolCard(s, settings.is_favorite(s.id))
            c.activated.connect(self.win.open_tool)
            c.favorite_toggled.connect(self.win.toggle_favorite)
            cards.append(c)
        self.grid.set_items(cards)
        if not specs:
            self.empty.setText("No tools in Favorites yet. Star a tool to pin it here." if self.favorites_only
                               else "No tools match. Try another word.")
        else:
            self.empty.setText("")
