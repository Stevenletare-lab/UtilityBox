"""Generic tool page: input form on the left, results on the right, live progress and cancel."""
from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QScrollArea, QVBoxLayout,
                               QWidget)

from ...core import platform_utils as pu
from ...core.file_manager import ensure_dir
from ...core.job_manager import CANCELLED, COMPLETED, FAILED, Job
from ..icons import icon
from ..themes.theme import manager
from ..widgets.common import label, page_header
from ..widgets.form import ParamForm
from ..widgets.result_view import ResultView
from .base import BasePage


class _Bridge(QObject):
    estimate = Signal(str)


class ToolPage(BasePage):
    stateful = True

    def __init__(self, win, spec):
        self.spec = spec
        self.job: Job | None = None
        self._bridge = _Bridge()
        self._bridge.estimate.connect(self._show_estimate)
        self._gen = 0
        self._debounce = QTimer()
        self._debounce.setSingleShot(True)
        self._debounce.timeout.connect(self._update_estimate)
        super().__init__(win)
        win.ctx.jobs.job_updated.connect(self._on_job_updated)
        win.ctx.ffmpeg_changed.connect(self._update_banner)

    # ---------- build ----------
    def build(self) -> None:
        s = self.spec
        self.head = QWidget()
        hl = QHBoxLayout(self.head)
        hl.setContentsMargins(0, 0, 0, 0)
        self.icon_lab = QLabel()
        self.icon_lab.setObjectName("IconBox")
        self.icon_lab.setFixedSize(48, 48)
        self.icon_lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hl.addWidget(self.icon_lab)
        hl.addSpacing(12)
        hl.addWidget(page_header(s.name, s.description), 1)
        self.star = QPushButton()
        self.star.setProperty("star", True)
        self.star.setCursor(Qt.CursorShape.PointingHandCursor)
        self.star.clicked.connect(lambda: self.win.toggle_favorite(s.id))
        hl.addWidget(self.star, 0, Qt.AlignmentFlag.AlignTop)
        self.lay.addWidget(self.head)
        self.restyle()

        self.banner = QFrame()
        self.banner.setObjectName("Banner")
        bl = QHBoxLayout(self.banner)
        self.banner_text = label("", "Warn", wrap=True)
        bl.addWidget(self.banner_text, 1)
        self.banner_btn = QPushButton("Open Settings")
        self.banner_btn.clicked.connect(lambda: self.win.navigate("settings"))
        bl.addWidget(self.banner_btn)
        self.lay.addWidget(self.banner)

        main = QHBoxLayout()
        main.setSpacing(18)
        left = QFrame()
        left.setObjectName("Panel")
        left.setFixedWidth(380)
        lv = QVBoxLayout(left)
        lv.setContentsMargins(16, 16, 16, 16)
        lv.setSpacing(12)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background: transparent;")
        self.form = ParamForm(s.params, s.file_info)
        self.form.changed.connect(self._on_form_changed)
        scroll.setWidget(self.form)
        lv.addWidget(scroll, 1)
        self.estimate_lab = label("", "Muted", wrap=True)
        if s.estimate:
            lv.addWidget(self.estimate_lab)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.hide()
        lv.addWidget(self.progress)
        self.status = label("", "Muted", wrap=True)
        lv.addWidget(self.status)
        row = QHBoxLayout()
        self.run_btn = QPushButton(s.run_label)
        self.run_btn.setProperty("primary", True)
        self.run_btn.clicked.connect(self.run)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setProperty("danger", True)
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self.cancel)
        row.addWidget(self.run_btn, 1)
        row.addWidget(self.cancel_btn)
        lv.addLayout(row)
        main.addWidget(left)

        self.result = ResultView()
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.addWidget(self.result)
        main.addWidget(right, 1)
        self.lay.addLayout(main, 1)

        out = QHBoxLayout()
        self.out_lab = label("", "Muted", wrap=True)
        out.addWidget(self.out_lab, 1)
        b1 = QPushButton("Change output folder…")
        b1.setProperty("flat", True)
        b1.clicked.connect(self.win.change_output_dir)
        b2 = QPushButton("Open output folder")
        b2.setProperty("flat", True)
        b2.clicked.connect(lambda: pu.open_path(self.win.ctx.settings.output_dir))
        out.addWidget(b1)
        out.addWidget(b2)
        self.lay.addLayout(out)
        self._update_banner()
        self._update_output_label()

    def restyle(self) -> None:
        if hasattr(self, "icon_lab"):
            self.icon_lab.setPixmap(icon(self.spec.icon, manager.colors["accent"], 24).pixmap(24, 24))
            fav = self.win.ctx.settings.is_favorite(self.spec.id)
            self.star.setIcon(icon("star", manager.colors["warn"] if fav else manager.colors["text2"], 20))
            self.star.setToolTip("Remove from favorites" if fav else "Add to favorites")

    def refresh(self) -> None:
        self.restyle()

    # ---------- state helpers ----------
    def prefill(self, files: list[Path]) -> None:
        p = self.form.first_input_param()
        if p is None:
            return
        if p.kind == "files":
            self.form.set_value(p.key, files)
        else:
            self.form.set_value(p.key, files[0])
        self._on_form_changed()

    def _update_output_label(self) -> None:
        self.out_lab.setText(f"Output: {self.win.ctx.settings.output_dir}   (originals are never overwritten)")

    def _update_banner(self) -> None:
        missing = self.spec.needs_ffmpeg and not self.win.ctx.ffmpeg
        self.banner.setVisible(missing)
        if missing:
            self.banner_text.setText(self.win.ctx.require_ffmpeg_message())
        self.run_btn.setEnabled(not missing and not (self.job and not self.job.is_finished))
        self.restyle()

    def _on_form_changed(self, *_) -> None:
        if self.spec.estimate:
            self._debounce.start(350)

    def _update_estimate(self) -> None:
        self._gen += 1
        gen = self._gen
        params = self.form.values()
        ffmpeg = self.win.ctx.ffmpeg_path
        fn = self.spec.estimate

        def work() -> None:
            try:
                text = fn(params, ffmpeg)
            except Exception as e:  # noqa: BLE001 - an estimate must never crash the page
                text = f"Estimate unavailable: {e}"
            if gen == self._gen:
                self._bridge.estimate.emit(text)

        threading.Thread(target=work, daemon=True).start()

    def _show_estimate(self, text: str) -> None:
        self.estimate_lab.setText(text)

    # ---------- running ----------
    def run(self) -> None:
        if self.job and not self.job.is_finished:
            return
        ctx = self.win.ctx
        if self.spec.needs_ffmpeg and not ctx.ffmpeg:
            self._update_banner()
            return
        out = ctx.settings.output_dir
        try:
            ensure_dir(out)
        except OSError as e:
            self.win.toast(f"Output folder is not usable: {e}", "error")
            return
        self.result.clear("Working…")
        self.progress.setValue(0)
        self.progress.show()
        self.status.setText("Starting…")
        self.run_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.job = ctx.jobs.submit(self.spec, self.form.values(), out, ctx.ffmpeg_path)

    def cancel(self) -> None:
        if self.job:
            self.win.ctx.jobs.cancel(self.job.id)
            self.status.setText("Cancelling…")

    def _on_job_updated(self, j: Job) -> None:
        if self.job is None or j.id != self.job.id:
            return
        if not j.is_finished:
            self.progress.setValue(int(j.progress * 100))
            self.status.setText(j.message)
            return
        self.progress.setValue(100 if j.status == COMPLETED else self.progress.value())
        self.run_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self._update_banner()
        if j.status == COMPLETED and j.result is not None:
            self.status.setText(j.result.message)
            self.result.set_result(j.result, self.win.ctx.settings.output_dir)
            kind = "ok" if j.result.succeeded and not j.result.failed else "warn"
            self.win.toast(f"{self.spec.name}: {j.result.message}", kind)
        elif j.status == CANCELLED:
            self.status.setText("Cancelled")
            if j.result is not None and j.result.items:
                self.result.set_result(j.result, self.win.ctx.settings.output_dir)
            else:
                self.result.clear("Cancelled. No files were changed.")
            self.win.toast("Job cancelled", "warn")
        else:
            self.status.setText("Failed")
            self.result.set_error(j.error or j.message)
            self.win.toast(j.error or "The job failed", "error")
        self.progress.hide()
