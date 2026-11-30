"""Fairness safeguards.

The engine never reads, infers or scores protected characteristics. This module
(1) flags job-description language that references protected characteristics
or common proxies, and (2) excludes that language from scoring so it cannot
influence any candidate's score.
"""
from __future__ import annotations

import re
from typing import List, Set, Tuple

from .preprocessing import tokenize

DISCLAIMER = (
    "TalentRank is a screening aid, not a hiring decision. Scores measure how much evidence of the "
    "job's stated requirements appears in each resume's text; they are not calibrated probabilities "
    "of job success and they cannot assess soft skills, potential, or anything the resume does not say. "
    "A qualified person must review every candidate, especially low scorers and documents that could "
    "not be read. Do not use scores as the sole basis for rejecting anyone."
)

_FLAGS: List[Tuple[str, str]] = [
    ("age", r"\b(?:young|youthful|recent graduates? only|digital natives?|max(?:imum)? age|age limit|"
            r"under \d{2}(?: years)?(?: of age| old)?|aged? (?:between )?\d{2}\s*(?:-|to)\s*\d{2}|\d{2}\s*(?:-|to)\s*\d{2} years old|"
            r"overqualified|retirees?)\b"),
    ("gender", r"\b(?:male|female|males|females|men only|women only|gentlemen|ladies|he or she|"
               r"salesman|chairman|manpower|guys)\b"),
    ("family / marital status", r"\b(?:married|unmarried|single (?:candidates?|applicants?|status)|pregnan\w*|maternity|no children|marital status)\b"),
    ("religion", r"\b(?:christian|muslim|hindu|jewish|sikh|buddhist|religion|religious)\b"),
    ("race / ethnicity / national origin", r"\b(?:race(?!\s+conditions?)|racial|ethnicity|ethnic|caucasian|nationality|national origin|"
                                           r"native (?:english )?speakers?|mother tongue)\b"),
    ("disability / health", r"\b(?:able-bodied|physically fit|no disabilit\w+|good health|free of (?:any )?disabilit\w+)\b"),
    ("appearance", r"\b(?:photo required|attach (?:a |your )?photo|headshot|good[- ]looking|attractive appearance)\b"),
    ("citizenship", r"\b(?:citizens? only|citizenship)\b"),
]
_COMPILED = [(label, re.compile(pattern, re.I)) for label, pattern in _FLAGS]

_NOTES = {
    "citizenship": "may be lawful (e.g. security clearance, work authorisation) but confirm it is a genuine legal requirement",
    "age": "age and age proxies are protected in many jurisdictions",
}


def scan_job_description(text: str) -> Tuple[List[str], Set[str]]:
    """Return (warnings, term tokens to exclude from term scoring).

    Every term in a flagged sentence is excluded (not just the matched phrase), so
    companion words such as "energetic" in "young, energetic male" cannot score either.
    Skill detection is unaffected: a skill named in such a sentence is still a skill.
    """
    warnings, excluded = [], set()
    for label, pattern in _COMPILED:
        found = sorted({m.group(0).lower() for m in pattern.finditer(text)})
        if not found:
            continue
        note = _NOTES.get(label, "this is a protected characteristic in many jurisdictions")
        warnings.append(f"Job description references {label} ({', '.join(found[:5])}): {note}. "
                        "The sentence containing it was excluded from term scoring; consider removing it from the posting.")
    if warnings:
        for clause in re.split(r"[\n.;!?]+", text):
            if any(pattern.search(clause) for _label, pattern in _COMPILED):
                excluded.update(tokenize(clause))
    return warnings, excluded
