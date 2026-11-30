# Release Readiness: TalentRank AI 1.0.0 (2026-11-30)

**Status: ready for your final manual review.** Technical checks pass. The licence is the wording
you approved (individual-buyer notice; no warranty or liability clauses). The exact final ZIP was
tested in Claude Code. Full evidence is in `AGENSI_FINAL_COMPLIANCE_AUDIT.md` (§12 for the final
pass), which is the source of truth if anything here differs.

Nothing has been committed, pushed, deployed, published or submitted.

## 1. Verified (2026-11-30)

| Area | Result |
|---|---|
| Python tests | `python -m pytest`: **167 passed**, 0 failed (Python 3.13.0, `.venv`) |
| Skill build | `python tools/build_skill.py`: 0 errors, 0 warnings; extracted ZIP reproduces the sample output |
| Release ZIP | `dist/talentrank-resume-ranker-v1.0.0.zip`, **62,082 bytes**, 19 text files, SHA-256 `c143094060b20f5d8a0999104103ed68e796aed40db9266834d58d0424f5bc13`; matches `dist/BUILD_REPORT.json` |
| ZIP contents | One top folder; SKILL.md at `talentrank-resume-ranker/SKILL.md`; every file byte-identical to `agensi-skill/`; all UTF-8; no `.env`, secrets, URLs, venv, caches, binaries or bundled dependencies |
| Licence | `LICENSE` clauses: 1 Ownership and attribution, 2 Individual buyer licence through Agensi, 3 No additional rights, 4 Responsible use (notice), 5 Data |
| Claude Code 2.1.332, exact final ZIP (SHA-256 above) | **Passed** (skill installed as a project skill folder extracted from the ZIP; not via the Agensi connector). Skill loaded and auto-invoked. T1: scores 92.9 / 72.4 / 47.4 / 42.0 / 7.8, missing skills, evidence quotes, MD/CSV/HTML reports. T8: no pypdf; PDFs reported as not assessed; agent asked before installing pypdf and ran no pip command |
| Network | No network calls attempted by the packaged scripts under a socket tripwire; no network tool use by the agents |
| Output equivalence | 84 artefacts byte-identical to the original 2026-11-29 baseline; sample output and report unchanged |
| Formats | PDF (pypdf), DOCX, TXT, MD score identically for the same resume; scanned PDF reported as not evaluated |
| PDF backend | pypdf only (the undocumented pdfplumber fallback was removed with no output change in any tested case) |
| Frontend | `npm run lint`, `tsc -b`, `npm run build`: all exit 0 (earlier pass today; no frontend files changed since) |
| Listing | `docs/AGENSI_LISTING_CONTENT.md` |

## 2. Disclosed deviations and limitations

- **Script size:** `run_talentrank.py` has 55,889 bytes of logic against Agensi's ~20 KB
  per-script **guideline**. Not split, for privacy and functional reasons. A reviewer note is
  prepared (audit §5).
- **Ranking method:** lexical matching; "X or Y" alternatives count as separate requirements;
  project skills count the same as job experience; English only; no OCR; no accuracy benchmark;
  doesn't assess soft skills or potential.
- Web app: no authentication or rate limiting (local use only); no frontend unit tests.

## 3. Unverified

- **Delivery through the Agensi connector.** Claude Code was tested with the skill installed as a
  project skill folder extracted from the exact ZIP, not via the connector.
- **Other AI agents** (only Claude Code tested) and **macOS/Linux** (Windows 11 only).
- **Python 3.10, 3.11, 3.12** (only 3.13 tested; 3.10 is the documented minimum).
- Agensi's own scan, AI review and human approval. No approval is claimed.
- `npm audit` (not re-run today; 2026-11-29 result: 0 production vulnerabilities, 7 moderate dev-only).

## 4. Before submission (your actions)

| # | Step | Required? |
|---|---|---|
| 1 | Final manual review of `agensi-skill/LICENSE`, `docs/AGENSI_LISTING_CONTENT.md` and the ZIP | **Required** |
| 2 | Create the Agensi creator account and payout method | **Required** |
| 3 | Fill in the listing: **Requires** = "Python 3.10+" and "pypdf (pip package, for PDF resumes)"; category HR & Recruiting; $19 one-time | **Required** |
| 4 | Upload `dist/talentrank-resume-ranker-v1.0.0.zip`; give the script-size reviewer note if asked | **Required** |
| 5 | Wait for Agensi's scan, AI review and human approval. Approval is not guaranteed | **Required** |
| 6 | Test delivery through the connector with your own agent, if Agensi allows it | Recommended |
| 7 | Commit the work, only if you explicitly approve it | Optional; requires your explicit approval |

## 5. Superseded builds (historical, not for submission)

Earlier ZIPs built during review are superseded by the release ZIP in §1 and must not be uploaded.
Their sizes and checksums are kept only as a historical record in
`AGENSI_FINAL_COMPLIANCE_AUDIT.md` §8.

If you change LICENSE or SKILL.md, rebuild and re-check:

```bash
python tools/build_skill.py          # rebuild + validate + ZIP → dist/ and dist/BUILD_REPORT.json
python -m pytest                     # 167 tests
```
