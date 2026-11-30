import os

from conftest import JOB_DESCRIPTION, REF_DATE, ROOT
from talentrank import evaluate
from talentrank.matcher import build_job_profile, classify_lines, term_coverage
from talentrank.taxonomy import DEFAULT_TAXONOMY


def profile(text, **kw):
    return build_job_profile(text, DEFAULT_TAXONOMY, **kw)[0]


def test_required_vs_preferred_sections():
    p = profile(JOB_DESCRIPTION)
    assert set(p.required) == {"Python", "Django", "PostgreSQL", "REST APIs", "Docker"}
    assert set(p.preferred) == {"AWS", "Kubernetes"}
    assert p.min_years == 3.0 and p.source == "auto"


def test_demo_job_description_parsing():
    with open(os.path.join(ROOT, "demo", "job_description.md"), encoding="utf-8") as handle:
        p = profile(handle.read())
    assert "Docker" in p.required and "CI/CD" in p.required
    assert {"AWS", "Kubernetes", "Redis", "Apache Kafka", "pytest"} <= set(p.preferred)
    assert p.min_years == 4.0
    assert p.education_level == 2 and p.education_flexible is True


def test_inline_cues_are_split_per_clause():
    p = profile("We need someone for our platform team. Python is required; AWS experience is a plus.")
    assert p.required == ["Python"] and p.preferred == ["AWS"]


def test_cue_classification():
    labels = dict((line, mode) for mode, line in classify_lines(
        ["Requirements:", "Go services", "Preferred qualifications:", "Rust", "Must know SQL"]))
    assert labels["Go services"] == "required" and labels["Rust"] == "preferred"
    assert labels["Must know SQL"] == "required"


def test_explicit_overrides_and_custom_terms():
    p, compiled = build_job_profile(JOB_DESCRIPTION, DEFAULT_TAXONOMY,
                                    required=["python", "Stripe API", "k8s"], preferred=["Python", "Figma"])
    assert p.source == "explicit"
    assert p.required == ["Python", "Stripe API", "Kubernetes"]
    assert p.preferred == ["Figma"]  # duplicates of required removed
    assert any(name == "Stripe API" for name, _c, _r in compiled)


def test_strict_education_requirement():
    p = profile("Requirements:\n- Bachelor's degree in Computer Science required\n- Python")
    assert p.education_level == 2 and p.education_flexible is False


def test_job_skills_never_attributed_to_candidate(sample_files):
    result = evaluate(JOB_DESCRIPTION, sample_files, reference_date=REF_DATE)
    partial = next(c for c in result["candidates"] if c["name"] == "partial.docx")
    found = {m["skill"] for m in partial["matched_required"]}
    assert "Django" not in found and "Docker" not in found
    assert {"Django", "Docker", "REST APIs"} <= set(partial["missing_required"])
    assert {"Python", "PostgreSQL"} <= found


def test_missing_skills_are_exactly_the_complement(sample_files):
    result = evaluate(JOB_DESCRIPTION, sample_files, reference_date=REF_DATE)
    for c in result["candidates"]:
        matched = {m["skill"] for m in c["matched_required"]}
        assert matched | set(c["missing_required"]) == set(result["job"]["required_skills"])
        assert not matched & set(c["missing_required"])


def test_term_coverage_bounds_and_fairness_exclusion():
    p = profile("Young and energetic team members wanted. Python developer to build Django APIs for payments.")
    assert p.fairness_warnings
    assert not {"young", "energetic", "team", "member"} & set(p.terms)  # whole flagged sentence excluded
    assert {"python", "django", "payment"} <= set(p.terms)               # other sentences unaffected
    full, _, _ = term_coverage(p, "python developer build django apis payments")
    none, _, _ = term_coverage(p, "Pastry chef")
    assert 0.99 <= full <= 1.0 and none == 0.0
