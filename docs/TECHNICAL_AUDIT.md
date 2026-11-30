# TalentRank AI: Technical Audit

Audit date: 2026-11-29. Scope: every file in the repository as received, excluding `node_modules` and generated `__pycache__`.

Severity scale: **Critical** means results are wrong or misleading, or there is a direct security exposure. **High** means a likely failure or a significant risk in normal use. **Medium** means a correctness, robustness or maintainability gap. **Low** is cosmetic or a minor gap.

---

## 1. Existing architecture

```
React/Vite SPA (FRONTEND/app)  --multipart POST /rank-->  Flask (BACKEND/app.py)
                                                            ├─ extractor.py   pdfplumber → raw text
                                                            ├─ preprocess.py  lowercase, strip punctuation, spaCy lemmatize/stop-words; keyword list
                                                            ├─ vectorizer.py  sklearn TfidfVectorizer over [JD] + resumes
                                                            └─ ranker.py      cosine(JD, resume) → "boosted" percentage
```

* There is one endpoint, `POST /rank`. It takes the form fields `job_description` and `resumes[]` and returns `{success, results:[{name, score, rank, keywords, insight, badge}]}`.
* The frontend (`src/sections/LiveDemo.tsx`) calls `http://127.0.0.1:5000/rank`, which is hard-coded in `src/lib/api.ts`. It renders cards and offers a client-side CSV download.
* There are no tests, no package structure, no configuration and no logging. The backend uses flat-module imports, so it only runs from inside `BACKEND/`.
* The repository did not include a Python environment. Nothing in `requirements.txt` was pinned, and on the audit machine none of it was installed.

## 2. Current capabilities

* PDF text extraction (pdfplumber) for text-based PDFs.
* Lowercasing, stop-word removal and lemmatisation (spaCy `en_core_web_sm`).
* A TF-IDF cosine similarity between the job description and each resume.
* A fixed list of about 45 tech keywords for substring matching.
* A polished marketing site with a live demo and a CSV export.

## 3. Identified problems

### 3.1 Scoring and ranking correctness

| # | Problem | Where | Severity |
|---|---------|-------|----------|
| S1 | **Arbitrary score boosting.** Any similarity below 55% gets +55 added, and the result is capped at 98. The mapping is **non-monotonic**: raw 0.54 becomes 98 while raw 0.60 becomes 60, so the displayed scores contradict the ranking order. Raw 0.00 displays as 55%. The scores are not defensible. | `ranker.py:19-25` | Critical |
| S2 | **Keywords attached to the wrong candidate.** `ranked_results` is sorted by score, but `original_resume_texts[index]` is indexed in upload order. After sorting, candidate #1 is shown the keywords of whichever file was uploaded first. | `app.py:63-71` | Critical |
| S3 | **Job-description skills are attributed to candidates.** Keywords are extracted from `resume_text + " " + job_description`, so every candidate appears to "have" every skill named in the job description. | `app.py:69-71` | Critical |
| S4 | **Badges are by position, not by merit.** "Strong Match" is given to rank 2 even when its score is low. Every later candidate is labelled "Potential Match". | `app.py:87-94` | Medium |
| S5 | Insight thresholds (85/70/60) are applied to the inflated score, so a candidate with zero similarity reads "Partial alignment". | `app.py:74-84` | High |
| S6 | Corpus-fitted IDF makes each candidate's score depend on which other resumes are in the batch, so it is not reproducible across batches. | `vectorizer.py` | Medium |
| S7 | Nothing separates required from preferred skills, and nothing models experience or education. There is no explanation of why a score was given. | n/a | High |

### 3.2 NLP and preprocessing

| # | Problem | Where | Severity |
|---|---------|-------|----------|
| N1 | `re.sub(r'[^a-zA-Z0-9\s]', ' ')` destroys technical terms. C++ → `c`, C# → `c`, .NET → `net`, Node.js → `node js`, CI/CD → `ci cd`. Then `len(token.text) > 2` drops `c`, `go`, `r`, `ai`, `ml`, `ui`, `qa`, `js`. | `preprocess.py:68-94` | High |
| N2 | Keyword detection is plain substring search. `"ai"` matches "maintain", "email" and "detail". `"sql"` matches "mysql". `"api"` matches "rapid". `"git"` matches "digit". `"react"` matches "reactive". `"java"` would match "javascript". | `preprocess.py:99-112` | High |
| N3 | spaCy loads at import time (`spacy.load` at module scope). A missing model crashes the whole server on startup, and loading adds about 50 MB of RAM. | `preprocess.py:4` | Medium |
| N4 | Lemmatisation does nothing useful for skill terms and costs a heavyweight dependency. | `preprocess.py` | Low |
| N5 | There are no aliases, so "Postgres" ≠ "PostgreSQL", "k8s" ≠ "Kubernetes" and "JS" ≠ "JavaScript". The taxonomy is fixed in code and cannot be configured. | `preprocess.py:7-60` | Medium |
| N6 | `generate_ai_insight` and `get_match_badge` are dead code. | `preprocess.py:114-163` | Low |

