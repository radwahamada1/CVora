"""Domain models. Every object that crosses a boundary (AI, storage, LaTeX,
browser bridge) is one of these pydantic models, so it is validated on entry."""
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, Field, field_validator, model_validator

DATE_RE = re.compile(r"^\d{4}(-(0[1-9]|1[0-2]))?$")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _check_date(v: str | None) -> str | None:
    if v in (None, ""):
        return None
    v = v.strip()
    if not DATE_RE.match(v):
        raise ValueError("date must be YYYY or YYYY-MM")
    return v


DateStr = Annotated[str | None, BeforeValidator(_check_date)]


# --------------------------------------------------------------------------
# Master profile (the user's verified facts)
# --------------------------------------------------------------------------
class Link(BaseModel):
    label: str = Field(max_length=60)
    url: str = Field(max_length=300)

    @field_validator("url")
    @classmethod
    def _scheme(cls, v: str) -> str:
        v = v.strip()
        if not re.match(r"^(https?://|mailto:)", v, re.I):
            v = "https://" + v
        return v


class Personal(BaseModel):
    full_name: str = Field(min_length=1, max_length=120)
    headline: str = Field(default="", max_length=160)
    email: str = Field(default="", max_length=200)
    phone: str = Field(default="", max_length=60)
    location: str = Field(default="", max_length=120)
    links: list[Link] = Field(default_factory=list)


class Skill(BaseModel):
    id: str
    name: str = Field(min_length=1, max_length=80)
    category: str = Field(default="", max_length=60)


class Bullet(BaseModel):
    id: str
    text: str = Field(min_length=1, max_length=600)


class Experience(BaseModel):
    id: str
    title: str = Field(min_length=1, max_length=140)
    company: str = Field(min_length=1, max_length=140)
    location: str = Field(default="", max_length=120)
    start: DateStr = None
    end: DateStr = None  # None = present
    bullets: list[Bullet] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)  # technologies used in this role


class Project(BaseModel):
    id: str
    name: str = Field(min_length=1, max_length=140)
    role: str = Field(default="", max_length=120)
    url: str = Field(default="", max_length=300)
    start: DateStr = None
    end: DateStr = None
    bullets: list[Bullet] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)


class Education(BaseModel):
    id: str
    institution: str = Field(min_length=1, max_length=160)
    degree: str = Field(default="", max_length=160)
    field: str = Field(default="", max_length=160)
    location: str = Field(default="", max_length=120)
    start: DateStr = None
    end: DateStr = None
    details: list[Bullet] = Field(default_factory=list)


class Certification(BaseModel):
    id: str
    name: str = Field(min_length=1, max_length=160)
    issuer: str = Field(default="", max_length=120)
    date: DateStr = None


class Achievement(BaseModel):
    id: str
    text: str = Field(min_length=1, max_length=400)


class Language(BaseModel):
    id: str
    name: str = Field(min_length=1, max_length=60)
    level: str = Field(default="", max_length=60)


class MasterProfile(BaseModel):
    personal: Personal
    summary: str = Field(default="", max_length=1200)
    skills: list[Skill] = Field(default_factory=list)
    experience: list[Experience] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    education: list[Education] = Field(default_factory=list)
    certifications: list[Certification] = Field(default_factory=list)
    achievements: list[Achievement] = Field(default_factory=list)
    languages: list[Language] = Field(default_factory=list)

    @model_validator(mode="after")
    def _unique_ids(self) -> "MasterProfile":
        seen: set[str] = set()
        for _id, _ in self.iter_sources():
            if _id in seen:
                raise ValueError(f"duplicate id {_id!r}")
            seen.add(_id)
        return self

    def iter_sources(self):
        """Yield (id, text) for every citable fact in the profile."""
        if self.summary:
            yield "summary", self.summary
        if self.personal.headline:
            yield "headline", self.personal.headline
        for s in self.skills:
            yield s.id, s.name
        for e in self.experience:
            yield e.id, f"{e.title} at {e.company} {' '.join(e.skills)}"
            for b in e.bullets:
                yield b.id, b.text
        for p in self.projects:
            yield p.id, f"{p.name} {p.role} {' '.join(p.technologies)}"
            for b in p.bullets:
                yield b.id, b.text
        for ed in self.education:
            yield ed.id, f"{ed.degree} {ed.field} {ed.institution}"
            for b in ed.details:
                yield b.id, b.text
        for c in self.certifications:
            yield c.id, f"{c.name} {c.issuer}"
        for a in self.achievements:
            yield a.id, a.text
        for lang in self.languages:
            yield lang.id, f"{lang.name} {lang.level}"

    def describe(self, source_id: str) -> str:
        """Human-readable label for a citable entry (used in reports and the UI)."""
        if source_id == "summary":
            return "Your summary"
        if source_id == "headline":
            return f"Headline: {self.personal.headline}"
        for s in self.skills:
            if s.id == source_id:
                return f"Skill: {s.name}"
        for e in self.experience:
            if e.id == source_id:
                return f"{e.title}, {e.company}" + (f" (tools: {', '.join(e.skills)})" if e.skills else "")
            for b in e.bullets:
                if b.id == source_id:
                    return b.text
        for p in self.projects:
            if p.id == source_id:
                return f"Project: {p.name}" + (f" ({', '.join(p.technologies)})" if p.technologies else "")
            for b in p.bullets:
                if b.id == source_id:
                    return b.text
        for ed in self.education:
            if ed.id == source_id:
                return ", ".join(x for x in (ed.degree, ed.field, ed.institution) if x)
            for b in ed.details:
                if b.id == source_id:
                    return b.text
        for c in self.certifications:
            if c.id == source_id:
                return f"Certification: {c.name}"
        for a in self.achievements:
            if a.id == source_id:
                return a.text
        for lang in self.languages:
            if lang.id == source_id:
                return f"Language: {lang.name}"
        return source_id

    def source_map(self) -> dict[str, str]:
        return dict(self.iter_sources())

    def fingerprint(self) -> str:
        return hashlib.sha256(self.model_dump_json().encode()).hexdigest()[:16]


