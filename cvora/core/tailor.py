"""Turn an AI TailorDraft into verified Changes and a final ResumeDocument.

The Master Profile is never modified. The resume is assembled by code from the
profile plus the changes that passed the fact gate and were not rejected by
the user. Change ids are stable (kind:target), so a user's accept/reject
decisions survive a rebuild.

Policy:
  * header, employers, titles, dates, education and certifications always come
    straight from the profile
  * experience keeps reverse-chronological order (reordering roles misleads);
    bullets inside a role may be rewritten, reordered or trimmed (min 1 kept)
  * projects may be reordered or omitted
  * skills may be reordered; none are ever added
  * an entry the draft does not mention is kept unchanged"""
from __future__ import annotations

from .factcheck import FactContext, check
from .skills import canonical
from .models import (Change, MasterProfile, ResumeBullet, ResumeDocument, ResumeEntry, TailorDraft)

MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def fmt_date(d: str | None) -> str:
    if not d:
        return ""
    parts = d.split("-")
    return f"{MONTHS[int(parts[1]) - 1]} {parts[0]}" if len(parts) > 1 else parts[0]


def fmt_range(start: str | None, end: str | None, current_if_open: bool = True) -> str:
    s, e = fmt_date(start), fmt_date(end)
    if s and not e:
        return f"{s} – Present" if current_if_open else s
    if s and e:
        return f"{s} – {e}" if s != e else s
    return e


def build(profile: MasterProfile, draft: TailorDraft | None, rejected: set[str] | None = None,
          overrides: dict[str, str] | None = None) -> tuple[list[Change], ResumeDocument]:
    """`overrides` maps a change id to text the user wrote. The user is the
    authority on their own facts, so edited text is used even if the fact check
    raises concerns; the concerns stay visible as warnings."""
    rejected = rejected or set()
    overrides = {k: v.strip() for k, v in (overrides or {}).items() if v and v.strip()}
    ctx = FactContext(profile)
    changes: list[Change] = []

    def add(ch: Change) -> Change:
        if ch.status != "blocked" and ch.id in rejected:
            ch.status = "rejected"
        changes.append(ch)
        return ch

    draft = draft or TailorDraft()

    # ---- summary
    summary = profile.summary
    if draft.summary or "summary:summary" in overrides:
        edited = "summary:summary" in overrides
        text = overrides.get("summary:summary") or draft.summary.text
        srcs = draft.summary.source_ids if draft.summary else ["summary"]
        viol = check(text, srcs, ctx, is_summary=True)
        ch = add(Change(id="summary:summary", kind="summary", target="summary", before=profile.summary,
                        after=text, reason=draft.summary.reason if draft.summary else "Edited by you",
                        source_ids=srcs, status="blocked" if viol and not edited else "accepted",
                        violations=viol, edited=edited))
        if ch.status == "accepted":
            summary = text

    # ---- skills
    by_id = {s.id: s for s in profile.skills}
    order = [sid for sid in dict.fromkeys(draft.skill_order) if sid in by_id]
    unknown = [sid for sid in draft.skill_order if sid not in by_id]
    skills = list(profile.skills)
    if order:
        new = [by_id[i] for i in order] + [s for s in profile.skills if s.id not in set(order)]
        if [s.id for s in new] != [s.id for s in profile.skills]:
            ch = add(Change(id="reorder_skills:skills", kind="reorder_skills", target="skills",
                            before=", ".join(s.name for s in profile.skills),
                            after=", ".join(s.name for s in new),
                            reason="Most relevant skills for this job listed first",
                            violations=[f"ignored unknown skill ids: {', '.join(unknown)}"] if unknown else []))
            if ch.status == "accepted":
                skills = new
    labels: dict[str, str] = {}
    for sid, label in draft.skill_labels.items():
        sk = by_id.get(sid)
        if not sk or not label.strip() or label.strip() == sk.name:
            continue
        same = canonical(label) == canonical(sk.name)
        ch = add(Change(id=f"rename_skill:{sid}", kind="rename_skill", target=sid, before=sk.name,
                        after=label.strip(), reason="Uses the job's name for a skill you already list",
                        status="accepted" if same else "blocked",
                        violations=[] if same else [f"'{label}' is not the same skill as '{sk.name}'"]))
        if ch.status == "accepted":
            labels[sid] = label.strip()
    cats: dict[str, list[str]] = {}
    for s in skills:
        cats.setdefault(s.category or "Skills", []).append(labels.get(s.id, s.name))

    # ---- experience (order fixed)
    d_exp = {d.id: d for d in draft.experience}
    exp_entries = []
    for e in profile.experience:
        bullets = _tailor_bullets(e.id, e.bullets, d_exp.get(e.id), ctx, add, overrides)
        exp_entries.append(ResumeEntry(id=e.id, heading=e.title, subheading=e.company, location=e.location,
                                       dates=fmt_range(e.start, e.end), bullets=bullets))

    # ---- projects (reorder / omit allowed)
    d_proj = {d.id: d for d in draft.projects}
    proj_by_id = {p.id: p for p in profile.projects}
    mentioned = [d.id for d in draft.projects if d.id in proj_by_id]
    proj_order = mentioned + [p.id for p in profile.projects if p.id not in mentioned]
    if proj_order != [p.id for p in profile.projects]:
        ch = add(Change(id="reorder_entries:projects", kind="reorder_entries", target="projects",
                        before=" | ".join(p.name for p in profile.projects),
                        after=" | ".join(proj_by_id[i].name for i in proj_order),
                        reason="Projects most relevant to this job first"))
        if ch.status != "accepted":
            proj_order = [p.id for p in profile.projects]
    proj_entries = []
    for pid in proj_order:
        p = proj_by_id[pid]
        d = d_proj.get(pid)
        if d and not d.include:
            ch = add(Change(id=f"omit_entry:{pid}", kind="omit_entry", target=pid, before=p.name,
                            reason="Not relevant to this job; left out to keep the resume focused"))
            if ch.status == "accepted":
                continue
        bullets = _tailor_bullets(pid, p.bullets, d, ctx, add, overrides)
        sub = p.role
        if p.technologies:
            sub = (sub + " — " if sub else "") + ", ".join(p.technologies)
        proj_entries.append(ResumeEntry(id=pid, heading=p.name, subheading=sub, url=p.url,
                                        dates=fmt_range(p.start, p.end, current_if_open=False),
                                        bullets=bullets))

    edu = [ResumeEntry(id=ed.id, heading=ed.institution,
                       subheading=", ".join(x for x in (ed.degree, ed.field) if x), location=ed.location,
                       dates=fmt_range(ed.start, ed.end, current_if_open=False),
                       bullets=[ResumeBullet(id=b.id, text=b.text) for b in ed.details])
           for ed in profile.education]
    certs = [c.name + (f" — {c.issuer}" if c.issuer else "") + (f" ({fmt_date(c.date)})" if c.date else "")
             for c in profile.certifications]
    doc = ResumeDocument(personal=profile.personal, summary=summary, skills=list(cats.items()),
                         experience=exp_entries, projects=proj_entries, education=edu,
                         certifications=certs, achievements=[a.text for a in profile.achievements],
                         languages=[lang.name + (f" ({lang.level})" if lang.level else "") for lang in profile.languages])
    return changes, doc