### 3.3 Resume extraction

| # | Problem | Severity |
|---|---------|----------|
| E1 | Nothing detects empty PDFs or image-only (scanned) PDFs. They silently produce `""`, which then scores 55% because of S1. | High |
| E2 | A corrupted or encrypted PDF raises an exception that aborts the **whole batch** with HTTP 500. | High |
| E3 | Nothing validates extension, MIME type or magic bytes. Any file is passed to pdfplumber. | High |
| E4 | There are no file size, page count or file count limits, so crafted PDFs can exhaust resources (CPU and memory). | High |
| E5 | Only PDF is supported. DOCX and plain text are common resume formats. | Medium |

### 3.4 Security (Flask app)

| # | Problem | Where | Severity |
|---|---------|-------|----------|
| X1 | `app.run(debug=True)` turns on the Werkzeug interactive debugger, which allows remote code execution if the port is reachable. | `app.py:117` | Critical |
| X2 | `CORS(app)` lets **any** website POST to the server from a visitor's browser. | `app.py:11` | High |
| X3 | `str(e)` is returned to the client, which leaks internal paths and library internals. | `app.py:110-113` | Medium |
| X4 | There is no `MAX_CONTENT_LENGTH`, so request size is unbounded. | `app.py` | High |
| X5 | The client-supplied filename is echoed back unsanitised. It is not written to disk, so there is no path traversal today, but it is an injection vector for the UI and CSV export (CSV formula injection when a recruiter opens the file in Excel). | `app.py:43`, `LiveDemo.tsx:186-196` | Medium |
| X6 | Dependencies are unpinned. | `requirements.txt` | Medium |
| X7 | There are no security headers (`X-Content-Type-Options`, etc.). | `app.py` | Low |

### 3.5 Privacy

| # | Problem | Severity |
|---|---------|----------|
| P1 | No privacy documentation: no statement on retention, logging, or where data goes. | High |
| P2 | Resume text is held only in memory, which is good, but the stack-trace leakage in X3 can echo document fragments. | Medium |
| P3 | Nothing supports blind review: candidate filenames often contain names. | Medium |

### 3.6 Fairness and claims

| # | Problem | Severity |
|---|---------|----------|
| F1 | The UI and README describe "AI ranking" and "ATS Compatible". The insight text asserts suitability ("Excellent match") from a bag-of-words similarity. There is no disclaimer that this is a screening aid and not a hiring decision. | High |
| F2 | Job descriptions containing discriminatory requirements (age, gender, "native speaker", etc.) are not flagged. Those words even feed the similarity. | Medium |
| F3 | `Testimonials.tsx` contains **fabricated testimonials with specific metrics** ("reduced time-to-hire by 60%", "quality-of-hire improved by 35%"). `TrustedBy.tsx` shows invented company logos. These must **not** appear in any marketplace listing, and should be removed or labelled as placeholders before the site is used commercially. | High (marketplace/legal) |
| F4 | `LiveDemo.tsx:438-445` shows **made-up keywords** (`React, TypeScript, Node.js, REST APIs`) when the backend returns none. The UI fabricates candidate skills. | High |
| F5 | `LiveDemo.tsx` sets `atsScore` and `keywordMatch` to the same number as `matchScore` and labels them as distinct metrics. | Medium |

### 3.7 Testing, documentation, build

| # | Problem | Severity |
|---|---------|----------|
| T1 | There are no automated tests at all. | High |
| T2 | README sample scores (63.89%, …) cannot be reproduced and come from the boosted scorer. | Medium |
| T3 | `App.tsx` imports `./sections/Pricing` but the file is `pricing.tsx`. This works on Windows and **fails on case-sensitive filesystems** (Linux CI and most hosting). | Medium |
| T4 | There is no LICENSE file. The README says "educational and internship purposes". A commercial listing needs a clear licence. | High (marketplace) |
| T5 | `vite.config.ts` loads `kimi-plugin-inspect-react`, a dev-time inspector plugin left over from a code generator. | Low |

### 3.8 Agent-skill compatibility (Agensi)

From Agensi's creator documentation (`/docs`, `/docs/packaging`, `/docs/review-and-approval`, `/docs/what-you-can-sell`, `/docs/creator-faq`). `/docs/package-your-skill` returns 404; `/docs/packaging` serves the same content.

