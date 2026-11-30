# Scoring Methodology

## Formula

For each candidate, TalentRank computes up to five **components**. Each is a ratio in [0, 1]:

| Component | Definition | Applicable when |
|---|---|---|
| `required_skills` | required skills evidenced in resume ÷ required skills | the job has ≥1 required skill |
| `preferred_skills` | preferred skills evidenced ÷ preferred skills | the job has ≥1 preferred skill |
| `jd_term_coverage` | Σ weight of job-description terms present in resume ÷ Σ weight of all job-description terms | always (if the job description has content terms) |
| `experience` | min(1, candidate years ÷ required years) | the job states a minimum number of years |
| `education` | 1 if highest degree ≥ required level, else 0 | the job requires a degree *without* "or equivalent experience" |

The score is:

```
score = 100 × Σ (w_i × c_i) / Σ w_i        summed over APPLICABLE components only
```

Default relative weights: required 0.50, preferred 0.15, term coverage 0.20, experience 0.10,
education 0.05. Change them with `--weights`.

### Properties

* **Bounded.** Every c_i is in [0, 1], so the score is in [0, 100]. There is no boosting, curve or cap.
* **Renormalised.** If the job description does not state years of experience, the experience
  component is dropped and the other weights are scaled up proportionally. No candidate loses
  points because the *job description* omitted something.
* **Monotonic.** Adding evidence of a required or preferred skill, a job-description term,
  experience or a qualifying degree can only raise a score, never lower it. More experience than
  required is never penalised (the ratio caps at 1).
* **Batch-independent.** A candidate's score depends only on their resume, the job description and
  the configuration. It does not depend on which other resumes are in the batch, because no
  corpus-level IDF is used. Batches can therefore be merged.
* **Reproducible.** Identical inputs, configuration and `--reference-date` give identical output.
  Ties are broken by required-skill coverage, then alphabetically, and are labelled in `tied_with`.

## How each signal is measured

* **Skills.** Taxonomy aliases are matched with technology-aware boundaries. `C++`, `C#`, `.NET`,
  `Node.js` and `CI/CD` are matched intact. `Java` does not match inside `JavaScript`, and `SQL`
  does not match inside `MySQL`. Ambiguous short names (C, R, Go) only match in list contexts
  such as "C, C++, Java". A skill counts for a candidate only if it is found in **that
  candidate's resume**. Skills in the job description are never attributed to candidates.
  Related skills are not inferred: PostgreSQL does not imply SQL.
* **Required vs preferred.** Job-description lines are classified by section headings
  ("Requirements", "Nice to have") and cue phrases ("preferred", "a plus", "bonus", "must").
  Clauses separated by `;` are classified separately. The default is *required*. Explicit
  `--required` and `--preferred` lists replace detection entirely. Alternatives ("Django or
  FastAPI") are counted as separate requirements, because the engine does not model OR-groups.
* **Job-description term coverage.** Up to 60 job-description content terms (stop words and
  fairness-flagged words removed) are weighted by sublinear frequency (1 + ln tf). Repeated
  emphasis counts more, but with diminishing returns. Coverage is the weighted share present
  in the resume. This captures domain vocabulary such as "payments" or "latency" that is not
  in the taxonomy.
* **Experience.** The larger of (a) an explicit statement such as "6 years of experience" and
  (b) the total of work-history date ranges ("Jan 2020 – Present"), with overlapping ranges
  merged and education lines ignored. Internships count as work history. "Present" resolves to the
  month before `--reference-date` (default: today).
* **Fairness exclusion.** When a job-description sentence references a protected characteristic,
  every term in that sentence is removed from term coverage. Skills named in it still count.
* **Education.** Degree levels are associate/diploma (1), bachelor (2), master (3) and doctorate (4),
  detected from common forms (B.Tech, BSc, MS in, MBA, Ph.D., …). School names are never scored.

## Diagnostics (not scored)

`diagnostics.tf_cosine_similarity` is the cosine similarity of term-frequency vectors, kept for
continuity with the original TF-IDF approach. It is not part of the score.

## Interpretation guidance

* The score measures **how much evidence of the stated requirements the resume text contains**.
  It is not a calibrated probability, a measure of accuracy, or a prediction of performance.
* Treat differences under about 5 points as ties.
* Low `confidence` concerns the *evidence*: scanned pages, a short resume, or few requirements
  detected. It says nothing about the candidate.
* No accuracy benchmark exists for this tool. Validate it on your own past hiring data before
  relying on it.
