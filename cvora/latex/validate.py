"""Inspect a generated PDF: page count, extractable text, and that the content
we put in actually came out (name, section headings, every bullet)."""
from __future__ import annotations

import re
from pathlib import Path

from pydantic import BaseModel

from ..core.models import ResumeDocument


class ValidationReport(BaseModel):
    ok: bool
    pages: int
    chars: int
    issues: list[str] = []
    warnings: list[str] = []


def _squash(t: str) -> str:
    t = t.replace("­", "").replace("-\n", "").replace("ﬁ", "fi").replace("ﬂ", "fl")
    return re.sub(r"[\W_]+", "", t.lower())   # letters and digits of any script


def missing_glyphs(compile_log: str) -> list[str]:
    """Characters the font could not print (TeX drops them silently)."""
    return sorted(set(re.findall(r"Missing character: There is no (.)", compile_log or "")))


def pdf_text(pdf: Path) -> tuple[int, str]:
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(str(pdf))
    try:
        texts = []
        for i in range(len(doc)):
            tp = doc[i].get_textpage()
            texts.append(tp.get_text_range())
            tp.close()
        return len(doc), "\n".join(texts)
    finally:
        doc.close()


def validate(pdf: Path, doc: ResumeDocument, max_pages: int = 2, compile_log: str = "") -> ValidationReport:
    issues, warnings = [], []
    lost = missing_glyphs(compile_log)
    if lost:
        sample = "".join(lost[:12])
        issues.append(f"{len(lost)} character(s) can't be printed with the resume font ({sample}). Text in Arabic and "
                      "other non-Latin scripts isn't supported in resume PDFs yet; write those entries in English.")
    if not pdf.exists() or pdf.stat().st_size < 1000:
        return ValidationReport(ok=False, pages=0, chars=0, issues=["PDF file is missing or empty"])
    try:
        pages, text = pdf_text(pdf)
    except Exception as e:  # corrupt PDF
        return ValidationReport(ok=False, pages=0, chars=0, issues=[f"PDF could not be read: {e}"])
    sq = _squash(text)
    if len(text.strip()) < 100:
        issues.append("PDF has almost no selectable text")
    if pages > max_pages:
        warnings.append(f"resume is {pages} pages; most recruiters expect {max_pages} or fewer")
    if _squash(doc.personal.full_name) not in sq:
        issues.append("your name is not readable in the PDF")
    for heading, present in (("Summary", bool(doc.summary)), ("Skills", bool(doc.skills)),
                             ("Experience", bool(doc.experience)), ("Projects", bool(doc.projects)),
                             ("Education", bool(doc.education))):
        if present and _squash(heading) not in sq:
            issues.append(f"section heading '{heading}' is missing from the PDF text")
    missing = 0
    for entry in doc.experience + doc.projects:
        for b in entry.bullets:
            probe = _squash(b.text)[:40]
            if probe and probe not in sq:
                missing += 1
    if missing:
        issues.append(f"{missing} bullet(s) did not come out in the PDF text")
    # TeX leftovers: '??' (broken refs) or \command{ that the user's own text does not contain
    source = doc.model_dump_json()
    leaked = {m for m in re.findall(r"\\[a-zA-Z]+\{", text) if m not in source.replace("\\\\", "\\")}
    if leaked or ("??" in text and "??" not in source):
        issues.append("unresolved LaTeX markup visible in the PDF")
    return ValidationReport(ok=not issues, pages=pages, chars=len(text), issues=issues, warnings=warnings)
