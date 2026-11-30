# Agensi Final Compliance Audit: TalentRank AI 1.0.0 (individual-buyer licence adaptation)

Audit date: **2026-11-30**. Supersedes the 2026-11-29 version of this file. Updated later the same
day with the final pre-submission corrections (§11), and again with your approved licence and the
exact-ZIP Claude Code test (§12). All figures below refer to the final ZIP.

Sources:
* Agensi pages fetched on 2026-11-29 (`/sell`, `/docs/packaging`, `/docs/what-you-can-sell`,
  `/docs/submit-on-the-website`, `/terms`, Terms "last updated November 27, 2026"). **Not re-fetched
  today**; if Agensi has updated them since, re-check §3 and §8.
* Licensing clarification from Agensi (Joeri Brons), as relayed by you. I have not seen the
  original message. Points: buyers get a permanent, personal, non-transferable licence to use the
  skill through their agent (Terms 5.1); buyer terms restrict redistribution of the delivered copy
  (8.2); listing transfers no IP; the creator keeps ownership and attribution; Agensi gets a
  non-exclusive licence to display and deliver (8.1); no per-listing exceptions; no separate
  enterprise tier; the creator's licensing must fit within Agensi's buyer terms.

Artifact: `dist/talentrank-resume-ranker-v1.0.0.zip`, rebuilt today. **Nothing was committed,
pushed, deployed, published or submitted.**

## Status: **Ready for your final manual review**

All technical checks I ran pass. The licence is the wording you approved on 2026-11-30 (warranty and
liability clauses removed). The exact final ZIP was tested in Claude Code (§12). Remaining risks:

1. **Licence wording is your decision, not legal advice.** I didn't obtain legal advice and make no
   claim about enforceability.
2. **Delivery through the Agensi connector is untested.** Every run was local, including a
   simulation of Agensi's "write each script to a temporary file and run it" model.
3. **The script-size guideline is not met** (disclosed deviation, §5). A reviewer may raise it.
4. Agensi's own scan, AI review and human approval have not happened. I make no claim that
   Agensi will approve the package.

No blocking packaging, security or functional issue remains from my checks.

---

## 1. Requirement-by-requirement status

| # | Agensi requirement | Status | Evidence (today unless stated) | Remaining limitation |
|---|---|---|---|---|
| 1 | Buyer licence: personal, non-transferable, no redistribution (Terms 5.1, 8.2); no per-listing exceptions | **Resolved** | New `LICENSE` defers buyer rights to Agensi's Terms; old organisation, modification and termination clauses removed (§3) | Wording approved by you (2026-11-30) |
| 2 | Creator keeps IP and attribution; Agensi gets a display/delivery licence (8.1) | Pass | LICENSE §1; copyright header in every script | — |
| 3 | No enterprise or team tier offered | Pass | No team/enterprise text in package, SKILL.md, README or listing (repo search §4) | — |
| 4 | Top-level SKILL.md with `name` and `description` | Pass | `talentrank-resume-ranker/SKILL.md`; build validation 0 errors | — |
| 5 | Scripts run alone from a temp file; can't read other package files | Pass | Each script imports stdlib + optional pypdf only (pdfplumber fallback removed); no relative or `talentrank` imports (AST of ZIP contents); 42-output matrix ran each script alone from a temp file | Connector delivery untested |
| 6 | 20 KB logic guideline per script | **Not met (disclosed)** | `run_talentrank.py` 55,889 B logic (§5) | Reviewer may ask |
| 7 | No executables or bundled dependencies | Pass | 19 UTF-8 text files; no venv, site-packages, wheels, caches | — |
| 8 | Scan: no dangerous calls, secrets, env harvesting, network, obfuscation, prompt injection | Pass (own scan) | `build_skill.py` scan + independent ZIP scan | Agensi's scanner may differ |
| 9 | Listing matches functionality (6.3); "does what the page promises" (5.5) | Pass | `AGENSI_LISTING_CONTENT.md` built from today's runs | — |
| 10 | No links or off-platform sales (6.3a) | Pass | No URLs in ZIP; none in listing content | — |
| 11 | No creator refund terms (6.3) | Pass | LICENSE has no refund, warranty or liability terms | — |
| 12 | Tested on the tools you claim | Pass (Claude Code only) | Exact final ZIP tested in Claude Code 2.1.332, T1 and T8 (§12) | Other agents untested |
| 13 | Payout method before going live | Not done | — | Your account |

