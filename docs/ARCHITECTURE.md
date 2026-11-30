# Architecture

## Overview

```
                    ┌──────────────────────── talentrank/ (single source of truth) ────────────────────────┐
 resumes (bytes) ─► │ validation ─► extractor ─► preprocessing ─► skill_extractor ─┐                        │
 job description ─► │ validation ─► matcher (required/preferred, years, degree) ◄──┤ taxonomy, fairness     │
                    │                         │                                    │                        │
                    │                         ▼                                    │                        │
                    │                 scoring (weighted, renormalised) ─► explainability ─► reporting      │
                    │                         ▲                                                             │
                    │       semantic (OPTIONAL local model, never downloads)        engine.evaluate()       │
                    └──────────────────────────────────────────────────────────────────────────────────────┘
                         ▲                         ▲                                   ▲
      BACKEND/app.py (Flask API)          talentrank/cli.py              tools/build_skill.py (amalgamates)
      FRONTEND (React) ─► POST /rank      python -m talentrank                       ▼
                                                                       agensi-skill/scripts/*.py (standalone)
```

## Modules

| Module | Responsibility |
|---|---|
| `models.py` | Dataclasses (`Document`, `SkillHit`, `JobProfile`, `ScoringConfig`), status constants, version |
| `validation.py` | Limits (size, pages, count, job-description length), signature checks, display-name sanitising, contact redaction, path collection |
| `extractor.py` | In-memory PDF (pypdf only), DOCX (stdlib) and TXT/MD extraction. Detects empty, scanned, encrypted and corrupted files. Never raises. |
| `preprocessing.py` | Normalisation and a tokenizer that preserves technical terms. Sublinear term-frequency weights. Diagnostic cosine. |
| `taxonomy.py` | Default taxonomy (141 skills, 363 aliases) and custom JSON loader |
| `skill_extractor.py` | Boundary-aware alias regexes. Evidence lines. Education level. Years of experience (stated, or date ranges merged with education lines excluded). |
| `fairness.py` | Job-description scan for protected-characteristic and proxy language. Disclaimer. |
| `matcher.py` | Job-description parsing: clause-level required/preferred classification, explicit overrides, custom skills, term weights |
| `scoring.py` | Component computation, weighted renormalised combination, deterministic ranking with tie labels |
| `explainability.py` | Strengths, gaps, arithmetic explanation, limitations, confidence; pairwise comparison |
| `reporting.py` | Markdown, CSV (formula-injection safe) and HTML (escaped) renderers |
| `engine.py` | `evaluate()` / `evaluate_paths()` orchestration and JSON result assembly |
| `cli.py`, `validate_cli.py`, `report_cli.py` | Entry points; these become the three skill scripts |
| `semantic.py` | Optional sentence-embedding scorer from a local model directory. Python API only, and **not** shipped in the skill. |

## Design decisions

1. **Standard library plus pypdf.** spaCy, scikit-learn and numpy were removed from the engine. A
   buyer needs one pure-Python package, and only for PDFs.
2. **No corpus IDF.** Scores are batch-independent and reproducible, so batches can be merged.
3. **Evidence first.** Every skill credited to a candidate carries the resume lines that prove it.
   Job-description text is parsed separately and is never merged with resume text.
4. **In-memory processing.** No temporary files anywhere, including the Flask API.
5. **Amalgamated skill scripts.** Agensi runs each script alone from a temporary file. The build
   concatenates module sources (by source slicing, preserving formatting), rejects top-level name
   clashes, grammar-checks for Python 3.10 (the documented minimum), rejects non-ASCII
   characters in generated scripts, and smoke-tests each script in an empty directory.

## Flask API

`BACKEND/app.py` exposes `create_app()`, `POST /rank` (multipart: `job_description`, `resumes[]`) and
`GET /health`. The response keeps the original keys (`name, score, rank, keywords, insight, badge`)
and adds `missing_skills, explanation, strengths, gaps, limitations, confidence, components`, plus
top-level `job`, `not_evaluated` and `disclaimer`. The legacy modules `preprocess.py`,
`vectorizer.py` and `ranker.py` are kept for reference only and are not imported.
