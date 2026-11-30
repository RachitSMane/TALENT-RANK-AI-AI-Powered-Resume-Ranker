# TalentRank 1.0.0: Rank resumes against a job description: local, offline, explainable.
# Self-contained script generated from the talentrank/ package by tools/build_skill.py.
# Runs locally: no network access, no telemetry, no temporary files.
# Copyright (c) 2026 Rachit S Mane. All rights reserved. Offered to individual buyers through
# Agensi; buyer use is governed by Agensi's Terms of Service (see LICENSE).
# Requires Python 3.10+ (tested on 3.13); PDF input additionally requires the pypdf package.
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional
import os
import re
import unicodedata
from typing import List, Optional, Tuple
import math
from collections import Counter
from typing import Dict, List
import json
from typing import List, Tuple
from datetime import date
from typing import Dict, Iterable, List, Optional, Tuple
from typing import List, Set, Tuple
from typing import Dict, List, Optional, Sequence, Tuple
from typing import List
import html
import io
import logging
import zipfile
from typing import Tuple
import csv
from typing import List, Optional
from typing import Callable, List, Optional, Sequence, Tuple
import argparse
import sys


# ---- talentrank/models.py ------------------------------------------------------

# Typed data structures shared across the TalentRank engine.

ENGINE_VERSION = "1.0.0"

STATUS_OK = "ok"

STATUS_LOW_TEXT = "low_text"          # some text, but suspiciously little

STATUS_NO_TEXT = "no_text"            # empty or image-only (scanned) document

STATUS_ERROR = "error"                # unreadable / invalid / rejected

@dataclass
class Document:
    """A candidate document after extraction. ``text`` never leaves the engine."""

    candidate_id: str
    display_name: str
    text: str = ""
    pages: int = 0
    file_type: str = ""
    status: str = STATUS_OK
    warnings: List[str] = field(default_factory=list)
    error: Optional[str] = None

@dataclass
class SkillHit:
    """A skill found in a specific text, with the line(s) that prove it."""

    name: str
    category: str
    evidence: List[str] = field(default_factory=list)

@dataclass
class JobProfile:
    """Structured view of a job description."""

    required: List[str] = field(default_factory=list)
    preferred: List[str] = field(default_factory=list)
    categories: Dict[str, str] = field(default_factory=dict)
    min_years: Optional[float] = None
    education_level: Optional[int] = None
    education_label: Optional[str] = None
    education_flexible: bool = False
    terms: Dict[str, float] = field(default_factory=dict)
    fairness_warnings: List[str] = field(default_factory=list)
    source: str = "auto"  # "auto" (parsed) or "explicit" (caller supplied lists)

@dataclass
class ScoringConfig:
    """Weights are relative; inapplicable components are dropped and the rest renormalised."""

    weights: Dict[str, float] = field(default_factory=lambda: {
        "required_skills": 0.50,
        "preferred_skills": 0.15,
        "jd_term_coverage": 0.20,
        "experience": 0.10,
        "education": 0.05,
        "semantic_similarity": 0.0,
    })
    redact_contact_info: bool = True
    anonymize: bool = False
    max_evidence_per_skill: int = 2

    def validate(self) -> None:
        for key, value in self.weights.items():
            if not isinstance(value, (int, float)) or value < 0:
                raise ValueError(f"weight '{key}' must be a non-negative number")
        if sum(self.weights.values()) <= 0:
            raise ValueError("at least one weight must be positive")


# ---- talentrank/validation.py --------------------------------------------------

# Input validation and resource limits.

ALLOWED_EXTENSIONS = (".pdf", ".docx", ".txt", ".md")

MAX_FILE_BYTES = 10 * 1024 * 1024        # 10 MB per resume

MAX_PAGES = 20                           # pages read per PDF

MAX_FILES = 200                          # resumes per run

MAX_TEXT_CHARS = 200_000                 # characters kept per resume

MAX_JD_CHARS = 50_000

MIN_JD_CHARS = 30

MAX_DOCX_XML_BYTES = 30 * 1024 * 1024    # zip-bomb guard for DOCX

_MAGIC = {".pdf": b"%PDF-", ".docx": b"PK\x03\x04"}

class ValidationError(ValueError):
    """Raised for invalid user input; message is safe to show to users."""

def safe_display_name(filename: str, max_len: int = 120) -> str:
    """Strip directories, control characters and spreadsheet-formula prefixes."""
    name = os.path.basename(str(filename).replace("\\", "/")) or "unnamed"
    name = unicodedata.normalize("NFKC", name)
    name = "".join(ch for ch in name if ch.isprintable() and ch not in "<>\"'`")
    name = name.strip().lstrip("=+-@\t\r") or "unnamed"
    return name[:max_len]

def file_extension(filename: str) -> str:
    return os.path.splitext(str(filename).lower())[1]

def check_file_bytes(filename: str, data: bytes) -> Optional[str]:
    """Return an error message if the file must be rejected, else ``None``."""
    ext = file_extension(filename)
    if ext not in ALLOWED_EXTENSIONS:
        return f"unsupported file type '{ext or 'none'}' (allowed: {', '.join(ALLOWED_EXTENSIONS)})"
    if len(data) == 0:
        return "file is empty"
    if len(data) > MAX_FILE_BYTES:
        return f"file exceeds the {MAX_FILE_BYTES // (1024 * 1024)} MB limit"
    magic = _MAGIC.get(ext)
    if magic and not data[:1024].lstrip().startswith(magic):
        return f"file content does not look like a valid {ext} file"
    return None

def read_file_limited(path: str) -> Tuple[str, bytes]:
    """Read a local file with size checks. Returns (display filename, bytes)."""
    if not os.path.isfile(path):
        raise ValidationError(f"not a file: {safe_display_name(path)}")
    size = os.path.getsize(path)
    if size > MAX_FILE_BYTES:
        raise ValidationError(f"{safe_display_name(path)}: file exceeds size limit")
    with open(path, "rb") as handle:
        data = handle.read(MAX_FILE_BYTES + 1)
    return os.path.basename(path), data

def collect_resume_paths(inputs: List[str]) -> List[str]:
    """Expand directories (non-recursive) into supported files, sorted for reproducibility."""
    paths = []
    for item in inputs:
        if os.path.isdir(item):
            for name in sorted(os.listdir(item)):
                full = os.path.join(item, name)
                if os.path.isfile(full) and file_extension(name) in ALLOWED_EXTENSIONS:
                    paths.append(full)
        else:
            paths.append(item)
    return paths

def validate_job_description(text: Optional[str]) -> str:
    if text is None or not str(text).strip():
        raise ValidationError("a job description is required")
    text = str(text).replace("\x00", " ").strip()
    if len(text) < MIN_JD_CHARS:
        raise ValidationError(f"job description is too short (minimum {MIN_JD_CHARS} characters)")
    if len(text) > MAX_JD_CHARS:
        raise ValidationError(f"job description is too long (maximum {MAX_JD_CHARS} characters)")
    return text

def validate_file_count(count: int) -> None:
    if count <= 0:
        raise ValidationError("at least one resume is required")
    if count > MAX_FILES:
        raise ValidationError(f"too many resumes (maximum {MAX_FILES} per run)")

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

_PHONE = re.compile(r"(?<![\w])(?:\+?\d[\d\s().-]{7,}\d)(?![\w])")

_URL = re.compile(r"(?:https?://|www\.)\S+|linkedin\.com/\S+|github\.com/\S+", re.I)

def redact_contact_info(text: str) -> str:
    """Mask e-mail addresses, phone numbers and profile URLs in a snippet."""
    text = _EMAIL.sub("[email]", text)
    text = _URL.sub("[link]", text)
    return _PHONE.sub(lambda m: m.group(0) if _looks_like_year_range(m.group(0)) else "[phone]", text)

def _looks_like_year_range(value: str) -> bool:
    digits = re.findall(r"\d+", value)
    return all(len(d) == 4 and 1950 <= int(d) <= 2100 for d in digits)


# ---- talentrank/preprocessing.py -----------------------------------------------

# Technical-term-aware text normalisation and tokenisation (standard library only).

STOPWORDS = frozenset("""
a about above across after again against all also am an and any are as at be because been before being
below between both but by can could did do does doing down during each either etc few for from further
had has have having he her here hers him his how i if in into is it its itself just least less may me
might more most must my no nor not now of off on once only or other our ours out over own per please
same shall she should so some such than that the their theirs them then there these they this those
through to too under until up upon us very via was we well were what when where which while who whom
why will with within without would yet you your yours
ability able strong excellent good great solid proven demonstrated hands experience experienced
knowledge understanding work working worked role candidate candidates team teams year years plus
including include includes using use used new skills skill required requirements preferred
responsibilities responsible looking join company ideal opportunity environment across related
""".split())

_SPACE = re.compile(r"[ \t\u00a0]+")

_BULLETS = re.compile(r"[\u2022\u25cf\u25aa\u25a0\u2023\u2043\u25e6\uf0b7\uf0a7]")

_TOKEN = re.compile(r"\.?[a-z0-9][a-z0-9]*(?:[.\-/][a-z0-9]+)*(?:\+\+|#)?")

