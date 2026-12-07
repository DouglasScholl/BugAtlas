import copy
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from benchmark.schedule import ARMS, SCHEDULE_ALGORITHM, generate_schedule

FIXTURE = (
    Path(__file__).resolve().parents[2]
    / "benchmark"
    / "fixtures"
    / "fictional_bundle.json"
)
VALIDATOR_PATH = FIXTURE.parents[1] / "validate.py"
SPEC = importlib.util.spec_from_file_location("benchmark_validate", VALIDATOR_PATH)
assert SPEC is not None and SPEC.loader is not None
VALIDATOR = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = VALIDATOR
SPEC.loader.exec_module(VALIDATOR)
SCHEMA = VALIDATOR.SCHEMA
validate_bundle = VALIDATOR.validate_bundle
validate_contract = VALIDATOR.validate_contract


@pytest.fixture
def bundle() -> dict[str, Any]:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_all_contract_schemas_and_fictional_three_arm_bundle(
    bundle: dict[str, Any],
) -> None:
    Draft202012Validator.check_schema(SCHEMA)
    Draft202012Validator.check_schema(VALIDATOR.SCHEMA_V13)
    for record_type in SCHEMA["$defs"]:
        if record_type not in {
            "id",
            "text",
            "timestamp",
            "measurement",
            "count_measurement",
            "reference",
            "base",
        }:
            Draft202012Validator.check_schema(
                {**SCHEMA, "$ref": f"#/$defs/{record_type}"}
            )
    validate_bundle(bundle)
    assert {row["contract_version"] for row in bundle["arm_configuration"]} == {"1.3.0"}
    assert {item["arm"] for item in bundle["arm_configuration"]} == {"A", "B", "C"}
    arm_summaries = {
        row["arm"]: row for row in bundle["aggregate_summary"][0]["arm_summaries"]
    }
    assert arm_summaries["A"]["matched_differences"] == {
        "B_minus_A": [1],
        "C_minus_A": [1],
    }
    assert arm_summaries["B"]["matched_differences"] == {
        "B_minus_A": [1],
        "C_minus_B": [0],
    }
    assert arm_summaries["C"]["matched_differences"] == {
        "C_minus_A": [1],
        "C_minus_B": [0],
    }


def test_schedule_is_stable_and_validates_blocks() -> None:
    first = generate_schedule(["block-02", "block-01"], "fictional-seed")
    second = generate_schedule(["block-01", "block-02"], "fictional-seed")

    assert first == second
    assert first["algorithm"] == SCHEDULE_ALGORITHM
    assert [row["block_id"] for row in first["orders"]] == [
        "block-01",
        "block-02",
    ]
    assert all(
        sorted(row["randomized_order"]) == sorted(ARMS) for row in first["orders"]
    )


