import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
FIX = ROOT / "tests" / "fixtures"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("CVORA_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("CVORA_TECTONIC_CACHE", str(ROOT / ".cache" / "tectonic"))
    return tmp_path / "home"


@pytest.fixture
def profile():
    from cvora.core.models import MasterProfile
    return MasterProfile.model_validate(json.loads((FIX / "profile.json").read_text(encoding="utf-8")))


@pytest.fixture
def linkedin_posting():
    from cvora.core.extract import parse_html
    p = parse_html((FIX / "linkedin_job.html").read_text(encoding="utf-8"),
                   url="https://www.linkedin.com/jobs/view/senior-data-engineer-at-fabrikam-3901234567/?trk=abc")
    return p.model_copy(update={"source": "linkedin", "company": "Fabrikam", "location": "Toronto, ON (Hybrid)"})


@pytest.fixture
def store(isolated_home):
    from cvora.storage.db import Store
    return Store()


@pytest.fixture(scope="session")
def qapp():
    """One QApplication for the whole session (a QCoreApplication would crash widget tests)."""
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from cvora.app import theme
    theme.apply(app)
    return app