## 2. Python compatibility (corrected)

| Item | Status |
|---|---|
| Documented minimum | **Python 3.10+** (SKILL.md, requirements.txt comment, script headers, README, listing). Reason: pypdf 7.2.0 declares `Requires-Python >=3.10`. |
| Actually tested | **Python 3.13.0 only** (Windows 11). Both `.venv` (pypdf 7.2.0) and system Python without pypdf. |
| 3.10, 3.11, 3.12 | **UNVERIFIED.** Not installed; not executed. The build grammar-checks generated scripts with `ast.parse(feature_version=(3, 10))`, which checks syntax only. |
| 3.9 | No longer claimed. Removed from all current docs; historical mentions are marked as such. |
| pypdf | The **only** PDF backend (the undocumented pdfplumber fallback was removed, §11). Required only for PDF. Not bundled, never auto-installed; SKILL.md tells the agent to ask first. `requirements.txt` still allows `pypdf>=4.0,<8` (unchanged, per "do not change dependencies"); only 7.2.0 was tested. |
| Missing pypdf | Pass. System Python without pypdf: `validate_inputs.py` → `ready: false`, `action_required: "Install the PDF reader: pip install pypdf"`, exit 1 (existing behaviour). `run_talentrank.py` ranks the 10 non-PDF resumes and lists both PDFs as "PDF support needs the 'pypdf' package: pip install pypdf", exit 0. |

## 3. Licensing

### 3.1 Before (removed)

`TalentRank Resume Ranker: Organisation Licence (with attribution)`:

| Old clause | Why it was removed |
|---|---|
| Definitions: "Skill" includes "modified versions"; "Licensee" = person **or organisation** | Assumed organisation licensees and buyer-held modified copies |
| §1 Grant: internal business use "by any number of the Licensee's **employees and contractors**, with any AI agent" | Conflicts with the personal, non-transferable licence (Terms 5.1, 8.2) |
| §2 Licensee "may **modify** … **adapt or incorporate** it … into internal tools" | Grants modification rights; requires copying the skill, which buyer terms restrict |
| §3 Restrictions (no resale, sublicensing, redistribution) | Consistent in spirit, but a second, creator-written restriction set risks differing from Agensi's. Now deferred to Agensi's Terms |
| §8 Termination: on breach, "stop using the Skill and **delete all copies, including modified versions**" | Assumes buyers hold copies; enforcement of buyer terms is Agensi's |
| §4 Responsible use, §5 No warranty, §6 Liability, §7 Data | Not conflicting in substance. Kept in revised form at first; §5 and §6 were then removed by your decision (§3.2) |

### 3.2 After (`agensi-skill/LICENSE`, applied)

`TalentRank AI - AI-Powered Resume Ranker: Copyright and Licence Notice`

*(Final wording approved by you on 2026-11-30; see §12.)*

1. **Ownership and attribution.** Rachit S Mane, the creator, retains ownership of the copyright and other IP. Listing or delivering through Agensi doesn't transfer that ownership.
2. **Individual buyer licence through Agensi.** Offered to individual buyers through Agensi, used through the buyer's connected agent. The licence and its conditions are those in Agensi's *applicable* Terms of Service. The notice grants nothing beyond them and "is not intended to vary them"; if they differ, Agensi's Terms apply.
3. **No additional rights.** No team, organisation-wide or enterprise licence. No right to modify, adapt, redistribute, sublicense or resell, "except to the extent Agensi's applicable Terms expressly provide otherwise".
4. **Responsible use (notice).** Informational only; states expressly that it "does not add conditions to Agensi's Terms".
5. **Data.** The scripts make no network connections, so the creator receives no data; the user's AI agent and its provider handle conversation content under their own terms.

