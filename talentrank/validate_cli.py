"""Pre-flight check: are the inputs readable? Prints JSON with counts only, never resume text."""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import List, Optional

from .extractor import extract_document
from .models import STATUS_LOW_TEXT, STATUS_OK
from .validation import ValidationError, collect_resume_paths, read_file_limited, safe_display_name, validate_file_count, validate_job_description


def _pdf_backend() -> Optional[str]:
    try:
        import pypdf
        return "pypdf " + getattr(pypdf, "__version__", "")
    except ImportError:
        return None


def check_inputs(paths: List[str], job_text: Optional[str]) -> dict:
    report = {"python": sys.version.split()[0], "pdf_backend": _pdf_backend(), "job_description": None, "files": []}
    if job_text is not None:
        try:
            report["job_description"] = {"ok": True, "chars": len(validate_job_description(job_text))}
        except ValidationError as exc:
            report["job_description"] = {"ok": False, "error": str(exc)}
    try:
        validate_file_count(len(paths))
        report["file_count_ok"] = True
    except ValidationError as exc:
        report["file_count_ok"], report["file_count_error"] = False, str(exc)
    for index, path in enumerate(paths, start=1):
        try:
            name, data = read_file_limited(path)
        except (ValidationError, OSError) as exc:
            report["files"].append({"name": safe_display_name(path), "status": "error",
                                    "error": str(exc) if isinstance(exc, ValidationError) else "file could not be read"})
            continue
        doc = extract_document(name, data, f"C{index:02d}")
        report["files"].append({"name": doc.display_name, "type": doc.file_type, "status": doc.status,
                                "pages": doc.pages, "chars": len(doc.text), "warnings": doc.warnings, "error": doc.error})
    usable = [f for f in report["files"] if f["status"] in (STATUS_OK, STATUS_LOW_TEXT)]
    needs_pdf = any(f.get("type") == "pdf" for f in report["files"])
    report["usable_files"] = len(usable)
    report["ready"] = bool(usable) and report.get("file_count_ok", False) and \
        (report["job_description"] is None or report["job_description"]["ok"]) and \
        (report["pdf_backend"] is not None or not needs_pdf)
    if needs_pdf and report["pdf_backend"] is None:
        report["action_required"] = "Install the PDF reader: pip install pypdf"
    return report


def validate_main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check resumes and job description before running TalentRank.")
    parser.add_argument("resumes", nargs="+", help="resume files and/or folders")
    parser.add_argument("--job", help="job description file")
    parser.add_argument("--job-text", help="job description passed inline")
    args = parser.parse_args(argv)
    job_text = args.job_text
    if args.job:
        if not os.path.isfile(args.job):
            print(json.dumps({"error": "job description file not found"}))
            return 2
        with open(args.job, "r", encoding="utf-8", errors="replace") as handle:
            job_text = handle.read(200_000)
    report = check_inputs(collect_resume_paths(args.resumes), job_text)
    print(json.dumps(report, indent=2, ensure_ascii=True))
    return 0 if report["ready"] else 1