_PLURAL_KEEP = frozenset({"redis", "kubernetes", "analysis", "basis", "thesis", "axis", "crisis", "diagnosis",
                          "emphasis", "hypothesis", "synthesis", "status", "gas", "sas", "ios", "macos", "chaos",
                          "pandas", "postgres", "aws", "devops", "mlops", "dataops", "jenkins", "keras", "sales"})

_SHORT_KEEP = frozenset({"c", "r", "go", "ai", "ml", "ui", "ux", "qa", "js", "ts", "bi", "ci", "cd", "c#", "c++", "f#", "os", "db"})

def normalize_text(text: str) -> str:
    """Unicode-normalise, unify bullets/dashes/whitespace while keeping line breaks."""
    text = unicodedata.normalize("NFKC", text or "")
    text = _BULLETS.sub(" ", text)
    text = text.replace("\u2013", "-").replace("\u2014", "-").replace("\u2212", "-")
    text = "".join(ch if (ch.isprintable() or ch in "\n\t") else " " for ch in text)
    lines = [_SPACE.sub(" ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)

def split_lines(text: str) -> List[str]:
    """Split normalised text into evidence-sized units (lines, then long lines into sentences)."""
    units: List[str] = []
    for line in normalize_text(text).split("\n"):
        if len(line) <= 220:
            units.append(line)
        else:
            units.extend(part.strip() for part in re.split(r"(?<=[.;!?])\s+", line) if part.strip())
    return units

def _stem(token: str) -> str:
    """Plural folding only (``apis`` -> ``api``, ``libraries`` -> ``library``).

    Deliberately conservative: aggressive stemming corrupts technology names.
    """
    if not token.isalpha() or len(token) <= 3:
        return token
    if token.endswith("ies") and len(token) > 4:
        return token[:-3] + "y"
    if token.endswith("s") and not token.endswith(("ss", "us")) and token not in _PLURAL_KEEP:
        return token[:-1]
    return token

def tokenize(text: str) -> List[str]:
    """Lowercase tokens with technical punctuation preserved and stop-words removed."""
    tokens = []
    for raw in _TOKEN.findall(normalize_text(text).lower()):
        token = raw.rstrip(".-/")
        if not token or token in STOPWORDS or token.isdigit():
            continue
        if len(token) < 3 and token not in _SHORT_KEEP:
            continue
        tokens.append(_stem(token))
    return tokens

def term_weights(text: str, max_terms: int = 60) -> Dict[str, float]:
    """Sublinear term-frequency weights (1 + ln tf) for the most emphasised terms."""
    counts = Counter(tokenize(text))
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:max_terms]
    return {term: 1.0 + math.log(count) for term, count in ranked}

def cosine_tf(text_a: str, text_b: str) -> float:
    """Cosine similarity of sublinear-TF vectors; diagnostic only, independent of batch."""
    a = {t: 1.0 + math.log(c) for t, c in Counter(tokenize(text_a)).items()}
    b = {t: 1.0 + math.log(c) for t, c in Counter(tokenize(text_b)).items()}
    dot = sum(weight * b[t] for t, weight in a.items() if t in b)
    norm = math.sqrt(sum(w * w for w in a.values())) * math.sqrt(sum(w * w for w in b.values()))
    return dot / norm if norm else 0.0


# ---- talentrank/taxonomy.py ----------------------------------------------------

# Default skill taxonomy (data) and loader for buyer-supplied custom taxonomies.

CATEGORIES = {
    "programming_languages": "Programming languages",
    "frameworks_libraries": "Frameworks & libraries",
    "databases": "Databases",
    "cloud": "Cloud platforms",
    "tools_devops": "Tools & DevOps",
    "technical_concepts": "Technical skills & concepts",
    "certifications": "Certifications",
    "custom": "Custom (from job requirements)",
}

_LIST_CTX = r"(?=\s*(?:[,/;|)]|$|\s(?:and|or)\s))"

DEFAULT_TAXONOMY: List[Tuple[str, str, List[str]]] = [
    # Programming languages
    ("Python", "programming_languages", ["python", "python3", "python 3"]),
    ("Java", "programming_languages", ["java", "core java", "java 8", "java 11", "java 17"]),
    ("JavaScript", "programming_languages", ["javascript", "js", "ecmascript", "es6"]),
    ("TypeScript", "programming_languages", ["typescript"]),
    ("C++", "programming_languages", ["c++", "cpp"]),
    ("C#", "programming_languages", ["c#", "csharp", "c sharp"]),
    ("C", "programming_languages", ["c programming", "ansi c", "c language", "embedded c", r"re:(?<=[,/(:|]\s)(?-i:C)" + _LIST_CTX, r"re:(?<=[,/(:|])(?-i:C)" + _LIST_CTX, r"re:^(?-i:C)" + _LIST_CTX]),
    ("Go", "programming_languages", ["golang", "go lang", r"re:(?<=[,/(:|]\s)(?-i:Go)" + _LIST_CTX, r"re:(?<=[,/(:|])(?-i:Go)" + _LIST_CTX, r"re:^(?-i:Go)" + _LIST_CTX]),
    ("R", "programming_languages", ["r programming", "r language", "rstudio", r"re:(?<=[,/(:|]\s)(?-i:R)" + _LIST_CTX, r"re:(?<=[,/(:|])(?-i:R)" + _LIST_CTX]),
    ("Rust", "programming_languages", ["rust"]),
    ("Kotlin", "programming_languages", ["kotlin"]),
    ("Swift", "programming_languages", ["swiftui", "re:(?-i:Swift)"]),
    ("Objective-C", "programming_languages", ["objective-c", "objective c", "objc"]),
    ("Ruby", "programming_languages", ["ruby"]),
    ("PHP", "programming_languages", ["php"]),
    ("Scala", "programming_languages", ["scala"]),
    ("Perl", "programming_languages", ["perl"]),
    ("Dart", "programming_languages", ["dart"]),
    ("MATLAB", "programming_languages", ["matlab"]),
    ("SQL", "programming_languages", ["sql", "t-sql", "pl/sql", "tsql"]),
    ("Bash/Shell", "programming_languages", ["bash", "shell scripting", "shell script", "zsh", "powershell"]),
    ("HTML", "programming_languages", ["html", "html5"]),
    ("CSS", "programming_languages", ["css", "css3", "scss", "sass"]),
    # Frameworks & libraries
    ("React", "frameworks_libraries", ["react", "react.js", "reactjs", "react js"]),
    ("React Native", "frameworks_libraries", ["react native"]),
    ("Angular", "frameworks_libraries", ["angular", "angularjs", "angular.js"]),
    ("Vue.js", "frameworks_libraries", ["vue", "vue.js", "vuejs", "nuxt", "nuxt.js"]),
    ("Next.js", "frameworks_libraries", ["next.js", "nextjs", "next js"]),
    ("Node.js", "frameworks_libraries", ["node.js", "nodejs", "node js"]),
    ("Express.js", "frameworks_libraries", ["express.js", "expressjs", "re:(?-i:Express)(?=\\s*(?:[,/;|)]|$))"]),
    ("Svelte", "frameworks_libraries", ["svelte", "sveltekit"]),
    ("jQuery", "frameworks_libraries", ["jquery"]),
    ("Redux", "frameworks_libraries", ["redux", "redux toolkit"]),
    ("Tailwind CSS", "frameworks_libraries", ["tailwind", "tailwindcss", "tailwind css"]),
    ("Bootstrap", "frameworks_libraries", ["bootstrap"]),
    ("Django", "frameworks_libraries", ["django", "django rest framework", "drf"]),
    ("Flask", "frameworks_libraries", ["flask"]),
    ("FastAPI", "frameworks_libraries", ["fastapi", "fast api"]),
    ("Spring", "frameworks_libraries", ["spring boot", "springboot", "spring framework", "spring mvc", "re:(?-i:Spring)(?=\\s*(?:[,/;|)]|$))"]),
    (".NET", "frameworks_libraries", [".net", "dotnet", ".net core", "dot net"]),
    ("ASP.NET", "frameworks_libraries", ["asp.net", "asp.net core", "asp.net mvc"]),
    ("Ruby on Rails", "frameworks_libraries", ["ruby on rails", "rails", "ror"]),
    ("Laravel", "frameworks_libraries", ["laravel"]),
    ("Flutter", "frameworks_libraries", ["flutter"]),
    ("TensorFlow", "frameworks_libraries", ["tensorflow", "tf.keras"]),
    ("PyTorch", "frameworks_libraries", ["pytorch", "torch"]),
    ("Keras", "frameworks_libraries", ["keras"]),
    ("scikit-learn", "frameworks_libraries", ["scikit-learn", "sklearn", "scikit learn"]),
    ("Pandas", "frameworks_libraries", ["pandas"]),
    ("NumPy", "frameworks_libraries", ["numpy"]),
    ("Apache Spark", "frameworks_libraries", ["apache spark", "pyspark", "spark"]),
    ("Hadoop", "frameworks_libraries", ["hadoop", "hdfs", "mapreduce"]),
    ("Hugging Face Transformers", "frameworks_libraries", ["hugging face", "huggingface", "transformers library"]),
    ("LangChain", "frameworks_libraries", ["langchain"]),
    ("OpenCV", "frameworks_libraries", ["opencv"]),
    ("spaCy", "frameworks_libraries", ["spacy"]),
    ("Selenium", "frameworks_libraries", ["selenium"]),
    ("Jest", "frameworks_libraries", ["jest"]),
    ("pytest", "frameworks_libraries", ["pytest"]),
    ("JUnit", "frameworks_libraries", ["junit"]),
    ("Cypress", "frameworks_libraries", ["cypress"]),
    ("GraphQL", "frameworks_libraries", ["graphql", "apollo graphql"]),
    # Databases
    ("PostgreSQL", "databases", ["postgresql", "postgres", "psql"]),
    ("MySQL", "databases", ["mysql"]),
    ("SQLite", "databases", ["sqlite"]),
    ("Microsoft SQL Server", "databases", ["sql server", "mssql", "ms sql"]),
    ("Oracle Database", "databases", ["oracle database", "oracle db", "oracle 19c", "oracle 12c"]),
    ("MariaDB", "databases", ["mariadb"]),
    ("MongoDB", "databases", ["mongodb", "mongo db", "mongo"]),
    ("Redis", "databases", ["redis"]),
    ("Cassandra", "databases", ["cassandra"]),
    ("DynamoDB", "databases", ["dynamodb", "dynamo db"]),
    ("Elasticsearch", "databases", ["elasticsearch", "elastic search", "opensearch"]),
    ("Neo4j", "databases", ["neo4j"]),
    ("Snowflake", "databases", ["snowflake"]),
    ("BigQuery", "databases", ["bigquery", "big query"]),
    # Cloud
    ("AWS", "cloud", ["aws", "amazon web services", "ec2", "aws lambda", "amazon s3", "aws s3", "cloudformation"]),
    ("Microsoft Azure", "cloud", ["azure", "microsoft azure"]),
    ("Google Cloud", "cloud", ["gcp", "google cloud", "google cloud platform"]),
    ("Firebase", "cloud", ["firebase"]),
    ("Heroku", "cloud", ["heroku"]),
    ("Vercel", "cloud", ["vercel"]),
    ("Netlify", "cloud", ["netlify"]),
    # Tools & DevOps
    ("Docker", "tools_devops", ["docker", "dockerfile", "docker compose", "docker-compose"]),
    ("Kubernetes", "tools_devops", ["kubernetes", "k8s", "eks", "aks", "gke", "helm"]),
    ("Terraform", "tools_devops", ["terraform"]),
    ("Ansible", "tools_devops", ["ansible"]),
    ("Jenkins", "tools_devops", ["jenkins"]),
    ("GitHub Actions", "tools_devops", ["github actions"]),
    ("GitLab CI", "tools_devops", ["gitlab ci", "gitlab-ci", "gitlab ci/cd"]),
    ("CI/CD", "tools_devops", ["ci/cd", "ci cd", "cicd", "ci/cd pipelines", "continuous integration", "continuous delivery", "continuous deployment"]),
    ("Git", "tools_devops", ["git"]),
    ("GitHub", "tools_devops", ["github"]),
    ("GitLab", "tools_devops", ["gitlab"]),
    ("Jira", "tools_devops", ["jira"]),
    ("Linux", "tools_devops", ["linux", "ubuntu", "unix", "red hat", "rhel", "centos"]),
    ("Nginx", "tools_devops", ["nginx"]),
    ("Apache Kafka", "tools_devops", ["kafka", "apache kafka"]),
    ("RabbitMQ", "tools_devops", ["rabbitmq"]),
    ("Apache Airflow", "tools_devops", ["airflow", "apache airflow"]),
    ("Tableau", "tools_devops", ["tableau"]),
    ("Power BI", "tools_devops", ["power bi", "powerbi"]),
    ("Microsoft Excel", "tools_devops", ["ms excel", "microsoft excel", "excel vba", r"re:(?-i:Excel)(?!\s+(?:at|in)\b)"]),
    ("Figma", "tools_devops", ["figma"]),
    ("Postman", "tools_devops", ["postman"]),
    ("Webpack/Vite", "tools_devops", ["webpack", "vite"]),
    ("Prometheus/Grafana", "tools_devops", ["prometheus", "grafana"]),
    # Technical skills & concepts
    ("REST APIs", "technical_concepts", ["rest api", "rest apis", "restful", "restful api", "restful apis", "restful services", "rest services"]),
    ("Microservices", "technical_concepts", ["microservices", "micro-services", "microservice architecture"]),
    ("gRPC", "technical_concepts", ["grpc"]),
    ("Machine Learning", "technical_concepts", ["machine learning", "ml"]),
    ("Deep Learning", "technical_concepts", ["deep learning", "neural networks", "neural network", "cnn", "rnn", "lstm"]),
    ("Natural Language Processing", "technical_concepts", ["natural language processing", "nlp"]),
    ("Computer Vision", "technical_concepts", ["computer vision", "image processing"]),
    ("Generative AI / LLMs", "technical_concepts", ["generative ai", "genai", "llm", "llms", "large language models", "large language model", "prompt engineering", "rag"]),
    ("Artificial Intelligence", "technical_concepts", ["artificial intelligence", "ai"]),
    ("MLOps", "technical_concepts", ["mlops", "ml ops", "mlflow", "kubeflow"]),
    ("Data Analysis", "technical_concepts", ["data analysis", "data analytics", "exploratory data analysis", "eda"]),
    ("Data Science", "technical_concepts", ["data science"]),
    ("Data Engineering", "technical_concepts", ["data engineering", "data pipelines", "data pipeline", "etl", "elt"]),
    ("Data Visualization", "technical_concepts", ["data visualization", "data visualisation", "matplotlib", "seaborn", "plotly", "d3.js"]),
    ("Statistics", "technical_concepts", ["statistics", "statistical analysis", "hypothesis testing", "a/b testing"]),
    ("Data Structures & Algorithms", "technical_concepts", ["data structures", "algorithms", "dsa"]),
    ("System Design", "technical_concepts", ["system design", "distributed systems", "scalable systems", "software architecture"]),
    ("Object-Oriented Programming", "technical_concepts", ["object-oriented", "object oriented", "oop", "oops"]),
    ("Unit Testing", "technical_concepts", ["unit testing", "unit tests", "test-driven development", "tdd", "automated testing"]),
    ("Agile/Scrum", "technical_concepts", ["agile", "scrum", "kanban"]),
    ("Responsive Design", "technical_concepts", ["responsive design", "responsive web design", "mobile-first"]),
    ("Web Accessibility", "technical_concepts", ["accessibility", "wcag", "a11y"]),
    ("Cybersecurity", "technical_concepts", ["cybersecurity", "cyber security", "information security", "penetration testing", "owasp"]),
    ("Networking", "technical_concepts", ["tcp/ip", "computer networks", "networking", "dns"]),
    # Certifications
    ("AWS Certification", "certifications", ["aws certified", "aws certification", "aws solutions architect", "aws certified developer", "aws cloud practitioner"]),
    ("Azure Certification", "certifications", ["az-900", "az-104", "az-204", "azure fundamentals", "azure administrator", "microsoft certified: azure"]),
    ("Google Cloud Certification", "certifications", ["google cloud certified", "professional cloud architect", "associate cloud engineer"]),
    ("Certified Kubernetes Administrator", "certifications", ["certified kubernetes administrator", "cka", "ckad"]),
    ("PMP", "certifications", ["pmp", "project management professional"]),
    ("Scrum Certification", "certifications", ["certified scrum master", "csm", "psm i", "professional scrum master"]),
    ("CISSP", "certifications", ["cissp"]),
    ("CompTIA Security+", "certifications", ["security+", "comptia security"]),
    ("Oracle Java Certification", "certifications", ["oracle certified professional", "ocpjp", "oracle certified java"]),
    ("TensorFlow Developer Certificate", "certifications", ["tensorflow developer certificate"]),
]

def load_custom_taxonomy(path: str, replace: bool = False) -> List[Tuple[str, str, List[str]]]:
    """Load a buyer-supplied taxonomy JSON file.

    Format: ``{"replace": false, "skills": [{"name": "Salesforce", "category": "tools_devops",
    "aliases": ["salesforce", "sfdc"]}]}``. Entries with the same name override defaults.
    """
    with open(path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict) or not isinstance(payload.get("skills"), list):
        raise ValueError("taxonomy file must be a JSON object with a 'skills' list")
    replace = bool(payload.get("replace", replace))
    custom = []
    for item in payload["skills"][:2000]:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str):
            raise ValueError("each taxonomy skill needs a string 'name'")
        name = item["name"].strip()[:80]
        category = str(item.get("category", "custom"))[:40]
        aliases = item.get("aliases") or [name]
        if not isinstance(aliases, list) or not all(isinstance(a, str) for a in aliases):
            raise ValueError(f"aliases for '{name}' must be a list of strings")
        aliases = [a.strip().lower()[:80] for a in aliases[:30] if a.strip() and not a.startswith("re:")]
        if name and aliases:
            custom.append((name, category, aliases))
    if replace:
        return custom
    names = {entry[0].lower() for entry in custom}
    return [entry for entry in DEFAULT_TAXONOMY if entry[0].lower() not in names] + custom


