from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from ..core.extract import build_posting
from .orb import mark_path
from .pages.analysis import AnalysisPage
from .pages.editor import EditorPage
from .pages.history import HistoryPage
from .pages.home import HomePage
from .pages.preview import PreviewPage
from .pages.profile import ProfilePage
from .pages.settings import SettingsPage
from .theme import C, app_icon
from .widgets import ManualJobDialog, label

NAV = [("home", "Home"), ("analysis", "Job analysis"), ("editor", "Resume editor"), ("preview", "Preview"),
       ("history", "History"), ("profile", "Master Resume"), ("settings", "Settings")]


class Logo(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(28, 28)

    def paintEvent(self, e):
        from PySide6.QtGui import QColor, QPainter, QPen
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path, a, b = mark_path()
        p.scale(28 / 100, 28 / 100)
        p.setPen(QPen(QColor(C["text"]), 9, Qt.SolidLine, Qt.RoundCap))
        p.drawPath(path)
        p.setPen(QPen(QColor(C["accent"]), 9, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(a, b)


class Dashboard(QMainWindow):
    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        self.setWindowTitle("CVora")
        self.setWindowIcon(app_icon())
        self.resize(1180, 780)
        self.setMinimumSize(QSize(920, 600))
        central = QWidget()
        h = QHBoxLayout(central)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        nav = QFrame()
        nav.setObjectName("Nav")
        nav.setFixedWidth(212)
        nl = QVBoxLayout(nav)
        nl.setContentsMargins(14, 18, 14, 14)
        nl.setSpacing(4)
        brand = QHBoxLayout()
        brand.addWidget(Logo())
        word = QLabel("CVora")
        word.setStyleSheet("font-size:17px; font-weight:600; letter-spacing:0.2px;")
        brand.addWidget(word)
        brand.addStretch(1)
        nl.addLayout(brand)
        nl.addSpacing(18)
        self.group = QButtonGroup(self)
        self.buttons: dict[str, QPushButton] = {}
        for key, text in NAV:
            b = QPushButton(text)
            b.setObjectName("NavButton")
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, k=key: self.go(k))
            self.group.addButton(b)
            self.buttons[key] = b
            nl.addWidget(b)
        nl.addStretch(1)
        self.state_lbl = label("", "Muted", wrap=True)
        nl.addWidget(self.state_lbl)
        h.addWidget(nav)

        self.stack = QStackedWidget()
        self.pages = {
            "home": HomePage(ctl), "analysis": AnalysisPage(ctl), "editor": EditorPage(ctl),
            "preview": PreviewPage(ctl), "history": HistoryPage(ctl), "profile": ProfilePage(ctl),
            "settings": SettingsPage(ctl),
        }
        for p in self.pages.values():
            self.stack.addWidget(p)
        h.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        hp = self.pages["home"]
        hp.go.connect(self.go)
        hp.open_job.connect(self.open_job)
        hp.add_job.connect(self.add_job)
        self.pages["history"].open_job.connect(self.open_job)
        self.pages["editor"].go.connect(self.go)
        self.pages["preview"].go.connect(self.go)
        ctl.state_changed.connect(self._state)
        ctl.job_captured.connect(lambda jid, trig: self.pages["analysis"].show_job(jid))
        ctl.resume_finished.connect(self._finished)
        for i, (key, _) in enumerate(NAV):
            QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self, activated=lambda k=key: self.go(k))
        QShortcut(QKeySequence("Ctrl+N"), self, activated=self.add_job)
        self.go("home" if ctl.profile() else "profile")

    def go(self, key: str):
        if key not in self.pages:
            return
        cur = self.stack.currentWidget()
        if cur is self.pages["profile"] and key != "profile" and self.pages["profile"].dirty:
            r = QMessageBox.question(self, "Unsaved changes", "Save your Master Resume changes first?",
                                     QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
            if r == QMessageBox.Cancel:
                self.buttons["profile"].setChecked(True)
                return
            if r == QMessageBox.Save and not self.pages["profile"].save():
                self.buttons["profile"].setChecked(True)
                return
            if r == QMessageBox.Discard:
                self.pages["profile"].load()
        self.stack.setCurrentWidget(self.pages[key])
        self.buttons[key].setChecked(True)

    def open_job(self, job_id: str):
        self.ctl.current_job_id = job_id
        self.ctl.store.set_setting("current_job_id", job_id)
        self.pages["analysis"].show_job(job_id)
        rs = self.ctl.store.list_resumes(job_id)
        if rs:
            self.pages["editor"].show_resume(rs[0]["id"])
            self.pages["preview"].show_resume(rs[0]["id"])
        self.go("analysis")

    def add_job(self):
        if self.ctl.profile() is None:
            QMessageBox.information(self, "Master Resume first", "Set up your Master Resume before adding jobs.")
            self.go("profile")
            return
        d = ManualJobDialog(self)
        if d.exec():
            v = d.values()
            posting = build_posting(source="manual", **v)
            res = self.ctl.submit_job(posting, "manual")
            if res.get("action") == "busy":
                QMessageBox.information(self, "Busy", res.get("message", "CVora is busy."))
            self.pages["analysis"].show_job(res.get("job_id") or posting.id)
            self.go("analysis")

    def _state(self, state: str, detail: str):
        from .orb import STATE_TEXT
        self.state_lbl.setText(STATE_TEXT.get(state, state))

    def _finished(self, res):
        if res.resume_id:
            self.pages["analysis"].show_job(res.job_id)
            self.pages["editor"].show_resume(res.resume_id)
            self.pages["preview"].show_resume(res.resume_id)

    def show_and_raise(self, page: str | None = None):
        if page:
            self.go(page)
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, e):
        # closing the window keeps CVora running in the tray with the orb
        if self.pages["profile"].dirty:
            r = QMessageBox.question(self, "Unsaved changes", "Save your Master Resume changes first?",
                                     QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
            if r == QMessageBox.Cancel or (r == QMessageBox.Save and not self.pages["profile"].save()):
                e.ignore()
                return
            if r == QMessageBox.Discard:
                self.pages["profile"].load()
        e.ignore()
        self.hide()
