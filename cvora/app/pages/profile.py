"""Master Resume editor. The profile is the single source of truth for every
generated resume; CVora never changes it on its own."""
from __future__ import annotations

import copy
import re
import uuid

from pydantic import ValidationError
import threading

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QFileDialog, QFormLayout, QHBoxLayout, QLineEdit, QListWidget, QMessageBox, QPlainTextEdit,
                               QPushButton, QTabWidget, QVBoxLayout, QWidget)

from ...core.models import MasterProfile
from ..theme import C
from ..widgets import hbox, label

EMPTY = {"personal": {"full_name": "", "headline": "", "email": "", "phone": "", "location": "", "links": []},
         "summary": "", "skills": [], "experience": [], "projects": [], "education": [], "certifications": [],
         "achievements": [], "languages": []}


def new_id(prefix: str) -> str:
    return f"{prefix}{uuid.uuid4().hex[:6]}"


def bullets_to_text(bullets: list[dict]) -> str:
    return "\n".join(b["text"] for b in bullets)


def text_to_bullets(text: str, old: list[dict], prefix: str) -> list[dict]:
    """Keep an existing bullet's id when its text is unchanged or it stays on the same line."""
    lines = [ln.strip().lstrip("-•* ").strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    by_text = {b["text"]: b["id"] for b in old}
    used, out = set(), []
    for i, ln in enumerate(lines):
        bid = by_text.get(ln)
        if not bid and i < len(old) and old[i]["id"] not in used and old[i]["text"] not in lines:
            bid = old[i]["id"]
        if not bid or bid in used:
            bid = new_id(prefix)
        used.add(bid)
        out.append({"id": bid, "text": ln})
    return out


class EntryEditor(QWidget):
    """List of entries on the left, a form for the selected entry on the right."""
    changed = Signal()

    def __init__(self, key: str, prefix: str, fields: list[tuple[str, str, str]], title_fn, bullets_key: str | None,
                 bullets_label: str = "Points (one per line)", list_fields: dict[str, str] | None = None):
        super().__init__()
        self.key, self.prefix, self.fields, self.title_fn = key, prefix, fields, title_fn
        self.bullets_key, self.list_fields = bullets_key, list_fields or {}
        self.data: list[dict] = []
        self._loading = False
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 8, 0, 0)
        left = QVBoxLayout()
        self.list = QListWidget()
        self.list.setMinimumWidth(240)
        self.list.currentRowChanged.connect(self._select)
        add = QPushButton("Add")
        add.clicked.connect(self._add)
        rm = QPushButton("Remove")
        rm.setObjectName("Danger")
        rm.clicked.connect(self._remove)
        up = QPushButton("↑")
        up.setToolTip("Move up")
        up.clicked.connect(lambda: self._move(-1))
        dn = QPushButton("↓")
        dn.setToolTip("Move down")
        dn.clicked.connect(lambda: self._move(1))
        left.addWidget(self.list, 1)
        left.addLayout(hbox(add, rm, None, up, dn))
        lay.addLayout(left, 2)
        self.form_w = QWidget()
        form = QFormLayout(self.form_w)
        self.inputs: dict[str, QLineEdit] = {}
        for name, lab, ph in fields:
            e = QLineEdit()
            e.setPlaceholderText(ph)
            e.textEdited.connect(self._sync)
            self.inputs[name] = e
            form.addRow(lab, e)
        for name, lab in self.list_fields.items():
            e = QLineEdit()
            e.setPlaceholderText("Comma separated")
            e.textEdited.connect(self._sync)
            self.inputs[name] = e
            form.addRow(lab, e)
        self.bullets = None
        if bullets_key:
            self.bullets = QPlainTextEdit()
            self.bullets.setPlaceholderText("Write what you did and what changed because of it. Include real numbers.")
            self.bullets.setMinimumHeight(170)
            self.bullets.textChanged.connect(self._sync)
            form.addRow(bullets_label, self.bullets)
        lay.addWidget(self.form_w, 3)
        self.form_w.setEnabled(False)

    def load(self, items: list[dict]):
        self.data = copy.deepcopy(items)
        self.list.clear()
        for it in self.data:
            self.list.addItem(self.title_fn(it))
        if self.data:
            self.list.setCurrentRow(0)
        else:
            self._select(-1)

    def _select(self, row: int):
        self._loading = True
        ok = 0 <= row < len(self.data)
        self.form_w.setEnabled(ok)
        it = self.data[row] if ok else {}
        for name, _, _ in self.fields:
            self.inputs[name].setText(str(it.get(name) or ""))
        for name in self.list_fields:
            self.inputs[name].setText(", ".join(it.get(name) or []))
        if self.bullets is not None:
            self.bullets.setPlainText(bullets_to_text(it.get(self.bullets_key, [])) if ok else "")
        self._loading = False

    def _sync(self, *_):
        row = self.list.currentRow()
        if self._loading or not (0 <= row < len(self.data)):
            return
        it = self.data[row]
        for name, _, _ in self.fields:
            v = self.inputs[name].text().strip()
            it[name] = v or (None if name in ("start", "end", "date") else "")
        for name in self.list_fields:
            it[name] = [x.strip() for x in self.inputs[name].text().split(",") if x.strip()]
        if self.bullets is not None:
            it[self.bullets_key] = text_to_bullets(self.bullets.toPlainText(), it.get(self.bullets_key, []),
                                                   it["id"] + "b")
        self.list.item(row).setText(self.title_fn(it))
        self.changed.emit()

    def _add(self):
        it = {"id": new_id(self.prefix)}
        for name, _, _ in self.fields:
            it[name] = None if name in ("start", "end", "date") else ""
        for name in self.list_fields:
            it[name] = []
        if self.bullets_key:
            it[self.bullets_key] = []
        self.data.append(it)
        self.list.addItem(self.title_fn(it))
        self.list.setCurrentRow(len(self.data) - 1)
        first = self.fields[0][0]
        self.inputs[first].setFocus()
        self.changed.emit()

    def _remove(self):
        row = self.list.currentRow()
        if 0 <= row < len(self.data):
            self.data.pop(row)
            self.list.takeItem(row)
            self.changed.emit()

    def _move(self, d: int):
        row = self.list.currentRow()
        new = row + d
        if 0 <= row < len(self.data) and 0 <= new < len(self.data):
            self.data[row], self.data[new] = self.data[new], self.data[row]
            it = self.list.takeItem(row)
            self.list.insertItem(new, it)
            self.list.setCurrentRow(new)
            self.changed.emit()


