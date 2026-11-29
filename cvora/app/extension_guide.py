from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QPushButton, QVBoxLayout

from .. import paths
from .widgets import hbox, label


def extension_dir():
    return paths.extension_dir()


class ExtensionGuide(QDialog):
    def __init__(self, ctl, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Set up the CVora browser extension")
        self.setMinimumWidth(560)
        lay = QVBoxLayout(self)
        folder = extension_dir()
        steps = [
            "1. Open your browser's extensions page: <b>chrome://extensions</b> in Chrome, or "
            "<b>edge://extensions</b> in Edge.",
            "2. Turn on <b>Developer mode</b> (a switch on that page).",
            "3. Click <b>Load unpacked</b> and choose this folder:<br><code>" + str(folder) + "</code>",
            "4. Click the CVora icon in the toolbar, paste your pairing code and click <b>Connect</b>.",
        ]
        lay.addWidget(label("Chrome and Edge only install extensions silently from their stores. Until CVora is in "
                            "the stores, this one-time setup takes about a minute.", "Secondary", wrap=True))
        for s in steps:
            lay.addWidget(label(s, wrap=True, selectable=True))
        open_f = QPushButton("Open extension folder")
        open_f.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))))
        copy_p = QPushButton("Copy folder path")
        copy_p.clicked.connect(lambda: QGuiApplication.clipboard().setText(str(folder)))
        copy_t = QPushButton("Copy pairing code")
        copy_t.clicked.connect(lambda: QGuiApplication.clipboard().setText(ctl.pairing_token()))
        lay.addLayout(hbox(open_f, copy_p, copy_t, None))
        if not folder.exists():
            lay.addWidget(label(f"The extension folder is missing ({folder}). Reinstall CVora.", wrap=True))
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
