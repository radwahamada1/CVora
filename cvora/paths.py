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
    env = os.environ.get("CVORA_TECTONIC_CACHE")
    if env:
        return Path(env)
    bundled = app_dir() / "tectonic-cache"
    if bundled.is_dir():
        return bundled
    dev = app_dir() / ".cache" / "tectonic"
    if dev.is_dir():
        return dev
    p = data_root() / "tectonic-cache"
    p.mkdir(parents=True, exist_ok=True)
    return p
