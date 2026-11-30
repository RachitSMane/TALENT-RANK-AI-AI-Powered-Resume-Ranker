import json

import pytest

from conftest import JOB_DESCRIPTION, REF_DATE, STRONG_RESUME
from talentrank import ValidationError, evaluate, evaluate_paths
from talentrank import validation
from talentrank.cli import run as cli_run
from talentrank.validation import collect_resume_paths, redact_contact_info, safe_display_name, validate_job_description


@pytest.mark.parametrize("jd", [None, "", "   ", "too short"])
def test_missing_or_short_job_description(jd):
    with pytest.raises(ValidationError):
        validate_job_description(jd)


def test_too_long_job_description():
    with pytest.raises(ValidationError):
        validate_job_description("python " * 10_000)


def test_evaluate_requires_files_and_jd():
    with pytest.raises(ValidationError):
        evaluate(JOB_DESCRIPTION, [])
    with pytest.raises(ValidationError):
        evaluate(None, [("a.txt", STRONG_RESUME.encode())])


def test_too_many_files(monkeypatch):
    monkeypatch.setattr(validation, "MAX_FILES", 2)
    with pytest.raises(ValidationError):
        evaluate(JOB_DESCRIPTION, [("a.txt", b"x")] * 3)


@pytest.mark.parametrize("raw,expected", [
    ("../../etc/passwd", "passwd"), ("C:\\Users\\x\\cv.pdf", "cv.pdf"), ("=cmd|' /C calc'!A0.txt", "C calc!A0.txt"), ("=HYPERLINK(x).pdf", "HYPERLINK(x).pdf"),
    ("+SUM(1).pdf", "SUM(1).pdf"), ("name\x00\x07.pdf", "name.pdf"), ("", "unnamed"), ("<script>.pdf", "script.pdf"),
])
def test_safe_display_name(raw, expected):
    assert safe_display_name(raw) == expected


def test_redaction_keeps_year_ranges():
    text = redact_contact_info("Call +44 20 7946 0958 or a@b.example.com, see https://x.example.com; worked 2019 - 2021")
    assert "[phone]" in text and "[email]" in text and "[link]" in text and "2019 - 2021" in text


def test_mixed_batch_never_aborts(tmp_path):
    good = tmp_path / "good.txt"
    good.write_text(STRONG_RESUME, encoding="utf-8")
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"%PDF-1.4 broken")
    empty = tmp_path / "empty.txt"
    empty.write_bytes(b"")
    result = evaluate_paths(JOB_DESCRIPTION, [str(good), str(bad), str(empty), str(tmp_path / "missing.pdf")],
                            reference_date=REF_DATE)
    assert result["summary"] == {"submitted": 4, "evaluated": 1, "not_evaluated": 3,
                                 "highest_score": result["candidates"][0]["score"],
                                 "lowest_score": result["candidates"][0]["score"]}
    reasons = " ".join(s["reason"] for s in result["not_evaluated"])
    assert "empty" in reasons and "not a file" in reasons


def test_collect_paths_filters_and_sorts(tmp_path):
    for name in ["b.pdf", "a.txt", "c.exe", "d.DOCX", "notes.md"]:
        (tmp_path / name).write_bytes(b"x")
    names = [p.replace("\\", "/").rsplit("/", 1)[1] for p in collect_resume_paths([str(tmp_path)])]
    assert names == ["a.txt", "b.pdf", "d.DOCX", "notes.md"]


def test_cli_exit_codes_and_errors(tmp_path, capsys):
    resume = tmp_path / "r.txt"
    resume.write_text(STRONG_RESUME, encoding="utf-8")
    assert cli_run([str(resume), "--job-text", "short"]) == 2
    assert "too short" in capsys.readouterr().err
    assert cli_run([str(resume), "--job-text", JOB_DESCRIPTION, "--weights", "bogus=1"]) == 2
    assert cli_run([str(resume), "--job", str(tmp_path / "nope.md")]) == 2
    assert cli_run([str(resume), "--job-text", JOB_DESCRIPTION, "--reference-date", "2026-11-01"]) == 0
    assert json.loads(capsys.readouterr().out)["summary"]["evaluated"] == 1
