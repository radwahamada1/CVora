"""Home: one clear status card that says what to do next, quick actions, and
recent resumes."""
from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget

from ..orb import STATE_TEXT
from ..theme import C
from ..widgets import (Tile, button, card, clear_layout, hbox, icon_label, label, pill, score_tone, scroll_page)

BUSY = {"apply_detected", "extracting", "analyzing", "generating", "compiling"}


def _esc(s: str) -> str:
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def setup_steps(ctl) -> list[tuple[str, bool]]:
    return [("Save your Master Resume", ctl.profile() is not None),
            ("Connect the browser extension", bool(ctl.store.get_setting("extension_seen")) or ctl.bridge_connected())]


class HomePage(QWidget):
    open_job = Signal(str)       # job id -> resume workspace
    go = Signal(str)             # page key
    add_job = Signal()
    start_setup = Signal()
    check = Signal()
    import_resume = Signal()

    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        inner = QWidget()
        root = QVBoxLayout(inner)
        root.setContentsMargins(40, 32, 40, 32)
        root.setSpacing(20)
        self.greeting = label("", "H1")
        root.addWidget(self.greeting)

        self.hero = QFrame()
        self.hero.setObjectName("Card")
        hl = QVBoxLayout(self.hero)
        hl.setContentsMargins(24, 22, 24, 22)
        hl.setSpacing(10)
        self.hero_icon = icon_label("spark", 22, C["accent"])
        self.hero_title = label("", "Hero", wrap=True)
        self.hero_body = label("", "Secondary", wrap=True)
        self.hero_steps = QVBoxLayout()
        self.hero_steps.setSpacing(6)
        self.hero_primary = button("", kind="Primary")
        self.hero_primary.clicked.connect(self._hero_action)
        self.hero_cancel = button("Cancel", kind="Ghost")
        self.hero_cancel.clicked.connect(ctl.cancel)
        head = QHBoxLayout()
        head.setSpacing(12)
        head.addWidget(self.hero_icon)
        head.addWidget(self.hero_title, 1)
        hl.addLayout(head)
        hl.addWidget(self.hero_body)
        hl.addLayout(self.hero_steps)
        hl.addLayout(hbox(self.hero_primary, self.hero_cancel, None))
        root.addWidget(self.hero)

        actions = QHBoxLayout()
        actions.setSpacing(12)
        for icon, title, sub, sig in (("add", "Tailor for a job", "Paste a job description", self.add_job),
                                      ("import", "Import my resume", "PDF, Word or text file", self.import_resume),
                                      ("check", "Check CVora", "Make sure everything works", self.check)):
            actions.addWidget(self._action_tile(icon, title, sub, sig))
        root.addLayout(actions)

        head = QHBoxLayout()
        head.addWidget(label("Recent resumes", "H2"))
        head.addStretch(1)
        see_all = button("See all", kind="Link")
        see_all.clicked.connect(lambda: self.go.emit("resumes"))
        head.addWidget(see_all)
        root.addLayout(head)
        self.recent = QVBoxLayout()
        self.recent.setSpacing(8)
        root.addLayout(self.recent)
        root.addStretch(1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(scroll_page(inner))

        ctl.state_changed.connect(lambda *_: self.refresh_hero())
        ctl.jobs_changed.connect(self.refresh)
        ctl.profile_changed.connect(self.refresh)
        ctl.bridge_changed.connect(self.refresh)
        self.refresh()

    def _action_tile(self, icon, title, sub, sig) -> QWidget:
        tile = Tile()
        inner = QVBoxLayout(tile)
        inner.setContentsMargins(18, 16, 18, 16)
        inner.setSpacing(4)
        inner.addWidget(icon_label(icon, 18, C["accent"]))
        t = label(title)
        t.setStyleSheet("font-weight:600; background:transparent;")
        s = label(sub)
        s.setStyleSheet(f"color:{C['muted']}; background:transparent;")
        inner.addWidget(t)
        inner.addWidget(s)
        tile.clicked.connect(sig.emit)
        return tile

    # ---------------------------------------------------------------- hero
    def _hero_action(self):
        act = self.hero_primary.property("action")
        if act == "setup":
            self.start_setup.emit()
        elif act == "open" and self.ctl.current_job_id:
            self.open_job.emit(self.ctl.current_job_id)
        elif act == "add":
            self.add_job.emit()

    def refresh_hero(self):
        ctl = self.ctl
        steps = setup_steps(ctl)
        done = sum(1 for _, d in steps if d)
        clear_layout(self.hero_steps)
        st = ctl.state
        self.hero_cancel.setVisible(ctl.busy)
        if st in BUSY:
            self._hero("refresh", STATE_TEXT.get(st, st), ctl.detail or "This usually takes a few seconds.", None, None)
        elif st == "ready" and ctl.current_job_id:
            self._hero("check", "Your tailored resume is ready",
                       "Review the changes, check the preview and download the PDF.", "Review resume", "open")
        elif st == "error":
            self._hero("warning", "CVora couldn't finish that resume", ctl.detail or "Open it to see what happened.",
                       "See details", "open")
        elif done < len(steps):
            self._hero("spark", f"Let's finish setting up CVora ({done} of {len(steps)} done)",
                       "CVora needs these before it can tailor resumes when you click Apply.", "Continue setup", "setup")
            for text, ok in steps:
                row = hbox(icon_label("check" if ok else "chevron", 13, C["success"] if ok else C["muted"]),
                           label(text, "Muted" if ok else None), None, spacing=10)
                self.hero_steps.addLayout(row)
        else:
            self._hero("check", "CVora is ready",
                       "Open a job on LinkedIn or Indeed and click Apply. CVora tailors your resume automatically; "
                       "the orb glows mint when it's done. For any other site, paste the job here.",
                       "Tailor for a job", "add")

    def _hero(self, icon, title, body, action_text, action):
        from ..theme import ICONS
        self.hero_icon.setText(ICONS[icon])
        color = {"check": C["success"], "warning": C["danger"]}.get(icon, C["accent"])
        self.hero_icon.setStyleSheet(self.hero_icon.styleSheet().split("color:")[0] + f"color:{color}; background:transparent;")
        self.hero_title.setText(title)
        self.hero_body.setText(body)
        self.hero_primary.setVisible(bool(action_text))
        if action_text:
            self.hero_primary.setText(action_text)
            self.hero_primary.setProperty("action", action)

    # ---------------------------------------------------------------- recent
    def refresh(self):
        prof = self.ctl.profile()
        hour = datetime.now().hour
        part = "morning" if hour < 12 else "afternoon" if hour < 18 else "evening"
        first = prof.personal.full_name.split()[0] if prof and prof.personal.full_name.strip() else ""
        self.greeting.setText(f"Good {part}{', ' + first if first else ''}")
        self.refresh_hero()
        clear_layout(self.recent)
        hist = [h for h in self.ctl.store.history(5)]
        if not hist:
            empty = card(label("No resumes yet", "H2"),
                         label("When you click Apply on a job, or paste one with Tailor for a job, the tailored resume "
                               "appears here.", "Muted", wrap=True))
            self.recent.addWidget(empty)
            return
        for h in hist:
            self.recent.addWidget(resume_row(h, self.open_job.emit))


def resume_row(h: dict, on_open) -> QWidget:
    row = QFrame()
    row.setObjectName("Card")
    row.setCursor(Qt.PointingHandCursor)
    hl = QHBoxLayout(row)
    hl.setContentsMargins(18, 12, 12, 12)
    hl.setSpacing(12)
    text = QVBoxLayout()
    text.setSpacing(2)
    t = label(f"<b>{_esc(h['title'] or 'Untitled job')}</b>")
    sub_bits = [x for x in (h.get("company"), (h.get("created_at") or h.get("captured_at") or "")[:10]) if x]
    text.addWidget(t)
    text.addWidget(label(" · ".join(sub_bits), "Muted"))
    hl.addLayout(text, 1)
    if h.get("score") is not None:
        hl.addWidget(pill(f"{h['score']} match", score_tone(h["score"])))
    status = h.get("status")
    if status and status != "ready":
        hl.addWidget(pill({"failed": "Failed", "working": "Working", "cancelled": "Cancelled"}.get(status, status),
                          "danger" if status == "failed" else "muted"))
    ob = button("Open", kind="Ghost")
    ob.clicked.connect(lambda _=False, j=h["job_id"]: on_open(j))
    hl.addWidget(ob)
    row.mouseReleaseEvent = lambda e, j=h["job_id"]: on_open(j)
    return row
