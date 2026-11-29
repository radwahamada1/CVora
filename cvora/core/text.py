"""Text helpers: normalisation, tokenising, and hygiene for untrusted input."""
from __future__ import annotations

import html
import re
import unicodedata

_ZERO_WIDTH = re.compile(r"[​-‏‪-‮⁠-⁤﻿]")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_WS = re.compile(r"[ \t\r\f\v]+")

STOPWORDS = frozenset("""
a an the and or of to in on for with by at from as is are be been being this that these those
our your their we you they it its will would can could should must may might have has had do
does did not no nor but if then than so such into over under about across per via etc using use
work working experience years year strong good great excellent ability able knowledge understanding
skills skill team teams role including include includes plus preferred required requirements
""".split())


def clean_untrusted(text: str, max_len: int = 40000) -> str:
    """Normalise text that came from a web page. Removes invisible/control
    characters often used to hide instructions, collapses whitespace, caps size."""
    text = html.unescape(text or "")
    text = unicodedata.normalize("NFKC", text)
    text = _ZERO_WIDTH.sub("", text)
    text = _CONTROL.sub(" ", text)
    lines = [_WS.sub(" ", ln).strip() for ln in text.replace("\r\n", "\n").split("\n")]
    out, blank = [], False
    for ln in lines:
        if not ln:
            if not blank and out:
                out.append("")
            blank = True
            continue
        out.append(ln)
        blank = False
    return "\n".join(out).strip()[:max_len]


def norm(text: str) -> str:
    """Lowercase, unify punctuation, collapse spaces - for matching only."""
    t = unicodedata.normalize("NFKC", text or "").lower()
    t = t.replace("’", "'").replace("–", "-").replace("—", "-")
    t = re.sub(r"[^\w+#./%$'-]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def tokens(text: str) -> list[str]:
    return [w.strip(".-'") for w in norm(text).split() if w.strip(".-'")]


def content_words(text: str) -> set[str]:
    return {w for w in tokens(text) if w not in STOPWORDS and len(w) > 2}


_NUM = re.compile(r"(?<![\w.])[$€£]?\d[\d,]*(?:\.\d+)?\s?(?:%|k|m|bn|x|\+)?(?![\w])", re.I)


def numbers(text: str) -> set[str]:
    """Numeric claims in text, canonicalised (commas removed, lowercase)."""
    out = set()
    for m in _NUM.finditer(text or ""):
        v = m.group(0).replace(",", "").replace(" ", "").lower()
        out.add(v)
    return out


def number_core(n: str) -> str:
    return re.sub(r"[^\d.]", "", n)


def contains_phrase(haystack_norm: str, phrase: str) -> bool:
    """Whole-word phrase containment on normalised text."""
    p = norm(phrase)
    if not p:
        return False
    return re.search(r"(?<![\w+#])" + re.escape(p) + r"(?![\w+#])", haystack_norm) is not None
