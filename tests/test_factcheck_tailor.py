import pytest

from cvora.core.factcheck import FactContext, check
from cvora.core.models import DraftBullet, DraftEntry, DraftSummary, TailorDraft
from cvora.core.tailor import build


@pytest.fixture
def ctx(profile):
    return FactContext(profile)


def test_faithful_rewrite_passes(ctx):
    assert check("Built 40+ Airflow DAGs moving 2 TB/day from 15 sources into an AWS data lake.",
                 ["e1b1"], ctx, entry_id="e1") == []


def test_synonym_respelling_passes(ctx):
    assert check("Deployed pipeline services on Kubernetes with Docker, reducing failed runs by 35%.",
                 ["e1b3"], ctx, entry_id="e1") == []


@pytest.mark.parametrize("text,needle", [
    ("Built 60+ Airflow DAGs moving 2 TB/day from 15 sources.", "numbers"),
    ("Built 40+ Airflow DAGs with Kafka moving 2 TB/day from 15 sources.", "skills"),
    ("Led 40+ Airflow DAGs moving 2 TB/day from 15 sources.", "role"),
    ("Built 40+ Airflow DAGs for Google moving 2 TB/day from 15 sources.", "names"),
    ("Built 40+ Airflow DAGs moving 2 TB/day from 15 sources, " + "with excellent results " * 10, "longer"),
])
def test_violations_are_detected(ctx, text, needle):
    v = check(text, ["e1b1"], ctx, entry_id="e1")
    assert any(needle in x for x in v), v


def test_sources_must_exist_and_belong_to_entry(ctx):
    assert any("unknown" in x for x in check("Wrote SQL reports.", ["zzz", "e2b1"], ctx, entry_id="e2"))
    assert any("different role" in x for x in check("Wrote SQL reports for 12 regional managers.",
                                                     ["e2b1"], ctx, entry_id="e1"))


def test_build_keeps_facts_and_order(profile):
    d = TailorDraft(
        skill_order=["sk8", "sk7", "nope"],
        experience=[
            DraftEntry(id="e2", bullets=[DraftBullet(
                text="Wrote SQL reports on PostgreSQL for 12 regional managers.", source_ids=["e2b1"])]),
            DraftEntry(id="e1", bullets=[
                DraftBullet(text="Deployed pipeline services on Kubernetes with Docker, reducing failed runs by 35%.",
                            source_ids=["e1b3"], reason="job says Kubernetes"),
                DraftBullet(text="Built 40+ Airflow DAGs moving 2 TB/day from 15 sources into the AWS data lake.",
                            source_ids=["e1b1"])])])
    changes, doc = build(profile, d)
    assert [e.id for e in doc.experience] == ["e1", "e2"]          # chronology preserved
    assert doc.experience[0].bullets[0].text.startswith("Deployed pipeline services on Kubernetes")
    assert len(doc.experience[0].bullets) == 2                      # others trimmed
    names = [n for _, ns in doc.skills for n in ns]
    assert sorted(names) == sorted(s.name for s in profile.skills)   # nothing added or lost
    assert names.index("k8s") < names.index("Python")
    kinds = {c.kind for c in changes}
    assert {"rewrite_bullet", "reorder_bullets", "reorder_skills"} <= kinds
    assert doc.experience[0].heading == "Data Engineer"
    assert doc.experience[0].subheading == "Northwind Analytics"


def test_blocked_change_falls_back_to_original(profile):
    d = TailorDraft(
        summary=DraftSummary(text="PhD-level data scientist from MIT with 10 years at Google.", source_ids=["sk1"]),
        experience=[DraftEntry(id="e1", bullets=[
            DraftBullet(text="Led a team of 12 building 40+ Airflow DAGs.", source_ids=["e1b1"])])])
    changes, doc = build(profile, d)
    blocked = [c for c in changes if c.status == "blocked"]
    assert {c.kind for c in blocked} == {"summary", "rewrite_bullet"}
    assert all(c.violations for c in blocked)
    assert doc.summary == profile.summary
    assert doc.experience[0].bullets[0].text == profile.experience[0].bullets[0].text


def test_rejecting_changes_restores_original(profile):
    d = TailorDraft(
        experience=[DraftEntry(id="e1", bullets=[DraftBullet(
            text="Deployed pipeline services on Kubernetes with Docker, reducing failed runs by 35%.",
            source_ids=["e1b3"])])],
        projects=[DraftEntry(id="p1"), DraftEntry(id="p2", include=False)])
    changes, doc = build(profile, d)
    assert [p.id for p in doc.projects] == ["p1"]
    ids = {c.id for c in changes}
    assert "rewrite_bullet:e1b3" in ids and "omit_entry:p2" in ids
    _, doc2 = build(profile, d, rejected={"rewrite_bullet:e1b3", "reorder_bullets:e1", "omit_entry:p2"})
    assert [b.text for b in doc2.experience[0].bullets] == [b.text for b in profile.experience[0].bullets]
    assert [p.id for p in doc2.projects] == ["p1", "p2"]


def test_master_profile_is_never_mutated(profile):
    before = profile.model_dump_json()
    build(profile, TailorDraft(summary=DraftSummary(text="Data Engineer experienced with Python.",
                                                    source_ids=["sk1"])))
    assert profile.model_dump_json() == before


def test_skill_relabel_only_for_the_same_skill(profile):
    d = TailorDraft(skill_labels={"sk8": "Kubernetes", "sk7": "Kafka", "sk1": "Python"})
    changes, doc = build(profile, d)
    by = {c.id: c for c in changes}
    assert by["rename_skill:sk8"].status == "accepted"
    assert by["rename_skill:sk7"].status == "blocked"            # Docker is not Kafka
    assert "rename_skill:sk1" not in by                          # no-op ignored
    names = [n for _, ns in doc.skills for n in ns]
    assert "Kubernetes" in names and "k8s" not in names and "Kafka" not in names and "Docker" in names


def test_user_edits_win_but_concerns_stay_visible(profile):
    d = TailorDraft(experience=[DraftEntry(id="e1", bullets=[DraftBullet(
        text="Deployed pipeline services on Kubernetes with Docker, reducing failed runs by 35%.", source_ids=["e1b3"])])])
    edit = "Deployed pipeline services on Kubernetes with Docker, cutting failed runs by 40%."
    changes, doc = build(profile, d, overrides={"rewrite_bullet:e1b3": edit})
    ch = next(c for c in changes if c.id == "rewrite_bullet:e1b3")
    assert ch.edited and ch.status == "accepted" and any("numbers" in v for v in ch.violations)
    assert doc.experience[0].bullets[0].text == edit
