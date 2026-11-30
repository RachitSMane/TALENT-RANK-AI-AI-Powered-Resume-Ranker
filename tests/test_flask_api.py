"""Integration tests for the hardened Flask API (BACKEND/app.py)."""
import importlib.util
import io
import os

import pytest

from conftest import JOB_DESCRIPTION, PARTIAL_RESUME, ROOT, STRONG_RESUME, make_pdf

flask = pytest.importorskip("flask")


def _load_app_module():
    spec = importlib.util.spec_from_file_location("talentrank_backend_app", os.path.join(ROOT, "BACKEND", "app.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def backend(monkeypatch):
    monkeypatch.delenv("TALENTRANK_ALLOWED_ORIGINS", raising=False)
    module = _load_app_module()
    app = module.create_app()
    app.testing = True
    return module, app, app.test_client()


def _post(client, files, jd=JOB_DESCRIPTION, headers=None):
    data = {"job_description": jd, "resumes": [(io.BytesIO(content), name) for name, content in files]}
    return client.post("/rank", data=data, content_type="multipart/form-data", headers=headers or {})


def test_uses_talentrank_engine_and_debug_off(backend):
    module, app, _ = backend
    assert module.evaluate.__module__ == "talentrank.engine"
    assert app.debug is False


def test_health(backend):
    response = backend[2].get("/health")
    assert response.status_code == 200 and response.get_json() == {"status": "ok"}
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_rank_preserves_legacy_shape(backend):
    response = _post(backend[2], [("strong.pdf", make_pdf([STRONG_RESUME.splitlines()])),
                                  ("partial.txt", PARTIAL_RESUME.encode())])
    assert response.status_code == 200
    body = response.get_json()
    assert body["success"] is True and len(body["results"]) == 2
    first = body["results"][0]
    for key in ("name", "score", "rank", "keywords", "insight", "badge"):  # consumed by LiveDemo.tsx
        assert key in first
    assert isinstance(first["score"], (int, float)) and isinstance(first["keywords"], list)
    assert first["name"] == "strong.pdf" and first["rank"] == 1
    partial = body["results"][1]
    assert "Django" not in partial["keywords"] and "Django" in partial["missing_skills"]
    assert "disclaimer" in body and "not_evaluated" in body


def test_rank_reports_invalid_files_without_failing(backend):
    response = _post(backend[2], [("ok.txt", STRONG_RESUME.encode()), ("bad.pdf", b"not a pdf"),
                                  ("evil.exe", b"MZ....")])
    body = response.get_json()
    assert response.status_code == 200 and len(body["results"]) == 1
    assert {s["name"] for s in body["not_evaluated"]} == {"bad.pdf", "evil.exe"}


def test_missing_inputs_return_400(backend):
    client = backend[2]
    assert _post(client, [], jd=JOB_DESCRIPTION).status_code == 400
    response = _post(client, [("a.txt", STRONG_RESUME.encode())], jd="")
    assert response.status_code == 400 and "job description" in response.get_json()["error"]


def test_too_many_files(backend):
    module, _, client = backend
    files = [(f"r{i}.txt", STRONG_RESUME.encode()) for i in range(module.MAX_WEB_FILES + 1)]
    assert _post(client, files).status_code == 400


def test_request_size_limit(backend):
    _, app, client = backend
    app.config["MAX_CONTENT_LENGTH"] = 1000
    response = _post(client, [("big.txt", b"x" * 5000)])
    assert response.status_code == 413 and "too large" in response.get_json()["error"]


def test_internal_errors_are_generic(backend, monkeypatch):
    module, _, client = backend

    def boom(*_a, **_k):
        raise RuntimeError("C:\\secret\\path leaked SECRET_DETAIL")

    monkeypatch.setattr(module, "evaluate", boom)
    response = _post(client, [("a.txt", STRONG_RESUME.encode())])
    assert response.status_code == 500
    assert "SECRET_DETAIL" not in response.get_data(as_text=True)


def test_cors_allowlist(backend):
    client = backend[2]
    ok = _post(client, [("a.txt", STRONG_RESUME.encode())], headers={"Origin": "http://localhost:3000"})
    assert ok.headers.get("Access-Control-Allow-Origin") == "http://localhost:3000"
    evil = _post(client, [("a.txt", STRONG_RESUME.encode())], headers={"Origin": "https://evil.example"})
    assert "Access-Control-Allow-Origin" not in evil.headers


def test_cors_configurable(monkeypatch):
    monkeypatch.setenv("TALENTRANK_ALLOWED_ORIGINS", "https://app.example")
    app = _load_app_module().create_app()
    response = _post(app.test_client(), [("a.txt", STRONG_RESUME.encode())], headers={"Origin": "https://app.example"})
    assert response.headers.get("Access-Control-Allow-Origin") == "https://app.example"


def test_path_traversal_filename_sanitised(backend):
    response = _post(backend[2], [("../../../etc/passwd.txt", STRONG_RESUME.encode())])
    assert response.get_json()["results"][0]["name"] == "passwd.txt"


def test_get_on_rank_not_allowed(backend):
    assert backend[2].get("/rank").status_code == 405
