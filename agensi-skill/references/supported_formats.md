# Supported Formats and Limits

## Resume formats

| Extension | Reader | Notes |
|---|---|---|
| `.pdf` | `pypdf` only (pure Python; `pip install pypdf`, with the user's permission). There is no other PDF backend. Without pypdf, each PDF is reported as `error` ("PDF support needs the 'pypdf' package") and the other files are still scored. | Text-based PDFs. Scanned or image-only PDFs are detected and reported as `no_text`. |
| `.docx` | Python standard library (zip + XML) | Word 2007+ files. Legacy `.doc` is not supported; convert it to .docx or .pdf. |
| `.txt`, `.md` | Python standard library | UTF-8 (BOM tolerated) or UTF-16 with BOM. |

The file type is checked by extension **and** by content signature (`%PDF-` for PDF, a ZIP header
for DOCX). A renamed file that does not match is rejected.

## Limits

| Limit | Value | Behaviour when exceeded |
|---|---|---|
| File size | 10 MB per resume | File rejected (`error`) |
| PDF pages read | first 20 | Warning added; the remaining pages are ignored |
| Text kept per resume | 200,000 characters | Truncated with a warning |
| Resumes per run | 200 | Run refused; split into batches (scores are batch-independent) |
| Job description | 30 to 50,000 characters | Run refused with a clear message |
| DOCX body | 30 MB uncompressed | File rejected (zip-bomb protection) |

## Problem documents

| Status | Meaning | What to do |
|---|---|---|
| `low_text` | Little text per page; some pages may be images | Scored, but with low confidence. Mention it to the user. |
| `no_text` | No usable text (scanned or image-only, or empty) | Not scored. Run OCR locally (e.g. `ocrmypdf in.pdf out.pdf`) or obtain a text version. |
| `error` | Unsupported, corrupted, password-protected, too large, or failed the signature check | Not scored. The reason is given. |

A problem with one file never stops the rest of the batch.

## OCR

OCR is deliberately not built in, because it would need a large native engine. If the user has
`ocrmypdf` or Tesseract installed, they can OCR scanned resumes locally first, then run TalentRank
on the output.

## Custom skill taxonomy

Add skills for any profession with a JSON file passed through `--taxonomy`:

```json
{
  "replace": false,
  "skills": [
    {"name": "Salesforce", "category": "tools_devops", "aliases": ["salesforce", "sfdc"]},
    {"name": "IFRS", "category": "custom", "aliases": ["ifrs", "international financial reporting standards"]}
  ]
}
```

* `replace: false` (the default) extends the built-in taxonomy. An entry with the same name overrides the built-in one.
* `replace: true` uses only your skills.
* Aliases are matched case-insensitively as whole terms. Regular expressions are not accepted
  in custom files.
* Categories used in reports: `programming_languages`, `frameworks_libraries`, `databases`, `cloud`,
  `tools_devops`, `technical_concepts`, `certifications`, `custom`.

An example is in `examples/custom_taxonomy.json`.
