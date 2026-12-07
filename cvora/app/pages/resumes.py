"""All tailored resumes, newest first, with search and delete."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLineEdit, QMessageBox, QVBoxLayout, QWidget

from ..widgets import button, card, clear_layout, hbox, label, scroll_page
from .home import resume_row


class ResumesPage(QWidget):
    open_job = Signal(str)

    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        inner = QWidget()
        root = QVBoxLayout(inner)
        root.setContentsMargins(40, 32, 40, 32)
        root.setSpacing(16)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search by company or job title")
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(340)
        self.search.textChanged.connect(self.refresh)
        root.addLayout(hbox(label("Resumes", "H1"), None, self.search))
        root.addWidget(label("Every job CVora has tailored a resume for. CVora never submits applications for you.",
                             "Muted", wrap=True))
        self.list = QVBoxLayout()
        self.list.setSpacing(8)
        root.addLayout(self.list)
        root.addStretch(1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(scroll_page(inner))
        ctl.jobs_changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        clear_layout(self.list)
        q = self.search.text().strip().lower()
        rows = [h for h in self.ctl.store.history()
                if not q or q in f"{h['title'] or ''} {h['company'] or ''}".lower()]
        if not rows:
            self.list.addWidget(card(label("Nothing here yet" if not q else "No matches", "H2"),
                                     label("Tailored resumes appear here after you click Apply on a job page or paste "
                                           "a job description." if not q else "Try a different search.", "Muted", wrap=True)))
            return
        for h in rows:
            r = resume_row(h, self.open_job.emit)
            d = button("", icon="delete", kind="Ghost", tip="Delete this job and its resume versions")
            d.clicked.connect(lambda _=False, j=h["job_id"]: self._delete(j))
            r.layout().addWidget(d)
            self.list.addWidget(r)

    def _delete(self, job_id: str):
        if QMessageBox.question(self, "Delete resume", "Delete this job and all its resume versions? "
                                "This can't be undone.") == QMessageBox.Yes:
            self.ctl.store.delete_job(job_id)
            self.ctl.jobs_changed.emit()
