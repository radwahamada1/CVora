"""Filesystem locations. Everything user-specific lives under one data root.

Override with the CVORA_HOME environment variable (used by tests).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def data_root() -> Path:
    env = os.environ.get("CVORA_HOME")
    if env:
        root = Path(env)
    else:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        root = Path(base) / "CVora"
    root.mkdir(parents=True, exist_ok=True)
    return root


def resumes_dir() -> Path:
    p = data_root() / "resumes"
    p.mkdir(parents=True, exist_ok=True)
    return p


def logs_dir() -> Path:
    p = data_root() / "logs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def db_path() -> Path:
    return data_root() / "cvora.db"


def app_dir() -> Path:
    """Directory holding bundled resources (PyInstaller) or the repo root (dev)."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


def tectonic_exe() -> Path | None:
    env = os.environ.get("CVORA_TECTONIC")
    candidates = [Path(env)] if env else []
    candidates += [app_dir() / "tools" / "tectonic" / "tectonic.exe",
                   app_dir() / "tectonic" / "tectonic.exe"]
    for c in candidates:
        if c.is_file():
            return c
    return None


def tectonic_cache() -> Path:
    """LaTeX package cache. Dev: the repo's .cache/tectonic. Installed: a
    writable copy in the data folder, seeded once from the bundled cache."""
    env = os.environ.get("CVORA_TECTONIC_CACHE")
    if env:
        return Path(env)
    dev = app_dir() / ".cache" / "tectonic"
    if not getattr(sys, "frozen", False) and dev.is_dir():
        return dev
    target = data_root() / "tectonic-cache"
    bundled = app_dir() / "tectonic-cache"
    marker = target / ".seeded"
    if bundled.is_dir() and not marker.exists():
        import shutil
        shutil.copytree(bundled, target, dirs_exist_ok=True)
        marker.write_text("1", encoding="utf-8")
    target.mkdir(parents=True, exist_ok=True)
    return target


def extension_dir() -> Path:
    """Unpacked browser extension: next to CVora.exe when installed, repo folder in dev."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent / "extension"
    return app_dir() / "extension"
