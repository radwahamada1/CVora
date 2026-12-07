"""Application controller: owns storage, the pipeline, the browser bridge and
background work. UI widgets talk to it; it talks back through Qt signals, which
Qt delivers on the UI thread even when emitted from worker threads."""
from __future__ import annotations

import logging
import threading
import time

from PySide6.QtCore import QObject, Signal

from .. import bridge as bridge_mod
from ..ai.base import AIProvider
from ..core.extract import build_posting
from ..core.models import JobPosting, MasterProfile
from ..pipeline import CancelToken, Pipeline, PipelineResult
from ..storage.db import Store

log = logging.getLogger("cvora.app")

DEFAULTS = {
    "generate_on": "apply",        # apply | open | manual
    "detection_paused": False,
    "orb_visible": True,
    "orb_size": "medium",
    "orb_glow": True,
    "theme": "system",
    "orb_pos": None,
    "allow_latex_downloads": True,
    "ai_provider": "offline",
    "ai_model": "",
    "ai_consent": {},              # provider -> iso timestamp of consent
    "start_minimized": False,
    "hotkey_enabled": True,
}


class Controller(QObject):
    state_changed = Signal(str, str)            # state, detail
    resume_finished = Signal(object)            # PipelineResult
    job_captured = Signal(str, str)             # job_id, trigger
    jobs_changed = Signal()
    profile_changed = Signal()
    bridge_changed = Signal()
    settings_changed = Signal(str)
    consent_needed = Signal(object, str)        # posting, trigger
    notify = Signal(str, str)                   # title, body

    def __init__(self, store: Store | None = None):
        super().__init__()
        self.store = store or Store()
        self.state, self.detail = "idle", ""
        self.current_job_id: str | None = self.store.get_setting("current_job_id")
        self.last_resume_id: int | None = None
        self._cancel: CancelToken | None = None
        self._busy = threading.Lock()
        self.provider: AIProvider | None = None
        self.provider_error: str = ""
        self.reload_provider()
        self.bridge = bridge_mod.BridgeServer(token_getter=self.pairing_token, on_job=self._on_bridge_job,
                                              status_getter=self.status_for_extension)

    # ------------------------------------------------------------ settings
    def setting(self, key: str):
        return self.store.get_setting(key, DEFAULTS.get(key))

    def set_setting(self, key: str, value) -> None:
        self.store.set_setting(key, value)
        if key in ("ai_provider", "ai_model"):
            self.reload_provider()
        self.settings_changed.emit(key)

    def pairing_token(self) -> str:
        tok = self.store.get_setting("pairing_token")
        if not tok:
            tok = bridge_mod.new_token()
            self.store.set_setting("pairing_token", tok)
        return tok

    def regenerate_pairing_token(self) -> str:
        tok = bridge_mod.new_token()
        self.store.set_setting("pairing_token", tok)
        self.bridge_changed.emit()
        return tok

    def reload_provider(self) -> None:
        from ..ai.providers import make_provider
        self.provider, self.provider_error = make_provider(self.setting("ai_provider"), self.setting("ai_model"))

    def pipeline(self) -> Pipeline:
        return Pipeline(self.store, self.provider, allow_network_latex=bool(self.setting("allow_latex_downloads")))

    # ------------------------------------------------------------ lifecycle
    def start(self) -> None:
        self.bridge.start()
        self.bridge_changed.emit()

    def shutdown(self) -> None:
        if self._cancel:
            self._cancel.cancel()
        self.bridge.stop()

    # ------------------------------------------------------------ state
    def _set_state(self, state: str, detail: str = "") -> None:
        self.state, self.detail = state, detail
        self.state_changed.emit(state, detail)

    @property
    def busy(self) -> bool:
        return self._busy.locked()

    def status_for_extension(self) -> dict:
        if not self.store.get_setting("extension_seen"):
            from ..core.models import now_iso
            self.store.set_setting("extension_seen", now_iso())
            self.bridge_changed.emit()
        prof, _ = self.store.get_profile()
        return {"state": self.state, "detail": self.detail, "paused": bool(self.setting("detection_paused")),
                "generate_on": self.setting("generate_on"), "has_profile": prof is not None}

    def bridge_connected(self) -> bool:
        return bool(self.bridge.last_contact and time.time() - self.bridge.last_contact < 120)

    # ------------------------------------------------------------ jobs
    def _on_bridge_job(self, msg: bridge_mod.JobMessage) -> dict:
        """Runs on the bridge thread."""
        if self.setting("detection_paused") and msg.trigger != "manual":
            return {"ok": True, "action": "paused"}
        if len(msg.description.strip()) < 40:
            return {"ok": False, "action": "too_short",
                    "message": "Couldn't read the job description on this page. Try 'Scan this page'."}
        posting = build_posting(source=msg.source, url=msg.url, title=msg.title, company=msg.company,
                                location=msg.location, employment_type=msg.employment_type,
                                description=msg.description)
        return self.submit_job(posting, msg.trigger)

    def submit_job(self, posting: JobPosting, trigger: str) -> dict:
        """Thread-safe entry point for the bridge and the manual-entry dialog.

        Privacy: a job the user only viewed is never stored. It is saved to
        history only once CVora actually makes a resume for it."""
        job_id = posting.id
        mode = self.setting("generate_on")   # apply | open | manual
        if trigger == "manual":
            should_run = True                 # the user explicitly asked
        elif trigger == "apply":
            should_run = mode in ("apply", "open")
        else:                                 # "detected": a job page was opened
            should_run = mode == "open"
        if not should_run:
            if not self.busy:
                self._set_state("job_detected", posting.title or "Job detected")
            return {"ok": True, "action": "noted", "job_id": job_id}
        self.store.upsert_job(posting)
        self.current_job_id = job_id
        self.store.set_setting("current_job_id", job_id)
        self.job_captured.emit(job_id, trigger)
        self.jobs_changed.emit()
        if self.busy:
            return {"ok": True, "action": "busy", "message": "CVora is finishing another resume"}
        if trigger != "manual":
            recent = self.pipeline().recent_ready(job_id)
            if recent:
                self.last_resume_id = recent["id"]
                self._set_state("ready", "A resume for this job is ready")
                return {"ok": True, "action": "duplicate", "job_id": job_id,
                        "message": "You already have a tailored resume for this job. Open CVora to review it."}
        if self.provider is not None and self.provider.sends_data_externally and \
                not (self.setting("ai_consent") or {}).get(self.setting("ai_provider")):
            self.consent_needed.emit(posting, trigger)
            return {"ok": True, "action": "needs_consent", "message": "Open CVora to allow AI processing"}
        if trigger == "apply":
            self._set_state("apply_detected", posting.title)
        self.run_pipeline(posting)
        return {"ok": True, "action": "queued", "job_id": job_id}

    def run_pipeline(self, posting: JobPosting, force: bool = False, offline: bool = False) -> bool:
        if not self._busy.acquire(blocking=False):
            return False
        self._cancel = CancelToken()
        cancel = self._cancel
        pipe = Pipeline(self.store, None, bool(self.setting("allow_latex_downloads"))) if offline else self.pipeline()

        def work():
            try:
                res = pipe.run(posting, progress=self._set_state, cancel=cancel, force=force)
                self._finish(res)
            finally:
                self._busy.release()

        threading.Thread(target=work, name="cvora-pipeline", daemon=True).start()
        return True

    def regenerate(self, job_id: str) -> bool:
        job = self.store.get_job(job_id)
        return bool(job) and self.run_pipeline(job["posting"], force=True)

    def rebuild(self, resume_id: int, rejected: set[str], overrides: dict[str, str] | None = None) -> bool:
        if not self._busy.acquire(blocking=False):
            return False

        def work():
            try:
                res = self.pipeline().rebuild(resume_id, rejected, progress=self._set_state, overrides=overrides)
                self._finish(res)
            finally:
                self._busy.release()

        threading.Thread(target=work, name="cvora-rebuild", daemon=True).start()
        return True

    def cancel(self) -> None:
        if self._cancel:
            self._cancel.cancel()

    def _finish(self, res: PipelineResult) -> None:
        if res.resume_id:
            self.last_resume_id = res.resume_id
        self.jobs_changed.emit()
        self.resume_finished.emit(res)
        if res.status == "ready":
            self.notify.emit("Your resume is ready", f"Match score {res.score}. Click to review." if res.score is not None
                             else "Click to review.")
        elif res.status == "duplicate" and res.resume_id:
            self._set_state("ready", res.message)
        elif res.status == "failed":
            self.notify.emit("Couldn't make the resume", res.message[:200])

    # ------------------------------------------------------------ profile
    def profile(self) -> MasterProfile | None:
        return self.store.get_profile()[0]

    def save_profile(self, profile: MasterProfile) -> int:
        v = self.store.save_profile(profile)
        self.profile_changed.emit()
        return v

    def give_consent(self, provider: str) -> None:
        from ..core.models import now_iso
        consent = dict(self.setting("ai_consent") or {})
        consent[provider] = now_iso()
        self.set_setting("ai_consent", consent)

    def revoke_consent(self, provider: str) -> None:
        consent = dict(self.setting("ai_consent") or {})
        consent.pop(provider, None)
        self.set_setting("ai_consent", consent)
