"""Command-line interface: ``python -m talentrank --job job.md resumes/``."""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from typing import List, Optional

from .engine import evaluate_paths
from .models import ScoringConfig
from .reporting import render_csv, render_html, render_markdown
from .taxonomy import load_custom_taxonomy
from .validation import ValidationError, collect_resume_paths


def _split_list(value: Optional[str]) -> Optional[List[str]]:
    if not value:
        return None
    return [part.strip() for part in value.split(",") if part.strip()]


def _parse_weights(value: Optional[str], config: ScoringConfig) -> None:
    if not value:
        return
    for pair in value.split(","):
        key, _, number = pair.partition("=")
        key = key.strip()
        if key not in config.weights:
            raise ValidationError(f"unknown weight '{key}' (valid: {', '.join(config.weights)})")
        try:
            config.weights[key] = float(number)
        except ValueError:
            raise ValidationError(f"weight for '{key}' must be a number")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="talentrank", description="Rank resumes against a job description, locally and explainably.")
    p.add_argument("resumes", nargs="+", help="resume files (.pdf .docx .txt .md) and/or folders containing them")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--job", help="path to a job description text/markdown file")
    src.add_argument("--job-text", help="job description passed inline")
    p.add_argument("--required", help="comma-separated required skills (overrides automatic detection)")
    p.add_argument("--preferred", help="comma-separated preferred skills")
    p.add_argument("--weights", help="e.g. required_skills=0.6,jd_term_coverage=0.1")
    p.add_argument("--taxonomy", help="custom taxonomy JSON file (extends the default)")
    p.add_argument("--anonymize", action="store_true", help="label candidates 'Candidate 01'... instead of file names")
    p.add_argument("--no-redact", action="store_true", help="keep e-mails/phones in evidence snippets (default: redacted)")
    p.add_argument("--reference-date", help="YYYY-MM-DD used for 'present' in date ranges (default: today)")
    p.add_argument("--format", choices=["json", "md", "csv", "html"], default="json")
    p.add_argument("--top", type=int, help="limit report to the top N candidates (md/html)")
    p.add_argument("--output", help="write the result to this file instead of stdout")
    return p


def _read_job(args) -> str:
    if args.job_text is not None:
        return args.job_text
    if not os.path.isfile(args.job):
        raise ValidationError("job description file not found")
    with open(args.job, "r", encoding="utf-8", errors="replace") as handle:
        return handle.read(200_000)


def run(argv: Optional[List[str]] = None, extra_kwargs: Optional[dict] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = ScoringConfig(anonymize=args.anonymize, redact_contact_info=not args.no_redact)
        _parse_weights(args.weights, config)
        ref = date.fromisoformat(args.reference_date) if args.reference_date else None
        taxonomy = load_custom_taxonomy(args.taxonomy) if args.taxonomy else None
        result = evaluate_paths(_read_job(args), collect_resume_paths(args.resumes),
                                required=_split_list(args.required), preferred=_split_list(args.preferred),
                                taxonomy=taxonomy, config=config, reference_date=ref, **(extra_kwargs or {}))
    except (ValidationError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    if args.format == "md":
        output = render_markdown(result, top=args.top)
    elif args.format == "csv":
        output = render_csv(result)
    elif args.format == "html":
        output = render_html(result, top=args.top)
    else:
        output = json.dumps(result, indent=2, ensure_ascii=False)
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="") as handle:
            handle.write(output)
        print(json.dumps({"written": args.output, "evaluated": result["summary"]["evaluated"],
                          "not_evaluated": result["summary"]["not_evaluated"]}))
    else:
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except AttributeError:
            pass
        print(output)
    return 0


def main() -> None:
    sys.exit(run())
