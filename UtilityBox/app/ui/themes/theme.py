"""Light/Dark themes. 'system' follows the OS; Light/Dark override it. One QSS template, two palettes."""
from __future__ import annotations

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPalette
from PySide6.QtWidgets import QApplication

LIGHT = dict(bg="#F4F5F7", surface="#FFFFFF", surface2="#ECEEF2", border="#DCE0E6", text="#1A1D24",
             text2="#596273", accent="#2D5BE3", accent_hover="#2349BD", accent_soft="#E4EBFD",
             accent_text="#FFFFFF", danger="#C62828", success="#1B7F3B", warn="#A15C00", hover="#E8EBF0",
             sidebar="#FBFBFC", shadow="rgba(16,24,40,0.06)")
DARK = dict(bg="#121418", surface="#1B1E25", surface2="#252932", border="#2F3440", text="#E7E9EE",
            text2="#9AA2B1", accent="#6C8CFF", accent_hover="#8AA3FF", accent_soft="#232C4A",
            accent_text="#0E1220", danger="#FF7B72", success="#56D364", warn="#E3B341", hover="#262A33",
            sidebar="#171A20", shadow="rgba(0,0,0,0.30)")


def build_qss(c: dict[str, str]) -> str:
    return f"""
* {{ outline: none; }}
QWidget {{ color: {c['text']}; font-size: 13px; }}
QMainWindow, QDialog, QWidget#Page {{ background: {c['bg']}; }}
QStackedWidget, QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}
QToolTip {{ background: {c['surface']}; color: {c['text']}; border: 1px solid {c['border']}; padding: 4px 6px; }}
QLabel {{ background: transparent; }}
QLabel#H1 {{ font-size: 26px; font-weight: 600; }}
QLabel#H2 {{ font-size: 16px; font-weight: 600; }}
QLabel#H3 {{ font-size: 13px; font-weight: 600; }}
QLabel#Muted {{ color: {c['text2']}; }}
QLabel#Ok {{ color: {c['success']}; }} QLabel#Bad {{ color: {c['danger']}; }} QLabel#Warn {{ color: {c['warn']}; }}
QWidget#Sidebar {{ background: {c['sidebar']}; border-right: 1px solid {c['border']}; }}
QLabel#Brand {{ font-size: 16px; font-weight: 700; }}
QPushButton[nav="true"] {{ text-align: left; padding: 9px 12px; border: none; border-radius: 8px;
    background: transparent; color: {c['text2']}; font-weight: 500; }}
QPushButton[nav="true"]:hover {{ background: {c['hover']}; color: {c['text']}; }}
QPushButton[nav="true"][active="true"] {{ background: {c['accent_soft']}; color: {c['accent']}; }}
QPushButton#SearchBtn {{ text-align: left; padding: 8px 12px; border: 1px solid {c['border']}; border-radius: 8px;
    background: {c['surface']}; color: {c['text2']}; }}
QPushButton#SearchBtn:hover {{ border-color: {c['accent']}; }}
QFrame#Card {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 12px; }}
QFrame#Card[hover="true"] {{ border-color: {c['accent']}; background: {c['surface']}; }}
QFrame#Panel {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 12px; }}
QFrame#Banner {{ background: {c['accent_soft']}; border: 1px solid {c['border']}; border-radius: 8px; }}
QFrame#Toast {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 10px; }}
QFrame#DropOverlay {{ background: {c['accent_soft']}; border: 2px dashed {c['accent']}; border-radius: 16px; }}
QLabel#IconBox {{ background: {c['accent_soft']}; border-radius: 10px; }}
QLabel#Crumb {{ color: {c['text2']}; font-size: 12px; }}
QFrame#Sep {{ background: {c['border']}; max-height: 1px; min-height: 1px; border: none; }}
QPushButton {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 8px; padding: 7px 14px; }}
QPushButton:hover {{ background: {c['hover']}; }}
QPushButton:pressed {{ background: {c['surface2']}; }}
QPushButton:disabled {{ color: {c['text2']}; background: {c['surface2']}; border-color: {c['border']}; }}
QPushButton[primary="true"] {{ background: {c['accent']}; color: {c['accent_text']}; border: 1px solid {c['accent']}; font-weight: 600; }}
QPushButton[primary="true"]:hover {{ background: {c['accent_hover']}; border-color: {c['accent_hover']}; }}
QPushButton[primary="true"]:disabled {{ background: {c['surface2']}; color: {c['text2']}; border-color: {c['border']}; }}
QPushButton[danger="true"] {{ color: {c['danger']}; }}
QPushButton[flat="true"] {{ border: none; background: transparent; padding: 4px 8px; color: {c['text2']}; }}
QPushButton[flat="true"]:hover {{ background: {c['hover']}; color: {c['text']}; }}
QPushButton[star="true"] {{ border: none; background: transparent; padding: 2px; }}
QPushButton[star="true"]:hover {{ background: {c['hover']}; border-radius: 6px; }}
QPushButton[chip="true"] {{ border-radius: 14px; padding: 5px 12px; }}
QPushButton[chip="true"]:checked {{ background: {c['accent_soft']}; color: {c['accent']}; border-color: {c['accent']}; }}
QLineEdit, QPlainTextEdit, QTextEdit, QTextBrowser, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 8px; padding: 6px 8px;
    selection-background-color: {c['accent']}; selection-color: {c['accent_text']}; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
    border: 1px solid {c['accent']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {c['surface']}; border: 1px solid {c['border']}; selection-background-color: {c['accent_soft']};
    selection-color: {c['text']}; outline: none; }}
QCheckBox, QRadioButton {{ spacing: 8px; background: transparent; }}
QProgressBar {{ background: {c['surface2']}; border: none; border-radius: 4px; height: 8px; text-align: center; color: transparent; }}
QProgressBar::chunk {{ background: {c['accent']}; border-radius: 4px; }}
QListWidget, QTreeWidget, QTableWidget {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 8px;
    alternate-background-color: {c['bg']}; gridline-color: {c['border']}; }}
QListWidget::item, QTreeWidget::item {{ padding: 4px; }}
QListWidget::item:selected, QTreeWidget::item:selected, QTableWidget::item:selected {{ background: {c['accent_soft']}; color: {c['text']}; }}
QHeaderView::section {{ background: {c['surface2']}; color: {c['text2']}; border: none; border-bottom: 1px solid {c['border']};
    padding: 6px 8px; font-weight: 600; }}
QTableCornerButton::section {{ background: {c['surface2']}; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {c['border']}; border-radius: 4px; min-height: 28px; }}
QScrollBar::handle:vertical:hover {{ background: {c['text2']}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {c['border']}; border-radius: 4px; min-width: 28px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QMenu {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 8px; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {c['accent_soft']}; }}
QStatusBar {{ background: {c['sidebar']}; border-top: 1px solid {c['border']}; color: {c['text2']}; }}
QStatusBar::item {{ border: none; }}
QMessageBox {{ background: {c['bg']}; }}
"""


