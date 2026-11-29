from datetime import date

from cvora.core.analyze import analyze
from cvora.core.models import JobAnalysis, Requirement
from cvora.core.scoring import ProfileIndex, score


def test_score_is_explainable_and_deterministic(profile, linkedin_posting):
    a = analyze(linkedin_posting)
    r1 = score(profile, a, today=date(2026, 11, 29))
    r2 = score(profile, a, today=date(2026, 11, 29))
    assert r1.model_dump() == r2.model_dump()
    assert abs(sum(c.points for c in r1.components) - r1.score) <= 1
    assert abs(sum(c.weight for c in r1.components) - 100) < 0.5
    by = {i.requirement.text.lower(): i for i in r1.items}
    assert by["kubernetes"].status == "matched"          # k8s in profile counts
    assert any(e.source_id in ("sk8", "e1b3", "e1") for e in by["kubernetes"].evidence)
    assert by["snowflake"].status == "missing"
    assert by["kafka"].status == "missing"
    exp = next(i for i in r1.items if i.requirement.kind == "experience")
    assert exp.status == "matched"                        # 2019-01..present > 5 years
    edu = next(i for i in r1.items if i.requirement.kind == "education")
    assert edu.status == "matched"


def test_weights_redistribute_when_parts_do_not_apply(profile):
    a = JobAnalysis(requirements=[Requirement(text="Python", quote="Python"),
                                  Requirement(text="Rust", quote="Rust")])
    r = score(profile, a)
    req = next(c for c in r.components if c.name == "required")
    assert req.weight == 100 and r.score == 50


def test_total_years_merges_overlaps(profile):
    yrs = ProfileIndex(profile).total_years(today=date(2026, 1, 1))
    assert 6.8 < yrs < 7.2
