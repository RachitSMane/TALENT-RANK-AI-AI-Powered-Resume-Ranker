import csv
import io
import json

import pytest

from conftest import JOB_DESCRIPTION, REF_DATE
from talentrank import evaluate, render_csv, render_html, render_markdown
from talentrank.report_cli import find_candidate, report_main


@pytest.fixture
def result(sample_files):
    files = sample_files + [("scan.pdf", b"%PDF-1.4 broken")]
    return evaluate(JOB_DESCRIPTION, files, reference_date=REF_DATE)


def test_markdown_report_sections(result):
    md = render_markdown(result)
    for heading in ("# Candidate Evaluation Report", "## Ranking", "## Required-skill matrix",
                    "## Not evaluated (needs manual review)", "## Methodology", "**Limitations**"):
        assert heading in md
    assert result["disclaimer"] in md
    assert "scan.pdf" in md


def test_markdown_top_and_comparison(result):
    from talentrank import compare_candidates
    comp = compare_candidates(result["candidates"][0], result["candidates"][1])
    md = render_markdown(result, top=1, comparisons=[comp])
    assert "## 2." not in md and "## Comparison:" in md


def test_markdown_escapes_pipes():
    res = evaluate(JOB_DESCRIPTION, [("a|b.txt", b"Python Django developer with Docker and PostgreSQL. " * 3)],
                   reference_date=REF_DATE)
    assert "a\\|b.txt" in render_markdown(res)


def test_csv_report_parses_and_includes_skipped(result):
    rows = list(csv.reader(io.StringIO(render_csv(result))))
    assert rows[0][0] == "rank" and len(rows) == 1 + 3 + 1
    assert rows[-1][-1].startswith("NOT EVALUATED")


def test_csv_injection_neutralised(result):
    crafted = json.loads(json.dumps(result))
    crafted["candidates"][0]["name"] = "=HYPERLINK(\"http://evil.example\",\"x\")"
    crafted["candidates"][0]["explanation"] = "@SUM(A1)"
    crafted["candidates"][0]["missing_required"] = ["-2+3"]
    rows = list(csv.reader(io.StringIO(render_csv(crafted))))
    cells = [cell for row in rows for cell in row]
    assert not any(cell[:1] in ("=", "+", "-", "@") for cell in cells)
    assert "'=HYPERLINK" in rows[1][1]


def test_html_escapes_content(result):
    crafted = json.loads(json.dumps(result))
    crafted["candidates"][0]["name"] = "<script>alert(1)</script>"
    html = render_html(crafted)
    assert "<script>alert" not in html and "&lt;script&gt;" in html
    assert html.startswith("<!doctype html>") and result["disclaimer"][:40] in html


def test_report_cli_formats_and_compare(result, tmp_path, capsys):
    path = tmp_path / "result.json"
    path.write_text(json.dumps(result), encoding="utf-8")
    for fmt in ("md", "csv", "html"):
        out = tmp_path / f"r.{fmt}"
        assert report_main([str(path), "--format", fmt, "--output", str(out)]) == 0
        assert out.stat().st_size > 200
    capsys.readouterr()
    assert report_main([str(path), "--format", "json", "--compare", "1", "partial"]) == 0
    comparison = json.loads(capsys.readouterr().out)
    assert comparison[0]["a"] == "strong.pdf" and comparison[0]["b"] == "partial.docx"


def test_report_cli_errors(result, tmp_path):
    path = tmp_path / "result.json"
    path.write_text(json.dumps(result), encoding="utf-8")
    assert report_main([str(path), "--compare", "1", "nobody"]) == 2
    other = tmp_path / "other.json"
    other.write_text("{}", encoding="utf-8")
    assert report_main([str(other)]) == 2
    with pytest.raises(ValueError):
        find_candidate(result, "zzz")
