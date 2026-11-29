from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..orb import STATE_TEXT
from ..theme import C
from ..widgets import badge, card, clear_layout, hbox, label, score_color, scroll_page


class HomePage(QWidget):
    open_job = Signal(str)          # job_id
    go = Signal(str)                # page key
    add_job = Signal()

    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        inner = QWidget()
        root = QVBoxLayout(inner)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(18)
        root.addWidget(label("Home", "H1"))

        self.setup_box = QVBoxLayout()
        root.addLayout(self.setup_box)

        # activity
        self.act_title = label("", "H2")
        self.act_detail = label("", "Secondary", wrap=True)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(ctl.cancel)
        self.open_btn = QPushButton("Review resume")
        self.open_btn.setObjectName("Primary")
        self.open_btn.clicked.connect(lambda: self.go.emit("editor"))
        add = QPushButton("Add a job manually")
        add.clicked.connect(self.add_job.emit)
        root.addWidget(card(label("Current activity", "Muted"), self.act_title, self.act_detail,
                            hbox(self.open_btn, self.cancel_btn, None, add)))

        # status grid
        grid = QGridLayout()
        grid.setSpacing(12)
        self.st_browser = (label("", "H2"), label("", "Secondary", wrap=True))
        self.st_ai = (label("", "H2"), label("", "Secondary", wrap=True))
        self.st_profile = (label("", "H2"), label("", "Secondary", wrap=True))
        b1 = QPushButton("Browser settings")
        b1.setObjectName("Link")
        b1.clicked.connect(lambda: self.go.emit("settings"))
        b2 = QPushButton("AI settings")
        b2.setObjectName("Link")
        b2.clicked.connect(lambda: self.go.emit("settings"))
        b3 = QPushButton("Edit Master Resume")
        b3.setObjectName("Link")
        b3.clicked.connect(lambda: self.go.emit("profile"))
        for i, (title, (h, d), btn) in enumerate((("Browser", self.st_browser, b1), ("AI", self.st_ai, b2),
                                                 ("Master Resume", self.st_profile, b3))):
            grid.addWidget(card(label(title, "Muted"), h, d, hbox(btn, None)), 0, i)
        root.addLayout(grid)

        root.addWidget(label("Recent jobs", "H2"))
        self.recent = QVBoxLayout()
        self.recent.setSpacing(8)
        root.addLayout(self.recent)
        root.addStretch(1)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(scroll_page(inner))

        ctl.state_changed.connect(lambda *_: self.refresh_activity())
        ctl.jobs_changed.connect(self.refresh)
        ctl.profile_changed.connect(self.refresh)
        ctl.bridge_changed.connect(self.refresh)
        ctl.settings_changed.connect(lambda *_: self.refresh())
        self.refresh()

    def refresh_activity(self):
        st = self.ctl.state
        self.act_title.setText(STATE_TEXT.get(st, st))
        color = {"error": C["danger"], "ready": C["success"]}.get(st, C["text"])
        self.act_title.setStyleSheet(f"color:{color}")
        detail = self.ctl.detail if st != "idle" else "Open a job posting and click Apply. CVora takes it from there."
        self.act_detail.setText(detail)
        self.cancel_btn.setVisible(self.ctl.busy)
        self.open_btn.setVisible(st == "ready" and self.ctl.last_resume_id is not None)

    def refresh(self):
        self.refresh_activity()
        prof = self.ctl.profile()
        # status
        if self.ctl.bridge.error:
            self.st_browser[0].setText("Unavailable")
            self.st_browser[1].setText(self.ctl.bridge.error)
        elif self.ctl.bridge_connected():
            self.st_browser[0].setText("Connected")
            self.st_browser[1].setText("The CVora extension is talking to the app.")
        else:
            self.st_browser[0].setText("Not connected")
            self.st_browser[1].setText("Install the extension and paste your pairing code.")
        prov = self.ctl.setting("ai_provider")
        if self.ctl.provider is None:
            self.st_ai[0].setText("Offline")
            self.st_ai[1].setText(self.ctl.provider_error or "Built-in analysis. Nothing leaves your computer.")
        else:
            self.st_ai[0].setText(self.ctl.provider.name.title())
            self.st_ai[1].setText(f"Model {self.ctl.provider.model}")
        if prof is None:
            self.st_profile[0].setText("Not set up")
            self.st_profile[1].setText("Import your resume or start from scratch.")
        else:
            n = len(prof.experience) + len(prof.projects)
            self.st_profile[0].setText(prof.personal.full_name)
            self.st_profile[1].setText(f"{len(prof.skills)} skills, {n} roles and projects")

        # first-run checklist
        clear_layout(self.setup_box)
        steps = [("Create your Master Resume", prof is not None, "profile"),
                 ("Connect the browser extension", bool(self.ctl.store.get_setting("extension_seen")), "settings"),
                 ("Choose how AI is used (optional)", prov != "offline" or bool(self.ctl.store.get_setting("ai_reviewed")), "settings")]
        if not all(done for _, done, _ in steps):
            rows = [label("Get started", "H2")]
            for text, done, page in steps:
                b = QPushButton(("✓  " if done else "○  ") + text)
                b.setObjectName("Link")
                b.setStyleSheet(f"color:{C['muted'] if done else C['accent']}; text-align:left;")
                b.clicked.connect(lambda _=False, p=page: self.go.emit(p))
                rows.append(b)
            self.setup_box.addWidget(card(*rows))

        # recent
        clear_layout(self.recent)
        hist = self.ctl.store.history(8)
        if not hist:
            self.recent.addWidget(label("No jobs yet. They appear here when you click Apply on a job page, "
                                        "or when you add one manually.", "Muted", wrap=True))
        for h in hist:
            row = QWidget()
            hl = QHBoxLayout(row)
            hl.setContentsMargins(14, 10, 14, 10)
            title = label(f"<b>{_esc(h['title'] or 'Untitled job')}</b> &nbsp;<span style='color:{C['muted']}'>"
                          f"{_esc(h['company'] or '')}</span>")
            hl.addWidget(title, 1)
            if h["score"] is not None:
                s = label(f"{h['score']}")
                s.setStyleSheet(f"color:{score_color(h['score'])}; font-weight:600;")
                s.setToolTip("Match score")
                hl.addWidget(s)
            if h["status"]:
                hl.addWidget(badge(h["status"]))
            ob = QPushButton("Open")
            ob.clicked.connect(lambda _=False, j=h["job_id"]: self.open_job.emit(j))
            hl.addWidget(ob)
            row.setObjectName("Card")
            row.setAttribute(Qt.WA_StyledBackground, True)
            self.recent.addWidget(row)


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