def _tailor_bullets(entry_id, originals, d, ctx, add, overrides=None) -> list[ResumeBullet]:
    overrides = overrides or {}
    orig = [ResumeBullet(id=b.id, text=b.text) for b in originals]
    if not d or not d.bullets:
        return orig
    by_id = {b.id: b for b in originals}
    out: list[ResumeBullet] = []
    used: set[str] = set()
    for n, db in enumerate(d.bullets):
        first = next((s for s in db.source_ids if s in by_id), None)
        target = first or f"{entry_id}#{n}"
        cid = f"rewrite_bullet:{target}"
        if any(b.id == target for b in out):
            cid += f"#{n}"
        before = by_id[first].text if first else ""
        edited = cid in overrides
        text = overrides.get(cid, db.text)
        if first and text.strip() == before.strip():
            if first not in used:
                out.append(ResumeBullet(id=first, text=before))
                used.add(first)
            continue
        viol = check(text, db.source_ids, ctx, entry_id=entry_id)
        ch = add(Change(id=cid, kind="rewrite_bullet", target=target, before=before, after=text,
                        reason="Edited by you" if edited else db.reason, source_ids=db.source_ids,
                        status="blocked" if viol and not edited else "accepted", violations=viol, edited=edited))
        if ch.status == "accepted":
            out.append(ResumeBullet(id=target, text=text))
            used.update(s for s in db.source_ids if s in by_id)
        elif first and first not in used:
            out.append(ResumeBullet(id=first, text=before))
            used.add(first)
    dropped = [b for b in originals if b.id not in used]
    if dropped or [b.id for b in out] != [b.id for b in orig[:len(out)]]:
        ch = add(Change(id=f"reorder_bullets:{entry_id}", kind="reorder_bullets", target=entry_id,
                        before="\n".join(b.text for b in originals),
                        after="\n".join(b.text for b in out),
                        reason=("Most relevant points first" +
                                (f"; {len(dropped)} less relevant point(s) left out" if dropped else ""))))
        if ch.status == "rejected":
            # keep rewrites, restore every original bullet in original order
            rewritten = {b.id: b.text for b in out}
            return [ResumeBullet(id=b.id, text=rewritten.get(b.id, b.text)) for b in originals]
    return out or orig[:1]