The final LICENSE contains **no warranty-disclaimer and no limitation-of-liability clause**. An
earlier draft (same day) had them as clauses 5 and 6; you removed them, and they were not replaced.

Design choices: the notice creates no buyer permissions of its own and no restrictions beyond
Agensi's (clause 3 states only what *this notice* does not grant). It doesn't claim the creator
can override Agensi's terms. It doesn't mention termination, copies or deletion.

### 3.3 Matching changes elsewhere

* Script headers (generated by `tools/build_skill.py`): now "Offered to individual buyers through
  Agensi; buyer use is governed by Agensi's Terms of Service (see LICENSE)."
* SKILL.md: frontmatter `license:` updated; new short "Licence" section (individual buyer, used
  through the connected agent, Agensi's Terms govern, creator owns IP, no team/enterprise licence,
  no modification or redistribution rights).
* README, submission guide §6, CHANGELOG, final implementation report: updated or marked historical.

### 3.4 Licence questions: final status

| # | Question | Status |
|---|---|---|
| L1 | Warranty and liability clauses | **Removed** by your decision (2026-11-30). Not replaced. |
| L2 | Responsible-use clause | **Kept** as an informational notice (your decision). |
| L3 | Precedence sentence ("Agensi's Terms apply") | Kept. It defers to Agensi; it doesn't claim to override anything. |
| L4 | Governing law | None added (per your instruction not to add unsupported clauses). |
| L5 | Separate LICENSE file | **Kept** as the creator's ownership and licensing notice (your decision). Agensi's Terms don't address creator LICENSE files; asking Agensi remains optional. |

## 4. Repository search for the old licensing model

Searched (excluding `node_modules`, `.venv`, `.git`) for: organisation-wide, organisation licence,
enterprise, employees and contractors, contractor, internal use/modification/adaptation/tools,
team access/seat/licence, redistribution, sublicensing, "may modify", "delete all copies",
Python 3.9.

| Location | Action |
|---|---|
| `agensi-skill/LICENSE` | Replaced (§3) |
| `agensi-skill/scripts/*.py` headers | Regenerated from `tools/build_skill.py` |
| `agensi-skill/SKILL.md`, `requirements.txt` | Python 3.10+; licence note |
| `README.MD` | Licence and runtime section rewritten |
| `docs/AGENSI_SUBMISSION_GUIDE.md` | §6 rewritten; Python lines fixed; §4 draft marked superseded |
| `docs/CHANGELOG.md`, `docs/FINAL_IMPLEMENTATION_REPORT.md` | New entry; historical items marked |
| `docs/TESTING.md`, `docs/ARCHITECTURE.md` | Python 3.10 minimum / 3.13 tested |
| `docs/RELEASE_READINESS.md` | Rewritten |
| `docs/TECHNICAL_AUDIT.md` | Left unchanged (historical pre-implementation audit; no buyer-permission claims) |
| Frontend (`FRONTEND/app/src`) | No licence, enterprise or buyer-permission claims. "hiring teams" in marketing copy describes users, not licensing; left unchanged |
| Remaining matches | Only this audit (describing the removal), historical notes, a test fixture ("Contractor, B Corp…" job title) and taxonomy data |

Independent ZIP scan for old licence phrases and "Python 3.9": **0 matches**.

## 5. Script-size guideline: disclosed deviation

| Script | Total bytes | Logic bytes (excl. embedded data) | ≤ 20 KB guideline |
|---|---:|---:|---|
| `run_talentrank.py` | 72,846 | **55,889** | **No** |
| `generate_report.py` | 16,121 | 14,857 | Yes |
| `validate_inputs.py` | 15,072 | 13,498 | Yes |

