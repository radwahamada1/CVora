import zipfile

import pytest

from cvora.core.importer import ImportError_, ground_profile, parse_heuristic, read_text
from cvora.core.tailor import build
from cvora.latex.compile import compile_tex
from cvora.latex.render import render


@pytest.mark.slow
def test_roundtrip_from_a_generated_pdf(profile, tmp_path):
    _, doc = build(profile, None)
    pdf = tmp_path / "resume.pdf"
    compile_tex(render(doc), pdf)
    p = parse_heuristic(read_text(pdf))
    assert p.personal.full_name == "Maya Haddad"
    assert p.personal.email == "maya.haddad@example.com" and "555" in p.personal.phone
    assert p.personal.headline == "Data Engineer"
    assert any("linkedin.com/in/maya-example" in l.url for l in p.personal.links)
    names = {s.name for s in p.skills}
    assert {"Python", "SQL", "Spark", "Docker", "k8s", "Tableau"} <= names
    assert [(e.title, e.company) for e in p.experience] == [("Data Engineer", "Northwind Analytics"),
                                                            ("Junior Data Analyst", "Contoso Retail")]
    assert (p.experience[0].start, p.experience[0].end) == ("2021-06", None)
    assert (p.experience[1].start, p.experience[1].end) == ("2019-01", "2021-05")
    bullets = [b.text for b in p.experience[0].bullets]
    assert any(b.startswith("Built 40+ Airflow DAGs") for b in bullets) and len(bullets) == 4
    assert p.education[0].institution == "University of Waterloo"
    assert p.certifications and p.certifications[0].date == "2023-04"
    assert {l.name for l in p.languages} == {"English", "Arabic"}


def _docx(path, paras):
    body = "".join(
        f'<w:p>{"<w:pPr><w:numPr><w:ilvl w:val=\"0\"/></w:numPr></w:pPr>" if lst else ""}<w:r><w:t>{t}</w:t></w:r></w:p>'
        for t, lst in paras)
    xml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
           f"{body}</w:body></w:document>")
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", xml)


def test_docx_import_with_list_bullets(tmp_path):
    f = tmp_path / "cv.docx"
    _docx(f, [("Omar Saleh", False), ("Backend Developer | Cairo, Egypt", False), ("omar@example.com | +20 100 000 0000", False),
              ("Experience", False), ("Backend Developer | Fabrikam | Cairo", False), ("Mar 2020 - Present", False),
              ("Built REST APIs in Python serving 1M requests per day.", True), ("Mentored two junior developers.", True),
              ("Skills", False), ("Python, Django, PostgreSQL, Docker", False),
              ("Education", False), ("Cairo University, BSc, Computer Engineering", False), ("2014 - 2018", False)])
    p = parse_heuristic(read_text(f))
    assert p.personal.full_name == "Omar Saleh" and p.personal.email == "omar@example.com"
    assert p.personal.location == "Cairo, Egypt"
    e = p.experience[0]
    assert (e.title, e.company, e.start, e.end) == ("Backend Developer", "Fabrikam", "2020-03", None)
    assert [b.text for b in e.bullets] == ["Built REST APIs in Python serving 1M requests per day.", "Mentored two junior developers."]
    assert {s.name for s in p.skills} == {"Python", "Django", "PostgreSQL", "Docker"}
    assert p.education[0].institution == "Cairo University" and p.education[0].end == "2018"


def test_bad_files_give_plain_errors(tmp_path):
    (tmp_path / "x.exe").write_bytes(b"MZ")
    with pytest.raises(ImportError_, match="PDF, DOCX or TXT"):
        read_text(tmp_path / "x.exe")
    (tmp_path / "bad.docx").write_bytes(b"not a zip")
    with pytest.raises(ImportError_, match="valid Word"):
        read_text(tmp_path / "bad.docx")
    (tmp_path / "bad.pdf").write_bytes(b"%PDF-1.4 garbage")
    with pytest.raises(ImportError_):
        read_text(tmp_path / "bad.pdf")


def test_grounding_drops_invented_items(profile):
    source = "Maya Haddad Data Engineer Northwind Analytics Python SQL Built 40+ Airflow DAGs moving 2 TB/day from 15 sources"
    d = profile.model_dump()
    d["skills"].append({"id": "skx", "name": "Haskell", "category": "Languages"})
    d["experience"][0]["bullets"].append({"id": "e1bx", "text": "Won the Turing Award for distributed consensus"})
    g, dropped = ground_profile(type(profile).model_validate(d), source)
    assert "Haskell" not in {s.name for s in g.skills}
    assert all("Turing" not in b.text for b in g.experience[0].bullets)
    assert any("Haskell" in x for x in dropped)
