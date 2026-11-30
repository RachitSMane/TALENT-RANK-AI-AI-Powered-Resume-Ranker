# TalentRank 1.0.0: Pre-flight check of resumes and job description (prints counts only, never resume text).
# Self-contained script generated from the talentrank/ package by tools/build_skill.py.
# Runs locally: no network access, no telemetry, no temporary files.
# Copyright (c) 2026 Rachit S Mane. All rights reserved. Offered to individual buyers through
# Agensi; buyer use is governed by Agensi's Terms of Service (see LICENSE).
# Requires Python 3.10+ (tested on 3.13); PDF input additionally requires the pypdf package.
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional
import os
import re
import unicodedata
from typing import List, Optional, Tuple
import html
import io
import logging
import zipfile
from typing import Tuple
import argparse
import json
import sys
from typing import List, Optional


# ---- talentrank/models.py ------------------------------------------------------

# Typed data structures shared across the TalentRank engine.

ENGINE_VERSION = "1.0.0"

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


# ---- talentrank/validation.py --------------------------------------------------

# Input validation and resource limits.

ALLOWED_EXTENSIONS = (".pdf", ".docx", ".txt", ".md")

MAX_FILE_BYTES = 10 * 1024 * 1024        # 10 MB per resume

MAX_PAGES = 20                           # pages read per PDF

MAX_FILES = 200                          # resumes per run

MAX_TEXT_CHARS = 200_000                 # characters kept per resume

MAX_JD_CHARS = 50_000

MIN_JD_CHARS = 30

MAX_DOCX_XML_BYTES = 30 * 1024 * 1024    # zip-bomb guard for DOCX

_MAGIC = {".pdf": b"%PDF-", ".docx": b"PK\x03\x04"}

class ValidationError(ValueError):
    """Raised for invalid user input; message is safe to show to users."""

def safe_display_name(filename: str, max_len: int = 120) -> str:
    """Strip directories, control characters and spreadsheet-formula prefixes."""
    name = os.path.basename(str(filename).replace("\\", "/")) or "unnamed"
    name = unicodedata.normalize("NFKC", name)
    name = "".join(ch for ch in name if ch.isprintable() and ch not in "<>\"'`")
    name = name.strip().lstrip("=+-@\t\r") or "unnamed"
    return name[:max_len]

def file_extension(filename: str) -> str:
    return os.path.splitext(str(filename).lower())[1]

def check_file_bytes(filename: str, data: bytes) -> Optional[str]:
    """Return an error message if the file must be rejected, else ``None``."""
    ext = file_extension(filename)
    if ext not in ALLOWED_EXTENSIONS:
        return f"unsupported file type '{ext or 'none'}' (allowed: {', '.join(ALLOWED_EXTENSIONS)})"
    if len(data) == 0:
        return "file is empty"
    if len(data) > MAX_FILE_BYTES:
        return f"file exceeds the {MAX_FILE_BYTES // (1024 * 1024)} MB limit"
    magic = _MAGIC.get(ext)
    if magic and not data[:1024].lstrip().startswith(magic):
        return f"file content does not look like a valid {ext} file"
    return None

def read_file_limited(path: str) -> Tuple[str, bytes]:
    """Read a local file with size checks. Returns (display filename, bytes)."""
    if not os.path.isfile(path):
        raise ValidationError(f"not a file: {safe_display_name(path)}")
    size = os.path.getsize(path)
    if size > MAX_FILE_BYTES:
        raise ValidationError(f"{safe_display_name(path)}: file exceeds size limit")
    with open(path, "rb") as handle:
        data = handle.read(MAX_FILE_BYTES + 1)
    return os.path.basename(path), data

def collect_resume_paths(inputs: List[str]) -> List[str]:
    """Expand directories (non-recursive) into supported files, sorted for reproducibility."""
    paths = []
    for item in inputs:
        if os.path.isdir(item):
            for name in sorted(os.listdir(item)):
                full = os.path.join(item, name)
                if os.path.isfile(full) and file_extension(name) in ALLOWED_EXTENSIONS:
                    paths.append(full)
        else:
            paths.append(item)
    return paths

def validate_job_description(text: Optional[str]) -> str:
    if text is None or not str(text).strip():
        raise ValidationError("a job description is required")
    text = str(text).replace("\x00", " ").strip()
    if len(text) < MIN_JD_CHARS:
        raise ValidationError(f"job description is too short (minimum {MIN_JD_CHARS} characters)")
    if len(text) > MAX_JD_CHARS:
        raise ValidationError(f"job description is too long (maximum {MAX_JD_CHARS} characters)")
    return text

def validate_file_count(count: int) -> None:
    if count <= 0:
        raise ValidationError("at least one resume is required")
    if count > MAX_FILES:
        raise ValidationError(f"too many resumes (maximum {MAX_FILES} per run)")

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

_PHONE = re.compile(r"(?<![\w])(?:\+?\d[\d\s().-]{7,}\d)(?![\w])")

