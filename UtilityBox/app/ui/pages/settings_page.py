"""Settings: theme, output folder, FFmpeg location, privacy and diagnostics."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout, QLineEdit,
                               QPlainTextEdit, QPushButton, QVBoxLayout)

from ...core import platform_utils as pu
from ..themes.theme import manager
from ..widgets.common import label, page_header, section
from .base import BasePage


class SettingsPage(BasePage):
    def build(self) -> None:
        ctx = self.win.ctx
        s = ctx.settings
        self.lay.addWidget(page_header("Settings", "Everything stays on this computer. No account, no telemetry."))

        # Appearance
        box, v = _panel("Appearance")
        combo = QComboBox()
        combo.addItems(["System (follow Windows / Linux)", "Light", "Dark"])
        combo.setCurrentIndex({"system": 0, "light": 1, "dark": 2}[s.get("theme")])
        combo.currentIndexChanged.connect(lambda i: self._set_theme(["system", "light", "dark"][i]))
        v.addWidget(label("Theme", "H3"))
        v.addWidget(combo)
        self.lay.addWidget(box)

        # Output
        box, v = _panel("Output folder")
        v.addWidget(label("New files are saved here. Originals are never overwritten.", "Muted", wrap=True))
        v.addWidget(label(str(ctx.settings.output_dir), "", wrap=True))
        row = QHBoxLayout()
        b = QPushButton("Change…")
        b.clicked.connect(self.win.change_output_dir)
        r = QPushButton("Reset to default")
        r.setProperty("flat", True)
        r.clicked.connect(lambda: (s.set("output_dir", ""), self.refresh()))
        o = QPushButton("Open folder")
        o.setProperty("flat", True)
        o.clicked.connect(lambda: pu.open_path(ctx.settings.output_dir))
        for w in (b, r, o):
            row.addWidget(w)
        row.addStretch(1)
        v.addLayout(row)
        self.lay.addWidget(box)

        # FFmpeg
        box, v = _panel("FFmpeg (video and audio tools)")
        if ctx.ffmpeg:
            v.addWidget(label(f"Found: version {ctx.ffmpeg.version}\n{ctx.ffmpeg.path}", "Ok", wrap=True))
        else:
            v.addWidget(label("Not found. Video, audio and GIF tools are disabled until FFmpeg is installed.", "Warn", wrap=True))
        v.addWidget(label(pu.ffmpeg_install_hint(), "Muted", wrap=True))
        self.ff_edit = QLineEdit(s.get("ffmpeg_path"))
        self.ff_edit.setPlaceholderText("Optional: full path to ffmpeg (leave empty to auto-detect)")
        v.addWidget(self.ff_edit)
        row = QHBoxLayout()
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse_ffmpeg)
        apply_ = QPushButton("Apply and detect")
        apply_.setProperty("primary", True)
        apply_.clicked.connect(self._apply_ffmpeg)
        row.addWidget(browse)
        row.addWidget(apply_)
        row.addStretch(1)
        v.addLayout(row)
        self.lay.addWidget(box)

        # Privacy
        box, v = _panel("Privacy")
        hist = QCheckBox("Keep a local history of processed files (names and paths only)")
        hist.setChecked(bool(s.get("history_enabled")))
        hist.toggled.connect(self._set_history)
        v.addWidget(hist)
        clear = QPushButton("Clear history")
        clear.setProperty("danger", True)
        clear.clicked.connect(self._clear_history)
        v.addWidget(clear, 0, Qt.AlignmentFlag.AlignLeft)
        self.lay.addWidget(box)

        # Diagnostics
        box, v = _panel("Diagnostics")
        info = pu.desktop_info()
        info["ffmpeg"] = f"{ctx.ffmpeg.version} at {ctx.ffmpeg.path}" if ctx.ffmpeg else "not found"
        info["config"] = str(pu.config_dir())
        info["data"] = str(pu.data_dir())
        text = "\n".join(f"{k}: {v_}" for k, v_ in info.items())
        t = QPlainTextEdit(text)
        t.setReadOnly(True)
        t.setMinimumHeight(150)
        v.addWidget(t)
        cp = QPushButton("Copy diagnostics")
        cp.setMaximumWidth(180)
        from PySide6.QtGui import QGuiApplication
        cp.clicked.connect(lambda: QGuiApplication.clipboard().setText(text))
        v.addWidget(cp, 0, Qt.AlignmentFlag.AlignLeft)
        self.lay.addWidget(box)
        self.lay.addStretch(1)

    def _set_theme(self, mode: str) -> None:
        self.win.ctx.settings.set("theme", mode)
        self.win.apply_theme(mode)

    def _set_history(self, on: bool) -> None:
        self.win.ctx.settings.set("history_enabled", on)
        if self.win.ctx.history:
            self.win.ctx.history.enabled = on

    def _clear_history(self) -> None:
        if self.win.ctx.history:
            self.win.ctx.history.clear()
        self.win.toast("History cleared", "ok")

    def _browse_ffmpeg(self) -> None:
        f, _ = QFileDialog.getOpenFileName(self, "Locate ffmpeg")
        if f:
            self.ff_edit.setText(f)

    def _apply_ffmpeg(self) -> None:
        self.win.ctx.settings.set("ffmpeg_path", self.ff_edit.text().strip())
        self.win.ctx.refresh_ffmpeg()
        self.win.toast("Checking FFmpeg…", "info")


def _panel(title: str):
    box = QFrame()
    box.setObjectName("Panel")
    v = QVBoxLayout(box)
    v.setContentsMargins(18, 16, 18, 16)
    v.setSpacing(10)
    v.addWidget(section(title))
    return box, v
