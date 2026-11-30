"""Input validation and resource limits."""
from __future__ import annotations

import os
import re
import unicodedata
from typing import List, Optional, Tuple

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
