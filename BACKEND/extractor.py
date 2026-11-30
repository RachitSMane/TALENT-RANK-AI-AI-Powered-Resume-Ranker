# LEGACY (not used by app.py since v1.0.0): superseded by the talentrank/ package.
# Kept for reference; see docs/TECHNICAL_AUDIT.md for the issues found in this module.
import pdfplumber

def extract_text_from_pdf(file):
    text = ""

    with pdfplumber.open(file) as pdf:
        for page in pdf.pages:
            extracted = page.extract_text()

            if extracted:
                text += extracted + " "

    return text