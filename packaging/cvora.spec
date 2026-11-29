# PyInstaller spec for CVora (one-folder, windowed).
# Build with packaging\build.ps1, which also runs the self-test and Inno Setup.
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).parent

datas = [
    (str(ROOT / "cvora" / "app" / "assets"), "cvora/app/assets"),
    (str(ROOT / "tools" / "tectonic" / "tectonic.exe"), "tectonic"),
    (str(ROOT / ".cache" / "tectonic"), "tectonic-cache"),
]

hiddenimports = (
    ["keyring.backends.Windows"]
    + collect_submodules("win32ctypes")
)

a = Analysis(
    [str(ROOT / "packaging" / "cvora_entry.py")],
    pathex=[str(ROOT)],
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "matplotlib", "numpy", "pandas", "pytest", "pdfplumber", "pdfminer",
              "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets", "PySide6.Qt3DCore",
              "PySide6.QtMultimedia", "PySide6.QtWebEngineCore", "PySide6.QtCharts", "PySide6.QtDataVisualization",
              "PySide6.QtPdf", "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtDesigner", "PySide6.QtHelp",
              "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "PySide6.QtSvg", "PySide6.QtXml"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="CVora",
    icon=str(ROOT / "brand" / "ico" / "cvora.ico"),
    console=False,
    disable_windowed_traceback=False,
    version=str(ROOT / "packaging" / "version_info.txt"),
)
coll = COLLECT(exe, a.binaries, a.datas, name="CVora")
