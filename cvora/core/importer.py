"""Import an existing resume (PDF, DOCX, TXT) into a draft Master Profile.

The result is a draft for the user to review; it is never saved automatically.
Two parsers:
  * heuristic (offline): section headings, date ranges, bullets, contact regexes
  * AI (optional, with consent): structured extraction, then grounded - any
    entry whose text is not found in the source file is dropped"""
from __future__ import annotations

import re
import uuid
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from .models import MasterProfile
from .text import clean_untrusted, norm

MAX_BYTES = 10 * 1024 * 1024

SECTION_HEADS = {
    "summary": r"(professional\s+)?(summary|profile|about( me)?|objective|overview)",
    "experience": r"(work\s+|professional\s+|relevant\s+)?(experience|employment( history)?|work history|career history)",
    "education": r"education|academic background|qualifications",
    "skills": r"(technical\s+|core\s+|key\s+)?(skills|competencies|technologies|tech stack|tools)",
    "projects": r"(personal\s+|selected\s+|key\s+)?projects",
    "certifications": r"certifications?|licen[cs]es( and certifications)?|courses",
    "achievements": r"achievements|awards|honou?rs|accomplishments",
    "languages": r"languages",
}
MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"  # non-capturing: keeps group numbers stable
DATE = rf"(?:{MONTH}\s+\d{{4}}|\d{{1,2}}/\d{{4}}|\d{{4}}-\d{{2}}|\d{{4}})"
RANGE = re.compile(rf"({DATE})\s*(?:-|–|—|to)\s*({DATE}|present|current|now)", re.I)
SINGLE_DATE = re.compile(rf"\b({DATE})\b", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(\+?\d[\d\s().-]{7,}\d)")
URL = re.compile(r"(https?://\S+|(?:www\.)?(?:linkedin\.com|github\.com|gitlab\.com)/\S+)", re.I)
BULLET = re.compile(r"^\s*[•●▪‣⁃◦\-\*–·]\s*")
MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}


class ImportError_(RuntimeError):
    pass


def read_text(path: Path) -> str:
    path = Path(path)
    if path.stat().st_size > MAX_BYTES:
        raise ImportError_("That file is larger than 10 MB.")
    ext = path.suffix.lower()
    if ext == ".pdf":
        import pypdfium2 as pdfium
        try:
            doc = pdfium.PdfDocument(str(path))
        except Exception as e:
            raise ImportError_("That PDF couldn't be opened. It may be damaged or password-protected.") from e
        try:
            pages = []
            for i in range(min(len(doc), 10)):
                tp = doc[i].get_textpage()
                pages.append(tp.get_text_range())
                tp.close()
        finally:
            doc.close()
        text = "\n".join(pages)
        if len(text.strip()) < 50:
            raise ImportError_("This PDF has no selectable text (it may be a scanned image). Try a DOCX or TXT version.")
    elif ext == ".docx":
        try:
            with zipfile.ZipFile(path) as z:
                info = z.getinfo("word/document.xml")
                if info.file_size > 20 * MAX_BYTES:
                    raise ImportError_("That DOCX is too large.")
                xml = z.read("word/document.xml")
        except (zipfile.BadZipFile, KeyError) as e:
            raise ImportError_("That isn't a valid Word document.") from e
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        root = ElementTree.fromstring(xml)  # stdlib parser: no external entity resolution
        lines = []
        for p in root.iter(f"{{{ns['w']}}}p"):
            is_list = p.find(".//w:numPr", ns) is not None
            t = "".join(x.text or "" for x in p.iter(f"{{{ns['w']}}}t"))
            if t.strip():
                lines.append(("- " if is_list else "") + t)
        text = "\n".join(lines)
    elif ext in (".txt", ".md"):
        text = path.read_text(encoding="utf-8", errors="replace")
    else:
        raise ImportError_("Use a PDF, DOCX or TXT file.")
    return clean_untrusted(text, max_len=60000)


def _nid(prefix: str) -> str:
    return f"{prefix}{uuid.uuid4().hex[:6]}"


def _to_ym(s: str | None) -> str | None:
    if not s:
        return None
    s = s.strip().lower().rstrip(".")
    if s in ("present", "current", "now"):
        return None
    m = re.match(rf"(?P<mon>{MONTH})\s+(?P<year>\d{{4}})", s)
    if m:
        mon = MONTHS.get(m.group("mon")[:3])
        return f"{m.group('year')}-{mon:02d}" if mon else m.group("year")
    m = re.match(r"(\d{1,2})/(\d{4})", s)
    if m and 1 <= int(m.group(1)) <= 12:
        return f"{m.group(2)}-{int(m.group(1)):02d}"
    m = re.match(r"(\d{4})-(\d{2})", s)
    if m:
        return s[:7]
    m = re.match(r"(\d{4})", s)
    return m.group(1) if m else None


