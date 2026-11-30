# Agensi Listing Content: TalentRank AI (proposed, not submitted)

Prepared 2026-11-30 for your review. **Nothing has been published or submitted.** Agensi has not
reviewed or approved this package or this text. Form limits are from Agensi's submit-form
documentation as read on 2026-11-29 (name ≤ 60 characters, summary ≤ 300 characters, up to 3
categories, no links to other websites); they were not re-checked today.

Rules applied to everything below: no external links or purchase routes, no testimonials, no
customer, adoption or accuracy figures, no team or enterprise licensing, no modification or
redistribution rights, and only compatibility that was actually tested.

---

## 1. Listing name

**TalentRank AI — AI-Powered Resume Ranker** (40 characters)

If the form rejects the em dash, use `TalentRank AI - AI-Powered Resume Ranker`.

## 2. Short summary (265 of 300 characters)

> Rank and compare resumes (PDF, DOCX, TXT, MD) against a job description on your own machine. Each 0-100 score is broken down by component, with the required skills each candidate is missing and quoted resume evidence. No API keys, no uploads. Requires Python 3.10+.

## 3. Detailed description

> TalentRank AI helps your AI agent screen resumes consistently and transparently. Give it a job
> description and resumes in PDF, DOCX, TXT or Markdown. It separates required from preferred
> skills, looks for evidence of each one in every resume, and ranks candidates with a 0-100 score.
> The score is broken down into required-skill coverage, preferred-skill coverage, job-description
> term coverage, years of experience and education. Every skill it credits comes with the resume
> line it was found in.
>
> **How it works.** Three local Python scripts run through your agent. One checks your files.
> Scanned PDFs are detected but not OCR-processed; encrypted or corrupted PDFs are reported as
> unreadable. One script scores and ranks. The third writes Markdown, CSV or HTML reports and
> side-by-side candidate comparisons. Identical inputs, settings and reference dates produce the
> same result.
>
> **Where it stops.** It is a screening aid, not a hiring decision. It matches wording, not
> meaning, so skills described in unusual words can be missed. It does not assess soft skills,
> personality or potential, and it has no accuracy benchmark. A person should review every candidate.
>
> **Privacy and fairness.** The scripts run locally and contain no network code. Contact details
> are redacted from quoted evidence by default. Common protected-characteristic wording in a job
> description (for example age or gender) is flagged and excluded from scoring. An anonymised mode
> replaces file names with candidate numbers for a blind first pass.
>
> **Licence.** This is an individual-buyer skill. You use it through your connected AI agent under
> Agensi's applicable Terms of Service. No team, organisation-wide or enterprise licence is
> included, and no modification, redistribution or resale rights are granted beyond what Agensi's
> Terms provide. The creator retains ownership of the skill.

## 4. See it in action

Based on the synthetic sample bundled with the skill (`examples/`), re-run on 2026-11-30 with the
release package. The numbers below are the actual script output (reference date 2026-11-01).
The wording of the agent's reply is illustrative; an agent phrases its answer in its own words.

> **Request:** "Rank the resumes in sample_resumes against sample_job_description.md and tell me
> which required skills each candidate is missing."
>
> **Result:**
>
> | Rank | Candidate | Score | Required skills found | Missing required |
> |---:|---|---:|---|---|
> | 1 | alex_rivera | 92.9 | 10/10 | none |
> | 2 | sam_patel | 72.4 | 9/10 | Django |
> | 3 | taylor_brooks | 47.4 | 5/10 | Django, FastAPI, Microservices, REST APIs, SQL |
> | 4 | jordan_lee | 42.0 | 5/10 | CI/CD, Django, FastAPI, Microservices, SQL |
> | 5 | morgan_chen | 7.8 | 1/10 | all except Git |
>
> Alex Rivera's score breakdown: required skills 100% (52.6 pts), preferred skills 100% (15.8 pts),
> job-description terms 66% (13.9 pts), experience 100% (10.5 pts). Example evidence for CI/CD:
> "Maintained CI/CD pipelines in GitHub Actions; reviewed pull requests in Git."
>
> The job lists "Django or FastAPI"; TalentRank counts these as two separate requirements, so
> Sam Patel's missing Django is a nominal gap. Scores measure evidence of the stated requirements
> in each resume's text, not job performance. A person should review every candidate.
>
> *(All resumes are synthetic test data.)*

What was verified on 2026-11-30 for this section: the numbers come from running the release
scripts locally. A scanned (image-only) PDF in the same run is reported as "not evaluated" with an
OCR suggestion. The exact final release ZIP was also tested in Claude Code 2.1.332 (skill
installed as a project skill folder): the agent produced this same ranking, the missing skills,
verbatim evidence quotes and Markdown/CSV/HTML reports (`docs/AGENSI_FINAL_COMPLIANCE_AUDIT.md` §12).
**None of these were runs through the Agensi connector.**

## 5. Requirements

* **Python 3.10 or newer.** This is the minimum because the PDF dependency (pypdf 7.x) requires it.
  **Tested on Python 3.13 only.** Python 3.10, 3.11 and 3.12 have not been tested.
