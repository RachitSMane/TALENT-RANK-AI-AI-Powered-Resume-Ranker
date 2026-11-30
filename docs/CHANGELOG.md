# Changelog

## 1.0.0: approved licence and exact-ZIP agent test (2026-11-30, unreleased)

- `agensi-skill/LICENSE`: removed the warranty-disclaimer and limitation-of-liability clauses (your
  decision; not replaced) and renumbered: 1 Ownership and attribution, 2 Individual buyer licence
  through Agensi, 3 No additional rights, 4 Responsible use (notice), 5 Data.
- Exact release ZIP tested in Claude Code 2.1.332 (T1, T8); listing compatibility lines updated.

## 1.0.0: Agensi individual-buyer licence adaptation (2026-11-30, unreleased)

### Changed
- `agensi-skill/LICENSE` replaced: the organisation licence (organisation-wide use by employees and
  contractors, modification and incorporation into internal tools, termination/deletion) is
  replaced by a copyright and licence notice that defers buyer access to Agensi's Terms of Service,
  keeps creator ownership and attribution, and grants no team, enterprise, modification or
  redistribution rights. See `docs/AGENSI_FINAL_COMPLIANCE_AUDIT.md` §3.
- Generated script headers now state the Agensi individual-buyer model.
- Documented minimum Python raised from 3.9 to 3.10 (pypdf 7.x requires it); tested on 3.13 only.
  `build_skill.py` grammar-checks for 3.10.
- The 13 non-ASCII characters in `talentrank/preprocessing.py` (NBSP, bullets, dashes) are now
  `\uXXXX` escapes. Behaviour is identical: verified over every Unicode code point and by
  byte-identical outputs on the same inputs. `build_skill.py` now rejects non-ASCII generated scripts.
- Listing content moved to `docs/AGENSI_LISTING_CONTENT.md`.
- Removed the optional pdfplumber PDF fallback; pypdf is the single PDF backend (behaviour unchanged
  when pypdf is installed or when neither library is installed).
- Licence notice finalised for review (resale excluded, warranty/liability subject to Agensi's Terms
  and law, responsible use marked informational). Listing reproducibility and connector-compatibility
  wording made explicit.

## 1.0.0 (2026-11-29, unreleased)

### Added
- `talentrank/` engine: modular, standard library plus pypdf, offline. Evidence-based skill
  extraction (141 skills, 363 aliases, custom taxonomies), required/preferred parsing,
  experience and education detection, weighted renormalised scoring, explanations, pairwise
  comparison, fairness scan, Markdown/CSV/HTML reports, CLI (`python -m talentrank`).
- DOCX, TXT and MD resume support. Detection of scanned, encrypted, corrupted and empty files.
- Agensi skill package (`agensi-skill/`) and `tools/build_skill.py` (amalgamate, validate, smoke-test, ZIP).
- 167 automated tests with synthetic data. Synthetic demo (`demo/`).
- Real-agent test checklist with recorded Claude Code results (`docs/REAL_AGENT_TEST_CHECKLIST.md`).
- Organisation licence (with attribution) for the skill; copyright header in the generated scripts.
  *(Superseded on 2026-11-30 by the individual-buyer notice above.)*

### Release-readiness pass (2026-11-29)
- Fairness: the whole job-description sentence containing protected-characteristic wording is now
  excluded from term scoring, not just the matched phrase (found by agent test T6).
- SKILL.md: agents must tell the user about AI-directed text inside resumes (found by T7). Documented
  the "X or Y" alternatives limitation and the experience calculation.
- Frontend: removed the fabricated testimonials and logos, and the pricing section with unbuilt
  features; replaced placeholder footer links; rewrote copy to describe the actual engine (no
  "TF-IDF/ML" claims); upload/format text now matches the backend; server error messages are shown
  to users; fixed a CandidateModal hook-order bug and `any` types; lint/tsc/build all pass;
  `npm audit fix` applied.
- Docs: technical audit, architecture, scoring, security, privacy, fairness, testing, submission guide, final report.
- Flask `/health` endpoint. Explainable fields in the `/rank` response.

### Changed
- Flask `/rank` now uses the engine. Debug is off by default, CORS uses an allow-list, request size
  limits apply, errors are generic, uploads are processed in memory, and security headers are set.
- Frontend: shows backend insights. Removed the fabricated fallback keywords and the
  "ATS Compatible" tag. Fixed the CandidateModal data (score/badge/rank). CSV export is quoted and
  formula-safe. Upload accepts PDF/DOCX/TXT/MD. Hero stats replaced with factual capability
  statements. Fixed the `Pricing` import case.
- `BACKEND/requirements.txt`: version-bounded; spaCy and scikit-learn no longer required.

### Fixed
- Non-monotonic +55 score boosting (scores now reflect evidence).
- Keywords attached to the wrong candidate after sorting.
- Job-description skills attributed to every candidate.
- Punctuation stripping that destroyed C++, C#, .NET, Node.js and CI/CD.
- Substring keyword matches (ai/email, sql/mysql, git/digit, …).
- A single bad file aborting the whole batch.

### Deprecated
- `BACKEND/extractor.py`, `preprocess.py`, `vectorizer.py`, `ranker.py`: kept for reference, unused.