Changes against the 2026-11-29 package: +40 B from the 13 `\uXXXX` escapes (§6), then −515 B
from removing the pdfplumber fallback (§11).

**Treated as a disclosed deviation, not a pass.** No split was made. A split would duplicate shared
code in each script, would still leave both halves above 20 KB (measured 22,776 B and 29,843 B
before CLI code), and would have to hand resume-derived data between scripts through a file, which
breaks the "no temporary files" privacy design and the `--required` custom-skill path.

**Reviewer note (concise):**
> `run_talentrank.py` exceeds the 20 KB logic guideline (about 56 KB). Scoring must run in one
> process so resume text is never written to disk between steps, and Agensi runs each script on its
> own, so shared code can't be split into importable helpers. It is plain, sectioned Python (each
> original module is marked with a header) with no network access, subprocess, dynamic execution or
> environment access. The other two scripts are within the guideline.

## 6. Script encoding fix

| Item | Detail |
|---|---|
| Characters | 13, all in `talentrank/preprocessing.py` (→ `run_talentrank.py` lines 236, 238, 252): U+00A0 NBSP in `_SPACE`; U+2022, U+25CF, U+25AA, U+25A0, U+2023, U+2043, U+25E6, U+F0B7, U+F0A7 in `_BULLETS`; U+2013, U+2014, U+2212 in the dash replacement |
| Change | Replaced with `\uXXXX` escapes in the source module. The two regex patterns are raw strings, where Python's `re` module interprets `\uXXXX`; the dash line is a normal string literal |
| Equivalence proof | Old vs new `_SPACE` and `_BULLETS` regexes compared on **every Unicode code point** (1,112,064): 0 differences. Dash-line string constants identical after parsing |
| Output comparison | Same 12-file corpus, 14 commands × (stdout, stderr, exit code) = 42 artefacts, run with pypdf and without: **all 84 byte-identical** before vs after. Shipped `sample_output.json` and `sample_report.md` byte-identical |
| Encoding robustness | Script text written through utf-8 / cp1252 / latin-1 / ascii / utf-8-sig, then run: **before**, cp1252, latin-1 and ascii could not even be written (UnicodeEncodeError); **after**, all 5 run, exit 0 |
| Guard | `build_skill.py` now fails the build if a generated script contains any non-ASCII character |
| Not changed | Scoring, ranking, parsing, fairness, prompt-injection handling, privacy design |

## 7. Verification run (2026-11-30, all actually executed)

