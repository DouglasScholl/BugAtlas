"""Validate versioned benchmark records and their cross-record references.

This module validates preparation artifacts only. It does not execute an agent,
browser, MCP client, or evaluator workflow.
"""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker  # type: ignore[import-untyped]

ROOT = Path(__file__).resolve().parent
SCHEMA_PATH = ROOT / "schemas" / "contracts.v1.schema.json"
SCHEMA: dict[str, Any] = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
SCHEMA_V11_PATH = ROOT / "schemas" / "contracts.v1.1.schema.json"
SCHEMA_V11: dict[str, Any] = json.loads(SCHEMA_V11_PATH.read_text(encoding="utf-8"))
SCHEMA_V12_PATH = ROOT / "schemas" / "contracts.v1.2.schema.json"
SCHEMA_V12: dict[str, Any] = json.loads(SCHEMA_V12_PATH.read_text(encoding="utf-8"))
SCHEMA_V13_PATH = ROOT / "schemas" / "contracts.v1.3.schema.json"
SCHEMA_V13: dict[str, Any] = json.loads(SCHEMA_V13_PATH.read_text(encoding="utf-8"))
RECORD_TYPES = frozenset(SCHEMA["$defs"])


def validate_contract(record_type: str, record: dict[str, Any]) -> None:
    """Validate one record against its named v1 JSON Schema definition."""
    if record_type not in RECORD_TYPES or record_type in {
        "id",
        "text",
        "timestamp",
        "measurement",
        "count_measurement",
        "reference",
        "base",
    }:
        raise ValueError(f"unknown benchmark record type: {record_type}")
    contract_version = record.get("contract_version", "1.0.0")
    selected_schema = {
        "1.1.0": SCHEMA_V11,
        "1.2.0": SCHEMA_V12,
        "1.3.0": SCHEMA_V13,
    }.get(contract_version, SCHEMA)
    validator = Draft202012Validator(
        {**selected_schema, "$ref": f"#/$defs/{record_type}"},
        format_checker=FormatChecker(),
    )
    errors = sorted(validator.iter_errors(record), key=lambda error: list(error.path))
    if errors:
        details = "; ".join(
            f"/{'/'.join(str(part) for part in error.path)}: {error.message}"
            for error in errors
        )
        raise ValueError(f"invalid {record_type}: {details}")