@pytest.mark.parametrize(
    ("blocks", "seed", "message"),
    [
        ([], "seed", "at least one"),
        ([" "], "seed", "must not be empty"),
        (["x", "x"], "seed", "unique"),
        (["x"], "", "seed"),
    ],
)
def test_schedule_rejects_invalid_inputs(
    blocks: list[str], seed: str, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        generate_schedule(blocks, seed)


def test_missing_telemetry_is_not_zero_and_arms_without_mcp_are_representable(
    bundle: dict[str, Any],
) -> None:
    run_b = next(row for row in bundle["run_manifest"] if row["arm"] == "B")
    assert run_b["token_count"] == {
        "status": "unavailable",
        "value": None,
        "reason": "Fictional host supplied no reliable token count.",
    }
    assert run_b["bugatlas_calls"]["status"] == "not_applicable"
    assert run_b["bugatlas_session"]["status"] == "not_applicable"
    validate_bundle(bundle)


@pytest.mark.parametrize(
    ("arm", "field", "value"),
    [
        ("A", "bugatlas_agent_skills", True),
        ("B", "bugatlas_mcp", True),
        ("C", "bugatlas_agent_skills", False),
        ("B", "playwright_mcp", False),
    ],
)
def test_declared_arm_capability_boundaries_are_enforced(
    bundle: dict[str, Any], arm: str, field: str, value: bool
) -> None:
    configuration = next(
        row for row in bundle["arm_configuration"] if row["arm"] == arm
    )
    configuration[field] = value
    with pytest.raises(ValueError, match="invalid arm_configuration"):
        validate_bundle(bundle)


def test_arm_records_require_agent_client_version_for_reproducibility(
    bundle: dict[str, Any],
) -> None:
    bundle["arm_configuration"][0]["agent_client_version"] = "  "
    with pytest.raises(ValueError, match="agent client and version"):
        validate_bundle(bundle)


def test_missing_browser_trace_is_retained_as_invalid_unavailable_run(
    bundle: dict[str, Any],
) -> None:
    run_a = next(row for row in bundle["run_manifest"] if row["arm"] == "A")
    result_a = next(row for row in bundle["validated_run_result"] if row["arm"] == "A")
    run_a["status"] = "invalid"
    run_a["invalid_reasons"] = [
        "Browser trace missing; call ceiling cannot be audited."
    ]
    missing = {
        "status": "unavailable",
        "value": None,
        "reason": "Fictional host trace was not retained.",
    }
    run_a["browser_calls"] = missing
    run_a["rejected_browser_calls"] = missing
    result_a["run_status"] = "invalid"
    result_a["browser_calls"] = missing
    result_a["rejected_browser_calls"] = missing
    result_a["defects_per_100_browser_calls"] = missing
    summary_a = next(
        row
        for row in bundle["aggregate_summary"][0]["arm_summaries"]
        if row["arm"] == "A"
    )
    summary_a["valid_runs"] = 0
    summary_a["invalid_runs"] = 1
    validate_bundle(bundle)


def test_over_budget_run_is_retained_when_marked_invalid(
    bundle: dict[str, Any],
) -> None:
    run_a = next(row for row in bundle["run_manifest"] if row["arm"] == "A")
    result_a = next(row for row in bundle["validated_run_result"] if row["arm"] == "A")
    run_a["status"] = "invalid"
    run_a["invalid_reasons"] = ["Browser trace shows more than 120 calls."]
    run_a["invalid_reason_codes"] = ["browser_call_limit_exceeded"]
    run_a["browser_calls"]["value"] = 121
    run_a["rejected_browser_calls"]["value"] = 0
    result_a["run_status"] = "invalid"
    result_a["browser_calls"]["value"] = 121
    result_a["rejected_browser_calls"]["value"] = 0
    summary_a = next(
        row
        for row in bundle["aggregate_summary"][0]["arm_summaries"]
        if row["arm"] == "A"
    )
    summary_a["valid_runs"] = 0
    summary_a["invalid_runs"] = 1
    validate_bundle(bundle)


def test_over_budget_run_requires_invalid_status_and_reason_code(
    bundle: dict[str, Any],
) -> None:
    run_a = next(row for row in bundle["run_manifest"] if row["arm"] == "A")
    run_a["browser_calls"]["value"] = 121
    with pytest.raises(ValueError, match="exceeds the 120 browser-call limit"):
        validate_bundle(bundle)

    run_a["status"] = "invalid"
    run_a["invalid_reasons"] = ["Browser trace shows more than 120 calls."]
    with pytest.raises(ValueError, match="without its invalid reason code"):
        validate_bundle(bundle)


def test_validated_run_requires_adjudication_for_every_submitted_finding(
    bundle: dict[str, Any],
) -> None:
    extra_finding = copy.deepcopy(bundle["submitted_finding"][0])
    extra_finding["record_id"] = "finding-A-unreviewed"
    extra_finding["title"] = "An additional fictional claim without a decision"
    bundle["submitted_finding"].append(extra_finding)
    with pytest.raises(
        ValueError, match="exactly one adjudication for every submitted finding"
    ):
        validate_bundle(bundle)


def test_zero_defect_run_is_a_valid_measured_zero(bundle: dict[str, Any]) -> None:
    result_a = next(row for row in bundle["validated_run_result"] if row["arm"] == "A")
    assert result_a["confirmed_finding_ids"] == []
    assert result_a["matched_known_defect_ids"] == []
    assert result_a["known_defect_recall"]["value"] == 0
    assert result_a["defects_per_100_browser_calls"]["value"] == 0
    validate_bundle(bundle)


def test_zero_eligible_defects_make_recall_not_applicable(
    bundle: dict[str, Any],
) -> None:
    bundle["evaluator_ground_truth"]["eligible_defects"] = []
    bundle["adjudication_decision"] = [
        row for row in bundle["adjudication_decision"] if row["run_id"] != "run-C-01"
    ]
    bundle["submitted_finding"] = [
        row for row in bundle["submitted_finding"] if row["run_id"] != "run-C-01"
    ]
    result_c = next(row for row in bundle["validated_run_result"] if row["arm"] == "C")
    result_c.update(
        {
            "confirmed_finding_ids": [],
            "matched_known_defect_ids": [],
            "unique_confirmed_defect_count": 0,
            "false_positive_count": 0,
            "inconclusive_count": 0,
            "novel_confirmed_count": 0,
            "duplicate_finding_count": 0,
            "known_defect_recall": {
                "status": "not_applicable",
                "value": None,
                "reason": "No eligible known defects in this fictional zero-defect case.",
            },
            "precision_conclusive": {
                "status": "not_applicable",
                "value": None,
                "reason": "No conclusive findings.",
            },
            "defects_per_100_browser_calls": {
                "status": "measured",
                "value": 0,
                "source": "0 unique confirmed defects / 8 browser calls",
            },
            "evidence_quality": {
                "status": "not_applicable",
                "value": None,
                "reason": "No findings were submitted for review.",
            },
            "evidence_quality_scored_count": 0,
            "adjudication_record_ids": [],
        }
    )
    for result in bundle["validated_run_result"]:
        result["known_defect_recall"] = {
            "status": "not_applicable",
            "value": None,
            "reason": "No eligible known defects in this fictional zero-defect case.",
        }
    validate_bundle(bundle)


def test_duplicate_symptom_counts_once_and_duplicate_is_preserved(
    bundle: dict[str, Any],
) -> None:
    result_c = next(row for row in bundle["validated_run_result"] if row["arm"] == "C")
    assert result_c["matched_known_defect_ids"] == ["D-quantity-rounding"]
    assert result_c["duplicate_finding_count"] == 1
    assert len(result_c["confirmed_finding_ids"]) == 1
    validate_bundle(bundle)


def test_confirmed_novel_finding_has_no_known_match(bundle: dict[str, Any]) -> None:
    decision = next(
        row
        for row in bundle["adjudication_decision"]
        if row["decision"] == "confirmed_novel"
    )
    result = next(row for row in bundle["validated_run_result"] if row["arm"] == "B")
    assert decision["matched_defect_id"]["status"] == "not_applicable"
    assert decision["novel_defect_id"]["status"] == "measured"
    assert result["unique_confirmed_defect_count"] == 1
    assert result["confirmed_novel_defect_ids"] == ["NOVEL:status-transition-save"]
    assert result["novel_confirmed_count"] == 1
    validate_bundle(bundle)


def test_incomplete_run_with_reason_and_partial_results_is_valid(
    bundle: dict[str, Any],
) -> None:
    run_b = next(row for row in bundle["run_manifest"] if row["arm"] == "B")
    run_b["status"] = "incomplete"
    run_b["incomplete_reason"] = {
        "status": "measured",
        "value": "agent stopped at the declared cap",
        "source": "fictional operator record",
    }
    result_b = next(row for row in bundle["validated_run_result"] if row["arm"] == "B")
    result_b["run_status"] = "incomplete"
    summary_b = next(
        row
        for row in bundle["aggregate_summary"][0]["arm_summaries"]
        if row["arm"] == "B"
    )
    summary_b["valid_runs"] = 0
    summary_b["incomplete_runs"] = 1
    validate_bundle(bundle)


def test_rejects_invalid_cross_record_references(bundle: dict[str, Any]) -> None:
    bundle["submitted_finding"][0]["evidence_ids"] = ["missing-evidence"]
    with pytest.raises(ValueError, match="unknown or wrong-type evidence_record"):
        validate_bundle(bundle)


def test_rejects_multiple_matches_for_one_known_defect_in_one_run(
    bundle: dict[str, Any],
) -> None:
    duplicate = bundle["adjudication_decision"][2]
    duplicate["decision"] = "confirmed_known"
    duplicate["finding_confirmed"] = True
    duplicate["matched_defect_id"] = {
        "status": "measured",
        "value": "D-quantity-rounding",
        "source": "fictional frozen ground truth",
    }
    duplicate["duplicate_of_finding_id"] = {
        "status": "not_applicable",
        "value": None,
        "reason": "No longer marked as a duplicate.",
    }
    with pytest.raises(ValueError, match="matched more than once"):
        validate_bundle(bundle)


def test_rejects_inconsistent_adjudication_counts(bundle: dict[str, Any]) -> None:
    result_c = next(row for row in bundle["validated_run_result"] if row["arm"] == "C")
    result_c["duplicate_finding_count"] = 0
    with pytest.raises(ValueError, match="duplicate_finding_count disagrees"):
        validate_bundle(bundle)


def test_rejects_zero_denominator_numeric_defect_rate(bundle: dict[str, Any]) -> None:
    result_a = next(row for row in bundle["validated_run_result"] if row["arm"] == "A")
    run_a = next(row for row in bundle["run_manifest"] if row["arm"] == "A")
    run_a["browser_calls"]["value"] = 0
    run_a["rejected_browser_calls"]["value"] = 0
    result_a["browser_calls"]["value"] = 0
    result_a["rejected_browser_calls"]["value"] = 0
    with pytest.raises(ValueError, match="cannot have a numeric defect rate"):
        validate_bundle(bundle)


def test_strict_schema_rejects_unexpected_fields() -> None:
    definition = {
        "record_type": "application_environment",
        "contract_version": "1.0.0",
        "record_id": "env-x",
        "unexpected": "field",
    }
    with pytest.raises(ValueError, match="Unevaluated properties are not allowed"):
        validate_contract("application_environment", definition)


def test_bundle_validator_does_not_mutate_input(bundle: dict[str, Any]) -> None:
    before = copy.deepcopy(bundle)
    validate_bundle(bundle)
    assert bundle == before