DATE_PH = "YYYY-MM"


class ProfilePage(QWidget):
    imported = Signal(object, object, str)   # profile | None, notes, error

    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        self.dirty = False
        self.imported.connect(self._import_done)
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 20)
        root.setSpacing(10)
        self.save_b = QPushButton("Save Master Resume")
        self.save_b.setObjectName("Primary")
        self.save_b.clicked.connect(self.save)
        self.revert_b = QPushButton("Discard changes")
        self.revert_b.clicked.connect(self.load)
        self.import_slot = QHBoxLayout()
        self.import_b = QPushButton("Import resume…")
        self.import_b.setToolTip("Read an existing resume (PDF, DOCX or TXT) into the editor for you to review")
        self.import_b.clicked.connect(self._import)
        self.import_slot.addWidget(self.import_b)
        root.addLayout(hbox(label("Master Resume", "H1"), None, self.import_slot, self.revert_b, self.save_b))
        root.addWidget(label("Your verified facts. Every tailored resume is built only from what's here, and CVora "
                             "never edits it on its own. Dates use YYYY-MM; leave End empty for a current role.",
                             "Secondary", wrap=True))
        self.msg = label("", wrap=True)
        root.addWidget(self.msg)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)

        # personal + summary + skills
        pw = QWidget()
        pf = QFormLayout(pw)
        self.p_in = {}
        for k, lab, ph in (("full_name", "Full name", "Maya Haddad"), ("headline", "Headline", "Data Engineer"),
                           ("email", "Email", "name@example.com"), ("phone", "Phone", "+1 555 0100"),
                           ("location", "Location", "Toronto, ON")):
            e = QLineEdit()
            e.setPlaceholderText(ph)
            e.textEdited.connect(self._mark)
            self.p_in[k] = e
            pf.addRow(lab, e)
        self.links = QPlainTextEdit()
        self.links.setPlaceholderText("LinkedIn | https://www.linkedin.com/in/you\nGitHub | https://github.com/you")
        self.links.setFixedHeight(80)
        self.links.textChanged.connect(self._mark)
        pf.addRow("Links (label | URL)", self.links)
        self.summary = QPlainTextEdit()
        self.summary.setPlaceholderText("Two or three sentences about what you do and what you're good at.")
        self.summary.setFixedHeight(90)
        self.summary.textChanged.connect(self._mark)
        pf.addRow("Summary", self.summary)
        self.skills = QPlainTextEdit()
        self.skills.setPlaceholderText("Languages: Python, SQL\nData: Airflow, Spark, PostgreSQL\nCloud: AWS, Docker")
        self.skills.setMinimumHeight(120)
        self.skills.textChanged.connect(self._mark)
        pf.addRow("Skills (Category: a, b, c)", self.skills)
        self.tabs.addTab(pw, "Personal and skills")

        self.exp = EntryEditor("experience", "e", [("title", "Job title", "Data Engineer"),
                                                   ("company", "Company", "Northwind"),
                                                   ("location", "Location", "Toronto, ON"),
                                                   ("start", "Start", DATE_PH), ("end", "End", "YYYY-MM, or empty if current")],
                               lambda it: f"{it.get('title') or 'New role'} · {it.get('company') or ''}", "bullets",
                               list_fields={"skills": "Tools used"})
        self.proj = EntryEditor("projects", "p", [("name", "Project", "OpenTransit"), ("role", "Your role", "Creator"),
                                                  ("url", "Link", "https://"), ("start", "Start", DATE_PH),
                                                  ("end", "End", DATE_PH)],
                                lambda it: it.get("name") or "New project", "bullets",
                                list_fields={"technologies": "Technologies"})
        self.edu = EntryEditor("education", "ed", [("institution", "Institution", "University of Waterloo"),
                                                   ("degree", "Degree", "Bachelor of Science"),
                                                   ("field", "Field", "Computer Science"),
                                                   ("location", "Location", ""), ("start", "Start", DATE_PH),
                                                   ("end", "End", DATE_PH)],
                               lambda it: f"{it.get('degree') or 'Degree'} · {it.get('institution') or ''}", "details",
                               bullets_label="Details (one per line)")
        for w, name in ((self.exp, "Experience"), (self.proj, "Projects"), (self.edu, "Education")):
            w.changed.connect(self._mark)
            self.tabs.addTab(w, name)

        ow = QWidget()
        of = QFormLayout(ow)
        self.certs = QPlainTextEdit()
        self.certs.setPlaceholderText("AWS Certified Data Engineer | Amazon Web Services | 2023-04")
        self.achievements = QPlainTextEdit()
        self.achievements.setPlaceholderText("One achievement per line")
        self.languages = QPlainTextEdit()
        self.languages.setPlaceholderText("English | Fluent\nArabic | Native")
        for w, lab in ((self.certs, "Certifications (name | issuer | YYYY-MM)"),
                       (self.achievements, "Achievements"), (self.languages, "Languages (language | level)")):
            w.setMinimumHeight(90)
            w.textChanged.connect(self._mark)
            of.addRow(lab, w)
        self.tabs.addTab(ow, "Other")
        ctl.profile_changed.connect(lambda: not self.dirty and self.load())
        self.load()

    # ---------------------------------------------------------------- io
    def _mark(self, *_):
        if not getattr(self, "_loading", False):
            self.dirty = True
            self.msg.setText("Unsaved changes")
            self.msg.setStyleSheet(f"color:{C['warning']}")

    def load(self):
        prof = self.ctl.profile()
        self.load_dict(prof.model_dump() if prof else copy.deepcopy(EMPTY))
        self.dirty = False
        self.msg.setText("" if prof else "Start by importing your existing resume, or fill in your details.")
        self.msg.setStyleSheet(f"color:{C['text-2']}")

    def load_dict(self, d: dict, base: dict | None = None):
        self._loading = True
        prof = self.ctl.profile()
        self._base = base or (prof.model_dump() if prof else copy.deepcopy(EMPTY))
        for k, e in self.p_in.items():
            e.setText(d["personal"].get(k) or "")
        self.links.setPlainText("\n".join(f"{l['label']} | {l['url']}" for l in d["personal"]["links"]))
        self.summary.setPlainText(d["summary"])
        cats: dict[str, list[str]] = {}
        for s in d["skills"]:
            cats.setdefault(s["category"] or "Skills", []).append(s["name"])
        self.skills.setPlainText("\n".join(f"{c}: {', '.join(n)}" for c, n in cats.items()))
        self.exp.load(d["experience"])
        self.proj.load(d["projects"])
        self.edu.load(d["education"])
        self.certs.setPlainText("\n".join(" | ".join(x for x in (c["name"], c["issuer"], c["date"] or "") if x)
                                          for c in d["certifications"]))
        self.achievements.setPlainText("\n".join(a["text"] for a in d["achievements"]))
        self.languages.setPlainText("\n".join(f"{l['name']} | {l['level']}" if l["level"] else l["name"]
                                              for l in d["languages"]))
        self._loading = False

    # ---------------------------------------------------------------- import
    def _import(self):
        if self.dirty and QMessageBox.question(self, "Import resume", "Replace your unsaved changes with the imported "
                                               "resume?") != QMessageBox.Yes:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Import your resume", "", "Resumes (*.pdf *.docx *.txt)")
        if not path:
            return
        provider = self.ctl.provider
        prov_name = self.ctl.setting("ai_provider")
        if provider is not None and provider.sends_data_externally:
            if not (self.ctl.setting("ai_consent") or {}).get(prov_name):
                r = QMessageBox.question(self, "Use AI to read your resume?",
                                         "AI reads resumes more accurately. CVora would send the resume text to the AI "
                                         "provider with your email, phone and links removed. Use AI for this import?",
                                         QMessageBox.Yes | QMessageBox.No)
                if r == QMessageBox.Yes:
                    self.ctl.give_consent(prov_name)
                else:
                    provider = None
        self.import_b.setEnabled(False)
        self.msg.setText("Reading your resume…")
        self.msg.setStyleSheet(f"color:{C['text-2']}")

        def work():
            from ...ai import tasks
            from ...core.importer import ImportError_, read_text
            try:
                text = read_text(path)
                prof, notes = tasks.import_profile(provider, text, usage_log=self.ctl.store.log_usage)
                self.imported.emit(prof, notes, "")
            except ImportError_ as e:
                self.imported.emit(None, [], str(e))
            except Exception as e:  # never crash the UI on a strange file
                import logging
                logging.getLogger("cvora.import").exception("import failed")
                self.imported.emit(None, [], f"That file couldn't be read ({e.__class__.__name__}).")

        threading.Thread(target=work, name="cvora-import", daemon=True).start()

    def _import_done(self, prof, notes, error):
        self.import_b.setEnabled(True)
        if error:
            self.msg.setText(error)
            self.msg.setStyleSheet(f"color:{C['danger']}")
            return
        self.load_dict(prof.model_dump())
        self.dirty = True
        self.tabs.setCurrentIndex(0)
        self.msg.setText(" ".join(notes) + " Nothing is saved until you click Save.")
        self.msg.setStyleSheet(f"color:{C['warning']}")

    def collect(self) -> dict:
        base = self._base
        d = {"personal": {k: e.text().strip() for k, e in self.p_in.items()}}
        links = []
        for ln in self.links.toPlainText().splitlines():
            if not ln.strip():
                continue
            lab, _, url = ln.partition("|")
            if not url:
                url, lab = lab, re.sub(r"^https?://(www\.)?", "", lab.strip()).split("/")[0]
            links.append({"label": lab.strip()[:60], "url": url.strip()})
        d["personal"]["links"] = links
        d["summary"] = self.summary.toPlainText().strip()
        old_skill = {s["name"].lower(): s["id"] for s in base["skills"]}
        skills, seen = [], set()
        for ln in self.skills.toPlainText().splitlines():
            if not ln.strip():
                continue
            cat, sep, names = ln.partition(":")
            if not sep:
                cat, names = "Skills", cat
            for n in names.split(","):
                n = n.strip()
                if n and n.lower() not in seen:
                    seen.add(n.lower())
                    skills.append({"id": old_skill.get(n.lower()) or new_id("sk"), "name": n, "category": cat.strip()})
        d["skills"] = skills
        d["experience"] = self.exp.data
        d["projects"] = self.proj.data
        d["education"] = self.edu.data
        old_c = {c["name"]: c["id"] for c in base["certifications"]}
        certs = []
        for ln in self.certs.toPlainText().splitlines():
            parts = [p.strip() for p in ln.split("|")]
            if parts and parts[0]:
                certs.append({"id": old_c.get(parts[0]) or new_id("c"), "name": parts[0],
                              "issuer": parts[1] if len(parts) > 1 else "",
                              "date": parts[2] if len(parts) > 2 and parts[2] else None})
        d["certifications"] = certs
        old_a = {a["text"]: a["id"] for a in base["achievements"]}
        d["achievements"] = [{"id": old_a.get(t.strip()) or new_id("a"), "text": t.strip()}
                             for t in self.achievements.toPlainText().splitlines() if t.strip()]
        old_l = {l["name"]: l["id"] for l in base["languages"]}
        langs = []
        for ln in self.languages.toPlainText().splitlines():
            name, _, level = ln.partition("|")
            if name.strip():
                langs.append({"id": old_l.get(name.strip()) or new_id("l"), "name": name.strip(), "level": level.strip()})
        d["languages"] = langs
        return d

    def save(self) -> bool:
        try:
            prof = MasterProfile.model_validate(self.collect())
        except ValidationError as e:
            errs = []
            for er in e.errors()[:4]:
                where = " › ".join(str(x) for x in er["loc"])
                errs.append(f"{where}: {er['msg']}")
            self.msg.setText("Not saved. Fix these first: " + "; ".join(errs))
            self.msg.setStyleSheet(f"color:{C['danger']}")
            return False
        v = self.ctl.save_profile(prof)
        self.dirty = False
        self.load()
        self.msg.setText(f"Saved (version {v}).")
        self.msg.setStyleSheet(f"color:{C['success']}")
        return True

    def set_import_widget(self, w: QWidget):
        self.import_slot.addWidget(w)
