"""Job-description parsing (required vs preferred) and candidate-to-job matching."""
from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence, Tuple

from .fairness import scan_job_description
from .models import JobProfile, SkillHit
from .preprocessing import split_lines, term_weights, tokenize
from .skill_extractor import CompiledSkill, compile_taxonomy, detect_education, extract_skills, required_years

_PREF_CUE = re.compile(r"\b(?:preferred|nice[- ]to[- ]have|good[- ]to[- ]have|a plus|is a plus|are a plus|bonus|"
                       r"desirable|desired|ideally|optional|advantageous|an advantage|would be great)\b", re.I)
_REQ_CUE = re.compile(r"\b(?:required|requirements?|must|mandatory|essential|minimum|need to have|you have|"
                      r"qualifications|what you(?:'ll)? need|expected)\b", re.I)
_EQUIVALENT = re.compile(r"\bor equivalent\b|\bequivalent (?:practical |work |professional )?experience\b", re.I)
_DEGREE_CUE = re.compile(r"degree|bachelor|master|ph\.?\s?d|doctorate|b\.?\s?tech|diploma|graduate", re.I)


def _is_heading(line: str) -> bool:
    stripped = line.strip()
    return len(stripped) <= 60 and (stripped.endswith(":") or stripped.startswith("#") or
                                    (stripped.isupper() and len(stripped.split()) <= 6))


def classify_lines(lines: List[str]) -> List[Tuple[str, str]]:
    """Label each line 'required' or 'preferred' using headings and cue phrases."""
    section = "required"
    labelled = []
    for line in lines:
        if _is_heading(line):
            if _PREF_CUE.search(line):
                section = "preferred"
            elif _REQ_CUE.search(line) or re.search(r"skills|experience|responsibilit|about|role", line, re.I):
                section = "required"
        if _PREF_CUE.search(line):
            mode = "preferred"
        elif _REQ_CUE.search(line) and not _is_heading(line):
            mode = "required"
        else:
            mode = section
        labelled.append((mode, line))
    return labelled


def _resolve_terms(terms: Sequence[str], compiled: List[CompiledSkill]) -> Tuple[List[str], List[Tuple[str, str, List[str]]]]:
    """Map caller-supplied skill names to canonical taxonomy names; unknown terms become custom skills."""
    names, custom = [], []
    for raw in terms:
        term = raw.strip()
        if not term:
            continue
        match = next((name for name, _cat, rx in compiled if rx.fullmatch(term.lower()) or name.lower() == term.lower()), None)
        if match is None:
            match = term[:80]
            custom.append((match, "custom", [term.lower()[:80]]))
        if match not in names:
            names.append(match)
    return names, custom


def build_job_profile(job_text: str, taxonomy: List[Tuple[str, str, List[str]]],
                      required: Optional[Sequence[str]] = None,
                      preferred: Optional[Sequence[str]] = None) -> Tuple[JobProfile, List[CompiledSkill]]:
    """Parse a job description. Explicit required/preferred lists take precedence over parsing."""
    compiled = compile_taxonomy(taxonomy)
    # Clause-level units so "Python required; AWS is a plus" is classified per clause.
    lines = [part.strip() for line in split_lines(job_text)
             for part in re.split(r";\s*|(?<=[.!?])\s+(?=[A-Z])", line) if part.strip()]
    profile = JobProfile()
    profile.fairness_warnings, excluded_words = scan_job_description(job_text)
    labelled = classify_lines(lines)
    req_lines = [line for mode, line in labelled if mode == "required"]

    if required or preferred:
        profile.source = "explicit"
        profile.required, custom_r = _resolve_terms(required or [], compiled)
        profile.preferred, custom_p = _resolve_terms(preferred or [], compiled)
        profile.preferred = [p for p in profile.preferred if p not in profile.required]
        extra = {c[0]: c for c in custom_r + custom_p}
        compiled = compiled + compile_taxonomy(extra.values())
    else:
        req_hits = extract_skills(req_lines, compiled, max_evidence=1, redact=False)
        pref_hits = extract_skills([l for m, l in labelled if m == "preferred"], compiled, max_evidence=1, redact=False)
        profile.required = sorted(req_hits)
        profile.preferred = sorted(n for n in pref_hits if n not in req_hits)
    profile.categories = {name: cat for name, cat, _ in compiled if name in profile.required or name in profile.preferred}

    profile.min_years = required_years("\n".join(req_lines))
    edu_lines = [line for line in req_lines if _DEGREE_CUE.search(line)]
    level, _ = detect_education(edu_lines, redact=False)
    if level:
        profile.education_level = level
        profile.education_flexible = any(_EQUIVALENT.search(line) for line in edu_lines)
    weights = term_weights(job_text)
    profile.terms = {t: w for t, w in weights.items() if t not in excluded_words}
    return profile, compiled


def match_skills(profile: JobProfile, candidate_hits: Dict[str, SkillHit]) -> dict:
    return {
        "matched_required": [n for n in profile.required if n in candidate_hits],
        "missing_required": [n for n in profile.required if n not in candidate_hits],
        "matched_preferred": [n for n in profile.preferred if n in candidate_hits],
        "missing_preferred": [n for n in profile.preferred if n not in candidate_hits],
    }


def term_coverage(profile: JobProfile, resume_text: str) -> Tuple[float, List[str], List[str]]:
    """Share of the job description's emphasised terms (weighted) present in the resume."""
    if not profile.terms:
        return 0.0, [], []
    present = set(tokenize(resume_text))
    total = sum(profile.terms.values())
    found = [t for t in profile.terms if t in present]
    missing = [t for t in profile.terms if t not in present]
    return sum(profile.terms[t] for t in found) / total, found, missing
