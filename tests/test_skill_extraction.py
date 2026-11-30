import json
from datetime import date

import pytest

from talentrank.skill_extractor import compile_taxonomy, detect_education, detect_experience, extract_skills
from talentrank.taxonomy import DEFAULT_TAXONOMY, load_custom_taxonomy

COMPILED = compile_taxonomy(DEFAULT_TAXONOMY)


def skills(text, compiled=COMPILED):
    return set(extract_skills(text.splitlines(), compiled))


@pytest.mark.parametrize("text,expected", [
    ("Expert in C++ and C#", {"C++", "C#"}),
    ("Built apps on .NET Core", {".NET"}),
    ("Backend with Node.js", {"Node.js"}),
    ("Frontend: React.js and Next.js", {"React", "Next.js"}),
    ("Maintained CI/CD pipelines", {"CI/CD"}),
    ("Strong SQL skills", {"SQL"}),
    ("Machine Learning and Deep Learning research", {"Machine Learning", "Deep Learning"}),
    ("k8s and Postgres", {"Kubernetes", "PostgreSQL"}),
    ("ASP.NET MVC developer", {"ASP.NET"}),
])
def test_technical_terms_detected(text, expected):
    assert expected <= skills(text)


@pytest.mark.parametrize("text,absent", [
    ("JavaScript developer", "Java"),
    ("MySQL administrator", "SQL"),
    ("I maintain email systems in detail", "Artificial Intelligence"),
    ("I excel at teamwork", "Microsoft Excel"),
    ("Counted every digit", "Git"),
    ("Reactive programming with RxJS", "React"),
    ("Node.js services", "JavaScript"),
    ("ASP.NET MVC developer", ".NET"),
    ("Took Vitamin C daily", "C"),
    ("Ready to go to market quickly", "Go"),
    ("Delivered at a swift pace", "Swift"),
    ("Express interest in the role", "Express.js"),
])
def test_no_false_positives(text, absent):
    assert absent not in skills(text)


def test_short_language_names_in_list_context():
    found = skills("Languages: C, C++, Go, R, Python")
    assert {"C", "C++", "Go", "R", "Python"} <= found


def test_evidence_and_categories_and_redaction():
    hits = extract_skills(["Contact: dev@example.com, +1 555 123 4567, Python and Docker expert"], COMPILED)
    assert hits["Python"].category == "programming_languages"
    assert hits["Docker"].category == "tools_devops"
    evidence = hits["Python"].evidence[0]
    assert "[email]" in evidence and "[phone]" in evidence and "example.com" not in evidence


def test_evidence_limited_per_skill():
    hits = extract_skills(["Python one", "Python two", "Python three"], COMPILED, max_evidence=2)
    assert len(hits["Python"].evidence) == 2


def test_certifications_category():
    hits = extract_skills(["AWS Certified Solutions Architect; CKA"], COMPILED)
    assert hits["AWS Certification"].category == "certifications"
    assert "Certified Kubernetes Administrator" in hits


@pytest.mark.parametrize("line,level", [
    ("Ph.D. in Physics", 4), ("M.Tech, Example Institute", 3), ("MBA, 2019", 3), ("MS in Computer Science", 3),
    ("B.Tech in CSE", 2), ("Bachelor of Arts", 2), ("BSc Mathematics", 2), ("Diploma in Electronics", 1),
])
def test_education_levels(line, level):
    assert detect_education([line])[0] == level


def test_education_not_triggered_by_ms_office():
    assert detect_education(["Proficient in MS Office and MS Excel"])[0] is None


def test_experience_stated():
    exp = detect_experience(["Engineer with 7+ years of experience in backend systems"], date(2026, 1, 1))
    assert exp["years"] == 7.0 and exp["basis"] == "stated in resume"


def test_experience_ranges_merged_and_education_excluded():
    lines = ["Engineer, A Corp, Jan 2020 - Dec 2021",
             "Contractor, B Corp, Jun 2021 - Dec 2022",   # overlaps the first job
             "B.Tech, Example University, 2012 - 2016"]   # education: ignored
    exp = detect_experience(lines, date(2026, 1, 1))
    assert exp["years"] == 3.0
    assert exp["basis"].startswith("estimated")


def test_experience_present_uses_reference_date():
    a = detect_experience(["Dev, X Ltd, Jan 2024 - Present"], date(2025, 1, 1))["years"]
    b = detect_experience(["Dev, X Ltd, Jan 2024 - Present"], date(2026, 1, 1))["years"]
    assert a == 1.0 and b == 2.0


def test_experience_not_detected_for_garbled_dates():
    exp = detect_experience(["Worked there for a while", "Since twenty-nineteen"], date(2026, 1, 1))
    assert exp == {"years": None, "basis": "not detected", "evidence": []}


def test_custom_taxonomy(tmp_path):
    path = tmp_path / "tax.json"
    path.write_text(json.dumps({"skills": [
        {"name": "Salesforce", "category": "tools_devops", "aliases": ["salesforce", "sfdc", "re:.*"]}]}))
    entries = load_custom_taxonomy(str(path))
    sf = [e for e in entries if e[0] == "Salesforce"][0]
    assert "re:.*" not in sf[2]  # raw regex refused from custom files
    assert len(entries) == len(DEFAULT_TAXONOMY) + 1
    assert "Salesforce" in skills("Admin for SFDC", compile_taxonomy(entries))
    path.write_text(json.dumps({"replace": True, "skills": [{"name": "IFRS", "aliases": ["ifrs"]}]}))
    assert [e[0] for e in load_custom_taxonomy(str(path))] == ["IFRS"]


@pytest.mark.parametrize("payload", ['[]', '{"skills": "x"}', '{"skills": [{"aliases": ["x"]}]}',
                                     '{"skills": [{"name": "X", "aliases": "x"}]}'])
def test_invalid_custom_taxonomy(tmp_path, payload):
    path = tmp_path / "tax.json"
    path.write_text(payload)
    with pytest.raises(ValueError):
        load_custom_taxonomy(str(path))
