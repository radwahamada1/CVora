"""Visual theme from the approved brand tokens (brand/tokens). Dark UI is the
primary surface; colours here mirror tokens.json."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPalette

ASSETS = Path(__file__).resolve().parent / "assets"

C = {
    "bg": "#18181D", "bg-deep": "#111115", "surface": "#212129", "surface-hover": "#2C2C36",
    "border": "#3A3A46", "text": "#F4F3EF", "text-2": "#B4B3BE", "muted": "#8E8D99",
    "accent": "#8B7CF7", "accent-strong": "#CFC8FB", "on-accent": "#18181D",
    "success": "#7EE8C8", "warning": "#F2C46D", "danger": "#F2727F",
}

FONT_FAMILY = "Inter"


def load_fonts() -> str:
    global FONT_FAMILY
    f = ASSETS / "fonts" / "Inter-Variable.ttf"
    if f.exists():
        fid = QFontDatabase.addApplicationFont(str(f))
        fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
        FONT_FAMILY = fams[0] if fams else "Segoe UI"
    else:
        FONT_FAMILY = "Segoe UI"
    return FONT_FAMILY


def app_icon() -> QIcon:
    return QIcon(str(ASSETS / "icons" / "cvora.ico"))


def tray_icon(light_taskbar: bool) -> QIcon:
    name = "cvora-tray-light-taskbar.ico" if light_taskbar else "cvora-tray-dark-taskbar.ico"
    return QIcon(str(ASSETS / "icons" / name))


def apply(app) -> None:
    fam = load_fonts()
    font = QFont(fam, 10)
    font.setHintingPreference(QFont.PreferNoHinting)
    app.setFont(font)
    pal = QPalette()
    for role, key in ((QPalette.Window, "bg"), (QPalette.Base, "surface"), (QPalette.AlternateBase, "bg"),
                      (QPalette.Text, "text"), (QPalette.WindowText, "text"), (QPalette.Button, "surface"),
                      (QPalette.ButtonText, "text"), (QPalette.Highlight, "accent"),
                      (QPalette.HighlightedText, "on-accent"), (QPalette.ToolTipBase, "surface"),
                      (QPalette.ToolTipText, "text"), (QPalette.PlaceholderText, "muted"), (QPalette.Link, "accent")):
        pal.setColor(role, QColor(C[key]))
    app.setPalette(pal)
    app.setStyleSheet(QSS)


QSS = f"""
* {{ outline: 0; }}
QWidget {{ color: {C['text']}; font-size: 13px; }}
QMainWindow, #Page {{ background: {C['bg']}; }}
#Nav {{ background: {C['bg-deep']}; border-right: 1px solid {C['border']}; }}
#NavButton {{ text-align: left; padding: 9px 14px; border: 0; border-radius: 8px; color: {C['text-2']};
              background: transparent; font-size: 13px; }}
#NavButton:hover {{ background: {C['surface']}; color: {C['text']}; }}
#NavButton:checked {{ background: {C['surface-hover']}; color: {C['text']}; }}
#H1 {{ font-size: 22px; font-weight: 600; }}
#H2 {{ font-size: 15px; font-weight: 600; }}
#Muted {{ color: {C['muted']}; }}
#Secondary {{ color: {C['text-2']}; }}
#Card {{ background: {C['surface']}; border: 1px solid {C['border']}; border-radius: 12px; }}
#Badge {{ border-radius: 9px; padding: 2px 8px; font-size: 11px; font-weight: 600; }}
QPushButton {{ background: {C['surface']}; border: 1px solid {C['border']}; border-radius: 8px;
               padding: 7px 14px; color: {C['text']}; }}
QPushButton:hover {{ background: {C['surface-hover']}; }}
QPushButton:disabled {{ color: {C['muted']}; }}
QPushButton#Primary {{ background: {C['accent']}; border-color: {C['accent']}; color: {C['on-accent']}; font-weight: 600; }}
QPushButton#Primary:hover {{ background: {C['accent-strong']}; }}
QPushButton#Danger {{ color: {C['danger']}; }}
QPushButton#Link {{ border: 0; background: transparent; color: {C['accent']}; padding: 2px 4px; }}
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox, QDateEdit {{
    background: {C['bg']}; border: 1px solid {C['border']}; border-radius: 8px; padding: 6px 8px;
    selection-background-color: {C['accent']}; selection-color: {C['on-accent']}; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus {{ border-color: {C['accent']}; }}
QComboBox::drop-down {{ border: 0; width: 22px; }}
QComboBox QAbstractItemView {{ background: {C['surface']}; border: 1px solid {C['border']}; selection-background-color: {C['surface-hover']}; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 16px; height: 16px; }}
QTableWidget, QTreeWidget, QListWidget {{ background: {C['surface']}; border: 1px solid {C['border']}; border-radius: 10px;
    gridline-color: {C['border']}; alternate-background-color: {C['bg']}; }}
QTableWidget::item, QTreeWidget::item, QListWidget::item {{ padding: 6px; }}
QTableWidget::item:selected, QListWidget::item:selected, QTreeWidget::item:selected {{ background: {C['surface-hover']}; color: {C['text']}; }}
QHeaderView::section {{ background: {C['surface']}; color: {C['muted']}; border: 0; border-bottom: 1px solid {C['border']};
    padding: 8px 6px; font-weight: 600; font-size: 12px; }}
QScrollArea {{ border: 0; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {C['border']}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {C['border']}; border-radius: 4px; min-width: 30px; }}
QToolTip {{ background: {C['surface']}; color: {C['text']}; border: 1px solid {C['border']}; padding: 6px; border-radius: 6px; }}
QMenu {{ background: {C['surface']}; border: 1px solid {C['border']}; border-radius: 8px; padding: 4px; }}
QMenu::item {{ padding: 7px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {C['surface-hover']}; }}
QMenu::separator {{ height: 1px; background: {C['border']}; margin: 4px 8px; }}
QTabWidget::pane {{ border: 0; }}
QTabBar::tab {{ background: transparent; color: {C['text-2']}; padding: 8px 14px; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {C['text']}; border-bottom-color: {C['accent']}; }}
QProgressBar {{ background: {C['bg']}; border: 1px solid {C['border']}; border-radius: 4px; height: 8px; text-align: center; }}
QProgressBar::chunk {{ background: {C['accent']}; border-radius: 4px; }}
QSplitter::handle {{ background: {C['border']}; }}
"""
