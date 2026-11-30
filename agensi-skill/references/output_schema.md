# Output Schema (JSON)

Top level:

| Field | Type | Meaning |
|---|---|---|
| `tool`, `engine_version` | string | `"TalentRank"`, engine version |
| `reference_date` | string | Date used for "Present" in work history |
| `methodology` | string | One-paragraph description of the scoring |
| `weights` | object | Relative weights used |
| `job` | object | What was extracted from the job description (below) |
| `summary` | object | `submitted`, `evaluated`, `not_evaluated`, `highest_score`, `lowest_score` |
| `candidates` | array | Evaluated candidates, best first |
| `not_evaluated` | array | `{name, status, reason}` for files that could not be scored |
| `disclaimer` | string | Must accompany any report |

`job`:

| Field | Meaning |
|---|---|
| `required_skills`, `preferred_skills` | Canonical skill names |
| `requirement_source` | `auto` (parsed) or `explicit` (from `--required`/`--preferred`) |
| `skill_categories` | Skill → category label |
| `min_years_experience` | Number or null |
| `education_requirement` | `{level, label, flexible}` or null. `flexible` = "or equivalent experience". |
| `key_terms` | Top weighted job-description terms used for term coverage |
| `fairness_warnings` | Flagged job-description language (excluded from scoring) |

Each `candidates[]` entry:

| Field | Meaning |
|---|---|
| `rank`, `candidate_id`, `name` | Position, stable id (`C01`… in input order), file name or anonymised label |
| `score` | 0-100, one decimal |
| `tied_with` | Names of candidates with the identical score |
| `confidence` | `high` / `medium` / `low`: quality of the evidence, not of the candidate |
| `components` | Per component: `label`, `applicable`, `value` (0-100), `weight` (normalised share), `points` (contribution) |
| `matched_required`, `matched_preferred` | `[{skill, category, evidence: [quoted lines]}]` |
| `missing_required`, `missing_preferred` | Skill names with no evidence in the resume |
| `other_skills` | Other recognised skills, grouped by category |
| `certifications` | Recognised certifications mentioned |
| `experience` | `{years, basis, evidence}`. `basis` is "stated in resume", "estimated from work-history date ranges" or "not detected". |
| `education` | `{highest, evidence}` |
| `jd_terms_found`, `jd_terms_missing` | Top job-description terms present or absent |
| `strengths`, `gaps` | Evidence-based statements |
| `explanation` | The score arithmetic in words |
| `limitations` | Caveats specific to this candidate's evaluation |
| `extraction_warnings`, `status`, `file_type`, `pages`, `text_chars` | Extraction details |
| `diagnostics.tf_cosine_similarity` | Unscored lexical similarity, for reference |

`generate_report.py --format json --compare A B` returns a list of:
`{a, b, score_difference, headline, components: [{component, a_points, b_points, difference}], reasons: [...]}`.
