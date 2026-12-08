"""Batch Renamer: preview every new name, block conflicts, confirm, apply, and undo the last batch."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QHeaderView,
                               QLineEdit, QMessageBox, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout)

from ...core.tool_api import ToolError
from ...tools.files import batch_renamer as br
from ..widgets.common import label, page_header
from .base import BasePage

STATUS_COLOR = {"OK": "success", "Unchanged": "text2", "Conflict": "danger", "Invalid": "danger"}


class RenamerPage(BasePage):
    stateful = True

    def __init__(self, win, spec):
        self.spec = spec
        self.files: list[Path] = []
        self.plan: list[br.PlanItem] = []
        self.job = None
        super().__init__(win)

    def build(self) -> None:
        self.lay.addWidget(page_header("Batch Renamer", "Preview every new name first. Nothing changes until you confirm."))
        top = QHBoxLayout()
        for text, fn in [("Add files…", self._add_files), ("Add folder contents…", self._add_folder),
                         ("Clear list", self._clear)]:
            b = QPushButton(text)
            b.setProperty("flat", text != "Add files…")
            b.clicked.connect(fn)
            top.addWidget(b)
        top.addStretch(1)
        self.lay.addLayout(top)

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(10)
        self.ed = {}
        fields = [("prefix", "Prefix", ""), ("suffix", "Suffix", ""), ("find", "Find", ""), ("replace", "Replace with", "")]
        for i, (k, lab, ph) in enumerate(fields):
            grid.addWidget(label(lab, "H3"), 0, i)
            e = QLineEdit()
            e.setPlaceholderText(ph)
            e.textChanged.connect(self._recompute)
            self.ed[k] = e
            grid.addWidget(e, 1, i)
        self.numbering = QComboBox()
        self.numbering.addItems(["None", "Prefix", "Suffix", "Replace name"])
        self.numbering.currentTextChanged.connect(self._recompute)
        grid.addWidget(label("Numbering", "H3"), 2, 0)
        grid.addWidget(self.numbering, 3, 0)
        self.sp = {}
        for i, (k, lab, lo, hi, val) in enumerate([("start", "Start", 0, 10**6, 1), ("step", "Step", 1, 10**4, 1),
                                                   ("padding", "Digits", 0, 9, 3)], start=1):
            grid.addWidget(label(lab, "H3"), 2, i)
            s = QSpinBox()
            s.setRange(lo, hi)
            s.setValue(val)
            s.valueChanged.connect(self._recompute)
            self.sp[k] = s
            grid.addWidget(s, 3, i)
        self.sep = QLineEdit("_")
        self.sep.setMaximumWidth(60)
        self.sep.textChanged.connect(self._recompute)
        grid.addWidget(label("Separator", "H3"), 2, 4)
        grid.addWidget(self.sep, 3, 4)
        self.keep_ext = QCheckBox("Keep extension")
        self.keep_ext.setChecked(True)
        self.keep_ext.toggled.connect(self._recompute)
        self.case = QCheckBox("Case-sensitive find")
        self.case.setChecked(True)
        self.case.toggled.connect(self._recompute)
        grid.addWidget(self.keep_ext, 4, 0, 1, 2)
        grid.addWidget(self.case, 4, 2, 1, 2)
        self.lay.addLayout(grid)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Current name", "New name", "Status"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setMinimumHeight(320)
        self.lay.addWidget(self.table, 1)
        self.summary = label("Add files to start.", "Muted", wrap=True)
        self.lay.addWidget(self.summary)

        row = QHBoxLayout()
        self.apply_btn = QPushButton("Rename files…")
        self.apply_btn.setProperty("primary", True)
        self.apply_btn.clicked.connect(self._apply)
        self.undo_btn = QPushButton("Undo last rename batch")
        self.undo_btn.clicked.connect(self._undo)
        row.addWidget(self.apply_btn)
        row.addStretch(1)
        row.addWidget(self.undo_btn)
        self.lay.addLayout(row)
        self._recompute()

    def restyle(self) -> None:
        pass

    def _opts(self) -> br.RenameOptions:
        return br.RenameOptions(
            prefix=self.ed["prefix"].text(), suffix=self.ed["suffix"].text(),
            find=self.ed["find"].text(), replace=self.ed["replace"].text(),
            case_sensitive=self.case.isChecked(), numbering=self.numbering.currentText(),
            start=self.sp["start"].value(), step=self.sp["step"].value(), padding=self.sp["padding"].value(),
            separator=self.sep.text(), keep_extension=self.keep_ext.isChecked())

    def _add_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Choose files to rename")
        self._add([Path(f) for f in files])

    def _add_folder(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Choose folder")
        if d:
            self._add([p for p in Path(d).iterdir() if p.is_file()])

    def _add(self, paths: list[Path]) -> None:
        have = {str(p) for p in self.files}
        self.files += [p for p in paths if str(p) not in have and p.is_file()]
        self._recompute()

    def _clear(self) -> None:
        self.files = []
        self._recompute()

    def _recompute(self, *_) -> None:
        if not hasattr(self, "table"):
            return
        self.plan = br.plan_renames(self.files, self._opts())
        self.table.setRowCount(len(self.plan))
        for r, it in enumerate(self.plan):
            self.table.setItem(r, 0, QTableWidgetItem(it.src.name))
            self.table.setItem(r, 1, QTableWidgetItem(it.new_name))
            st = QTableWidgetItem(it.status + (f" — {it.detail}" if it.detail else ""))
            st.setForeground(QBrush(QColor(self.win.theme_color(STATUS_COLOR[it.status]))))
            self.table.setItem(r, 2, st)
        renames = sum(1 for i in self.plan if i.will_rename)
        problems = sum(1 for i in self.plan if i.status in ("Conflict", "Invalid"))
        if not self.plan:
            self.summary.setText("Add files to start.")
        elif problems:
            self.summary.setText(f"{problems} problem(s). Fix them before renaming: nothing is changed while conflicts exist.")
        else:
            self.summary.setText(f"{renames} file(s) will be renamed. Originals are not overwritten.")
        self.apply_btn.setEnabled(bool(renames) and not problems and not (self.job and not self.job.is_finished))

    def _apply(self) -> None:
        n = sum(1 for i in self.plan if i.will_rename)
        if QMessageBox.question(self, "Rename files",
                                f"Rename {n} file(s) now?\nYou can undo the whole batch afterwards.") != QMessageBox.StandardButton.Yes:
            return
        plan = list(self.plan)
        job = self.win.ctx.jobs.submit_fn(self.spec.id, "Batch rename", [str(i.src) for i in plan],
                                          self.win.ctx.settings.output_dir, None,
                                          lambda ctx: br.run_apply(plan, ctx))
        self.job = job
        self.apply_btn.setEnabled(False)
        self.watch(job, self._done)

    def _done(self, j) -> None:
        self.files = []
        self._recompute()
        if j.result:
            self.summary.setText(j.result.message)
            self.win.toast(j.result.message, "ok" if not j.result.failed else "warn")
        else:
            self.summary.setText(j.error or "Rename did not complete.")
            self.win.toast(j.error or "Rename did not complete", "error")

    def _undo(self) -> None:
        log = br.latest_undo_log()
        if not log:
            self.win.toast("Nothing to undo.", "info")
            return
        job = self.win.ctx.jobs.submit_fn(self.spec.id, "Undo rename", [str(log)], self.win.ctx.settings.output_dir,
                                          None, lambda ctx: _undo_result(log, ctx))
        self.watch(job, lambda j: self.win.toast(j.result.message if j.result else (j.error or "Undo failed"),
                                                 "ok" if j.result and not j.result.failed else "warn"))


def _undo_result(log: Path, ctx):
    from ...core.tool_api import ItemResult, ToolResult
    out = br.undo(log)
    items = [ItemResult(b.name, True, f"restored to {b.name}") for _a, b in out.renamed]
    items += [ItemResult(a.name, False, why) for a, why in out.failed]
    return ToolResult(items=items, message=f"Restored {len(out.renamed)} name(s)" +
                      (f", {len(out.failed)} could not be restored" if out.failed else ""))
