"""Ctrl+K command palette: search tools and jump to app sections. Keyboard-first."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QDialog, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout

from ..core.tool_registry import ToolRegistry
from .icons import icon
from .themes.theme import manager

# (title, subtitle, key) - keys beginning with "nav:" are app sections
COMMANDS = [
    ("Dashboard", "Go to the start page", "nav:dashboard"),
    ("Task Center", "Running, waiting and finished jobs", "nav:tasks"),
    ("Recent Activity", "Processing history", "nav:history"),
    ("Workflow Recipes", "Chain image steps into one run", "nav:recipes"),
    ("Settings", "Theme, output folder, FFmpeg", "nav:settings"),
    ("About UtilityBox", "Version and license", "nav:about"),
]


class CommandPalette(QDialog):
    def __init__(self, registry: ToolRegistry, favorites: list[str], recent: list[str], parent=None):
        super().__init__(parent)
        self.registry, self.favorites, self.recent = registry, favorites, recent
        self.chosen: str | None = None
        self.setWindowTitle("Search")
        self.setModal(True)
        self.resize(560, 440)
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 14, 14, 14)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("Search tools and commands…")
        self.edit.textChanged.connect(self._fill)
        self.edit.returnPressed.connect(self._accept_current)
        v.addWidget(self.edit)
        self.list = QListWidget()
        self.list.itemActivated.connect(lambda *_: self._accept_current())
        v.addWidget(self.list, 1)
        self._fill("")
        self.edit.setFocus()

    def _entries(self, query: str) -> list[tuple[str, str, str, str]]:
        """(key, title, subtitle, icon_name)"""
        out: list[tuple[str, str, str, str]] = []
        if not query.strip():
            ordered = [i for i in self.recent + self.favorites if self.registry.get(i)]
            seen: list[str] = []
            for tid in ordered:
                if tid not in seen:
                    seen.append(tid)
            for tid in seen[:6]:
                t = self.registry.get(tid)
                out.append((tid, t.name, "Recent / favorite · " + t.category, t.icon))
        for t in self.registry.search(query):
            if all(t.id != o[0] for o in out):
                out.append((t.id, t.name, f"{t.category} · {t.description}", t.icon))
        q = query.lower().split()
        for title, sub, key in COMMANDS:
            if not q or all(w in (title + " " + sub).lower() for w in q):
                out.append((key, title, sub, "settings" if "Settings" in title else "grid"))
        return out

    def _fill(self, text: str) -> None:
        self.list.clear()
        color = manager.colors["accent"]
        for key, title, sub, ic in self._entries(text):
            it = QListWidgetItem(icon(ic, color, 18), f"{title}\n{sub}")
            it.setData(Qt.ItemDataRole.UserRole, key)
            self.list.addItem(it)
        if self.list.count():
            self.list.setCurrentRow(0)

    def _accept_current(self) -> None:
        it = self.list.currentItem()
        if it:
            self.chosen = it.data(Qt.ItemDataRole.UserRole)
            self.accept()

    def keyPressEvent(self, e: QKeyEvent) -> None:  # noqa: N802
        if e.key() == Qt.Key.Key_Down:
            self.list.setCurrentRow(min(self.list.currentRow() + 1, self.list.count() - 1))
        elif e.key() == Qt.Key.Key_Up:
            self.list.setCurrentRow(max(self.list.currentRow() - 1, 0))
        elif e.key() == Qt.Key.Key_Escape:
            self.reject()
        else:
            super().keyPressEvent(e)
