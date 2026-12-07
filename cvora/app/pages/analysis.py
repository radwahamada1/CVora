from __future__ import annotations

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QColor, QDesktopServices, QFont
from PySide6.QtWidgets import (QGridLayout, QHeaderView, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from ...pipeline import load_report
from ..theme import C
from ..widgets import SOURCE_NAMES, Bar, ScoreRing, badge, card, clear_layout, hbox, label, score_color, scroll_page
from .home import _esc


class AnalysisPage(QWidget):
    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        self.job_id: str | None = None
        inner = QWidget()
        root = QVBoxLayout(inner)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(16)
        self.title = label("Job analysis", "H1", wrap=True)
        self.meta = label("", "Secondary", wrap=True)
        self.link = QPushButton("Open job posting")
        self.link.setObjectName("Link")
        self.link.clicked.connect(self._open_link)
        self.regen = QPushButton("Regenerate resume")
        self.regen.clicked.connect(lambda: self.job_id and ctl.regenerate(self.job_id))
        root.addLayout(hbox(self.title, None, self.link, self.regen))
        root.addWidget(self.meta)

        self.empty = label("Open a job from Home or History to see its analysis.", "Muted", wrap=True)
        root.addWidget(self.empty)

        self.body = QWidget()
        b = QVBoxLayout(self.body)
        b.setContentsMargins(0, 0, 0, 0)
        b.setSpacing(16)
        # score
        self.ring = ScoreRing()
        self.comp_grid = QGridLayout()
        self.comp_grid.setHorizontalSpacing(14)
        self.comp_grid.setVerticalSpacing(8)
        self.method = label("", "Muted", wrap=True)
        sc = QWidget()
        sl = QVBoxLayout(sc)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.addLayout(self.comp_grid)
        sl.addWidget(self.method)
        b.addWidget(card(label("Match score", "Muted"), hbox(self.ring, sc, spacing=24)))
        # requirements
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Requirement", "Type", "Status", "Evidence from your profile"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setWordWrap(True)
        self.table.setShowGrid(False)
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        h.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setMinimumHeight(320)
        b.addWidget(card(label("Requirements", "H2"), self.table))
        self.gaps = label("", wrap=True)
        self.keywords = label("", wrap=True)
        self.resp = label("", "Secondary", wrap=True)
        self.notes = label("", "Muted", wrap=True)
        b.addWidget(card(label("Gaps to be honest about", "H2"), self.gaps))
        b.addWidget(card(label("Keywords", "H2"), self.keywords, label("Responsibilities", "H2"), self.resp, self.notes))
        root.addWidget(self.body)
        root.addStretch(1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(scroll_page(inner))
        ctl.jobs_changed.connect(lambda: self.job_id and self.show_job(self.job_id))
        self.show_job(ctl.current_job_id)

    def _open_link(self):
        job = self.ctl.store.get_job(self.job_id) if self.job_id else None
        if job and job["posting"].url.startswith("http"):
            QDesktopServices.openUrl(QUrl(job["posting"].url))

    def show_job(self, job_id: str | None):
        self.job_id = job_id
        job = self.ctl.store.get_job(job_id) if job_id else None
        self.empty.setVisible(job is None)
        self.body.setVisible(job is not None)
        self.link.setVisible(bool(job and job["posting"].url.startswith("http")))
        self.regen.setVisible(job is not None)
        if not job:
            self.title.setText("Job analysis")
            self.meta.setText("")
            return
        p = job["posting"]
        self.title.setText(p.title or "Untitled job")
        bits = [x for x in (p.company, p.location, p.employment_type, SOURCE_NAMES.get(p.source, p.source.title())) if x]
        self.meta.setText(" · ".join(bits))
        resumes = self.ctl.store.list_resumes(job_id)
        report = load_report(resumes[0]) if resumes else None
        a = job["analysis"]
        self.ring.set_score(report.score if report else None)
        clear_layout(self.comp_grid)
        if report:
            for r, comp in enumerate(c for c in report.components if c.weight > 0):
                self.comp_grid.addWidget(label(comp.name.title()), r, 0)
                self.comp_grid.addWidget(Bar(comp.earned, score_color(int(comp.earned * 100))), r, 1)
                self.comp_grid.addWidget(label(f"{comp.points:g} / {comp.weight:g}", "Secondary"), r, 2)
                self.comp_grid.addWidget(label(comp.detail, "Muted"), r, 3)
            self.method.setText(f"How it's calculated: {report.method}. Matched counts fully, partial counts half.")
        items = report.items if report else []
        self.table.setRowCount(len(items))
        for i, it in enumerate(items):
            r = it.requirement
            self.table.setItem(i, 0, QTableWidgetItem(r.text))
            self.table.item(i, 0).setToolTip(f"From the posting: “{r.quote}”")
            self.table.setItem(i, 1, QTableWidgetItem(f"{r.importance} · {r.kind}"))
            st = QTableWidgetItem({"matched": "Matched", "partial": "Partial", "missing": "Missing"}[it.status])
            st.setForeground(QColor(C[{"matched": "success", "partial": "warning", "missing": "danger"}[it.status]]))
            f = st.font()
            f.setWeight(QFont.DemiBold)
            st.setFont(f)
            self.table.setItem(i, 2, st)
            ev = "\n".join(f"• {e.text}" for e in it.evidence) or it.note
            if it.evidence and it.note:
                ev += f"\n{it.note}"
            self.table.setItem(i, 3, QTableWidgetItem(ev))
        self.table.resizeRowsToContents()
        missing = [it.requirement for it in items if it.status == "missing" and it.requirement.kind != "experience"]
        if missing:
            self.gaps.setText("These are not in your Master Resume, so CVora will not claim them:<br>" +
                              "<br>".join(f"• {_esc(r.text)} <span style='color:{C['muted']}'>({r.importance})</span>"
                                          for r in missing))
        else:
            self.gaps.setText("No gaps found against the stated requirements.")
        self.keywords.setText(", ".join(a.keywords) if a and a.keywords else "None found")
        self.resp.setText("<br>".join(f"• {_esc(x)}" for x in (a.responsibilities if a else [])) or "Not listed")
        notes = job.get("analysis_notes") or []
        self.notes.setText(("Analysis notes: " + "; ".join(notes)) if notes else
                           (f"Analyzed by: {a.provider}" if a else ""))


def _centered(w):
    box = QWidget()
    from PySide6.QtWidgets import QHBoxLayout
    l = QHBoxLayout(box)
    l.setContentsMargins(6, 0, 6, 0)
    l.addWidget(w)
    l.addStretch(1)
    return box
