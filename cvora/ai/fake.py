"""Deterministic offline provider. Produces conservative, verifiable output
from structured inputs: reorders and selects existing content and only
"rewrites" wording to use the job's own spelling of a skill the user already
has. Used by the test suite and when no AI provider is configured."""
from __future__ import annotations

import re
from typing import Any

from ..core.analyze import analyze
from ..core.models import (DraftBullet, DraftEntry, DraftSummary, JobAnalysis, MasterProfile, MatchReport,
                           TailorDraft)
from ..core.skills import SYNONYMS, canonical, find_skills
from .base import CallOptions, Usage


class FakeProvider:
    name = "offline"
    model = "deterministic-v1"
    sends_data_externally = False

    def generate(self, task, system, user, schema, options: CallOptions, context: dict[str, Any] | None = None):
        ctx = context or {}
        if task == "analyze_job":
            out = analyze(ctx["posting"])
            out = out.model_copy(update={"provider": self.name})
        elif task == "tailor":
            out = tailor(ctx["profile"], ctx["analysis"], ctx["report"])
        else:
            raise ValueError(f"unknown task {task}")
        return schema.model_validate(out.model_dump()), Usage(provider=self.name, model=self.model)


def _relevant_terms(analysis: JobAnalysis, report: MatchReport) -> dict[str, str]:
    """canonical skill -> the job's spelling, for requirements the user meets."""
    terms: dict[str, str] = {}
    for item in report.items:
        r = item.requirement
        if item.status != "missing" and r.kind == "skill":
            terms.setdefault(canonical(r.text), r.text)
    for k in analysis.keywords:
        terms.setdefault(canonical(k), k)
    return terms


def _respell(text: str, terms: dict[str, str]) -> tuple[str, list[str]]:
    """Replace a synonym with the job's spelling (k8s -> Kubernetes)."""
    changed = []
    for canon, job_spelling in terms.items():
        for alt in SYNONYMS.get(canon, []) + [canon]:
            if alt.lower() == job_spelling.lower() or len(alt) < 3:
                continue
            pat = re.compile(r"(?<![\w+#])" + re.escape(alt) + r"(?![\w+#])", re.I)
            if pat.search(text) and not re.search(r"(?<![\w+#])" + re.escape(job_spelling) + r"(?![\w+#])",
                                                   text, re.I):
                text = pat.sub(job_spelling, text, count=1)
                changed.append(job_spelling)
                break
    return text, changed


def tailor(profile: MasterProfile, analysis: JobAnalysis, report: MatchReport) -> TailorDraft:
    terms = _relevant_terms(analysis, report)
    extra = [s.name for s in profile.skills]

    def relevance(text: str) -> int:
        return len(find_skills(text, extra=extra) & set(terms))

    exp = []
    for e in profile.experience:
        scored = sorted(enumerate(e.bullets), key=lambda ib: (-relevance(ib[1].text), ib[0]))
        keep_n = min(6, max(3, sum(1 for _, b in scored if relevance(b.text) > 0)))
        bullets = []
        for _, b in scored[:keep_n]:
            text, changed = _respell(b.text, terms)
            reason = (f"Uses the job's wording: {', '.join(changed)}" if changed else
                      "Matches the job's requirements" if relevance(b.text) else "Kept for context")
            bullets.append(DraftBullet(text=text, source_ids=[b.id], reason=reason))
        exp.append(DraftEntry(id=e.id, include=True, bullets=bullets))

    proj_scores = [(p, relevance(" ".join(p.technologies) + " " + " ".join(b.text for b in p.bullets)))
                   for p in profile.projects]
    relevant_projects = sum(1 for _, s in proj_scores if s > 0)
    projects = []
    for p, s in sorted(proj_scores, key=lambda ps: -ps[1]):
        include = s > 0 or relevant_projects == 0
        bullets = []
        for b in p.bullets:
            text, changed = _respell(b.text, terms)
            bullets.append(DraftBullet(text=text, source_ids=[b.id],
                                       reason=f"Uses the job's wording: {', '.join(changed)}" if changed else ""))
        projects.append(DraftEntry(id=p.id, include=include, bullets=bullets))

    skill_order = [s.id for s in sorted(profile.skills,
                                        key=lambda s: (canonical(s.name) not in terms,
                                                       profile.skills.index(s)))]

    summary = None
    matched_skills = [s for s in profile.skills if canonical(s.name) in terms][:4]
    if matched_skills:
        names = [terms.get(canonical(s.name), s.name) for s in matched_skills]
        listed = ", ".join(names[:-1]) + (f" and {names[-1]}" if len(names) > 1 else names[0])
        if profile.summary:
            base = profile.summary.rstrip()
            text = f"{base}{'' if base.endswith('.') else '.'} Experienced with {listed}."
            srcs = ["summary"] + [s.id for s in matched_skills]
        else:
            lead = profile.personal.headline or (profile.experience[0].title if profile.experience else "")
            text = f"{lead} experienced with {listed}." if lead else f"Experienced with {listed}."
            srcs = (["headline"] if profile.personal.headline else []) + [s.id for s in matched_skills]
        summary = DraftSummary(text=text, source_ids=srcs,
                               reason="Adds the skills this job asks for that you have")
    skill_labels = {s.id: terms[canonical(s.name)] for s in profile.skills
                    if canonical(s.name) in terms and terms[canonical(s.name)].lower() != s.name.lower()}
    return TailorDraft(summary=summary, skill_order=skill_order, skill_labels=skill_labels,
                       experience=exp, projects=projects,
                       provider="offline")
