"""Typed data structures shared across the TalentRank engine."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

ENGINE_VERSION = "1.0.0"

# Extraction status values
STATUS_OK = "ok"
STATUS_LOW_TEXT = "low_text"          # some text, but suspiciously little
STATUS_NO_TEXT = "no_text"            # empty or image-only (scanned) document
STATUS_ERROR = "error"                # unreadable / invalid / rejected


@dataclass
class Document:
    """A candidate document after extraction. ``text`` never leaves the engine."""

    candidate_id: str
    display_name: str
    text: str = ""
    pages: int = 0
    file_type: str = ""
    status: str = STATUS_OK
    warnings: List[str] = field(default_factory=list)
    error: Optional[str] = None


@dataclass
class SkillHit:
    """A skill found in a specific text, with the line(s) that prove it."""

    name: str
    category: str
    evidence: List[str] = field(default_factory=list)


@dataclass
class JobProfile:
    """Structured view of a job description."""

    required: List[str] = field(default_factory=list)
    preferred: List[str] = field(default_factory=list)
    categories: Dict[str, str] = field(default_factory=dict)
    min_years: Optional[float] = None
    education_level: Optional[int] = None
    education_label: Optional[str] = None
    education_flexible: bool = False
    terms: Dict[str, float] = field(default_factory=dict)
    fairness_warnings: List[str] = field(default_factory=list)
    source: str = "auto"  # "auto" (parsed) or "explicit" (caller supplied lists)


@dataclass
class ScoringConfig:
    """Weights are relative; inapplicable components are dropped and the rest renormalised."""

    weights: Dict[str, float] = field(default_factory=lambda: {
        "required_skills": 0.50,
        "preferred_skills": 0.15,
        "jd_term_coverage": 0.20,
        "experience": 0.10,
        "education": 0.05,
        "semantic_similarity": 0.0,
    })
    redact_contact_info: bool = True
    anonymize: bool = False
    max_evidence_per_skill: int = 2

    def validate(self) -> None:
        for key, value in self.weights.items():
            if not isinstance(value, (int, float)) or value < 0:
                raise ValueError(f"weight '{key}' must be a non-negative number")
        if sum(self.weights.values()) <= 0:
            raise ValueError("at least one weight must be positive")
