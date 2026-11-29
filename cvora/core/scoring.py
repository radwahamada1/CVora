"""Deterministic, explainable match scoring.

Method v1 (shown to the user verbatim in the report):
  required requirements covered ........ 60
  preferred requirements covered ....... 20
  experience years vs. stated minimum .. 10
  education + certification ............ 10
Components that do not apply to a posting (e.g. no preferred items) are
removed and the remaining weights are scaled back up to 100. A requirement
counts 1 if matched, 0.5 if partially matched, 0 if missing. Every match cites
the profile entries that support it."""
from __future__ import annotations

from datetime import date

from .models import (Evidence, JobAnalysis, MasterProfile, MatchItem, MatchReport, Requirement,
                     ScoreComponent)
from .skills import canonical, find_skills
from .text import content_words, norm

BASE_WEIGHTS = {"required": 60.0, "preferred": 20.0, "experience": 10.0, "education": 10.0}


class ProfileIndex:
    def __init__(self, profile: MasterProfile):
        self.profile = profile
        self.sources = profile.source_map()
        self.norm_sources = {k: norm(v) for k, v in self.sources.items()}
        self.user_skill_names = [s.name for s in profile.skills]
        extra_terms = (self.user_skill_names + [t for e in profile.experience for t in e.skills]
                       + [t for p in profile.projects for t in p.technologies])
        self.extra_terms = sorted(set(extra_terms))
        self.skill_evidence: dict[str, list[str]] = {}
        for sid, text in self.sources.items():
            for s in find_skills(text, extra=self.extra_terms):
                self.skill_evidence.setdefault(s, []).append(sid)
        for s in profile.skills:
            self.skill_evidence.setdefault(canonical(s.name), [])
            if s.id not in self.skill_evidence[canonical(s.name)]:
                self.skill_evidence[canonical(s.name)].insert(0, s.id)

    def has_skill(self, canon: str) -> list[str]:
        return self.skill_evidence.get(canon, [])

    def evidence(self, ids: list[str], limit: int = 3) -> list[Evidence]:
        seen, out = set(), []
        for i in ids:
            if i in seen:
                continue
            seen.add(i)
            out.append(Evidence(source_id=i, text=self.profile.describe(i)[:200]))
            if len(out) >= limit:
                break
        return out

    def total_years(self, today: date | None = None) -> float:
        today = today or date.today()
        spans = []
        for e in self.profile.experience:
            if not e.start:
                continue
            s = _to_date(e.start)
            en = _to_date(e.end, end=True) if e.end else today
            if en > s:
                spans.append((s, en))
        spans.sort()
        merged: list[list[date]] = []
        for s, en in spans:
            if merged and s <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], en)
            else:
                merged.append([s, en])
        return round(sum((en - s).days for s, en in merged) / 365.25, 1)


def _to_date(v: str, end: bool = False) -> date:
    parts = v.split("-")
    y = int(parts[0])
    m = int(parts[1]) if len(parts) > 1 else (12 if end else 1)
    return date(y, m, 28 if end else 1)


def match_requirement(req: Requirement, idx: ProfileIndex) -> MatchItem:
    if req.kind == "experience":
        return MatchItem(requirement=req, status="missing", note="scored in the experience component")
    terms = find_skills(req.text, extra=idx.extra_terms) if req.kind != "skill" else {canonical(req.text)}
    if req.kind == "skill" or terms:
        hit = {t: idx.has_skill(t) for t in terms}
        found = [t for t, ev in hit.items() if ev]
        ev_ids = [i for t in found for i in hit[t]]
        if found and len(found) == len(terms):
            return MatchItem(requirement=req, status="matched", evidence=idx.evidence(ev_ids))
        if found:
            missing = ", ".join(sorted(set(terms) - set(found)))
            return MatchItem(requirement=req, status="partial", evidence=idx.evidence(ev_ids),
                             note=f"not found in profile: {missing}")
        if req.kind == "skill":
            return MatchItem(requirement=req, status="missing", note="not found in your profile")
    # Free-text requirement (education, certification, other): word overlap
    words = content_words(req.text)
    if not words:
        return MatchItem(requirement=req, status="missing")
    best_id, best = None, 0.0
    for sid, text in idx.norm_sources.items():
        tw = set(text.split())
        ov = len(words & tw) / len(words)
        if ov > best:
            best, best_id = ov, sid
    if req.kind == "education":
        lvl = _degree_level(req.text)
        have = max((_degree_level(f"{e.degree} {e.field}") for e in idx.profile.education), default=0)
        if lvl and have >= lvl:
            ids = [e.id for e in idx.profile.education if _degree_level(f"{e.degree} {e.field}") >= lvl]
            return MatchItem(requirement=req, status="matched", evidence=idx.evidence(ids),
                             note="degree level meets the requirement")
        if lvl and have:
            return MatchItem(requirement=req, status="partial",
                             evidence=idx.evidence([e.id for e in idx.profile.education]),
                             note="your highest degree is below the stated level")
    if best >= 0.6 and best_id:
        return MatchItem(requirement=req, status="matched", evidence=idx.evidence([best_id]))
    if best >= 0.34 and best_id:
        return MatchItem(requirement=req, status="partial", evidence=idx.evidence([best_id]),
                         note="related wording found; check it applies")
    return MatchItem(requirement=req, status="missing", note="no supporting entry found")


