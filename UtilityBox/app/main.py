"""UtilityBox entry point:  python -m app.main"""
from __future__ import annotations

import logging
import sys
import traceback

from PySide6.QtWidgets import QApplication, QMessageBox

from . import APP_NAME
from .core import platform_utils as pu
from .ui.context import AppContext
from .ui.icons import icon  # noqa: F401  (imported early so pixmaps can be cached on the GUI thread)
from .ui.main_window import MainWindow
from .ui.themes.theme import manager


def _setup_logging() -> None:
    log_dir = pu.data_dir() / "logs"
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_dir / "utilitybox.log", encoding="utf-8"))
    except OSError:
        pass
    # Log errors and messages, never file contents (privacy by default).
    logging.basicConfig(level=logging.INFO, handlers=handlers,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def _excepthook(exc_type, exc, tb) -> None:
    logging.getLogger("utilitybox").error("Unhandled error: %s", "".join(traceback.format_exception(exc_type, exc, tb)))
    app = QApplication.instance()
    if app is not None:
        QMessageBox.critical(None, APP_NAME, f"Something went wrong:\n{exc}\n\nDetails were written to the log.")
    sys.__excepthook__(exc_type, exc, tb)


def main(argv: list[str] | None = None) -> int:
    _setup_logging()
    sys.excepthook = _excepthook
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("UtilityBox")
    ctx = AppContext.create()
    manager.attach(app, ctx.settings.get("theme"))
    win = MainWindow(ctx)
    app.aboutToQuit.connect(lambda: ctx.jobs.shutdown(3000))
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
