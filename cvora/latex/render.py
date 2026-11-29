"""Render a ResumeDocument into LaTeX using a fixed, ATS-conscious template:
single column, real text (no images), standard section names, no tables, one
font family, logical reading order."""
from __future__ import annotations

import re

from ..core.models import ResumeDocument, ResumeEntry
from .escape import tex, tex_url

PREAMBLE = r"""\documentclass[10pt,letterpaper]{article}
\usepackage[margin=0.6in,top=0.5in,bottom=0.5in]{geometry}
\usepackage{fontspec}
\setmainfont{texgyreheros}[Extension=.otf,Ligatures=TeXOff,UprightFont=*-regular,BoldFont=*-bold,ItalicFont=*-italic,BoldItalicFont=*-bolditalic]
\usepackage{enumitem}
\usepackage{titlesec}
\usepackage{xcolor}
\usepackage[hidelinks,pdfusetitle]{hyperref}
\definecolor{rule}{HTML}{3A3A46}
\pagestyle{empty}
\frenchspacing
\setlength{\parindent}{0pt}
\setlength{\parskip}{0pt}
\linespread{1.06}
\titleformat{\section}{\fontsize{10.5}{12}\selectfont\bfseries}{}{0em}{\MakeUppercase}[{\color{rule}\titlerule[0.5pt]}]
\titlespacing*{\section}{0pt}{9pt}{4pt}
\setlist[itemize]{leftmargin=1.1em,label={\textbullet},nosep,topsep=2pt,itemsep=1.5pt}
\newcommand{\entry}[4]{\textbf{#1}\hfill #4\\{#2}\ifx&#3&\else\ \textbar\ #3\fi\par}
"""


def _meta(doc: ResumeDocument) -> str:
    title = tex(f"{doc.personal.full_name} - Resume")
    return r"\hypersetup{pdftitle={" + title + r"},pdfauthor={" + tex(doc.personal.full_name) + "},pdfcreator={CVora}}\n"


def _header(doc: ResumeDocument) -> str:
    p = doc.personal
    bits = [tex(x) for x in (p.location, p.phone) if x]
    if p.email:
        bits.append(r"\href{" + tex_url("mailto:" + p.email) + "}{" + tex(p.email) + "}")
    for link in p.links:
        u = tex_url(link.url)
        shown = re.sub(r"^https?://(www\.)?", "", link.url).rstrip("/")
        bits.append((r"\href{" + u + "}{" + tex(shown) + "}") if u else tex(shown))
    out = r"\begin{center}" + "\n"
    out += r"{\fontsize{20}{24}\selectfont\bfseries " + tex(p.full_name) + r"}\\[3pt]" + "\n"
    if p.headline:
        out += r"{\fontsize{10.5}{13}\selectfont " + tex(p.headline) + r"}\\[2pt]" + "\n"
    out += r"{\small " + r" \textbar{} ".join(bits) + "}\n" + r"\end{center}" + "\n"
    return out


def _entry(e: ResumeEntry) -> str:
    heading = r"\textbf{" + tex(e.heading) + "}"
    if e.url and tex_url(e.url):
        heading = r"\href{" + tex_url(e.url) + "}{" + heading + "}"
    s = heading + (r"\hfill " + tex(e.dates) if e.dates else "") + r"\\" + "\n"
    sub = tex(e.subheading)
    if e.location:
        sub += (r" \textbar{} " if sub else "") + tex(e.location)
    if sub:
        s += sub + "\n"
    s += r"\par" + "\n"
    if e.bullets:
        s += r"\begin{itemize}" + "\n" + "".join(r"\item " + tex(b.text) + "\n" for b in e.bullets)
        s += r"\end{itemize}" + "\n"
    return s + r"\vspace{5pt}" + "\n"


def render(doc: ResumeDocument) -> str:
    parts = [PREAMBLE, _meta(doc), r"\begin{document}" + "\n", _header(doc)]
    if doc.summary:
        parts += [r"\section{Summary}" + "\n", tex(doc.summary) + "\n"]
    if doc.skills:
        parts.append(r"\section{Skills}" + "\n")
        lines = []
        for cat, names in doc.skills:
            label = "" if cat == "Skills" and len(doc.skills) == 1 else r"\textbf{" + tex(cat) + r":} "
            lines.append(label + tex(", ".join(names)))
        parts.append(r"\\".join(lines) + "\n")
    for title, entries in (("Experience", doc.experience), ("Projects", doc.projects),
                           ("Education", doc.education)):
        if entries:
            parts.append(r"\section{" + title + "}\n")
            parts += [_entry(e) for e in entries]
    for title, items in (("Certifications", doc.certifications), ("Achievements", doc.achievements)):
        if items:
            parts.append(r"\section{" + title + "}\n" + r"\begin{itemize}" + "\n")
            parts += [r"\item " + tex(i) + "\n" for i in items]
            parts.append(r"\end{itemize}" + "\n")
    if doc.languages:
        parts += [r"\section{Languages}" + "\n", tex(", ".join(doc.languages)) + "\n"]
    parts.append(r"\end{document}" + "\n")
    return "".join(parts)