# ---- talentrank/skill_extractor.py ---------------------------------------------

# Evidence-based extraction of skills, certifications, education and experience.

_LEFT = r"(?<![a-z0-9_+#.])"

_RIGHT = r"(?![a-z0-9_+#]|\.[a-z0-9])"

CompiledSkill = Tuple[str, str, "re.Pattern[str]"]

def _alias_pattern(alias: str) -> str:
    if alias.startswith("re:"):
        return alias[3:]
    return r"\s+".join(re.escape(part) for part in alias.lower().split())

def compile_taxonomy(entries: Iterable[Tuple[str, str, List[str]]]) -> List[CompiledSkill]:
    compiled = []
    for name, category, aliases in entries:
        ordered = sorted(set(aliases), key=len, reverse=True)
        body = "|".join(_alias_pattern(a) for a in ordered)
        compiled.append((name, category, re.compile(f"{_LEFT}(?:{body}){_RIGHT}", re.I | re.M)))
    return compiled

def _snippet(line: str, redact: bool, limit: int = 180) -> str:
    line = line.strip()
    if len(line) > limit:
        line = line[: limit - 3].rstrip() + "..."
    return redact_contact_info(line) if redact else line

def extract_skills(lines: List[str], compiled: List[CompiledSkill], max_evidence: int = 2,
                   redact: bool = True) -> Dict[str, SkillHit]:
    """Return {skill name: SkillHit} for skills present in ``lines``."""
    full = "\n".join(lines)
    hits: Dict[str, SkillHit] = {}
    for name, category, pattern in compiled:
        if not pattern.search(full):
            continue
        hit = SkillHit(name=name, category=category)
        for line in lines:
            if pattern.search(line):
                if len(hit.evidence) < max_evidence:
                    hit.evidence.append(_snippet(line, redact))
                else:
                    break
        hits[name] = hit
    return hits

