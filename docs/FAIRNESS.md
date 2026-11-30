# Fairness

## What the system does

1. **Uses no protected attributes.** Scoring inputs are limited to skills, job-description terms,
   years of experience and degree level. Adding gender, age, marital status, religion, nationality
   or disability statements to a resume changes **no** component of its score. This is verified by
   `test_protected_characteristics_do_not_change_scores`.
2. **Flags discriminatory job descriptions.** References to age (and proxies such as "digital
   native" or "recent graduates only"), gender, family status, religion, race/ethnicity/national
   origin ("native English speaker"), disability/health, appearance and citizenship are reported in
   `job.fairness_warnings` and excluded from term scoring. Patterns were tuned to avoid technical
   false positives such as "race condition", "single-page app", "model weights" and "disabled
   feature flag" (`test_fairness_scan_avoids_common_technical_false_positives`).
3. **Does not penalise seniority.** The experience ratio caps at 1.
4. **Flexible degrees.** "Or equivalent experience" disables the education component.
5. **Is transparent.** Every score is decomposed, and every credited skill is quoted.
6. **Supports blind review** with `--anonymize`.
7. **States clearly that this is not a decision.** Every result includes the disclaimer. Scores are
   never described as probabilities. Unreadable resumes are listed for manual review instead of
   receiving a score.

## What it cannot guarantee

Keyword filtering and the exclusion of protected attributes **do not make the system fair**:

* **Proxy and vocabulary effects.** Candidates who describe the same skill in different words, for
  example because of a different industry, country, language background or career break, score
  lower. That can correlate with protected groups.
* **Years-of-experience requirements correlate with age.** Degree requirements correlate with
  socio-economic background.
* **The job-description scan is a word list.** It catches common phrasings only, and it cannot
  judge whether a requirement is job-related.
* **No adverse-impact testing has been done.** No real applicant data was used. Selection-rate
  parity across groups (for example the four-fifths rule) is untested.
* **Resume quality varies** with access to coaching and templates.

## Required practices for users

Review every candidate a human would otherwise have reviewed, especially low scorers. Monitor
outcomes for adverse impact. Use explicit, job-related requirements. Follow local law: NYC LL144
bias audits, the EU AI Act (recruitment is a high-risk use), EEOC guidance, and GDPR Article 22.
