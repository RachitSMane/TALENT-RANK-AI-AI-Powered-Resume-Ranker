# Agensi Submission Guide and Listing Draft

> Nothing has been submitted. Publishing, account creation and pricing are your decisions. Agensi
> approval is **not** guaranteed: every new listing is security-scanned, AI-reviewed and approved by a person.

## 1. Package

| Item | Value |
|---|---|
| File | `dist/talentrank-resume-ranker-v1.0.0.zip` (rebuild with `python tools/build_skill.py`) |
| Layout | One top folder `talentrank-resume-ranker/` (matches the SKILL.md `name`, as the format reference requires) |
| Contents | SKILL.md, LICENSE, requirements.txt, 3 scripts, 4 references, examples (job description, 5 synthetic resumes, sample output and report, custom taxonomy). 19 text files. |
| Build checks | Frontmatter, referenced paths, required files, no executables/caches/dot-files, no secrets, no non-example e-mails, no prompt-injection phrases, AST scan of scripts (no network/subprocess/eval/exec/os.system/env access), ≤200 text files, <6M characters. Then the ZIP is extracted to an empty folder and re-run, and must reproduce `sample_output.json`. |
| SHA-256 | Recorded in `dist/BUILD_REPORT.json` |

## 2. Compatibility findings (from Agensi docs, read 2026-11-29)

Sources: `/docs/packaging`, `/docs/review-and-approval`, `/docs/what-you-can-sell`, `/docs/creator-faq`,
`/docs/pricing-your-skill`, `/docs/tools-in-skills`, `/docs/skills-that-use-tools`,
`/learn/skill-md-format-reference`. Note: `/docs/package-your-skill` returns 404; the content lives at `/docs/packaging`.

| Requirement | Status |
|---|---|
| Self-contained; no creator-run server, API or account | Met. Local Python only. |
| Top SKILL.md with `name` and `description` | Met. `name` is lowercase-hyphenated and matches the folder. |
| "Each script runs on its own from a temporary file, so it can't read other files in your package" | Met. Each script is amalgamated and verified by running it alone in an empty folder with `python -I`. |
| No bundled dependencies (site-packages/venv/node_modules) | Met. The buyer installs `pypdf` (only needed for PDFs). |
| No executables | Met. Text files only. Scripts carry Unix mode 0755 per the format reference. |
| Scan: dangerous commands, secrets, env harvesting, network + local data, obfuscation, prompt injection | None present, per our own scan. Agensi's scanner may differ. |
| "Keep the logic in each script under 20 KB … split larger logic into several scripts" (a **guideline**, not in the limits table or the scan checks) | **Deviation:** `run_talentrank.py` has about 56 KB of logic (73 KB total). `validate_inputs.py` (14 KB) and `generate_report.py` (15 KB) comply. See §3. |

### Ambiguities in Agensi's docs

* The packaging page says scripts run from a temporary file. The format reference says scripts
  "must be chmod +x". Both are satisfied.
* The packaging example uses `name: GEO audit` (spaces/capitals). The format reference requires
  lowercase-hyphen. We follow the stricter rule.
* How Python dependencies should be declared is not documented. We declare `pypdf` in
  `requirements.txt` and in SKILL.md, and recommend listing "Python 3.10+" and "pypdf (pip)" under
  **Requires** on the submit form (tested on Python 3.13 only).

## 3. Script-size deviation: justification for reviewers

The engine (parsing, extraction, matching, scoring, explanation) cannot be split into independent
scripts without one of two costs:

1. **Privacy cost.** A first script would have to write an intermediate file holding each resume's
   vocabulary and evidence for a second script to read. That is a second copy of candidate data on disk.
2. **Functional loss.** Explicit `--required` custom skills need the raw resume text at scoring
   time, so a split would break the custom-skill override.

Mitigations for reviewability: the script is plain, commented source. Each original module is
marked with a `# ---- talentrank/<module>.py` header. There is no minification, encoding or dynamic
code. About 16 KB of the 73 KB file is embedded data (skill taxonomy, stop words, fairness phrase
list), which Agensi says doesn't count. The script is ordinary readable Python with no obfuscation. **If Agensi asks for it, the
fallback** is to drop the inline `--format md/csv/html` rendering from `run_talentrank.py` (reports
still come from `generate_report.py`), which saves about 7 KB. That still would not reach 20 KB.

Suggested note for the submission form: *"run_talentrank.py exceeds the 20 KB logic guideline
because the scoring pipeline must run in one process so resume text is never written to disk
between steps. It is plain, sectioned Python with no network access."*

## 4. Listing draft

