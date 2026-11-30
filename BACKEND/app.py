"""TalentRank Flask API (hardened).

Uses the shared ``talentrank`` engine. Resumes are processed in memory only:
nothing is written to disk, logged, or sent to external services.

Configuration (environment variables):
  TALENTRANK_ALLOWED_ORIGINS  comma-separated CORS origins (default: local dev servers)
  FLASK_DEBUG                 "1" enables debug mode; NEVER enable on a reachable host
  TALENTRANK_HOST / _PORT     bind address (default 127.0.0.1:5000)
"""
import logging
import os
import sys

from flask import Flask, jsonify, request
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from talentrank import ValidationError, evaluate  # noqa: E402
from talentrank.validation import MAX_FILE_BYTES  # noqa: E402

MAX_WEB_FILES = 25
DEFAULT_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173"

logger = logging.getLogger("talentrank.api")


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_WEB_FILES * MAX_FILE_BYTES // 2 + 1024 * 1024  # ~126 MB hard cap
    origins = [o.strip() for o in os.environ.get("TALENTRANK_ALLOWED_ORIGINS", DEFAULT_ORIGINS).split(",") if o.strip()]
    CORS(app, resources={r"/rank": {"origins": origins}}, methods=["POST"], max_age=600)

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        return response

    @app.errorhandler(413)
    def too_large(_error):
        return jsonify({"error": "Upload too large. Each resume must be under 10 MB."}), 413

    @app.errorhandler(404)
    def not_found(_error):
        return jsonify({"error": "Not found"}), 404

    @app.errorhandler(405)
    def method_not_allowed(_error):
        return jsonify({"error": "Method not allowed"}), 405

    @app.get("/health")
    def health():
        return jsonify({"status": "ok"})

    @app.post("/rank")
    def rank_resumes():
        try:
            job_description = request.form.get("job_description", "")
            uploads = request.files.getlist("resumes")
            if not uploads:
                raise ValidationError("at least one resume is required")
            if len(uploads) > MAX_WEB_FILES:
                raise ValidationError(f"too many resumes (maximum {MAX_WEB_FILES} per request)")
            files = []
            for upload in uploads:
                data = upload.stream.read(MAX_FILE_BYTES + 1)  # in memory; never saved
                files.append((upload.filename or "unnamed", data))
            result = evaluate(job_description, files)
        except ValidationError as exc:
            return jsonify({"error": str(exc)}), 400
        except HTTPException:
            raise  # e.g. 413 RequestEntityTooLarge -> handled by its error handler
        except Exception as exc:  # never echo internals or document content
            logger.error("ranking failed: %s", type(exc).__name__)
            return jsonify({"error": "Internal error while ranking resumes."}), 500
        return jsonify(to_legacy_response(result))

    return app


def _badge(score: float) -> str:
    if score >= 75:
        return "Strong Match"
    if score >= 50:
        return "Moderate Match"
    return "Limited Match"


def to_legacy_response(result: dict) -> dict:
    """Keep the original response shape for the existing frontend and add the explainable fields."""
    results = []
    for c in result["candidates"]:
        matched = [m["skill"] for m in c["matched_required"] + c["matched_preferred"]]
        results.append({
            "name": c["name"],
            "score": c["score"],
            "rank": c["rank"],
            "keywords": matched[:8],  # only skills evidenced in THIS candidate's resume
            "insight": (c["strengths"][0] if c["strengths"] else "Few of the job's stated requirements were found in this resume."),
            "badge": _badge(c["score"]),
            "missing_skills": c["missing_required"],
            "explanation": c["explanation"],
            "strengths": c["strengths"],
            "gaps": c["gaps"],
            "limitations": c["limitations"],
            "confidence": c["confidence"],
            "components": c["components"],
        })
    return {"success": True, "results": results, "not_evaluated": result["not_evaluated"],
            "job": result["job"], "disclaimer": result["disclaimer"]}


app = create_app()

if __name__ == "__main__":
    app.run(host=os.environ.get("TALENTRANK_HOST", "127.0.0.1"),
            port=int(os.environ.get("TALENTRANK_PORT", "5000")),
            debug=os.environ.get("FLASK_DEBUG") == "1")
