# TalentRank 1.0.0: Render a TalentRank JSON result as Markdown/CSV/HTML, with optional candidate comparisons.
# Self-contained script generated from the talentrank/ package by tools/build_skill.py.
# Runs locally: no network access, no telemetry, no temporary files.
# Copyright (c) 2026 Rachit S Mane. All rights reserved. Offered to individual buyers through
# Agensi; buyer use is governed by Agensi's Terms of Service (see LICENSE).
# Requires Python 3.10+ (tested on 3.13); PDF input additionally requires the pypdf package.
from __future__ import annotations

import csv
import html
import io
from typing import List, Optional
from typing import List
import argparse
import json
import sys


# ---- talentrank/reporting.py ---------------------------------------------------

# Report renderers: Markdown, CSV and HTML, from the engine's JSON result.

def _md(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").strip()

def _skills(items: list) -> str:
    names = [i["skill"] if isinstance(i, dict) else i for i in items]
    return ", ".join(names) if names else "none"

def render_markdown(result: dict, top: Optional[int] = None, comparisons: Optional[List[dict]] = None) -> str:
    job, cands = result["job"], result["candidates"][: top or None]
    out = ["# Candidate Evaluation Report", "",
           f"_Generated locally by TalentRank {result['engine_version']} (reference date {result['reference_date']})._", "",
           f"> **Important:** {result['disclaimer']}", "", "## Job requirements analysed", "",
           f"- **Required skills** ({job['requirement_source']}): {_skills(job['required_skills'])}",
           f"- **Preferred skills:** {_skills(job['preferred_skills'])}",
           f"- **Minimum experience:** {format(job['min_years_experience'], 'g') + '+ years' if job['min_years_experience'] else 'not specified'}"]
    edu = job.get("education_requirement")
    out.append(f"- **Education:** {edu['label'] + (' (or equivalent experience)' if edu['flexible'] else '') if edu else 'not specified'}")
    for warning in job.get("fairness_warnings", []):
        out.append(f"- **Warning:** {warning}")
    summary = result["summary"]
    out += ["", "## Ranking", "",
            f"{summary['evaluated']} of {summary['submitted']} resumes evaluated.", "",
            "| Rank | Candidate | Score | Required skills | Missing required | Confidence |",
            "|---:|---|---:|---|---|---|"]
    for c in cands:
        req_total = len(job["required_skills"])
        tie = " (tie)" if c.get("tied_with") else ""
        out.append(f"| {c['rank']}{tie} | {_md(c['name'])} | {c['score']:.1f} | "
                   f"{len(c['matched_required'])}/{req_total} | {_md(', '.join(c['missing_required']) or '-')} | {c['confidence']} |")
    if job["required_skills"] and cands:
        out += ["", "## Required-skill matrix", "",
                "| Skill | " + " | ".join(_md(c["name"]) for c in cands) + " |",
                "|---|" + "---|" * len(cands)]
        for skill in job["required_skills"] + job["preferred_skills"]:
            kind = "" if skill in job["required_skills"] else " _(preferred)_"
            marks = []
            for c in cands:
                have = {m["skill"] for m in c["matched_required"] + c["matched_preferred"]}
                marks.append("yes" if skill in have else "NO")
            out.append(f"| {_md(skill)}{kind} | " + " | ".join(marks) + " |")
    for c in cands:
        out += ["", f"## {c['rank']}. {_md(c['name'])}: {c['score']:.1f}/100", "", c["explanation"], ""]
        if c["strengths"]:
            out += ["**Strengths**", ""] + [f"- {_md(s)}" for s in c["strengths"]] + [""]
        if c["gaps"]:
            out += ["**Potential gaps**", ""] + [f"- {_md(g)}" for g in c["gaps"]] + [""]
        evidence = [m for m in c["matched_required"] + c["matched_preferred"] if m["evidence"]]
        if evidence:
            out += ["**Evidence from the resume**", ""]
            out += [f"- *{_md(m['skill'])}*: \"{_md(m['evidence'][0])}\"" for m in evidence[:8]] + [""]
        if c["other_skills"]:
            out.append("**Other skills found:** " + "; ".join(f"{k}: {', '.join(v)}" for k, v in c["other_skills"].items()))
            out.append("")
        out += ["**Limitations**", ""] + [f"- {_md(l)}" for l in c["limitations"]]
    for comp in comparisons or []:
        out += ["", f"## Comparison: {_md(comp['a'])} vs {_md(comp['b'])}", "", comp["headline"], ""]
        out += [f"- {_md(r)}" for r in comp["reasons"]] or ["- No material differences."]
    if result["not_evaluated"]:
        out += ["", "## Not evaluated (needs manual review)", ""]
        out += [f"- **{_md(s['name'])}**: {_md(s['reason'])}" for s in result["not_evaluated"]]
    out += ["", "## Methodology", "", result["methodology"], "",
            "Weights: " + ", ".join(f"{k} {v}" for k, v in result["weights"].items() if v), ""]
    return "\n".join(out)

def _csv_safe(value: object) -> str:
    text = str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text

def render_csv(result: dict) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["rank", "candidate", "score", "confidence", "matched_required", "missing_required",
                     "matched_preferred", "missing_preferred", "experience_years", "education", "explanation"])
    for c in result["candidates"]:
        writer.writerow([_csv_safe(v) for v in (
            c["rank"], c["name"], f"{c['score']:.1f}", c["confidence"],
            "; ".join(m["skill"] for m in c["matched_required"]), "; ".join(c["missing_required"]),
            "; ".join(m["skill"] for m in c["matched_preferred"]), "; ".join(c["missing_preferred"]),
            c["experience"]["years"] if c["experience"]["years"] is not None else "",
            c["education"]["highest"] or "", c["explanation"])])
    for s in result["not_evaluated"]:
        writer.writerow([_csv_safe(v) for v in ("", s["name"], "", "", "", "", "", "", "", "", f"NOT EVALUATED: {s['reason']}")])
    return buffer.getvalue()

