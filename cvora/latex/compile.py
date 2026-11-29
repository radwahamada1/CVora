"""Compile LaTeX to PDF with Tectonic, safely.

* the .tex is generated only by render.py (escaped content, fixed template)
* Tectonic runs with --untrusted (no shell-escape or other insecure features)
* runs in a fresh temp directory with a timeout; only the PDF is kept
* offline first (--only-cached); falls back to an online run only if allowed
  and a package is missing from the cache"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .. import paths


class CompileError(RuntimeError):
    def __init__(self, message: str, log: str = ""):
        super().__init__(message)
        self.log = log


@dataclass
class CompileResult:
    pdf_path: Path
    log: str
    used_network: bool


def _first_error(log: str) -> str:
    m = re.search(r"^! (.+)$", log, re.M)
    if m:
        return m.group(1).strip()
    m = re.search(r"^error: (.+)$", log, re.M)
    return m.group(1).strip() if m else "LaTeX compilation failed"


def compile_tex(tex_source: str, out_pdf: Path, *, allow_network: bool = True,
                timeout: float = 90.0, cancel_check=None) -> CompileResult:
    exe = paths.tectonic_exe()
    if not exe:
        raise CompileError("The LaTeX engine (Tectonic) was not found. Reinstall CVora or set CVORA_TECTONIC.")
    cache = paths.tectonic_cache()
    env = dict(os.environ, TECTONIC_CACHE_DIR=str(cache))
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="cvora-tex-") as td:
        src = Path(td) / "resume.tex"
        src.write_text(tex_source, encoding="utf-8")
        attempts = [True, False] if allow_network else [True]
        log = ""
        for only_cached in attempts:
            if cancel_check and cancel_check():
                raise CompileError("Cancelled")
            args = [str(exe), "-X", "compile", "--untrusted", "--keep-logs", "--outdir", td]
            if only_cached:
                args.append("--only-cached")
            args.append(str(src))
            try:
                proc = subprocess.run(args, cwd=td, env=env, capture_output=True, text=True,
                                      encoding="utf-8", errors="replace", timeout=timeout,
                                      creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except subprocess.TimeoutExpired as e:
                raise CompileError(f"LaTeX compilation timed out after {timeout:.0f}s") from e
            log = (proc.stdout or "") + (proc.stderr or "")
            texlog = Path(td) / "resume.log"
            if texlog.exists():
                log += "\n" + texlog.read_text(encoding="utf-8", errors="replace")
            pdf = Path(td) / "resume.pdf"
            if proc.returncode == 0 and pdf.exists():
                shutil.copyfile(pdf, out_pdf)
                return CompileResult(out_pdf, log, used_network=not only_cached)
            # cache-only failed: a package may be missing locally, retry once online (if allowed)
        raise CompileError(_first_error(log), log)
