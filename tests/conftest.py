"""Shared fixtures. All resumes are synthetic and generated at test time."""
import io
import os
import sys
import zipfile
from datetime import date

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

REF_DATE = date(2026, 11, 1)

JOB_DESCRIPTION = """Python Backend Developer

Requirements:
- 3+ years of experience building backend services
- Python and Django
- PostgreSQL and REST APIs
- Docker

Nice to have:
- AWS
- Kubernetes
"""

STRONG_RESUME = """Riley Synthetic
riley@example.com | +1 555 010 2222
Backend developer with 5 years of experience.
Built REST APIs in Python and Django backed by PostgreSQL.
Shipped services in Docker containers on AWS with Kubernetes.
Bachelor of Science in Computer Science
"""

PARTIAL_RESUME = """Casey Synthetic
Developer with 2 years of experience.
Wrote Python scripts and maintained a PostgreSQL database.
Familiar with Git and Linux.
"""

UNRELATED_RESUME = """Jamie Synthetic
Pastry chef with experience in menu planning, baking, food safety and kitchen management.
Managed inventory and trained junior staff in a busy restaurant environment.
"""


def _pdf_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def make_pdf(pages_lines) -> bytes:
    """Build a minimal valid PDF. ``pages_lines`` is a list of pages, each a list of text lines.
    An empty list produces a page with no text (simulates an image-only/scanned page)."""
    objects = []
    page_count = len(pages_lines)
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(page_count))
    objects.append("<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {page_count} >>")
    objects.append("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    for i, lines in enumerate(pages_lines):
        content_id = 5 + 2 * i
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                       f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>")
        if lines:
            body = "BT /F1 10 Tf 40 760 Td 13 TL " + " ".join(f"({_pdf_escape(l)}) Tj T*" for l in lines) + " ET"
        else:
            body = ""
        objects.append(f"<< /Length {len(body.encode('latin-1'))} >>\nstream\n{body}\nendstream")
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for number, obj in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(f"{number} 0 obj\n{obj}\nendobj\n".encode("latin-1"))
    xref = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets:
        out.write(f"{offset:010d} 00000 n \n".encode())
    out.write(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return out.getvalue()


def make_docx(paragraphs) -> bytes:
    body = "".join(f"<w:p><w:r><w:t xml:space=\"preserve\">{p.replace('&', '&amp;').replace('<', '&lt;')}</w:t></w:r></w:p>"
                   for p in paragraphs)
    document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                f"<w:body>{body}</w:body></w:document>")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", document)
    return buffer.getvalue()


@pytest.fixture
def job_description():
    return JOB_DESCRIPTION


@pytest.fixture
def sample_files():
    return [
        ("strong.pdf", make_pdf([STRONG_RESUME.splitlines()])),
        ("partial.docx", make_docx(PARTIAL_RESUME.splitlines())),
        ("unrelated.txt", UNRELATED_RESUME.encode("utf-8")),
    ]
