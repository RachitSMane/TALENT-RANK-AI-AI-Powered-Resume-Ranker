# Scoring Methodology

The buyer-facing specification is shipped with the skill:
[`agensi-skill/references/scoring_methodology.md`](../agensi-skill/references/scoring_methodology.md).
This page adds developer notes and documents what changed from the original ranker.

## Formula (summary)

```
score = 100 × Σ (w_i × c_i) / Σ w_i      over applicable components i, each c_i ∈ [0, 1]
```

| Component | Default weight | Applicable when |
|---|---|---|
| required_skills | 0.50 | job has required skills |
| preferred_skills | 0.15 | job has preferred skills |
| jd_term_coverage | 0.20 | job has content terms |
| experience | 0.10 | job states minimum years |
| education | 0.05 | job requires a degree without "or equivalent" |
| semantic_similarity | 0.00 | only if a local model scorer is passed through the Python API and given a weight |

Configure weights with `ScoringConfig.weights` (Python) or `--weights key=value,...` (CLI).

## What changed from the original `ranker.py`

| Original | Now |
|---|---|
| `score*100`, then `+55` if below 55, capped at 98: non-monotonic and not bounded by evidence | A weighted sum of coverage ratios with no offsets or caps |
| TF-IDF IDF fitted on the batch, so scores depended on the other resumes | Batch-independent signals |
| One opaque number | A per-component breakdown whose points sum to the score (tested) |
| Keywords taken from resume + job description combined | Skills only from the candidate's own resume, with evidence |

## Verified properties (see `tests/test_scoring.py`)

* Bounded in [0, 100] across varied inputs, including extreme ones.
* Component points sum to the score (±0.1 rounding).
* An unrelated resume scores below 10 (the legacy floor was 55).
* A resume containing all of the job description's content and the required years scores 100.
* Adding evidence never lowers a score. More experience than required is never penalised.
* Identical inputs, settings and reference date give identical JSON. A candidate scores the same alone or in a batch.
* Ties are broken deterministically and labelled.
* Scenarios A–G (all skills, some, preferred-only, none, missing degree, project-only skills,
  ambiguous dates) produce the expected, explainable ordering.

## Known methodological limitations

* Lexical matching only. Synonyms outside the alias list are missed. PostgreSQL does not imply SQL.
* Skills mentioned in projects count the same as skills used professionally (scenario F).
* Required/preferred detection is heuristic. Use explicit lists for important decisions.
* Job-description term coverage rewards resumes that reuse the posting's vocabulary.
* Weights are judgement-based defaults. They are **not** fitted to hiring outcomes, because no
  labelled data exists, and no accuracy figure is claimed.
