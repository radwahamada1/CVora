"""CVora desktop entry point."""
from __future__ import annotations

import ctypes
import getpass
import logging
import logging.handlers
import re
import sys

from PySide6.QtCore import QAbstractNativeEventFilter, QTimer
from PySide6.QtGui import QAction, QGuiApplication
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from .. import __version__, paths
from . import theme, winsys

log = logging.getLogger("cvora")


class Scrubber(logging.Filter):
    """Keep personal data out of log files: emails, phone numbers, URLs with
    paths, pydantic input echoes, and anything very long."""
    PATTERNS = [(re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "<email>"),
                (re.compile(r"\+?\d[\d\s().-]{7,}\d"), "<number>"),
                (re.compile(r"https?://\S+"), "<url>"),
                (re.compile(r"input_value=.*?(?=, input_type|\]|$)", re.S), "input_value=<redacted>")]

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        if record.exc_info and not record.exc_text:
            record.exc_text = logging.Formatter().formatException(record.exc_info)
        for pat, rep in self.PATTERNS:
            msg = pat.sub(rep, msg)
            if record.exc_text:
                record.exc_text = pat.sub(rep, record.exc_text)
        record.msg, record.args = msg[:2000], ()
        return True


def setup_logging() -> None:
    h = logging.handlers.RotatingFileHandler(paths.logs_dir() / "cvora.log", maxBytes=1_000_000, backupCount=3,
                                             encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    h.addFilter(Scrubber())
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(h)
    sys.excepthook = lambda t, v, tb: log.critical("unhandled error", exc_info=(t, v, tb))


class HotkeyFilter(QAbstractNativeEventFilter):
    WM_HOTKEY = 0x0312
    ID = 0xC70A

    def __init__(self, callback):
        super().__init__()
        self.callback = callback
        self.registered = False

    def register(self) -> bool:
        MOD_ALT, MOD_CONTROL, MOD_NOREPEAT = 0x1, 0x2, 0x4000
        self.registered = bool(ctypes.windll.user32.RegisterHotKey(None, self.ID, MOD_ALT | MOD_CONTROL | MOD_NOREPEAT,
                                                                   ord("C")))
        return self.registered

    def unregister(self):
        if self.registered:
            ctypes.windll.user32.UnregisterHotKey(None, self.ID)
            self.registered = False

    def nativeEventFilter(self, event_type, message):
        if event_type == b"windows_generic_MSG":
            from ctypes import wintypes
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == self.WM_HOTKEY and msg.wParam == self.ID:
                self.callback()
                return True, 0
        return False, 0


class App:
    def __init__(self, argv: list[str]):
        winsys.set_app_user_model_id()
        self.qapp = QApplication(argv)
        self.qapp.setApplicationName("CVora")
        self.qapp.setApplicationVersion(__version__)
        self.qapp.setQuitOnLastWindowClosed(False)
        self.qapp.setWindowIcon(theme.app_icon())
        self.background = "--background" in argv

    # ------------------------------------------------------------ single instance
    def claim_instance(self) -> bool:
        name = f"CVora-{getpass.getuser()}"
        sock = QLocalSocket()
        sock.connectToServer(name)
        if sock.waitForConnected(300):
            sock.write(b"show")
            sock.flush()
            sock.waitForBytesWritten(300)
            return False
        QLocalServer.removeServer(name)
        self.server = QLocalServer()
        self.server.listen(name)
        self.server.newConnection.connect(self._other_instance)
        return True

    def _other_instance(self):
        c = self.server.nextPendingConnection()
        c.waitForReadyRead(200)
        self.dashboard.show_and_raise()

    # ------------------------------------------------------------ build
    def run(self) -> int:
        if not self.claim_instance():
            return 0
        setup_logging()
        log.info("CVora %s starting", __version__)
        from .controller import Controller
        from .dashboard import Dashboard
        from .orb import Orb

        self.ctl = ctl = Controller()
        theme.apply(self.qapp, ctl.setting("theme"))
        self.dashboard = Dashboard(ctl)
        self._follow_system_theme()
        self.orb = Orb(ctl.setting("orb_size"))
        self.orb.set_glow(bool(ctl.setting("orb_glow")))
        self.orb.restore_position(ctl.setting("orb_pos"))
        self.orb.clicked.connect(self._orb_clicked)
        self.orb.moved.connect(lambda p: ctl.set_setting("orb_pos", {"x": p.x(), "y": p.y()}))
        self.orb.menu_requested.connect(self._orb_menu)
        self.orb.bubble.clicked.connect(lambda: self.dashboard.show_and_raise(self._bubble_target))
        self._bubble_target = "preview"

        self.tray = QSystemTrayIcon(theme.tray_icon(winsys.taskbar_is_light()))
        self.tray.setToolTip("CVora")
        self.tray.setContextMenu(self._build_menu(QMenu()))
        self.tray.activated.connect(lambda r: r == QSystemTrayIcon.Trigger and self.dashboard.show_and_raise())
        self.tray.messageClicked.connect(lambda: self.dashboard.show_and_raise(self._bubble_target))
        self.tray.show()

        ctl.state_changed.connect(self._state)
        ctl.notify.connect(self._notify)
        ctl.consent_needed.connect(self._consent)
        ctl.settings_changed.connect(self._setting_changed)
        ctl.start()
        if ctl.bridge.error:
            self._notify("Browser connection unavailable", ctl.bridge.error)

        self.hotkey = HotkeyFilter(lambda: self.dashboard.show_and_raise())
        self.qapp.installNativeEventFilter(self.hotkey)
        if ctl.setting("hotkey_enabled") and not self.hotkey.register():
            log.warning("Ctrl+Alt+C is used by another program")

        if ctl.setting("orb_visible"):
            self.orb.show()
        if not (self.background or ctl.setting("start_minimized")) or ctl.profile() is None:
            self.dashboard.show_and_raise()
            self.dashboard.maybe_onboard()
        self.qapp.aboutToQuit.connect(self._quit_cleanup)
        return self.qapp.exec()

    def _build_menu(self, m: QMenu) -> QMenu:
        m.addAction("Open CVora", lambda: self.dashboard.show_and_raise())
        m.addAction("Add a job…", lambda: (self.dashboard.show_and_raise(), self.dashboard.add_job()))
        m.addSeparator()
        self.act_orb = QAction("Show orb", m, checkable=True)
        self.act_orb.setChecked(bool(self.ctl.setting("orb_visible")))
        self.act_orb.toggled.connect(lambda v: self.ctl.set_setting("orb_visible", v))
        m.addAction(self.act_orb)
        self.act_pause = QAction("Pause job detection", m, checkable=True)
        self.act_pause.setChecked(bool(self.ctl.setting("detection_paused")))
        self.act_pause.toggled.connect(lambda v: self.ctl.set_setting("detection_paused", v))
        m.addAction(self.act_pause)
        m.addSeparator()
        m.addAction("Quit CVora", self.quit)
        return m

    def _orb_menu(self, pos):
        m = QMenu()
        m.addAction("Open CVora", lambda: self.dashboard.show_and_raise())
        m.addAction("Add a job…", lambda: (self.dashboard.show_and_raise(), self.dashboard.add_job()))
        if self.ctl.busy:
            m.addAction("Cancel current resume", self.ctl.cancel)
        m.addSeparator()
        pause = m.addAction("Resume job detection" if self.ctl.setting("detection_paused") else "Pause job detection")
        pause.triggered.connect(lambda: self.ctl.set_setting("detection_paused", not self.ctl.setting("detection_paused")))
        m.addAction("Hide orb", lambda: self.ctl.set_setting("orb_visible", False))
        m.addSeparator()
        m.addAction("Quit CVora", self.quit)
        m.exec(pos)

    def _orb_clicked(self):
        st = self.ctl.state
        page = {"ready": "preview", "error": "editor", "job_detected": "home"}.get(st)
        self.dashboard.show_and_raise(page)
        if st in ("ready", "error", "job_detected"):
            self.ctl.state_changed.emit("idle", "")
            self.ctl.state = "idle"

    def _state(self, state: str, detail: str):
        paused = self.ctl.setting("detection_paused")
        self.orb.set_state("paused" if paused and state == "idle" else state, detail)
        if state == "job_detected":
            self._bubble_target = "home"
            self.orb.notify("Job detected", detail + "\nClick Apply when you're ready, or open CVora.", 5)

    def _notify(self, title: str, body: str):
        self._bubble_target = "preview" if "ready" in title.lower() else "editor"
        if self.orb.isVisible():
            self.orb.notify(title, body)
        else:
            self.tray.showMessage(title, body, theme.app_icon(), 6000)

    def _consent(self, posting, trigger):
        from ..ai.providers import PROVIDERS
        from .pages.settings import DATA_FLOW
        prov = self.ctl.setting("ai_provider")
        self.dashboard.show_and_raise()
        box = QMessageBox(self.dashboard)
        box.setWindowTitle("Allow AI processing?")
        box.setText(f"CVora is about to use {PROVIDERS[prov]['label']} to tailor your resume.")
        box.setInformativeText(DATA_FLOW.get(prov, ""))
        allow = box.addButton("Allow", QMessageBox.AcceptRole)
        offline = box.addButton("Use offline mode this time", QMessageBox.ActionRole)
        box.addButton(QMessageBox.Cancel)
        box.exec()
        if box.clickedButton() is allow:
            self.ctl.give_consent(prov)
            self.ctl.submit_job(posting, trigger)
        elif box.clickedButton() is offline:
            self.ctl.run_pipeline(posting, offline=True)

    def _follow_system_theme(self):
        """In System mode, follow Windows when the user switches light/dark."""
        hints = self.qapp.styleHints()
        if hasattr(hints, "colorSchemeChanged"):
            hints.colorSchemeChanged.connect(lambda *_: self.ctl.setting("theme") == "system" and self.rebuild_ui())

    def rebuild_ui(self):
        """Re-theme by rebuilding the window (every page reads the active palette when built)."""
        from .dashboard import Dashboard
        old = self.dashboard
        page = old.current_page()
        job = self.ctl.current_job_id
        visible, geom = old.isVisible(), old.saveGeometry()
        theme.apply(self.qapp, self.ctl.setting("theme"))
        self.dashboard = Dashboard(self.ctl)
        self.dashboard.restoreGeometry(geom)
        if page == "workspace" and job:
            self.dashboard.open_job(job)
        else:
            self.dashboard.go(page)
        if visible:
            self.dashboard.show()
        old.hide()
        old.deleteLater()

    def _setting_changed(self, key: str):
        c = self.ctl
        if key == "theme":
            self.rebuild_ui()
            return
        if key == "orb_visible":
            self.orb.setVisible(bool(c.setting("orb_visible")))
            self.act_orb.blockSignals(True)
            self.act_orb.setChecked(bool(c.setting("orb_visible")))
            self.act_orb.blockSignals(False)
        elif key == "orb_glow":
            self.orb.set_glow(bool(c.setting("orb_glow")))
        elif key == "orb_size":
            self.orb.set_size(c.setting("orb_size"))
            self.orb.ensure_on_screen()
        elif key == "detection_paused":
            self.act_pause.blockSignals(True)
            self.act_pause.setChecked(bool(c.setting("detection_paused")))
            self.act_pause.blockSignals(False)
            self._state(c.state, c.detail)
        elif key == "hotkey_enabled":
            self.hotkey.unregister()
            if c.setting("hotkey_enabled"):
                self.hotkey.register()

    def quit(self):
        if self.ctl.busy and QMessageBox.question(self.dashboard if self.dashboard.isVisible() else None, "Quit CVora",
                                                  "CVora is still making a resume. Quit anyway?") != QMessageBox.Yes:
            return
        self.qapp.quit()

    def _quit_cleanup(self):
        self.hotkey.unregister()
        self.ctl.shutdown()
        self.tray.hide()
        log.info("CVora stopped")


def main() -> int:
    if "--selftest" in sys.argv:
        from .selftest import run
        return run()
    if "--wipe-data" in sys.argv:
        from .selftest import wipe
        return wipe()
    winsys.hold_app_mutex()
    return App(sys.argv).run()
