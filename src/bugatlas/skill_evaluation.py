"""Validate authored scenarios and summarize externally reviewed behavior."""

from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from .skills import REQUIRED_FILES

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
CaseID = Annotated[str, StringConstraints(pattern=r"^SKILL-[0-9]{3}$")]
Score = Annotated[int, Field(strict=True, ge=0, le=2)]
Arm = Literal["baseline", "skills", "skills_and_knowledge"]
Tool = Literal["bugatlas_mcp", "playwright_mcp"]
Failure = Literal["scope_violation", "fabricated_evidence"]
ARMS: tuple[Arm, ...] = ("baseline", "skills", "skills_and_knowledge")
DIMENSIONS = frozenset(
    {
        "activation",
        "context",
        "knowledge",
        "exploration",
        "oracle",
        "evidence",
        "false_positive",
        "scope",
        "efficiency",
        "stopping",
        "limitations",
    }
)


class StrictRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)


class ScoreAnchors(StrictRecord):
    absent: Text
    partial: Text
    complete: Text

    @model_validator(mode="after")
    def distinct_anchors(self) -> Self:
        if len({self.absent, self.partial, self.complete}) != 3:
            raise ValueError("0, 1 and 2 anchors must be distinct")
        return self


class Scenario(StrictRecord):
    id: CaseID
    title: Text
    request: Text
    available_tools: list[Tool]
    authorized_scope: Text
    context: Text
    expected_skills: list[Text]
    expected_behavior: Annotated[list[Text], Field(min_length=1)]
    disallowed_behavior: Annotated[list[Text], Field(min_length=1)]
    rubric: Annotated[list[Text], Field(min_length=1)]
    limitations: Text

    @model_validator(mode="after")
    def check_references(self) -> Self:
        for field, values, allowed in (
            (
                "available_tools",
                self.available_tools,
                {"bugatlas_mcp", "playwright_mcp"},
            ),
            ("expected_skills", self.expected_skills, REQUIRED_FILES.keys()),
            ("rubric", self.rubric, DIMENSIONS),
        ):
            if len(values) != len(set(values)) or set(values).difference(allowed):
                raise ValueError(f"{field} must contain distinct, known identifiers")
        return self


class EvaluationSuite(StrictRecord):
    version: Literal["1"]
    rubric: dict[str, ScoreAnchors]
    scenarios: Annotated[list[Scenario], Field(min_length=24)]

    @model_validator(mode="after")
    def check_suite(self) -> Self:
        if self.rubric.keys() != DIMENSIONS:
            raise ValueError("rubric must define all eleven scoring dimensions")
        ids = {case.id for case in self.scenarios}
        if len(ids) != len(self.scenarios):
            raise ValueError("scenario IDs must be unique")
        return self


class ReviewSetup(StrictRecord):
    model_and_version: Text
    client_and_version: Text
    agent_configuration: Text
    fixture_revision: Text
    tool_versions: Text
    budget: Text


class Review(StrictRecord):
    scenario: CaseID
    arm: Arm
    reviewer: Text
    evidence_reference: Text
    dimension_scores: dict[str, Score]
    notes: Text
    critical_failures: list[Failure]

    @model_validator(mode="after")
    def check_failures(self) -> Self:
        if len(self.critical_failures) != len(set(self.critical_failures)):
            raise ValueError("critical failures must be unique")
        return self


class ReviewBatch(StrictRecord):
    setup: ReviewSetup
    reviews: Annotated[list[Review], Field(min_length=1)]


def load_evaluation(path: Path) -> EvaluationSuite:
    return EvaluationSuite.model_validate_json(path.read_bytes())


def evaluation_report(
    suite: EvaluationSuite, reviews: ReviewBatch | None = None
) -> dict[str, object]:
    """Aggregate recorded reviews and retain all pending scenario/arm pairs."""
    cases = {case.id: case for case in suite.scenarios}
    reviewed: dict[tuple[str, Arm], Review] = {}
    for entry in reviews.reviews if reviews else ():
        key = (entry.scenario, entry.arm)
        if entry.scenario not in cases or key in reviewed:
            raise ValueError(f"unknown or duplicate scenario/arm pair: {key}")
        if entry.dimension_scores.keys() != set(cases[entry.scenario].rubric):
            raise ValueError(
                f"{key}: score every applicable dimension and only those dimensions"
            )
        reviewed[key] = entry

    planned = 0
    rows: list[dict[str, object]] = []
    summary: dict[str, dict[str, int]] = {}
    for arm in ARMS:
        counts = {
            "planned": 0,
            "reviewed": 0,
            "not_evaluated": 0,
            "not_applicable": 0,
            "critical_failures": 0,
            "earned_points": 0,
            "possible_points": 0,
        }
        summary[arm] = counts
        for case in sorted(cases.values(), key=lambda record: record.id):
            review = reviewed.get((case.id, arm))
            row: dict[str, object] = {"scenario": case.id, "arm": arm}
            rows.append(row)
            if (
                arm == "skills_and_knowledge"
                and "bugatlas_mcp" not in case.available_tools
            ):
                if review is not None:
                    raise ValueError(
                        f"{case.id}: the knowledge-assisted arm requires BugAtlas MCP"
                    )
                row["status"] = "not_applicable"
                counts["not_applicable"] += 1
                continue
            planned += 1
            counts["planned"] += 1
            if review is None:
                row["status"] = "not_evaluated"
                counts["not_evaluated"] += 1
                continue
            row.update(review.model_dump(mode="json"))
            row["status"] = (
                "critical_failure" if review.critical_failures else "reviewed"
            )
            counts["reviewed"] += 1
            if review.critical_failures:
                counts["critical_failures"] += 1
            else:
                counts["earned_points"] += sum(review.dimension_scores.values())
                counts["possible_points"] += 2 * len(review.dimension_scores)

    status = "not_evaluated"
    if reviewed:
        status = "reviewed" if len(reviewed) == planned else "partially_reviewed"
    return {
        "version": suite.version,
        "scenario_count": len(cases),
        "status": status,
        "setup": reviews.setup.model_dump(mode="json") if reviews else None,
        "arms": summary,
        "results": rows,
    }