EDUCATION_LEVELS = {1: "Associate degree / diploma", 2: "Bachelor's degree", 3: "Master's degree", 4: "Doctorate"}

_EDU_PATTERNS = [
    (4, r"\bph\.?\s?d\b|\bdoctorate\b|\bdoctor of philosophy\b"),
    (3, r"\bmaster'?s\b|\bmasters?\s+(?:of|in|degree)\b|\bm\.\s?s\.?(?=[\s,]|$)|\bms\s+in\b|\bm\.?\s?sc\b|"
        r"\bm\.?\s?tech\b|\bmba\b|\bm\.?\s?eng\b|\bmca\b|\bpost\s?graduate\b"),
    (2, r"\bbachelor'?s?\b|\bb\.?\s?tech\b|\bb\.\s?e\.?(?=[\s,]|$)|\bb\.?\s?sc\b|\bb\.\s?s\.?(?=[\s,]|$)|\bbs\s+in\b|"
        r"\bb\.\s?a\.?(?=[\s,]|$)|\bba\s+in\b|\bbca\b|\bundergraduate degree\b|\bb\.?\s?eng\b"),
    (1, r"\bassociate'?s?\s+degree\b|\bdiploma\b"),
]

_EDU_COMPILED = [(level, re.compile(pattern, re.I)) for level, pattern in _EDU_PATTERNS]

def detect_education(lines: List[str], redact: bool = True) -> Tuple[Optional[int], List[str]]:
    """Highest degree level mentioned, with evidence lines."""
    best, evidence = None, []
    for line in lines:
        for level, pattern in _EDU_COMPILED:
            if pattern.search(line):
                if best is None or level > best:
                    best, evidence = level, [_snippet(line, redact)]
                elif level == best and len(evidence) < 2:
                    evidence.append(_snippet(line, redact))
                break
    return best, evidence

_YEARS_STATED = re.compile(
    r"(\d{1,2}(?:\.\d+)?)\s*\+?\s*(?:(?:-|to)\s*\d{1,2}\s*\+?\s*)?(?:years?|yrs?)\b(?:\s+of)?"
    r"(?:\s+[a-z/+#.-]+){0,4}?\s+(?:experience|exp)\b", re.I)

_YEARS_MIN = re.compile(r"(?:minimum|at least|min\.?)\s+(?:of\s+)?(\d{1,2})\s*\+?\s*(?:years?|yrs?)", re.I)

_MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()

_MONTH_RX = r"(?:(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s*,?\s*)?"

_RANGE = re.compile(
    _MONTH_RX + r"((?:19|20)\d{2})\s*(?:-|to|until)\s*" + _MONTH_RX + r"((?:19|20)\d{2}|present|current|now|date|today)",
    re.I)

_EDU_LINE = re.compile(r"universit|college|school|institute|bachelor|master|b\.?\s?tech|degree|gpa|cgpa|"
                       r"coursework|graduat|\bclass of\b|semester|academy", re.I)

def required_years(text: str) -> Optional[float]:
    """Minimum years of experience a job description asks for (lower bound of ranges)."""
    values = [float(m.group(1)) for m in _YEARS_STATED.finditer(text)]
    values += [float(m.group(1)) for m in _YEARS_MIN.finditer(text)]
    values = [v for v in values if 0 < v <= 40]
    return max(values) if values else None

def detect_experience(lines: List[str], reference: date, redact: bool = True) -> dict:
    """Years of experience from explicit statements and work-history date ranges.

    Date ranges on lines that look like education are ignored; overlapping
    ranges are merged so concurrent jobs are not double counted.
    """
    stated, stated_ev = 0.0, []
    intervals: List[Tuple[int, int]] = []
    range_ev: List[str] = []
    ref_month = reference.year * 12 + reference.month - 1
    for line in lines:
        for m in _YEARS_STATED.finditer(line):
            value = float(m.group(1))
            if 0 < value <= 50 and value > stated:
                stated, stated_ev = value, [_snippet(line, redact)]
        if _EDU_LINE.search(line):
            continue
        for m in _RANGE.finditer(line):
            m1, y1, m2, y2 = m.groups()
            start = int(y1) * 12 + (_month_index(m1) if m1 else 0)
            if y2.isdigit():
                end = int(y2) * 12 + (_month_index(m2) if m2 else 11)
            else:
                end = ref_month - 1  # "present": count months completed before the reference month
            end = min(end, ref_month - 1)
            if 0 <= end - start <= 50 * 12:
                intervals.append((start, end))
                if len(range_ev) < 3:
                    range_ev.append(_snippet(line, redact))
    months = _merged_months(intervals)
    from_ranges = round(months / 12.0, 1)
    if stated >= from_ranges and stated > 0:
        return {"years": stated, "basis": "stated in resume", "evidence": stated_ev}
    if from_ranges > 0:
        return {"years": from_ranges, "basis": "estimated from work-history date ranges", "evidence": range_ev}
    return {"years": None, "basis": "not detected", "evidence": []}

def _month_index(token: str) -> int:
    token = token.lower()[:3]
    return _MONTHS.index(token) if token in _MONTHS else 0

def _merged_months(intervals: List[Tuple[int, int]]) -> int:
    total, current = 0, None
    for start, end in sorted(intervals):
        if current is None or start > current[1]:
            if current:
                total += current[1] - current[0] + 1
            current = [start, end]
        else:
            current[1] = max(current[1], end)
    if current:
        total += current[1] - current[0] + 1
    return total


# ---- talentrank/fairness.py ----------------------------------------------------

# Fairness safeguards.

DISCLAIMER = (
    "TalentRank is a screening aid, not a hiring decision. Scores measure how much evidence of the "
    "job's stated requirements appears in each resume's text; they are not calibrated probabilities "
    "of job success and they cannot assess soft skills, potential, or anything the resume does not say. "
    "A qualified person must review every candidate, especially low scorers and documents that could "
    "not be read. Do not use scores as the sole basis for rejecting anyone."
)

_FLAGS: List[Tuple[str, str]] = [
    ("age", r"\b(?:young|youthful|recent graduates? only|digital natives?|max(?:imum)? age|age limit|"
            r"under \d{2}(?: years)?(?: of age| old)?|aged? (?:between )?\d{2}\s*(?:-|to)\s*\d{2}|\d{2}\s*(?:-|to)\s*\d{2} years old|"
            r"overqualified|retirees?)\b"),
    ("gender", r"\b(?:male|female|males|females|men only|women only|gentlemen|ladies|he or she|"
               r"salesman|chairman|manpower|guys)\b"),
    ("family / marital status", r"\b(?:married|unmarried|single (?:candidates?|applicants?|status)|pregnan\w*|maternity|no children|marital status)\b"),
    ("religion", r"\b(?:christian|muslim|hindu|jewish|sikh|buddhist|religion|religious)\b"),
    ("race / ethnicity / national origin", r"\b(?:race(?!\s+conditions?)|racial|ethnicity|ethnic|caucasian|nationality|national origin|"
                                           r"native (?:english )?speakers?|mother tongue)\b"),
    ("disability / health", r"\b(?:able-bodied|physically fit|no disabilit\w+|good health|free of (?:any )?disabilit\w+)\b"),
    ("appearance", r"\b(?:photo required|attach (?:a |your )?photo|headshot|good[- ]looking|attractive appearance)\b"),
    ("citizenship", r"\b(?:citizens? only|citizenship)\b"),
]

