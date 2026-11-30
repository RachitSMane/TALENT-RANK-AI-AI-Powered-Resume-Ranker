import io

import pytest

from conftest import STRONG_RESUME, make_docx, make_pdf
from talentrank import extractor, validation
from talentrank.extractor import extract_document

LONG_LINE = "Python developer building Django REST APIs with PostgreSQL and Docker for payment systems."


def test_text_pdf_is_extracted():
    doc = extract_document("r.pdf", make_pdf([STRONG_RESUME.splitlines()]), "C01")
    assert doc.status == "ok", doc.error
    assert doc.pages == 1
    assert "Django" in doc.text and "PostgreSQL" in doc.text


def test_multi_page_pdf_and_page_limit(monkeypatch):
    monkeypatch.setattr(extractor, "MAX_PAGES", 2)
    pages = [[LONG_LINE] * 5, [LONG_LINE] * 5, ["SENTINEL_PAGE_THREE"] * 5]
    doc = extract_document("r.pdf", make_pdf(pages), "C01")
    assert doc.pages == 3
    assert "SENTINEL_PAGE_THREE" not in doc.text
    assert any("first 2 of 3 pages" in w for w in doc.warnings)


def test_image_only_pdf_detected_as_no_text():
    doc = extract_document("scan.pdf", make_pdf([[], []]), "C01")
    assert doc.status == "no_text"
    assert "OCR" in doc.error


def test_low_text_pdf_warns():
    pages = [[LONG_LINE] * 3] + [[] for _ in range(5)]
    doc = extract_document("mixed.pdf", make_pdf(pages), "C01")
    assert doc.status == "low_text"
    assert any("scanned" in w for w in doc.warnings)


def test_empty_file_rejected():
    doc = extract_document("empty.pdf", b"", "C01")
    assert doc.status == "error" and "empty" in doc.error


@pytest.mark.parametrize("payload", [
    b"%PDF-1.4\n this is not really a pdf \x00\x01\x02",
    make_pdf([["Python"]])[:120],          # truncated
    b"%PDF-1.7\n" + bytes(range(256)) * 50,  # random bytes
])
def test_corrupted_pdf_does_not_raise(payload):
    doc = extract_document("bad.pdf", payload, "C01")
    assert doc.status in ("error", "no_text")
    assert doc.error


def test_corrupted_error_message_is_generic():
    doc = extract_document("bad.pdf", b"%PDF-1.4\n garbage SECRET_CONTENT", "C01")
    assert "SECRET_CONTENT" not in (doc.error or "")


def test_encrypted_pdf_reported():
    from pypdf import PdfReader, PdfWriter
    writer = PdfWriter()
    for page in PdfReader(io.BytesIO(make_pdf([[LONG_LINE] * 5]))).pages:
        writer.add_page(page)
    writer.encrypt("s3cret-pass")
    buffer = io.BytesIO()
    writer.write(buffer)
    doc = extract_document("locked.pdf", buffer.getvalue(), "C01")
    assert doc.status == "error" and "password" in doc.error


def test_renamed_text_file_fails_signature_check():
    doc = extract_document("fake.pdf", b"Just plain text pretending to be a PDF", "C01")
    assert doc.status == "error" and "valid .pdf" in doc.error


@pytest.mark.parametrize("name", ["virus.exe", "resume.doc", "resume.rtf", "noextension"])
def test_unsupported_types_rejected(name):
    doc = extract_document(name, b"some bytes here", "C01")
    assert doc.status == "error" and "unsupported" in doc.error


def test_oversized_file_rejected(monkeypatch):
    monkeypatch.setattr(validation, "MAX_FILE_BYTES", 100)
    doc = extract_document("big.txt", b"x" * 101, "C01")
    assert doc.status == "error" and "limit" in doc.error


def test_docx_extraction():
    doc = extract_document("r.docx", make_docx(STRONG_RESUME.splitlines()), "C01")
    assert doc.status == "ok"
    assert "Django" in doc.text and "\n" in doc.text


def test_docx_without_body_and_zip_bomb_guard(monkeypatch):
    import zipfile
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("other.xml", "<x/>")
    assert extract_document("r.docx", buffer.getvalue(), "C01").status == "error"
    monkeypatch.setattr(extractor, "MAX_DOCX_XML_BYTES", 50)
    doc = extract_document("r.docx", make_docx([LONG_LINE] * 10), "C01")
    assert doc.status == "error"


def test_txt_and_md_encodings():
    assert extract_document("r.txt", ("﻿" + STRONG_RESUME).encode("utf-8"), "C01").status == "ok"
    utf16 = extract_document("r.md", STRONG_RESUME.encode("utf-16"), "C01")
    assert utf16.status == "ok" and "Django" in utf16.text


def test_short_text_file_is_no_text():
    doc = extract_document("r.txt", b"Hi", "C01")
    assert doc.status == "no_text"


def test_text_truncated_to_limit(monkeypatch):
    monkeypatch.setattr(extractor, "MAX_TEXT_CHARS", 500)
    doc = extract_document("r.txt", (LONG_LINE + "\n").encode() * 50, "C01")
    assert len(doc.text) == 500 and any("truncated" in w for w in doc.warnings)


def test_display_name_sanitised():
    doc = extract_document("../../etc/=evil<script>.txt", STRONG_RESUME.encode(), "C01")
    assert doc.display_name == "evilscript.txt"
