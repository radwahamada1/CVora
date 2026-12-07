"""Visual theme: light and dark palettes from the approved brand tokens
(brand/tokens). `C` always holds the active palette; `ORB` is fixed (the
floating orb is a dark object on any desktop)."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPalette

ASSETS = Path(__file__).resolve().parent / "assets"

DARK = {
    "bg": "#18181D", "bg-deep": "#121216", "surface": "#202027", "surface-2": "#26262E",
    "surface-hover": "#2C2C36", "border": "#33333E", "border-strong": "#454553",
    "text": "#F4F3EF", "text-2": "#B4B3BE", "muted": "#8E8D99",
    "accent": "#8B7CF7", "accent-strong": "#A99CF9", "accent-soft": "#2A2640", "on-accent": "#18181D",
    "success": "#7EE8C8", "warning": "#F2C46D", "danger": "#F2727F",
    "success-soft": "#18312A", "warning-soft": "#352C17", "danger-soft": "#3A1D22",
}
LIGHT = {
    "bg": "#F7F6F2", "bg-deep": "#EFEEE9", "surface": "#FFFFFF", "surface-2": "#F9F8F5",
    "surface-hover": "#F0EFEA", "border": "#E4E2DB", "border-strong": "#CFCDC4",
    "text": "#18181D", "text-2": "#55545F", "muted": "#6A6974",
    "accent": "#5A49D6", "accent-strong": "#4636B8", "accent-soft": "#ECE9FD", "on-accent": "#FFFFFF",
    "success": "#13785C", "warning": "#8A5A00", "danger": "#B4232F",
    "success-soft": "#E3F5EE", "warning-soft": "#FBF0DA", "danger-soft": "#FBE5E7",
}
ORB = dict(DARK)            # the orb never changes with the app theme
C = dict(DARK)              # active palette (mutated in place by apply)
MODE = "dark"

FONT_FAMILY = "Inter"
ICON_FONT = "Segoe MDL2 Assets"   # ships with Windows 10 and 11
ICONS = {
    "home": "", "resumes": "", "profile": "", "settings": "", "add": "",
    "back": "", "download": "", "open": "", "refresh": "", "check": "",
    "warning": "", "info": "", "sun": "", "moon": "", "import": "",
    "browser": "", "spark": "", "delete": "", "search": "", "copy": "",
    "link": "", "shield": "", "chevron": "",
}


def load_fonts() -> str:
    global FONT_FAMILY, ICON_FONT
    import os
    icon_file = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "segmdl2.ttf"
    if icon_file.exists():
        fid = QFontDatabase.addApplicationFont(str(icon_file))
        fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
        if fams:
            ICON_FONT = fams[0]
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


def resolve(mode: str) -> str:
    """'system' follows Windows' app theme."""
    if mode in ("light", "dark"):
        return mode
    try:
        from .winsys import apps_use_light_theme
        return "light" if apps_use_light_theme() else "dark"
    except Exception:
        return "dark"


def apply(app, mode: str = "system") -> str:
    global MODE
    MODE = resolve(mode)
    C.clear()
    C.update(LIGHT if MODE == "light" else DARK)
    fam = load_fonts()
    font = QFont(fam, 10)
    font.setHintingPreference(QFont.PreferNoHinting)
    app.setFont(font)
    pal = QPalette()
    for role, key in ((QPalette.Window, "bg"), (QPalette.Base, "surface"), (QPalette.AlternateBase, "surface-2"),
                      (QPalette.Text, "text"), (QPalette.WindowText, "text"), (QPalette.Button, "surface"),
                      (QPalette.ButtonText, "text"), (QPalette.Highlight, "accent"),
                      (QPalette.HighlightedText, "on-accent"), (QPalette.ToolTipBase, "surface"),
                      (QPalette.ToolTipText, "text"), (QPalette.PlaceholderText, "muted"), (QPalette.Link, "accent")):
        pal.setColor(role, QColor(C[key]))
    app.setPalette(pal)
    app.setStyleSheet(qss())
    return MODE