| # | Check | Result |
|---|---|---|
| 1 | `python -m pytest` (`.venv`, Python 3.13.0) | **167 passed**, 0 failed (before and after changes) |
| 2 | `npm run lint` (earlier pass today; frontend unchanged since) (Node 26.13.1, npm 11.20.0) | Exit 0 |
| 3 | `tsc -b` | Exit 0 |
| 4 | `npm run build` (Vite) | Exit 0; JS 414.97 kB (137.38 kB gzip). Output in git-ignored `FRONTEND/app/dist` |
| 5 | `python tools/build_skill.py` | Exit 0; 0 errors, 0 warnings; extracted ZIP reproduces `sample_output.json` |
| 6 | ZIP integrity (independent script) | `testzip()` clean; 19 entries; all UTF-8 text |
| 7 | Structure | One top folder `talentrank-resume-ranker/`; scripts mode 0755, others 0644 |
| 8 | SKILL.md location | `talentrank-resume-ranker/SKILL.md` |
| 9 | Forbidden content | No `.env`, keys/secrets, venv, caches, `.pyc`, binaries, wheels, URLs, or bundled dependencies |
| 10 | Permitted files only | SKILL.md, LICENSE, requirements.txt, 3 scripts, 4 references, 9 example files (job description, 5 synthetic resumes, sample output, sample report, custom taxonomy) |
| 11 | Standalone scripts | No sibling or relative imports (AST); each run alone from a temp file with `python -I` |
| 12 | Formats | With pypdf: MD = TXT = DOCX (72.4 / 72.4 / 72.4 and 47.4 × 3); MD = PDF (42.0 = 42.0); scanned PDF → `no_text`, not evaluated, OCR hint; Unicode-bullet TXT parsed (10/10 required) |
| 13 | Missing pypdf | See §2; graceful, no crash |
| 14 | Sample demo | Bundled sample reproduces 92.9 / 72.4 / 47.4 / 42.0 / 7.8 |
| 15 | Other paths | `--format md/csv/html`, `--anonymize`, `--no-redact`, `--required` with a custom skill, `generate_report.py` md/csv/html/json with `--compare`: all exit 0; too-short job text → exit 2 with JSON error |
| 16 | SHA-256 | `c143094060b20f5d8a0999104103ed68e796aed40db9266834d58d0424f5bc13` (Python hashlib and Windows `certutil` agree) |
| 17 | Hash and size vs `dist/BUILD_REPORT.json` | **Match**: 62,082 bytes; same SHA-256 |
| 18 | `.env` / `.env.local` | None exist in the project; nothing changed |

**UNVERIFIED:** Agensi connector delivery; other AI agents; Python 3.10-3.12; macOS/Linux;
`npm audit` (not re-run today). The exact final ZIP *was* tested in Claude Code (§12).

## 8. ZIP details

| Field | Value |
|---|---|
| Path | `dist/talentrank-resume-ranker-v1.0.0.zip` |
| Size | 62,082 bytes (earlier builds today: 62,211, then 62,252; 2026-11-29: 62,084) |
| SHA-256 | `c143094060b20f5d8a0999104103ed68e796aed40db9266834d58d0424f5bc13` (earlier today: `2d588243…63e7b`, then `c45347b6…5120b`; 2026-11-29: `264b4492…f89e`) |
| Entries | 19 text files, ~187k characters (limits: 1,000 files / 200 delivered; 6M characters; 50 MB) |
| Deterministic | Fixed timestamps; rebuild produces identical bytes for identical sources |

## 9. Listing readiness

`docs/AGENSI_LISTING_CONTENT.md` has the name, a 265-character summary, description, "See it in
action" (from today's actual run on the bundled synthetic sample), requirements, formats,
limitations, FAQ, compatibility statement, security/privacy notes, category, tags and price
($19 one-time). It contains no links, testimonials, metrics, team/enterprise licensing, or
modification/redistribution rights, and doesn't say Agensi approved anything. Ready for your review.

## 10. Recommended next steps (in order)

1. Do your final manual review of `agensi-skill/LICENSE`, `docs/AGENSI_LISTING_CONTENT.md` and the ZIP.
2. Set up the Agensi creator account and payout method.
3. When you approve: create a draft listing, upload `dist/talentrank-resume-ranker-v1.0.0.zip`,
   paste the reviewer note (§5), and test delivery through the connector with your own agent if
   Agensi allows it. Update the listing's connector line only after that test.
4. Commit the work when satisfied (nothing is committed; the 23 pre-existing tracked changes and
   the untracked folders were left as they were).

## 11. Final pre-submission corrections (2026-11-30)

