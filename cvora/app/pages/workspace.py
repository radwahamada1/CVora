"""One place per resume: the PDF preview, the changes CVora made, and how the
job matches your profile."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QTabWidget, QVBoxLayout, QWidget

from ...pipeline import load_report
from ..widgets import SOURCE_NAMES, button, clear_layout, hbox, label, pill, score_tone
from .analysis import AnalysisPage
from .editor import EditorPage
from .preview import PreviewPage


class WorkspacePage(QWidget):
    back = Signal()

    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        self.job_id: str | None = None
        self.setObjectName("Page")
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 0)
        root.setSpacing(6)
        back = button("Resumes", icon="back", kind="Ghost")
        back.clicked.connect(self.back.emit)
        self.title = label("", "H1", wrap=True)
        self.meta = label("", "Muted", wrap=True)
        self.score_box = hbox()
        root.addLayout(hbox(back, None))
        root.addLayout(hbox(self.title, None, self.score_box))
        root.addWidget(self.meta)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.preview, self.editor, self.analysis = PreviewPage(ctl), EditorPage(ctl), AnalysisPage(ctl)
        for page in (self.preview, self.editor, self.analysis):
            page.title.hide()     # the workspace header names the job once
        self.preview.layout().setContentsMargins(0, 14, 0, 12)
        for page in (self.editor, self.analysis):   # scroll pages: tighten their inner margins
            inner = page.findChild(QWidget, "Page")
            if inner is not None and inner.layout() is not None:
                inner.layout().setContentsMargins(0, 14, 0, 24)
        self.analysis.meta.hide()
        self.tabs.addTab(self.preview, "Preview")
        self.tabs.addTab(self.editor, "Changes")
        self.tabs.addTab(self.analysis, "Job match")
        root.addWidget(self.tabs, 1)
        self.editor.go.connect(self._go)
        self.preview.go.connect(self._go)
        ctl.resume_finished.connect(lambda r: r.job_id == self.job_id and self.open(r.job_id, keep_tab=True))

    def _go(self, key: str):
        self.tabs.setCurrentIndex({"preview": 0, "editor": 1, "analysis": 2}.get(key, 0))

    def open(self, job_id: str, tab: str | None = None, keep_tab: bool = False):
        self.job_id = job_id
        job = self.ctl.store.get_job(job_id)
        if not job:
            return
        p = job["posting"]
        self.title.setText(p.title or "Untitled job")
        self.meta.setText(" · ".join(x for x in (p.company, p.location, SOURCE_NAMES.get(p.source, p.source.title())) if x))
        rs = self.ctl.store.list_resumes(job_id)
        clear_layout(self.score_box)
        report = load_report(rs[0]) if rs else None
        if report:
            self.score_box.addWidget(pill(f"{report.score} match", score_tone(report.score)))
        self.analysis.show_job(job_id)
        if rs:
            self.editor.show_resume(rs[0]["id"])
            self.preview.show_resume(rs[0]["id"])
        if not keep_tab:
            self._go(tab or "preview")