def qss() -> str:
    c = C
    return f"""
* {{ outline: 0; }}
QWidget {{ color: {c['text']}; font-size: 13px; }}
QMainWindow, #Page, QDialog {{ background: {c['bg']}; }}
#Nav {{ background: {c['bg-deep']}; border-right: 1px solid {c['border']}; }}
#NavButton {{ text-align: left; padding: 10px 12px; border: 0; border-radius: 10px; color: {c['text-2']};
              background: transparent; font-size: 13px; }}
#NavButton:hover {{ background: {c['surface-hover']}; color: {c['text']}; }}
#NavButton:checked {{ background: {c['accent-soft']}; color: {c['accent']}; font-weight: 600; }}
#H1 {{ font-size: 24px; font-weight: 650; }}
#H2 {{ font-size: 15px; font-weight: 600; }}
#Hero {{ font-size: 18px; font-weight: 600; }}
#Muted {{ color: {c['muted']}; }}
#Secondary {{ color: {c['text-2']}; }}
#Card {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 14px; }}
#CardFlat {{ background: {c['surface-2']}; border: 1px solid {c['border']}; border-radius: 12px; }}
#AccentCard {{ background: {c['accent-soft']}; border: 1px solid {c['accent-soft']}; border-radius: 14px; }}
#Icon {{ font-family: "{ICON_FONT}"; }}
QPushButton {{ background: {c['surface']}; border: 1px solid {c['border-strong']}; border-radius: 10px;
               padding: 8px 16px; color: {c['text']}; min-height: 20px; }}
QPushButton:hover {{ background: {c['surface-hover']}; }}
QPushButton:pressed {{ background: {c['border']}; }}
QPushButton:disabled {{ color: {c['muted']}; border-color: {c['border']}; }}
QPushButton#Primary {{ background: {c['accent']}; border-color: {c['accent']}; color: {c['on-accent']}; font-weight: 600; }}
QPushButton#Primary:hover {{ background: {c['accent-strong']}; border-color: {c['accent-strong']}; }}
QPushButton#Primary:disabled {{ background: {c['border']}; border-color: {c['border']}; color: {c['muted']}; }}
QPushButton#Danger {{ color: {c['danger']}; }}
QPushButton#Ghost {{ background: transparent; border: 0; color: {c['text-2']}; padding: 6px 10px; }}
QPushButton#Ghost:hover {{ background: {c['surface-hover']}; color: {c['text']}; }}
QPushButton#Link {{ border: 0; background: transparent; color: {c['accent']}; padding: 2px 4px; text-align: left; }}
QPushButton#Link:hover {{ text-decoration: underline; }}
QPushButton#Segment {{ border-radius: 8px; padding: 6px 14px; background: transparent; border: 1px solid transparent; color: {c['text-2']}; }}
QPushButton#Segment:checked {{ background: {c['surface']}; border-color: {c['border-strong']}; color: {c['text']}; font-weight: 600; }}
#SegmentBar {{ background: {c['bg-deep']}; border: 1px solid {c['border']}; border-radius: 10px; }}
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox, QDateEdit {{
    background: {c['surface']}; border: 1px solid {c['border-strong']}; border-radius: 10px; padding: 7px 10px;
    selection-background-color: {c['accent']}; selection-color: {c['on-accent']}; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus {{ border: 1px solid {c['accent']}; }}
QComboBox::drop-down {{ border: 0; width: 24px; }}
QComboBox QAbstractItemView {{ background: {c['surface']}; border: 1px solid {c['border']}; selection-background-color: {c['surface-hover']}; selection-color: {c['text']}; }}
QCheckBox, QRadioButton {{ spacing: 8px; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 16px; height: 16px; }}
QTableWidget, QTreeWidget, QListWidget {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 12px;
    gridline-color: {c['border']}; alternate-background-color: {c['surface-2']}; }}
QTableWidget::item, QTreeWidget::item, QListWidget::item {{ padding: 7px; }}
QTableWidget::item:selected, QListWidget::item:selected, QTreeWidget::item:selected {{ background: {c['accent-soft']}; color: {c['text']}; }}
QHeaderView::section {{ background: {c['surface']}; color: {c['muted']}; border: 0; border-bottom: 1px solid {c['border']};
    padding: 9px 6px; font-weight: 600; font-size: 12px; }}
QScrollArea {{ border: 0; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {c['border-strong']}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {c['border-strong']}; border-radius: 4px; min-width: 30px; }}
QToolTip {{ background: {c['surface']}; color: {c['text']}; border: 1px solid {c['border']}; padding: 6px; border-radius: 6px; }}
QMenu {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 10px; padding: 4px; }}
QMenu::item {{ padding: 8px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {c['surface-hover']}; }}
QMenu::separator {{ height: 1px; background: {c['border']}; margin: 4px 8px; }}
QTabWidget::pane {{ border: 0; }}
QTabBar::tab {{ background: transparent; color: {c['text-2']}; padding: 9px 16px; border-bottom: 2px solid transparent; font-weight: 500; }}
QTabBar::tab:hover {{ color: {c['text']}; }}
QTabBar::tab:selected {{ color: {c['text']}; border-bottom-color: {c['accent']}; font-weight: 600; }}
QProgressBar {{ background: {c['bg-deep']}; border: 0; border-radius: 4px; height: 8px; text-align: center; }}
QProgressBar::chunk {{ background: {c['accent']}; border-radius: 4px; }}
QSplitter::handle {{ background: {c['border']}; }}
"""