> **Superseded (2026-11-30):** use `docs/AGENSI_LISTING_CONTENT.md` for the current listing text.
> The draft below is kept for reference only. Its target-user list (for example "staffing
> agencies", "HR operations teams") does not imply a team or organisation licence; each buyer
> holds an individual licence under Agensi's Terms.

**Product name:** TalentRank: Explainable Resume Ranker

**Short description (≈150 chars):**
Rank and compare resumes against a job description locally, with transparent 0–100 scores, missing-skill lists and quoted evidence. No data leaves your machine.

**Detailed description:**
TalentRank turns your AI agent into a careful, consistent first-pass resume screener. Give it a job
description and a folder of resumes (PDF, DOCX, TXT or MD). It returns a ranked shortlist in which
every score is broken down component by component: required-skill coverage, preferred-skill
coverage, job-description term coverage, years of experience, and education. Each skill it credits
is backed by the exact resume line it came from. It also tells you which required skills each
candidate is missing, explains why one candidate outscored another, and writes recruiter-ready
Markdown, CSV or HTML reports.

Everything runs locally in Python. There are no API keys, no accounts, no uploads and no model
downloads. Contact details are redacted from evidence by default, and an anonymised mode
replaces file names for blind review. Job descriptions containing common age-, gender- or other
protected-characteristic wording are flagged, and those sentences are excluded from scoring.

TalentRank is a screening aid, not a hiring decision-maker. Its scores measure evidence of stated
requirements, not job performance, and every report says so.

**Main features**
- Ranks up to 200 resumes per run against one job description (larger sets can be run in batches; scores don't depend on the batch)
- Detects required vs preferred skills automatically, or takes explicit lists
- 141 built-in skills and certifications with 363 aliases, extendable with your own JSON taxonomy
- Handles C++, C#, .NET, Node.js and CI/CD correctly, and avoids false matches such as Java in JavaScript or SQL in MySQL
- Transparent, bounded scores with per-component point breakdowns (identical inputs, settings and reference dates produce the same result)
- Quoted evidence for every credited skill; strengths, gaps, limitations and a confidence level per candidate
- Candidate-vs-candidate explanations ("why did A beat B?")
- Markdown, CSV (spreadsheet-injection safe) and HTML reports
- Detects scanned, encrypted, corrupted and empty files and lists them for manual review
- Offline and private: no network code, no temporary files, contact details redacted by default
- Flags common protected-characteristic wording in job descriptions and removes those sentences from scoring
- Anonymised labels (Candidate 01, 02, …) for blind first-pass review
- Tells you when a resume contains text trying to instruct the AI, and never acts on it

**Target users:** in-house recruiters, hiring managers, technical recruiters, staffing agencies,
startup founders doing their own hiring, and HR operations teams.

**Supported agents:** tested with **Claude Code** (2.1.332, Windows 11): 11 scripted sessions,
the skill auto-invoked in all 11, and all scenarios passed after two fixes (see
`REAL_AGENT_TEST_CHECKLIST.md`). It should work with other agents that read SKILL.md and can run
local Python 3.10+ scripts, but those are **not yet tested**. List only Claude Code as verified.

**Example use cases**
1. "Rank these 40 resumes against our Senior Python Developer job description."
2. "Which required skills is each candidate missing?"
3. "Compare the top five candidates and produce a report for the hiring manager."
4. "Explain why candidate 2 scored higher than candidate 4."
5. "Do a blind first pass with file names replaced by candidate numbers."

**Requirements:** Python 3.10+ (tested on 3.13 only); `pip install pypdf` (only for PDF resumes).

**Limitations:** lexical skill matching (unusual phrasings are missed); built-in taxonomy focused
on software, data and cloud roles (other fields need explicit requirements or a custom taxonomy);
alternatives such as "Django or FastAPI" are counted as separate requirements; skills in projects
count the same as professional use; anonymisation relabels files but does not rewrite quoted
evidence; no built-in OCR for scanned PDFs; English only; soft skills and potential are not
assessed; no accuracy benchmark; not a substitute for human review.

**Privacy:** runs entirely on your machine; no network access; no data stored; evidence snippets
redacted of e-mails, phones and links; optional anonymisation.

**Tags:** recruiting, hr, resume-screening, candidate-ranking, ats, hiring, explainable-ai, privacy, skill-gap
**Category:** HR & Recruiting (primary). Research & Analysis as an optional secondary category, if allowed.

## 5. Pricing recommendation (judgement, not market data)

No Agensi sales data was available, so this is a reasoned suggestion only. Facts from Agensi's
pricing page: one-time pricing starts at $1, card payment from $5; subscriptions from $5/month;
the creator keeps 70%.

* **Recommended: one-time $19** (reasonable range $12–29). The skill has no hosted running costs,
  so a subscription is hard to justify. $19 sits above the $5 card threshold and below an
  impulse-purchase ceiling for business users.
* Consider a launch deal (Agensi allows ≥15% off for up to 7 days).
* Avoid a free tier that requires sign-up elsewhere. Agensi forbids external access codes and free versions on other sites.

## 6. Licence

*(Updated 2026-11-30.)* `agensi-skill/LICENSE` is now a **copyright and licence notice for the
Agensi individual-buyer model**. The earlier organisation licence (organisation-wide use,
employee and contractor access, modification and internal-tool incorporation, termination and
deletion of copies) was removed because it conflicted with Agensi's buyer terms, which Agensi
confirmed it does not vary per listing.

The notice keeps the creator's copyright, ownership and attribution, states that listing through
Agensi transfers no intellectual property, and defers the buyer's licence and its restrictions to
Agensi's Terms of Service. It grants no team, enterprise, modification or redistribution rights.
It also contains an informational responsible-use notice and a data-handling statement. It has
no warranty-disclaimer or limitation-of-liability clause (removed by your decision on 2026-11-30).
See `AGENSI_FINAL_COMPLIANCE_AUDIT.md` §3. The generated scripts carry a matching header.

## 7. Manual steps before submitting

See `RELEASE_READINESS.md` for the current, complete list.
