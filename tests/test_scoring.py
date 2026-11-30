import json

import pytest

from conftest import JOB_DESCRIPTION, PARTIAL_RESUME, REF_DATE, STRONG_RESUME, UNRELATED_RESUME
from talentrank import ScoringConfig, evaluate
from talentrank.scoring import combine


def run(files, jd=JOB_DESCRIPTION, **kw):
    return evaluate(jd, [(n, t.encode("utf-8")) for n, t in files], reference_date=REF_DATE, **kw)


def by_name(result, name):
    return next(c for c in result["candidates"] if c["name"] == name)


# --------------------------------------------------------------------- formula properties
def test_combine_renormalises_and_bounds():
    weights = {"a": 0.5, "b": 0.3, "c": 0.2}
    out = combine({"a": 1.0, "b": None, "c": 0.0}, weights)
    assert out["score"] == pytest.approx(100 * 0.5 / 0.7, abs=0.05)
    assert out["breakdown"]["b"]["applicable"] is False
    assert sum(v["weight"] for v in out["breakdown"].values()) == pytest.approx(1.0, abs=1e-3)
    assert combine({"a": None}, weights)["score"] == 0.0


def test_points_sum_to_score(sample_files):
    for c in evaluate(JOB_DESCRIPTION, sample_files, reference_date=REF_DATE)["candidates"]:
        assert sum(v["points"] for v in c["components"].values()) == pytest.approx(c["score"], abs=0.1)


def test_scores_bounded_for_many_inputs():
    texts = [STRONG_RESUME, PARTIAL_RESUME, UNRELATED_RESUME, STRONG_RESUME * 20, "Python " * 500,
             JOB_DESCRIPTION, "x" * 300]
    result = run([(f"r{i}.txt", t) for i, t in enumerate(texts)])
    for c in result["candidates"]:
        assert 0.0 <= c["score"] <= 100.0
        for comp in c["components"].values():
            assert comp["value"] is None or 0.0 <= comp["value"] <= 100.0


def test_no_arbitrary_floor_for_unrelated_resume():
    """The legacy ranker added +55 to low similarities; an unrelated resume must now score low."""
    assert run([("chef.txt", UNRELATED_RESUME)])["candidates"][0]["score"] < 10


def test_resume_containing_everything_scores_100():
    resume = JOB_DESCRIPTION + "\nI have 6 years of experience."
    assert run([("all.txt", resume)])["candidates"][0]["score"] == 100.0


def test_monotonic_more_evidence_never_lowers_score():
    base = run([("a.txt", PARTIAL_RESUME)])["candidates"][0]["score"]
    more = run([("a.txt", PARTIAL_RESUME + "\nBuilt REST APIs with Django and Docker.")])["candidates"][0]["score"]
    assert more > base


def test_more_experience_is_not_penalised():
    five = run([("a.txt", STRONG_RESUME)])["candidates"][0]
    twenty = run([("a.txt", STRONG_RESUME.replace("5 years", "20 years"))])["candidates"][0]
    assert twenty["score"] == five["score"]
    assert twenty["components"]["experience"]["value"] == 100.0


def test_reproducible_and_batch_independent(sample_files):
    one = evaluate(JOB_DESCRIPTION, sample_files, reference_date=REF_DATE)
    two = evaluate(JOB_DESCRIPTION, sample_files, reference_date=REF_DATE)
    assert json.dumps(one, sort_keys=True) == json.dumps(two, sort_keys=True)
    alone = evaluate(JOB_DESCRIPTION, sample_files[:1], reference_date=REF_DATE)["candidates"][0]["score"]
    assert alone == by_name(one, "strong.pdf")["score"]


def test_ranking_order_and_ties():
    result = run([("b.txt", STRONG_RESUME), ("a.txt", STRONG_RESUME), ("c.txt", PARTIAL_RESUME)])
    names = [c["name"] for c in result["candidates"]]
    assert names == ["a.txt", "b.txt", "c.txt"]  # tie broken alphabetically
    assert result["candidates"][0]["tied_with"] == ["b.txt"]
    assert [c["rank"] for c in result["candidates"]] == [1, 2, 3]


def test_custom_weights_and_validation():
    only_required = ScoringConfig()
    only_required.weights = {k: 0.0 for k in only_required.weights}
    only_required.weights["required_skills"] = 1.0
    c = run([("p.txt", PARTIAL_RESUME)], config=only_required)["candidates"][0]
    assert c["score"] == pytest.approx(100 * 2 / 5, abs=0.05)  # 2 of 5 required skills
    bad = ScoringConfig()
    bad.weights["experience"] = -1
    with pytest.raises(ValueError):
        run([("p.txt", PARTIAL_RESUME)], config=bad)


