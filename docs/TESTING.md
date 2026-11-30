# Testing

## Running

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt     # Windows (use .venv/bin/python elsewhere)
.venv/Scripts/python tools/build_skill.py                        # regenerates skill scripts + ZIP (needed by test_agent_skill)
.venv/Scripts/python -m pytest
```

All test data is synthetic and generated at test time: a minimal PDF writer and a DOCX builder live
in `tests/conftest.py`, so no binary fixtures and no real personal data are involved.

## Suite (167 tests; last run 2026-11-29: 167 passed, 0 failed, 0 skipped, about 2 s)

`test_privacy.py` now has 12 tests, including the regression for the fairness-sentence exclusion
found in real-agent test T6.

| File | Tests | Covers |
|---|---:|---|
| `test_extractor.py` | 22 | PDF (single/multi-page, page cap, image-only, partially scanned, encrypted, corrupted ×3, truncated), DOCX (+ missing body, zip-bomb guard), TXT/MD encodings, empty, oversized, unsupported types, signature mismatch, name sanitising |
| `test_preprocessing.py` | 8 | C++, C#, .NET, Node.js, React.js, Next.js, CI/CD, F# preservation; stop words; plural folding; normalisation; cosine bounds |
| `test_skill_extraction.py` | 43 | Technical terms; 12 false-positive guards (Java/JavaScript, SQL/MySQL, AI/email, Excel/"excel at", Git/digit, React/Reactive, C/Vitamin C, Go/"go to market", Swift, Express); list-context C/Go/R; evidence; redaction; certifications; education levels; experience (stated, merged ranges, education excluded, reference date, garbled dates); custom taxonomy and invalid files |
| `test_matching.py` | 9 | Required vs preferred (sections, inline clauses, cues), explicit overrides, custom skills, strict vs flexible degree, job-description skills never attributed to candidates, missing = complement of matched, term coverage and fairness exclusion |
| `test_scoring.py` | 18 | Renormalisation, bounds, points sum, no +55 floor, perfect = 100, monotonicity, no seniority penalty, reproducibility, batch independence, ties, custom weights; **scenarios A–G** |
| `test_explainability.py` | 7 | Explanation completeness, evidence quoted verbatim from the resume, strengths/gaps accuracy, pairwise comparison, low confidence for scans, no-skills job description, non-probability language |
| `test_validation.py` | 19 | Job description missing/short/long, file count limits, display-name sanitising (traversal, formulas, control characters), redaction, mixed batches never abort, path collection, CLI exit codes |
| `test_privacy.py` | 11 | Offline operation, source scan, no file writes or tempfiles, no full text in output, redaction opt-out, anonymisation, logs, protected attributes do not change scores, discriminatory job-description warnings, false-positive guards |
| `test_reporting.py` | 8 | Markdown sections, top-N, comparisons, pipe escaping, CSV parse, **CSV injection**, HTML escaping, report CLI formats and errors |
| `test_flask_api.py` | 12 | Engine wiring, debug off, `/health`, `/rank` legacy shape, keywords from own resume only, invalid files reported, 400s, file count, 413, generic 500, CORS allow-list and configurable origins, traversal names, 405 |
| `test_agent_skill.py` | 9 | SKILL.md frontmatter, package validation, generated scripts in sync with source, **each script run alone in an empty folder** (validate → run → report), output reproduces `sample_output.json`, network-blocked run, clean error on bad input, ZIP contents |

## Manual verification performed (2026-11-29)

* **Live Flask server:** `/health` 200; multipart `/rank` with 2 demo resumes → 200, legacy keys
  present, `Access-Control-Allow-Origin` returned for `http://localhost:3000` and absent for
  `https://evil.example`, CSP header present, "Debug mode: off".
* **Independent install:** extracted the ZIP outside the repository into a fresh venv created from a
  Python with no packages. Before `pip install -r requirements.txt`, validation correctly reported
  "Install the PDF reader". After installing (pypdf only): validate → run → md/csv/html reports →
  `--compare` → `--anonymize` with explicit `--required` all succeeded. PDF and DOCX copies of demo
  resumes scored identically to their Markdown originals. Corrupt and scanned PDFs were listed under
  `not_evaluated`. A run with sockets disabled succeeded. The temporary directory was deleted afterwards.

## Not verified

* *(Resolved 2026-11-29.)* Frontend checks now run with Node.js v26.13.1 / npm 11.20.0:
  `npm run lint` exit 0, `tsc -b` exit 0, `npm run build` exit 0, and `npm audit` shows 0
  production vulnerabilities and 0 high/critical overall (7 moderate remain in the typescript-eslint
  dev tooling). There are no automated frontend unit or UI tests.
* **Real-agent tests:** see `REAL_AGENT_TEST_CHECKLIST.md` (Claude Code, 11 sessions).
* **Python versions other than 3.13.** The documented minimum is Python 3.10 because pypdf 7.x
  (tested version 7.2.0) requires it. The generated scripts are grammar-checked against 3.10
  (`ast.parse(feature_version=(3, 10))`) but were not executed on 3.10–3.12. Python 3.9 is not supported.
* **macOS/Linux execution.** Tests ran on Windows 11 only.
* **Real-world resumes and accuracy.** No labelled dataset exists, so no accuracy is claimed.
