"""Human-readable explanations built only from extracted evidence.

Nothing here invents achievements: every statement is derived from the
component values, the matched/missing lists, and quoted resume lines.
"""
from __future__ import annotations

from typing import List

def _join(items: List[str], limit: int = 8) -> str:
    if not items:
        return "none"
    shown = ", ".join(items[:limit])
    return shown + (f" (+{len(items) - limit} more)" if len(items) > limit else "")


def explain_candidate(c: dict, job: dict) -> None:
    """Populate strengths, gaps, explanation, limitations and confidence on candidate ``c``."""
    comp = c["components"]
    req, pref = job["required_skills"], job["preferred_skills"]
    mr = [m["skill"] for m in c["matched_required"]]
    mp = [m["skill"] for m in c["matched_preferred"]]
    strengths, gaps, limits = [], [], list(c.get("extraction_warnings", []))

    if req:
        if mr:
            strengths.append(f"Shows {len(mr)} of {len(req)} required skills: {_join(mr)}")
        if c["missing_required"]:
            gaps.append(f"No evidence of required skill(s): {_join(c['missing_required'])}")
    if pref and mp:
        strengths.append(f"Also shows preferred skill(s): {_join(mp)}")
    if pref and c["missing_preferred"]:
        gaps.append(f"Preferred skill(s) not found: {_join(c['missing_preferred'])}")
    exp = c["experience"]
    if job.get("min_years_experience"):
        need = job["min_years_experience"]
        if exp["years"] is None:
            gaps.append(f"Job asks for {need:g}+ years; no experience duration could be detected in the resume")
            limits.append("Experience duration not detected; verify the work history manually")
        elif exp["years"] >= need:
            strengths.append(f"About {exp['years']:g} years of experience ({exp['basis']}); job asks for {need:g}+")
        else:
            gaps.append(f"About {exp['years']:g} years of experience ({exp['basis']}); job asks for {need:g}+")
    if comp["education"]["applicable"]:
        need = job["education_requirement"]["label"]
        if comp["education"]["value"]:
            strengths.append(f"Meets the education requirement ({need})")
        else:
            gaps.append(f"Education requirement ({need}) not evidenced in the resume")
    if c["certifications"]:
        strengths.append(f"Certifications mentioned: {_join(c['certifications'])}")

    parts = [f"Score {c['score']:.1f}/100."]
    for key in ("required_skills", "preferred_skills", "jd_term_coverage", "experience", "education", "semantic_similarity"):
        item = comp[key]
        if item["applicable"]:
            parts.append(f"{item['label']}: {item['value']:.0f}% x weight {item['weight']:.2f} = {item['points']:.1f} pts.")
    if not req:
        parts.append("No recognised required skills were found in the job description, so the score relies on term coverage; "
                     "pass explicit --required skills for a more reliable ranking.")
    c["strengths"], c["gaps"], c["explanation"] = strengths, gaps, " ".join(parts)

    if c.get("text_chars", 0) < 1200:
        limits.append("Resume text is short; evidence may be incomplete")
    if c.get("status") == "low_text":
        limits.append("Some pages may be images; text extraction may be partial")
    limits.append("Skills are detected from wording only; skills described in other words, or in images, are missed")
    c["limitations"] = limits

    if c.get("status") == "low_text" or not (req or pref):
        c["confidence"] = "low"
    elif len(req) < 3 or c.get("text_chars", 0) < 1200 or c.get("extraction_warnings"):
        c["confidence"] = "medium"
    else:
        c["confidence"] = "high"


def compare_candidates(a: dict, b: dict) -> dict:
    """Explain the score difference between two evaluated candidates, component by component."""
    rows, reasons = [], []
    for key, ca in a["components"].items():
        cb = b["components"][key]
        if not (ca["applicable"] or cb["applicable"]):
            continue
        delta = round(ca["points"] - cb["points"], 2)
        rows.append({"component": ca["label"], "a_points": ca["points"], "b_points": cb["points"], "difference": delta})
    rows.sort(key=lambda r: -abs(r["difference"]))
    a_req = {m["skill"] for m in a["matched_required"]}
    b_req = {m["skill"] for m in b["matched_required"]}
    a_pref = {m["skill"] for m in a["matched_preferred"]}
    b_pref = {m["skill"] for m in b["matched_preferred"]}
    if a_req - b_req:
        reasons.append(f"{a['name']} shows required skill(s) {b['name']} lacks: {_join(sorted(a_req - b_req))}")
    if b_req - a_req:
        reasons.append(f"{b['name']} shows required skill(s) {a['name']} lacks: {_join(sorted(b_req - a_req))}")
    if a_pref - b_pref:
        reasons.append(f"{a['name']} has extra preferred skill(s): {_join(sorted(a_pref - b_pref))}")
    if b_pref - a_pref:
        reasons.append(f"{b['name']} has extra preferred skill(s): {_join(sorted(b_pref - a_pref))}")
    for row in rows:
        if abs(row["difference"]) >= 0.05:
            leader = a["name"] if row["difference"] > 0 else b["name"]
            reasons.append(f"{row['component']}: {leader} +{abs(row['difference']):.1f} pts")
    diff = round(a["score"] - b["score"], 1)
    headline = (f"{a['name']} scored {a['score']:.1f} and {b['name']} scored {b['score']:.1f} "
                f"(difference {diff:+.1f}).")
    return {"a": a["name"], "b": b["name"], "score_difference": diff, "headline": headline,
            "components": rows, "reasons": reasons}
