"""The running desktop shell: orb input, saved position, single instance,
global hotkey (real Win32 registration and WM_HOTKEY message), cancel."""
import ctypes
import json
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow
FIX = Path(__file__).parent / "fixtures"


def pump(app, cond, timeout=10):
    t0 = time.time()
    while time.time() - t0 < timeout:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    return False


def test_orb_drag_saves_position_and_click_opens(qapp):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from cvora.app.orb import Orb
    orb = Orb("medium")
    orb.move(300, 300)
    orb.show()
    moved, clicked = [], []
    orb.moved.connect(moved.append)
    orb.clicked.connect(lambda: clicked.append(1))

    def ev(kind, local, glob, buttons=Qt.LeftButton):
        return QMouseEvent(kind, QPointF(local), QPointF(glob), Qt.LeftButton, buttons, Qt.NoModifier)

    c = QPoint(orb.width() // 2, orb.height() // 2)
    g = orb.mapToGlobal(c)
    orb.mousePressEvent(ev(QMouseEvent.MouseButtonPress, c, g))
    for i in range(1, 11):
        orb.mouseMoveEvent(ev(QMouseEvent.MouseMove, c, g + QPoint(-12 * i, -6 * i)))
    orb.mouseReleaseEvent(ev(QMouseEvent.MouseButtonRelease, c, g + QPoint(-120, -60), Qt.NoButton))
    assert moved and moved[-1] == orb.pos() and orb.pos() == QPoint(180, 240)
    assert clicked == []                                   # a drag is not a click
    g2 = orb.mapToGlobal(c)
    orb.mousePressEvent(ev(QMouseEvent.MouseButtonPress, c, g2))
    orb.mouseReleaseEvent(ev(QMouseEvent.MouseButtonRelease, c, g2 + QPoint(2, 1), Qt.NoButton))
    assert clicked == [1]                                  # tiny jitter still counts as a click
    orb.hide()


def test_running_app_single_instance_hotkey_and_cancel(qapp, store, profile, monkeypatch):
    from PySide6.QtCore import QTimer
    from PySide6.QtNetwork import QLocalSocket
    import cvora.app.main as m
    import getpass
    probe = QLocalSocket()
    probe.connectToServer(f"CVora-{getpass.getuser()}")
    if probe.waitForConnected(300):
        probe.abort()
        pytest.skip("CVora is running: it holds the single-instance lock and Ctrl+Alt+C")
    store.save_profile(profile)
    store.set_setting("orb_pos", {"x": 200, "y": 200})
    a = m.App.__new__(m.App)                 # reuse the session QApplication instead of creating one
    a.qapp, a.background = qapp, True
    monkeypatch.setattr(qapp, "exec", lambda: 0)
    monkeypatch.setattr(m, "setup_logging", lambda: None)
    a.run()
    try:
        d = a.dashboard
        assert not d.isVisible()                            # --background with a saved profile
        assert a.orb.isVisible()

        # second instance: hands over to the running one, which shows the dashboard
        sock = QLocalSocket()
        import getpass
        sock.connectToServer(f"CVora-{getpass.getuser()}")
        assert sock.waitForConnected(1000)
        sock.write(b"show")
        sock.flush()
        assert pump(qapp, d.isVisible)
        d.hide()

        # global hotkey: real registration, then the real WM_HOTKEY message on this thread
        assert a.hotkey.registered, "Ctrl+Alt+C could not be registered (used by another program?)"
        tid = ctypes.windll.kernel32.GetCurrentThreadId()
        ctypes.windll.user32.PostThreadMessageW(tid, 0x0312, a.hotkey.ID, 0)
        assert pump(qapp, d.isVisible)
        d.hide()

        # light/dark: switching rebuilds the window in the new palette and keeps the page
        from cvora.app import theme
        a.dashboard.go("settings")
        before = a.dashboard
        a.ctl.set_setting("theme", "light")
        assert theme.MODE == "light" and theme.C["bg"] == theme.LIGHT["bg"]
        assert a.dashboard is not before and a.dashboard.current_page() == "settings"
        a.ctl.set_setting("theme", "dark")
        assert theme.MODE == "dark" and theme.ORB["bg"] == theme.DARK["bg"]
        d = a.dashboard

        # orb state follows the pipeline; cancel stops a running job
        from cvora.core.extract import parse_html
        post = parse_html((FIX / "linkedin_job.html").read_text(encoding="utf-8"),
                          url="https://www.linkedin.com/jobs/view/5550001/")
        states = []
        a.ctl.state_changed.connect(lambda s, _: states.append(s))
        r = a.ctl.submit_job(post, "apply")
        assert r["action"] == "queued"
        a.ctl.cancel()
        assert pump(qapp, lambda: not a.ctl.busy, 60)
        row = store.list_resumes()[0]
        assert row["status"] in ("cancelled", "ready")      # cancel lands at the next checkpoint
        assert "apply_detected" in states
        assert pump(qapp, lambda: a.orb.state in ("idle", "ready"), 5), a.orb.state   # queued from the worker thread
    finally:
        a._quit_cleanup()
        a.orb.hide()
        a.orb.bubble.hide()
        a.dashboard.hide()
        a.server.close()
