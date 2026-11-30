"""Evidence-based extraction of skills, certifications, education and experience.

A skill is only ever reported for a text if one of its aliases occurs in *that*
text; every hit carries the line(s) it was found on. Nothing is inferred.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Dict, Iterable, List, Optional, Tuple

from .models import SkillHit
from .validation import redact_contact_info

# Technology-aware boundaries: "java" must not match inside "javascript",
# "sql" not inside "mysql", "js" not inside "node.js", "c" not inside "c++".
_LEFT = r"(?<![a-z0-9_+#.])"
_RIGHT = r"(?![a-z0-9_+#]|\.[a-z0-9])"

CompiledSkill = Tuple[str, str, "re.Pattern[str]"]


def _alias_pattern(alias: str) -> str:
    if alias.startswith("re:"):
        return alias[3:]
    return r"\s+".join(re.escape(part) for part in alias.lower().split())


def compile_taxonomy(entries: Iterable[Tuple[str, str, List[str]]]) -> List[CompiledSkill]:
    compiled = []
    for name, category, aliases in entries:
        ordered = sorted(set(aliases), key=len, reverse=True)
        body = "|".join(_alias_pattern(a) for a in ordered)
        compiled.append((name, category, re.compile(f"{_LEFT}(?:{body}){_RIGHT}", re.I | re.M)))
    return compiled


def _snippet(line: str, redact: bool, limit: int = 180) -> str:
    line = line.strip()
    if len(line) > limit:
        line = line[: limit - 3].rstrip() + "..."
    return redact_contact_info(line) if redact else line


def extract_skills(lines: List[str], compiled: List[CompiledSkill], max_evidence: int = 2,
                   redact: bool = True) -> Dict[str, SkillHit]:
    """Return {skill name: SkillHit} for skills present in ``lines``."""
    full = "\n".join(lines)
    hits: Dict[str, SkillHit] = {}
    for name, category, pattern in compiled:
        if not pattern.search(full):
            continue
        hit = SkillHit(name=name, category=category)
        for line in lines:
            if pattern.search(line):
                if len(hit.evidence) < max_evidence:
                    hit.evidence.append(_snippet(line, redact))
                else:
                    break
        hits[name] = hit
    return hits


# ---------------------------------------------------------------- education
EDUCATION_LEVELS = {1: "Associate degree / diploma", 2: "Bachelor's degree", 3: "Master's degree", 4: "Doctorate"}
_EDU_PATTERNS = [
    (4, r"\bph\.?\s?d\b|\bdoctorate\b|\bdoctor of philosophy\b"),
    (3, r"\bmaster'?s\b|\bmasters?\s+(?:of|in|degree)\b|\bm\.\s?s\.?(?=[\s,]|$)|\bms\s+in\b|\bm\.?\s?sc\b|"
        r"\bm\.?\s?tech\b|\bmba\b|\bm\.?\s?eng\b|\bmca\b|\bpost\s?graduate\b"),
    (2, r"\bbachelor'?s?\b|\bb\.?\s?tech\b|\bb\.\s?e\.?(?=[\s,]|$)|\bb\.?\s?sc\b|\bb\.\s?s\.?(?=[\s,]|$)|\bbs\s+in\b|"
        r"\bb\.\s?a\.?(?=[\s,]|$)|\bba\s+in\b|\bbca\b|\bundergraduate degree\b|\bb\.?\s?eng\b"),
    (1, r"\bassociate'?s?\s+degree\b|\bdiploma\b"),
]
_EDU_COMPILED = [(level, re.compile(pattern, re.I)) for level, pattern in _EDU_PATTERNS]


def detect_education(lines: List[str], redact: bool = True) -> Tuple[Optional[int], List[str]]:
    """Highest degree level mentioned, with evidence lines."""
    best, evidence = None, []
    for line in lines:
        for level, pattern in _EDU_COMPILED:
            if pattern.search(line):
                if best is None or level > best:
                    best, evidence = level, [_snippet(line, redact)]
                elif level == best and len(evidence) < 2:
                    evidence.append(_snippet(line, redact))
                break
    return best, evidence


# ---------------------------------------------------------------- experience
_YEARS_STATED = re.compile(
    r"(\d{1,2}(?:\.\d+)?)\s*\+?\s*(?:(?:-|to)\s*\d{1,2}\s*\+?\s*)?(?:years?|yrs?)\b(?:\s+of)?"
    r"(?:\s+[a-z/+#.-]+){0,4}?\s+(?:experience|exp)\b", re.I)
_YEARS_MIN = re.compile(r"(?:minimum|at least|min\.?)\s+(?:of\s+)?(\d{1,2})\s*\+?\s*(?:years?|yrs?)", re.I)
_MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
_MONTH_RX = r"(?:(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s*,?\s*)?"
_RANGE = re.compile(
    _MONTH_RX + r"((?:19|20)\d{2})\s*(?:-|to|until)\s*" + _MONTH_RX + r"((?:19|20)\d{2}|present|current|now|date|today)",
    re.I)
_EDU_LINE = re.compile(r"universit|college|school|institute|bachelor|master|b\.?\s?tech|degree|gpa|cgpa|"
                       r"coursework|graduat|\bclass of\b|semester|academy", re.I)


def required_years(text: str) -> Optional[float]:
    """Minimum years of experience a job description asks for (lower bound of ranges)."""
    values = [float(m.group(1)) for m in _YEARS_STATED.finditer(text)]
    values += [float(m.group(1)) for m in _YEARS_MIN.finditer(text)]
    values = [v for v in values if 0 < v <= 40]
    return max(values) if values else None


def detect_experience(lines: List[str], reference: date, redact: bool = True) -> dict:
    """Years of experience from explicit statements and work-history date ranges.

    Date ranges on lines that look like education are ignored; overlapping
    ranges are merged so concurrent jobs are not double counted.
    """
    stated, stated_ev = 0.0, []
    intervals: List[Tuple[int, int]] = []
    range_ev: List[str] = []
    ref_month = reference.year * 12 + reference.month - 1
    for line in lines:
        for m in _YEARS_STATED.finditer(line):
            value = float(m.group(1))
            if 0 < value <= 50 and value > stated:
                stated, stated_ev = value, [_snippet(line, redact)]
        if _EDU_LINE.search(line):
            continue
        for m in _RANGE.finditer(line):
            m1, y1, m2, y2 = m.groups()
            start = int(y1) * 12 + (_month_index(m1) if m1 else 0)
            if y2.isdigit():
                end = int(y2) * 12 + (_month_index(m2) if m2 else 11)
            else:
                end = ref_month - 1  # "present": count months completed before the reference month
            end = min(end, ref_month - 1)
            if 0 <= end - start <= 50 * 12:
                intervals.append((start, end))
                if len(range_ev) < 3:
                    range_ev.append(_snippet(line, redact))
    months = _merged_months(intervals)
    from_ranges = round(months / 12.0, 1)
    if stated >= from_ranges and stated > 0:
        return {"years": stated, "basis": "stated in resume", "evidence": stated_ev}
    if from_ranges > 0:
        return {"years": from_ranges, "basis": "estimated from work-history date ranges", "evidence": range_ev}
    return {"years": None, "basis": "not detected", "evidence": []}


def _month_index(token: str) -> int:
    token = token.lower()[:3]
    return _MONTHS.index(token) if token in _MONTHS else 0


def _merged_months(intervals: List[Tuple[int, int]]) -> int:
    total, current = 0, None
    for start, end in sorted(intervals):
        if current is None or start > current[1]:
            if current:
                total += current[1] - current[0] + 1
            current = [start, end]
        else:
            current[1] = max(current[1], end)
    if current:
        total += current[1] - current[0] + 1
    return total
