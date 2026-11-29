"""Schemas the model fills in. Kept simple and constraint-free so they work as
structured-output schemas; CVora's own models then apply strict validation,
grounding and the fact gate."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from ..core.models import (DraftBullet, DraftEntry, DraftSummary, JobAnalysis, Requirement, TailorDraft)


class AIRequirement(BaseModel):
    text: str
    kind: Literal["skill", "experience", "education", "certification", "language", "other"]
    importance: Literal["required", "preferred"]
    quote: str


class AIJobAnalysis(BaseModel):
    requirements: list[AIRequirement]
    responsibilities: list[str]
    min_years: float | None
    seniority: str
    employment_type: str
    keywords: list[str]

    def to_internal(self) -> JobAnalysis:
        reqs = []
        for r in self.requirements[:60]:
            if r.text.strip():
                reqs.append(Requirement(text=r.text.strip()[:160], kind=r.kind, importance=r.importance,
                                        quote=r.quote.strip()[:400]))
        my = self.min_years if self.min_years is not None and 0 <= self.min_years <= 40 else None
        return JobAnalysis(requirements=reqs, responsibilities=[x[:300] for x in self.responsibilities[:30]],
                           min_years=my, seniority=self.seniority[:40], employment_type=self.employment_type[:40],
                           keywords=[k[:80] for k in self.keywords[:40]])


class AIBullet(BaseModel):
    text: str
    source_ids: list[str]
    reason: str


class AIEntry(BaseModel):
    id: str
    include: bool
    bullets: list[AIBullet]


class AISkillLabel(BaseModel):
    skill_id: str
    label: str


class AISummary(BaseModel):
    text: str
    source_ids: list[str]
    reason: str


class AITailorDraft(BaseModel):
    summary: AISummary | None
    skill_order: list[str]
    skill_labels: list[AISkillLabel]
    experience: list[AIEntry]
    projects: list[AIEntry]

    def to_internal(self, provider: str) -> TailorDraft:
        def bullets(e: AIEntry):
            out = []
            for b in e.bullets[:12]:
                if b.text.strip() and b.source_ids:
                    out.append(DraftBullet(text=b.text.strip()[:600], source_ids=b.source_ids[:6], reason=b.reason[:300]))
            return out

        summary = None
        if self.summary and self.summary.text.strip() and self.summary.source_ids:
            summary = DraftSummary(text=self.summary.text.strip()[:900], source_ids=self.summary.source_ids[:20],
                                   reason=self.summary.reason[:300])
        return TailorDraft(
            summary=summary, skill_order=self.skill_order,
            skill_labels={s.skill_id: s.label[:80] for s in self.skill_labels if s.label.strip()},
            experience=[DraftEntry(id=e.id, include=e.include, bullets=bullets(e)) for e in self.experience],
            projects=[DraftEntry(id=e.id, include=e.include, bullets=bullets(e)) for e in self.projects],
            provider=provider)


class AIImportEntry(BaseModel):
    title: str
    organization: str
    location: str
    start: str | None
    end: str | None
    points: list[str]
    tools: list[str]


class AIImportedProfile(BaseModel):
    """Resume text -> structured facts. Contact details are filled in locally."""
    full_name: str
    headline: str
    location: str
    summary: str
    skills: list[AISkillLabel]           # skill_id holds the category, label the skill name
    experience: list[AIImportEntry]
    projects: list[AIImportEntry]
    education: list[AIImportEntry]       # title=degree, organization=institution, tools=[field]
    certifications: list[AIImportEntry]  # title=name, organization=issuer, start=date
    achievements: list[str]
    languages: list[AISkillLabel]        # skill_id=language, label=level

    def to_internal(self, contact: dict):
        import uuid
        from ..core.importer import _to_ym
        from ..core.models import MasterProfile

        def nid(p):
            return f"{p}{uuid.uuid4().hex[:6]}"

        def ym(v):
            return _to_ym(v) if v else None

        def entries(items, prefix, kind):
            out = []
            for it in items:
                eid = nid(prefix)
                pts = [{"id": f"{eid}b{i}", "text": t.strip()[:600]} for i, t in enumerate(it.points) if t.strip()]
                if kind == "experience":
                    out.append({"id": eid, "title": it.title[:140] or "Role", "company": it.organization[:140] or "Company",
                                "location": it.location[:120], "start": ym(it.start), "end": ym(it.end),
                                "skills": [t[:60] for t in it.tools][:20], "bullets": pts})
                elif kind == "projects":
                    out.append({"id": eid, "name": it.title[:140] or "Project", "role": it.organization[:120], "url": "",
                                "start": ym(it.start), "end": ym(it.end), "technologies": [t[:60] for t in it.tools][:20],
                                "bullets": pts})
                else:
                    out.append({"id": eid, "institution": it.organization[:160] or "Institution", "degree": it.title[:160],
                                "field": (it.tools[0] if it.tools else "")[:160], "location": it.location[:120],
                                "start": ym(it.start), "end": ym(it.end), "details": pts})
            return out

        seen, skills = set(), []
        for s in self.skills:
            if s.label.strip() and s.label.lower() not in seen:
                seen.add(s.label.lower())
                skills.append({"id": nid("sk"), "name": s.label.strip()[:80], "category": s.skill_id.strip()[:60]})
        data = {"personal": {"full_name": (self.full_name.strip() or contact.get("full_name") or "Your Name")[:120],
                             "headline": self.headline[:160],
                             "location": (self.location or contact.get("location", ""))[:120],
                             "email": contact.get("email", ""), "phone": contact.get("phone", ""),
                             "links": contact.get("links", [])},
                "summary": self.summary[:1200], "skills": skills,
                "experience": entries(self.experience, "e", "experience"),
                "projects": entries(self.projects, "p", "projects"),
                "education": entries(self.education, "ed", "education"),
                "certifications": [{"id": nid("c"), "name": c.title[:160], "issuer": c.organization[:120],
                                    "date": ym(c.start)} for c in self.certifications if c.title.strip()],
                "achievements": [{"id": nid("a"), "text": a.strip()[:400]} for a in self.achievements if a.strip()],
                "languages": [{"id": nid("l"), "name": l.skill_id.strip()[:60], "level": l.label.strip()[:60]}
                              for l in self.languages if l.skill_id.strip()]}
        return MasterProfile.model_validate(data)
