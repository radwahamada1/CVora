import time

import pytest

from cvora.bridge import JobMessage

pytestmark = pytest.mark.slow


@pytest.fixture
def ctl(store, profile):
    from PySide6.QtCore import QCoreApplication
    QCoreApplication.instance() or QCoreApplication([])
    from cvora.app.controller import Controller
    store.save_profile(profile)
    return Controller(store)


def wait_idle(ctl, timeout=60):
    t0 = time.time()
    while ctl.busy and time.time() - t0 < timeout:
        time.sleep(0.05)
    assert not ctl.busy


def msg(trigger, url="https://www.linkedin.com/jobs/view/42/", desc=None):
    return JobMessage(trigger=trigger, source="linkedin", url=url, title="Data Engineer", company="Fabrikam",
                      description=desc or ("Requirements\n- Python and SQL\n- Airflow and Docker\n" * 3))


def test_viewing_a_job_is_not_stored(ctl):
    r = ctl._on_bridge_job(msg("detected"))
    assert r["action"] == "noted" and ctl.store.history() == []
    assert ctl.state == "job_detected"


def test_apply_generates_and_repeat_is_duplicate(ctl):
    r = ctl._on_bridge_job(msg("apply"))
    assert r["action"] == "queued"
    wait_idle(ctl)
    assert ctl.state == "ready" and len(ctl.store.history()) == 1
    r2 = ctl._on_bridge_job(msg("apply", url="https://www.linkedin.com/jobs/collections/x/?currentJobId=42"))
    assert r2["action"] == "duplicate"           # same job id via a different URL form
    assert len(ctl.store.list_resumes()) == 1


def test_generate_on_open_and_manual_only_modes(ctl):
    ctl.set_setting("generate_on", "open")
    assert ctl._on_bridge_job(msg("detected", url="https://www.linkedin.com/jobs/view/7/"))["action"] == "queued"
    wait_idle(ctl)
    ctl.set_setting("generate_on", "manual")
    assert ctl._on_bridge_job(msg("apply", url="https://www.linkedin.com/jobs/view/8/"))["action"] == "noted"
    assert ctl._on_bridge_job(msg("manual", url="https://www.linkedin.com/jobs/view/8/"))["action"] == "queued"
    wait_idle(ctl)


def test_pause_and_short_descriptions(ctl):
    ctl.set_setting("detection_paused", True)
    assert ctl._on_bridge_job(msg("apply"))["action"] == "paused"
    assert ctl._on_bridge_job(msg("manual", desc="too short " * 5))["action"] == "queued"
    wait_idle(ctl)
    ctl.set_setting("detection_paused", False)
    assert ctl._on_bridge_job(msg("apply", desc="tiny"))["action"] == "too_short"


def test_external_ai_requires_consent(ctl, monkeypatch):
    class Ext:
        name, model, sends_data_externally = "anthropic", "m", True
    ctl.provider = Ext()
    monkeypatch.setattr(ctl, "setting", lambda k: {"ai_provider": "anthropic", "ai_consent": {},
                                                   "generate_on": "apply", "detection_paused": False}.get(k))
    seen = []
    ctl.consent_needed.connect(lambda p, t: seen.append(t))
    r = ctl._on_bridge_job(msg("apply"))
    assert r["action"] == "needs_consent" and seen == ["apply"] and not ctl.busy
