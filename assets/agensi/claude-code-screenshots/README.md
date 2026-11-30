# Claude Code screenshots: TalentRank AI as an installed skill (captured 2026-11-30)

These are real window captures of Claude Code running the TalentRank skill, which is what an
Agensi buyer gets. Nothing has been uploaded to Agensi.

## How they were made

- **Package:** the exact release ZIP `dist/talentrank-resume-ranker-v1.0.0.zip` (62,082 bytes,
  SHA-256 `c143094060b20f5d8a0999104103ed68e796aed40db9266834d58d0424f5bc13`). It was extracted
  into `.claude/skills/` of a new, empty temporary project. All 19 files were checked byte for byte
  against the ZIP.
- **Data:** only the synthetic examples bundled in the ZIP. `examples/sample_job_description.md`
  was copied to `job_description.md`, and the five `examples/sample_resumes/*.md` files to
  `resumes/`.
- **Agent:** Claude Code 2.1.332 (Opus 5.5), interactive mode, in Windows Terminal on Windows 11.
  - Permission mode was "manual" (the default).
  - Allowed tools: Python, `ls`, Read, Glob, Grep, Write and Skill.
  - Blocked: web access and pip.
  - Project settings only, no MCP servers.
- **One conversation:** all four questions were asked in the same session, typed into the real input box:
  1. "Use the TalentRank skill to screen the resumes in the resumes folder against
     job_description.md. Use reference date 2026-11-01. Show me the ranking table."
  2. "For sam_patel, break the score down by component and show the quoted resume evidence for each skill."
  3. "Which required and preferred skills is each candidate missing? Show it as a table."
  4. "Generate the evaluation report as HTML, Markdown and CSV in a reports folder, then list the output files."
- **Capture:**
  - The terminal window was captured with the Windows `PrintWindow` API at 2400×1500 (in
    `full-resolution/`), then resampled to 1440×900. Nothing was drawn, cropped or edited.
  - Earlier parts of the conversation were reached with Claude Code's own Page Up scrolling; that
    is why some images show its "Jump to bottom (ctrl+End)" hint.
- **Permission prompts:** Claude Code asked for approval twice, before running the ranking command
  and before generating the reports. Both were approved by a person at the keyboard; no
  approval was automated.

## What each screenshot shows

| File | Shows |
|---|---|
| `01-skill-invocation.png` | Claude Code's header (v2.1.332), the request, and `Skill(talentrank-resume-ranker)` → "Loaded skill". The agent picks up the installed skill by itself. |
| `02-resume-screening.png` | The agent runs the bundled `run_talentrank.py` on `job_description.md` and `resumes/` with `--reference-date 2026-11-01`, shown in Claude Code's approval prompt. This is what a buyer sees when the agent runs a local script. |
| `03-candidate-ranking.png` | The ranking table: 92.9 / 72.4 / 47.4 / 42.0 / 7.8, required skills found, missing required skills and confidence. Below it are the requirements the tool detected and a note that "Django or FastAPI" is counted as two requirements (a documented limitation). |
| `04-explainable-evaluation.png` | Sam Patel's component breakdown: coverage × weight = points per component, totalling 72.4. It also explains why education was not scored and how the weights were rescaled. |
| `04b-resume-evidence.png` (optional) | Quoted resume lines behind each matched skill, "No evidence found" for Django, and the preferred-skill evidence. |
| `05-skill-gap-analysis.png` | Missing required and missing preferred skills for every candidate. Text below the table explains that "missing" means no evidence in the resume text, not proof the person lacks the skill. |
| `06-final-report.png` | The reports the skill wrote (`reports/talentrank_report.html`, `.md`, `.csv`) with sizes and contents, plus the agent's check that the "screening aid, not a hiring decision" disclaimer is included. |

## What is tool output and what is the agent's wording

- **From the skill's scripts:** the scores, component points, matched and missing skills, evidence
  quotes, confidence, years of experience and the report files. The reports written in this
  session are byte-identical to running `generate_report.py` directly on the same inputs.
- **Written by the agent:** the table layout and the commentary. This includes two what-if figures:
  - "about 77.7" if Django/FastAPI counted as one requirement, which the agent labels "by my arithmetic";
  - remarks about Sam's experience.

  These are the agent's own reasoning, not values computed by TalentRank. A different agent, or
  another run, will word its answers differently.

## Limitations visible in these screenshots (deliberately not hidden)

- Alternatives such as "Django or FastAPI" are scored as separate requirements.
- Matching is by wording; skills described in other words are missed.
- Confidence is "medium" because the sample resumes are short.
- Experience is estimated from date ranges and can differ from what a resume states.
- The education requirement is not scored when the job accepts "or equivalent experience".
- Every answer repeats that TalentRank is a screening aid and that a person should review every candidate.

## Not shown or not tested here

- **Delivery through the Agensi connector:** the skill was installed from the ZIP as a project
  skill folder.
- **Other AI agents, macOS and Linux.**
- **PDF/DOCX resumes:** the bundled examples are Markdown; PDF support needs the pypdf package.

The window title "TalentRankCC" is a label set for the capture. The paths in the images are a
temporary test folder.
