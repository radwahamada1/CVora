"""The whole product, end to end: the real CVora desktop app (separate process)
and the real extension in Edge. Open a job page -> trusted Apply click ->
extension -> bridge -> analysis -> tailoring -> LaTeX -> PDF -> validation."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from test_extension_e2e import EDGE, ROOT, open_page, port_busy, start_env, trusted_click

pytestmark = [pytest.mark.browser, pytest.mark.slow, pytest.mark.skipif(not EDGE.exists(), reason="Edge not installed")]


def test_open_job_click_apply_get_validated_pdf(tmp_path):
    if port_busy():
        pytest.skip("port 47821 is in use (CVora is running); quit CVora to run this test")
    home = tmp_path / "home"
    env = dict(os.environ, CVORA_HOME=str(home), CVORA_TECTONIC_CACHE=str(ROOT / ".cache" / "tectonic"))
    os.environ["CVORA_HOME"] = str(home)
    from cvora.core.models import MasterProfile
    from cvora.storage.db import Store
    store = Store(home / "cvora.db")
    store.save_profile(MasterProfile.model_validate(json.loads((ROOT / "tests/fixtures/profile.json").read_text(encoding="utf-8"))))
    store.set_setting("orb_visible", False)
    store.set_setting("pairing_token", "full-e2e-token-0001")
    exe = os.environ.get("CVORA_EXE")   # set to an installed CVora.exe to test the shipped build
    cmd = [exe, "--background"] if exe else [sys.executable, "-m", "cvora", "--background"]
    app = subprocess.Popen(cmd, cwd=ROOT, env=env)
    try:
        time.sleep(4)
        assert app.poll() is None, "desktop app exited"
        g = start_env(token="full-e2e-token-0001", with_bridge=False)
        next(g)
        try:
            c = open_page("https://www.linkedin.com/jobs/view/senior-data-engineer-at-fabrikam-3901234567/")
            time.sleep(2.5)
            assert store.history() == [], "a merely viewed job must not be stored"
            trusted_click(c, ".jobs-apply-button")
            row = None
            for _ in range(120):
                time.sleep(0.5)
                rs = store.list_resumes()
                if rs and rs[0]["status"] in ("ready", "failed"):
                    row = rs[0]
                    break
            assert row and row["status"] == "ready", row and row.get("error")
            from cvora.latex.validate import pdf_text
            pages, text = pdf_text(Path(row["pdf_path"]))
            assert pages == 1 and "Maya Haddad" in text and "Kubernetes" in text
            hist = store.history()
            assert len(hist) == 1 and hist[0]["title"] == "Senior Data Engineer" and hist[0]["company"] == "Fabrikam"
            c.close()
        finally:
            for _ in g:
                pass
    finally:
        app.terminate()
        try:
            app.wait(10)
        except subprocess.TimeoutExpired:
            app.kill()