# --------------------------------------------------------------------------
# Jobs
# --------------------------------------------------------------------------
JobSource = Literal["linkedin", "indeed", "jsonld", "generic", "manual"]


class JobPosting(BaseModel):
    source: JobSource = "manual"
    url: str = Field(default="", max_length=2000)
    title: str = Field(default="", max_length=200)
    company: str = Field(default="", max_length=200)
    location: str = Field(default="", max_length=200)
    employment_type: str = Field(default="", max_length=80)
    description: str = Field(min_length=40, max_length=40000)
    captured_at: str = Field(default_factory=now_iso)

    @property
    def id(self) -> str:
        key = canonical_job_url(self.url) or (self.title + "|" + self.company + "|" + self.description[:500])
        return hashlib.sha256(key.encode()).hexdigest()[:16]


def canonical_job_url(url: str) -> str:
    """Strip tracking parameters so the same job seen twice dedupes."""
    if not url:
        return ""
    m = re.search(r"linkedin\.com/jobs/(?:view/(?:[^/?#]*-)?|.*[?&]currentJobId=)(\d+)", url)
    if m:
        return f"linkedin:{m.group(1)}"
    m = re.search(r"indeed\.[a-z.]+/.*[?&](?:jk|vjk)=([0-9a-f]+)", url)
    if m:
        return f"indeed:{m.group(1)}"
    return re.sub(r"[?#].*$", "", url.strip().lower())


ReqKind = Literal["skill", "experience", "education", "certification", "language", "other"]


class Requirement(BaseModel):
    text: str = Field(min_length=1, max_length=160)
    kind: ReqKind = "skill"
    importance: Literal["required", "preferred"] = "required"
    quote: str = Field(default="", max_length=400)  # verbatim evidence from the posting


class JobAnalysis(BaseModel):
    requirements: list[Requirement] = Field(default_factory=list, max_length=60)
    responsibilities: list[str] = Field(default_factory=list, max_length=30)
    min_years: float | None = Field(default=None, ge=0, le=40)
    seniority: str = Field(default="", max_length=40)
    employment_type: str = Field(default="", max_length=40)
    keywords: list[str] = Field(default_factory=list, max_length=40)
    provider: str = ""


# --------------------------------------------------------------------------
# Matching
# --------------------------------------------------------------------------
class Evidence(BaseModel):
    source_id: str
    text: str


class MatchItem(BaseModel):
    requirement: Requirement
    status: Literal["matched", "partial", "missing"]
    evidence: list[Evidence] = Field(default_factory=list)
    note: str = ""


class ScoreComponent(BaseModel):
    name: str
    weight: float      # share of the final 100 after redistribution
    earned: float      # 0..1
    points: float      # weight * earned
    detail: str


class MatchReport(BaseModel):
    score: int
    components: list[ScoreComponent]
    items: list[MatchItem]
    method: str = "v1: required 60 / preferred 20 / experience 10 / education+certs 10, redistributed over applicable parts"


# --------------------------------------------------------------------------
# Tailoring (AI draft -> verified changes -> final resume)
# --------------------------------------------------------------------------
class DraftBullet(BaseModel):
    text: str = Field(min_length=1, max_length=600)
    source_ids: list[str] = Field(min_length=1, max_length=6)
    reason: str = Field(default="", max_length=300)


class DraftEntry(BaseModel):
    id: str  # existing experience/project id
    include: bool = True
    bullets: list[DraftBullet] = Field(default_factory=list, max_length=12)


class DraftSummary(BaseModel):
    text: str = Field(min_length=1, max_length=900)
    source_ids: list[str] = Field(min_length=1, max_length=20)
    reason: str = Field(default="", max_length=300)


class TailorDraft(BaseModel):
    summary: DraftSummary | None = None
    skill_order: list[str] = Field(default_factory=list)  # existing skill ids only
    skill_labels: dict[str, str] = Field(default_factory=dict)  # skill id -> job's spelling of the SAME skill
    experience: list[DraftEntry] = Field(default_factory=list)
    projects: list[DraftEntry] = Field(default_factory=list)
    provider: str = ""


ChangeKind = Literal["summary", "rewrite_bullet", "reorder_bullets", "reorder_entries",
                     "omit_entry", "reorder_skills", "rename_skill"]


class Change(BaseModel):
    id: str
    kind: ChangeKind
    target: str               # id of the entry/bullet/section
    before: str = ""
    after: str = ""
    reason: str = ""
    source_ids: list[str] = Field(default_factory=list)
    status: Literal["accepted", "rejected", "blocked"] = "accepted"
    violations: list[str] = Field(default_factory=list)
    edited: bool = False      # the user rewrote this text themselves


class ResumeBullet(BaseModel):
    id: str
    text: str


class ResumeEntry(BaseModel):
    id: str
    heading: str
    subheading: str = ""
    location: str = ""
    dates: str = ""
    url: str = ""
    bullets: list[ResumeBullet] = Field(default_factory=list)


class ResumeDocument(BaseModel):
    """The fully resolved resume that goes to LaTeX. Built only by code."""
    personal: Personal
    summary: str = ""
    skills: list[tuple[str, list[str]]] = Field(default_factory=list)  # (category, names)
    experience: list[ResumeEntry] = Field(default_factory=list)
    projects: list[ResumeEntry] = Field(default_factory=list)
    education: list[ResumeEntry] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
