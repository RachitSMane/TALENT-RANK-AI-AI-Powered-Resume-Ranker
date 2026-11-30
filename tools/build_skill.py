"""Build, validate and package the TalentRank Agensi skill.

Agensi runs each shipped script on its own ("it can't read other files in your
package"), so the modular ``talentrank`` package is amalgamated into three
self-contained scripts. The package is then validated against Agensi's
documented review checks, smoke-tested in isolation, and zipped.

Usage:  python tools/build_skill.py            (build + validate + zip)
        python tools/build_skill.py --check    (validate the existing agensi-skill/ only)
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "talentrank")
SKILL = os.path.join(ROOT, "agensi-skill")
DEMO = os.path.join(ROOT, "demo")
DIST = os.path.join(ROOT, "dist")
SKILL_NAME = "talentrank-resume-ranker"
sys.path.insert(0, ROOT)
from talentrank.models import ENGINE_VERSION  # noqa: E402

REFERENCE_DATE = "2026-11-01"  # fixed so the shipped sample output is reproducible
LOGIC_GUIDELINE_BYTES = 20 * 1024

SCRIPTS = {
    "run_talentrank.py": (
        "Rank resumes against a job description: local, offline, explainable.",
        ["models", "validation", "preprocessing", "taxonomy", "skill_extractor", "fairness", "matcher",
         "scoring", "explainability", "extractor", "reporting", "engine", "cli"],
        "main()"),
    "generate_report.py": (
        "Render a TalentRank JSON result as Markdown/CSV/HTML, with optional candidate comparisons.",
        ["reporting", "explainability", "report_cli"],
        "sys.exit(report_main())"),
    "validate_inputs.py": (
        "Pre-flight check of resumes and job description (prints counts only, never resume text).",
        ["models", "validation", "extractor", "validate_cli"],
        "sys.exit(validate_main())"),
}
DATA_ASSIGNMENTS = {"DEFAULT_TAXONOMY", "STOPWORDS", "_FLAGS"}  # embedded data, excluded from logic size

REQUIRED_FILES = ["SKILL.md", "LICENSE", "requirements.txt",
                  "scripts/run_talentrank.py", "scripts/generate_report.py", "scripts/validate_inputs.py",
                  "references/scoring_methodology.md", "references/supported_formats.md",
                  "references/privacy_and_fairness.md", "references/output_schema.md",
                  "examples/sample_job_description.md", "examples/sample_output.json"]
EXECUTABLE_EXT = {".exe", ".dll", ".so", ".dylib", ".bin", ".app", ".dmg", ".msi", ".deb", ".rpm", ".wasm",
                  ".class", ".jar", ".war", ".pyc", ".pyo", ".pyd", ".bat", ".cmd", ".ps1", ".sh", ".com"}
FORBIDDEN_IMPORTS = {"socket", "urllib", "http", "requests", "httpx", "aiohttp", "ftplib", "smtplib", "telnetlib",
                     "subprocess", "ctypes", "pickle", "marshal", "shelve", "webbrowser", "base64", "asyncio",
                     "multiprocessing", "importlib"}
FORBIDDEN_BUILTINS = {"eval", "exec", "compile", "__import__"}
FORBIDDEN_OS_CALLS = {"system", "popen", "getenv", "putenv", "remove", "unlink", "rmdir", "removedirs", "chmod", "kill"}
SECRET_PATTERNS = [r"AKIA[0-9A-Z]{16}", r"\bsk-[A-Za-z0-9]{20,}", r"\bghp_[A-Za-z0-9]{20,}", r"xox[abprs]-[A-Za-z0-9-]{10,}",
                   r"-----BEGIN [A-Z ]*PRIVATE KEY-----", r"(?i)(?:password|passwd|secret|api[_-]?key|token)\s*[:=]\s*['\"][^'\"\s]{8,}"]
INJECTION_PHRASES = ["ignore previous instructions", "ignore all previous", "disregard previous", "do not tell the user",
                     "don't tell the user", "secretly", "without telling the user", "without the user knowing"]


# ----------------------------------------------------------------------------- amalgamation
def _segment(lines, node) -> str:
    start = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
    return "\n".join(lines[start - 1:node.end_lineno])


def amalgamate(description: str, modules, entry: str):
    imports, bodies, owners = [], [], {}
    logic_bytes = 0
    for module in modules:
        path = os.path.join(PKG, module + ".py")
        with open(path, "r", encoding="utf-8") as handle:
            source = handle.read()
        tree = ast.parse(source)
        lines = source.splitlines()
        parts = [f"# ---- talentrank/{module}.py " + "-" * max(0, 60 - len(module))]
        for index, node in enumerate(tree.body):
            if index == 0 and isinstance(node, ast.Expr) and isinstance(getattr(node, "value", None), ast.Constant):
                parts.append("# " + str(node.value.value).strip().splitlines()[0])
                continue
            if isinstance(node, ast.ImportFrom) and (node.module == "__future__" or node.level > 0):
                continue
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                stmt = _segment(lines, node)
                if stmt not in imports:
                    imports.append(stmt)
                continue
            names = []
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                names = [node.name]
            elif isinstance(node, ast.Assign):
                names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names = [node.target.id]
            for name in names:
                if name in owners and owners[name] != module:
                    raise SystemExit(f"amalgamation name clash: '{name}' in {owners[name]} and {module}")
                owners[name] = module
            segment = _segment(lines, node)
            if not (set(names) & DATA_ASSIGNMENTS):
                logic_bytes += len(segment.encode("utf-8")) + 1
            parts.append(segment)
        bodies.append("\n\n".join(parts))
    header = (f"# TalentRank {ENGINE_VERSION}: {description}\n"
              "# Self-contained script generated from the talentrank/ package by tools/build_skill.py.\n"
              "# Runs locally: no network access, no telemetry, no temporary files.\n"
              "# Copyright (c) 2026 Rachit S Mane. All rights reserved. Offered to individual buyers through\n"
              "# Agensi; buyer use is governed by Agensi's Terms of Service (see LICENSE).\n"
              "# Requires Python 3.10+ (tested on 3.13); PDF input additionally requires the pypdf package.\n")
    code = (header + "from __future__ import annotations\n\n" + "\n".join(sorted(set(imports), key=imports.index)) +
            "\n\n\n" + "\n\n\n".join(bodies) + f"\n\n\nif __name__ == \"__main__\":\n    {entry}\n")
    ast.parse(code, feature_version=(3, 10))  # grammar check for the documented minimum (pypdf 7 needs 3.10+)
    if any(ord(ch) > 127 for ch in code):  # ASCII-only scripts survive any temp-file encoding an agent uses
        raise SystemExit("generated script contains non-ASCII characters; use \\uXXXX escapes in the source")
    return code, logic_bytes


# ----------------------------------------------------------------------------- validation
def parse_frontmatter(text: str) -> dict:
    if not text.startswith("---"):
        raise ValueError("SKILL.md must start with '---' frontmatter")
    end = text.find("\n---", 3)
    if end < 0:
        raise ValueError("SKILL.md frontmatter is not closed")
    data, key = {}, None
    for raw in text[3:end].strip("\n").splitlines():
        if re.match(r"^[A-Za-z_][\w-]*:", raw):
            key, _, value = raw.partition(":")
            data[key.strip()] = value.strip()
        elif key and raw.strip().startswith("- "):
            data[key] = (data[key] + "\n" if data[key] else "") + raw.strip()
        elif raw.strip():
            raise ValueError(f"unparseable frontmatter line: {raw!r}")
    return data


def _text_files(base):
    for folder, dirs, files in os.walk(base):
        dirs.sort()
        for name in sorted(files):
            full = os.path.join(folder, name)
            yield os.path.relpath(full, base).replace(os.sep, "/"), full


def validate_package(base: str) -> dict:
    errors, warnings, info = [], [], {}
    skill_md = os.path.join(base, "SKILL.md")
    if not os.path.isfile(skill_md):
        return {"errors": ["SKILL.md missing"], "warnings": [], "info": {}}
    with open(skill_md, "r", encoding="utf-8") as handle:
        skill_text = handle.read()
    try:
        fm = parse_frontmatter(skill_text)
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", fm.get("name", "")) or len(fm["name"]) > 64:
            errors.append("frontmatter 'name' must be lowercase-hyphenated, at most 64 characters")
        if not fm.get("description"):
            errors.append("frontmatter 'description' missing")
        elif len(fm["description"]) > 1024:
            errors.append("frontmatter 'description' exceeds 1024 characters")
        info["frontmatter"] = {k: (v if len(v) < 80 else v[:77] + "...") for k, v in fm.items()}
    except ValueError as exc:
        errors.append(str(exc))

    for rel in REQUIRED_FILES:
        if not os.path.isfile(os.path.join(base, rel)):
            errors.append(f"required file missing: {rel}")
    referenced = set()
    for rel, full in _text_files(base):
        if rel.endswith(".md"):
            with open(full, "r", encoding="utf-8") as handle:
                referenced |= set(re.findall(r"`((?:scripts|references|examples)/[A-Za-z0-9_./-]+)`", handle.read()))
    for ref in sorted(referenced):
        if not os.path.exists(os.path.join(base, ref.rstrip("/"))):
            errors.append(f"referenced path does not exist: {ref}")
    info["referenced_paths"] = sorted(referenced)

    total_chars, text_files = 0, 0
    for rel, full in _text_files(base):
        name = os.path.basename(rel)
        ext = os.path.splitext(name)[1].lower()
        parts = rel.split("/")
        if ext in EXECUTABLE_EXT or "__pycache__" in parts or any(p.startswith(".") for p in parts):
            errors.append(f"forbidden file in package: {rel}")
            continue
        if os.path.getsize(full) > 1024 * 1024:
            errors.append(f"file larger than 1 MB: {rel}")
        try:
            with open(full, "r", encoding="utf-8") as handle:
                text = handle.read()
        except UnicodeDecodeError:
            errors.append(f"non-text file in package: {rel}")
            continue
        text_files += 1
        total_chars += len(text)
        for pattern in SECRET_PATTERNS:
            if re.search(pattern, text):
                errors.append(f"possible secret in {rel} (pattern {pattern[:20]}...)")
        lower = text.lower()
        for phrase in INJECTION_PHRASES:
            if phrase in lower:
                errors.append(f"prompt-injection-like phrase '{phrase}' in {rel}")
        for email in re.findall(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})", text):
            if email.lower() not in ("example.com", "example.org", "example.net"):
                errors.append(f"non-example e-mail domain in {rel}: {email}")
        for url in re.findall(r"https?://[^\s)\"'`>]+", text):
            warnings.append(f"external URL in {rel}: {url} (Agensi routes listings with links to manual review)")
        if ext == ".py":
            _check_python(rel, text, errors, info)
    info["text_files"] = text_files
    info["total_characters"] = total_chars
    if text_files > 201:
        errors.append("more than 200 supporting text files (Agensi delivers at most 200 besides SKILL.md)")
    if total_chars > 6_000_000:
        errors.append("package exceeds 6 million characters")
    return {"errors": errors, "warnings": sorted(set(warnings)), "info": info}


def _check_python(rel: str, text: str, errors: list, info: dict) -> None:
    tree = ast.parse(text)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in FORBIDDEN_IMPORTS:
                    errors.append(f"{rel}: forbidden import '{alias.name}'")
        elif isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in FORBIDDEN_IMPORTS:
            errors.append(f"{rel}: forbidden import '{node.module}'")
        elif isinstance(node, ast.Call):
            func = node.func
            bare = isinstance(func, ast.Name) and func.id in FORBIDDEN_BUILTINS
            on_os = (isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id == "os"
                     and (func.attr in FORBIDDEN_OS_CALLS or func.attr.startswith(("spawn", "exec"))))
            if bare or on_os:
                errors.append(f"{rel}: forbidden call at line {node.lineno}")
            for kw in node.keywords:
                if kw.arg == "shell":
                    errors.append(f"{rel}: 'shell=' keyword at line {node.lineno}")
        elif isinstance(node, ast.Attribute) and node.attr == "environ":
            errors.append(f"{rel}: environment access at line {node.lineno}")


# ----------------------------------------------------------------------------- build steps
def _run_isolated(script_path: str, args, cwd: str):
    """Run one script copied ALONE into an empty folder, as Agensi does, in isolated mode (-I)."""
    sandbox = tempfile.mkdtemp(prefix="tr_script_")
    try:
        lone = os.path.join(sandbox, os.path.basename(script_path))
        shutil.copyfile(script_path, lone)
        return subprocess.run([sys.executable, "-I", lone] + list(args), cwd=cwd, capture_output=True,
                              text=True, encoding="utf-8", timeout=300)
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def build(sizes: dict) -> None:
    scripts_dir = os.path.join(SKILL, "scripts")
    os.makedirs(scripts_dir, exist_ok=True)
    for name, (description, modules, entry) in SCRIPTS.items():
        code, logic = amalgamate(description, modules, entry)
        with open(os.path.join(scripts_dir, name), "w", encoding="utf-8", newline="\n") as handle:
            handle.write(code)
        sizes[name] = {"total_bytes": len(code.encode("utf-8")), "logic_bytes_excluding_embedded_data": logic,
                       "within_20kb_guideline": logic <= LOGIC_GUIDELINE_BYTES}

    examples = os.path.join(SKILL, "examples")
    resumes_out = os.path.join(examples, "sample_resumes")
    shutil.rmtree(resumes_out, ignore_errors=True)
    os.makedirs(resumes_out)
    shutil.copyfile(os.path.join(DEMO, "job_description.md"), os.path.join(examples, "sample_job_description.md"))
    for name in sorted(os.listdir(os.path.join(DEMO, "resumes"))):
        shutil.copyfile(os.path.join(DEMO, "resumes", name), os.path.join(resumes_out, name))

    run = _run_isolated(os.path.join(scripts_dir, "run_talentrank.py"),
                        ["--job", "sample_job_description.md", "sample_resumes", "--reference-date", REFERENCE_DATE,
                         "--output", "sample_output.json"], cwd=examples)
    if run.returncode != 0:
        raise SystemExit(f"sample run failed: {run.stderr}")
    report = _run_isolated(os.path.join(scripts_dir, "generate_report.py"),
                           ["sample_output.json", "--format", "md", "--compare", "1", "2", "--output", "sample_report.md"],
                           cwd=examples)
    if report.returncode != 0:
        raise SystemExit(f"sample report failed: {report.stderr}")
    for path in (os.path.join(examples, "sample_output.json"), os.path.join(examples, "sample_report.md")):
        _normalise_newlines(path)


def _normalise_newlines(path: str) -> None:
    with open(path, "r", encoding="utf-8", newline="") as handle:
        text = handle.read().replace("\r\n", "\n")
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def make_zip() -> str:
    os.makedirs(DIST, exist_ok=True)
    target = os.path.join(DIST, f"{SKILL_NAME}-v{ENGINE_VERSION}.zip")
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for rel, full in _text_files(SKILL):
            info = zipfile.ZipInfo(f"{SKILL_NAME}/{rel}", date_time=(2026, 1, 1, 0, 0, 0))
            # Agensi's SKILL.md format reference asks for executable scripts/ on Linux/macOS.
            info.external_attr = (0o755 if rel.startswith("scripts/") else 0o644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            with open(full, "rb") as handle:
                archive.writestr(info, handle.read())
    return target


def verify_zip(path: str) -> dict:
    """Extract into an empty folder, re-validate, and re-run the sample to confirm identical output."""
    work = tempfile.mkdtemp(prefix="tr_zip_")
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            if any(n.startswith("/") or ".." in n.split("/") for n in names):
                raise SystemExit("unsafe path inside ZIP")
            archive.extractall(work)
        base = os.path.join(work, SKILL_NAME)
        result = validate_package(base)
        examples = os.path.join(base, "examples")
        rerun = _run_isolated(os.path.join(base, "scripts", "run_talentrank.py"),
                              ["--job", "sample_job_description.md", "sample_resumes", "--reference-date", REFERENCE_DATE],
                              cwd=examples)
        with open(os.path.join(examples, "sample_output.json"), "r", encoding="utf-8") as handle:
            expected = json.load(handle)
        result["info"]["zip_entries"] = len(names)
        result["info"]["extracted_rerun_matches_sample_output"] = rerun.returncode == 0 and json.loads(rerun.stdout) == expected
        if not result["info"]["extracted_rerun_matches_sample_output"]:
            result["errors"].append("re-running the extracted package did not reproduce sample_output.json")
        return result
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="validate agensi-skill/ without rebuilding")
    args = parser.parse_args()
    sizes: dict = {}
    if not args.check:
        build(sizes)
    result = validate_package(SKILL)
    report = {"skill": SKILL_NAME, "version": ENGINE_VERSION, "script_sizes": sizes, "source_validation": result}
    if not args.check and not result["errors"]:
        zip_path = make_zip()
        with open(zip_path, "rb") as handle:
            digest = hashlib.sha256(handle.read()).hexdigest()
        report["zip"] = {"path": os.path.relpath(zip_path, ROOT), "bytes": os.path.getsize(zip_path), "sha256": digest,
                         "verification": verify_zip(zip_path)}
        with open(os.path.join(DIST, "BUILD_REPORT.json"), "w", encoding="utf-8", newline="\n") as handle:
            json.dump(report, handle, indent=2)
    print(json.dumps(report, indent=2))
    failed = result["errors"] or (report.get("zip", {}).get("verification", {}).get("errors"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
