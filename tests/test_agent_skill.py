"""The shipped Agensi skill: package validity, up-to-date scripts, and standalone execution."""
import json
import os
import runpy
import shutil
import socket
import subprocess
import sys
import zipfile

import pytest

import build_skill
from conftest import ROOT

SKILL = os.path.join(ROOT, "agensi-skill")
SCRIPTS = os.path.join(SKILL, "scripts")
EXAMPLES = os.path.join(SKILL, "examples")


def test_skill_md_frontmatter():
    with open(os.path.join(SKILL, "SKILL.md"), encoding="utf-8") as handle:
        fm = build_skill.parse_frontmatter(handle.read())
    assert fm["name"] == "talentrank-resume-ranker"
    assert 100 < len(fm["description"]) <= 1024
    assert fm["version"] == "1.0.0"


def test_package_passes_validation():
    report = build_skill.validate_package(SKILL)
    assert report["errors"] == []
    assert set(report["info"]["referenced_paths"]) >= {"scripts/run_talentrank.py", "scripts/generate_report.py",
                                                      "scripts/validate_inputs.py"}


@pytest.mark.parametrize("name", list(build_skill.SCRIPTS))
def test_generated_scripts_are_up_to_date(name):
    description, modules, entry = build_skill.SCRIPTS[name]
    expected, _ = build_skill.amalgamate(description, modules, entry)
    with open(os.path.join(SCRIPTS, name), encoding="utf-8") as handle:
        assert handle.read() == expected, "run: python tools/build_skill.py"


def _run_alone(tmp_path, script, args, cwd):
    lone_dir = tmp_path / ("solo_" + script.replace(".", "_"))
    lone_dir.mkdir(exist_ok=True)
    shutil.copy(os.path.join(SCRIPTS, script), lone_dir / script)
    return subprocess.run([sys.executable, "-I", str(lone_dir / script)] + args, cwd=cwd,
                          capture_output=True, text=True, encoding="utf-8", timeout=120)


def test_scripts_run_standalone_end_to_end(tmp_path):
    work = tmp_path / "work"
    shutil.copytree(EXAMPLES, work)
    check = _run_alone(tmp_path, "validate_inputs.py", ["--job", "sample_job_description.md", "sample_resumes"], work)
    assert check.returncode == 0, check.stdout + check.stderr
    assert json.loads(check.stdout)["ready"] is True

    run = _run_alone(tmp_path, "run_talentrank.py", ["--job", "sample_job_description.md", "sample_resumes",
                                                     "--reference-date", build_skill.REFERENCE_DATE, "--output", "out.json"], work)
    assert run.returncode == 0, run.stderr
    result = json.loads((work / "out.json").read_text(encoding="utf-8"))
    with open(os.path.join(EXAMPLES, "sample_output.json"), encoding="utf-8") as handle:
        assert result == json.load(handle)  # reproducible
    assert [c["name"] for c in result["candidates"]][0] == "alex_rivera.md"

    report = _run_alone(tmp_path, "generate_report.py", ["out.json", "--format", "md", "--compare", "1", "2",
                                                         "--output", "report.md"], work)
    assert report.returncode == 0, report.stderr
    assert "## Comparison:" in (work / "report.md").read_text(encoding="utf-8")


def test_skill_script_runs_with_network_blocked(monkeypatch, tmp_path, capsys):
    def blocked(*_a, **_k):
        raise AssertionError("network access attempted")
    monkeypatch.setattr(socket, "socket", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)
    monkeypatch.chdir(EXAMPLES)
    out = tmp_path / "r.json"
    monkeypatch.setattr(sys, "argv", ["run_talentrank.py", "--job", "sample_job_description.md", "sample_resumes",
                                      "--reference-date", build_skill.REFERENCE_DATE, "--output", str(out)])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(os.path.join(SCRIPTS, "run_talentrank.py"), run_name="__main__")
    assert exit_info.value.code == 0 and out.exists()


def test_bad_input_gives_clean_error(tmp_path):
    proc = _run_alone(tmp_path, "run_talentrank.py", ["--job-text", "tiny", "nothing.pdf"], str(tmp_path))
    assert proc.returncode == 2 and "too short" in proc.stderr and "Traceback" not in proc.stderr


def test_built_zip_is_clean():
    zips = [f for f in os.listdir(os.path.join(ROOT, "dist")) if f.endswith(".zip")] if os.path.isdir(
        os.path.join(ROOT, "dist")) else []
    if not zips:
        pytest.skip("ZIP not built yet: python tools/build_skill.py")
    with zipfile.ZipFile(os.path.join(ROOT, "dist", sorted(zips)[-1])) as archive:
        names = archive.namelist()
    assert "talentrank-resume-ranker/SKILL.md" in names
    assert all(n.startswith("talentrank-resume-ranker/") for n in names)
    assert not [n for n in names if n.endswith((".pyc", ".env", ".exe")) or "__pycache__" in n or "/." in n]
