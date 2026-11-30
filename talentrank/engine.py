"""Evaluation pipeline: extract -> parse job -> match -> score -> explain -> rank."""
from __future__ import annotations

from datetime import date
from typing import Callable, List, Optional, Sequence, Tuple

from .explainability import explain_candidate
from .extractor import extract_document
from .fairness import DISCLAIMER
from .matcher import build_job_profile, match_skills, term_coverage
from .models import ENGINE_VERSION, STATUS_LOW_TEXT, STATUS_OK, ScoringConfig
from .preprocessing import cosine_tf, split_lines
from .scoring import combine, compute_components, rank
from .skill_extractor import EDUCATION_LEVELS, detect_education, detect_experience, extract_skills
from .taxonomy import CATEGORIES, DEFAULT_TAXONOMY
from .validation import ValidationError, read_file_limited, safe_display_name, validate_file_count, validate_job_description

METHODOLOGY = ("Weighted sum of coverage ratios (required skills, preferred skills, job-description term coverage, "
               "experience, education). Components the job description does not specify are excluded and the "
               "remaining weights renormalised. Scores are bounded 0-100 and reproducible for identical inputs, "
               "configuration and reference date.")


def evaluate(job_description: str, files: Sequence[Tuple[str, bytes]], *,
             required: Optional[Sequence[str]] = None, preferred: Optional[Sequence[str]] = None,
             taxonomy: Optional[list] = None, config: Optional[ScoringConfig] = None,
             reference_date: Optional[date] = None,
             semantic_scorer: Optional[Callable[[str, str], Optional[float]]] = None,
             preread_errors: Optional[List[Tuple[str, str]]] = None) -> dict:
    """Evaluate resumes against a job description entirely locally.

    ``files`` is a sequence of (filename, bytes). Returns a JSON-serialisable dict.
    Raises ValidationError for invalid job descriptions or file counts.
    """
    config = config or ScoringConfig()
    config.validate()
    job_text = validate_job_description(job_description)
    validate_file_count(len(files) + len(preread_errors or []))
    reference = reference_date or date.today()
    redact = config.redact_contact_info

    profile, compiled = build_job_profile(job_text, taxonomy or DEFAULT_TAXONOMY, required, preferred)
    job = {
        "required_skills": profile.required,
        "preferred_skills": profile.preferred,
        "skill_categories": {n: CATEGORIES.get(c, c) for n, c in profile.categories.items()},
        "requirement_source": profile.source,
        "min_years_experience": profile.min_years,
        "education_requirement": None if not profile.education_level else {
            "level": profile.education_level, "label": EDUCATION_LEVELS[profile.education_level],
            "flexible": profile.education_flexible},
        "key_terms": list(profile.terms)[:20],
        "fairness_warnings": profile.fairness_warnings,
    }

    evaluated, skipped = [], []
    for name, reason in preread_errors or []:
        skipped.append({"name": safe_display_name(name), "status": "error", "reason": reason})
    for index, (filename, data) in enumerate(files, start=1):
        cid = f"C{index:02d}"
        doc = extract_document(filename, data, cid)
        label = f"Candidate {index:02d}" if config.anonymize else doc.display_name
        if doc.status not in (STATUS_OK, STATUS_LOW_TEXT):
            skipped.append({"name": label, "status": doc.status, "reason": doc.error})
            continue
        evaluated.append(_evaluate_one(doc, label, profile, compiled, job, job_text, config, reference, semantic_scorer))
        doc.text = ""  # release resume text as soon as it is no longer needed

    ranked = rank(evaluated)
    scores = [c["score"] for c in ranked]
    return {
        "tool": "TalentRank",
        "engine_version": ENGINE_VERSION,
        "reference_date": reference.isoformat(),
        "methodology": METHODOLOGY,
        "weights": dict(config.weights),
        "job": job,
        "summary": {
            "submitted": len(files) + len(preread_errors or []),
            "evaluated": len(ranked),
            "not_evaluated": len(skipped),
            "highest_score": max(scores) if scores else None,
            "lowest_score": min(scores) if scores else None,
        },
        "candidates": ranked,
        "not_evaluated": skipped,
        "disclaimer": DISCLAIMER,
    }


def _evaluate_one(doc, label, profile, compiled, job, job_text, config, reference, semantic_scorer) -> dict:
    redact = config.redact_contact_info
    lines = split_lines(doc.text)
    hits = extract_skills(lines, compiled, config.max_evidence_per_skill, redact)
    skills = match_skills(profile, hits)
    coverage, found_terms, missing_terms = term_coverage(profile, doc.text)
    experience = detect_experience(lines, reference, redact)
    edu_level, edu_evidence = detect_education(lines, redact)
    semantic = None
    if semantic_scorer is not None:
        try:
            semantic = semantic_scorer(job_text, doc.text)
        except Exception:
            semantic = None
    combined = combine(compute_components(profile, skills, coverage, experience, edu_level, semantic), config.weights)

    def detail(names):
        return [{"skill": n, "category": CATEGORIES.get(hits[n].category, hits[n].category), "evidence": hits[n].evidence}
                for n in names]

    listed = set(profile.required) | set(profile.preferred)
    other = {}
    for name, hit in sorted(hits.items()):
        if name not in listed and hit.category != "certifications":
            other.setdefault(CATEGORIES.get(hit.category, hit.category), []).append(name)
    candidate = {
        "candidate_id": doc.candidate_id,
        "name": label,
        "file_type": doc.file_type,
        "pages": doc.pages,
        "status": doc.status,
        "score": combined["score"],
        "components": combined["breakdown"],
        "matched_required": detail(skills["matched_required"]),
        "missing_required": skills["missing_required"],
        "matched_preferred": detail(skills["matched_preferred"]),
        "missing_preferred": skills["missing_preferred"],
        "other_skills": other,
        "certifications": sorted(n for n, h in hits.items() if h.category == "certifications"),
        "experience": experience,
        "education": {"highest": EDUCATION_LEVELS.get(edu_level), "evidence": edu_evidence},
        "jd_terms_found": found_terms[:15],
        "jd_terms_missing": missing_terms[:15],
        "diagnostics": {"tf_cosine_similarity": round(cosine_tf(job_text, doc.text), 4)},
        "extraction_warnings": list(doc.warnings),
        "text_chars": len(doc.text),
    }
    explain_candidate(candidate, job)
    return candidate


def evaluate_paths(job_description: str, paths: Sequence[str], **kwargs) -> dict:
    """Convenience wrapper reading local files (with size limits) before :func:`evaluate`."""
    files, errors = [], []
    for path in paths:
        try:
            files.append(read_file_limited(path))
        except (ValidationError, OSError) as exc:
            errors.append((path, str(exc) if isinstance(exc, ValidationError) else "file could not be read"))
    return evaluate(job_description, files, preread_errors=errors, **kwargs)
