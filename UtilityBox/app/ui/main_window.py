"""Main window: sidebar navigation, page stack, Smart Drop Zone, Ctrl+K palette, toasts, status bar."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QFileDialog, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from .. import APP_NAME, APP_TAGLINE, __version__
from ..core import platform_utils as pu
from ..core.file_manager import ensure_dir
from ..tools.image._imgutil import IN_EXTS
from .context import AppContext
from .icons import icon
from .palette import CommandPalette
from .pages.about_page import AboutPage
from .pages.dashboard import Dashboard
from .pages.duplicates_page import DuplicatesPage
from .pages.history_page import HistoryPage
from .pages.recipes_page import RecipesPage
from .pages.renamer_page import RenamerPage
from .pages.settings_page import SettingsPage
from .pages.tasks_page import TasksPage
from .pages.tool_page import ToolPage
from .pages.tools_page import ToolsPage
from .themes.theme import manager
from .widgets.common import Toast
from .widgets.dialogs import SmartDropDialog

NAV = [  # key, label, icon
    ("dashboard", "Dashboard", "home"),
    ("all", "All Tools", "grid"),
    ("favorites", "Favorites", "star"),
    ("history", "Recent Activity", "clock"),
    ("tasks", "Task Center", "activity"),
    ("recipes", "Workflow Recipes", "workflow"),
    ("settings", "Settings", "settings"),
    ("about", "About UtilityBox", "info"),
]
CUSTOM_PAGES = {"renamer": RenamerPage, "duplicates": DuplicatesPage}


class MainWindow(QMainWindow):
    def __init__(self, ctx: AppContext):
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle(f"{APP_NAME} – {APP_TAGLINE}")
        self.resize(1200, 780)
        self.setMinimumSize(900, 600)
        self.setAcceptDrops(True)
        self._nav_buttons: dict[str, QPushButton] = {}
        self._pages: dict[str, QWidget] = {}
        self._tool_pages: dict[str, ToolPage] = {}

        root = QWidget()
        self.setCentralWidget(root)
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        h.addWidget(self._sidebar())
        self.stack = QStackedWidget()
        h.addWidget(self.stack, 1)

        self.toast_box = Toast(root)
        self.status_ff = QLabel()
        self.status_jobs = QLabel()
        sb = self.statusBar()
        sb.addWidget(self.status_ff)
        sb.addPermanentWidget(self.status_jobs)

        for key in ("dashboard", "all", "favorites", "history", "tasks", "recipes", "settings", "about"):
            self._pages[key] = self._make_page(key)
            self.stack.addWidget(self._pages[key])

        QShortcut(QKeySequence("Ctrl+K"), self, activated=self.open_palette)
        self.ctx.jobs.job_finished.connect(self._on_job_finished)
        self.ctx.jobs.job_updated.connect(lambda *_: self._update_status())
        self.ctx.ffmpeg_changed.connect(self._update_status)
        manager.changed.connect(self._on_theme_changed)
        self.navigate("dashboard")
        self._update_status()
        self.ctx.refresh_ffmpeg()

    # ---------- construction ----------
    def _sidebar(self) -> QWidget:
        side = QWidget()
        side.setObjectName("Sidebar")
        side.setFixedWidth(230)
        v = QVBoxLayout(side)
        v.setContentsMargins(14, 18, 14, 14)
        v.setSpacing(4)
        brand = QHBoxLayout()
        self.logo = QLabel()
        self.logo.setObjectName("IconBox")
        self.logo.setFixedSize(36, 36)
        self.logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand.addWidget(self.logo)
        names = QVBoxLayout()
        names.setSpacing(0)
        t = QLabel(APP_NAME)
        t.setObjectName("Brand")
        names.addWidget(t)
        tagline = QLabel("Desktop Toolkit")
        tagline.setObjectName("Muted")
        names.addWidget(tagline)
        brand.addLayout(names)
        brand.addStretch(1)
        v.addLayout(brand)
        v.addSpacing(14)
        search = QPushButton("  Search…  Ctrl+K")
        search.setObjectName("SearchBtn")
        search.clicked.connect(self.open_palette)
        self.search_btn = search
        v.addWidget(search)
        v.addSpacing(10)
        for key, text, _ic in NAV:
            b = QPushButton(text)
            b.setProperty("nav", True)
            b.setProperty("active", False)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.navigate(k))
            self._nav_buttons[key] = b
            v.addWidget(b)
        v.addStretch(1)
        ver = QLabel(f"Version {__version__}")
        ver.setObjectName("Muted")
        v.addWidget(ver)
        self._restyle_chrome()
        return side

    def _make_page(self, key: str) -> QWidget:
        cls = {"dashboard": Dashboard, "all": ToolsPage, "favorites": None, "history": HistoryPage,
               "tasks": TasksPage, "recipes": RecipesPage, "settings": SettingsPage, "about": AboutPage}[key]
        if key == "all":
            page = ToolsPage(self)
        elif key == "favorites":
            page = ToolsPage(self, favorites_only=True)
        else:
            page = cls(self)
        page.build()
        return page

    def _restyle_chrome(self) -> None:
        self.logo.setPixmap(icon("box", manager.colors["accent"], 22).pixmap(22, 22))
        for key, text, ic in NAV:
            b = self._nav_buttons[key]
            b.setIcon(icon(ic, manager.colors["accent"] if b.property("active") else manager.colors["text2"], 18))
            b.setIconSize(b.iconSize())
        self.search_btn.setIcon(icon("search", manager.colors["text2"], 16))

    # ---------- navigation ----------
    def navigate(self, key: str) -> None:
        page = self._pages[key]
        if key != "dashboard" and hasattr(page, "refresh") and key not in ("recipes",):
            page.refresh()
        elif key == "dashboard":
            page.refresh()
        self.stack.setCurrentWidget(page)
        self._mark_active(key)

    def _mark_active(self, key: str | None) -> None:
        for k, b in self._nav_buttons.items():
            b.setProperty("active", k == key)
            b.style().unpolish(b)
            b.style().polish(b)
        self._restyle_chrome()

    def open_all_tools(self, category: str) -> None:
        page = self._pages["all"]
        page.category = category
        page.refresh()
        self.navigate("all")

    def open_tool(self, tool_id: str, files: list[Path] | None = None) -> None:
        spec = self.ctx.registry.get(tool_id)
        if spec is None:
            return
        self.ctx.settings.touch_recent(tool_id)
        page = self._tool_pages.get(tool_id)
        if page is None:
            if spec.custom_page:
                page = CUSTOM_PAGES[spec.custom_page](self, spec)
                page.build()
            else:
                page = ToolPage(self, spec)
                page.build()
            self._tool_pages[tool_id] = page
            self.stack.addWidget(page)
        if files:
            if hasattr(page, "prefill"):
                page.prefill(files)
        self.stack.setCurrentWidget(page)
        self._mark_active(None)

    def open_palette(self) -> None:
        dlg = CommandPalette(self.ctx.registry, self.ctx.settings.get("favorites"),
                             self.ctx.settings.get("recent_tools"), self)
        if dlg.exec() == CommandPalette.DialogCode.Accepted and dlg.chosen:
            if dlg.chosen.startswith("nav:"):
                self.navigate(dlg.chosen[4:])
            else:
                self.open_tool(dlg.chosen)

    def toggle_favorite(self, tool_id: str) -> None:
        on = self.ctx.settings.toggle_favorite(tool_id)
        self.toast(("Added to" if on else "Removed from") + " favorites", "ok")
        cur = self.stack.currentWidget()
        if cur is self._pages["dashboard"] or cur is self._pages["all"] or cur is self._pages["favorites"]:
            cur.refresh()
        elif hasattr(cur, "restyle"):
            cur.restyle()

    # ---------- Smart Drop Zone ----------
    def smart_drop(self, paths: list[Path]) -> None:
        files = [p for p in paths if p.is_file()]
        if not files:
            self.toast("Drop files, not folders.", "warn")
            return
        exts = {p.suffix.lower().lstrip(".") for p in files}
        tools = self.ctx.registry.for_extensions(exts)
        dlg = SmartDropDialog(files, tools, self)
        if dlg.exec() == SmartDropDialog.DialogCode.Accepted and dlg.chosen:
            self.open_tool(dlg.chosen, files)

    def dragEnterEvent(self, e) -> None:  # noqa: N802
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e) -> None:  # noqa: N802
        self.smart_drop([Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()])

    # ---------- output / settings ----------
    def change_output_dir(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Choose output folder", str(self.ctx.settings.output_dir))
        if not d:
            return
        try:
            ensure_dir(Path(d))
        except OSError as e:
            self.toast(f"Cannot use that folder: {e}", "error")
            return
        self.ctx.settings.set("output_dir", d)
        self.toast(f"Output folder set to {d}", "ok")
        for k in ("settings",):
            self._pages[k].refresh()

    def apply_theme(self, mode: str) -> None:
        manager.apply(mode)

    def theme_color(self, name: str) -> str:
        return manager.colors[name]

    def _on_theme_changed(self) -> None:
        self._restyle_chrome()
        for page in list(self._pages.values()) + list(self._tool_pages.values()):
            page.refresh()

    # ---------- feedback ----------
    def toast(self, text: str, kind: str = "info") -> None:
        self.toast_box.show_message(text, kind)

    def _on_job_finished(self, job) -> None:
        kind = {"Completed": "ok", "Failed": "error", "Cancelled": "warn"}.get(job.status, "info")
        if job.status == "Completed" and job.result and job.result.failed:
            kind = "warn"
        # Tool pages toast themselves; avoid double messages for them.
        if job.tool_id in self._tool_pages:
            return
        self.toast(f"{job.tool_name}: {job.status.lower()}", kind)

    def _update_status(self, *_) -> None:
        if self.ctx.ffmpeg:
            self.status_ff.setText(f"FFmpeg {self.ctx.ffmpeg.version} ready")
        elif self.ctx._checking:
            self.status_ff.setText("Checking FFmpeg…")
        else:
            self.status_ff.setText("FFmpeg not found (video and audio tools disabled)")
        n = self.ctx.jobs.active_count()
        self.status_jobs.setText(f"{n} job(s) running" if n else "No jobs running")

    def closeEvent(self, e) -> None:  # noqa: N802
        if self.ctx.jobs.active_count():
            r = QMessageBox.question(self, "Quit UtilityBox",
                                     "Some jobs are still running. Cancel them and quit?")
            if r != QMessageBox.StandardButton.Yes:
                e.ignore()
                return
        self.ctx.jobs.shutdown(5000)
        super().closeEvent(e)
