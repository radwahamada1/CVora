"""Regenerate the README screenshots in docs/screenshots.

Runs offscreen against a throwaway data folder filled with the fictional sample
profile from tests/fixtures, so no real user data ever appears in a screenshot.

    .venvScriptspython docs/screenshots/make_screenshots.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "screenshots"
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def run(mode: str, seed: bool) -> None:
    """One pass in a fresh data folder. seed=False shows a brand-new install."""
    os.environ["CVORA_HOME"] = tempfile.mkdtemp(prefix=f"cvora-shots-{mode}-")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv)
    from cvora.app import theme
    from cvora.app.controller import Controller
    from cvora.core.extract import parse_html
    from cvora.core.models import MasterProfile
    from cvora.pipeline import Pipeline

    theme.load_fonts()
    ctl = Controller()
    theme.apply(app, mode)
    if seed:
        prof = json.loads((ROOT / "tests/fixtures/profile.json").read_text(encoding="utf-8"))
        ctl.save_profile(MasterProfile.model_validate(prof))
        html = (ROOT / "tests/fixtures/linkedin_job.html").read_text(encoding="utf-8")
        post = parse_html(html, url="https://www.linkedin.com/jobs/view/3901234567/")
        post = post.model_copy(update={"company": "Fabrikam", "location": "Toronto, ON", "source": "linkedin"})
        ctl.current_job_id = Pipeline(ctl.store, None).run(post).job_id

    from cvora.app.dashboard import Dashboard
    d = Dashboard(ctl)
    d.resize(1240, 820)
    d.show()

    def save(widget, name):
        app.processEvents()
        widget.grab().save(str(OUT / f"{name}-{mode}.png"))

    if seed:
        save(d, "home")
        d.go("resumes"); save(d, "resumes")
        d.open_job(ctl.current_job_id, tab="preview"); save(d, "workspace-preview")
        d.open_job(ctl.current_job_id, tab="editor"); save(d, "workspace-changes")
        d.open_job(ctl.current_job_id, tab="analysis"); save(d, "workspace-match")
        d.go("profile"); save(d, "profile")
        d.go("settings"); save(d, "settings")
    else:
        save(d, "home-new")
        from cvora.app.onboarding import CheckDialog, SetupWizard
        w = SetupWizard(ctl, d); w.show()
        for i in range(3):
            w.go(i); save(w, f"setup-{i + 1}")
        w.close()
        c = CheckDialog(ctl, d); c.show()
        t0 = time.time()
        while time.time() - t0 < 8:          # let the threaded PDF-engine test finish
            app.processEvents(); time.sleep(0.05)
        save(c, "check")
    d.close()


def orb_strip() -> None:
    """All orb states side by side, on dark and light desktops."""
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance()
    from cvora.app import theme
    from cvora.app.orb import ONE_SHOT, Orb, STATE_TEXT
    family = theme.load_fonts()
    states = [("idle", None), ("job_detected", None), ("apply_detected", None), ("analyzing", None),
              ("compiling", 0.6), ("ready", None), ("error", None)]
    orb = Orb("large")
    cell_w, cell_h = 150, 130
    for bg_name, bg, fg in (("dark", "#11131A", "#C9CCD6"), ("light", "#F3F4F8", "#3A3F4B")):
        strip = QPixmap(cell_w * len(states), cell_h)
        strip.fill(QColor(bg))
        p = QPainter(strip)
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(QFont(family, 9))
        for i, (st, prog) in enumerate(states):
            orb.set_state(st, progress=prog)
            if st in ONE_SHOT:
                orb._t0 -= 10                # show the settled look, not the pulse
            app.processEvents()
            pix = QPixmap(orb.size()); pix.fill(Qt.transparent)
            orb.render(pix)
            x = i * cell_w + (cell_w - pix.width()) // 2
            p.drawPixmap(x, 12, pix)
            p.setPen(QColor(fg))
            p.drawText(i * cell_w, 96, cell_w, 30, Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, STATE_TEXT[st])
        p.end()
        strip.save(str(OUT / f"orb-states-{bg_name}.png"))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for mode in ("light", "dark"):
        run(mode, seed=False)
        run(mode, seed=True)
    orb_strip()
    print("screenshots written to", OUT)
