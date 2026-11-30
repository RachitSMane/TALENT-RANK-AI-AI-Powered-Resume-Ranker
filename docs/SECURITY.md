# Security

## Controls implemented

| Area | Control | Test |
|---|---|---|
| Debug | `debug` only when `FLASK_DEBUG=1`; binds to `127.0.0.1` by default | `test_uses_talentrank_engine_and_debug_off` |
| CORS | Allow-list via `TALENTRANK_ALLOWED_ORIGINS` (default: local dev servers), `/rank` only, POST only | `test_cors_allowlist`, `test_cors_configurable` |
| Request size | `MAX_CONTENT_LENGTH` (~126 MB), 25 files per request, 10 MB per file; JSON 413 | `test_request_size_limit`, `test_too_many_files` |
| File validation | Extension allow-list plus content signature (`%PDF-`, ZIP header) | `test_renamed_text_file_fails_signature_check`, `test_unsupported_types_rejected` |
| Malicious / corrupt files | Every parser call is wrapped. Errors are per-file and generic. Page cap 20, text cap 200k characters, DOCX body cap 30 MB (zip-bomb guard) | `test_corrupted_pdf_does_not_raise`, `test_docx_without_body_and_zip_bomb_guard` |
| Error leakage | 500s return a generic message. Only the exception *type* is logged. | `test_internal_errors_are_generic`, `test_corrupted_error_message_is_generic` |
| Path traversal | Uploads are never written to disk. Display names are reduced to a sanitised basename. | `test_path_traversal_filename_sanitised`, `test_safe_display_name` |
| CSV injection | Cells starting with `= + - @ \t \r` are prefixed with `'` (Python and frontend export) | `test_csv_injection_neutralised` |
| HTML injection | All report HTML is escaped | `test_html_escapes_content` |
| Headers | `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Cache-Control: no-store`, CSP | `test_health` |
| Dependencies | Version-bounded in `BACKEND/requirements.txt`. spaCy, scikit-learn and numpy removed from the runtime path. | n/a |
| Skill package | No network modules, subprocess, eval/exec, `os.system`, environment access or secrets (AST and regex scan in `tools/build_skill.py`) | `test_package_passes_validation`, `test_engine_source_has_no_network_or_dynamic_execution` |
| Prompt injection | SKILL.md tells the agent to treat resume content strictly as data | manual review |

## Residual risks and recommendations

* **Production deployment.** `app.run` is Flask's development server. For any non-local deployment,
  use a WSGI server (gunicorn or waitress) behind TLS and add authentication and rate limiting.
  No authentication exists today.
* **PDF parser.** pypdf is pure Python, but a crafted PDF could still consume CPU. The size and page
  caps limit this. A per-request timeout (WSGI worker timeout) is advisable when hosting.
* **Dependency audit.** `pip-audit` was not run, because it would need network access to a
  vulnerability database. Run `pip install pip-audit && pip-audit -r BACKEND/requirements.txt`
  before deploying.
* **Frontend dependencies.** `npm audit fix` (non-breaking, within the declared ranges) updated
  react-router to 7.18.7, zod to 4.6.7, lodash, and the vite/rollup/postcss toolchain. Result: 0
  production vulnerabilities and 0 high/critical overall. 7 moderate advisories remain in the
  typescript-eslint lint tooling (dev only, not in the built bundle).
* **Resume prompt injection.** Real-agent test T7 showed that an agent may obey a "don't mention
  this" note inside a resume. SKILL.md now requires disclosing such text, and the re-test passed.
  Scores are unaffected by such notes because scoring is deterministic code.

## Reporting a vulnerability

Contact the maintainer privately through the GitHub repository rather than opening a public issue.
