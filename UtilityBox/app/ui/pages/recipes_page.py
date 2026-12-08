"""Workflow Recipes: an ordered, validated chain of image steps applied to chosen files."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (QComboBox, QFileDialog, QHBoxLayout, QListWidget, QMessageBox, QPushButton,
                               QVBoxLayout, QFrame)

from ...core import platform_utils as pu
from ...core import recipes as rc
from ...core.file_manager import ensure_dir
from ..widgets.common import label, page_header
from .base import BasePage


class RecipesPage(BasePage):
    stateful = True

    def __init__(self, win):
        self.files: list[Path] = []
        self.labels: list[str] = []
        self.job = None
        super().__init__(win)

    def build(self) -> None:
        self.lay.addWidget(page_header("Workflow Recipes",
                                       "Chain image steps, for example: Resize → Convert to WEBP → Compress. "
                                       "Each file goes through every step. Originals are never changed."))
        cols = QHBoxLayout()
        cols.setSpacing(16)

        left = QFrame()
        left.setObjectName("Panel")
        lv = QVBoxLayout(left)
        lv.setContentsMargins(16, 14, 16, 14)
        lv.addWidget(label("1. Images", "H2"))
        self.files_list = QListWidget()
        self.files_list.setMinimumHeight(220)
        lv.addWidget(self.files_list, 1)
        row = QHBoxLayout()
        add = QPushButton("Add images…")
        add.clicked.connect(self._add)
        clr = QPushButton("Clear")
        clr.setProperty("flat", True)
        clr.clicked.connect(self._clear_files)
        row.addWidget(add)
        row.addWidget(clr)
        row.addStretch(1)
        lv.addLayout(row)
        cols.addWidget(left, 1)

        right = QFrame()
        right.setObjectName("Panel")
        rv = QVBoxLayout(right)
        rv.setContentsMargins(16, 14, 16, 14)
        rv.addWidget(label("2. Steps", "H2"))
        addrow = QHBoxLayout()
        self.step_combo = QComboBox()
        self.step_combo.addItems(list(rc.STEP_LIBRARY))
        addbtn = QPushButton("Add step")
        addbtn.clicked.connect(self._add_step)
        addrow.addWidget(self.step_combo, 1)
        addrow.addWidget(addbtn)
        rv.addLayout(addrow)
        self.steps_list = QListWidget()
        self.steps_list.setMinimumHeight(170)
        rv.addWidget(self.steps_list, 1)
        srow = QHBoxLayout()
        for text, fn in [("Up", lambda: self._move(-1)), ("Down", lambda: self._move(1)),
                         ("Remove", self._remove_step)]:
            b = QPushButton(text)
            b.setProperty("flat", True)
            b.clicked.connect(fn)
            srow.addWidget(b)
        srow.addStretch(1)
        load = QPushButton("Load recipe…")
        load.clicked.connect(self._load)
        save = QPushButton("Save recipe…")
        save.clicked.connect(self._save)
        srow.addWidget(load)
        srow.addWidget(save)
        rv.addLayout(srow)
        self.check = label("", "Muted", wrap=True)
        rv.addWidget(self.check)
        cols.addWidget(right, 1)
        self.lay.addLayout(cols, 1)

        bottom = QHBoxLayout()
        self.out_lab = label("", "Muted", wrap=True)
        bottom.addWidget(self.out_lab, 1)
        self.run_btn = QPushButton("Run recipe")
        self.run_btn.setProperty("primary", True)
        self.run_btn.clicked.connect(self._run)
        bottom.addWidget(self.run_btn)
        self.lay.addLayout(bottom)
        self._render()

    def restyle(self) -> None:
        pass

    def _add(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Choose images", "", "Images (*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff *.gif)")
        have = {str(p) for p in self.files}
        self.files += [Path(f) for f in files if f not in have]
        self._render()

    def _clear_files(self) -> None:
        self.files = []
        self._render()

    def _add_step(self) -> None:
        self.labels.append(self.step_combo.currentText())
        self._render()

    def _remove_step(self) -> None:
        r = self.steps_list.currentRow()
        if 0 <= r < len(self.labels):
            del self.labels[r]
        self._render()

    def _move(self, d: int) -> None:
        r = self.steps_list.currentRow()
        t = r + d
        if 0 <= r < len(self.labels) and 0 <= t < len(self.labels):
            self.labels[r], self.labels[t] = self.labels[t], self.labels[r]
            self._render(select=t)

    def _render(self, select: int | None = None) -> None:
        if not hasattr(self, "steps_list"):
            return
        self.files_list.clear()
        for f in self.files:
            self.files_list.addItem(f.name)
        self.steps_list.clear()
        for n, l in enumerate(self.labels, 1):
            self.steps_list.addItem(f"{n}. {l}")
        if select is not None:
            self.steps_list.setCurrentRow(select)
        exts = {f.suffix.lower().lstrip(".") for f in self.files}
        errors = rc.validate(self.labels, exts) if self.files else (["Add images first."] if not self.files else [])
        if not self.labels:
            errors = ["Add at least one step."]
        if errors:
            self.check.setText("\n".join(errors))
            self.check.setObjectName("Warn")
        else:
            self.check.setText(f"Ready: {len(self.files)} image(s) × {len(self.labels)} step(s). "
                               f"Results are new files in the output folder.")
            self.check.setObjectName("Ok")
        self.check.setStyleSheet("")  # re-apply theme object color
        self.check.style().unpolish(self.check)
        self.check.style().polish(self.check)
        self.out_lab.setText(f"Output folder: {self.win.ctx.settings.output_dir}")
        busy = bool(self.job and not self.job.is_finished)
        self.run_btn.setEnabled(not errors and not busy)

    def _save(self) -> None:
        if not self.labels:
            return
        f, _ = QFileDialog.getSaveFileName(self, "Save recipe", "my-recipe.json", "UtilityBox recipe (*.json)")
        if f:
            try:
                rc.save_recipe(Path(f), Path(f).stem, self.labels)
                self.win.toast("Recipe saved", "ok")
            except (OSError, ValueError) as e:
                self.win.toast(str(e), "error")

    def _load(self) -> None:
        f, _ = QFileDialog.getOpenFileName(self, "Load recipe", "", "UtilityBox recipe (*.json)")
        if not f:
            return
        try:
            _name, steps = rc.load_recipe(Path(f))
        except (OSError, ValueError) as e:
            self.win.toast(str(e), "error")
            return
        self.labels = steps
        self._render()

    def _run(self) -> None:
        if self.job and not self.job.is_finished:
            return
        exts = {f.suffix.lower().lstrip(".") for f in self.files}
        errors = rc.validate(self.labels, exts)
        if errors:
            self._render()
            return
        out = self.win.ctx.settings.output_dir
        try:
            ensure_dir(out)
        except OSError as e:
            self.win.toast(f"Output folder is not usable: {e}", "error")
            return
        summary = "\n".join(f"  {i}. {l}" for i, l in enumerate(self.labels, 1))
        if QMessageBox.question(self, "Run recipe",
                                f"Process {len(self.files)} image(s) with these steps?\n{summary}\n\n"
                                f"New files will be saved to:\n{out}") != QMessageBox.StandardButton.Yes:
            return
        files, labels = list(self.files), list(self.labels)
        self.job = self.win.ctx.jobs.submit_fn("workflow-recipe", "Workflow recipe", [str(f) for f in files], out,
                                               self.win.ctx.ffmpeg_path,
                                               lambda ctx: rc.run_recipe(files, labels, out, ctx))
        self.run_btn.setEnabled(False)
        self.watch(self.job, self._done)

    def _done(self, j) -> None:
        if j.result:
            self.win.toast(j.result.message, "ok" if not j.result.failed else "warn")
            self.check.setText(j.result.message + (f" · {len(j.result.failed)} failed (see Task Center)" if j.result.failed else ""))
        else:
            self.win.toast(j.error or "Recipe did not complete", "error")
        self._render()
