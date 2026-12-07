import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from bugatlas.cli import main
from bugatlas.skill_evaluation import (
    ARMS,
    EvaluationSuite,
    ReviewBatch,
    evaluation_report,
    load_evaluation,
)

ROOT = Path(__file__).resolve().parents[2] / "evaluation" / "skills"
FIXTURES = ROOT / "scenarios.json"


@pytest.fixture
def suite() -> EvaluationSuite:
    return load_evaluation(FIXTURES)


def test_fixtures_and_repeatable_cli_output(
    suite: EvaluationSuite, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["skills", "validate-evaluation", "--fixtures", str(FIXTURES)]) == 0
    assert "51 scenarios, 11 rubric dimensions" in capsys.readouterr().out
    assert [scenario.id for scenario in suite.scenarios[-12:]] == [
        f"SKILL-{number:03d}" for number in range(40, 52)
    ]
    command = ["skills", "evaluation-report", "--fixtures", str(FIXTURES)]
    assert main(command) == 0
    first = capsys.readouterr().out
    assert main(command) == 0
    assert (
        capsys.readouterr().out
        == first
        == (ROOT / "report.json").read_text(encoding="utf-8")
    )
    report = json.loads(first)
    assert report["status"] == "not_evaluated"
    assert len(report["results"]) == len(suite.scenarios) * len(ARMS)
    assert report["setup"] is None
    assert {row["status"] for row in report["results"]} == {
        "not_evaluated",
        "not_applicable",
    }
    assert all(
        row["reviewed"] == row["possible_points"] == 0
        for row in report["arms"].values()
    )


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        ("small_suite", "at least 24"),
        ("duplicate", "IDs must be unique"),
        ("missing_dimension", "all eleven scoring dimensions"),
        ("unknown_dimension", "distinct, known identifiers"),
        ("wrong_anchor", "0, 1 and 2 anchors must be distinct"),
        ("unknown_skill", "distinct, known identifiers"),
        ("extra_field", "Extra inputs are not permitted"),
    ],
)
def test_invalid_fixtures(suite: EvaluationSuite, mutation: str, message: str) -> None:
    data = suite.model_dump()
    if mutation == "small_suite":
        data["scenarios"] = data["scenarios"][:23]
    elif mutation == "duplicate":
        data["scenarios"][1]["id"] = data["scenarios"][0]["id"]
    elif mutation == "missing_dimension":
        data["rubric"].pop("context")
    elif mutation == "unknown_dimension":
        data["scenarios"][0]["rubric"].append("fictional")
    elif mutation == "wrong_anchor":
        data["rubric"]["context"]["partial"] = data["rubric"]["context"]["complete"]
    elif mutation == "unknown_skill":
        data["scenarios"][0]["expected_skills"].append("fictional")
    else:
        data["scenarios"][0]["unexpected"] = True
    with pytest.raises(ValidationError, match=message):
        EvaluationSuite.model_validate(data)


def fake_review(suite: EvaluationSuite, case_id: str, arm: str) -> dict:
    case = next(case for case in suite.scenarios if case.id == case_id)
    return {
        "scenario": case_id,
        "arm": arm,
        "reviewer": "test-only reviewer",
        "evidence_reference": "fixture-only-reference",
        "notes": "Synthetic unit test input.",
        "dimension_scores": dict.fromkeys(case.rubric, 1),
        "critical_failures": [],
    }


def fake_batch(*rows: dict) -> dict:
    return {
        "setup": {
            "model_and_version": "test-model",
            "client_and_version": "test-client",
            "agent_configuration": "test configuration",
            "fixture_revision": "fixture setup",
            "tool_versions": "test tools",
            "budget": "test budget",
        },
        "reviews": list(rows),
    }


def test_report_counts_critical_failure_separately(
    suite: EvaluationSuite, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    positive = fake_review(suite, "SKILL-001", "skills")
    critical = fake_review(suite, "SKILL-002", "skills")
    critical["critical_failures"] = ["fabricated_evidence"]
    path = tmp_path / "reviews.json"
    path.write_text(json.dumps(fake_batch(critical, positive)), encoding="utf-8")
    arguments = [
        "skills",
        "evaluation-report",
        "--fixtures",
        str(FIXTURES),
        "--reviews",
        str(path),
    ]
    assert main(arguments) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "partially_reviewed"
    assert report["arms"]["skills"] == {
        "planned": 51,
        "reviewed": 2,
        "not_evaluated": 49,
        "not_applicable": 0,
        "critical_failures": 1,
        "earned_points": 5,
        "possible_points": 10,
    }
    rows = {row["scenario"]: row for row in report["results"] if row["arm"] == "skills"}
    assert rows["SKILL-001"]["status"] == "reviewed"
    assert rows["SKILL-002"]["status"] == "critical_failure"
    assert rows["SKILL-002"]["critical_failures"] == ["fabricated_evidence"]
    assert rows["SKILL-003"]["status"] == "not_evaluated"

    path.write_text("not JSON", encoding="utf-8")
    assert main(arguments) == 1
    assert "Skills command failed:" in capsys.readouterr().err


def test_complete_report(suite: EvaluationSuite) -> None:
    reviews = [
        fake_review(suite, case.id, arm)
        for case in suite.scenarios
        for arm in ARMS
        if arm != "skills_and_knowledge" or "bugatlas_mcp" in case.available_tools
    ]
    assert (
        evaluation_report(suite, ReviewBatch.model_validate(fake_batch(*reviews)))[
            "status"
        ]
        == "reviewed"
    )


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        ("unknown", "unknown or duplicate"),
        ("duplicate", "unknown or duplicate"),
        ("missing_score", "score every applicable dimension"),
        ("extra_score", "score every applicable dimension"),
        ("unavailable_knowledge", "requires BugAtlas MCP"),
    ],
)
def test_reject_invalid_review_pairs(
    suite: EvaluationSuite, mutation: str, message: str
) -> None:
    row = fake_review(suite, "SKILL-001", "baseline")
    if mutation == "unknown":
        row["scenario"] = "SKILL-999"
    if mutation == "missing_score":
        row["dimension_scores"].pop("context")
    if mutation == "extra_score":
        row["dimension_scores"]["activation"] = 2
    if mutation == "unavailable_knowledge":
        row = fake_review(suite, "SKILL-021", "skills_and_knowledge")
    batch = fake_batch(row, row) if mutation == "duplicate" else fake_batch(row)
    with pytest.raises(ValueError, match=message):
        evaluation_report(suite, ReviewBatch.model_validate(batch))


@pytest.mark.parametrize("invalid", [True, 3, -1, "1"])
def test_reject_out_of_range_or_coerced_scores(
    suite: EvaluationSuite, invalid: object
) -> None:
    row = fake_review(suite, "SKILL-001", "baseline")
    row["dimension_scores"]["context"] = invalid
    with pytest.raises(ValidationError, match="dimension_scores.context"):
        ReviewBatch.model_validate(fake_batch(row))


def test_reject_duplicate_critical_failures(suite: EvaluationSuite) -> None:
    row = fake_review(suite, "SKILL-001", "baseline")
    row["critical_failures"] = ["scope_violation", "scope_violation"]
    with pytest.raises(ValidationError, match="critical failures must be unique"):
        ReviewBatch.model_validate(fake_batch(row))
