import pytest

from cvora.core.models import Personal, ResumeBullet, ResumeDocument, ResumeEntry
from cvora.latex.compile import compile_tex
from cvora.latex.escape import tex, tex_url
from cvora.latex.render import render
from cvora.latex.validate import pdf_text, validate

NASTY = r"100% & $5 #1 under_score {braces} ~tilde ^caret \input{secret} back\slash <a|b> -- en"


def test_escape_neutralises_every_special_character():
    out = tex(NASTY)
    assert r"\input" not in out.replace(r"\textbackslash{}input", "")
    for raw, esc in (("%", r"\%"), ("&", r"\&"), ("$", r"\$"), ("#", r"\#"), ("_", r"\_"),
                     ("{", r"\{"), ("}", r"\}")):
        assert esc in out


def test_escape_strips_invisible_and_control_chars():
    assert tex("a\u200bb\x07c\u202ed") == "abcd"


def test_url_scheme_whitelist():
    assert tex_url("javascript:alert(1)") == ""
    assert tex_url("file:///c:/x") == ""
    assert tex_url("https://x.io/a b%c#d") == r"https://x.io/a\%20b\%25c\%23d"


@pytest.mark.slow
def test_nasty_text_compiles_and_reads_back_literally(tmp_path):
    doc = ResumeDocument(
        personal=Personal(full_name="Zoë O'Brien-Núñez", email="z@example.com", location="São Paulo"),
        summary=NASTY,
        experience=[ResumeEntry(id="e", heading="Dev & Ops", subheading="ACME_Corp {X}", dates="2020",
                                bullets=[ResumeBullet(id="b", text=NASTY)])])
    pdf = tmp_path / "x.pdf"
    compile_tex(render(doc), pdf)
    pages, text = pdf_text(pdf)
    assert pages == 1
    flat = " ".join(text.split())
    for frag in ("100% & $5 #1 under_score {braces}", r"\input{secret}", "Zoë O'Brien-Núñez", "São Paulo"):
        assert frag in flat, frag
    assert validate(pdf, doc).ok



@pytest.mark.slow
def test_unprintable_script_is_reported_not_silently_dropped(tmp_path):
    doc = ResumeDocument(personal=Personal(full_name="رضوى حمادة", email="r@example.com"),
                         experience=[ResumeEntry(id="e", heading="Data Engineer", subheading="Contoso",
                                                 bullets=[ResumeBullet(id="b", text="Built pipelines")])])
    pdf = tmp_path / "ar.pdf"
    res = compile_tex(render(doc), pdf)
    rep = validate(pdf, doc, compile_log=res.log)
    assert not rep.ok
    assert any("can't be printed" in i for i in rep.issues)
    assert any("name is not readable" in i for i in rep.issues)   # unicode-aware probe catches the loss too
