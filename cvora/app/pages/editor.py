"""Review every change CVora made: before/after, why, which profile entries
support it, and accept/reject/edit each one. Blocked changes show the fact-check
reasons and cannot be applied."""
from __future__ import annotations

import json

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QPlainTextEdit, QPushButton,
                               QVBoxLayout, QWidget)

from ...core.models import Change
from ..theme import C
from ..widgets import badge, card, clear_layout, hbox, label, scroll_page
from .home import _esc

KIND_TEXT = {"summary": "Summary", "rewrite_bullet": "Reworded point", "reorder_bullets": "Points reordered",
             "reorder_entries": "Projects reordered", "omit_entry": "Project left out",
             "reorder_skills": "Skills reordered", "rename_skill": "Skill named as in the job"}
EDITABLE = {"summary", "rewrite_bullet"}


class EditDialog(QDialog):
    def __init__(self, ch: Change, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit text")
        self.setMinimumWidth(560)
        lay = QVBoxLayout(self)
        if ch.before:
            lay.addWidget(label("Original in your Master Resume", "Muted"))
            lay.addWidget(label(ch.before, "Secondary", wrap=True, selectable=True))
        lay.addWidget(label("Text for this resume", "Muted"))
        self.edit = QPlainTextEdit(ch.after)
        self.edit.setMinimumHeight(120)
        lay.addWidget(self.edit)
        lay.addWidget(label("Only write what is true. CVora will still flag numbers, skills or names "
                            "it can't find in your profile.", "Muted", wrap=True))
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def text(self) -> str:
        return self.edit.toPlainText().strip()


class EditorPage(QWidget):
    go = Signal(str)

    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        self.resume_id: int | None = None
        self.checks: dict[str, QCheckBox] = {}
        self.overrides: dict[str, str] = {}
        inner = QWidget()
        root = QVBoxLayout(inner)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(14)
        self.title = label("Resume editor", "H1", wrap=True)
        self.version = QComboBox()
        self.version.currentIndexChanged.connect(self._version_picked)
        root.addLayout(hbox(self.title, None, label("Version", "Muted"), self.version))
        self.summary = label("", "Secondary", wrap=True)
        root.addWidget(self.summary)
        self.apply_btn = QPushButton("Apply my choices")
        self.apply_btn.setObjectName("Primary")
        self.apply_btn.clicked.connect(self._apply)
        self.preview_btn = QPushButton("Preview PDF")
        self.preview_btn.clicked.connect(lambda: self.go.emit("preview"))
        self.all_btn = QPushButton("Accept all")
        self.all_btn.clicked.connect(lambda: self._set_all(True))
        self.none_btn = QPushButton("Reject all")
        self.none_btn.clicked.connect(lambda: self._set_all(False))
        root.addLayout(hbox(self.apply_btn, self.preview_btn, None, self.all_btn, self.none_btn))
        self.list = QVBoxLayout()
        self.list.setSpacing(10)
        root.addLayout(self.list)
        root.addStretch(1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(scroll_page(inner))
        ctl.resume_finished.connect(lambda r: r.resume_id and self.show_resume(r.resume_id))
        if ctl.current_job_id:
            rs = ctl.store.list_resumes(ctl.current_job_id)
            if rs:
                self.show_resume(rs[0]["id"])
        if self.resume_id is None:
            self._empty()

    def _empty(self):
        clear_layout(self.list)
        self.summary.setText("No resume selected yet. Tailored resumes appear here after you click Apply on a job "
                             "or add a job manually.")
        for b in (self.apply_btn, self.preview_btn, self.all_btn, self.none_btn):
            b.setVisible(False)

    def show_resume(self, rid: int):
        row = self.ctl.store.get_resume(rid)
        if not row:
            return self._empty()
        self.resume_id = rid
        job = self.ctl.store.get_job(row["job_id"])
        p = job["posting"] if job else None
        self.title.setText(f"Resume for {p.title or 'this job'}" + (f" at {p.company}" if p and p.company else ""))
        self.version.blockSignals(True)
        self.version.clear()
        for r in self.ctl.store.list_resumes(row["job_id"]):
            self.version.addItem(f"v{r['version']} · {r['status']}", r["id"])
            if r["id"] == rid:
                self.version.setCurrentIndex(self.version.count() - 1)
        self.version.blockSignals(False)
        changes = [Change.model_validate(c) for c in json.loads(row["changes_json"] or "[]")]
        self.overrides = json.loads(row.get("overrides_json") or "{}")
        blocked = sum(1 for c in changes if c.status == "blocked")
        applied = sum(1 for c in changes if c.status == "accepted")
        msg = f"{applied} change(s) applied" + (f", {blocked} blocked by the fact check" if blocked else "")
        if row["status"] == "failed" and row.get("error"):
            msg += f". Last build failed: {row['error']}"
        notes = json.loads(row.get("notes_json") or "[]")
        if notes:
            msg += ". Note: " + "; ".join(notes)
        self.summary.setText(msg + ". Your Master Resume is never changed.")
        for b in (self.apply_btn, self.preview_btn, self.all_btn, self.none_btn):
            b.setVisible(True)
        self._render(changes)

    def _render(self, changes: list[Change]):
        clear_layout(self.list)
        self.checks = {}
        if not changes:
            self.list.addWidget(label("CVora kept your resume as it is for this job: nothing needed changing.",
                                      "Muted", wrap=True))
        for ch in changes:
            head = [label(f"<b>{KIND_TEXT.get(ch.kind, ch.kind)}</b>"), badge(ch.status)]
            if ch.edited:
                head.append(badge("working", "Edited by you"))
            head.append(None)
            parts = [hbox(*head)]
            if ch.kind in ("summary", "rewrite_bullet", "rename_skill"):
                if ch.before:
                    parts.append(label(f"<span style='color:{C['muted']}'>Before</span><br>{_esc(ch.before)}", wrap=True))
                parts.append(label(f"<span style='color:{C['muted']}'>After</span><br>{_esc(ch.after)}", wrap=True,
                                   selectable=True))
            elif ch.kind == "omit_entry":
                parts.append(label(_esc(ch.before), "Secondary", wrap=True))
            else:
                parts.append(label(f"<span style='color:{C['muted']}'>New order</span><br>" +
                                   _esc(ch.after).replace("\n", "<br>"), wrap=True))
            if ch.reason:
                parts.append(label(f"Why: {ch.reason}", "Secondary", wrap=True))
            if ch.source_ids:
                srcs = self._source_texts(ch.source_ids)
                parts.append(label("Based on: " + "; ".join(srcs), "Muted", wrap=True))
            if ch.violations:
                color = C["warning"] if ch.edited else C["danger"]
                v = label(("Check this: " if ch.edited else "Blocked because: ") + "; ".join(ch.violations), wrap=True)
                v.setStyleSheet(f"color:{color}")
                parts.append(v)
            controls = []
            if ch.status != "blocked":
                cb = QCheckBox("Use this change")
                cb.setChecked(ch.status == "accepted")
                self.checks[ch.id] = cb
                controls.append(cb)
            if ch.kind in EDITABLE:
                eb = QPushButton("Edit text")
                eb.clicked.connect(lambda _=False, c=ch: self._edit(c))
                controls.append(eb)
            controls.append(None)
            parts.append(hbox(*controls))
            self.list.addWidget(card(*parts))

    def _source_texts(self, ids: list[str]) -> list[str]:
        prof = self.ctl.profile()
        smap = prof.source_map() if prof else {}
        return [f"“{smap[i][:90]}”" for i in ids if i in smap]

    def _edit(self, ch: Change):
        d = EditDialog(ch, self)
        if d.exec() and d.text():
            self.overrides[ch.id] = d.text()
            self._apply()

    def _set_all(self, on: bool):
        for cb in self.checks.values():
            cb.setChecked(on)

    def _apply(self):
        if self.resume_id is None:
            return
        rejected = {cid for cid, cb in self.checks.items() if not cb.isChecked()}
        if not self.ctl.rebuild(self.resume_id, rejected, overrides=self.overrides):
            self.summary.setText("CVora is busy with another resume. Try again in a moment.")

    def _version_picked(self, idx: int):
        rid = self.version.itemData(idx)
        if rid and rid != self.resume_id:
            self.show_resume(rid)
