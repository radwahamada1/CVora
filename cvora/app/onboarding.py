"""First-run setup in three short steps, and the "Check CVora" diagnostics."""
from __future__ import annotations

import threading

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLineEdit, QStackedWidget, QVBoxLayout, QWidget

from .. import paths
from .theme import C, ICONS
from .widgets import button, card, clear_layout, hbox, icon_label, label, pill


class SetupWizard(QDialog):
    """Step 1: your resume. Step 2: connect the browser (live status). Step 3: how it works."""
    want_import = Signal()
    want_profile = Signal()

    def __init__(self, ctl, parent=None):
        super().__init__(parent)
        self.ctl = ctl
        self.setWindowTitle("Set up CVora")
        self.setMinimumSize(620, 520)
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 24)
        root.setSpacing(16)
        self.dots = QHBoxLayout()
        root.addLayout(self.dots)
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.stack.addWidget(self._step_resume())
        self.stack.addWidget(self._step_browser())
        self.stack.addWidget(self._step_done())
        self.back_b = button("Back", kind="Ghost")
        self.back_b.clicked.connect(lambda: self.go(self.stack.currentIndex() - 1))
        self.next_b = button("Next", kind="Primary")
        self.next_b.clicked.connect(self._next)
        root.addLayout(hbox(self.back_b, None, self.next_b))
        self.timer = QTimer(self, interval=1500, timeout=self._poll)
        self.go(0 if ctl.profile() is None else 1)

    # ------------------------------------------------------------ steps
    def _head(self, n: int, title: str, body: str) -> list:
        return [label(f"Step {n} of 3", "Muted"), label(title, "H1", wrap=True), label(body, "Secondary", wrap=True)]

    def _step_resume(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(12)
        for x in self._head(1, "Add your resume",
                            "CVora builds every tailored resume only from facts in your Master Resume. Import the resume "
                            "you already have, then check it. Nothing is invented and nothing is saved until you click Save."):
            lay.addWidget(x)
        self.resume_status = label("", wrap=True)
        imp = button("Import my resume (PDF, Word or text)", icon="import", kind="Primary")
        imp.clicked.connect(lambda: (self.want_import.emit(), self.accept()))
        manual = button("I'll type it in myself", kind="Ghost")
        manual.clicked.connect(lambda: (self.want_profile.emit(), self.accept()))
        lay.addSpacing(8)
        lay.addLayout(hbox(imp, manual, None))
        lay.addWidget(self.resume_status)
        lay.addStretch(1)
        return w

    def _step_browser(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(10)
        for x in self._head(2, "Connect your browser",
                            "The CVora extension notices when you click Apply on LinkedIn or Indeed and sends that job here. "
                            "It talks only to CVora on this computer."):
            lay.addWidget(x)
        folder = paths.extension_dir()
        steps = [f"Open <b>chrome://extensions</b> (or <b>edge://extensions</b>) and turn on <b>Developer mode</b>.",
                 f"Click <b>Load unpacked</b> and choose this folder:",
                 "Click the CVora icon in the browser toolbar, paste the pairing code below and click <b>Connect</b>."]
        for i, s in enumerate(steps, 1):
            lay.addWidget(label(f"{i}.  {s}", wrap=True))
            if i == 2:
                path = QLineEdit(str(folder))
                path.setReadOnly(True)
                cp = button("Copy", icon="copy")
                cp.clicked.connect(lambda: QGuiApplication.clipboard().setText(str(folder)))
                op = button("Open folder", icon="open")
                op.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))))
                lay.addLayout(hbox(path, cp, op))
        code = QLineEdit(self.ctl.pairing_token())
        code.setReadOnly(True)
        code.setStyleSheet(f"font-family:Consolas; font-size:15px; letter-spacing:1px;")
        cc = button("Copy code", icon="copy", kind="Primary")
        cc.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.ctl.pairing_token()))
        lay.addLayout(hbox(label("Pairing code", "H2"), code, cc))
        self.conn = QFrame()
        self.conn.setObjectName("CardFlat")
        cl = QHBoxLayout(self.conn)
        cl.setContentsMargins(14, 10, 14, 10)
        self.conn_icon = icon_label("browser", 16, C["muted"])
        self.conn_text = label("Waiting for the extension…", "Secondary")
        cl.addWidget(self.conn_icon)
        cl.addWidget(self.conn_text, 1)
        lay.addWidget(self.conn)
        lay.addStretch(1)
        return w

    def _step_done(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(12)
        for x in self._head(3, "You're all set", "Here's how CVora works from now on:"):
            lay.addWidget(x)
        for icon, t, s in (("browser", "Browse jobs as usual", "Open a job on LinkedIn or Indeed and click Apply."),
                           ("spark", "CVora tailors your resume", "The orb glows while it works and turns mint when it's ready."),
                           ("check", "You review and download", "Click the orb to see the changes, then download the PDF. "
                                                               "CVora never applies for you.")):
            lay.addWidget(card(hbox(icon_label(icon, 18, C["accent"]), label(f"<b>{t}</b><br>"
                                    f"<span style='color:{C['muted']}'>{s}</span>", wrap=True), spacing=14)))
        lay.addWidget(label("Any other site? Use Scan this page in the extension, or Tailor for a job on Home.", "Muted", wrap=True))
        lay.addStretch(1)
        return w

    # ------------------------------------------------------------ navigation
    def go(self, i: int):
        i = max(0, min(2, i))
        self.stack.setCurrentIndex(i)
        clear_layout(self.dots)
        for n in range(3):
            d = QFrame()
            d.setFixedSize(28 if n == i else 8, 8)
            d.setStyleSheet(f"background:{C['accent'] if n <= i else C['border-strong']}; border-radius:4px;")
            self.dots.addWidget(d)
        self.dots.addStretch(1)
        self.back_b.setVisible(i > 0)
        self.next_b.setText("Finish" if i == 2 else "Next" if i == 1 else "Skip for now")
        if i == 0:
            has = self.ctl.profile() is not None
            self.resume_status.setText("✓ Your Master Resume is saved. You can still edit it any time."
                                       if has else "")
            self.resume_status.setStyleSheet(f"color:{C['success']}")
            if has:
                self.next_b.setText("Next")
        if i == 1:
            self.timer.start()
            self._poll()
        else:
            self.timer.stop()

    def _next(self):
        if self.stack.currentIndex() == 2:
            self.ctl.store.set_setting("onboarding_done", True)
            self.accept()
        else:
            self.go(self.stack.currentIndex() + 1)

    def _poll(self):
        ok = self.ctl.bridge_connected() or bool(self.ctl.store.get_setting("extension_seen"))
        if self.ctl.bridge.error:
            self.conn_icon.setText(ICONS["warning"])
            self.conn_icon.setStyleSheet(self.conn_icon.styleSheet().split("color:")[0] + f"color:{C['danger']};")
            self.conn_text.setText(self.ctl.bridge.error)
        elif ok:
            self.conn_icon.setText(ICONS["check"])
            self.conn_icon.setStyleSheet(self.conn_icon.styleSheet().split("color:")[0] + f"color:{C['success']};")
            self.conn_text.setText("Connected. The extension is talking to CVora.")
        else:
            self.conn_text.setText("Waiting for the extension… (this updates by itself)")

    def done(self, r):
        self.timer.stop()
        super().done(r)


class CheckDialog(QDialog):
    """Runs every check from inside the app and says how to fix what's missing."""
    fix = Signal(str)        # profile | setup | settings
    finished_latex = Signal(bool, str)

    def __init__(self, ctl, parent=None):
        super().__init__(parent)
        self.ctl = ctl
        self.setWindowTitle("Check CVora")
        self.setMinimumWidth(600)
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(28, 24, 28, 20)
        self.root.setSpacing(10)
        self.root.addWidget(label("Check CVora", "H1"))
        self.root.addWidget(label("CVora tailors a resume when all of these are green.", "Secondary"))
        self.rows = QVBoxLayout()
        self.rows.setSpacing(8)
        self.root.addLayout(self.rows)
        close = button("Close", kind="Primary")
        close.clicked.connect(self.accept)
        again = button("Check again", icon="refresh")
        again.clicked.connect(self.run)
        self.root.addLayout(hbox(again, None, close))
        self.finished_latex.connect(self._latex_done)
        self.run()

    def _row(self, ok: bool | None, title: str, detail: str, fix: tuple[str, str] | None = None):
        icon = "check" if ok else ("info" if ok is None else "warning")
        color = C["success"] if ok else (C["muted"] if ok is None else C["warning"])
        f = QFrame()
        f.setObjectName("CardFlat")
        hl = QHBoxLayout(f)
        hl.setContentsMargins(14, 10, 10, 10)
        hl.setSpacing(12)
        hl.addWidget(icon_label(icon, 16, color), 0, Qt.AlignTop)
        hl.addWidget(label(f"<b>{title}</b><br><span style='color:{C['muted']}'>{detail}</span>", wrap=True), 1)
        if fix and not ok:
            b = button(fix[1])
            b.clicked.connect(lambda _=False, k=fix[0]: (self.fix.emit(k), self.accept()))
            hl.addWidget(b, 0, Qt.AlignVCenter)
        self.rows.addWidget(f)
        return f

    def run(self):
        clear_layout(self.rows)
        c = self.ctl
        prof = c.profile()
        self._row(prof is not None, "Master Resume",
                  f"Saved for {prof.personal.full_name}: {len(prof.experience)} roles, {len(prof.skills)} skills." if prof
                  else "Not saved yet. CVora can't tailor anything without it.", ("profile", "Set it up"))
        connected = c.bridge_connected()
        seen = bool(c.store.get_setting("extension_seen"))
        if c.bridge.error:
            self._row(False, "Browser connection", c.bridge.error, ("settings", "Open settings"))
        else:
            self._row(connected or seen, "Browser extension",
                      "Connected in the last 2 minutes." if connected else
                      "Paired before. Open the extension popup to refresh the connection." if seen else
                      "Not connected yet, so Apply clicks don't reach CVora.", ("setup", "Connect browser"))
        paused = c.setting("detection_paused")
        mode = c.setting("generate_on")
        self._row(not paused and mode != "manual", "Job detection",
                  "Paused. CVora ignores Apply clicks until you resume it." if paused else
                  "Set to make resumes only when you ask." if mode == "manual" else
                  "Makes a resume when you click Apply." if mode == "apply" else "Makes a resume when you open a job.",
                  ("settings", "Change"))
        if c.provider is None:
            self._row(None, "AI", c.provider_error or "Offline mode: built-in rules, nothing leaves your computer. "
                      "Add an Anthropic key in Settings for stronger tailoring.")
        else:
            consent = (c.setting("ai_consent") or {}).get(c.setting("ai_provider"))
            self._row(bool(consent), "AI", f"{c.provider.name.title()} ({c.provider.model})" +
                      ("" if consent else ": allow data sharing in Settings to use it."), ("settings", "Open settings"))
        self.latex_row = self._row(None, "PDF engine", "Testing…")
        threading.Thread(target=self._test_latex, daemon=True).start()

    def _test_latex(self):
        try:
            import tempfile
            from pathlib import Path
            from ..core.models import Personal, ResumeDocument
            from ..latex.compile import compile_tex
            from ..latex.render import render
            doc = ResumeDocument(personal=Personal(full_name="Check", email="check@example.com"), summary="PDF engine check.")
            compile_tex(render(doc), Path(tempfile.mkdtemp(prefix="cvora-check-")) / "c.pdf", allow_network=False)
            self.finished_latex.emit(True, "Working: resumes can be turned into PDFs offline.")
        except Exception as e:
            self.finished_latex.emit(False, f"Not working: {e}. Reinstalling CVora usually fixes this.")

    def _latex_done(self, ok: bool, msg: str):
        try:
            idx = self.rows.indexOf(self.latex_row)
        except RuntimeError:
            return
        self.latex_row.hide()
        self.latex_row.setParent(None)
        new = self._row(ok, "PDF engine", msg)
        self.rows.removeWidget(new)
        self.rows.insertWidget(max(0, idx), new)