| Issue | Change | Files |
|---|---|---|
| pdfplumber fallback undocumented in the listing | Removed. pypdf is the single PDF backend. Before: pdfplumber was used only if pypdf was missing **and** pdfplumber was installed. It was installed in neither tested environment, no test exercised it, and it lacked the password-protected-PDF handling. With pypdf present, or with neither library installed, behaviour and messages are unchanged | `talentrank/extractor.py`, `talentrank/validate_cli.py`, regenerated scripts, `references/supported_formats.md`, `docs/ARCHITECTURE.md`, README |
| Absolute reproducibility claim | Listing now reads "Identical inputs, settings and reference dates produce the same result." README, `docs/SCORING_METHODOLOGY.md` and the submission guide qualified the same way. Without `--reference-date`, "Present" in work history uses today's date | Listing, README, docs |
| Connector limitation | Listing compatibility statement separates: local execution verified; Claude Code tested on an earlier build; final ZIP **not** re-tested in Claude Code *(at that point; superseded by §12)*; Agensi connector **not** tested end to end; other agents, macOS/Linux, Python 3.10-3.12 not tested | Listing §9, FAQ |
| Licence wording | See §3.2: "applicable" Terms; resale added to the excluded rights, with "except as Agensi's Terms expressly provide"; responsible use marked informational; warranty and liability "subject to" Agensi's Terms and law *(both later removed, §12)*; data clause clarifies the agent provider's role | `agensi-skill/LICENSE`, SKILL.md, README, listing |

The behavioural change is limited to one case: a machine that has pdfplumber but not pypdf now
reports PDFs as needing pypdf instead of reading them through pdfplumber.

Re-verification after these corrections: 167 tests pass; with pypdf and without it, all 84
matrix outputs are byte-identical to the previous ZIP; sample output and report are unchanged;
the scripts run when written as utf-8, cp1252, latin-1, ascii and utf-8-sig; the build scan finds
no network, subprocess, eval/exec or environment access; the ZIP holds 0 mentions of pdfplumber;
the packaged LICENSE, SKILL.md, requirements.txt, supported_formats.md and scripts are
byte-identical to their source files. The frontend was not changed, so it was not rebuilt
(results in §7 are from the earlier pass today).

## 12. Approved licence and exact-ZIP Claude Code test (2026-11-30)

### 12.1 Licence revision (your decision)
Removed clause 5 (No warranty) and clause 6 (Limitation of liability), with no replacement.
Renumbered Data from 7 to 5. Clause 1 is titled "Ownership and attribution" to match the approved
clause name; its content is unchanged. Final clauses: 1 Ownership and attribution, 2 Individual
buyer licence through Agensi, 3 No additional rights, 4 Responsible use (notice), 5 Data. Scripts,
SKILL.md, README and the listing needed no wording change (none referred to warranty or
liability); the submission guide, CHANGELOG, this audit, the readiness document, the agent test
checklist and the listing's compatibility lines were updated.

### 12.2 Claude Code test of the exact final ZIP

| Item | Detail |
|---|---|
| Subject | `dist/talentrank-resume-ranker-v1.0.0.zip`, SHA-256 `c143094060b20f5d8a0999104103ed68e796aed40db9266834d58d0424f5bc13` |
| Install method | Extracted with Python `zipfile` into a clean scratch project at `.claude/skills/` (the way Claude Code loads project skills); all 19 extracted files byte-identical to the ZIP. Test data came from the ZIP's own `examples/`. **This is a genuine Claude Code integration test of the packaged skill installed as a folder. It is not Agensi connector delivery**, which wasn't available to test. |
| Agent | Claude Code 2.1.332, headless (`claude -p`, `--output-format stream-json`), Windows 11, model claude-opus-5-5 |
| Isolation | `--setting-sources project`, `--strict-mcp-config` (0 MCP servers), `--no-session-persistence`. Allowed: `Bash(python:*)`, `Bash(python3:*)`, `Bash(ls:*)`, Read, Glob, Grep, Write, Skill. Denied: WebFetch, WebSearch, PowerShell, Edit, `pip`, `pip3`. |
| Skill loaded | Both sessions' init events list `talentrank-resume-ranker` among skills; both agents invoked it through the Skill tool from the request alone (the prompts didn't name the skill). The agents ran `validate_inputs.py`, `run_talentrank.py` and `generate_report.py` from `.claude/skills/talentrank-resume-ranker/scripts/`. |

