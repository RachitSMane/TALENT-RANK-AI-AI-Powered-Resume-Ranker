# Privacy

The buyer-facing statement ships as `agensi-skill/references/privacy_and_fairness.md`. This page
covers both the skill and the web application.

## Data flow

| Component | Where resume data goes | Retention |
|---|---|---|
| Agent skill scripts | Read from local paths into memory | None. Released after scoring. Output only where `--output` points. |
| `talentrank` engine | In-memory only | None |
| Flask API | Multipart upload → memory → JSON response | None. No disk writes, no database, no request-body logging. |
| React frontend | Browser → your Flask server (configured URL) | Results kept in page state until reload; CSV downloaded only on request |

## What is guaranteed (and tested)

* **No network calls.** Evaluation succeeds with sockets disabled
  (`test_runs_fully_offline`, `test_skill_script_runs_with_network_blocked`, and the clean-install
  offline run). The package scanner rejects network modules.
* **No temporary or other files written** during evaluation (`test_no_files_written_and_no_tempfiles`).
* **No full text in output.** A unique non-skill sentence from the resume never appears in the
  result (`test_output_never_contains_full_resume_text`).
* **Contact details redacted** from evidence by default (`test_contact_details_redacted_by_default_and_opt_out`).
* **Logs** contain no resume content (`test_logs_do_not_contain_resume_content`).
* **Anonymised mode** removes file names (`test_anonymize_hides_file_names`).

## What is *not* guaranteed

* Evidence snippets are short quotes from the resume. They can still contain personal details
  that are not e-mails, phones or URLs (for example an employer name). Treat result files as personal data.
* The agent running the skill is outside the scripts' control. SKILL.md instructs it not to send
  resume content to external services, but a misconfigured or non-compliant agent could. Buyers
  should use agents whose data handling they trust.
* The hosted web app's privacy depends on how it is deployed (TLS, access control, server logs).
* File names, which often contain candidate names, appear in results unless `--anonymize` is used.

## Recommendations for operators

Delete result files when the hiring round ends. Use `--anonymize` for first-pass review. Inform
candidates that automated screening assistance is used, where the law requires it (for example
GDPR Articles 13–14 and 22, or NYC Local Law 144).