# --------------------------------------------------------------------- validation scenarios A-G
SCENARIO_JD = """Data Engineer
Requirements:
- 3+ years of experience
- Python, SQL and Apache Airflow
- Apache Spark
- Bachelor's degree in Computer Science required
Nice to have:
- Snowflake
- Kafka
- Docker
"""

A_ALL = """Data engineer with 5 years of experience.
Built pipelines in Python and SQL orchestrated with Apache Airflow on Apache Spark.
Bachelor of Science in Computer Science."""
B_SOME = """Data analyst with 4 years of experience using Python and SQL for reporting.
Bachelor of Engineering."""
C_PREFERRED_ONLY = """Platform engineer with 6 years of experience running Snowflake, Kafka and Docker.
Bachelor of Science in Computer Science."""
D_NOTHING = """Retail store manager responsible for staff rotas, customer service and stock control.
Trained new team members, handled supplier deliveries and ran weekly sales meetings."""
E_NO_DEGREE = """Data engineer with 5 years of experience.
Built pipelines in Python and SQL orchestrated with Apache Airflow on Apache Spark.
Self-taught; completed online coursework."""
F_PROJECTS = """Student portfolio.
PROJECTS
- Built an Apache Airflow DAG that loads data with Python and SQL into Apache Spark.
Bachelor of Science in Computer Science, 2022 - 2026."""
G_BAD_DATES = """Data engineer. Python, SQL, Apache Airflow, Apache Spark.
Acme Data: since summer of nineteen to now
Beta Corp: '17 - '19
Bachelor of Science in Computer Science."""


@pytest.fixture(scope="module")
def scenarios():
    files = [("A.txt", A_ALL), ("B.txt", B_SOME), ("C.txt", C_PREFERRED_ONLY), ("D.txt", D_NOTHING),
             ("E.txt", E_NO_DEGREE), ("F.txt", F_PROJECTS), ("G.txt", G_BAD_DATES)]
    return run(files, jd=SCENARIO_JD)


def test_scenario_job_parsed(scenarios):
    job = scenarios["job"]
    assert set(job["required_skills"]) == {"Python", "SQL", "Apache Airflow", "Apache Spark"}
    assert set(job["preferred_skills"]) == {"Snowflake", "Apache Kafka", "Docker"}
    assert job["education_requirement"]["flexible"] is False


def test_A_all_required(scenarios):
    a = by_name(scenarios, "A.txt")
    assert a["missing_required"] == [] and a["rank"] == 1
    assert a["components"]["required_skills"]["value"] == 100.0


def test_B_some_required(scenarios):
    b = by_name(scenarios, "B.txt")
    assert b["components"]["required_skills"]["value"] == 50.0
    assert set(b["missing_required"]) == {"Apache Airflow", "Apache Spark"}
    assert by_name(scenarios, "D.txt")["score"] < b["score"] < by_name(scenarios, "A.txt")["score"]


def test_C_preferred_cannot_compensate_for_missing_required(scenarios):
    c = by_name(scenarios, "C.txt")
    assert c["components"]["preferred_skills"]["value"] == 100.0
    assert c["components"]["required_skills"]["value"] == 0.0
    assert c["score"] < by_name(scenarios, "B.txt")["score"]
    assert any("required" in g for g in c["gaps"])


def test_D_no_relevant_evidence(scenarios):
    d = by_name(scenarios, "D.txt")
    assert d["score"] < 10 and d["rank"] == 7
    assert len(d["missing_required"]) == 4


def test_E_missing_mandatory_qualification(scenarios):
    a, e = by_name(scenarios, "A.txt"), by_name(scenarios, "E.txt")
    assert e["components"]["education"]["value"] == 0.0
    # Identical skills/experience: the gap is the education share plus the JD degree wording it lacks.
    for key in ("required_skills", "preferred_skills", "experience"):
        assert a["components"][key]["points"] == e["components"][key]["points"]
    term_gap = a["components"]["jd_term_coverage"]["points"] - e["components"]["jd_term_coverage"]["points"]
    assert a["score"] - e["score"] == pytest.approx(a["components"]["education"]["points"] + term_gap, abs=0.2)
    assert e["score"] < a["score"] and e["rank"] == 2
    assert any("Education requirement" in g for g in e["gaps"])


def test_F_project_skills_count_but_no_experience(scenarios):
    f = by_name(scenarios, "F.txt")
    assert f["missing_required"] == []  # lexical: project mentions are evidence too (documented limitation)
    assert f["experience"]["years"] is None  # education date range is not work experience
    assert f["components"]["experience"]["value"] == 0.0
    assert any("Experience duration not detected" in l for l in f["limitations"])


def test_G_ambiguous_dates_handled_gracefully(scenarios):
    g = by_name(scenarios, "G.txt")
    assert g["experience"]["basis"] == "not detected"
    assert any("verify the work history" in l for l in g["limitations"])
    assert g["missing_required"] == []