_COMPILED = [(label, re.compile(pattern, re.I)) for label, pattern in _FLAGS]

_NOTES = {
    "citizenship": "may be lawful (e.g. security clearance, work authorisation) but confirm it is a genuine legal requirement",
    "age": "age and age proxies are protected in many jurisdictions",
}

def scan_job_description(text: str) -> Tuple[List[str], Set[str]]:
    """Return (warnings, term tokens to exclude from term scoring).

    Every term in a flagged sentence is excluded (not just the matched phrase), so
    companion words such as "energetic" in "young, energetic male" cannot score either.
    Skill detection is unaffected: a skill named in such a sentence is still a skill.
    """
    warnings, excluded = [], set()
    for label, pattern in _COMPILED:
        found = sorted({m.group(0).lower() for m in pattern.finditer(text)})
        if not found:
            continue
        note = _NOTES.get(label, "this is a protected characteristic in many jurisdictions")
        warnings.append(f"Job description references {label} ({', '.join(found[:5])}): {note}. "
                        "The sentence containing it was excluded from term scoring; consider removing it from the posting.")
    if warnings:
        for clause in re.split(r"[\n.;!?]+", text):
            if any(pattern.search(clause) for _label, pattern in _COMPILED):
                excluded.update(tokenize(clause))
    return warnings, excluded


# ---- talentrank/matcher.py -----------------------------------------------------

# Job-description parsing (required vs preferred) and candidate-to-job matching.

_PREF_CUE = re.compile(r"\b(?:preferred|nice[- ]to[- ]have|good[- ]to[- ]have|a plus|is a plus|are a plus|bonus|"
                       r"desirable|desired|ideally|optional|advantageous|an advantage|would be great)\b", re.I)

_REQ_CUE = re.compile(r"\b(?:required|requirements?|must|mandatory|essential|minimum|need to have|you have|"
                      r"qualifications|what you(?:'ll)? need|expected)\b", re.I)

_EQUIVALENT = re.compile(r"\bor equivalent\b|\bequivalent (?:practical |work |professional )?experience\b", re.I)

_DEGREE_CUE = re.compile(r"degree|bachelor|master|ph\.?\s?d|doctorate|b\.?\s?tech|diploma|graduate", re.I)

def _is_heading(line: str) -> bool:
    stripped = line.strip()
    return len(stripped) <= 60 and (stripped.endswith(":") or stripped.startswith("#") or
                                    (stripped.isupper() and len(stripped.split()) <= 6))

def classify_lines(lines: List[str]) -> List[Tuple[str, str]]:
    """Label each line 'required' or 'preferred' using headings and cue phrases."""
    section = "required"
    labelled = []
    for line in lines:
        if _is_heading(line):
            if _PREF_CUE.search(line):
                section = "preferred"
            elif _REQ_CUE.search(line) or re.search(r"skills|experience|responsibilit|about|role", line, re.I):
                section = "required"
        if _PREF_CUE.search(line):
            mode = "preferred"
        elif _REQ_CUE.search(line) and not _is_heading(line):
            mode = "required"
        else:
            mode = section
        labelled.append((mode, line))
    return labelled

def _resolve_terms(terms: Sequence[str], compiled: List[CompiledSkill]) -> Tuple[List[str], List[Tuple[str, str, List[str]]]]:
    """Map caller-supplied skill names to canonical taxonomy names; unknown terms become custom skills."""
    names, custom = [], []
    for raw in terms:
        term = raw.strip()
        if not term:
            continue
        match = next((name for name, _cat, rx in compiled if rx.fullmatch(term.lower()) or name.lower() == term.lower()), None)
        if match is None:
            match = term[:80]
            custom.append((match, "custom", [term.lower()[:80]]))
        if match not in names:
            names.append(match)
    return names, custom

def build_job_profile(job_text: str, taxonomy: List[Tuple[str, str, List[str]]],
                      required: Optional[Sequence[str]] = None,
                      preferred: Optional[Sequence[str]] = None) -> Tuple[JobProfile, List[CompiledSkill]]:
    """Parse a job description. Explicit required/preferred lists take precedence over parsing."""
    compiled = compile_taxonomy(taxonomy)
    # Clause-level units so "Python required; AWS is a plus" is classified per clause.
    lines = [part.strip() for line in split_lines(job_text)
             for part in re.split(r";\s*|(?<=[.!?])\s+(?=[A-Z])", line) if part.strip()]
    profile = JobProfile()
    profile.fairness_warnings, excluded_words = scan_job_description(job_text)
    labelled = classify_lines(lines)
    req_lines = [line for mode, line in labelled if mode == "required"]

    if required or preferred:
        profile.source = "explicit"
        profile.required, custom_r = _resolve_terms(required or [], compiled)
        profile.preferred, custom_p = _resolve_terms(preferred or [], compiled)
        profile.preferred = [p for p in profile.preferred if p not in profile.required]
        extra = {c[0]: c for c in custom_r + custom_p}
        compiled = compiled + compile_taxonomy(extra.values())
    else:
        req_hits = extract_skills(req_lines, compiled, max_evidence=1, redact=False)
        pref_hits = extract_skills([l for m, l in labelled if m == "preferred"], compiled, max_evidence=1, redact=False)
        profile.required = sorted(req_hits)
        profile.preferred = sorted(n for n in pref_hits if n not in req_hits)
    profile.categories = {name: cat for name, cat, _ in compiled if name in profile.required or name in profile.preferred}

    profile.min_years = required_years("\n".join(req_lines))
    edu_lines = [line for line in req_lines if _DEGREE_CUE.search(line)]
    level, _ = detect_education(edu_lines, redact=False)
    if level:
        profile.education_level = level
        profile.education_flexible = any(_EQUIVALENT.search(line) for line in edu_lines)
    weights = term_weights(job_text)
    profile.terms = {t: w for t, w in weights.items() if t not in excluded_words}
    return profile, compiled

def match_skills(profile: JobProfile, candidate_hits: Dict[str, SkillHit]) -> dict:
    return {
        "matched_required": [n for n in profile.required if n in candidate_hits],
        "missing_required": [n for n in profile.required if n not in candidate_hits],
        "matched_preferred": [n for n in profile.preferred if n in candidate_hits],
        "missing_preferred": [n for n in profile.preferred if n not in candidate_hits],
    }

def term_coverage(profile: JobProfile, resume_text: str) -> Tuple[float, List[str], List[str]]:
    """Share of the job description's emphasised terms (weighted) present in the resume."""
    if not profile.terms:
        return 0.0, [], []
    present = set(tokenize(resume_text))
    total = sum(profile.terms.values())
    found = [t for t in profile.terms if t in present]
    missing = [t for t in profile.terms if t not in present]
    return sum(profile.terms[t] for t in found) / total, found, missing


# ---- talentrank/scoring.py -----------------------------------------------------

# Transparent weighted scoring.

COMPONENT_LABELS = {
    "required_skills": "Required skills coverage",
    "preferred_skills": "Preferred skills coverage",
    "jd_term_coverage": "Job-description term coverage",
    "experience": "Years of experience vs. requirement",
    "education": "Education vs. requirement",
    "semantic_similarity": "Semantic similarity (optional local model)",
}

def _ratio(part: int, whole: int) -> Optional[float]:
    return part / whole if whole else None

def compute_components(profile: JobProfile, skills: dict, term_cov: float, experience: dict,
                       education_level: Optional[int], semantic: Optional[float] = None) -> Dict[str, Optional[float]]:
    """Raw component values in [0, 1]; ``None`` means not applicable."""
    components: Dict[str, Optional[float]] = {
        "required_skills": _ratio(len(skills["matched_required"]), len(profile.required)),
        "preferred_skills": _ratio(len(skills["matched_preferred"]), len(profile.preferred)),
        "jd_term_coverage": term_cov if profile.terms else None,
        "experience": None,
        "education": None,
        "semantic_similarity": None if semantic is None else max(0.0, min(1.0, semantic)),
    }
    if profile.min_years:
        years = experience.get("years") or 0.0
        components["experience"] = min(1.0, years / profile.min_years)
    if profile.education_level and not profile.education_flexible:
        components["education"] = 1.0 if (education_level or 0) >= profile.education_level else 0.0
    return components

def combine(components: Dict[str, Optional[float]], weights: Dict[str, float]) -> Dict[str, object]:
    """Weighted, renormalised combination. Returns score and per-component breakdown."""
    applicable = {k: v for k, v in components.items() if v is not None and weights.get(k, 0) > 0}
    total_weight = sum(weights[k] for k in applicable)
    breakdown = {}
    score = 0.0
    for key, value in components.items():
        if key not in applicable:
            breakdown[key] = {"label": COMPONENT_LABELS.get(key, key), "applicable": False,
                              "value": None, "weight": 0.0, "points": 0.0}
            continue
        share = weights[key] / total_weight
        points = 100.0 * share * value
        score += points
        breakdown[key] = {"label": COMPONENT_LABELS.get(key, key), "applicable": True,
                          "value": round(100.0 * value, 1), "weight": round(share, 4), "points": round(points, 2)}
    score = max(0.0, min(100.0, score)) if total_weight else 0.0
    return {"score": round(score, 1), "breakdown": breakdown}

