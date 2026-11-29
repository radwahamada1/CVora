"""PDF preview rendered with pdfium: zoom, page navigation, download, open
externally, regenerate, and version history."""
from __future__ import annotations

import re
import shutil
from pathlib import Path

from PySide6.QtCore import QUrl, Qt, Signal
from PySide6.QtGui import QDesktopServices, QImage, QPixmap
from PySide6.QtWidgets import (QComboBox, QFileDialog, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget)

from ...latex.validate import ValidationReport
from ..theme import C
from ..widgets import hbox, label


class PreviewPage(QWidget):
    go = Signal(str)

    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        self.resume_id: int | None = None
        self.pdf: Path | None = None
        self.zoom = 1.25
        self.page = 0
        self.pages = 0
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 16)
        root.setSpacing(12)
        self.title = label("Resume preview", "H1", wrap=True)
        self.version = QComboBox()
        self.version.currentIndexChanged.connect(self._version_picked)
        root.addLayout(hbox(self.title, None, label("Version", "Muted"), self.version))
        self.status = label("", "Secondary", wrap=True)
        root.addWidget(self.status)
        self.prev_b = QPushButton("‹")
        self.prev_b.setToolTip("Previous page")
        self.prev_b.clicked.connect(lambda: self._goto(self.page - 1))
        self.next_b = QPushButton("›")
        self.next_b.setToolTip("Next page")
        self.next_b.clicked.connect(lambda: self._goto(self.page + 1))
        self.page_l = label("", "Secondary")
        zo = QPushButton("−")
        zo.setToolTip("Zoom out")
        zo.clicked.connect(lambda: self._zoom(-0.15))
        zi = QPushButton("+")
        zi.setToolTip("Zoom in")
        zi.clicked.connect(lambda: self._zoom(0.15))
        self.download_b = QPushButton("Download PDF")
        self.download_b.setObjectName("Primary")
        self.download_b.clicked.connect(self._download)
        self.open_b = QPushButton("Open externally")
        self.open_b.clicked.connect(self._open)
        self.regen_b = QPushButton("Regenerate")
        self.regen_b.clicked.connect(self._regen)
        self.edit_b = QPushButton("Review changes")
        self.edit_b.clicked.connect(lambda: self.go.emit("editor"))
        root.addLayout(hbox(self.prev_b, self.page_l, self.next_b, zo, zi, None, self.edit_b, self.regen_b,
                            self.open_b, self.download_b))
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setAlignment(Qt.AlignHCenter)
        self.canvas = QLabel()
        self.canvas.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.canvas.setStyleSheet(f"background:{C['bg-deep']}; padding:16px;")
        self.scroll.setWidget(self.canvas)
        root.addWidget(self.scroll, 1)
        ctl.resume_finished.connect(lambda r: r.resume_id and self.show_resume(r.resume_id))
        self._set_enabled(False)
        self.status.setText("No resume yet.")
        if ctl.current_job_id:
            rs = ctl.store.list_resumes(ctl.current_job_id)
            if rs:
                self.show_resume(rs[0]["id"])

    def _set_enabled(self, on: bool):
        for b in (self.prev_b, self.next_b, self.download_b, self.open_b, self.regen_b, self.edit_b):
            b.setEnabled(on)

    def show_resume(self, rid: int):
        row = self.ctl.store.get_resume(rid)
        if not row:
            return
        self.resume_id = rid
        job = self.ctl.store.get_job(row["job_id"])
        p = job["posting"] if job else None
        self.title.setText(f"{p.title or 'Resume'}" + (f" · {p.company}" if p and p.company else ""))
        self.version.blockSignals(True)
        self.version.clear()
        for r in self.ctl.store.list_resumes(row["job_id"]):
            self.version.addItem(f"v{r['version']} · {r['created_at'][:16].replace('T', ' ')}", r["id"])
            if r["id"] == rid:
                self.version.setCurrentIndex(self.version.count() - 1)
        self.version.blockSignals(False)
        pdf = Path(row["pdf_path"]) if row.get("pdf_path") else None
        self.pdf = pdf if pdf and pdf.exists() else None
        if row.get("validation_json"):
            v = ValidationReport.model_validate_json(row["validation_json"])
            bits = [f"{v.pages} page(s)", "text is selectable" if v.chars > 100 else "little selectable text"]
            msg = ("PDF checked: " if v.ok else "PDF problems: ") + ", ".join(bits)
            if v.issues:
                msg += ". " + "; ".join(v.issues)
            if v.warnings:
                msg += ". Note: " + "; ".join(v.warnings)
            self.status.setText(msg)
        elif row["status"] == "failed":
            self.status.setText(f"Build failed: {row.get('error') or 'unknown error'}")
        self._set_enabled(self.pdf is not None)
        self.regen_b.setEnabled(job is not None)
        self.page = 0
        self._render()

    def _render(self):
        if not self.pdf:
            self.canvas.setPixmap(QPixmap())
            self.canvas.setText("No PDF for this version.")
            self.page_l.setText("")
            return
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(str(self.pdf))
        try:
            self.pages = len(doc)
            self.page = max(0, min(self.page, self.pages - 1))
            dpr = self.devicePixelRatioF()
            bmp = doc[self.page].render(scale=self.zoom * dpr * 96 / 72)
            img = bmp.to_pil().convert("RGB")
        finally:
            doc.close()
        qimg = QImage(img.tobytes(), img.width, img.height, img.width * 3, QImage.Format_RGB888).copy()
        pm = QPixmap.fromImage(qimg)
        pm.setDevicePixelRatio(dpr)
        self.canvas.setPixmap(pm)
        self.page_l.setText(f"Page {self.page + 1} of {self.pages}")
        self.prev_b.setEnabled(self.page > 0)
        self.next_b.setEnabled(self.page < self.pages - 1)

    def _goto(self, n: int):
        self.page = n
        self._render()

    def _zoom(self, d: float):
        self.zoom = max(0.6, min(3.0, self.zoom + d))
        self._render()

    def _suggested_name(self) -> str:
        row = self.ctl.store.get_resume(self.resume_id)
        job = self.ctl.store.get_job(row["job_id"]) if row else None
        prof = self.ctl.profile()
        parts = [prof.personal.full_name if prof else "Resume"]
        if job and job["posting"].company:
            parts.append(job["posting"].company)
        if job and job["posting"].title:
            parts.append(job["posting"].title)
        name = " - ".join(parts)
        return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", name)[:120].strip() + ".pdf"

    def _download(self):
        if not self.pdf:
            return
        start = str(Path.home() / "Downloads" / self._suggested_name())
        dest, _ = QFileDialog.getSaveFileName(self, "Save resume", start, "PDF (*.pdf)")
        if dest:
            shutil.copyfile(self.pdf, dest)
            self.status.setText(f"Saved to {dest}")

    def _open(self):
        if self.pdf:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.pdf)))

    def _regen(self):
        row = self.ctl.store.get_resume(self.resume_id) if self.resume_id else None
        if row and not self.ctl.regenerate(row["job_id"]):
            self.status.setText("CVora is busy with another resume. Try again in a moment.")

    def _version_picked(self, idx: int):
        rid = self.version.itemData(idx)
        if rid and rid != self.resume_id:
            self.show_resume(rid)
