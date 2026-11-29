"""Offscreen UI tests: real widgets, real controller, no visible windows."""
import os
import time
import zipfile

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytestmark = pytest.mark.slow


@pytest.fixture
def app(qapp):
    return qapp


def pump(app, cond, timeout=20):
    t0 = time.time()
    while time.time() - t0 < timeout:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    return False


def _docx(path):
    paras = [("Omar Saleh", 0), ("Backend Developer | Cairo, Egypt", 0), ("omar@example.com", 0), ("Experience", 0),
             ("Backend Developer | Fabrikam | Cairo", 0), ("Mar 2020 - Present", 0), ("Built REST APIs in Python.", 1),
             ("Skills", 0), ("Python, Django", 0)]
    body = "".join(f'<w:p>{"<w:pPr><w:numPr/></w:pPr>" if b else ""}<w:r><w:t>{t}</w:t></w:r></w:p>' for t, b in paras)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                                        f"<w:body>{body}</w:body></w:document>")


def test_import_loads_draft_then_save(app, store, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    from cvora.app.controller import Controller
    from cvora.app.pages.profile import ProfilePage
    f = tmp_path / "cv.docx"
    _docx(f)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(f), "")))
    ctl = Controller(store)
    page = ProfilePage(ctl)
    page._import()
    assert pump(app, lambda: page.import_b.isEnabled() and page.dirty)
    assert page.p_in["full_name"].text() == "Omar Saleh"
    assert ctl.profile() is None, "import must not save by itself"
    assert "Nothing is saved" in page.msg.text()
    assert page.exp.data[0]["company"] == "Fabrikam" and page.exp.data[0]["start"] == "2020-03"
    assert page.save() and ctl.profile().personal.full_name == "Omar Saleh"
    assert not page.dirty


def test_invalid_profile_is_not_saved(app, store):
    from cvora.app.controller import Controller
    from cvora.app.pages.profile import ProfilePage
    ctl = Controller(store)
    page = ProfilePage(ctl)
    page.p_in["full_name"].setText("Test Person")
    page.exp._add()
    page.exp.inputs["title"].setText("Engineer")
    page.exp.inputs["title"].textEdited.emit("Engineer")
    page.exp.inputs["company"].setText("Acme")
    page.exp.inputs["company"].textEdited.emit("Acme")
    page.exp.inputs["start"].setText("March 2021")
    page.exp.inputs["start"].textEdited.emit("March 2021")
    assert not page.save()
    assert "YYYY" in page.msg.text() and ctl.profile() is None
    page.exp.inputs["start"].setText("2021-03")
    page.exp.inputs["start"].textEdited.emit("2021-03")
    assert page.save() and ctl.profile().experience[0].start == "2021-03"


def test_editor_reject_rebuilds_pdf(app, store, profile, linkedin_posting):
    from cvora.app.controller import Controller
    from cvora.app.pages.editor import EditorPage
    from cvora.pipeline import Pipeline
    store.save_profile(profile)
    res = Pipeline(store, None).run(linkedin_posting)
    ctl = Controller(store)
    ed = EditorPage(ctl)
    ed.show_resume(res.resume_id)
    assert "rewrite_bullet:e1b3" in ed.checks
    ed.checks["rewrite_bullet:e1b3"].setChecked(False)
    ed._apply()
    assert pump(app, lambda: not ctl.busy, 60)
    import json
    row = store.get_resume(res.resume_id)
    assert "rewrite_bullet:e1b3" in json.loads(row["rejected_json"]) and row["status"] == "ready"
