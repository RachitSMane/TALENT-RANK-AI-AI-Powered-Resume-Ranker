from conftest import JOB_DESCRIPTION, REF_DATE, STRONG_RESUME, make_pdf
from talentrank import ScoringConfig, compare_candidates, evaluate
from talentrank.preprocessing import normalize_text


def _result(sample_files, **kw):
    return evaluate(JOB_DESCRIPTION, sample_files, reference_date=REF_DATE, **kw)


def test_every_candidate_has_full_explanation(sample_files):
    for c in _result(sample_files)["candidates"]:
        for key in ("explanation", "strengths", "gaps", "limitations", "confidence", "components"):
            assert key in c
        assert c["explanation"].startswith(f"Score {c['score']:.1f}/100")
        assert c["confidence"] in ("high", "medium", "low")
        assert c["limitations"]


def test_evidence_is_quoted_from_the_resume_not_invented(sample_files):
    config = ScoringConfig(redact_contact_info=False)
    result = _result(sample_files, config=config)
    strong = next(c for c in result["candidates"] if c["name"] == "strong.pdf")
    source = normalize_text(STRONG_RESUME)
    for item in strong["matched_required"] + strong["matched_preferred"]:
        assert item["evidence"], item
        for quote in item["evidence"]:
            assert quote in source


def test_strengths_and_gaps_only_reference_real_findings(sample_files):
    result = _result(sample_files)
    partial = next(c for c in result["candidates"] if c["name"] == "partial.docx")
    text = " ".join(partial["strengths"])
    assert "Django" not in text and "Python" in text
    assert any("Django" in g for g in partial["gaps"])


def test_compare_candidates_explains_difference(sample_files):
    result = _result(sample_files)
    strong, partial = result["candidates"][0], result["candidates"][1]
    comparison = compare_candidates(strong, partial)
    assert comparison["score_difference"] == round(strong["score"] - partial["score"], 1)
    total = sum(row["difference"] for row in comparison["components"])
    assert total == round(total, 2) and abs(total - comparison["score_difference"]) < 0.2
    assert any("Django" in r for r in comparison["reasons"])


def test_low_confidence_for_partially_scanned_pdf():
    pages = [STRONG_RESUME.splitlines()] + [[] for _ in range(8)]
    result = evaluate(JOB_DESCRIPTION, [("scan.pdf", make_pdf(pages))], reference_date=REF_DATE)
    c = result["candidates"][0]
    assert c["status"] == "low_text" and c["confidence"] == "low"
    assert any("images" in l for l in c["limitations"])


def test_no_required_skills_detected_is_explained():
    jd = "We want a kind, organised person to help our community garden thrive this summer."
    result = evaluate(jd, [("g.txt", b"Volunteer gardener who organised community events and planting days.\n"
                                       b"Ran seed swaps, built raised beds and kept the volunteer rota.")],
                      reference_date=REF_DATE)
    c = result["candidates"][0]
    assert "pass explicit --required" in c["explanation"] and c["confidence"] == "low"


def test_disclaimer_present_and_not_probability_language(sample_files):
    result = _result(sample_files)
    assert "not a hiring decision" in result["disclaimer"]
    assert "not calibrated probabilities" in result["disclaimer"]
    blob = str(result).lower()
    assert "probability of success" not in blob and "accuracy" not in blob