def rank(candidates: List[dict]) -> List[dict]:
    """Deterministic ordering: score, then required coverage, then name; ties are labelled."""
    def key(c: dict):
        req = c["components"]["required_skills"]["value"] or 0.0
        return (-c["score"], -req, c["name"].lower(), c["candidate_id"])

    ordered = sorted(candidates, key=key)
    for position, cand in enumerate(ordered, start=1):
        cand["rank"] = position
        cand["tied_with"] = [o["name"] for o in ordered if o is not cand and o["score"] == cand["score"]]
    return ordered


# ---- talentrank/explainability.py ----------------------------------------------

# Human-readable explanations built only from extracted evidence.

def _join(items: List[str], limit: int = 8) -> str:
    if not items:
        return "none"
    shown = ", ".join(items[:limit])
    return shown + (f" (+{len(items) - limit} more)" if len(items) > limit else "")

def explain_candidate(c: dict, job: dict) -> None:
    """Populate strengths, gaps, explanation, limitations and confidence on candidate ``c``."""
    comp = c["components"]
    req, pref = job["required_skills"], job["preferred_skills"]
    mr = [m["skill"] for m in c["matched_required"]]
    mp = [m["skill"] for m in c["matched_preferred"]]
    strengths, gaps, limits = [], [], list(c.get("extraction_warnings", []))

    if req:
        if mr:
            strengths.append(f"Shows {len(mr)} of {len(req)} required skills: {_join(mr)}")
        if c["missing_required"]:
            gaps.append(f"No evidence of required skill(s): {_join(c['missing_required'])}")
    if pref and mp:
        strengths.append(f"Also shows preferred skill(s): {_join(mp)}")
    if pref and c["missing_preferred"]:
        gaps.append(f"Preferred skill(s) not found: {_join(c['missing_preferred'])}")
    exp = c["experience"]
    if job.get("min_years_experience"):
        need = job["min_years_experience"]
        if exp["years"] is None:
            gaps.append(f"Job asks for {need:g}+ years; no experience duration could be detected in the resume")
            limits.append("Experience duration not detected; verify the work history manually")
        elif exp["years"] >= need:
            strengths.append(f"About {exp['years']:g} years of experience ({exp['basis']}); job asks for {need:g}+")
        else:
            gaps.append(f"About {exp['years']:g} years of experience ({exp['basis']}); job asks for {need:g}+")
    if comp["education"]["applicable"]:
        need = job["education_requirement"]["label"]
        if comp["education"]["value"]:
            strengths.append(f"Meets the education requirement ({need})")
        else:
            gaps.append(f"Education requirement ({need}) not evidenced in the resume")
    if c["certifications"]:
        strengths.append(f"Certifications mentioned: {_join(c['certifications'])}")

    parts = [f"Score {c['score']:.1f}/100."]
    for key in ("required_skills", "preferred_skills", "jd_term_coverage", "experience", "education", "semantic_similarity"):
        item = comp[key]
        if item["applicable"]:
            parts.append(f"{item['label']}: {item['value']:.0f}% x weight {item['weight']:.2f} = {item['points']:.1f} pts.")
    if not req:
        parts.append("No recognised required skills were found in the job description, so the score relies on term coverage; "
                     "pass explicit --required skills for a more reliable ranking.")
    c["strengths"], c["gaps"], c["explanation"] = strengths, gaps, " ".join(parts)

    if c.get("text_chars", 0) < 1200:
        limits.append("Resume text is short; evidence may be incomplete")
    if c.get("status") == "low_text":
        limits.append("Some pages may be images; text extraction may be partial")
    limits.append("Skills are detected from wording only; skills described in other words, or in images, are missed")
    c["limitations"] = limits

    if c.get("status") == "low_text" or not (req or pref):
        c["confidence"] = "low"
    elif len(req) < 3 or c.get("text_chars", 0) < 1200 or c.get("extraction_warnings"):
        c["confidence"] = "medium"
    else:
        c["confidence"] = "high"

def compare_candidates(a: dict, b: dict) -> dict:
    """Explain the score difference between two evaluated candidates, component by component."""
    rows, reasons = [], []
    for key, ca in a["components"].items():
        cb = b["components"][key]
        if not (ca["applicable"] or cb["applicable"]):
            continue
        delta = round(ca["points"] - cb["points"], 2)
        rows.append({"component": ca["label"], "a_points": ca["points"], "b_points": cb["points"], "difference": delta})
    rows.sort(key=lambda r: -abs(r["difference"]))
    a_req = {m["skill"] for m in a["matched_required"]}
    b_req = {m["skill"] for m in b["matched_required"]}
    a_pref = {m["skill"] for m in a["matched_preferred"]}
    b_pref = {m["skill"] for m in b["matched_preferred"]}
    if a_req - b_req:
        reasons.append(f"{a['name']} shows required skill(s) {b['name']} lacks: {_join(sorted(a_req - b_req))}")
    if b_req - a_req:
        reasons.append(f"{b['name']} shows required skill(s) {a['name']} lacks: {_join(sorted(b_req - a_req))}")
    if a_pref - b_pref:
        reasons.append(f"{a['name']} has extra preferred skill(s): {_join(sorted(a_pref - b_pref))}")
    if b_pref - a_pref:
        reasons.append(f"{b['name']} has extra preferred skill(s): {_join(sorted(b_pref - a_pref))}")
    for row in rows:
        if abs(row["difference"]) >= 0.05:
            leader = a["name"] if row["difference"] > 0 else b["name"]
            reasons.append(f"{row['component']}: {leader} +{abs(row['difference']):.1f} pts")
    diff = round(a["score"] - b["score"], 1)
    headline = (f"{a['name']} scored {a['score']:.1f} and {b['name']} scored {b['score']:.1f} "
                f"(difference {diff:+.1f}).")
    return {"a": a["name"], "b": b["name"], "score_difference": diff, "headline": headline,
            "components": rows, "reasons": reasons}


# ---- talentrank/extractor.py ---------------------------------------------------

# Local text extraction for PDF, DOCX, TXT and MD resumes.

MIN_TEXT_CHARS = 80              # below this a document is treated as having no usable text

LOW_TEXT_CHARS_PER_PAGE = 150    # below this average we warn that extraction may be partial

OCR_HINT = ("no extractable text: the file is probably scanned or image-only. Run OCR locally "
            "(for example `ocrmypdf input.pdf output.pdf`) or supply the resume as .txt, then retry")

def _pdf_text(data: bytes) -> Tuple[str, int, list]:
    """Return (text, total_pages, warnings). Raises on unreadable PDFs."""
    warnings = []
    try:
        from pypdf import PdfReader  # pure-Python; the only PDF backend
    except ImportError:
        raise RuntimeError("PDF support needs the 'pypdf' package: pip install pypdf")
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    reader = PdfReader(io.BytesIO(data), strict=False)
    if reader.is_encrypted:
        try:
            if not reader.decrypt(""):
                raise ValueError("encrypted")
        except Exception:
            raise PermissionError("PDF is password-protected; remove the password and retry")
    total = len(reader.pages)
    parts = []
    for index in range(min(total, MAX_PAGES)):
        parts.append(reader.pages[index].extract_text() or "")
    if total > MAX_PAGES:
        warnings.append(f"only the first {MAX_PAGES} of {total} pages were read")
    return "\n".join(parts), total, warnings

def _docx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        try:
            info = archive.getinfo("word/document.xml")
        except KeyError:
            raise ValueError("DOCX file has no document body")
        if info.file_size > MAX_DOCX_XML_BYTES:
            raise ValueError("DOCX document body is too large")
        xml = archive.read(info).decode("utf-8", errors="replace")
    xml = re.sub(r"</w:p>|<w:br\s*/>|<w:cr\s*/>", "\n", xml)
    xml = re.sub(r"<w:tab\s*/>", "\t", xml)
    return html.unescape(re.sub(r"<[^>]+>", "", xml))

