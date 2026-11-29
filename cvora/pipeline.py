"""End-to-end pipeline: posting -> analysis -> match -> tailor -> fact gate ->
LaTeX -> PDF -> validation. Emits progress states the Orb displays."""
from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Callable

from . import paths
from .ai import tasks
from .ai.base import AIError, AIProvider, CallOptions, Cancelled
from .core import scoring, tailor as tailor_mod
from .core.models import JobPosting, MatchReport, ResumeDocument, TailorDraft
from .latex.compile import CompileError, compile_tex
from .latex.render import render
from .latex.validate import validate
from .storage.db import Store

log = logging.getLogger("cvora.pipeline")

STATES = ("idle", "job_detected", "apply_detected", "extracting", "analyzing", "generating", "compiling",
          "ready", "error")


class CancelToken:
    def __init__(self):
        self._e = threading.Event()

    def cancel(self):
        self._e.set()

    @property
    def cancelled(self) -> bool:
        return self._e.is_set()


@dataclass
class PipelineResult:
    job_id: str
    resume_id: int | None
    status: str                     # ready | failed | cancelled | duplicate
    message: str = ""
    score: int | None = None
    notes: list[str] = field(default_factory=list)


Progress = Callable[[str, str], None]


class Pipeline:
    def __init__(self, store: Store, provider: AIProvider | None, allow_network_latex: bool = True,
                 dedupe_seconds: int = 600):
        self.store = store
        self.provider = provider
        self.allow_network_latex = allow_network_latex
        self.dedupe_seconds = dedupe_seconds
        self._inflight: set[str] = set()
        self._lock = threading.Lock()

    def recent_ready(self, job_id: str) -> dict | None:
        """A ready resume for this job made from the current profile within the dedupe window."""
        _, pver = self.store.get_profile()
        recent = self.store.list_resumes(job_id)
        if recent and recent[0]["status"] == "ready" and recent[0]["profile_version"] == pver and                 _age_s(recent[0]["created_at"]) < self.dedupe_seconds:
            return recent[0]
        return None

    def _opts(self, cancel: CancelToken) -> CallOptions:
        return CallOptions(cancel_check=lambda: cancel.cancelled)

    def run(self, posting: JobPosting, progress: Progress | None = None, cancel: CancelToken | None = None,
            force: bool = False) -> PipelineResult:
        progress = progress or (lambda s, d: None)
        cancel = cancel or CancelToken()
        profile, pver = self.store.get_profile()
        job_id, _ = self.store.upsert_job(posting)
        if profile is None:
            progress("error", "Set up your Master Resume first")
            return PipelineResult(job_id, None, "failed", "No Master Resume yet. Open CVora to set it up.")
        with self._lock:
            if job_id in self._inflight:
                return PipelineResult(job_id, None, "duplicate", "Already working on this job")
            if not force:
                recent = self.recent_ready(job_id)
                if recent:
                    return PipelineResult(job_id, recent["id"], "duplicate",
                                          "A resume for this job was just made", score=recent["score"])
            self._inflight.add(job_id)
        rid = None
        try:
            progress("extracting", posting.title or "Reading the job")
            version = self.store.next_version(job_id)
            rid = self.store.add_resume(job_id=job_id, version=version, created_at=_now(), profile_version=pver,
                                        status="working", provider=getattr(self.provider, "name", "offline"))

            progress("analyzing", "Understanding the requirements")
            analysis, notes = tasks.analyze_job(self.provider, posting, self._opts(cancel),
                                                cache=self.store.cache, usage_log=self.store.log_usage)
            self.store.save_analysis(job_id, analysis, notes)
            report = scoring.score(profile, analysis)
            self.store.update_resume(rid, score=report.score, match_json=report.model_dump_json())

            progress("generating", "Tailoring your resume")
            try:
                draft = tasks.tailor(self.provider, profile, posting, analysis, report, self._opts(cancel),
                                     cache=self.store.cache, usage_log=self.store.log_usage)
            except AIError as e:
                notes.append(f"AI tailoring unavailable ({e}); used the offline tailor")
                draft = tasks.tailor(None, profile, posting, analysis, report)
            if cancel.cancelled:
                raise Cancelled()
            self.store.update_resume(rid, draft_json=draft.model_dump_json())
            result = self._produce(rid, job_id, version, profile, draft, set(), progress, cancel)
            result.notes = notes + result.notes
            result.score = report.score
            self.store.update_resume(rid, notes_json=json.dumps(result.notes))
            return result
        except Cancelled:
            if rid:
                self.store.update_resume(rid, status="cancelled")
            progress("idle", "Cancelled")
            return PipelineResult(job_id, rid, "cancelled", "Cancelled")
        except Exception as e:  # never crash the app; record and report
            log.exception("pipeline failed")
            msg = str(e) or e.__class__.__name__
            if rid:
                self.store.update_resume(rid, status="failed", error=msg)
            progress("error", msg)
            return PipelineResult(job_id, rid, "failed", msg)
        finally:
            with self._lock:
                self._inflight.discard(job_id)

    def rebuild(self, rid: int, rejected: set[str], progress: Progress | None = None,
                overrides: dict[str, str] | None = None) -> PipelineResult:
        """Re-assemble a resume after the user accepts/rejects changes (no AI call)."""
        progress = progress or (lambda s, d: None)
        row = self.store.get_resume(rid)
        profile, _ = self.store.get_profile()
        draft = TailorDraft.model_validate_json(row["draft_json"]) if row and row["draft_json"] else None
        if not row or profile is None or draft is None:
            return PipelineResult(row["job_id"] if row else "", rid, "failed", "Nothing to rebuild")
        try:
            if overrides is None:
                overrides = json.loads(row.get("overrides_json") or "{}")
            return self._produce(rid, row["job_id"], row["version"], profile, draft, rejected, progress,
                                 CancelToken(), overrides)
        except Exception as e:
            log.exception("rebuild failed")
            progress("error", str(e))
            return PipelineResult(row["job_id"], rid, "failed", str(e))

    def _produce(self, rid, job_id, version, profile, draft, rejected, progress, cancel,
                 overrides: dict[str, str] | None = None) -> PipelineResult:
        overrides = overrides or {}
        changes, doc = tailor_mod.build(profile, draft, rejected, overrides)
        blocked = [c for c in changes if c.status == "blocked"]
        tex_source = render(doc)
        folder = paths.resumes_dir() / job_id
        folder.mkdir(parents=True, exist_ok=True)
        tex_path = folder / f"v{version}.tex"
        pdf_path = folder / f"v{version}.pdf"
        tex_path.write_text(tex_source, encoding="utf-8")
        self.store.update_resume(rid, changes_json=json.dumps([c.model_dump() for c in changes]),
                                 rejected_json=json.dumps(sorted(rejected)), doc_json=doc.model_dump_json(),
                                 overrides_json=json.dumps(overrides),
                                 tex_path=str(tex_path))
        progress("compiling", "Building the PDF")
        try:
            compiled = compile_tex(tex_source, pdf_path, allow_network=self.allow_network_latex,
                                   cancel_check=lambda: cancel.cancelled)
        except CompileError as e:
            raise RuntimeError(f"PDF build failed: {e}") from e
        report = validate(pdf_path, doc, compile_log=compiled.log)
        status = "ready" if report.ok else "failed"
        self.store.update_resume(rid, pdf_path=str(pdf_path), validation_json=report.model_dump_json(),
                                 status=status, error=None if report.ok else "; ".join(report.issues))
        notes = [f"{len(blocked)} AI change(s) blocked by the fact check"] if blocked else []
        if report.ok:
            progress("ready", "Your resume is ready")
            return PipelineResult(job_id, rid, "ready", "Your resume is ready", notes=notes + report.warnings)
        progress("error", "PDF check failed")
        return PipelineResult(job_id, rid, "failed", "; ".join(report.issues), notes=notes)


def load_report(row: dict) -> MatchReport | None:
    return MatchReport.model_validate_json(row["match_json"]) if row.get("match_json") else None


def load_doc(row: dict) -> ResumeDocument | None:
    return ResumeDocument.model_validate_json(row["doc_json"]) if row.get("doc_json") else None


def _now() -> str:
    from .core.models import now_iso
    return now_iso()


def _age_s(iso: str) -> float:
    from datetime import datetime
    try:
        return time.time() - datetime.fromisoformat(iso).timestamp()
    except ValueError:
        return 1e9
