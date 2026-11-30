"""Local text extraction for PDF, DOCX, TXT and MD resumes.

Everything happens in memory: no temporary files are written and nothing is sent
over the network. Failures are reported per document and never abort a batch.
"""
from __future__ import annotations

import html
import io
import logging
import re
import zipfile
from typing import Tuple

from .models import Document, STATUS_ERROR, STATUS_LOW_TEXT, STATUS_NO_TEXT, STATUS_OK
from .validation import MAX_DOCX_XML_BYTES, MAX_PAGES, MAX_TEXT_CHARS, check_file_bytes, file_extension, safe_display_name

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
