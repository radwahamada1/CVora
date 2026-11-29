"""Deterministic job analysis.

Used (1) as the offline/no-AI analyzer, (2) by the fake provider in tests, and
(3) to validate AI analyses: every requirement an AI returns must be grounded in
a verbatim quote from the posting, otherwise it is dropped."""
from __future__ import annotations

import re

from .models import JobAnalysis, JobPosting, Requirement
from .skills import canonical, find_skills
from .text import norm

REQ_HEAD = re.compile(r"^(requirements?|qualifications?|minimum qualifications|basic qualifications|required"
                      r"( skills| qualifications)?|what you('ll)? (need|bring)|what we('re)? looking for|"
                      r"who you are|must[- ]haves?|you have|skills( and experience)?|your profile)\b", re.I)
PREF_HEAD = re.compile(r"^(preferred( qualifications| skills)?|nice[- ]to[- ]haves?|bonus( points)?|"
                       r"pluses|it'?s a plus|desired|additional qualifications|good to have)\b", re.I)
RESP_HEAD = re.compile(r"^(responsibilities|what you('ll)? do|the role|your role|key responsibilities|"
                       r"duties|in this role|day[- ]to[- ]day)\b", re.I)
OTHER_HEAD = re.compile(r"^(benefits|perks|about (us|the company)|why join|compensation|salary|"
                        r"equal opportunity|our (values|culture))\b", re.I)
PREF_INLINE = re.compile(r"\b(nice to have|preferred|a plus|bonus|ideally|desirable)\b", re.I)
YEARS = re.compile(r"(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?(?:years?|yrs?)", re.I)
EDU = re.compile(r"\b(bachelor'?s?|master'?s?|ph\.?d|doctorate|degree|bsc|msc|mba|b\.s\.|m\.s\.)\b", re.I)
CERT = re.compile(r"\b(certifi(ed|cation|cate)s?|licen[cs]e[ds]?)\b", re.I)
SENIORITY = [("intern", r"\bintern(ship)?\b"), ("junior", r"\b(junior|jr\.?|entry[- ]level|graduate)\b"),
             ("principal", r"\bprincipal\b"), ("staff", r"\bstaff\b"), ("lead", r"\b(lead|head of)\b"),
             ("manager", r"\bmanager\b"), ("senior", r"\b(senior|sr\.?)\b"), ("mid", r"\b(mid[- ]level|intermediate)\b")]


def _display(canon: str, text: str) -> str:
    """Keep the posting's own spelling of a skill where possible."""
    from .skills import SYNONYMS
    for cand in [canon] + SYNONYMS.get(canon, []):
        m = re.search(r"(?<![\w+#])" + re.escape(cand) + r"(?![\w+#])", text, re.I)
        if m:
            return m.group(0)
    return canon


def _sections(desc: str) -> list[tuple[str, str]]:
    """Split description into (section_kind, line) pairs."""
    out, kind = [], "intro"
    for raw in desc.split("\n"):
        line = raw.strip().lstrip("-*•●▪– ").strip()
        if not line:
            continue
        head = line.rstrip(":").strip()
        if len(head) < 60:
            if PREF_HEAD.match(head):
                kind = "preferred"; continue
            if REQ_HEAD.match(head):
                kind = "required"; continue
            if RESP_HEAD.match(head):
                kind = "responsibilities"; continue
            if OTHER_HEAD.match(head):
                kind = "other"; continue
        out.append((kind, line))
    return out


def analyze(posting: JobPosting) -> JobAnalysis:
    desc = posting.description
    secs = _sections(desc)
    has_req_section = any(k in ("required", "preferred") for k, _ in secs)
    reqs: dict[tuple[str, str], Requirement] = {}
    responsibilities: list[str] = []
    min_years = None

    def add(r: Requirement):
        key = (r.kind, canonical(r.text))
        prev = reqs.get(key)
        if prev is None or (prev.importance == "preferred" and r.importance == "required"):
            reqs[key] = r

    for kind, line in secs:
        if kind in ("other",):
            continue
        if kind == "responsibilities":
            if len(responsibilities) < 30:
                responsibilities.append(line[:300])
            if has_req_section:
                continue
        if kind == "intro" and has_req_section:
            continue
        importance = "preferred" if (kind == "preferred" or PREF_INLINE.search(line)) else "required"
        quote = line[:400]
        ym = YEARS.search(line)
        if ym and re.search(r"experience|years", line, re.I):
            y = float(ym.group(1))
            if y <= 40 and importance == "required":
                min_years = max(min_years or 0, y)
            add(Requirement(text=f"{int(y)}+ years of experience", kind="experience",
                            importance=importance, quote=quote))
        if EDU.search(line):
            add(Requirement(text=line[:160], kind="education", importance=importance, quote=quote))
            continue
        if CERT.search(line):
            add(Requirement(text=line[:160], kind="certification", importance=importance, quote=quote))
        found = find_skills(line)
        for s in sorted(found):
            add(Requirement(text=_display(s, line), kind="skill", importance=importance, quote=quote))
        if not found and not ym and kind in ("required", "preferred") and len(line) > 12:
            add(Requirement(text=line[:160], kind="other", importance=importance, quote=quote))

    # keyword frequency over whole posting
    freq: dict[str, int] = {}
    for s in find_skills(desc):
        freq[s] = len(re.findall(r"(?<![\w+#])" + re.escape(s) + r"(?![\w+#])", norm(desc))) or 1
    keywords = [_display(k, desc) for k, _ in sorted(freq.items(), key=lambda kv: (-kv[1], kv[0]))][:25]

    seniority = ""
    title = posting.title or ""
    for name, pat in SENIORITY:
        if re.search(pat, title, re.I):
            seniority = name
            break
    emp = posting.employment_type
    if not emp:
        m = re.search(r"\b(full[- ]time|part[- ]time|contract|temporary|internship|freelance)\b", desc, re.I)
        emp = m.group(1).lower() if m else ""

    return JobAnalysis(requirements=list(reqs.values())[:60], responsibilities=responsibilities,
                       min_years=min_years, seniority=seniority, employment_type=emp,
                       keywords=keywords, provider="heuristic")


def ground_analysis(ai: JobAnalysis, posting: JobPosting) -> tuple[JobAnalysis, list[str]]:
    """Drop AI requirements whose quote is not verbatim in the posting, or whose
    named skill does not appear in the posting. Returns (clean, dropped_notes)."""
    desc_n = norm(posting.description)
    kept, dropped = [], []
    for r in ai.requirements:
        q = norm(r.quote)
        if not q or q not in desc_n:
            dropped.append(f"ungrounded quote for {r.text!r}")
            continue
        if r.kind == "skill":
            if canonical(r.text) not in find_skills(posting.description, extra=[r.text]):
                dropped.append(f"skill {r.text!r} not in posting")
                continue
        kept.append(r)
    kw = [k for k in ai.keywords if norm(k) and norm(k) in desc_n]
    clean = ai.model_copy(update={"requirements": kept, "keywords": kw})
    return clean, dropped
