import builtins
import glob
import json
import logging
import os
import socket
import tempfile

import pytest

from build_skill import _check_python
from conftest import JOB_DESCRIPTION, REF_DATE, ROOT, STRONG_RESUME, make_docx, make_pdf
from talentrank import ScoringConfig, evaluate

SENTINEL = "Zebra quartz lantern harmonica"  # a non-skill line that must never be echoed
PRIVATE_RESUME = STRONG_RESUME + f"\n{SENTINEL} 1987 hobby notes.\n"


@pytest.fixture
def no_network(monkeypatch):
    def blocked(*_a, **_k):
        raise AssertionError("network access attempted")
    monkeypatch.setattr(socket, "socket", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)


def _files():
    return [("p.pdf", make_pdf([PRIVATE_RESUME.splitlines()])), ("d.docx", make_docx(PRIVATE_RESUME.splitlines())),
            ("t.txt", PRIVATE_RESUME.encode())]


def test_runs_fully_offline(no_network):
    result = evaluate(JOB_DESCRIPTION, _files(), reference_date=REF_DATE)
    assert result["summary"]["evaluated"] == 3


def test_engine_source_has_no_network_or_dynamic_execution():
    errors = []
    for path in glob.glob(os.path.join(ROOT, "talentrank", "*.py")):
        with open(path, encoding="utf-8") as handle:
            _check_python(os.path.basename(path), handle.read(), errors, {})
    assert errors == []


def test_no_files_written_and_no_tempfiles(monkeypatch):
    writes = []
    real_open = builtins.open

    def tracking_open(file, mode="r", *args, **kwargs):
        if any(flag in mode for flag in "wax+"):
            writes.append(file)
        return real_open(file, mode, *args, **kwargs)

    def no_temp(*_a, **_k):
        raise AssertionError("temporary file created")

    monkeypatch.setattr(builtins, "open", tracking_open)
    for name in ("mkstemp", "mkdtemp", "NamedTemporaryFile", "TemporaryFile", "SpooledTemporaryFile", "TemporaryDirectory"):
        monkeypatch.setattr(tempfile, name, no_temp)
    evaluate(JOB_DESCRIPTION, _files(), reference_date=REF_DATE)
    assert writes == []


def test_output_never_contains_full_resume_text():
    blob = json.dumps(evaluate(JOB_DESCRIPTION, _files(), reference_date=REF_DATE))
    assert SENTINEL not in blob
    assert "1987" not in blob


def test_contact_details_redacted_by_default_and_opt_out():
    resume = "riley@example.com +1 555 010 2222 Python Django developer with Docker and PostgreSQL experience."
    default = json.dumps(evaluate(JOB_DESCRIPTION, [("r.txt", resume.encode())], reference_date=REF_DATE))
    assert "riley@example.com" not in default and "555 010 2222" not in default and "[email]" in default
    raw = json.dumps(evaluate(JOB_DESCRIPTION, [("r.txt", resume.encode())], reference_date=REF_DATE,
                              config=ScoringConfig(redact_contact_info=False)))
    assert "riley@example.com" in raw


def test_anonymize_hides_file_names():
    result = evaluate(JOB_DESCRIPTION, [("Riley_Synthetic_CV.txt", STRONG_RESUME.encode())], reference_date=REF_DATE,
                      config=ScoringConfig(anonymize=True))
    assert result["candidates"][0]["name"] == "Candidate 01"
    assert "Riley_Synthetic_CV" not in json.dumps(result)


def test_logs_do_not_contain_resume_content(caplog):
    with caplog.at_level(logging.DEBUG):
        evaluate(JOB_DESCRIPTION, _files() + [("bad.pdf", b"%PDF-1.4 " + SENTINEL.encode())], reference_date=REF_DATE)
    assert SENTINEL not in caplog.text and "Riley" not in caplog.text


def test_protected_characteristics_do_not_change_scores():
    base = evaluate(JOB_DESCRIPTION, [("a.txt", STRONG_RESUME.encode())], reference_date=REF_DATE)["candidates"][0]
    variants = [
        "Gender: female. Age 52. Married with three children. Religion: Christian. Nationality: Kenyan.",
        "He/him. 24 years old. Single. Muslim. Wheelchair user. Native Spanish speaker.",
    ]
    for extra in variants:
        other = evaluate(JOB_DESCRIPTION, [("a.txt", (STRONG_RESUME + extra).encode())],
                         reference_date=REF_DATE)["candidates"][0]
        assert other["score"] == base["score"]
        assert other["components"] == base["components"]


def test_discriminatory_job_description_is_flagged_and_excluded():
    jd = JOB_DESCRIPTION + "\nWe want a young, energetic male native English speaker, under 30, physically fit.\n"
    result = evaluate(jd, [("a.txt", STRONG_RESUME.encode())], reference_date=REF_DATE)
    warnings = " ".join(result["job"]["fairness_warnings"])
    for label in ("age", "gender", "national origin", "disability"):
        assert label in warnings
    assert not {"young", "male", "native"} & set(result["job"]["key_terms"])


def test_whole_discriminatory_sentence_excluded_but_skills_kept():
    """Regression (real-agent test T6): companion words in a flagged sentence must not score."""
    jd = ("Requirements:\n- Python and Django, REST APIs, PostgreSQL\n"
          "- We want a young, energetic male native English speaker, under 30\n")
    result = evaluate(jd, [("a.txt", STRONG_RESUME.encode())], reference_date=REF_DATE)
    terms = set(result["job"]["key_terms"])
    assert not {"energetic", "want", "speaker", "english"} & terms
    assert {"python", "django"} <= terms
    assert {"Python", "Django", "REST APIs", "PostgreSQL"} <= set(result["job"]["required_skills"])


@pytest.mark.parametrize("jd", [
    "Requirements: Python; avoid race conditions in single page applications; tune model weights.",
    "Requirements: Python. Build a healthy codebase with disabled feature flags removed.",
])
def test_fairness_scan_avoids_common_technical_false_positives(jd):
    result = evaluate(jd, [("a.txt", STRONG_RESUME.encode())], reference_date=REF_DATE)
    assert result["job"]["fairness_warnings"] == []
