from __future__ import annotations

from PySide6.QtWidgets import QFrame, QVBoxLayout

from ... import APP_NAME, APP_TAGLINE, __version__
from ..widgets.common import label, page_header
from .base import BasePage


class AboutPage(BasePage):
    def build(self) -> None:
        self.lay.addWidget(page_header(APP_NAME, APP_TAGLINE))
        box = QFrame()
        box.setObjectName("Panel")
        v = QVBoxLayout(box)
        v.setContentsMargins(18, 16, 18, 16)
        v.setSpacing(8)
        v.addWidget(label(f"Version {__version__}", "H3"))
        v.addWidget(label("Local-first. Your files are processed on this computer and are never uploaded. "
                          "No account, no telemetry.", "Muted", wrap=True))
        v.addWidget(label("License: MIT. Uses PySide6 (LGPL), Pillow (HPND), pypdf (BSD), segno (BSD-3). "
                          "FFmpeg is optional and not bundled; it is covered by its own license.", "Muted", wrap=True))
        self.lay.addWidget(box)
        self.lay.addStretch(1)