def render_html(result: dict, top: Optional[int] = None) -> str:
    e = html.escape
    rows = []
    for c in result["candidates"][: top or None]:
        rows.append(
            f"<tr><td>{c['rank']}</td><td>{e(c['name'])}</td><td>{c['score']:.1f}</td>"
            f"<td>{e(', '.join(m['skill'] for m in c['matched_required']) or '-')}</td>"
            f"<td>{e(', '.join(c['missing_required']) or '-')}</td><td>{e(c['confidence'])}</td>"
            f"<td>{e(c['explanation'])}</td></tr>")
    skipped = "".join(f"<li><b>{e(s['name'])}</b>: {e(str(s['reason']))}</li>" for s in result["not_evaluated"])
    warnings = "".join(f"<li>{e(w)}</li>" for w in result["job"].get("fairness_warnings", []))
    return ("<!doctype html><html><head><meta charset='utf-8'><title>TalentRank report</title>"
            "<style>body{font-family:system-ui,sans-serif;margin:2rem;max-width:1200px}table{border-collapse:collapse;width:100%}"
            "td,th{border:1px solid #ccc;padding:6px;vertical-align:top;text-align:left}.note{background:#fff7e0;padding:1rem}</style>"
            f"</head><body><h1>Candidate Evaluation Report</h1><p class='note'>{e(result['disclaimer'])}</p>"
            f"<p>Required: {e(', '.join(result['job']['required_skills']) or 'none')}<br>"
            f"Preferred: {e(', '.join(result['job']['preferred_skills']) or 'none')}</p>"
            + (f"<h2>Job description warnings</h2><ul>{warnings}</ul>" if warnings else "")
            + "<table><tr><th>Rank</th><th>Candidate</th><th>Score</th><th>Required found</th><th>Required missing</th>"
              "<th>Confidence</th><th>Explanation</th></tr>" + "".join(rows) + "</table>"
            + (f"<h2>Not evaluated</h2><ul>{skipped}</ul>" if skipped else "")
            + f"<h2>Methodology</h2><p>{e(result['methodology'])}</p></body></html>")


# ---- talentrank/explainability.py ----------------------------------------------

# Human-readable explanations built only from extracted evidence.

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


# ---- talentrank/report_cli.py --------------------------------------------------

# Render a saved TalentRank JSON result as Markdown/CSV/HTML, optionally with pairwise comparisons.

def find_candidate(result: dict, ref: str) -> dict:
    """Look a candidate up by name, candidate id (C01) or rank number."""
    ref_l = ref.strip().lower()
    for c in result["candidates"]:
        if ref_l in (c["name"].lower(), c["candidate_id"].lower(), str(c["rank"])):
            return c
    matches = [c for c in result["candidates"] if ref_l in c["name"].lower()]
    if len(matches) == 1:
        return matches[0]
    raise ValueError(f"candidate '{ref}' not found or ambiguous (use a rank number or candidate id)")

def report_main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Render a TalentRank JSON result as a report.")
    parser.add_argument("result_json", help="JSON file written by run_talentrank.py")
    parser.add_argument("--format", choices=["md", "csv", "html", "json"], default="md")
    parser.add_argument("--compare", nargs=2, action="append", metavar=("A", "B"),
                        help="explain why candidate A scored differently from B (name, id or rank); repeatable")
    parser.add_argument("--top", type=int, help="only include the top N candidates")
    parser.add_argument("--output", help="write to this file instead of stdout")
    args = parser.parse_args(argv)
    try:
        with open(args.result_json, "r", encoding="utf-8") as handle:
            result = json.load(handle)
        if result.get("tool") != "TalentRank" or "candidates" not in result:
            raise ValueError("input is not a TalentRank result file")
        comparisons = [compare_candidates(find_candidate(result, a), find_candidate(result, b)) for a, b in args.compare or []]
    except (OSError, ValueError, KeyError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    if args.format == "md":
        output = render_markdown(result, top=args.top, comparisons=comparisons)
    elif args.format == "csv":
        output = render_csv(result)
    elif args.format == "html":
        output = render_html(result, top=args.top)
    else:
        output = json.dumps(comparisons, indent=2, ensure_ascii=False)
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="") as handle:
            handle.write(output)
        print(json.dumps({"written": args.output}))
    else:
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except AttributeError:
            pass
        print(output)
    return 0


if __name__ == "__main__":
    sys.exit(report_main())
