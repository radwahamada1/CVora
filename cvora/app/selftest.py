"""`CVora.exe --selftest`: checks that every bundled part works in this
installation and prints a JSON report. `--wipe-data` removes all user data and
saved API keys (used by the uninstaller when the user asks)."""
from __future__ import annotations

import json
import sys
import tempfile
import time
import traceback
from pathlib import Path


def _check(results, name, fn):
    t0 = time.time()
    try:
        detail = fn()
        results.append({"check": name, "ok": True, "detail": detail, "ms": int((time.time() - t0) * 1000)})
    except Exception as e:
        results.append({"check": name, "ok": False, "detail": f"{e.__class__.__name__}: {e}",
                        "trace": traceback.format_exc(limit=3)})


def run() -> int:
    from .. import __version__, paths
    results: list[dict] = []

    def keyring_roundtrip():
        from .. import secrets_store
        secrets_store.set_api_key("selftest", "selftest-value-123456789")
        ok = secrets_store.get_api_key("selftest") == "selftest-value-123456789"
        secrets_store.delete_api_key("selftest")
        if not ok:
            raise RuntimeError("value did not round-trip")
        import keyring
        return type(keyring.get_keyring()).__name__

    def latex_offline():
        from ..core.models import Personal, ResumeBullet, ResumeDocument, ResumeEntry
        from ..latex.compile import compile_tex
        from ..latex.render import render
        from ..latex.validate import validate
        doc = ResumeDocument(personal=Personal(full_name="Self Test", email="self@example.com"), summary="Checks 100% & $5.",
                             experience=[ResumeEntry(id="e", heading="Engineer", subheading="Acme", dates="2020",
                                                     bullets=[ResumeBullet(id="b", text="Built things with Python.")])])
        out = Path(tempfile.mkdtemp(prefix="cvora-selftest-")) / "t.pdf"
        res = compile_tex(render(doc), out, allow_network=False)   # cache only: a broken cache must fail here
        rep = validate(out, doc, compile_log=res.log)
        if not rep.ok:
            raise RuntimeError("; ".join(rep.issues))
        return f"{rep.pages} page, cache {paths.tectonic_cache()}"

    def pdf_render():
        import pypdfium2
        return f"pdfium {pypdfium2.PDFIUM_INFO}" if hasattr(pypdfium2, "PDFIUM_INFO") else "pdfium ok"

    def qt_and_font():
        import os
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        from . import theme
        fam = theme.load_fonts()
        if fam != "Inter":
            raise RuntimeError(f"font fell back to {fam}")
        icon = theme.app_icon()
        if icon.isNull():
            raise RuntimeError("app icon missing")
        return f"font {fam}"

    def bridge_allowlist():
        from ..bridge import extension_ids
        ids = extension_ids()
        if not ids:
            raise RuntimeError("extension id missing: the browser extension would be refused")
        return ", ".join(sorted(ids))

    def extension_files():
        d = paths.extension_dir()
        need = ["manifest.json", "background.js", "content/detector.js", "popup/popup.html", "icons/icon-128.png"]
        missing = [n for n in need if not (d / n).exists()]
        if missing:
            raise RuntimeError(f"missing in {d}: {missing}")
        return str(d)

    def ai_sdk():
        import anthropic
        return f"anthropic {anthropic.__version__}"

    def storage():
        from ..storage.db import Store
        s = Store(Path(tempfile.mkdtemp(prefix="cvora-db-")) / "t.db")
        s.set_setting("k", {"v": 1})
        assert s.get_setting("k") == {"v": 1}
        return "sqlite ok"

    for name, fn in (("storage", storage), ("credential store", keyring_roundtrip), ("latex offline", latex_offline),
                     ("pdf engine", pdf_render), ("ui and font", qt_and_font), ("bridge allowlist", bridge_allowlist),
                     ("extension files", extension_files), ("ai sdk", ai_sdk)):
        _check(results, name, fn)
    ok = all(r["ok"] for r in results)
    report = {"app": "CVora", "version": __version__, "frozen": bool(getattr(sys, "frozen", False)), "ok": ok,
              "results": results}
    text = json.dumps(report, indent=2)
    out = paths.logs_dir() / "selftest.json"
    out.write_text(text, encoding="utf-8")
    try:
        print(text)
    except Exception:
        pass  # windowed exe has no console; the report is in the logs folder
    return 0 if ok else 1


def wipe() -> int:
    from .. import paths, secrets_store
    from ..ai.providers import PROVIDERS
    from ..storage.db import Store
    try:
        Store().delete_everything()
    except Exception:
        pass
    for prov in PROVIDERS:
        secrets_store.delete_api_key(prov)
    import shutil
    shutil.rmtree(paths.data_root(), ignore_errors=True)
    return 0