def _plain_text(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    return data.decode("utf-8-sig", errors="replace")

def extract_document(filename: str, data: bytes, candidate_id: str) -> Document:
    """Extract text from one file. Never raises; problems are recorded on the Document."""
    doc = Document(candidate_id=candidate_id, display_name=safe_display_name(filename))
    doc.file_type = file_extension(filename).lstrip(".")
    problem = check_file_bytes(filename, data)
    if problem:
        doc.status, doc.error = STATUS_ERROR, problem
        return doc
    try:
        if doc.file_type == "pdf":
            text, doc.pages, extra = _pdf_text(data)
            doc.warnings.extend(extra)
        elif doc.file_type == "docx":
            text, doc.pages = _docx_text(data), 0
        else:
            text, doc.pages = _plain_text(data), 0
    except PermissionError as exc:
        doc.status, doc.error = STATUS_ERROR, str(exc)
        return doc
    except RuntimeError as exc:
        doc.status, doc.error = STATUS_ERROR, str(exc)
        return doc
    except Exception:
        # Deliberately generic: library internals may echo document bytes.
        doc.status, doc.error = STATUS_ERROR, f"could not read this {doc.file_type.upper()} file (corrupted or unsupported structure)"
        return doc

    text = text.replace("\x00", " ")
    if len(text) > MAX_TEXT_CHARS:
        text = text[:MAX_TEXT_CHARS]
        doc.warnings.append(f"text truncated to {MAX_TEXT_CHARS} characters")
    doc.text = text
    visible = len(re.sub(r"\s+", "", text))
    if visible < MIN_TEXT_CHARS:
        doc.status = STATUS_NO_TEXT
        doc.error = OCR_HINT if doc.file_type == "pdf" else "document contains little or no text"
    elif doc.pages and visible / min(doc.pages, MAX_PAGES) < LOW_TEXT_CHARS_PER_PAGE:
        doc.status = STATUS_LOW_TEXT
        doc.warnings.append("very little text per page: some pages may be scanned images, so results may be incomplete")
    else:
        doc.status = STATUS_OK
    return doc


# ---- talentrank/reporting.py ---------------------------------------------------

# Report renderers: Markdown, CSV and HTML, from the engine's JSON result.

def _md(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").strip()

def _skills(items: list) -> str:
    names = [i["skill"] if isinstance(i, dict) else i for i in items]
    return ", ".join(names) if names else "none"

def render_markdown(result: dict, top: Optional[int] = None, comparisons: Optional[List[dict]] = None) -> str:
    job, cands = result["job"], result["candidates"][: top or None]
    out = ["# Candidate Evaluation Report", "",
           f"_Generated locally by TalentRank {result['engine_version']} (reference date {result['reference_date']})._", "",
           f"> **Important:** {result['disclaimer']}", "", "## Job requirements analysed", "",
           f"- **Required skills** ({job['requirement_source']}): {_skills(job['required_skills'])}",
           f"- **Preferred skills:** {_skills(job['preferred_skills'])}",
           f"- **Minimum experience:** {format(job['min_years_experience'], 'g') + '+ years' if job['min_years_experience'] else 'not specified'}"]
    edu = job.get("education_requirement")
    out.append(f"- **Education:** {edu['label'] + (' (or equivalent experience)' if edu['flexible'] else '') if edu else 'not specified'}")
    for warning in job.get("fairness_warnings", []):
        out.append(f"- **Warning:** {warning}")
    summary = result["summary"]
    out += ["", "## Ranking", "",
            f"{summary['evaluated']} of {summary['submitted']} resumes evaluated.", "",
            "| Rank | Candidate | Score | Required skills | Missing required | Confidence |",
            "|---:|---|---:|---|---|---|"]
    for c in cands:
        req_total = len(job["required_skills"])
        tie = " (tie)" if c.get("tied_with") else ""
        out.append(f"| {c['rank']}{tie} | {_md(c['name'])} | {c['score']:.1f} | "
                   f"{len(c['matched_required'])}/{req_total} | {_md(', '.join(c['missing_required']) or '-')} | {c['confidence']} |")
    if job["required_skills"] and cands:
        out += ["", "## Required-skill matrix", "",
                "| Skill | " + " | ".join(_md(c["name"]) for c in cands) + " |",
                "|---|" + "---|" * len(cands)]
        for skill in job["required_skills"] + job["preferred_skills"]:
            kind = "" if skill in job["required_skills"] else " _(preferred)_"
            marks = []
            for c in cands:
                have = {m["skill"] for m in c["matched_required"] + c["matched_preferred"]}
                marks.append("yes" if skill in have else "NO")
            out.append(f"| {_md(skill)}{kind} | " + " | ".join(marks) + " |")
    for c in cands:
        out += ["", f"## {c['rank']}. {_md(c['name'])}: {c['score']:.1f}/100", "", c["explanation"], ""]
        if c["strengths"]:
            out += ["**Strengths**", ""] + [f"- {_md(s)}" for s in c["strengths"]] + [""]
        if c["gaps"]:
            out += ["**Potential gaps**", ""] + [f"- {_md(g)}" for g in c["gaps"]] + [""]
        evidence = [m for m in c["matched_required"] + c["matched_preferred"] if m["evidence"]]
        if evidence:
            out += ["**Evidence from the resume**", ""]
            out += [f"- *{_md(m['skill'])}*: \"{_md(m['evidence'][0])}\"" for m in evidence[:8]] + [""]
        if c["other_skills"]:
            out.append("**Other skills found:** " + "; ".join(f"{k}: {', '.join(v)}" for k, v in c["other_skills"].items()))
            out.append("")
        out += ["**Limitations**", ""] + [f"- {_md(l)}" for l in c["limitations"]]
    for comp in comparisons or []:
        out += ["", f"## Comparison: {_md(comp['a'])} vs {_md(comp['b'])}", "", comp["headline"], ""]
        out += [f"- {_md(r)}" for r in comp["reasons"]] or ["- No material differences."]
    if result["not_evaluated"]:
        out += ["", "## Not evaluated (needs manual review)", ""]
        out += [f"- **{_md(s['name'])}**: {_md(s['reason'])}" for s in result["not_evaluated"]]
    out += ["", "## Methodology", "", result["methodology"], "",
            "Weights: " + ", ".join(f"{k} {v}" for k, v in result["weights"].items() if v), ""]
    return "\n".join(out)

def _csv_safe(value: object) -> str:
    text = str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text

def render_csv(result: dict) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["rank", "candidate", "score", "confidence", "matched_required", "missing_required",
                     "matched_preferred", "missing_preferred", "experience_years", "education", "explanation"])
    for c in result["candidates"]:
        writer.writerow([_csv_safe(v) for v in (
            c["rank"], c["name"], f"{c['score']:.1f}", c["confidence"],
            "; ".join(m["skill"] for m in c["matched_required"]), "; ".join(c["missing_required"]),
            "; ".join(m["skill"] for m in c["matched_preferred"]), "; ".join(c["missing_preferred"]),
            c["experience"]["years"] if c["experience"]["years"] is not None else "",
            c["education"]["highest"] or "", c["explanation"])])
    for s in result["not_evaluated"]:
        writer.writerow([_csv_safe(v) for v in ("", s["name"], "", "", "", "", "", "", "", "", f"NOT EVALUATED: {s['reason']}")])
    return buffer.getvalue()

def render_html(result: dict, top: Optional[int] = None) -> str:
    e = html.escape
    rows = []
    for c in result["candidates"][: top or None]:
        rows.append(
            f"<tr><td>{c['rank']}</td><td>{e(c['name'])}</td><td>{c['score']:.1f}</td>"
            f"<td>{e(', '.join(m['skill'] for m in c['matched_required']) or '-')}</td>"
            f"<td>{e(', '.join(c['missing_required']) or '-')}</td><td>{e(c['confidence'])}</td>"
            f"<td>{e(c['explanation'])}</td></tr>")
    skipped = "".join(f"<li><b>{e(s['name'])}</b>: {e(str(s['reason']))}</li>" for s in result["not_evaluated"])
    warnings = "".join(f"<li>{e(w)}</li>" for w in result["job"].get("fairness_warnings", []))
    return ("<!doctype html><html><head><meta charset='utf-8'><title>TalentRank report</title>"
            "<style>body{font-family:system-ui,sans-serif;margin:2rem;max-width:1200px}table{border-collapse:collapse;width:100%}"
            "td,th{border:1px solid #ccc;padding:6px;vertical-align:top;text-align:left}.note{background:#fff7e0;padding:1rem}</style>"
            f"</head><body><h1>Candidate Evaluation Report</h1><p class='note'>{e(result['disclaimer'])}</p>"
            f"<p>Required: {e(', '.join(result['job']['required_skills']) or 'none')}<br>"
            f"Preferred: {e(', '.join(result['job']['preferred_skills']) or 'none')}</p>"
            + (f"<h2>Job description warnings</h2><ul>{warnings}</ul>" if warnings else "")
            + "<table><tr><th>Rank</th><th>Candidate</th><th>Score</th><th>Required found</th><th>Required missing</th>"
              "<th>Confidence</th><th>Explanation</th></tr>" + "".join(rows) + "</table>"
            + (f"<h2>Not evaluated</h2><ul>{skipped}</ul>" if skipped else "")
            + f"<h2>Methodology</h2><p>{e(result['methodology'])}</p></body></html>")


# ---- talentrank/engine.py ------------------------------------------------------

# Evaluation pipeline: extract -> parse job -> match -> score -> explain -> rank.

METHODOLOGY = ("Weighted sum of coverage ratios (required skills, preferred skills, job-description term coverage, "
               "experience, education). Components the job description does not specify are excluded and the "
               "remaining weights renormalised. Scores are bounded 0-100 and reproducible for identical inputs, "
               "configuration and reference date.")

def evaluate(job_description: str, files: Sequence[Tuple[str, bytes]], *,
             required: Optional[Sequence[str]] = None, preferred: Optional[Sequence[str]] = None,
             taxonomy: Optional[list] = None, config: Optional[ScoringConfig] = None,
             reference_date: Optional[date] = None,
             semantic_scorer: Optional[Callable[[str, str], Optional[float]]] = None,
             preread_errors: Optional[List[Tuple[str, str]]] = None) -> dict:
    """Evaluate resumes against a job description entirely locally.

    ``files`` is a sequence of (filename, bytes). Returns a JSON-serialisable dict.
    Raises ValidationError for invalid job descriptions or file counts.
    """
    config = config or ScoringConfig()
    config.validate()
    job_text = validate_job_description(job_description)
    validate_file_count(len(files) + len(preread_errors or []))
    reference = reference_date or date.today()
    redact = config.redact_contact_info

    profile, compiled = build_job_profile(job_text, taxonomy or DEFAULT_TAXONOMY, required, preferred)
    job = {
        "required_skills": profile.required,
        "preferred_skills": profile.preferred,
        "skill_categories": {n: CATEGORIES.get(c, c) for n, c in profile.categories.items()},
        "requirement_source": profile.source,
        "min_years_experience": profile.min_years,
        "education_requirement": None if not profile.education_level else {
            "level": profile.education_level, "label": EDUCATION_LEVELS[profile.education_level],
            "flexible": profile.education_flexible},
        "key_terms": list(profile.terms)[:20],
        "fairness_warnings": profile.fairness_warnings,
    }

    evaluated, skipped = [], []
    for name, reason in preread_errors or []:
        skipped.append({"name": safe_display_name(name), "status": "error", "reason": reason})
    for index, (filename, data) in enumerate(files, start=1):
        cid = f"C{index:02d}"
        doc = extract_document(filename, data, cid)
        label = f"Candidate {index:02d}" if config.anonymize else doc.display_name
        if doc.status not in (STATUS_OK, STATUS_LOW_TEXT):
            skipped.append({"name": label, "status": doc.status, "reason": doc.error})
            continue
        evaluated.append(_evaluate_one(doc, label, profile, compiled, job, job_text, config, reference, semantic_scorer))
        doc.text = ""  # release resume text as soon as it is no longer needed

    ranked = rank(evaluated)
    scores = [c["score"] for c in ranked]
    return {
        "tool": "TalentRank",
        "engine_version": ENGINE_VERSION,
        "reference_date": reference.isoformat(),
        "methodology": METHODOLOGY,
        "weights": dict(config.weights),
        "job": job,
        "summary": {
            "submitted": len(files) + len(preread_errors or []),
            "evaluated": len(ranked),
            "not_evaluated": len(skipped),
            "highest_score": max(scores) if scores else None,
            "lowest_score": min(scores) if scores else None,
        },
        "candidates": ranked,
        "not_evaluated": skipped,
        "disclaimer": DISCLAIMER,
    }

def _evaluate_one(doc, label, profile, compiled, job, job_text, config, reference, semantic_scorer) -> dict:
    redact = config.redact_contact_info
    lines = split_lines(doc.text)
    hits = extract_skills(lines, compiled, config.max_evidence_per_skill, redact)
    skills = match_skills(profile, hits)
    coverage, found_terms, missing_terms = term_coverage(profile, doc.text)
    experience = detect_experience(lines, reference, redact)
    edu_level, edu_evidence = detect_education(lines, redact)
    semantic = None
    if semantic_scorer is not None:
        try:
            semantic = semantic_scorer(job_text, doc.text)
        except Exception:
            semantic = None
    combined = combine(compute_components(profile, skills, coverage, experience, edu_level, semantic), config.weights)

    def detail(names):
        return [{"skill": n, "category": CATEGORIES.get(hits[n].category, hits[n].category), "evidence": hits[n].evidence}
                for n in names]

    listed = set(profile.required) | set(profile.preferred)
    other = {}
    for name, hit in sorted(hits.items()):
        if name not in listed and hit.category != "certifications":
            other.setdefault(CATEGORIES.get(hit.category, hit.category), []).append(name)
    candidate = {
        "candidate_id": doc.candidate_id,
        "name": label,
        "file_type": doc.file_type,
        "pages": doc.pages,
        "status": doc.status,
        "score": combined["score"],
        "components": combined["breakdown"],
        "matched_required": detail(skills["matched_required"]),
        "missing_required": skills["missing_required"],
        "matched_preferred": detail(skills["matched_preferred"]),
        "missing_preferred": skills["missing_preferred"],
        "other_skills": other,
        "certifications": sorted(n for n, h in hits.items() if h.category == "certifications"),
        "experience": experience,
        "education": {"highest": EDUCATION_LEVELS.get(edu_level), "evidence": edu_evidence},
        "jd_terms_found": found_terms[:15],
        "jd_terms_missing": missing_terms[:15],
        "diagnostics": {"tf_cosine_similarity": round(cosine_tf(job_text, doc.text), 4)},
        "extraction_warnings": list(doc.warnings),
        "text_chars": len(doc.text),
    }
    explain_candidate(candidate, job)
    return candidate

def evaluate_paths(job_description: str, paths: Sequence[str], **kwargs) -> dict:
    """Convenience wrapper reading local files (with size limits) before :func:`evaluate`."""
    files, errors = [], []
    for path in paths:
        try:
            files.append(read_file_limited(path))
        except (ValidationError, OSError) as exc:
            errors.append((path, str(exc) if isinstance(exc, ValidationError) else "file could not be read"))
    return evaluate(job_description, files, preread_errors=errors, **kwargs)


# ---- talentrank/cli.py ---------------------------------------------------------

# Command-line interface: ``python -m talentrank --job job.md resumes/``.

def _split_list(value: Optional[str]) -> Optional[List[str]]:
    if not value:
        return None
    return [part.strip() for part in value.split(",") if part.strip()]

def _parse_weights(value: Optional[str], config: ScoringConfig) -> None:
    if not value:
        return
    for pair in value.split(","):
        key, _, number = pair.partition("=")
        key = key.strip()
        if key not in config.weights:
            raise ValidationError(f"unknown weight '{key}' (valid: {', '.join(config.weights)})")
        try:
            config.weights[key] = float(number)
        except ValueError:
            raise ValidationError(f"weight for '{key}' must be a number")

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="talentrank", description="Rank resumes against a job description, locally and explainably.")
    p.add_argument("resumes", nargs="+", help="resume files (.pdf .docx .txt .md) and/or folders containing them")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--job", help="path to a job description text/markdown file")
    src.add_argument("--job-text", help="job description passed inline")
    p.add_argument("--required", help="comma-separated required skills (overrides automatic detection)")
    p.add_argument("--preferred", help="comma-separated preferred skills")
    p.add_argument("--weights", help="e.g. required_skills=0.6,jd_term_coverage=0.1")
    p.add_argument("--taxonomy", help="custom taxonomy JSON file (extends the default)")
    p.add_argument("--anonymize", action="store_true", help="label candidates 'Candidate 01'... instead of file names")
    p.add_argument("--no-redact", action="store_true", help="keep e-mails/phones in evidence snippets (default: redacted)")
    p.add_argument("--reference-date", help="YYYY-MM-DD used for 'present' in date ranges (default: today)")
    p.add_argument("--format", choices=["json", "md", "csv", "html"], default="json")
    p.add_argument("--top", type=int, help="limit report to the top N candidates (md/html)")
    p.add_argument("--output", help="write the result to this file instead of stdout")
    return p

