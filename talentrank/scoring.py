"""Transparent weighted scoring.

score = 100 * sum(w_i * c_i) / sum(w_i)   over applicable components i

Every component c_i is a coverage ratio in [0, 1], so the score is bounded in
[0, 100] by construction. A component is *not applicable* when the job
description gives nothing to measure it against (e.g. no years of experience
stated); it is then left out and the remaining weights are renormalised, so
candidates are never penalised for gaps in the job description.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from .models import JobProfile

COMPONENT_LABELS = {
    "required_skills": "Required skills coverage",
    "preferred_skills": "Preferred skills coverage",
    "jd_term_coverage": "Job-description term coverage",
    "experience": "Years of experience vs. requirement",
    "education": "Education vs. requirement",
    "semantic_similarity": "Semantic similarity (optional local model)",
}


def _ratio(part: int, whole: int) -> Optional[float]:
    return part / whole if whole else None


def compute_components(profile: JobProfile, skills: dict, term_cov: float, experience: dict,
                       education_level: Optional[int], semantic: Optional[float] = None) -> Dict[str, Optional[float]]:
    """Raw component values in [0, 1]; ``None`` means not applicable."""
    components: Dict[str, Optional[float]] = {
        "required_skills": _ratio(len(skills["matched_required"]), len(profile.required)),
        "preferred_skills": _ratio(len(skills["matched_preferred"]), len(profile.preferred)),
        "jd_term_coverage": term_cov if profile.terms else None,
        "experience": None,
        "education": None,
        "semantic_similarity": None if semantic is None else max(0.0, min(1.0, semantic)),
    }
    if profile.min_years:
        years = experience.get("years") or 0.0
        components["experience"] = min(1.0, years / profile.min_years)
    if profile.education_level and not profile.education_flexible:
        components["education"] = 1.0 if (education_level or 0) >= profile.education_level else 0.0
    return components


def combine(components: Dict[str, Optional[float]], weights: Dict[str, float]) -> Dict[str, object]:
    """Weighted, renormalised combination. Returns score and per-component breakdown."""
    applicable = {k: v for k, v in components.items() if v is not None and weights.get(k, 0) > 0}
    total_weight = sum(weights[k] for k in applicable)
    breakdown = {}
    score = 0.0
    for key, value in components.items():
        if key not in applicable:
            breakdown[key] = {"label": COMPONENT_LABELS.get(key, key), "applicable": False,
                              "value": None, "weight": 0.0, "points": 0.0}
            continue
        share = weights[key] / total_weight
        points = 100.0 * share * value
        score += points
        breakdown[key] = {"label": COMPONENT_LABELS.get(key, key), "applicable": True,
                          "value": round(100.0 * value, 1), "weight": round(share, 4), "points": round(points, 2)}
    score = max(0.0, min(100.0, score)) if total_weight else 0.0
    return {"score": round(score, 1), "breakdown": breakdown}


def rank(candidates: List[dict]) -> List[dict]:
    """Deterministic ordering: score, then required coverage, then name; ties are labelled."""
    def key(c: dict):
        req = c["components"]["required_skills"]["value"] or 0.0
        return (-c["score"], -req, c["name"].lower(), c["candidate_id"])

    ordered = sorted(candidates, key=key)
    for position, cand in enumerate(ordered, start=1):
        cand["rank"] = position
        cand["tied_with"] = [o["name"] for o in ordered if o is not cand and o["score"] == cand["score"]]
    return ordered
