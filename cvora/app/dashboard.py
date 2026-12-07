from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QStackedWidget,
                               QVBoxLayout, QWidget)

from ..core.extract import build_posting
from .onboarding import CheckDialog, SetupWizard
from .orb import STATE_TEXT, mark_path
from .pages.home import HomePage
from .pages.profile import ProfilePage
from .pages.resumes import ResumesPage
from .pages.settings import SettingsPage
from .pages.workspace import WorkspacePage
from .theme import C, app_icon
from .widgets import ManualJobDialog, button, label

NAV = [("home", "Home", "home"), ("resumes", "Resumes", "resumes"), ("profile", "My profile", "profile"),
       ("settings", "Settings", "settings")]


class Logo(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(26, 26)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path, a, b = mark_path()
        p.scale(26 / 100, 26 / 100)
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
        self.resize(1180, 800)
        self.setMinimumSize(QSize(900, 600))
        central = QWidget()
        h = QHBoxLayout(central)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)

        nav = QFrame()
        nav.setObjectName("Nav")
        nav.setFixedWidth(220)
        nl = QVBoxLayout(nav)
        nl.setContentsMargins(14, 20, 14, 16)
        nl.setSpacing(4)
        brand = QHBoxLayout()
        brand.setSpacing(10)
        brand.addWidget(Logo())
        word = QLabel("CVora")
        word.setStyleSheet("font-size:18px; font-weight:650; background:transparent;")
        brand.addWidget(word)
        brand.addStretch(1)
        nl.addLayout(brand)
        nl.addSpacing(22)
        self.group = QButtonGroup(self)
        self.buttons = {}
        for key, text, icon in NAV:
            b = button(text, icon=icon)
            b.setObjectName("NavButton")
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, k=key: self.go(k))
            self.group.addButton(b)
            self.buttons[key] = b
            nl.addWidget(b)
        nl.addStretch(1)
        self.status_lbl = label("", "Muted", wrap=True)
        nl.addWidget(self.status_lbl)
        from .theme import MODE
        self.mode_b = button("Light mode" if MODE == "dark" else "Dark mode", icon="sun" if MODE == "dark" else "moon",
                             kind="Ghost", tip="Switch between light and dark (or choose System in Settings)")
        self.mode_b.clicked.connect(self._toggle_mode)
        nl.addWidget(self.mode_b)
        h.addWidget(nav)

        self.stack = QStackedWidget()
        self.pages = {"home": HomePage(ctl), "resumes": ResumesPage(ctl), "profile": ProfilePage(ctl),
                      "settings": SettingsPage(ctl), "workspace": WorkspacePage(ctl)}
        for p in self.pages.values():
            self.stack.addWidget(p)
        h.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        home = self.pages["home"]
        home.go.connect(self.go)
        home.open_job.connect(self.open_job)
        home.add_job.connect(self.add_job)
        home.start_setup.connect(self.start_setup)
        home.check.connect(self.check)
        home.import_resume.connect(self.import_resume)
        self.pages["resumes"].open_job.connect(self.open_job)
        self.pages["workspace"].back.connect(lambda: self.go("resumes"))
        self.pages["settings"].check_requested.connect(self.check)
        ctl.state_changed.connect(self._state)
        ctl.resume_finished.connect(self._finished)
        for i, (key, _, _) in enumerate(NAV):
            QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self, activated=lambda k=key: self.go(k))
        QShortcut(QKeySequence("Ctrl+N"), self, activated=self.add_job)
        self._state(ctl.state, ctl.detail)
        self.go("home")

    # ------------------------------------------------------------ navigation
    def current_page(self) -> str:
        w = self.stack.currentWidget()
        return next((k for k, v in self.pages.items() if v is w), "home")

    def go(self, key: str):
        if key == "editor" or key == "preview" or key == "analysis":
            if self.ctl.current_job_id:
                self.open_job(self.ctl.current_job_id, tab=key)
            return
        if key not in self.pages:
            return
        prof = self.pages["profile"]
        if self.stack.currentWidget() is prof and key != "profile" and prof.dirty:
            r = QMessageBox.question(self, "Unsaved changes", "Save your profile changes first?",
                                     QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
            if r == QMessageBox.Cancel or (r == QMessageBox.Save and not prof.save()):
                self.buttons["profile"].setChecked(True)
                return
            if r == QMessageBox.Discard:
                prof.load()
        self.stack.setCurrentWidget(self.pages[key])
        nav_key = "resumes" if key == "workspace" else key
        if nav_key in self.buttons:
            self.buttons[nav_key].setChecked(True)

    def open_job(self, job_id: str, tab: str | None = None):
        self.ctl.current_job_id = job_id
        self.ctl.store.set_setting("current_job_id", job_id)
        self.pages["workspace"].open(job_id, tab=tab)
        self.go("workspace")

    # ------------------------------------------------------------ actions
    def add_job(self):
        if self.ctl.profile() is None:
            QMessageBox.information(self, "Your profile first", "Add your Master Resume before tailoring for a job.")
            self.go("profile")
            return
        d = ManualJobDialog(self)
        if d.exec():
            posting = build_posting(source="manual", **d.values())
            res = self.ctl.submit_job(posting, "manual")
            if res.get("action") == "busy":
                QMessageBox.information(self, "Busy", res.get("message", "CVora is busy."))
                return
            self.open_job(res.get("job_id") or posting.id, tab="analysis")

    def import_resume(self):
        self.go("profile")
        QTimer.singleShot(50, self.pages["profile"]._import)

    def start_setup(self):
        w = SetupWizard(self.ctl, self)
        w.want_import.connect(self.import_resume)
        w.want_profile.connect(lambda: self.go("profile"))
        w.exec()
        self.pages["home"].refresh()

    def check(self):
        d = CheckDialog(self.ctl, self)
        d.fix.connect(lambda k: {"profile": lambda: self.go("profile"), "setup": self.start_setup,
                                 "settings": lambda: self.go("settings")}[k]())
        d.exec()

    def maybe_onboard(self):
        """Show setup on first launch until it's done (or the profile exists and the browser has connected)."""
        if self.ctl.store.get_setting("onboarding_done"):
            return
        if self.ctl.profile() is None or not self.ctl.store.get_setting("extension_seen"):
            QTimer.singleShot(400, self.start_setup)

    def _toggle_mode(self):
        from .theme import MODE
        self.ctl.set_setting("theme", "light" if MODE == "dark" else "dark")

    # ------------------------------------------------------------ state
    def _state(self, state: str, detail: str):
        busy = state in ("apply_detected", "extracting", "analyzing", "generating", "compiling")
        self.status_lbl.setText(STATE_TEXT.get(state, state) if busy or state in ("ready", "error") else "")

    def _finished(self, res):
        self.pages["home"].refresh()

    def show_and_raise(self, page: str | None = None):
        if page:
            self.go(page)
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, e):
        prof = self.pages["profile"]
        if prof.dirty:
            r = QMessageBox.question(self, "Unsaved changes", "Save your profile changes first?",
                                     QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
            if r == QMessageBox.Cancel or (r == QMessageBox.Save and not prof.save()):
                e.ignore()
                return
            if r == QMessageBox.Discard:
                prof.load()
        e.ignore()
        self.hide()      # CVora keeps running with the orb and tray