def _sections(lines: list[str]) -> tuple[list[str], dict[str, list[str]]]:
    header, secs, cur = [], {}, None
    for ln in lines:
        bare = ln.strip().rstrip(":").strip()
        key = None
        if 2 < len(bare) < 45 and not BULLET.match(ln):
            for k, pat in SECTION_HEADS.items():
                if re.fullmatch(pat, bare, re.I):
                    key = k
                    break
        if key:
            cur = key
            secs.setdefault(cur, [])
            continue
        (secs[cur] if cur else header).append(ln)
    return header, secs


def _split_head(line: str) -> tuple[str, str, str]:
    """'Data Engineer | Northwind | Toronto' -> (a, b, c)."""
    parts = [p.strip() for p in re.split(r"\s+[|–—·•@]\s+|\s+-\s+|,\s+(?=[A-Z])|\s+at\s+", line) if p.strip()]
    return (parts + ["", "", ""])[0], (parts + ["", "", ""])[1], ", ".join(parts[2:])


def _entries(lines: list[str]) -> list[dict]:
    """Group lines into entries: a new entry starts at a non-bullet line near a date range."""
    entries: list[dict] = []
    cur = None
    pending_heads: list[str] = []
    for ln in lines:
        if not ln.strip():
            continue
        is_bullet = bool(BULLET.match(ln))
        rng = RANGE.search(ln)
        if rng and not is_bullet:
            head = RANGE.sub("", ln).strip(" |,–-")
            heads = [h for h in pending_heads + ([head] if head else []) if h]
            cur = {"heads": heads, "start": _to_ym(rng.group(1)), "end": _to_ym(rng.group(2)), "bullets": []}
            entries.append(cur)
            pending_heads = []
        elif is_bullet:
            if cur is None:
                cur = {"heads": pending_heads, "start": None, "end": None, "bullets": []}
                entries.append(cur)
                pending_heads = []
            cur["bullets"].append(BULLET.sub("", ln).strip())
        else:
            if cur is not None and cur["bullets"] and len(ln) > 60 and ln[:1].islower():
                cur["bullets"][-1] += " " + ln.strip()   # wrapped bullet line
            elif cur is not None and not cur["bullets"] and len(cur["heads"]) < 3:
                cur["heads"].append(ln.strip())
            else:
                pending_heads.append(ln.strip())
                if len(pending_heads) > 3:
                    pending_heads = pending_heads[-3:]
    return entries