_URL = re.compile(r"(?:https?://|www\.)\S+|linkedin\.com/\S+|github\.com/\S+", re.I)

def redact_contact_info(text: str) -> str:
    """Mask e-mail addresses, phone numbers and profile URLs in a snippet."""
    text = _EMAIL.sub("[email]", text)
    text = _URL.sub("[link]", text)
    return _PHONE.sub(lambda m: m.group(0) if _looks_like_year_range(m.group(0)) else "[phone]", text)

def _looks_like_year_range(value: str) -> bool:
    digits = re.findall(r"\d+", value)
    return all(len(d) == 4 and 1950 <= int(d) <= 2100 for d in digits)


# ---- talentrank/extractor.py ---------------------------------------------------

# Local text extraction for PDF, DOCX, TXT and MD resumes.

MIN_TEXT_CHARS = 80              # below this a document is treated as having no usable text

LOW_TEXT_CHARS_PER_PAGE = 150    # below this average we warn that extraction may be partial

OCR_HINT = ("no extractable text: the file is probably scanned or image-only. Run OCR locally "
            "(for example `ocrmypdf input.pdf output.pdf`) or supply the resume as .txt, then retry")

def _pdf_text(data: bytes) -> Tuple[str, int, list]:
    """Return (text, total_pages, warnings). Raises on unreadable PDFs."""
    warnings = []
    try:
        from pypdf import PdfReader  # pure-Python; the only PDF backend
    except ImportError:
        raise RuntimeError("PDF support needs the 'pypdf' package: pip install pypdf")
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    reader = PdfReader(io.BytesIO(data), strict=False)
    if reader.is_encrypted:
        try:
            if not reader.decrypt(""):
                raise ValueError("encrypted")
        except Exception:
            raise PermissionError("PDF is password-protected; remove the password and retry")
    total = len(reader.pages)
    parts = []
    for index in range(min(total, MAX_PAGES)):
        parts.append(reader.pages[index].extract_text() or "")
    if total > MAX_PAGES:
        warnings.append(f"only the first {MAX_PAGES} of {total} pages were read")
    return "\n".join(parts), total, warnings

def _docx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        try:
            info = archive.getinfo("word/document.xml")
        except KeyError:
            raise ValueError("DOCX file has no document body")
        if info.file_size > MAX_DOCX_XML_BYTES:
            raise ValueError("DOCX document body is too large")
        xml = archive.read(info).decode("utf-8", errors="replace")
    xml = re.sub(r"</w:p>|<w:br\s*/>|<w:cr\s*/>", "\n", xml)
    xml = re.sub(r"<w:tab\s*/>", "\t", xml)
    return html.unescape(re.sub(r"<[^>]+>", "", xml))

def _plain_text(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    return data.decode("utf-8-sig", errors="replace")

def extract_document(filename: str, data: bytes, candidate_id: str) -> Document:
    """Extract text from one file. Never raises; problems are recorded on the Document."""
    doc = Document(candidate_id=candidate_id, display_name=safe_display_name(filename))
    doc.file_type = file_extension(filename).lstrip(".")
    problem = check_file_bytes(filename, data)
    if problem:
        doc.status, doc.error = STATUS_ERROR, problem
        return doc
    try:
        if doc.file_type == "pdf":
            text, doc.pages, extra = _pdf_text(data)
            doc.warnings.extend(extra)
        elif doc.file_type == "docx":
            text, doc.pages = _docx_text(data), 0
        else:
            text, doc.pages = _plain_text(data), 0
    except PermissionError as exc:
        doc.status, doc.error = STATUS_ERROR, str(exc)
        return doc
    except RuntimeError as exc:
        doc.status, doc.error = STATUS_ERROR, str(exc)
        return doc
    except Exception:
        # Deliberately generic: library internals may echo document bytes.
        doc.status, doc.error = STATUS_ERROR, f"could not read this {doc.file_type.upper()} file (corrupted or unsupported structure)"
        return doc

    text = text.replace("\x00", " ")
    if len(text) > MAX_TEXT_CHARS:
        text = text[:MAX_TEXT_CHARS]
        doc.warnings.append(f"text truncated to {MAX_TEXT_CHARS} characters")
    doc.text = text
    visible = len(re.sub(r"\s+", "", text))
    if visible < MIN_TEXT_CHARS:
        doc.status = STATUS_NO_TEXT
        doc.error = OCR_HINT if doc.file_type == "pdf" else "document contains little or no text"
    elif doc.pages and visible / min(doc.pages, MAX_PAGES) < LOW_TEXT_CHARS_PER_PAGE:
        doc.status = STATUS_LOW_TEXT
        doc.warnings.append("very little text per page: some pages may be scanned images, so results may be incomplete")
    else:
        doc.status = STATUS_OK
    return doc


# ---- talentrank/validate_cli.py ------------------------------------------------

# Pre-flight check: are the inputs readable? Prints JSON with counts only, never resume text.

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


if __name__ == "__main__":
    sys.exit(validate_main())
