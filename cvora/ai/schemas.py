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