def _degree_level(text: str) -> int:
    t = norm(text)
    if any(k in t.split() or k in t for k in ("phd", "ph.d", "doctorate")):
        return 3
    if any(w in t.split() for w in ("master", "master's", "masters", "msc", "m.sc", "mba", "ms", "ma")):
        return 2
    if any(w in t.split() for w in ("bachelor", "bachelor's", "bachelors", "bsc", "b.sc", "bs", "ba", "degree",
                                    "b.s", "beng", "b.eng")):
        return 1
    return 0


def score(profile: MasterProfile, analysis: JobAnalysis, today: date | None = None) -> MatchReport:
    idx = ProfileIndex(profile)
    items = [match_requirement(r, idx) for r in analysis.requirements]
    val = {"matched": 1.0, "partial": 0.5, "missing": 0.0}

    def frac(sel):
        sel = list(sel)
        return (sum(val[i.status] for i in sel) / len(sel), len(sel)) if sel else (None, 0)

    req_items = [i for i in items if i.requirement.importance == "required"
                 and i.requirement.kind not in ("experience", "education", "certification")]
    pref_items = [i for i in items if i.requirement.importance == "preferred"
                  and i.requirement.kind not in ("experience", "education", "certification")]
    edu_items = [i for i in items if i.requirement.kind in ("education", "certification")]

    parts: dict[str, tuple[float | None, str]] = {}
    f, n = frac(req_items)
    parts["required"] = (f, f"{sum(1 for i in req_items if i.status == 'matched')} matched, "
                            f"{sum(1 for i in req_items if i.status == 'partial')} partial of {n} required")
    f, n = frac(pref_items)
    parts["preferred"] = (f, f"{sum(1 for i in pref_items if i.status == 'matched')} matched of {n} preferred")
    if analysis.min_years:
        have = idx.total_years(today)
        parts["experience"] = (min(1.0, have / analysis.min_years),
                               f"{have:g} years in profile vs {analysis.min_years:g} asked")
        for i in items:
            if i.requirement.kind == "experience":
                need = analysis.min_years
                i.status = "matched" if have >= need else ("partial" if have >= need * 0.6 else "missing")
                i.note = f"{have:g} years of experience in your profile"
    else:
        parts["experience"] = (None, "no minimum stated")
    f, n = frac(edu_items)
    parts["education"] = (f, f"{sum(1 for i in edu_items if i.status == 'matched')} matched of {n}")

    applicable = {k: w for k, w in BASE_WEIGHTS.items() if parts[k][0] is not None}
    total_w = sum(applicable.values()) or 1.0
    comps, pts = [], 0.0
    for k, w in BASE_WEIGHTS.items():
        f, detail = parts[k]
        if f is None:
            comps.append(ScoreComponent(name=k, weight=0, earned=0, points=0, detail=f"not applicable: {detail}"))
            continue
        weight = round(w * 100 / total_w, 1)
        p = weight * f
        pts += p
        comps.append(ScoreComponent(name=k, weight=weight, earned=round(f, 3), points=round(p, 1), detail=detail))
    return MatchReport(score=int(round(pts)) if applicable else 0, components=comps, items=items)
