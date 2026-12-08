from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ...core import platform_utils as pu
from ...core.tool_registry import CATEGORIES, CATEGORY_ICONS
from ..icons import icon
from ..themes.theme import manager
from ..widgets.common import DropZone, ToolCard, label, page_header, section, status_color
from ..widgets.grid import FlowGrid
from .base import BasePage


class Dashboard(BasePage):
    def build(self) -> None:
        ctx, reg = self.win.ctx, self.win.ctx.registry
        self.lay.addWidget(page_header("Welcome to UtilityBox", "Your Everyday Desktop Toolkit. Everything runs on this computer."))

        search = QPushButton("   Search tools and commands…        Ctrl+K")
        search.setObjectName("SearchBtn")
        search.setIcon(icon("search", manager.colors["text2"], 16))
        search.setCursor(Qt.CursorShape.PointingHandCursor)
        search.clicked.connect(self.win.open_palette)
        self.lay.addWidget(search)

        actions = QHBoxLayout()
        for text, fn, ic in [("Task Center", lambda: self.win.navigate("tasks"), "activity"),
                             ("Workflow Recipes", lambda: self.win.navigate("recipes"), "workflow"),
                             ("Open output folder", lambda: pu.open_path(ctx.settings.output_dir), "folder-open")]:
            b = QPushButton(text)
            b.setIcon(icon(ic, manager.colors["text"], 16))
            b.clicked.connect(fn)
            actions.addWidget(b)
        actions.addStretch(1)
        self.lay.addLayout(actions)

        drop = DropZone("Drop images, PDFs, audio or video files here to see which tools can handle them.")
        drop.files_dropped.connect(self.win.smart_drop)
        self.lay.addWidget(drop)

        favs = [reg.get(i) for i in ctx.settings.get("favorites") if reg.get(i)]
        self.lay.addWidget(section("Favorites"))
        if favs:
            self.lay.addWidget(self._grid(favs))
        else:
            self.lay.addWidget(label("Star a tool to pin it here.", "Muted"))

        recent = [reg.get(i) for i in ctx.settings.get("recent_tools") if reg.get(i)][:4]
        if recent:
            self.lay.addWidget(section("Recently used"))
            self.lay.addWidget(self._grid(recent))

        self.lay.addWidget(section("Categories"))
        cats = QHBoxLayout()
        for cat in CATEGORIES:
            n = len(reg.by_category()[cat])
            b = QPushButton(f"  {cat}   {n}")
            b.setIcon(icon(CATEGORY_ICONS[cat], manager.colors["accent"], 18))
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, c=cat: self.win.open_all_tools(c))
            cats.addWidget(b)
        cats.addStretch(1)
        wrap = QWidget()
        wrap.setLayout(cats)
        self.lay.addWidget(wrap)

        self.lay.addWidget(section("Recent processing jobs"))
        jobs = ctx.jobs.jobs()[:5]
        if not jobs:
            self.lay.addWidget(label("No jobs yet in this session. Run a tool to see it here.", "Muted", wrap=True))
        for j in jobs:
            row = QFrame()
            row.setObjectName("Panel")
            h = QHBoxLayout(row)
            h.setContentsMargins(14, 8, 14, 8)
            h.addWidget(label(j.tool_name, "H3"))
            h.addStretch(1)
            st = label(j.status, "")
            st.setStyleSheet(f"color:{status_color(j.status)}; font-weight:600;")
            h.addWidget(st)
            self.lay.addWidget(row)
        self.lay.addStretch(1)

    def _grid(self, specs) -> FlowGrid:
        g = FlowGrid()
        cards = []
        for s in specs:
            c = ToolCard(s, self.win.ctx.settings.is_favorite(s.id))
            c.activated.connect(self.win.open_tool)
            c.favorite_toggled.connect(self.win.toggle_favorite)
            cards.append(c)
        g.set_items(cards)
        return g