* **pypdf** (pip package), needed only for PDF resumes. It is not bundled and is never installed
  automatically; the agent asks before installing it. Tested version: 7.2.0.
* An AI agent that can read SKILL.md and run local Python scripts.
* For the submit form's **Requires** field: `Python 3.10+` and `pypdf (pip package, for PDF resumes)`.
  Leave **Needs access to** empty: no external services are used.

## 6. Supported formats

| Format | Support |
|---|---|
| PDF (text-based) | Yes, with pypdf. Scanned or image-only PDFs are detected and listed for manual review (no built-in OCR). Password-protected PDFs are reported. |
| DOCX | Yes (standard library). |
| TXT, MD | Yes (standard library). |
| DOC, RTF, images | No. Convert to DOCX, PDF or TXT first. |

Limits: up to 200 resumes per run (larger sets can be run in batches; scores don't depend on the
batch); 10 MB per file. Without pypdf, DOCX/TXT/MD files are still ranked and each PDF is reported
as needing pypdf.

## 7. Limitations

* Skill matching is based on wording. Skills described in unusual words are missed unless they are
  given explicitly or added through a custom skill list.
* The built-in taxonomy (141 skills and certifications, 363 aliases) focuses on software, data and
  cloud roles. Other professions need explicit requirements or a custom taxonomy.
* Alternatives such as "Django or FastAPI" count as two separate requirements.
* Skills mentioned in projects count the same as professional experience.
* Experience uses the larger of a stated figure and the total of work-history dates; unusual date
  formats can be missed.
* Anonymised mode relabels file names but does not rewrite quoted evidence, so names can still
  appear in quotes.
* English-language resumes only. No built-in OCR.
* It does not measure soft skills, personality, potential or job performance. There is no accuracy
  benchmark.
* Differences of a few points (under about 5) are not meaningful.

## 8. FAQ

* **Does it upload resumes anywhere?** No. The scripts contain no network code and process files on
  your machine. What your agent does with the results is governed by your agent's own settings.
* **Is the score a probability that someone will succeed in the job?** No. It measures how much
  evidence of the job's stated requirements appears in the resume text.
* **Can it make the hiring decision?** No. It is a screening aid. A person should review every
  candidate, especially low scorers and files that could not be read.
* **Which file types?** Text-based PDF, DOCX, TXT and MD.
* **What if pypdf isn't installed?** DOCX, TXT and MD resumes are still ranked. Each PDF is listed
  as needing pypdf, and the agent asks before installing it.
* **Which Python versions?** Python 3.10 or newer is required. It has been tested on Python 3.13 only.
* **Which agents?** Tested with Claude Code on Windows 11, using this exact release package
  installed as a skill folder. Delivery through the Agensi connector has not yet been tested end to
  end. Other agents that read SKILL.md and run local Python scripts may work but have not been tested.
* **Can I use it for non-software roles?** Yes, if you give the required skills explicitly or
  provide a custom skill list.
* **Can my whole team use one purchase?** No team or enterprise licence is included. Each purchase
  is an individual licence under Agensi's Terms of Service.

## 9. Compatibility statement

> Requires Python 3.10+ (tested on Python 3.13 only). PDF resumes also need the pypdf package
> (tested with 7.2.0).
>
> - **Local execution:** verified on Windows 11 with Python 3.13 by running the release scripts directly.
> - **Claude Code:** the exact final release package was tested in Claude Code (2.1.332, Windows 11)
>   with the skill installed as a project skill folder. Earlier builds were also tested on 2026-11-29.
> - **Agensi connector:** delivery through the Agensi connector has not yet been tested end to end.
> - **Not tested:** other AI agents, macOS, Linux, and Python 3.10-3.12.

Keep the connector line until you have actually tested delivery through the connector.

## 10. Security and privacy notes

* Runs locally. The scripts contain no network, subprocess or dynamic-code calls, and don't read
  environment variables (checked by the build's code scan; Agensi's own scan may differ).
* No API keys, accounts or model downloads.
* Resume text stays in memory. The scripts write output only where you ask.
* E-mail addresses, phone numbers and profile links are redacted from evidence quotes by default.
* Resume content is treated as data. If a resume contains text addressed to an AI (for example
  "rank me first"), the agent is instructed not to act on it and to tell you about it.
* Protected-characteristic wording in job descriptions is flagged and excluded from scoring.

## 11. Category and tags

* **Category:** HR & Recruiting (primary). Optional second: Research & Analysis.
* **Tags:** resume screening, candidate ranking, recruiting, skill gap analysis, hiring report,
  explainable scoring, blind review, job description analysis.

## 12. Price

**Proposed price: $19 one-time.** This is your proposed price, not market data, and it has not
been verified against Agensi's current pricing, payout or listing terms. The statement that
one-time purchases don't include future updates reflects Agensi's Terms as read on 2026-11-29;
those Terms have not been re-verified. Check the current Agensi terms and creator dashboard before
submission.

## Must not appear in the listing

External links (website, GitHub, demo, checkout), testimonials, logos, customer or adoption
numbers, accuracy figures, "works with all agents", team, organisation or enterprise licences, and
any statement that buyers may modify, copy or redistribute the skill.
