"""Render a saved TalentRank JSON result as Markdown/CSV/HTML, optionally with pairwise comparisons."""
from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from .explainability import compare_candidates
from .reporting import render_csv, render_html, render_markdown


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
