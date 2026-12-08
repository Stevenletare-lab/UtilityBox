"""Duplicate File Finder. Finds groups; the user ticks what to move. Nothing is ever deleted."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QFileDialog, QHBoxLayout, QListWidget, QMessageBox, QPushButton,
                               QSpinBox, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget, QFrame)

from ...core import platform_utils as pu
from ...core.file_manager import move_unique
from ...core.tool_api import ItemResult, ToolContext, ToolResult
from ...core.util import human_size
from ...tools.files.duplicates import run_scan
from ..widgets.common import label, page_header
from .base import BasePage

ROLE_PATH = Qt.ItemDataRole.UserRole


class DuplicatesPage(BasePage):
    stateful = True

    def __init__(self, win, spec):
        self.spec = spec
        self.folders: list[Path] = []
        self.groups = []
        self.job = None
        super().__init__(win)

    def build(self) -> None:
        self.lay.addWidget(page_header("Duplicate File Finder",
                                       "Files are compared by full SHA-256 content. You decide what to do with each copy."))
        panel = QFrame()
        panel.setObjectName("Panel")
        pv = QVBoxLayout(panel)
        pv.setContentsMargins(16, 14, 16, 14)
        self.folder_list = QListWidget()
        self.folder_list.setMaximumHeight(110)
        self.folder_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        for f in self.folders:
            self.folder_list.addItem(str(f))
        pv.addWidget(self.folder_list)
        row = QHBoxLayout()
        add = QPushButton("Add folder…")
        add.clicked.connect(self._add_folder)
        rem = QPushButton("Remove selected")
        rem.setProperty("flat", True)
        rem.clicked.connect(self._remove_folder)
        row.addWidget(add)
        row.addWidget(rem)
        row.addWidget(label("Ignore files smaller than (KB):", "Muted"))
        self.min_kb = QSpinBox()
        self.min_kb.setRange(0, 1_000_000)
        self.min_kb.setValue(1)
        row.addWidget(self.min_kb)
        row.addStretch(1)
        self.scan_btn = QPushButton("Scan for duplicates")
        self.scan_btn.setProperty("primary", True)
        self.scan_btn.clicked.connect(self._scan)
        row.addWidget(self.scan_btn)
        pv.addLayout(row)
        self.lay.addWidget(panel)

        self.status = label("Add one or more folders, then scan.", "Muted", wrap=True)
        self.lay.addWidget(self.status)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Group / file", "Size", "Folder"])
        self.tree.setColumnWidth(0, 420)
        self.tree.setMinimumHeight(340)
        self.tree.itemDoubleClicked.connect(self._open_item)
        self.lay.addWidget(self.tree, 1)

        act = QHBoxLayout()
        sel_extra = QPushButton("Tick all but the first copy in each group")
        sel_extra.setProperty("flat", True)
        sel_extra.clicked.connect(self._tick_extras)
        untick = QPushButton("Untick all")
        untick.setProperty("flat", True)
        untick.clicked.connect(lambda: self._set_all(False))
        act.addWidget(sel_extra)
        act.addWidget(untick)
        act.addStretch(1)
        self.move_btn = QPushButton("Move ticked files to a review folder…")
        self.move_btn.setProperty("primary", True)
        self.move_btn.clicked.connect(self._move)
        act.addWidget(self.move_btn)
        self.lay.addLayout(act)
        self._refresh_buttons()
        self._render()

    def restyle(self) -> None:
        pass

    # ----- folders -----
    def _add_folder(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Choose a folder to scan")
        if d and Path(d) not in self.folders:
            self.folders.append(Path(d))
            self.folder_list.addItem(d)

    def _remove_folder(self) -> None:
        for it in self.folder_list.selectedItems():
            p = Path(it.text())
            self.folders = [f for f in self.folders if f != p]
            self.folder_list.takeItem(self.folder_list.row(it))

    # ----- scan -----
    def _scan(self) -> None:
        if not self.folders:
            self.win.toast("Add a folder first.", "warn")
            return
        min_bytes = self.min_kb.value() * 1024
        folders = list(self.folders)
        self.job = self.win.ctx.jobs.submit_fn(self.spec.id, "Duplicate scan", [str(f) for f in folders],
                                               self.win.ctx.settings.output_dir, None,
                                               lambda ctx: run_scan(folders, min_bytes, ctx))
        self.scan_btn.setEnabled(False)
        self.status.setText("Scanning… this can take a while for large folders. You can keep working.")
        self.watch(self.job, self._scan_done)

    def _scan_done(self, j) -> None:
        self.scan_btn.setEnabled(True)
        if j.result and j.result.data:
            self.groups, skipped = j.result.data
            msg = j.result.message
            if skipped:
                msg += f" · {len(skipped)} item(s) could not be read (e.g. permissions)"
            self.status.setText(msg)
        else:
            self.groups = []
            self.status.setText(j.error or "Scan did not complete.")
        self._render()

    def _render(self) -> None:
        if not hasattr(self, "tree"):
            return
        self.tree.clear()
        for gi, g in enumerate(self.groups, 1):
            top = QTreeWidgetItem([f"Group {gi}: {len(g.files)} identical files", human_size(g.size), f"hash {g.digest[:12]}…"])
            top.setFlags(top.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
            self.tree.addTopLevelItem(top)
            for p in g.files:
                child = QTreeWidgetItem([p.name, human_size(g.size), str(p.parent)])
                child.setFlags(child.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                child.setCheckState(0, Qt.CheckState.Unchecked)
                child.setData(0, ROLE_PATH, str(p))
                child.setToolTip(0, str(p))
                top.addChild(child)
            top.setExpanded(gi <= 5)
        if not self.groups and hasattr(self, "status") and self.status.text() == "":
            self.status.setText("No duplicates found.")
        self._refresh_buttons()

    def _children(self):
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            for c in range(top.childCount()):
                yield top.child(c)

    def _set_all(self, on: bool) -> None:
        for ch in self._children():
            ch.setCheckState(0, Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
        self._refresh_buttons()

    def _tick_extras(self) -> None:
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            for c in range(top.childCount()):
                top.child(c).setCheckState(0, Qt.CheckState.Unchecked if c == 0 else Qt.CheckState.Checked)
        self._refresh_buttons()

    def _ticked(self) -> list[Path]:
        return [Path(ch.data(0, ROLE_PATH)) for ch in self._children() if ch.checkState(0) == Qt.CheckState.Checked]

    def _refresh_buttons(self) -> None:
        if hasattr(self, "move_btn"):
            self.move_btn.setEnabled(bool(self._ticked()) and not (self.job and not self.job.is_finished))

    def _open_item(self, item: QTreeWidgetItem, _col: int) -> None:
        if (path := item.data(0, ROLE_PATH)):
            pu.open_path(Path(path).parent)

    # ----- move (never delete) -----
    def _move(self) -> None:
        files = self._ticked()
        if not files:
            return
        dest_s = QFileDialog.getExistingDirectory(self, "Choose the review folder (files are moved here, not deleted)")
        if not dest_s:
            return
        dest = Path(dest_s)
        if QMessageBox.question(self, "Move duplicates",
                                f"Move {len(files)} file(s) to:\n{dest}\n\nNothing is deleted. "
                                "Names that already exist there are kept by adding a number.") \
                != QMessageBox.StandardButton.Yes:
            return

        def work(ctx: ToolContext) -> ToolResult:
            items = []
            for n, f in enumerate(files):
                ctx.check_cancel()
                ctx.progress(n / len(files), f"Moving {f.name}")
                try:
                    new = move_unique(f, dest)
                    items.append(ItemResult(f.name, True, f"moved to {new}", [new]))
                except OSError as e:
                    items.append(ItemResult(f.name, False, f"could not move: {e.strerror or e}"))
            return ToolResult(items=items, message=f"Moved {sum(i.ok for i in items)} of {len(items)} file(s)")

        self.job = self.win.ctx.jobs.submit_fn(self.spec.id, "Move duplicates", [str(f) for f in files],
                                               dest, None, work)
        self.move_btn.setEnabled(False)
        self.watch(self.job, self._moved)

    def _moved(self, j) -> None:
        if j.result:
            self.status.setText(j.result.message)
            self.win.toast(j.result.message, "ok" if not j.result.failed else "warn")
        else:
            self.win.toast(j.error or "Move did not complete", "error")
        self.scan_btn.setEnabled(True)
        self._scan_refresh_hint()

    def _scan_refresh_hint(self) -> None:
        self.status.setText(self.status.text() + " · Scan again to refresh the list.")
        self._refresh_buttons()
