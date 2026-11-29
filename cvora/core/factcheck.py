"""The fact gate. Every AI-written sentence must be supported by the Master
Profile entries it cites. A sentence that fails any rule is blocked and never
reaches the PDF; the original text is used instead.

Rules (each failure is reported in plain words):
  1. cites at least one existing source, and bullets cite sources from the same entry
  2. every number (dates, %, $, counts) appears in the cited sources
  3. every skill/technology it names is supported by the cited sources or the entry's
     own skill list (synonyms count: "k8s" supports "Kubernetes")
  4. every capitalised term or acronym exists somewhere in the profile
  5. no leadership/ownership verbs the sources do not use (no role inflation)
  6. not much longer than its sources (no padding with invented detail)"""
from __future__ import annotations

import re

from .models import MasterProfile
from .skills import canonical, find_skills
from .text import norm, number_core, numbers

INFLATION = ["led", "lead", "leading", "managed", "manage", "headed", "directed", "supervised", "owned",
             "spearheaded", "founded", "architected", "oversaw", "pioneered", "launched"]
_CAP = re.compile(r"(?<![\w'])([A-Z][A-Za-z0-9+#.]*[A-Za-z0-9+#]|[A-Z]{2,})(?![\w'])")
_SENT_START = re.compile(r"(?:^|[.!?;:]\s+|\n)\s*$")
# Words that are often capitalised at the start of a clause or are generic
_GENERIC_CAPS = {"i", "the", "a", "an", "and", "with", "for", "to", "of", "in", "on", "by", "using", "via"}


class FactContext:
    def __init__(self, profile: MasterProfile):
        self.profile = profile
        self.sources = profile.source_map()
        corpus = " ".join(self.sources.values()) + " " + profile.summary + " " + profile.personal.headline
        corpus += " " + " ".join(e.company + " " + e.title + " " + e.location for e in profile.experience)
        corpus += " " + " ".join(p.name for p in profile.projects)
        self.corpus_norm = norm(corpus)
        self.corpus_words = set(re.findall(r"[\w+#]+", self.corpus_norm))
        self.terms = sorted({s.name for s in profile.skills}
                            | {t for e in profile.experience for t in e.skills}
                            | {t for p in profile.projects for t in p.technologies})
        self.owner: dict[str, str] = {}
        for e in profile.experience:
            self.owner[e.id] = e.id
            for b in e.bullets:
                self.owner[b.id] = e.id
        for p in profile.projects:
            self.owner[p.id] = p.id
            for b in p.bullets:
                self.owner[b.id] = p.id
        self.entry_terms: dict[str, set[str]] = {e.id: {canonical(t) for t in e.skills} for e in profile.experience}
        self.entry_terms.update({p.id: {canonical(t) for t in p.technologies} for p in profile.projects})


def check(text: str, source_ids: list[str], ctx: FactContext, entry_id: str | None = None,
          is_summary: bool = False) -> list[str]:
    v: list[str] = []
    missing = [s for s in source_ids if s not in ctx.sources]
    if missing:
        v.append(f"cites unknown entries: {', '.join(missing)}")
    srcs = [s for s in source_ids if s in ctx.sources]
    if not srcs:
        return v + ["no valid source cited"]
    if entry_id:
        foreign = [s for s in srcs if ctx.owner.get(s) != entry_id]
        if foreign:
            v.append(f"cites entries from a different role/project: {', '.join(foreign)}")
    src_text = " ".join(ctx.sources[s] for s in srcs)
    src_norm = norm(src_text)

    # 2. numbers
    src_nums = {number_core(n) for n in numbers(src_text)}
    bad_nums = sorted({n for n in numbers(text) if number_core(n) and number_core(n) not in src_nums})
    if bad_nums:
        v.append(f"numbers not in the source: {', '.join(bad_nums)}")

    # 3. skills
    allowed = set(find_skills(src_text, extra=ctx.terms))
    if entry_id:
        allowed |= ctx.entry_terms.get(entry_id, set())
    else:  # summary: may name any skill the user verifiably has
        allowed |= {canonical(t) for t in ctx.terms}
    named = find_skills(text, extra=ctx.terms)
    extra = sorted(named - allowed)
    if extra:
        v.append(f"skills not supported by the source: {', '.join(extra)}")

    # 4. capitalised terms / acronyms
    src_words_all = set(re.findall(r"[\w+#]+", src_norm))
    unknown = []
    for m in _CAP.finditer(text):
        word = m.group(1)
        lw = norm(word)
        if not lw or lw in _GENERIC_CAPS or lw in src_words_all or lw in ctx.corpus_words:
            continue
        if _SENT_START.search(text[:m.start()]) and not word.isupper():
            continue  # ordinary sentence-initial capital
        if canonical(word) in allowed:
            continue
        unknown.append(word)
    if unknown:
        v.append(f"names not found in your profile: {', '.join(sorted(set(unknown)))}")

    # 5. role inflation
    src_words = set(src_norm.split())
    infl = sorted({w for w in norm(text).split() if w in INFLATION and w not in src_words})
    if infl:
        v.append(f"stronger role wording than the source: {', '.join(infl)}")

    # 6. padding (summaries draw on many short sources, so they are length-capped by schema instead)
    if not is_summary and len(text) > 1.6 * len(src_text) + 60:
        v.append("much longer than its source")
    return v
