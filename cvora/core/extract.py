"""Turn captured page data into a validated JobPosting.

Site-specific DOM scraping happens in the browser extension (it has the live
DOM). This module validates and cleans whatever arrives, and also parses raw
HTML (schema.org JSON-LD JobPosting, or visible text) for manual imports and
tests. All page content is treated as untrusted data."""
from __future__ import annotations

import json
import re
from html.parser import HTMLParser

from .models import JobPosting
from .text import clean_untrusted


class _TextAndLd(HTMLParser):
    BLOCK = {"p", "div", "li", "br", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "ul", "ol"}
    SKIP = {"script", "style", "noscript", "svg", "template"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.ld: list[str] = []
        self.title = ""
        self._stack: list[str] = []
        self._in_ld = False
        self._in_title = False
        self._h1 = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script" and (a.get("type") or "").lower() == "application/ld+json":
            self._in_ld = True
            self.ld.append("")
            return
        if tag in self.SKIP:
            self._stack.append(tag)
        if tag == "title":
            self._in_title = True
        if tag == "h1" and self._h1 is None:
            self._h1 = ""
        if tag in self.BLOCK:
            self.parts.append("\n")
        if tag == "li":
            self.parts.append("- ")

    def handle_endtag(self, tag):
        if tag == "script" and self._in_ld:
            self._in_ld = False
            return
        if self._stack and self._stack[-1] == tag:
            self._stack.pop()
        if tag == "title":
            self._in_title = False
        if tag == "h1" and isinstance(self._h1, str) and not self.title:
            self.title = self._h1.strip()
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._in_ld:
            self.ld[-1] += data
            return
        if self._stack:
            return
        if self._in_title and not self.title:
            pass
        if isinstance(self._h1, str) and not self.title:
            self._h1 += data
        self.parts.append(data)


def html_to_text(html: str) -> str:
    p = _TextAndLd()
    p.feed(html)
    return clean_untrusted("".join(p.parts))


def _find_jobposting(obj):
    if isinstance(obj, list):
        for o in obj:
            r = _find_jobposting(o)
            if r:
                return r
    elif isinstance(obj, dict):
        t = obj.get("@type")
        if t == "JobPosting" or (isinstance(t, list) and "JobPosting" in t):
            return obj
        if "@graph" in obj:
            return _find_jobposting(obj["@graph"])
    return None


def _ld_location(jp: dict) -> str:
    loc = jp.get("jobLocation")
    if isinstance(loc, list):
        loc = loc[0] if loc else None
    if isinstance(loc, dict):
        addr = loc.get("address") or {}
        if isinstance(addr, dict):
            bits = [addr.get("addressLocality"), addr.get("addressRegion"), addr.get("addressCountry")]
            bits = [b if isinstance(b, str) else (b or {}).get("name", "") for b in bits]
            return ", ".join(b for b in bits if b)
    if jp.get("jobLocationType") == "TELECOMMUTE":
        return "Remote"
    return ""


def parse_html(html: str, url: str = "") -> JobPosting:
    """Best effort: JSON-LD JobPosting first, then visible text."""
    p = _TextAndLd()
    p.feed(html)
    for raw in p.ld:
        try:
            jp = _find_jobposting(json.loads(raw))
        except (json.JSONDecodeError, TypeError):
            continue
        if jp and jp.get("description"):
            org = jp.get("hiringOrganization") or {}
            emp = jp.get("employmentType") or ""
            if isinstance(emp, list):
                emp = ", ".join(emp)
            return build_posting(
                source="jsonld", url=url or jp.get("url", ""),
                title=jp.get("title", ""), company=org.get("name", "") if isinstance(org, dict) else str(org),
                location=_ld_location(jp), employment_type=str(emp),
                description=html_to_text(jp["description"]))
    text = clean_untrusted("".join(p.parts))
    return build_posting(source="generic", url=url, title=p.title, description=text)


def build_posting(*, source: str = "manual", url: str = "", title: str = "", company: str = "",
                  location: str = "", employment_type: str = "", description: str) -> JobPosting:
    """Validate and clean fields captured by the extension or entered by hand."""
    def short(s: str, n: int) -> str:
        return re.sub(r"\s+", " ", clean_untrusted(s or ""))[:n].strip()

    return JobPosting(
        source=source if source in ("linkedin", "indeed", "jsonld", "generic", "manual") else "generic",
        url=(url or "").strip()[:2000],
        title=short(title, 200), company=short(company, 200), location=short(location, 200),
        employment_type=short(employment_type, 80),
        description=clean_untrusted(description),
    )
