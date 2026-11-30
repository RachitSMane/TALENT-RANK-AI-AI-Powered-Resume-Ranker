# TalentRank AI: Explainable Resume Ranker

## Overview

TalentRank ranks resumes against a job description and explains every score. For each candidate it
reports which of the job's requirements are evidenced in the resume (with quoted lines), which are
missing, and how the 0–100 score was calculated.

It ships in three forms that share one engine (`talentrank/`):

| Form | Use |
|---|---|
| **AI agent skill** (`agensi-skill/`) | Self-contained SKILL.md package for Claude Code and other agents; runs locally with Python |
| **Command line** | `python -m talentrank --job job.md resumes/` |
| **Web app** | Flask API (`BACKEND/`) + React/TypeScript frontend (`FRONTEND/app`) |

Everything runs locally: no paid APIs, no API keys, no uploads to third parties.

> TalentRank is a **screening aid, not a hiring decision**. Scores measure evidence of stated
> requirements in resume text. They are not probabilities of job success. A person must review the results.

---

## How scoring works

```
score = 100 × Σ (weight × coverage) / Σ weight      (over components the job description specifies)
```

Components: required-skill coverage (50%), preferred-skill coverage (15%), job-description term
coverage (20%), years of experience vs. requirement (10%), and education vs. requirement (5%).
Components the job description doesn't specify are dropped and the remaining weights renormalised.
There is no score boosting, and scores are batch-independent. Identical inputs, settings and
reference dates (`--reference-date`; otherwise today's date is used for "Present") produce the same result. Full details are in
[docs/SCORING_METHODOLOGY.md](docs/SCORING_METHODOLOGY.md).

---

## Quick start

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt

# Rank the synthetic demo resumes
python -m talentrank --job demo/job_description.md demo/resumes --format md

# Options: --required "Python,Django" --preferred "AWS" --anonymize --format json|md|csv|html --output file
```

### Web app

```bash
cd BACKEND
pip install -r requirements.txt
python app.py                      # http://127.0.0.1:5000  (debug off; set FLASK_DEBUG=1 for local debugging)

cd FRONTEND/app
npm install
npm run dev                        # http://localhost:3000
```

Allowed browser origins are set with `TALENTRANK_ALLOWED_ORIGINS` (default: local dev servers).

### Agent skill

```bash
python tools/build_skill.py        # regenerates scripts, validates, writes dist/talentrank-resume-ranker-v1.0.0.zip
```

See [agensi-skill/SKILL.md](agensi-skill/SKILL.md) and [docs/AGENSI_SUBMISSION_GUIDE.md](docs/AGENSI_SUBMISSION_GUIDE.md).

---

## Tests

```bash
python tools/build_skill.py && python -m pytest
```

167 tests across extraction, skill detection, matching, scoring (including scenario cases),
explainability, privacy, reporting, the Flask API and standalone skill execution. See
[docs/TESTING.md](docs/TESTING.md). Frontend checks: `cd FRONTEND/app && npm ci && npm run lint && npm run build`.
Real-agent (Claude Code) results: [docs/REAL_AGENT_TEST_CHECKLIST.md](docs/REAL_AGENT_TEST_CHECKLIST.md).

---

## Project structure

```
talentrank/          engine (single source of truth)
agensi-skill/        SKILL.md, references, examples, generated standalone scripts
tools/build_skill.py amalgamate + validate + package the skill
BACKEND/             Flask API (app.py); legacy modules kept for reference
FRONTEND/app/        React + TypeScript + Vite UI
demo/                synthetic job description and resumes
tests/               pytest suite (synthetic data only)
docs/                audit, architecture, scoring, security, privacy, fairness, testing, submission guide
```

## Documentation

[Technical audit](docs/TECHNICAL_AUDIT.md) · [Architecture](docs/ARCHITECTURE.md) ·
[Scoring](docs/SCORING_METHODOLOGY.md) · [Security](docs/SECURITY.md) · [Privacy](docs/PRIVACY.md) ·
[Fairness](docs/FAIRNESS.md) · [Testing](docs/TESTING.md) · [Changelog](docs/CHANGELOG.md) ·
[Final report](docs/FINAL_IMPLEMENTATION_REPORT.md) · [Release readiness](docs/RELEASE_READINESS.md) ·
[Agent tests](docs/REAL_AGENT_TEST_CHECKLIST.md) · [Submission guide](docs/AGENSI_SUBMISSION_GUIDE.md)

## Limitations

Lexical skill matching (synonyms outside the taxonomy are missed); taxonomy focused on software,
data and cloud roles; no built-in OCR; English only; no accuracy benchmark exists; it cannot assess
soft skills or potential.

---

## Author

Rachit Mane · GitHub: [https://github.com/RachitSMane](https://github.com/RachitSMane)

## License

The web project was developed for educational and internship purposes.

The Agensi skill package (`agensi-skill/`) is proprietary. Rachit S Mane is its creator and retains
ownership of its intellectual property. It is offered to **individual buyers through Agensi**, who
use it through their connected AI agent. Buyer use is governed by Agensi's applicable Terms of
Service. No team, organisation-wide or enterprise licence is included, and no modification,
redistribution, sublicensing or resale rights are granted except as Agensi's Terms expressly
provide. See `agensi-skill/LICENSE`.

**Skill runtime:** Python 3.10 or newer (the minimum required by pypdf 7.x, which PDF input uses);
tested on Python 3.13 only. PDF resumes need `pypdf`, the only PDF backend (not bundled, never auto-installed); DOCX,
TXT and MD need only the standard library.
