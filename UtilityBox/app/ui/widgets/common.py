"""Reusable widgets: cards, tool cards, toasts, drop zone, page header."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from ..icons import icon
from ..themes.theme import manager


def clear_layout(layout) -> None:
    """Remove and destroy everything in a layout. Widgets are hidden and detached at once, so an old
    row can never stay visible on top of the new one while Qt waits to delete it."""
    while layout.count():
        item = layout.takeAt(0)
        if (w := item.widget()) is not None:
            w.hide()
            w.setParent(None)
            w.deleteLater()
        elif (sub := item.layout()) is not None:
            clear_layout(sub)


def label(text: str, obj: str = "", wrap: bool = False) -> QLabel:
    lab = QLabel(text)
    if obj:
        lab.setObjectName(obj)
    lab.setWordWrap(wrap)
    lab.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return lab


def page_header(title: str, subtitle: str = "") -> QWidget:
    w = QWidget()
    v = QVBoxLayout(w)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(2)
    v.addWidget(label(title, "H1"))
    if subtitle:
        v.addWidget(label(subtitle, "Muted", wrap=True))
    return w


def section(title: str) -> QLabel:
    return label(title, "H2")


class Card(QFrame):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Card")


class ToolCard(QFrame):
    activated = Signal(str)
    favorite_toggled = Signal(str)

    def __init__(self, spec, is_favorite: bool, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.spec = spec
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(240, 120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setToolTip(spec.description)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 14, 14)
        root.setSpacing(8)
        top = QHBoxLayout()
        ic = QLabel()
        ic.setObjectName("IconBox")
        ic.setFixedSize(40, 40)
        ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ic.setPixmap(icon(spec.icon, manager.colors["accent"], 22).pixmap(22, 22))
        ic.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        top.addWidget(ic)
        top.addStretch(1)
        star = QPushButton()
        star.setProperty("star", True)
        star.setCursor(Qt.CursorShape.PointingHandCursor)
        star.setToolTip("Remove from favorites" if is_favorite else "Add to favorites")
        color = manager.colors["warn"] if is_favorite else manager.colors["text2"]
        star.setIcon(icon("star", color, 18))
        star.setFixedSize(30, 30)
        star.clicked.connect(lambda: self.favorite_toggled.emit(spec.id))
        top.addWidget(star)
        root.addLayout(top)
        name = label(spec.name, "H3")
        name.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        desc = label(spec.description, "Muted", wrap=True)
        desc.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        root.addWidget(name)
        root.addWidget(desc)
        root.addStretch(1)

    def mouseReleaseEvent(self, e) -> None:  # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton:
            self.activated.emit(self.spec.id)
        super().mouseReleaseEvent(e)


class Toast(QFrame):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("Toast")
        self.lab = label("", wrap=True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.addWidget(self.lab)
        self.setMaximumWidth(420)
        self.hide()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

    def show_message(self, text: str, kind: str = "info") -> None:
        colors = {"info": manager.colors["text"], "ok": manager.colors["success"],
                  "error": manager.colors["danger"], "warn": manager.colors["warn"]}
        self.lab.setText(text)
        self.lab.setStyleSheet(f"color: {colors.get(kind, colors['info'])};")
        self.adjustSize()
        p = self.parentWidget()
        if p:
            self.move(p.width() - self.width() - 20, p.height() - self.height() - 20)
        self.show()
        self.raise_()
        self._timer.start(4000 if kind != "error" else 7000)


class DropZone(QFrame):
    files_dropped = Signal(list)

    def __init__(self, text: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Banner")
        self.setAcceptDrops(True)
        self.setMinimumHeight(84)
        lay = QVBoxLayout(self)
        lab = label(text, "Muted", wrap=True)
        lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lab)

    def dragEnterEvent(self, e) -> None:  # noqa: N802
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e) -> None:  # noqa: N802
        paths = [Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()]
        paths = [p for p in paths if p.exists()]
        if paths:
            self.files_dropped.emit(paths)
        e.acceptProposedAction()


def status_color(status: str) -> str:
    return {"Completed": manager.colors["success"], "Failed": manager.colors["danger"],
            "Cancelled": manager.colors["warn"], "Processing": manager.colors["accent"]}.get(status, manager.colors["text2"])
