"""Application services shared by every window and page."""
from __future__ import annotations

import logging
import threading

from PySide6.QtCore import QObject, Signal

from ..core import platform_utils as pu
from ..core.history import History
from ..core.job_manager import JobManager
from ..core.settings import Settings
from ..core.tool_api import ToolError
from ..core.tool_registry import ToolRegistry
from ..tools import load_all

log = logging.getLogger("utilitybox")


class AppContext(QObject):
    ffmpeg_changed = Signal()
    _ffmpeg_done = Signal()  # emitted from a worker thread; delivered on the GUI thread

    def __init__(self, settings: Settings, history: History | None, registry: ToolRegistry):
        super().__init__()
        self.settings = settings
        self.history = history
        self.registry = registry
        self.jobs = JobManager(history, parent=self)
        self.ffmpeg: pu.FFmpegInfo | None = None
        self._pending: pu.FFmpegInfo | None = None
        self._checking = False
        self._ffmpeg_done.connect(self._apply_ffmpeg)

    @classmethod
    def create(cls) -> "AppContext":
        settings = Settings()
        history = None
        try:
            history = History(enabled=bool(settings.get("history_enabled")))
        except OSError as e:
            log.warning("History unavailable: %s", e)
        return cls(settings, history, load_all())

    @property
    def ffmpeg_path(self) -> str | None:
        return self.ffmpeg.path if self.ffmpeg else None

    def refresh_ffmpeg(self) -> None:
        """Detect FFmpeg on a worker thread so the window never waits for it."""
        if self._checking:
            return
        self._checking = True
        custom = self.settings.get("ffmpeg_path")

        def work() -> None:
            self._pending = pu.detect_ffmpeg(custom)
            self._ffmpeg_done.emit()

        threading.Thread(target=work, daemon=True).start()

    def _apply_ffmpeg(self) -> None:
        self.ffmpeg = self._pending
        self._checking = False
        self.ffmpeg_changed.emit()

    def require_ffmpeg_message(self) -> str:
        return "FFmpeg was not found. " + pu.ffmpeg_install_hint()


__all__ = ["AppContext", "ToolError"]
