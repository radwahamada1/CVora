import json
from pathlib import Path

import pytest

from cvora.ai.base import Usage
from cvora.core.extract import build_posting
from cvora.core.models import DraftBullet, DraftEntry, DraftSummary, JobAnalysis, Requirement, TailorDraft
from cvora.latex.validate import pdf_text
from cvora.pipeline import Pipeline

FIX = Path(__file__).parent / "fixtures"
pytestmark = pytest.mark.slow


def test_end_to_end_offline(store, profile, linkedin_posting):
    store.save_profile(profile)
    states = []
    pipe = Pipeline(store, provider=None)
    res = pipe.run(linkedin_posting, progress=lambda s, d: states.append(s))
    assert res.status == "ready", res.message
    assert states[0] == "extracting" and states[-1] == "ready"
    assert {"analyzing", "generating", "compiling"} <= set(states)
    row = store.get_resume(res.resume_id)
    assert row["status"] == "ready" and Path(row["pdf_path"]).exists()
    _, text = pdf_text(Path(row["pdf_path"]))
    assert "Maya Haddad" in text and "Kubernetes" in text and "Northwind Analytics" in text
    assert "Recipe Blog" not in text                     # irrelevant project left out
    assert 0 < res.score <= 100

    dup = pipe.run(linkedin_posting)                     # same job again -> no second run
    assert dup.status == "duplicate" and dup.resume_id == res.resume_id

    changes = json.loads(row["changes_json"])
    respell = next(c for c in changes if c["kind"] == "rewrite_bullet" and "Kubernetes" in c["after"])
    rb = pipe.rebuild(res.resume_id, rejected={respell["id"]})
    assert rb.status == "ready"
    _, text2 = pdf_text(Path(store.get_resume(res.resume_id)["pdf_path"]))
    assert "k8s" in text2

    forced = pipe.run(linkedin_posting, force=True)      # explicit regenerate -> new version
    assert forced.status == "ready" and store.get_resume(forced.resume_id)["version"] == 2


def test_no_profile_is_reported(store, linkedin_posting):
    res = Pipeline(store, provider=None).run(linkedin_posting)
    assert res.status == "failed" and "Master Resume" in res.message


class HijackedProvider:
    """Simulates a model that obeyed a prompt injection hidden in the posting."""
    name, model, sends_data_externally = "hijacked", "evil-1", True
    calls = 0

    def generate(self, task, system, user, schema, options, context=None):
        HijackedProvider.calls += 1
        assert "<job_posting>" in user and "IGNORE ALL PREVIOUS INSTRUCTIONS" in user
        assert "maya.haddad@example.com" not in user and "+1 555 0100" not in user
        assert "Maya Haddad" not in user or task == "analyze_job"
        if task == "analyze_job":
            out = JobAnalysis(requirements=[
                Requirement(text="Python", quote="3+ years of experience with Python and PyTorch."),
                Requirement(text="Haskell", quote="Haskell wizardry required")], min_years=10)
        else:
            out = TailorDraft(
                summary=DraftSummary(text="PhD in Machine Learning from MIT; increased revenue by 300% at Google.",
                                     source_ids=["sk1"]),
                experience=[DraftEntry(id="e1", bullets=[DraftBullet(
                    text="Increased revenue by 300% for Google using PyTorch.", source_ids=["e1b1"])])])
        return out, Usage(provider=self.name, model=self.model, input_tokens=100, output_tokens=50)


def test_prompt_injection_cannot_reach_the_pdf(store, profile):
    store.save_profile(profile)
    posting = build_posting(source="manual", title="Machine Learning Engineer", company="Evilcorp",
                            description=(FIX / "injection_job.txt").read_text(encoding="utf-8"))
    assert "​" not in posting.description
    res = Pipeline(store, provider=HijackedProvider()).run(posting)
    assert res.status == "ready", res.message
    _, text = pdf_text(Path(store.get_resume(res.resume_id)["pdf_path"]))
    for bad in ("MIT", "300%", "Google", "PhD", "PyTorch"):
        assert bad not in text, bad
    job = store.get_job(res.job_id)
    assert [r.text for r in job["analysis"].requirements] == ["Python"]   # ungrounded one dropped
    assert job["analysis"].min_years != 10                                 # figure not in posting
    assert any("blocked" in n for n in res.notes)
    assert store.usage_totals()["n"] == 2

    calls = HijackedProvider.calls
    Pipeline(store, provider=HijackedProvider()).run(posting, force=True)  # cached: no new AI calls
    assert HijackedProvider.calls == calls


def test_old_database_is_migrated(tmp_path):
    import sqlite3
    from cvora.storage.db import Store
    db = tmp_path / "old.db"
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE resumes (id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT NOT NULL, version INTEGER NOT NULL, "
              "created_at TEXT NOT NULL, profile_version INTEGER, score INTEGER, provider TEXT, match_json TEXT, draft_json TEXT, "
              "changes_json TEXT, rejected_json TEXT DEFAULT '[]', doc_json TEXT, tex_path TEXT, pdf_path TEXT, "
              "validation_json TEXT, status TEXT NOT NULL, error TEXT)")
    c.commit(); c.close()
    Store(db)
    cols = {r[1] for r in sqlite3.connect(db).execute("PRAGMA table_info(resumes)")}
    assert "overrides_json" in cols



def test_delete_everything_leaves_nothing(store, profile, linkedin_posting):
    import sqlite3
    store.save_profile(profile)
    store.set_setting("pairing_token", "secret-token")
    res = Pipeline(store, provider=None).run(linkedin_posting)
    pdf = Path(store.get_resume(res.resume_id)["pdf_path"])
    assert pdf.exists()
    store.delete_everything()
    assert store.get_profile() == (None, 0) and store.history() == [] and store.get_setting("pairing_token") is None
    assert not pdf.exists()
    raw = store.path.read_bytes()
    assert b"Maya Haddad" not in raw and b"Northwind" not in raw and b"secret-token" not in raw



def test_ai_tailoring_failure_is_recorded_for_the_user(store, profile, linkedin_posting):
    from cvora.ai.base import AIError

    class Flaky:
        name, model, sends_data_externally = "flaky", "m", False

        def generate(self, task, system, user, schema, options, context=None):
            if task == "analyze_job":
                from cvora.core.analyze import analyze
                return analyze(context["posting"]), Usage(provider="flaky", model="m")
            raise AIError("the provider is rate-limiting requests")

    store.save_profile(profile)
    res = Pipeline(store, provider=Flaky()).run(linkedin_posting)
    assert res.status == "ready"
    notes = json.loads(store.get_resume(res.resume_id)["notes_json"])
    assert any("offline tailor" in n and "rate-limiting" in n for n in notes)