def _read_job(args) -> str:
    if args.job_text is not None:
        return args.job_text
    if not os.path.isfile(args.job):
        raise ValidationError("job description file not found")
    with open(args.job, "r", encoding="utf-8", errors="replace") as handle:
        return handle.read(200_000)

def run(argv: Optional[List[str]] = None, extra_kwargs: Optional[dict] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = ScoringConfig(anonymize=args.anonymize, redact_contact_info=not args.no_redact)
        _parse_weights(args.weights, config)
        ref = date.fromisoformat(args.reference_date) if args.reference_date else None
        taxonomy = load_custom_taxonomy(args.taxonomy) if args.taxonomy else None
        result = evaluate_paths(_read_job(args), collect_resume_paths(args.resumes),
                                required=_split_list(args.required), preferred=_split_list(args.preferred),
                                taxonomy=taxonomy, config=config, reference_date=ref, **(extra_kwargs or {}))
    except (ValidationError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    if args.format == "md":
        output = render_markdown(result, top=args.top)
    elif args.format == "csv":
        output = render_csv(result)
    elif args.format == "html":
        output = render_html(result, top=args.top)
    else:
        output = json.dumps(result, indent=2, ensure_ascii=False)
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="") as handle:
            handle.write(output)
        print(json.dumps({"written": args.output, "evaluated": result["summary"]["evaluated"],
                          "not_evaluated": result["summary"]["not_evaluated"]}))
    else:
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except AttributeError:
            pass
        print(output)
    return 0

def main() -> None:
    sys.exit(run())


if __name__ == "__main__":
    main()
