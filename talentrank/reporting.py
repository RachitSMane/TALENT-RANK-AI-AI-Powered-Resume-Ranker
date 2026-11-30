"""Report renderers: Markdown, CSV and HTML, from the engine's JSON result."""
from __future__ import annotations

import csv
import html
import io
from typing import List, Optional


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
