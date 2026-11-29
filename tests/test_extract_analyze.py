from pathlib import Path

from cvora.core.analyze import analyze, ground_analysis
from cvora.core.extract import build_posting, parse_html
from cvora.core.models import JobAnalysis, Requirement, canonical_job_url

FIX = Path(__file__).parent / "fixtures"


def test_canonical_url_dedupes_tracking_params():
    a = canonical_job_url("https://www.linkedin.com/jobs/view/senior-data-engineer-3901234567/?trk=x&refId=y")
    b = canonical_job_url("https://www.linkedin.com/jobs/collections/recommended/?currentJobId=3901234567")
    assert a == b == "linkedin:3901234567"
    assert canonical_job_url("https://ca.indeed.com/viewjob?jk=abc123&from=serp") == "indeed:abc123"


def test_jsonld_extraction():
    p = parse_html((FIX / "jsonld_job.html").read_text(encoding="utf-8"), url="https://tailspin.example/jobs/1")
    assert (p.source, p.title, p.company) == ("jsonld", "Analytics Engineer", "Tailspin Toys")
    assert p.location == "Montreal, QC, CA" and p.employment_type == "FULL_TIME"
    assert "3+ years of experience with SQL and dbt" in p.description


def test_linkedin_analysis(linkedin_posting):
    a = analyze(linkedin_posting)
    req = {r.text.lower() for r in a.requirements if r.importance == "required" and r.kind == "skill"}
    pref = {r.text.lower() for r in a.requirements if r.importance == "preferred"}
    assert {"python", "sql", "airflow", "kubernetes", "docker", "snowflake", "bigquery"} <= req
    assert {"kafka", "dbt"} <= pref
    assert any("aws" in t for t in pref)
    assert a.min_years == 5
    assert any(r.kind == "education" for r in a.requirements)
    assert not any("health insurance" in r.text.lower() for r in a.requirements)
    assert "Design and run batch and streaming pipelines." in a.responsibilities
    assert a.seniority == "senior"
    for r in a.requirements:  # every requirement is grounded in the posting
        assert r.quote and r.quote.lower()[:30] in linkedin_posting.description.lower()


def test_ground_analysis_drops_hallucinated_requirements(linkedin_posting):
    ai = JobAnalysis(requirements=[
        Requirement(text="Python", quote="Strong Python and SQL."),
        Requirement(text="Rust", quote="Strong Python and SQL."),               # skill not in posting
        Requirement(text="Go", quote="Must know Go and gRPC"),                  # quote not in posting
    ], keywords=["Airflow", "Haskell"])
    clean, dropped = ground_analysis(ai, linkedin_posting)
    assert [r.text for r in clean.requirements] == ["Python"]
    assert clean.keywords == ["Airflow"] and len(dropped) == 2


def test_posting_cleaning_removes_invisible_characters():
    p = build_posting(title="Dev\u200b", description="Line one with hidden\u200b\u202etext. " * 3)
    assert "\u200b" not in p.description and "\u202e" not in p.description and p.title == "Dev"
