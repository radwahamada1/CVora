"""AI tasks with validation, grounding, caching, and safe fallbacks."""
from __future__ import annotations

import hashlib
import logging

from ..core.analyze import analyze as heuristic_analyze, ground_analysis
from ..core.models import JobAnalysis, JobPosting, MasterProfile, MatchReport, TailorDraft
from ..core.text import numbers
from . import prompts
from .base import AIError, AIProvider, CallOptions, Cancelled, Usage

log = logging.getLogger("cvora.ai")


def _cache_key(provider: AIProvider, task: str, system: str, user: str) -> str:
    h = hashlib.sha256()
    for part in (provider.name, provider.model, task, system, user):
        h.update(part.encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()


def _call(provider, task, system, user, schema, options, context, cache, usage_log):
    key = _cache_key(provider, task, system, user)
    if cache is not None and provider.sends_data_externally:
        hit = cache.get(key)
        if hit is not None:
            try:
                obj = schema.model_validate_json(hit)
                u = Usage(provider=provider.name, model=provider.model, cached=True)
                usage_log and usage_log(task, u)
                return obj
            except Exception:
                pass
    if options.cancel_check():
        raise Cancelled()
    obj, usage = provider.generate(task, system, user, schema, options, context)
    if usage_log:
        usage_log(task, usage)
    if cache is not None and provider.sends_data_externally:
        cache.put(key, obj.model_dump_json())
    return obj


def analyze_job(provider: AIProvider | None, posting: JobPosting, options: CallOptions | None = None,
                cache=None, usage_log=None) -> tuple[JobAnalysis, list[str]]:
    """Returns (analysis, notes). Falls back to the deterministic analyzer when
    there is no provider, the provider fails, or nothing it says is grounded."""
    options = options or CallOptions()
    base = heuristic_analyze(posting)
    if provider is None:
        return base, []
    try:
        ai = _call(provider, "analyze_job", prompts.ANALYZE_SYSTEM, prompts.analyze_user(posting),
                   JobAnalysis, options, {"posting": posting}, cache, usage_log)
    except Cancelled:
        raise
    except AIError as e:
        return base, [f"AI analysis unavailable ({e}); used built-in analysis"]
    clean, dropped = ground_analysis(ai, posting)
    notes = [f"discarded: {d}" for d in dropped]
    if clean.min_years is not None and not any(str(int(clean.min_years)) in n for n in numbers(posting.description)):
        notes.append("discarded an experience-years figure that is not in the posting")
        clean = clean.model_copy(update={"min_years": base.min_years})
    if not clean.requirements:
        notes.append("AI returned no grounded requirements; used built-in analysis")
        return base, notes
    return clean.model_copy(update={"provider": provider.name}), notes


def tailor(provider: AIProvider | None, profile: MasterProfile, posting: JobPosting, analysis: JobAnalysis,
           report: MatchReport, options: CallOptions | None = None, cache=None,
           usage_log=None) -> TailorDraft:
    from .fake import tailor as offline_tailor
    options = options or CallOptions()
    if provider is None:
        return offline_tailor(profile, analysis, report)
    return _call(provider, "tailor", prompts.TAILOR_SYSTEM,
                 prompts.tailor_user(profile, posting, analysis, report), TailorDraft, options,
                 {"profile": profile, "analysis": analysis, "report": report, "posting": posting},
                 cache, usage_log)


def import_profile(provider: AIProvider | None, text: str, options: CallOptions | None = None,
                   usage_log=None):
    """Resume text -> (draft MasterProfile, notes). Contact details never leave
    the device: they are parsed locally and masked in the text sent to the AI."""
    from ..core.importer import EMAIL, URL, ground_profile, parse_heuristic
    from ..core.models import MasterProfile
    options = options or CallOptions()
    local = parse_heuristic(text)
    if provider is None:
        return local, ["Imported with CVora's built-in reader. Check every section before saving."]
    contact = local.personal.model_dump()
    masked = EMAIL.sub("[email]", text)
    if local.personal.phone:
        masked = masked.replace(local.personal.phone, "[phone]")
    for link in local.personal.links:
        masked = masked.replace(link.url, "[link]")
    masked = URL.sub("[link]", masked)
    try:
        obj, usage = provider.generate("import_profile", prompts.IMPORT_SYSTEM, prompts.import_user(masked),
                                       MasterProfile, options, {"text": masked, "contact": contact})
        if usage_log:
            usage_log("import_profile", usage)
    except AIError as e:
        return local, [f"AI import unavailable ({e}); used the built-in reader. Check every section before saving."]
    grounded, dropped = ground_profile(obj, text)
    notes = ["Imported with AI. Check every section before saving."]
    if dropped:
        notes.append(f"Left out {len(dropped)} item(s) not found in your file: " + "; ".join(dropped[:5]))
    return grounded, notes