| # | Constraint | Impact on current project | Severity |
|---|-----------|---------------------------|----------|
| A1 | A skill cannot depend on a server, app or account the creator runs. | The Flask API cannot be the product. | Blocking |
| A2 | "Scripts run in the buyer's session exactly as shipped… each script runs alone, so it can't read other files in your package." The guideline is under 20 KB of logic per script; embedded data does not count. | A multi-module Python package cannot be imported by a shipped script. The scripts must be **self-contained single files**. | Blocking |
| A3 | Bundled dependencies (site-packages, venvs, node_modules) are not allowed. Executables fail the scan. | Dependencies must be minimal and installed by the buyer, and declared under "Requires". | High |
| A4 | The scan flags `os.system`, `shell=True`, network use combined with reading local data, environment harvesting, obfuscation and prompt-injection phrases. | Resume reading (local data) must have **zero** network code. Avoid reading env vars. | High |
| A5 | The top SKILL.md must have a `name`. Every SKILL.md should have a `description`. The optional fields `summary`, `version`, `tags`, `keywords` and `use_cases` fill the listing. | A SKILL.md has to be written. | Blocking |
| A6 | spaCy plus a model download plus scikit-learn is a large dependency set for buyers. | Replace with standard library plus `pypdf` (pure Python). | High |

## 4. Recommended solutions (summary)

| Area | Solution |
|------|----------|
| Scoring | Use a transparent weighted sum of bounded components: required-skill coverage, preferred-skill coverage, job-description term coverage, years of experience, and education. Components that don't apply (for example, no years stated in the job description) are dropped and the remaining weights renormalised, so nothing is penalised for missing *job-description* data. No boosting, no caps other than the natural [0, 100] bound. Ties are broken deterministically. |
| Skills | Use a configurable JSON-compatible taxonomy with categories and aliases, and boundary-aware regexes that keep C++, C#, .NET, Node.js and CI/CD intact. Skills are extracted **separately** from the job description and from each resume. A skill counts as possessed only when it is found in that resume's text, with a quoted evidence line. |
| Requirements | Detect required versus preferred from section headings and cue phrases. Explicit `--required` and `--preferred` lists override detection. |
| Extraction | Add extension, magic-byte, size, page and count limits. Detect encrypted, corrupted, empty and image-only PDFs. Support PDF, DOCX (stdlib zip/XML with zip-bomb guard), TXT and MD. Each file fails independently; the batch never aborts. OCR is optional and external. |
| Security | Debug off by default, CORS allow-list, `MAX_CONTENT_LENGTH`, generic errors, in-memory processing (no temp files), sanitised display names, CSV formula-injection escaping, security headers. |
| Privacy | No network code in the engine. Raw text is never returned or logged. Emails and phone numbers are redacted from evidence snippets. Anonymised candidate labels are available on request. |
| Fairness | Flag protected-characteristic and age-proxy language in the job description and exclude it from term coverage. Use no demographic signals. Attach a mandatory disclaimer and per-candidate limitations. |
| Agent skill | Keep the modular `talentrank/` package as the single source of truth. `tools/build_skill.py` amalgamates it into standalone scripts, validates the package, and zips it. |

## 5. Target architecture

```
talentrank/                  # modular engine (single source of truth), stdlib + pypdf
  models.py                  dataclasses: Document, SkillHit, JobProfile, CandidateResult, ScoringConfig
  validation.py              file/job-description validation, limits, display-name sanitising
  extractor.py               PDF/DOCX/TXT extraction, scanned/empty/corrupt detection
  preprocessing.py           tech-aware normalisation + tokenisation
  taxonomy.py                default skill taxonomy (data) + loader for custom JSON
  skill_extractor.py         skills, certifications, education, experience evidence
  matcher.py                 job-description parsing (required/preferred), matching, term coverage
  scoring.py                 weighted, renormalised, bounded scoring
  explainability.py          strengths, gaps, explanations, pairwise comparison
  fairness.py                job-description bias-language scan, disclaimer
  semantic.py                OPTIONAL local sentence-embedding hook (never downloads)
  reporting.py               JSON / Markdown / CSV / HTML renderers
  engine.py                  evaluate() orchestration
  cli.py                     command-line entry point

BACKEND/app.py               hardened Flask API → talentrank.engine (response stays backward compatible)
FRONTEND/app                 unchanged except bug fixes F4, T3
agensi-skill/                SKILL.md, references/, examples/, scripts/ (generated)
tools/build_skill.py         amalgamate → validate → zip into dist/
tests/                       pytest suite with synthetic resumes generated at test time
```

## 6. Implementation roadmap

1. Engine core: models, validation, extraction, preprocessing, taxonomy, skill extraction.
2. Matching, scoring, explainability and fairness, plus the CLI.
3. Migrate Flask onto the engine and apply the hardening. Make minimal frontend bug fixes.
4. Build the skill: SKILL.md, references, examples, amalgamation build script.
5. Tests across all modules, the standalone skill scripts, and offline behaviour.
6. Documentation, listing draft, packaging validation and ZIP.

Out of scope (deliberately): frontend redesign, OCR engine bundling, ML model training. No labelled hiring dataset exists, so **no accuracy figures can or will be claimed**.