def parse_heuristic(text: str) -> MasterProfile:
    lines = [ln for ln in text.split("\n")]
    header, secs = _sections(lines)
    head_text = "\n".join(header)
    name = next((h.strip() for h in header if h.strip() and not EMAIL.search(h) and not PHONE.search(h)
                 and len(h.split()) <= 6), "Your Name")
    email = (EMAIL.search(head_text) or EMAIL.search(text))
    phone = PHONE.search(head_text)
    links = []
    for u in URL.findall(head_text):
        u = u.rstrip(".,;|)")
        label = "LinkedIn" if "linkedin" in u.lower() else "GitHub" if "github" in u.lower() else "Website"
        links.append({"label": label, "url": u})
    headline, location = "", ""
    for h in header[1:4]:
        h = h.strip()
        if not h or EMAIL.search(h) or URL.search(h):
            continue
        bits = [b.strip() for b in re.split(r"\s*[|•·]\s*", h) if b.strip()]
        for b in bits:
            if PHONE.fullmatch(b) or EMAIL.search(b) or URL.search(b):
                continue
            if not location and re.search(r",\s*[A-Z]{2}\b|,\s*[A-Z][a-z]+$", b):
                location = b
            elif not headline and len(b) < 80:
                headline = b
    data = {"personal": {"full_name": name[:120], "headline": headline[:160], "email": email.group(0) if email else "",
                         "phone": phone.group(1).strip() if phone else "", "location": location[:120],
                         "links": links[:5]},
            "summary": " ".join(x.strip() for x in secs.get("summary", []) if x.strip())[:1200],
            "skills": [], "experience": [], "projects": [], "education": [], "certifications": [],
            "achievements": [], "languages": []}
    seen = set()
    for ln in secs.get("skills", []):
        ln = BULLET.sub("", ln).strip()
        if not ln:
            continue
        cat, sep, names = ln.partition(":")
        if not sep:
            cat, names = "Skills", cat
        for n in re.split(r"[,;•|]", names):
            n = n.strip(" .")
            if n and len(n) <= 60 and n.lower() not in seen:
                seen.add(n.lower())
                data["skills"].append({"id": _nid("sk"), "name": n, "category": cat.strip()[:60]})
    for e in _entries(secs.get("experience", [])):
        heads = e["heads"]
        title, company, loc = _split_head(heads[0]) if heads else ("", "", "")
        if len(heads) > 1 and not company:
            company, _, loc2 = _split_head(heads[1])
            loc = loc or loc2
        eid = _nid("e")
        data["experience"].append({"id": eid, "title": (title or "Role")[:140], "company": (company or "Company")[:140],
                                   "location": loc[:120], "start": e["start"], "end": e["end"], "skills": [],
                                   "bullets": [{"id": f"{eid}b{i}", "text": b[:600]} for i, b in enumerate(e["bullets"]) if b]})
    for e in _entries(secs.get("projects", [])):
        heads = e["heads"]
        name_, role, techs = _split_head(heads[0]) if heads else ("Project", "", "")
        pid = _nid("p")
        data["projects"].append({"id": pid, "name": (name_ or "Project")[:140], "role": role[:120], "url": "",
                                 "start": e["start"], "end": e["end"], "technologies": [],
                                 "bullets": [{"id": f"{pid}b{i}", "text": b[:600]} for i, b in enumerate(e["bullets"]) if b]})
    for e in _entries(secs.get("education", [])):
        heads = e["heads"]
        inst, deg, field = _split_head(heads[0]) if heads else ("", "", "")
        if len(heads) > 1:
            d2, f2, _ = _split_head(heads[1])
            deg, field = deg or d2, field or f2
        data["education"].append({"id": _nid("ed"), "institution": (inst or "Institution")[:160], "degree": deg[:160],
                                  "field": field[:160], "location": "", "start": e["start"], "end": e["end"],
                                  "details": [{"id": _nid("edb"), "text": b[:600]} for b in e["bullets"] if b]})
    for ln in secs.get("certifications", []):
        ln = BULLET.sub("", ln).strip()
        if ln:
            d = SINGLE_DATE.search(ln)
            name_c = SINGLE_DATE.sub("", ln).strip(" ,()-–—|")
            parts = [p.strip() for p in re.split(r"\s+[—–|-]\s+", name_c) if p.strip()]
            data["certifications"].append({"id": _nid("c"), "name": (parts[0] if parts else ln)[:160],
                                           "issuer": parts[1][:120] if len(parts) > 1 else "",
                                           "date": _to_ym(d.group(1)) if d else None})
    for ln in secs.get("achievements", []):
        ln = BULLET.sub("", ln).strip()
        if ln:
            data["achievements"].append({"id": _nid("a"), "text": ln[:400]})
    for ln in secs.get("languages", []):
        for part in re.split(r"[,;•]", BULLET.sub("", ln)):
            part = part.strip()
            if part:
                m = re.match(r"(.+?)\s*\((.+)\)$", part) or re.match(r"(.+?)\s*[-:–]\s*(.+)$", part)
                nm, lvl = (m.group(1), m.group(2)) if m else (part, "")
                data["languages"].append({"id": _nid("l"), "name": nm.strip()[:60], "level": lvl.strip()[:60]})
    return MasterProfile.model_validate(data)


def ground_profile(profile: MasterProfile, source_text: str) -> tuple[MasterProfile, list[str]]:
    """Drop AI-extracted items that don't appear in the source file."""
    src = norm(source_text)
    src_words = set(re.findall(r"[\w+#]+", src))

    def found(t: str, strict: float = 0.8) -> bool:
        w = [x for x in re.findall(r"[\w+#]+", norm(t)) if len(x) > 2]
        return not w or sum(1 for x in w if x in src_words) / len(w) >= strict

    d = profile.model_dump()
    dropped = []
    d["skills"] = [s for s in d["skills"] if found(s["name"], 1.0) or dropped.append(f"skill {s['name']}")]
    for key in ("experience", "projects"):
        for e in d[key]:
            keep = [b for b in e["bullets"] if found(b["text"])]
            dropped += [f"point '{b['text'][:40]}'" for b in e["bullets"] if b not in keep]
            e["bullets"] = keep
    d["experience"] = [e for e in d["experience"] if found(e["company"], 0.6) or dropped.append(f"role at {e['company']}")]
    d["certifications"] = [c for c in d["certifications"] if found(c["name"], 0.7) or dropped.append(f"certification {c['name']}")]
    d["achievements"] = [a for a in d["achievements"] if found(a["text"]) or dropped.append("an achievement")]
    if d["personal"]["email"] and norm(d["personal"]["email"]) not in src:
        d["personal"]["email"] = ""
    return MasterProfile.model_validate(d), dropped