def _palette(c: dict[str, str]) -> QPalette:
    p = QPalette()
    q = QColor
    for role, key in [(QPalette.ColorRole.Window, "bg"), (QPalette.ColorRole.Base, "surface"),
                      (QPalette.ColorRole.AlternateBase, "bg"), (QPalette.ColorRole.Button, "surface"),
                      (QPalette.ColorRole.Text, "text"), (QPalette.ColorRole.WindowText, "text"),
                      (QPalette.ColorRole.ButtonText, "text"), (QPalette.ColorRole.ToolTipBase, "surface"),
                      (QPalette.ColorRole.ToolTipText, "text"), (QPalette.ColorRole.Highlight, "accent"),
                      (QPalette.ColorRole.HighlightedText, "accent_text"),
                      (QPalette.ColorRole.PlaceholderText, "text2"), (QPalette.ColorRole.Link, "accent")]:
        p.setColor(role, q(c[key]))
    return p


class ThemeManager(QObject):
    changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.mode = "system"
        self.colors: dict[str, str] = dict(LIGHT)
        self.is_dark = False
        self._sys_dark_fallback: bool | None = None
        self._app: QApplication | None = None

    def attach(self, app: QApplication, mode: str) -> None:
        self._app = app
        # remember the OS palette before we restyle: used when Qt cannot report a color scheme
        self._sys_dark_fallback = app.palette().color(QPalette.ColorRole.Window).lightness() < 128
        app.setStyle("Fusion")
        try:
            app.styleHints().colorSchemeChanged.connect(lambda *_: self.mode == "system" and self.apply(self.mode))
        except AttributeError:
            pass  # Qt < 6.5: no live OS change notification
        self.apply(mode)

    def system_is_dark(self) -> bool:
        assert self._app is not None
        cs = self._app.styleHints().colorScheme()
        if cs == Qt.ColorScheme.Dark:
            return True
        if cs == Qt.ColorScheme.Light:
            return False
        return bool(self._sys_dark_fallback)

    def apply(self, mode: str) -> None:
        assert self._app is not None
        self.mode = mode if mode in ("system", "light", "dark") else "system"
        self.is_dark = self.system_is_dark() if self.mode == "system" else self.mode == "dark"
        self.colors = dict(DARK if self.is_dark else LIGHT)
        self._app.setPalette(_palette(self.colors))
        self._app.setStyleSheet(build_qss(self.colors))
        self.changed.emit()


manager = ThemeManager()