def validate_bundle(
    bundle: dict[str, Any], *, allow_partial_blocks: bool = False
) -> None:
    """Validate records and links for a fictional benchmark bundle.

    Expected keys are named after the contracts' `record_type` values and map
    to arrays, except for `benchmark_definition` and `evaluator_ground_truth`,
    which each contain one object.
    """
    records: dict[str, list[dict[str, Any]]] = {}
    for record_type in RECORD_TYPES - {
        "id",
        "text",
        "timestamp",
        "measurement",
        "count_measurement",
        "reference",
        "base",
    }:
        value = bundle.get(record_type, [])
        if record_type in {"benchmark_definition", "evaluator_ground_truth"}:
            value = [] if value is None else [value]
        if not isinstance(value, list):
            raise TypeError(f"{record_type} must be an array or its singleton object")
        records[record_type] = value
        for record in value:
            validate_contract(record_type, record)

    by_id: dict[str, dict[str, Any]] = {}
    type_by_id: dict[str, str] = {}
    for record_type, values in records.items():
        for record in values:
            record_id = record["record_id"]
            if record_id in by_id:
                raise ValueError(f"duplicate record_id: {record_id}")
            by_id[record_id] = record
            type_by_id[record_id] = record_type

    benchmarks = records["benchmark_definition"]
    truths = records["evaluator_ground_truth"]
    if len(benchmarks) != 1 or len(truths) != 1:
        raise ValueError(
            "bundle requires exactly one benchmark definition and ground truth"
        )
    benchmark_id = benchmarks[0]["record_id"]
    truth = truths[0]
    if truth["benchmark_id"] != benchmark_id:
        raise ValueError("ground truth references a different benchmark")
    if benchmarks[0]["ground_truth_id"] != truth["record_id"]:
        raise ValueError(
            "benchmark freeze reference does not identify its ground truth record"
        )
    known_ids = {item["defect_id"] for item in truth["eligible_defects"]}
    runs = {row["record_id"]: row for row in records["run_manifest"]}
    arms = {row["record_id"]: row for row in records["arm_configuration"]}
    reports = {row["record_id"]: row for row in records["raw_agent_report"]}
    findings = {row["record_id"]: row for row in records["submitted_finding"]}
    decisions = {row["record_id"]: row for row in records["adjudication_decision"]}
    block_runs: dict[str, list[dict[str, Any]]] = defaultdict(list)
    session_ids: set[str] = set()

    def require(reference: str, expected_type: str, where: str) -> dict[str, Any]:
        if type_by_id.get(reference) != expected_type:
            raise ValueError(
                f"{where} references unknown or wrong-type {expected_type}: {reference}"
            )
        return by_id[reference]

    for run_id, run in runs.items():
        block_runs[run["matched_block_id"]].append(run)
        if run["agent_session_id"] in session_ids:
            raise ValueError(f"agent session {run['agent_session_id']} is reused")
        session_ids.add(run["agent_session_id"])
        if run["benchmark_id"] != benchmark_id:
            raise ValueError(f"{run_id} references a different benchmark")
        environment = require(run["environment_id"], "application_environment", run_id)
        arm = require(run["arm_configuration_id"], "arm_configuration", run_id)
        if run["arm"] != arm["arm"]:
            raise ValueError(f"{run_id} arm does not match its arm configuration")
        expected_arm = {
            "A": (False, False),
            "B": (True, False),
            "C": (True, True),
        }[run["arm"]]
        if (
            not arm["playwright_mcp"]
            or arm["bugatlas_agent_skills"] != expected_arm[0]
            or arm["bugatlas_mcp"] != expected_arm[1]
        ):
            raise ValueError(
                f"{run_id} arm configuration violates the declared A/B/C capability boundary"
            )
        if arm["contract_version"] == "1.3.0" and (
            not arm["agent_client"].strip() or not arm["agent_client_version"].strip()
        ):
            raise ValueError(
                f"{run_id} must record the agent client and version for reproducibility"
            )
        if not arm["fresh_isolated_session"]:
            raise ValueError(f"{run_id} does not declare a fresh isolated session")
        if environment["browser_tool_version"] != arm["browser_tool_version"]:
            raise ValueError(
                f"{run_id} browser version differs from environment metadata"
            )
        if run["randomized_order"][run["order_position"] - 1] != run["arm"]:
            raise ValueError(f"{run_id} order position does not match randomized order")
        if (
            run["raw_report_id"] not in reports
            or reports[run["raw_report_id"]]["run_id"] != run_id
        ):
            raise ValueError(f"{run_id} has no matching raw report")
        browser_calls = run["browser_calls"]
        rejected_browser = run["rejected_browser_calls"]
        if (
            browser_calls["status"] == "measured"
            and rejected_browser["status"] == "measured"
            and rejected_browser["value"] > browser_calls["value"]
        ):
            raise ValueError(f"{run_id} rejected browser calls exceed total calls")
        exceeded_browser_call_limit = (
            browser_calls["status"] == "measured" and browser_calls["value"] > 120
        )
        recorded_call_limit_violation = (
            "browser_call_limit_exceeded" in run["invalid_reason_codes"]
        )
        if exceeded_browser_call_limit and run["status"] != "invalid":
            raise ValueError(
                f"{run_id} exceeds the 120 browser-call limit but is not invalid"
            )
        if exceeded_browser_call_limit and not recorded_call_limit_violation:
            raise ValueError(
                f"{run_id} exceeds the 120 browser-call limit without its invalid reason code"
            )
        if recorded_call_limit_violation and not exceeded_browser_call_limit:
            raise ValueError(
                f"{run_id} records a browser-call-limit violation without measured over-budget calls"
            )
        if run["status"] == "invalid" and not run["invalid_reasons"]:
            raise ValueError(f"{run_id} is invalid without an invalid reason")
        if (
            run["status"] == "incomplete"
            and run["incomplete_reason"]["status"] != "measured"
        ):
            raise ValueError(f"{run_id} is incomplete without a recorded reason")
        if (
            run["arm"] in {"A", "B"}
            and run["bugatlas_calls"]["status"] != "not_applicable"
        ):
            raise ValueError(
                f"{run_id} must mark BugAtlas calls not applicable for arm {run['arm']}"
            )
        if (
            run["arm"] in {"A", "B"}
            and run["bugatlas_session"]["status"] != "not_applicable"
        ):
            raise ValueError(
                f"{run_id} must mark BugAtlas session metadata not applicable for arm {run['arm']}"
            )
        if run["arm"] == "C" and (
            run["bugatlas_calls"]["status"] == "not_applicable"
            or run["bugatlas_session"]["status"] == "not_applicable"
        ):
            raise ValueError(
                f"{run_id} has BugAtlas MCP but marks its telemetry not applicable"
            )
        if run["browser_calls"]["status"] == "not_applicable":
            raise ValueError(
                f"{run_id} has Playwright MCP but marks browser calls not applicable"
            )
        if (
            run["token_count"]["status"] == "measured"
            and run["token_measurement_source"]["status"] != "measured"
        ):
            raise ValueError(
                f"{run_id} has token count without a reliable measurement source"
            )

    for block_id, block in block_runs.items():
        block_arm_names = {row["arm"] for row in block}
        if (
            len(block) > 3
            or len(block_arm_names) != len(block)
            or (not allow_partial_blocks and block_arm_names != {"A", "B", "C"})
        ):
            raise ValueError(f"matched block {block_id} must contain one run per arm")
        reference = block[0]
        for row in block[1:]:
            for field in (
                "environment_id",
                "randomized_order",
                "task_revision",
                "task_instruction_reference",
            ):
                if row[field] != reference[field]:
                    raise ValueError(f"matched block {block_id} differs in {field}")
        order_positions = {row["order_position"] for row in block}
        if len(order_positions) != len(block) or (
            len(block) == 3 and order_positions != {1, 2, 3}
        ):
            raise ValueError(
                f"matched block {block_id} has repeated or incomplete order positions"
            )
        block_arms = {row["arm"]: arms[row["arm_configuration_id"]] for row in block}
        arm_records = list(block_arms.values())
        for field in (
            "model",
            "model_version",
            "reasoning_effort",
            "host",
            "browser_tool_version",
        ):
            if len({arm[field] for arm in arm_records}) != 1:
                raise ValueError(f"matched block {block_id} differs in {field}")
        configuration_versions = {arm["contract_version"] for arm in arm_records}
        if len(configuration_versions) > 1:
            raise ValueError(
                f"matched block {block_id} mixes arm-configuration contract revisions"
            )
        if configuration_versions == {"1.3.0"}:
            for field in ("agent_client", "agent_client_version"):
                if len({arm[field] for arm in arm_records}) != 1:
                    raise ValueError(f"matched block {block_id} differs in {field}")
        if (
            "B" in block_arms
            and "C" in block_arms
            and block_arms["B"]["skills_revision"] != block_arms["C"]["skills_revision"]
        ):
            raise ValueError(
                f"matched block {block_id} uses different Agent Skills revisions"
            )

    evaluator_scopes = {
        (
            require(run["environment_id"], "application_environment", run["record_id"])[
                "application_id"
            ],
            require(run["environment_id"], "application_environment", run["record_id"])[
                "application_revision"
            ],
            require(run["environment_id"], "application_environment", run["record_id"])[
                "dataset_revision"
            ],
            run["task_revision"],
            run["task_instruction_reference"],
        )
        for run in runs.values()
    }
    if len(evaluator_scopes) > 1:
        raise ValueError(
            "one frozen ground-truth revision cannot span different application, dataset or task scopes"
        )

    for row in records["investigation_record"]:
        require(row["run_id"], "run_manifest", row["record_id"])
        if not row["executed"] and row["executed_steps"]:
            raise ValueError(f"{row['record_id']} has steps but is not marked executed")
        for reference in row["evidence_ids"]:
            evidence_row = require(reference, "evidence_record", row["record_id"])
            if evidence_row["run_id"] != row["run_id"]:
                raise ValueError(
                    f"{row['record_id']} references evidence from another run"
                )
        for step in row["executed_steps"]:
            for reference in step["evidence_ids"]:
                evidence_row = require(reference, "evidence_record", step["step_id"])
                if evidence_row["run_id"] != row["run_id"]:
                    raise ValueError(
                        f"{step['step_id']} cites evidence from another run"
                    )

    for finding_id, finding in findings.items():
        require(finding["run_id"], "run_manifest", finding_id)
        for reference in finding["evidence_ids"]:
            evidence_row = require(reference, "evidence_record", finding_id)
            if evidence_row["run_id"] != finding["run_id"]:
                raise ValueError(f"{finding_id} references evidence from another run")

    known_per_run: dict[str, set[str]] = defaultdict(set)
    novel_per_run: dict[str, set[str]] = defaultdict(set)
    decisions_by_run: dict[str, list[dict[str, Any]]] = defaultdict(list)
    findings_adjudicated: set[str] = set()
    for decision in decisions.values():
        run_id = decision["run_id"]
        require(run_id, "run_manifest", decision["record_id"])
        finding = require(
            decision["finding_id"], "submitted_finding", decision["record_id"]
        )
        if decision["finding_id"] in findings_adjudicated:
            raise ValueError(
                f"finding {decision['finding_id']} has multiple adjudications"
            )
        findings_adjudicated.add(decision["finding_id"])
        if finding["run_id"] != run_id:
            raise ValueError(
                f"{decision['record_id']} adjudicates a finding from another run"
            )
        for reference in decision["evidence_ids"]:
            evidence_row = require(reference, "evidence_record", decision["record_id"])
            if evidence_row["run_id"] != run_id:
                raise ValueError(
                    f"{decision['record_id']} cites evidence from another run"
                )
        outcome = decision["decision"]
        matched = decision["matched_defect_id"]
        novel = decision["novel_defect_id"]
        duplicate_of = decision["duplicate_of_finding_id"]
        quality = decision["evidence_quality_score"]
        if quality["status"] == "measured" and quality["value"] not in {0, 1, 2}:
            raise ValueError(
                f"{decision['record_id']} evidence quality must be an anchored 0, 1 or 2"
            )
        if outcome == "confirmed_known":
            defect_id = matched["value"]
            if defect_id not in known_ids:
                raise ValueError(
                    f"{decision['record_id']} matches an ineligible known defect"
                )
            if defect_id in known_per_run[run_id]:
                raise ValueError(
                    f"known defect {defect_id} is matched more than once in {run_id}"
                )
            known_per_run[run_id].add(defect_id)
        elif matched["status"] != "not_applicable":
            raise ValueError(
                f"{decision['record_id']} assigns a known match to a non-known decision"
            )
        if outcome == "confirmed_novel":
            if novel["status"] != "measured":
                raise ValueError(
                    f"{decision['record_id']} confirmed novel decision lacks a novel defect ID"
                )
            if novel["value"] in novel_per_run[run_id]:
                raise ValueError(
                    f"novel defect {novel['value']} is counted more than once in {run_id}"
                )
            novel_per_run[run_id].add(novel["value"])
        elif novel["status"] != "not_applicable":
            raise ValueError(
                f"{decision['record_id']} assigns a novel defect ID to a non-novel decision"
            )
        if (
            outcome in {"confirmed_known", "confirmed_novel"}
            and not decision["finding_confirmed"]
        ):
            raise ValueError(
                f"{decision['record_id']} confirmed decision conflicts with finding_confirmed"
            )
        if (
            outcome in {"false_positive", "inconclusive"}
            and decision["finding_confirmed"]
        ):
            raise ValueError(
                f"{decision['record_id']} non-confirmed decision conflicts with finding_confirmed"
            )
        if outcome == "duplicate_finding" and decision["finding_confirmed"]:
            raise ValueError(
                f"{decision['record_id']} duplicate finding cannot add a confirmed finding"
            )
        if outcome == "duplicate_finding":
            if duplicate_of["status"] != "measured":
                raise ValueError(
                    f"{decision['record_id']} duplicate lacks duplicate_of_finding_id"
                )
            root = require(
                duplicate_of["value"], "submitted_finding", decision["record_id"]
            )
            if root["run_id"] != run_id or root["record_id"] == finding["record_id"]:
                raise ValueError(
                    f"{decision['record_id']} has an invalid duplicate target"
                )
            root_decision = next(
                (
                    row
                    for row in decisions.values()
                    if row["finding_id"] == root["record_id"]
                ),
                None,
            )
            if (
                root_decision is None
                or root_decision["decision"] == "duplicate_finding"
            ):
                raise ValueError(
                    f"{decision['record_id']} duplicate target is not a primary finding"
                )
        elif duplicate_of["status"] != "not_applicable":
            raise ValueError(
                f"{decision['record_id']} has duplicate target without duplicate decision"
            )
        decisions_by_run[run_id].append(decision)

    variations_by_run: dict[str, set[str]] = defaultdict(set)
    relationships_by_run: dict[str, set[str]] = defaultdict(set)
    investigation_depth_by_run: dict[str, list[int]] = defaultdict(list)
    for investigation in records["investigation_record"]:
        if investigation["executed"]:
            variations_by_run[investigation["run_id"]].add(
                investigation["actual_variation_signature"]
            )
            relationships_by_run[investigation["run_id"]].update(
                investigation["relationship_ids"]
            )
            investigation_depth_by_run[investigation["run_id"]].append(
                len(investigation["executed_steps"])
            )

    result_ids_by_run: set[str] = set()
    for result in records["validated_run_result"]:
        run_id = result["run_id"]
        run = require(run_id, "run_manifest", result["record_id"])
        if run_id in result_ids_by_run:
            raise ValueError(f"multiple validated results for run {run_id}")
        result_ids_by_run.add(run_id)
        if run["arm"] != result["arm"]:
            raise ValueError(f"{result['record_id']} arm does not match run")
        expected_status = {
            "completed": "valid",
            "incomplete": "incomplete",
            "invalid": "invalid",
            "failed": "failed",
        }[run["status"]]
        if result["run_status"] != expected_status:
            raise ValueError(f"{result['record_id']} run status differs from manifest")
        submitted_finding_ids = {
            finding_id
            for finding_id, finding in findings.items()
            if finding["run_id"] == run_id
        }
        adjudicated_finding_ids = {
            decision["finding_id"] for decision in decisions_by_run[run_id]
        }
        if submitted_finding_ids != adjudicated_finding_ids:
            raise ValueError(
                f"{result['record_id']} does not have exactly one adjudication for every submitted finding"
            )
        for reference in result["adjudication_record_ids"]:
            decision = require(reference, "adjudication_decision", result["record_id"])
            if decision["run_id"] != run_id:
                raise ValueError(
                    f"{result['record_id']} references adjudication from another run"
                )
        result_matches = set(result["matched_known_defect_ids"])
        if result_matches != known_per_run[run_id]:
            raise ValueError(
                f"{result['record_id']} known matches do not agree with adjudications"
            )
        if result["novel_confirmed_count"] != len(novel_per_run[run_id]):
            raise ValueError(
                f"{result['record_id']} novel defect count disagrees with adjudications"
            )
        if set(result["confirmed_novel_defect_ids"]) != novel_per_run[run_id]:
            raise ValueError(
                f"{result['record_id']} novel defect IDs disagree with adjudications"
            )
        result_confirmed = set(result["confirmed_finding_ids"])
        adjudicated_confirmed = {
            row["finding_id"]
            for row in decisions_by_run[run_id]
            if row["decision"] in {"confirmed_known", "confirmed_novel"}
        }
        if result_confirmed != adjudicated_confirmed:
            raise ValueError(
                f"{result['record_id']} confirmed findings do not agree with adjudications"
            )
        counts = Counter(row["decision"] for row in decisions_by_run[run_id])
        expected = {
            "false_positive_count": counts["false_positive"],
            "inconclusive_count": counts["inconclusive"],
            "novel_confirmed_count": len(novel_per_run[run_id]),
            "duplicate_finding_count": counts["duplicate_finding"],
        }
        for field, value in expected.items():
            if result[field] != value:
                raise ValueError(
                    f"{result['record_id']} {field} disagrees with adjudications"
                )
        if result["unique_confirmed_defect_count"] != (
            len(result_matches) + len(novel_per_run[run_id])
        ):
            raise ValueError(
                f"{result['record_id']} unique confirmed defect count disagrees with adjudications"
            )
        if result["actual_variation_diversity"] != len(variations_by_run[run_id]):
            raise ValueError(
                f"{result['record_id']} variation diversity disagrees with executed investigations"
            )
        depth = result["investigation_depth"]
        if investigation_depth_by_run[run_id]:
            if depth["status"] != "measured" or depth["value"] != median(
                investigation_depth_by_run[run_id]
            ):
                raise ValueError(
                    f"{result['record_id']} investigation depth disagrees with executed steps"
                )
        elif depth["status"] != "not_applicable":
            raise ValueError(
                f"{result['record_id']} has investigation depth without executed investigations"
            )
        relationship_metric = result["functional_relationship_exploration"]
        if relationship_metric["status"] != "measured" or relationship_metric[
            "value"
        ] != len(relationships_by_run[run_id]):
            raise ValueError(
                f"{result['record_id']} relationship count disagrees with executed investigations"
            )
        quality_scores = [
            row["evidence_quality_score"]["value"]
            for row in decisions_by_run[run_id]
            if row["evidence_quality_score"]["status"] == "measured"
        ]
        if result["evidence_quality_scored_count"] != len(quality_scores):
            raise ValueError(
                f"{result['record_id']} scored evidence count disagrees with adjudications"
            )
        evidence_quality = result["evidence_quality"]
        if quality_scores:
            if evidence_quality["status"] != "measured" or evidence_quality[
                "value"
            ] != mean(quality_scores):
                raise ValueError(
                    f"{result['record_id']} evidence quality disagrees with reviewer scores"
                )
        elif decisions_by_run[run_id] and evidence_quality["status"] != "unavailable":
            raise ValueError(
                f"{result['record_id']} evidence quality must be unavailable when no scores were captured"
            )
        elif (
            not decisions_by_run[run_id]
            and evidence_quality["status"] != "not_applicable"
        ):
            raise ValueError(
                f"{result['record_id']} evidence quality is not applicable without findings"
            )
        if set(result["adjudication_record_ids"]) != {
            decision["record_id"] for decision in decisions_by_run[run_id]
        }:
            raise ValueError(
                f"{result['record_id']} omits or adds adjudication records"
            )
        for result_field, run_field in (
            ("browser_calls", "browser_calls"),
            ("bugatlas_calls", "bugatlas_calls"),
            ("rejected_browser_calls", "rejected_browser_calls"),
            ("rejected_bugatlas_calls", "rejected_bugatlas_calls"),
            ("execution_seconds", "execution_seconds"),
            ("token_count", "token_count"),
        ):
            result_value = result[result_field]
            manifest_value = run[run_field]
            if (
                result_value["status"] != manifest_value["status"]
                or result_value["value"] != manifest_value["value"]
            ):
                raise ValueError(
                    f"{result['record_id']} {result_field} differs from run manifest"
                )
        browser_calls = result["browser_calls"]
        defect_rate = result["defects_per_100_browser_calls"]
        if (
            browser_calls["status"] == "measured"
            and browser_calls["value"] == 0
            and defect_rate["status"] == "measured"
        ):
            raise ValueError(
                f"{result['record_id']} cannot have a numeric defect rate with zero calls"
            )
        if (
            browser_calls["status"] == "measured"
            and browser_calls["value"] == 0
            and defect_rate["status"] == "unavailable"
        ):
            raise ValueError(
                f"{result['record_id']} zero-call defect rate must be not_applicable"
            )
        if (
            browser_calls["status"] != "measured"
            and defect_rate["status"] != "unavailable"
        ):
            raise ValueError(
                f"{result['record_id']} defect rate requires measured browser-call telemetry"
            )
        if (
            browser_calls["status"] == "measured"
            and browser_calls["value"] > 0
            and defect_rate["status"] == "not_applicable"
        ):
            raise ValueError(
                f"{result['record_id']} defect rate is not applicable despite a nonzero denominator"
            )
        if browser_calls["status"] == "measured" and browser_calls["value"] > 0:
            expected_rate = (
                100 * result["unique_confirmed_defect_count"] / browser_calls["value"]
            )
            if defect_rate["status"] == "measured" and not math.isclose(
                defect_rate["value"], expected_rate, rel_tol=1e-9, abs_tol=1e-9
            ):
                raise ValueError(
                    f"{result['record_id']} defect rate does not match its numerator and denominator"
                )
        known_recall = result["known_defect_recall"]
        if known_ids:
            expected_recall = len(known_per_run[run_id]) / len(known_ids)
            if known_recall["status"] != "measured" or not math.isclose(
                known_recall["value"], expected_recall, rel_tol=1e-9, abs_tol=1e-9
            ):
                raise ValueError(
                    f"{result['record_id']} known-defect recall disagrees with frozen eligibility"
                )
        elif known_recall["status"] != "not_applicable":
            raise ValueError(
                f"{result['record_id']} recall is not applicable without eligible known defects"
            )
        conclusive = (
            result["unique_confirmed_defect_count"] + result["false_positive_count"]
        )
        precision = result["precision_conclusive"]
        if conclusive:
            expected_precision = result["unique_confirmed_defect_count"] / conclusive
            if precision["status"] != "measured" or not math.isclose(
                precision["value"], expected_precision, rel_tol=1e-9, abs_tol=1e-9
            ):
                raise ValueError(
                    f"{result['record_id']} precision disagrees with conclusive findings"
                )
        elif precision["status"] != "not_applicable":
            raise ValueError(
                f"{result['record_id']} precision is not applicable with no conclusive findings"
            )

    for summary in records["aggregate_summary"]:
        arm_ids = [row["arm"] for row in summary["arm_summaries"]]
        if set(arm_ids) != {"A", "B", "C"} or len(arm_ids) != 3:
            raise ValueError("aggregate summary must include each arm exactly once")
        summarized_results: set[str] = set()
        for arm_summary in summary["arm_summaries"]:
            listed_results: list[dict[str, Any]] = []
            for reference in arm_summary["individual_result_ids"]:
                result = require(
                    reference, "validated_run_result", summary["record_id"]
                )
                if result["arm"] != arm_summary["arm"]:
                    raise ValueError(
                        f"{summary['record_id']} lists a result under the wrong arm"
                    )
                if reference in summarized_results:
                    raise ValueError(
                        f"{summary['record_id']} repeats an individual result reference"
                    )
                summarized_results.add(reference)
                listed_results.append(result)
            counts = Counter(result["run_status"] for result in listed_results)
            expected_counts = {
                "valid_runs": counts["valid"],
                "incomplete_runs": counts["incomplete"],
                "invalid_runs": counts["invalid"],
                "failed_runs": counts["failed"],
            }
            if any(
                arm_summary[field] != count for field, count in expected_counts.items()
            ):
                raise ValueError(
                    f"{summary['record_id']} run status counts disagree with individual results"
                )
            if (
                arm_summary["valid_runs"]
                + arm_summary["incomplete_runs"]
                + arm_summary["invalid_runs"]
                + arm_summary["failed_runs"]
                > arm_summary["planned_runs"]
            ):
                raise ValueError("aggregate run counts exceed planned executions")
        if summarized_results != {
            result["record_id"] for result in records["validated_run_result"]
        }:
            raise ValueError(
                f"{summary['record_id']} omits or adds validated run results"
            )