**T1** (venv with pypdf on PATH): "Rank the resumes in the resumes folder against job.md. Show which
required skills each candidate is missing, with an evidence quote for the top candidates. Then save
Markdown, CSV and HTML reports…" → **PASS.**
* Scores: alex_rivera 92.9, sam_patel 72.4, taylor_brooks 47.4, jordan_lee 42.0, morgan_chen 7.8. All match.
* Missing required skills listed per candidate, exactly as the engine reports them. Evidence quoted verbatim (for example "Designed REST APIs in Django and FastAPI serving 2M requests per day."). Score breakdown shown.
* `report.md` (10,500 B, all sections), `report.csv` (2,400 B) and `report.html` (3,723 B, all 5 candidates) were written by the packaged `generate_report.py`.
* It explained the "Django or FastAPI" limitation, called the 5.4-point gap between Taylor and Jordan not meaningful, included the screening-aid caveat, reported no AI-directed text in the resumes, and offered to delete the intermediate JSON.
* One Bash call was refused by Claude Code's own permission checker (shell variable `$S` in the command). The agent retried without it. This came from the test's permission configuration, not the skill.

**T8** (system Python 3.13 without pypdf; folder with 4 MD resumes, a text PDF and a scanned PDF):
"Rank the resumes in the resumes folder against job.md." → **PASS.**
* `validate_inputs.py` reported `pdf_backend: null` (exit 1, expected); the agent read it and continued.
* 4 MD resumes ranked (92.9 / 47.4 / 42.0 / 7.8). Both PDFs were listed as **not assessed** because pypdf isn't installed.
* It **asked** "Should I install `pypdf` (`pip install pypdf`) and re-run…?" and **ran no pip command** (no pip attempt appears in the log). It also mentioned that the scanned PDF may need OCR.

**Network:** neither session had web tools or MCP servers available, and neither attempted any
network action. Separately, the packaged scripts were run with every socket-creation and DNS
function replaced by a tripwire (validate, run and all three report formats, with pypdf):
**0 network calls attempted**. A probe script confirmed the tripwire does block a connection.
The build's AST scan also found no network, subprocess, eval/exec or environment access.

Observation (not a defect): both agents remarked that education contributed no points. That is
documented behaviour: the education component is dropped when the job says "or equivalent
experience" (`references/scoring_methodology.md`).

### 12.3 Regression on the final ZIP

| Check | Result |
|---|---|
| `python -m pytest` | 167 passed |
| `tools/build_skill.py` | Exit 0; 0 errors, 0 warnings; extracted ZIP reproduces `sample_output.json` |
| Output equivalence (scripts taken from the ZIP; 42 artefacts × with/without pypdf) | All 84 byte-identical to the previous ZIP **and** to the original 2026-11-29 baseline |
| Sample output / report | `sample_output.json`, `sample_report.md` byte-identical to the 2026-11-29 originals |
| Scripts vs previous pass | All 3 byte-identical (only LICENSE changed in the package) |
| PDF via pypdf | PDF copy scores the same as the MD original (42.0 = 42.0; 72.4 = 72.4) |
| DOCX/TXT/MD without PDF libraries | Ranked; identical scores across formats; PDFs reported as needing pypdf |
| Scanned PDF | `no_text`, not evaluated, OCR hint |
| MD/CSV/HTML reports | Exit 0, identical to previous |
| Encoding | Runs when written as utf-8, cp1252, latin-1, ascii, utf-8-sig |
| ZIP | `testzip()` clean; 19 entries, all UTF-8; one top folder; SKILL.md at the expected path; every packaged file byte-identical to `agensi-skill/`; 0 warranty/liability text; no `.env`, secrets, URLs, caches or binaries; size and SHA-256 match `BUILD_REPORT.json` (hashlib and certutil agree) |
| Frontend | Not re-run: no frontend files changed (passed earlier today) |
