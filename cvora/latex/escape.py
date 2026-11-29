"""LaTeX escaping. All user/AI text passes through tex() before it is placed in
the template, so content can never become LaTeX commands."""
from __future__ import annotations

import re
import unicodedata
from urllib.parse import quote

_MAP = {
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$", "&": r"\&", "#": r"\#",
    "%": r"\%", "_": r"\_", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
    "<": r"\textless{}", ">": r"\textgreater{}", "|": r"\textbar{}",
}
_RE = re.compile("|".join(re.escape(k) for k in _MAP))
_BAD = re.compile(r"[\x00-\x08\x0b-\x1f\x7f​-‏‪-‮⁠-⁤﻿]")


def tex(text: str) -> str:
    t = unicodedata.normalize("NFC", text or "")
    t = _BAD.sub("", t).replace("\r", "").replace("\n", " ")
    t = _RE.sub(lambda m: _MAP[m.group(0)], t)
    # stop TeX ligature/dash tricks from changing meaning: "--" stays two hyphens
    t = t.replace("--", "-{}-")
    return t.strip()


def tex_url(url: str) -> str:
    """URL for \\href: only http(s)/mailto, percent-encode everything TeX-active."""
    u = (url or "").strip()
    if not re.match(r"^(https?://|mailto:)", u, re.I):
        return ""
    q = quote(u, safe=":/?=&.,-@+!*'()[];")  # '{', '}', '\\', '~', '^', ' ' get percent-encoded
    # hyperref accepts \% \# \& inside \href and turns them back into plain characters
    return q.replace("%", r"\%").replace("#", r"\#").replace("&", r"\&")
