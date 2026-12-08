"""Builds an input form from a tool's Param list. Most tools need no custom UI at all."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton,
                               QSpinBox, QVBoxLayout, QWidget)

from ...core.tool_api import Param
from .common import label


def _dialog_filter(exts: tuple[str, ...]) -> str:
    if not exts:
        return "All files (*)"
    return f"Supported files ({' '.join('*.' + e for e in exts)});;All files (*)"


class FileList(QWidget):
    changed = Signal()

    def __init__(self, filters: tuple[str, ...], file_info: Callable[[Path], str] | None = None):
        super().__init__()
        self.filters = filters
        self.file_info = file_info
        self.setAcceptDrops(True)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        self.list = QListWidget()
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.list.setMinimumHeight(120)
        self.list.setAcceptDrops(False)  # drops are handled by this widget
        v.addWidget(self.list)
        row = QHBoxLayout()
        self.buttons = {}
        for key, text in [("add", "Add…"), ("remove", "Remove"), ("up", "Up"), ("down", "Down"), ("clear", "Clear")]:
            b = QPushButton(text)
            b.setProperty("flat", key != "add")
            b.clicked.connect(getattr(self, "_" + key))
            self.buttons[key] = b
            row.addWidget(b)
        row.addStretch(1)
        self.count = label("", "Muted")
        row.addWidget(self.count)
        v.addLayout(row)

    # ---- values ----
    def paths(self) -> list[Path]:
        return [Path(self.list.item(i).data(Qt.ItemDataRole.UserRole)) for i in range(self.list.count())]

    def set_paths(self, paths: list[Path]) -> None:
        self.list.clear()
        self._add(paths)

    # ---- editing ----
    def _accepts(self, p: Path) -> bool:
        return p.is_file() and (not self.filters or p.suffix.lower().lstrip(".") in self.filters)

    def _add(self, paths: list[Path]) -> None:
        existing = {str(p) for p in self.paths()}
        rejected = 0
        for p in paths:
            if str(p) in existing:
                continue
            if not self._accepts(p):
                rejected += 1
                continue
            existing.add(str(p))
            text = p.name + (f"   · {self.file_info(p)}" if self.file_info else "")
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, str(p))
            item.setToolTip(str(p))
            self.list.addItem(item)
        self._update()
        if rejected:
            self.count.setToolTip(f"{rejected} file(s) skipped: unsupported type or not a file")
        self.changed.emit()

    def _update(self) -> None:
        n = self.list.count()
        self.count.setText(f"{n} file{'s' if n != 1 else ''}")

    def _add_dialog(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Choose files", "", _dialog_filter(self.filters))
        self._add([Path(f) for f in files])

    def _remove(self) -> None:
        for it in self.list.selectedItems():
            self.list.takeItem(self.list.row(it))
        self._update()
        self.changed.emit()

    def _move(self, delta: int) -> None:
        rows = sorted({self.list.row(i) for i in self.list.selectedItems()})
        if not rows:
            return
        new_rows = []
        for r in (rows if delta < 0 else reversed(rows)):
            t = r + delta
            if 0 <= t < self.list.count() and t not in new_rows:
                item = self.list.takeItem(r)
                self.list.insertItem(t, item)
                item.setSelected(True)
                new_rows.append(t)
        self.changed.emit()

    def _up(self) -> None:
        self._move(-1)

    def _down(self) -> None:
        self._move(1)

    def _clear(self) -> None:
        self.list.clear()
        self._update()
        self.changed.emit()

    # ---- drag & drop from the file manager ----
    def dragEnterEvent(self, e) -> None:  # noqa: N802
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e) -> None:  # noqa: N802
        self._add([Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()])
        e.acceptProposedAction()


class PathPicker(QWidget):
    changed = Signal()

    def __init__(self, folder: bool, filters: tuple[str, ...]):
        super().__init__()
        self.folder, self.filters = folder, filters
        self._path: Path | None = None
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        self.edit = QLineEdit()
        self.edit.setReadOnly(True)
        self.edit.setPlaceholderText("Not selected")
        h.addWidget(self.edit, 1)
        b = QPushButton("Browse…")
        b.clicked.connect(self._browse)
        h.addWidget(b)

    def _browse(self) -> None:
        if self.folder:
            d = QFileDialog.getExistingDirectory(self, "Choose folder", str(self._path or Path.home()))
            p = Path(d) if d else None
        else:
            f, _ = QFileDialog.getOpenFileName(self, "Choose file", "", _dialog_filter(self.filters))
            p = Path(f) if f else None
        if p:
            self.set_path(p)
            self.changed.emit()

    def path(self) -> Path | None:
        return self._path

    def set_path(self, p: Path | None) -> None:
        self._path = p
        self.edit.setText(str(p) if p else "")


class ParamForm(QWidget):
    changed = Signal()

    def __init__(self, params: list[Param], file_info: Callable[[Path], str] | None = None):
        super().__init__()
        self.params = {p.key: p for p in params}
        self.widgets: dict[str, QWidget] = {}
        self.rows: dict[str, QWidget] = {}
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(12)
        for p in params:
            row = QWidget()
            rv = QVBoxLayout(row)
            rv.setContentsMargins(0, 0, 0, 0)
            rv.setSpacing(4)
            if p.kind != "bool":  # checkboxes carry their own label text
                rv.addWidget(label(p.label, "H3"))
            w = self._make(p, file_info)
            self.widgets[p.key] = w
            rv.addWidget(w)
            if p.help:
                rv.addWidget(label(p.help, "Muted", wrap=True))
            v.addWidget(row)
            self.rows[p.key] = row
        v.addStretch(1)
        self._apply_visibility()

    # ---- construction ----
    def _make(self, p: Param, file_info) -> QWidget:
        if p.kind == "files":
            w = FileList(p.filters, file_info)
            w.changed.connect(self._on_change)
            return w
        if p.kind in ("file", "folder"):
            w = PathPicker(p.kind == "folder", p.filters)
            w.changed.connect(self._on_change)
            return w
        if p.kind == "text":
            w = QLineEdit(str(p.default or ""))
            w.textChanged.connect(self._on_change)
            return w
        if p.kind == "multiline":
            w = QPlainTextEdit(str(p.default or ""))
            w.setMinimumHeight(120)
            w.setPlaceholderText("Paste text here")
            w.textChanged.connect(self._on_change)
            return w
        if p.kind == "int":
            w = QSpinBox()
            w.setRange(int(p.min if p.min is not None else 0), int(p.max if p.max is not None else 10**9))
            w.setValue(int(p.default or 0))
            w.valueChanged.connect(self._on_change)
            return w
        if p.kind == "float":
            w = QDoubleSpinBox()
            w.setDecimals(2)
            w.setRange(float(p.min or 0), float(p.max if p.max is not None else 1e9))
            w.setValue(float(p.default or 0))
            w.valueChanged.connect(self._on_change)
            return w
        if p.kind == "bool":
            w = QCheckBox(p.label)
            w.setChecked(bool(p.default))
            w.toggled.connect(self._on_change)
            return w
        # choice
        w = QComboBox()
        if p.parent is None:
            w.addItems(list(p.choices or []))
            if p.default is not None:
                w.setCurrentText(str(p.default))
        else:
            # the parent param must come earlier in the list; its value decides the choices here
            self._fill_dependent(w, p, self._get_parent_value(p.parent))
        w.currentTextChanged.connect(self._on_change)
        return w

    def _fill_dependent(self, w: QComboBox, p: Param, parent_value: str) -> None:
        choices = p.choices.get(parent_value, []) if isinstance(p.choices, dict) else list(p.choices or [])
        cur = w.currentText()
        w.blockSignals(True)
        w.clear()
        w.addItems(choices)
        if cur in choices:
            w.setCurrentText(cur)
        w.blockSignals(False)

    def _get_parent_value(self, key: str) -> str:
        w = self.widgets.get(key)
        if isinstance(w, QComboBox):
            return w.currentText()
        return ""

    # ---- behaviour ----
    def _on_change(self, *_) -> None:
        for key, p in self.params.items():
            if p.parent and isinstance(self.widgets.get(key), QComboBox):
                self._fill_dependent(self.widgets[key], p, self._get_parent_value(p.parent))
        self._apply_visibility()
        self.changed.emit()

    def _apply_visibility(self) -> None:
        for key, p in self.params.items():
            ok = True
            for k, want in (p.show_if or {}).items():
                cur = self.get(k)
                ok = ok and (cur in want if isinstance(want, list) else cur == want)
            if key in self.rows:
                self.rows[key].setVisible(ok)

    def get(self, key: str) -> Any:
        p = self.params[key]
        w = self.widgets[key]
        if p.kind == "files":
            return w.paths()
        if p.kind in ("file", "folder"):
            return w.path()
        if p.kind == "text":
            return w.text()
        if p.kind == "multiline":
            return w.toPlainText()
        if p.kind == "int":
            return w.value()
        if p.kind == "float":
            return w.value()
        if p.kind == "bool":
            return w.isChecked()
        return w.currentText()

    def values(self) -> dict[str, Any]:
        return {k: self.get(k) for k in self.params}

    def set_value(self, key: str, value: Any) -> None:
        p, w = self.params[key], self.widgets[key]
        if p.kind == "files":
            w.set_paths(list(value))
        elif p.kind in ("file", "folder"):
            w.set_path(value)
        elif isinstance(w, QComboBox):
            w.setCurrentText(str(value))
        elif isinstance(w, QCheckBox):
            w.setChecked(bool(value))
        elif isinstance(w, QPlainTextEdit):
            w.setPlainText(str(value))
        elif isinstance(w, QLineEdit):
            w.setText(str(value))
        elif isinstance(w, (QSpinBox, QDoubleSpinBox)):
            w.setValue(value)

    def first_input_param(self) -> Param | None:
        for p in self.params.values():
            if p.kind in ("files", "file"):
                return p
        return None
