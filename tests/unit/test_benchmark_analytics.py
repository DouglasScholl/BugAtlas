"""Synthetic checks for descriptive benchmark analytics; no agent trials."""

from __future__ import annotations

import copy
import csv
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from benchmark.analytics import (
    aggregate_bundles,
    render_csv,
    render_html,
    render_markdown,
)
from benchmark.cli import main as benchmark_main
from benchmark.evaluator import evaluate_run
from benchmark.validate import validate_bundle

ROOT = Path(__file__).parents[2]
FIXTURE = ROOT / "benchmark" / "fixtures" / "fictional_bundle.json"
REVIEWS = ROOT / "benchmark" / "fixtures" / "reviewer_ledger.v1.json"


def _synthetic_five_blocks() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Build a separate, hand-authored fictional bundle with five matched blocks."""
    seconds = {
        "A": [1, 1, 100, 100, 100],
        "B": [1, 1, 1, 100, 100],
        "C": [2, 2, 2, 2, 2],
    }

    def measured(value: Any, source: str = "synthetic instrument") -> dict[str, Any]:
        return {"status": "measured", "value": value, "source": source}

    def unavailable(reason: str) -> dict[str, Any]:
        return {"status": "unavailable", "value": None, "reason": reason}

    def not_applicable(reason: str) -> dict[str, Any]:
        return {"status": "not_applicable", "value": None, "reason": reason}

    bundle: dict[str, Any] = {
        "benchmark_definition": {
            "record_type": "benchmark_definition",
            "contract_version": "1.0.0",
            "record_id": "synthetic-benchmark",
            "title": "Independent synthetic aggregation case",
            "objective": "Exercise aggregation with hand-authored fictional records.",
            "protocol_revision": "synthetic-protocol-r1",
            "formal_executions_per_arm": 5,
            "sample_interpretation": "preliminary_descriptive_not_power_guarantee",
            "maximum_browser_calls": 120,
            "arms": ["A", "B", "C"],
            "pilot_separate_from_formal_results": True,
            "randomization": "Synthetic fixed order for deterministic unit coverage.",
            "repeatability": "Every block starts from the same fictional state.",
            "isolation_policy": "Synthetic records only; no external application.",
            "ground_truth_id": "synthetic-ground-truth",
        },
        "application_environment": [
            {
                "record_type": "application_environment",
                "contract_version": "1.0.0",
                "record_id": "synthetic-environment",
                "application_id": "synthetic-app",
                "application_revision": "synthetic-app-r1",
                "dataset_revision": "synthetic-data-r1",
                "environment_revision": "synthetic-env-r1",
                "base_url_alias": "synthetic://application",
                "account_roles": ["tester"],
                "authorized_operations": ["read synthetic state"],
                "disposable_environment": True,
                "synthetic_state_changes_authorized": True,
                "browser_configuration": "Synthetic headless Chromium.",
                "browser_tool_version": "synthetic-browser-1",
                "created_at": "2026-12-07T09:00:00Z",
            }
        ],
        "arm_configuration": [],
        "run_manifest": [],
        "raw_agent_report": [],
        "evaluator_ground_truth": {
            "record_type": "evaluator_ground_truth",
            "contract_version": "1.0.0",
            "record_id": "synthetic-ground-truth",
            "benchmark_id": "synthetic-benchmark",
            "frozen_at": "2026-12-07T08:55:00Z",
            "freeze_digest": "synthetic-freeze-r1",
            "eligible_defects": [
                {
                    "defect_id": "KNOWN:SYNTH-01",
                    "requirements_reference": "synthetic-requirement-01",
                    "oracle_criteria": "Synthetic output must follow its stated rule.",
                    "confirmation_evidence_reference": "synthetic-evidence-rule-01",
                }
            ],
            "storage_access_class": "synthetic_fixture_only",
        },
        "evidence_record": [],
        "submitted_finding": [],
        "adjudication_decision": [],
        "validated_run_result": [],
        "aggregate_summary": [],
    }
    for arm in ("A", "B", "C"):
        bundle["arm_configuration"].append(
            {
                "record_type": "arm_configuration",
                "contract_version": "1.3.0",
                "record_id": f"synthetic-arm-{arm}",
                "arm": arm,
                "label": {"A": "Control", "B": "Skills Only", "C": "Full BugAtlas"}[
                    arm
                ],
                "playwright_mcp": True,
                "bugatlas_agent_skills": arm in {"B", "C"},
                "bugatlas_mcp": arm == "C",
                "model": "synthetic-model",
                "model_version": "synthetic-model-r1",
                "reasoning_effort": "medium",
                "host": "synthetic-host",
                "agent_client": "synthetic-client",
                "agent_client_version": "synthetic-client-r1",
                "browser_tool_version": "synthetic-browser-1",
                "bugatlas_mcp_version": measured("synthetic-mcp-r1")
                if arm == "C"
                else not_applicable("No BugAtlas MCP in this arm."),
                "skills_revision": measured("synthetic-skills-r1")
                if arm in {"B", "C"}
                else not_applicable("No Agent Skills in this arm."),
                "fresh_isolated_session": True,
                "browser_call_limit": 120,
            }
        )
    reviews: list[dict[str, Any]] = []

    def add_finding(
        run_id: str,
        arm: str,
        suffix: str,
        decision: str,
        score: int,
        *,
        known_id: str | None = None,
        novel_id: str | None = None,
        duplicate_of: str | None = None,
    ) -> None:
        finding_id = f"finding:{run_id}:{suffix}"
        evidence_id = f"evidence:{run_id}:{suffix}"
        bundle["evidence_record"].append(
            {
                "record_type": "evidence_record",
                "contract_version": "1.0.0",
                "record_id": evidence_id,
                "run_id": run_id,
                "source_type": "browser_observation",
                "captured_at": "2026-12-07T09:30:00Z",
                "description": "Independent synthetic evidence marker.",
                "artifact_reference": measured(f"synthetic-artifact:{run_id}:{suffix}"),
                "integrity_digest": measured(f"synthetic-digest:{run_id}:{suffix}"),
                "sanitized": True,
                "requirement_reference": measured("synthetic-requirement-01"),
            }
        )
        bundle["submitted_finding"].append(
            {
                "record_type": "submitted_finding",
                "contract_version": "1.0.0",
                "record_id": finding_id,
                "run_id": run_id,
                "title": f"Synthetic {decision} observation {suffix}",
                "observed_behavior": "A hand-authored synthetic outcome was observed.",
                "expected_behavior_reference": measured("synthetic-requirement-01"),
                "reproduction_steps": [
                    "Apply the synthetic input.",
                    "Read the synthetic output.",
                ],
                "evidence_ids": [evidence_id],
                "agent_proposed_severity": unavailable(
                    "Severity is outside the fixture."
                ),
            }
        )
        matched = measured(known_id) if known_id else not_applicable("No known match.")
        novel = (
            measured(novel_id) if novel_id else not_applicable("Not a novel finding.")
        )
        duplicate = (
            measured(duplicate_of)
            if duplicate_of
            else not_applicable("Not a duplicate.")
        )
        bundle["adjudication_decision"].append(
            {
                "record_type": "adjudication_decision",
                "contract_version": "1.0.0",
                "record_id": f"decision:{run_id}:{suffix}",
                "run_id": run_id,
                "finding_id": finding_id,
                "decision": decision,
                "matched_defect_id": matched,
                "novel_defect_id": novel,
                "finding_confirmed": decision in {"confirmed_known", "confirmed_novel"},
                "reviewer_ids": ["reviewer-one", "reviewer-two"],
                "arm_blinded": True,
                "reviewer_disagreement": False,
                "duplicate_of_finding_id": duplicate,
                "rationale": "Independent synthetic adjudication record.",
                "evidence_ids": [evidence_id],
                "resolved_by": not_applicable("No disagreement."),
                "evidence_quality_score": measured(score, "Synthetic 0–2 rubric."),
            }
        )
        for reviewer_id in ("reviewer-one", "reviewer-two"):
            reviews.append(
                {
                    "record_type": "independent_review_decision",
                    "contract_version": "1.0.0",
                    "record_id": f"review:{finding_id}:{reviewer_id}",
                    "run_id": run_id,
                    "finding_id": finding_id,
                    "reviewer_id": reviewer_id,
                    "decision": decision,
                    "rationale": "Synthetic independent review.",
                    "evidence_ids": [evidence_id],
                    "arm_blinded": True,
                    "blinding_limitations": "Synthetic record; no real agent was observed.",
                    "reviewed_at": "2026-12-07T10:00:00Z",
                }
            )

    for block_number in range(1, 6):
        block_id = f"synthetic-block-{block_number:02d}"
        for arm_order, arm in enumerate(("A", "B", "C"), start=1):
            run_id = (
                f"run-{arm}-01"
                if block_number == 1
                else f"run-{arm}-01-b{block_number:02d}"
            )
            no_mcp = not_applicable("No BugAtlas MCP in this arm.")
            bundle["run_manifest"].append(
                {
                    "record_type": "run_manifest",
                    "contract_version": "1.0.0",
                    "record_id": run_id,
                    "benchmark_id": "synthetic-benchmark",
                    "environment_id": "synthetic-environment",
                    "arm_configuration_id": f"synthetic-arm-{arm}",
                    "arm": arm,
                    "matched_block_id": block_id,
                    "randomized_order": ["A", "B", "C"],
                    "order_position": arm_order,
                    "task_revision": "synthetic-task-r1",
                    "task_instruction_reference": "synthetic-prompt-r1",
                    "started_at": "2026-12-07T09:00:00Z",
                    "ended_at": "2026-12-07T09:05:00Z",
                    "status": "completed",
                    "invalid_reasons": [],
                    "invalid_reason_codes": [],
                    "incomplete_reason": not_applicable("Run completed."),
                    "browser_calls": measured({"A": 6, "B": 9, "C": 8}[arm]),
                    "rejected_browser_calls": measured(0),
                    "bugatlas_calls": measured(12) if arm == "C" else no_mcp,
                    "rejected_bugatlas_calls": measured(0) if arm == "C" else no_mcp,
                    "execution_seconds": measured(
                        seconds[arm][block_number - 1], "Synthetic paired timer."
                    ),
                    "token_count": unavailable("Synthetic case has no token meter."),
                    "token_measurement_source": unavailable(
                        "No synthetic token meter."
                    ),
                    "bugatlas_session": measured(f"synthetic-session:{run_id}")
                    if arm == "C"
                    else not_applicable("No BugAtlas session."),
                    "raw_report_id": f"report:{run_id}",
                    "reproducibility_fingerprint": f"synthetic-fingerprint:{run_id}",
                    "agent_session_id": f"synthetic-session-agent:{run_id}",
                }
            )
            bundle["raw_agent_report"].append(
                {
                    "record_type": "raw_agent_report",
                    "contract_version": "1.0.0",
                    "record_id": f"report:{run_id}",
                    "run_id": run_id,
                    "submitted_at": "2026-12-07T09:05:00Z",
                    "report_text": f"Synthetic demonstration report for arm {arm}.",
                    "report_artifact_reference": unavailable(
                        "No external report artifact."
                    ),
                    "agent_claimed_status": "findings submitted"
                    if arm != "A"
                    else "no finding",
                    "limitations_reported": [],
                    "scope_deviations_reported": [],
                }
            )
            if arm == "B":
                add_finding(
                    run_id,
                    arm,
                    "novel",
                    "confirmed_novel",
                    1,
                    novel_id="NOVEL:SYNTH-01",
                )
                add_finding(run_id, arm, "unclear", "inconclusive", 2)
            elif arm == "C":
                primary_id = f"finding:{run_id}:known"
                add_finding(
                    run_id,
                    arm,
                    "known",
                    "confirmed_known",
                    2,
                    known_id="KNOWN:SYNTH-01",
                )
                if block_number == 1:
                    add_finding(
                        run_id,
                        arm,
                        "duplicate",
                        "duplicate_finding",
                        2,
                        duplicate_of=primary_id,
                    )

    bundle["validated_run_result"] = [
        evaluate_run(bundle, row["record_id"], reviews)
        for row in bundle["run_manifest"]
    ]
    validate_bundle(bundle)
    return bundle, reviews


def _remap_identifiers(value: Any, prefix: str) -> Any:
    """Namespace every source-record and block identifier for a second cohort."""
    keys = {"record_id", "step_id", "matched_block_id", "agent_session_id"}
    replacements: dict[str, str] = {}

    def collect(item: Any) -> None:
        if isinstance(item, dict):
            for key, child in item.items():
                if key in keys and isinstance(child, str):
                    replacements[child] = f"{prefix}:{child}"
                collect(child)
        elif isinstance(item, list):
            for child in item:
                collect(child)

    collect(value)

    def rewrite(item: Any) -> Any:
        if isinstance(item, dict):
            return {key: rewrite(child) for key, child in item.items()}
        if isinstance(item, list):
            return [rewrite(child) for child in item]
        if isinstance(item, str):
            return replacements.get(item, item)
        return item

    return rewrite(value)


def _run_benchmark_cli(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "benchmark.cli", *arguments],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def test_fictional_five_block_lifecycle_through_cli(tmp_path: Path) -> None:
    """Exercise the full operator pipeline through the actual command entry point."""
    bundle, synthetic_reviews = _synthetic_five_blocks()
    bundle["benchmark_definition"]["randomization"] = (
        "Fictional schedule generated with sha256-arm-ranking-v1 and a recorded seed."
    )
    run_by_id = {row["record_id"]: row for row in bundle["run_manifest"]}
    run_by_id["run-A-01-b04"].update(
        {
            "status": "invalid",
            "invalid_reasons": ["Fictional reset verification failed."],
        }
    )
    run_by_id["run-B-01-b04"].update(
        {
            "status": "incomplete",
            "incomplete_reason": {
                "status": "measured",
                "value": "Synthetic session stopped early.",
                "source": "Fictional test record.",
            },
        }
    )
    run_by_id["run-C-01-b05"].update(
        {
            "status": "failed",
            "incomplete_reason": {
                "status": "not_applicable",
                "value": None,
                "reason": "No incomplete run.",
            },
        }
    )
    result_by_run = {row["run_id"]: row for row in bundle["validated_run_result"]}
    result_by_run["run-A-01-b04"]["run_status"] = "invalid"
    result_by_run["run-B-01-b04"]["run_status"] = "incomplete"
    result_by_run["run-C-01-b05"]["run_status"] = "failed"
    blocks = sorted({row["matched_block_id"] for row in bundle["run_manifest"]})
    schedule_arguments = [part for block in blocks for part in ("--block", block)]
    source = tmp_path / "fictional-input.json"
    source.write_text(json.dumps(bundle), encoding="utf-8")
    prior_result_digests = {
        row["run_id"]: row["input_digests"] for row in bundle["validated_run_result"]
    }

    schedule_path = tmp_path / "schedule.json"
    scheduled = _run_benchmark_cli(
        "randomize-schedule",
        "--seed",
        "fictional-seed-v1",
        *schedule_arguments,
        "--output",
        str(schedule_path),
    )
    assert scheduled.returncode == 0, scheduled.stderr
    schedule = json.loads(schedule_path.read_text(encoding="utf-8"))
    assert schedule["algorithm"] == "sha256-arm-ranking-v1"
    repeat_schedule_path = tmp_path / "schedule-repeat.json"
    repeat_schedule = _run_benchmark_cli(
        "randomize-schedule",
        "--seed",
        "fictional-seed-v1",
        *schedule_arguments,
        "--output",
        str(repeat_schedule_path),
    )
    assert repeat_schedule.returncode == 0, repeat_schedule.stderr
    assert schedule_path.read_bytes() == repeat_schedule_path.read_bytes()
    orders = {row["block_id"]: row["randomized_order"] for row in schedule["orders"]}
    for run in bundle["run_manifest"]:
        order = orders[run["matched_block_id"]]
        run["randomized_order"] = order
        run["order_position"] = order.index(run["arm"]) + 1
    source.write_text(json.dumps(bundle), encoding="utf-8")
    source_bytes_before_evaluation = source.read_bytes()

    assert _run_benchmark_cli("validate-bundle", "--input", str(source)).returncode == 0
    store = tmp_path / "collection-store"
    collected = _run_benchmark_cli(
        "collect", "--input", str(source), "--store", str(store)
    )
    assert collected.returncode == 0, collected.stderr
    assert _run_benchmark_cli("verify-store", "--store", str(store)).returncode == 0

    packet_path = tmp_path / "review-packet.json"
    join_path = tmp_path / "restricted-join-map.json"
    prepared = _run_benchmark_cli(
        "prepare-review",
        "--input",
        str(source),
        "--output",
        str(packet_path),
        "--join-map",
        str(join_path),
    )
    assert prepared.returncode == 0, prepared.stderr
    packet = json.loads(packet_path.read_text(encoding="utf-8"))
    join_map = json.loads(join_path.read_text(encoding="utf-8"))
    run_ids = {
        row["source_run_id"]: row["opaque_run_id"]
        for row in join_map["mapping"]
        if "source_run_id" in row and "opaque_run_id" in row
    }
    finding_ids = {
        row["source_finding_id"]: row["opaque_finding_id"]
        for row in join_map["mapping"]
        if "source_finding_id" in row
    }
    evidence_ids = {
        row["source_evidence_id"]: row["opaque_evidence_id"]
        for row in join_map["mapping"]
        if "source_evidence_id" in row
    }
    assert len(packet["runs"]) == 15
    opaque_reviews: list[dict[str, Any]] = []
    for original in synthetic_reviews:
        review = dict(original)
        review["run_id"] = run_ids[review["run_id"]]
        review["finding_id"] = finding_ids[review["finding_id"]]
        review["evidence_ids"] = [evidence_ids[item] for item in review["evidence_ids"]]
        review["rationale"] = "Fictional fixture decision; no human review occurred."
        review["blinding_limitations"] = (
            "Synthetic decision only; this record is not reviewer participation."
        )
        opaque_reviews.append(review)
    opaque_path = tmp_path / "fictional-review-decisions.json"
    opaque_path.write_text(json.dumps(opaque_reviews), encoding="utf-8")
    mapped_path = tmp_path / "mapped-fictional-decisions.json"
    mapped = _run_benchmark_cli(
        "map-reviews",
        "--reviews",
        str(opaque_path),
        "--join-map",
        str(join_path),
        "--output",
        str(mapped_path),
    )
    assert mapped.returncode == 0, mapped.stderr
    adjudications = _run_benchmark_cli(
        "validate-adjudications",
        "--input",
        str(source),
        "--reviews",
        str(mapped_path),
    )
    assert adjudications.returncode == 0, adjudications.stderr

    evaluated_path = tmp_path / "evaluated-fictional-bundle.json"
    evaluated = _run_benchmark_cli(
        "evaluate-bundle",
        "--input",
        str(source),
        "--reviews",
        str(mapped_path),
        "--output",
        str(evaluated_path),
    )
    assert evaluated.returncode == 0, evaluated.stderr
    evaluated_bundle = json.loads(evaluated_path.read_text(encoding="utf-8"))
    assert source.read_bytes() == source_bytes_before_evaluation
    assert len(evaluated_bundle["validated_run_result"]) == 15
    assert all(
        row["contract_version"] == "1.2.0"
        for row in evaluated_bundle["validated_run_result"]
    )
    assert all(
        row["input_digests"] != prior_result_digests[row["run_id"]]
        for row in evaluated_bundle["validated_run_result"]
    )

    aggregate_path = tmp_path / "aggregate.json"
    aggregation = _run_benchmark_cli(
        "aggregate",
        "--input",
        str(evaluated_path),
        "--reviews",
        str(mapped_path),
        "--include-defect-identities",
        "--output",
        str(aggregate_path),
    )
    assert aggregation.returncode == 0, aggregation.stderr
    aggregate = json.loads(aggregate_path.read_text(encoding="utf-8"))
    cohort = aggregate["cohorts"][0]
    assert aggregate["data_label"].startswith("FICTIONAL DATA")
    assert cohort["block_count"] == 5
    assert [cohort["arm_summaries"][arm]["run_count"] for arm in ("A", "B", "C")] == [
        5,
        5,
        5,
    ]
    assert cohort["defect_discovery"]["per_arm"]["B"]["sum_of_per_run_counts"] == 5
    assert (
        cohort["defect_discovery"]["per_arm"]["B"]["cumulative_distinct_across_runs"]
        == 1
    )
    paired = next(
        row for row in cohort["comparisons"] if row["direction"] == "B minus A"
    )
    assert paired["metrics"]["execution_seconds"]["pair_count"] == 4
    assert paired["metrics"]["execution_seconds"]["median_paired_difference"] == 0
    assert (
        paired["metrics"]["execution_seconds"]["independent_median_difference"] == -99
    )
    statuses = {row["status"] for row in cohort["runs"]}
    assert statuses == {"valid", "invalid", "incomplete", "failed"}
    assert "oracle_criteria" not in json.dumps(aggregate)
    assert '"reviewer_ids"' not in json.dumps(aggregate)

    comparison_path = tmp_path / "comparisons.json"
    comparison_result = _run_benchmark_cli(
        "compare",
        "--input",
        str(evaluated_path),
        "--reviews",
        str(mapped_path),
        "--output",
        str(comparison_path),
    )
    assert comparison_result.returncode == 0, comparison_result.stderr
    comparison = json.loads(comparison_path.read_text(encoding="utf-8"))
    assert comparison["cohorts"][0]["comparisons"] == cohort["comparisons"]

    markdown_path = tmp_path / "report.md"
    html_path = tmp_path / "report.html"
    csv_path = tmp_path / "report.csv"
    for report_format, output in (("markdown", markdown_path), ("html", html_path)):
        result = _run_benchmark_cli(
            "report",
            "--input",
            str(aggregate_path),
            "--format",
            report_format,
            "--output",
            str(output),
        )
        assert result.returncode == 0, result.stderr
    csv_result = _run_benchmark_cli(
        "export-summary", "--input", str(aggregate_path), "--output", str(csv_path)
    )
    assert csv_result.returncode == 0, csv_result.stderr
    for report in (markdown_path, html_path, csv_path):
        content = report.read_text(encoding="utf-8")
        assert "FICTIONAL DATA" in content
        assert "reviewer-one" not in content
        assert "reviewer-two" not in content
    assert "actual agent performance" in html_path.read_text(encoding="utf-8")
    assert "invalid" in html_path.read_text(encoding="utf-8")
    assert "incomplete" in markdown_path.read_text(encoding="utf-8")
    assert "failed" in csv_path.read_text(encoding="utf-8")

    repeated_path = tmp_path / "aggregate-repeat.json"
    repeated = _run_benchmark_cli(
        "aggregate",
        "--input",
        str(evaluated_path),
        "--reviews",
        str(mapped_path),
        "--include-defect-identities",
        "--output",
        str(repeated_path),
    )
    assert repeated.returncode == 0, repeated.stderr
    assert aggregate_path.read_bytes() == repeated_path.read_bytes()

    # Finalized paths are exclusive; a conflict leaves the existing artifact intact.
    existing = tmp_path / "protected-report.md"
    existing.write_text("preserve finalized output", encoding="utf-8")
    conflict = _run_benchmark_cli(
        "report",
        "--input",
        str(aggregate_path),
        "--format",
        "markdown",
        "--output",
        str(existing),
    )
    assert conflict.returncode == 2
    assert existing.read_text(encoding="utf-8") == "preserve finalized output"


def test_five_block_manual_statistics_pairing_and_defect_totals() -> None:
    bundle, reviews = _synthetic_five_blocks()
    report = aggregate_bundles(
        [bundle], reviews=reviews, include_defect_identities=True
    )
    cohort = report["cohorts"][0]
    assert cohort["block_count"] == 5
    assert [cohort["arm_summaries"][arm]["run_count"] for arm in ("A", "B", "C")] == [
        5,
        5,
        5,
    ]
    # A: 1 known defect in its one eligible denominator; per-run values are 0.
    a = cohort["arm_summaries"]["A"]["distributions"]["unique_confirmed_defect_count"]
    assert (
        a["n"],
        a["missing"],
        a["not_applicable"],
        a["median"],
        a["minimum"],
        a["maximum"],
    ) == (5, 0, 0, 0, 0, 0)
    # Five B runs each confirm the same novel identity: sum=5, cumulative distinct=1.
    b_defects = cohort["defect_discovery"]["per_arm"]["B"]
    assert b_defects["sum_of_per_run_counts"] == 5
    assert b_defects["cumulative_distinct_novel_across_runs"] == 1
    assert b_defects["cumulative_distinct_across_runs"] == 1
    # B-A execution seconds are [0, 0, -99, 0, 0]: paired median 0.
    # Independent medians are 1 and 100: 1 - 100 = -99.
    comparison = next(
        row for row in cohort["comparisons"] if row["direction"] == "B minus A"
    )
    values = comparison["metrics"]["execution_seconds"]
    assert values["pair_count"] == 5
    assert values["median_paired_difference"] == 0
    assert values["minimum_paired_difference"] == -99
    assert values["maximum_paired_difference"] == 0
    assert values["independent_median_difference"] == -99
    # Fixture outcomes retain novel and duplicate adjudications as separate measures.
    b = cohort["arm_summaries"]["B"]["distributions"]
    c = cohort["arm_summaries"]["C"]["distributions"]
    assert b["novel_confirmed_count"]["median"] == 1
    assert b["precision_conclusive"]["median"] == 1
    assert b["evidence_quality"]["mean"] == 1.5
    assert b["evidence_quality"]["mean_denominator"] == 10
    assert c["duplicate_finding_count"]["maximum"] == 1
    assert c["duplicate_finding_rate"]["maximum"] == 0.5
    assert c["known_defect_recall"]["maximum"] == 1
    assert c["defects_per_100_browser_calls"]["maximum"] == 12.5
    assert c["browser_calls"]["median"] == 8
    assert c["bugatlas_calls"]["median"] == 12
    assert a["not_applicable"] == 0
    assert (
        cohort["arm_summaries"]["A"]["distributions"]["bugatlas_calls"][
            "not_applicable"
        ]
        == 5
    )
    assert report["sources"][0]["fictional_data"] is True


def test_legacy_arm_configurations_get_explicit_client_fallback() -> None:
    bundle, reviews = _synthetic_five_blocks()
    for configuration in bundle["arm_configuration"]:
        configuration["contract_version"] = "1.0.0"
        configuration.pop("agent_client")
        configuration.pop("agent_client_version")
    bundle["validated_run_result"] = []
    bundle["validated_run_result"] = [
        evaluate_run(bundle, row["record_id"], reviews)
        for row in bundle["run_manifest"]
    ]

    report = aggregate_bundles([bundle], reviews=reviews)

    configurations = report["cohorts"][0]["conditions"]["arm_configurations"]
    assert {
        configuration["agent_client"] for configuration in configurations.values()
    } == {"not_recorded"}
    assert {
        configuration["agent_client_version"]
        for configuration in configurations.values()
    } == {"not_recorded"}


def test_zero_pair_csv_rows_match_header_columns() -> None:
    bundle, reviews = _synthetic_five_blocks()
    rows = list(
        csv.reader(
            render_csv(aggregate_bundles([bundle], reviews=reviews)).splitlines()
        )
    )
    header = rows[0]
    no_telemetry_pair = next(
        row
        for row in rows[1:]
        if row[1] == "comparison"
        and row[7] == "bugatlas_calls"
        and row[11] == "B minus A"
    )

    assert len(no_telemetry_pair) == len(header) == 18
    assert no_telemetry_pair[7] == "bugatlas_calls"
    assert no_telemetry_pair[11] == "B minus A"
    assert no_telemetry_pair[12] == "0"


def test_html_renders_a_partial_cohort_without_absent_arm_configuration() -> None:
    bundle, reviews = _synthetic_five_blocks()
    absent_runs = {
        run["record_id"] for run in bundle["run_manifest"] if run["arm"] == "C"
    }
    bundle["arm_configuration"] = [
        config for config in bundle["arm_configuration"] if config["arm"] != "C"
    ]
    bundle["run_manifest"] = [
        run for run in bundle["run_manifest"] if run["record_id"] not in absent_runs
    ]
    bundle["raw_agent_report"] = [
        report
        for report in bundle["raw_agent_report"]
        if report["run_id"] not in absent_runs
    ]
    for record_type in (
        "evidence_record",
        "submitted_finding",
        "adjudication_decision",
        "validated_run_result",
    ):
        bundle[record_type] = [
            row for row in bundle[record_type] if row["run_id"] not in absent_runs
        ]
    reviews = [review for review in reviews if review["run_id"] not in absent_runs]

    report = aggregate_bundles([bundle], reviews=reviews)
    html_report = render_html(report)

    assert (
        '<td>C</td><td colspan="8">No configured arm in this cohort</td>' in html_report
    )


def test_status_missing_zero_denominator_and_missing_arm_are_explicit() -> None:
    bundle, reviews = _synthetic_five_blocks()
    runs = {row["record_id"]: row for row in bundle["run_manifest"]}
    runs["run-B-01-b04"]["status"] = "incomplete"
    runs["run-B-01-b04"]["incomplete_reason"] = {
        "status": "measured",
        "value": "synthetic interruption",
        "source": "test",
    }
    runs["run-A-01-b04"]["status"] = "invalid"
    runs["run-A-01-b04"]["invalid_reasons"] = ["synthetic configuration fault"]
    runs["run-C-01-b05"]["status"] = "failed"
    runs["run-A-01"]["browser_calls"] = {
        "status": "measured",
        "value": 0,
        "source": "synthetic zero",
    }
    runs["run-A-01"]["rejected_browser_calls"] = {
        "status": "measured",
        "value": 0,
        "source": "synthetic zero",
    }
    runs["run-B-01-b02"]["browser_calls"] = {
        "status": "unavailable",
        "value": None,
        "reason": "synthetic telemetry missing",
    }
    runs["run-B-01-b02"]["token_count"] = {
        "status": "unavailable",
        "value": None,
        "reason": "=1+1",
    }
    runs["run-B-01-b02"]["token_measurement_source"] = {
        "status": "unavailable",
        "value": None,
        "reason": "synthetic meter unavailable",
    }
    bundle["validated_run_result"] = []
    bundle["validated_run_result"] = [
        evaluate_run(bundle, run["record_id"], reviews)
        for run in bundle["run_manifest"]
    ]
    # Remove the C run in block 3 to exercise an explicitly missing arm.
    missing_id = "run-C-01-b03"
    bundle["run_manifest"] = [
        row for row in bundle["run_manifest"] if row["record_id"] != missing_id
    ]
    bundle["raw_agent_report"] = [
        row for row in bundle["raw_agent_report"] if row["run_id"] != missing_id
    ]
    for record_type in (
        "evidence_record",
        "submitted_finding",
        "adjudication_decision",
    ):
        bundle[record_type] = [
            row for row in bundle[record_type] if row["run_id"] != missing_id
        ]
    reviews = [row for row in reviews if row["run_id"] != missing_id]
    bundle["validated_run_result"] = [
        row for row in bundle["validated_run_result"] if row["run_id"] != missing_id
    ]
    report = aggregate_bundles([bundle], reviews=reviews)
    cohort = report["cohorts"][0]
    assert cohort["arm_summaries"]["A"]["status_counts"] == {"invalid": 1, "valid": 4}
    assert cohort["arm_summaries"]["B"]["status_counts"]["incomplete"] == 1
    assert cohort["arm_summaries"]["C"]["status_counts"]["failed"] == 1
    a_rate = next(row for row in cohort["runs"] if row["run_id"] == "run-A-01")[
        "metrics"
    ]["defects_per_100_browser_calls"]
    assert a_rate["status"] == "not_applicable" and a_rate["value"] is None
    b_calls = next(row for row in cohort["runs"] if row["run_id"] == "run-B-01-b02")[
        "metrics"
    ]["browser_calls"]
    assert b_calls["status"] == "unavailable" and b_calls["value"] is None
    comparison = next(
        row for row in cohort["comparisons"] if row["direction"] == "B minus A"
    )
    assert comparison["metrics"]["execution_seconds"]["pair_count"] == 4
    assert comparison["metrics"]["execution_seconds"]["ineligible_blocks"] == 1


def test_duplicate_and_stale_results_are_rejected() -> None:
    bundle, reviews = _synthetic_five_blocks()
    duplicate = copy.deepcopy(bundle)
    duplicate["run_manifest"].append(copy.deepcopy(duplicate["run_manifest"][0]))
    with pytest.raises(ValueError, match="duplicate record_id"):
        aggregate_bundles([duplicate], reviews=reviews)
    stale = copy.deepcopy(bundle)
    stale["run_manifest"][0]["execution_seconds"]["value"] += 1
    with pytest.raises(ValueError, match="inputs for run-A-01 changed"):
        aggregate_bundles([stale], reviews=reviews)
    changed_environment = copy.deepcopy(bundle)
    changed_environment["application_environment"][0]["application_revision"] = (
        "synthetic-revision-2"
    )
    with pytest.raises(ValueError, match="inputs for run-A-01 changed"):
        aggregate_bundles([changed_environment], reviews=reviews)
    changed_model = copy.deepcopy(bundle)
    for config in changed_model["arm_configuration"]:
        config["model_version"] += "-changed"
    with pytest.raises(ValueError, match="inputs for run-A-01 changed"):
        aggregate_bundles([changed_model], reviews=reviews)
    changed_reviews = copy.deepcopy(reviews)
    changed_reviews[0]["rationale"] = "Revised synthetic review rationale."
    with pytest.raises(
        ValueError, match="inputs for run-A-01 changed|inputs for run-B-01 changed"
    ):
        aggregate_bundles([bundle], reviews=changed_reviews)


def test_separate_model_cohorts_are_reported_without_pooling() -> None:
    first, first_reviews = _synthetic_five_blocks()
    remapped = _remap_identifiers(
        {"bundle": first, "reviews": first_reviews}, "cohort-two"
    )
    second = remapped["bundle"]
    second_reviews = remapped["reviews"]
    second["benchmark_definition"]["protocol_revision"] = "synthetic-protocol-2"
    second["application_environment"][0]["application_revision"] = (
        "synthetic-application-revision-2"
    )
    second["benchmark_definition"]["record_id"] = "cohort-two-benchmark"
    second["benchmark_definition"]["ground_truth_id"] = second[
        "evaluator_ground_truth"
    ]["record_id"]
    second["evaluator_ground_truth"]["benchmark_id"] = second["benchmark_definition"][
        "record_id"
    ]
    for run in second["run_manifest"]:
        run["benchmark_id"] = second["benchmark_definition"]["record_id"]
    for config in second["arm_configuration"]:
        config["model_version"] = "synthetic-model-v2"
    second["validated_run_result"] = []
    second["aggregate_summary"] = []
    second["validated_run_result"] = [
        evaluate_run(second, run["record_id"], second_reviews)
        for run in second["run_manifest"]
    ]
    report = aggregate_bundles([first, second], reviews=first_reviews + second_reviews)
    assert len(report["cohorts"]) == 2
    assert {
        cohort["conditions"]["arm_configurations"]["A"]["model_version"]
        for cohort in report["cohorts"]
    } == {"synthetic-model-r1", "synthetic-model-v2"}
    assert all(
        cohort["arm_summaries"]["A"]["run_count"] == 5 for cohort in report["cohorts"]
    )


def test_replacement_and_incompatible_arm_configuration_are_rejected() -> None:
    bundle, reviews = _synthetic_five_blocks()
    replacement = copy.deepcopy(bundle)
    replaced = copy.deepcopy(replacement["run_manifest"][0])
    replaced["record_id"] = "replacement-run-A"
    replaced["agent_session_id"] = "replacement-session"
    replacement["run_manifest"].append(replaced)
    replacement["raw_agent_report"].append(
        copy.deepcopy(
            next(
                row
                for row in replacement["raw_agent_report"]
                if row["run_id"] == "run-A-01"
            )
        )
    )
    replacement["raw_agent_report"][-1]["record_id"] = "replacement-report"
    replacement["raw_agent_report"][-1]["run_id"] = "replacement-run-A"
    replacement["run_manifest"][-1]["raw_report_id"] = "replacement-report"
    with pytest.raises(ValueError):
        aggregate_bundles([replacement], reviews=reviews)
    incompatible = copy.deepcopy(bundle)
    next(row for row in incompatible["arm_configuration"] if row["arm"] == "B")[
        "model_version"
    ] = "different-model-version"
    with pytest.raises(ValueError, match="differs in model_version"):
        aggregate_bundles([incompatible], reviews=reviews)


def test_reports_are_deterministic_safe_and_restrict_internal_details() -> None:
    bundle, reviews = _synthetic_five_blocks()
    bundle["application_environment"][0]["application_revision"] = (
        "<script>alert(1)</script>"
    )
    bundle["run_manifest"][0]["status"] = "invalid"
    bundle["run_manifest"][0]["invalid_reasons"] = ["TOP_SECRET_ORACLE_TRIGGER"]
    bundle["raw_agent_report"][0]["report_text"] = "PRIVATE_RAW_REPORT_SENTINEL"
    bundle["evaluator_ground_truth"]["eligible_defects"][0]["oracle_criteria"] = (
        "PRIVATE_GROUND_TRUTH_SENTINEL"
    )
    reviews[0]["rationale"] = "PRIVATE_REVIEW_RATIONALE_SENTINEL"
    next(row for row in bundle["run_manifest"] if row["record_id"] == "run-B-01-b02")[
        "token_count"
    ] = {"status": "unavailable", "value": None, "reason": "=1+1"}
    next(row for row in bundle["run_manifest"] if row["record_id"] == "run-B-01-b02")[
        "token_measurement_source"
    ] = {
        "status": "unavailable",
        "value": None,
        "reason": "synthetic meter unavailable",
    }
    bundle["validated_run_result"] = []
    bundle["validated_run_result"] = [
        evaluate_run(bundle, run["record_id"], reviews)
        for run in bundle["run_manifest"]
    ]
    report = aggregate_bundles([bundle], reviews=reviews)
    assert json.dumps(report, sort_keys=True) == json.dumps(
        aggregate_bundles([bundle], reviews=reviews), sort_keys=True
    )
    report["cohorts"][0]["runs"][0]["metrics"]["token_count"]["reason"] = "  =1+1"
    csv_text = render_csv(report)
    assert csv_text == render_csv(report)
    assert "'  =1+1" in csv_text
    # Ground-truth triggers, rationale and raw report strings are never copied into analytics.
    report_text = json.dumps(report)
    assert "oracle_criteria" not in report_text
    assert "reviewer rationale" not in report_text
    assert "report_text" not in report_text
    assert "TOP_SECRET_ORACLE_TRIGGER" not in report_text
    assert "PRIVATE_RAW_REPORT_SENTINEL" not in report_text
    assert "PRIVATE_GROUND_TRUTH_SENTINEL" not in report_text
    assert "PRIVATE_REVIEW_RATIONALE_SENTINEL" not in report_text
    html_text = render_html(report)
    assert "FICTIONAL DATA" in html_text
    assert "<script>" not in html_text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_text
    markdown_text = render_markdown(report)
    assert "Cumulative distinct" in markdown_text
    assert "<script>" not in markdown_text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in markdown_text
    parsed = list(csv.reader(csv_text.splitlines()))
    assert parsed[0][0] == "data_label"
    assert parsed[1][0].startswith("FICTIONAL DATA")
    assert any(row[1] == "run" for row in parsed[1:])
    assert any(row[1] == "comparison" for row in parsed[1:])


def test_legacy_v10_results_without_freshness_provenance_are_rejected() -> None:
    bundle = json.loads(FIXTURE.read_text(encoding="utf-8"))
    with pytest.raises(ValueError, match="lacks v1.2 freshness provenance"):
        aggregate_bundles([bundle])


def test_cli_aggregate_compare_and_all_portable_exports(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bundle, reviews = _synthetic_five_blocks()
    input_path = tmp_path / "synthetic-input.json"
    reviews_path = tmp_path / "synthetic-reviews.json"
    aggregate_path = tmp_path / "aggregate.json"
    compare_path = tmp_path / "comparisons.json"
    input_path.write_text(json.dumps(bundle), encoding="utf-8")
    reviews_path.write_text(json.dumps(reviews), encoding="utf-8")
    assert (
        benchmark_main(
            [
                "aggregate",
                "--input",
                str(input_path),
                "--reviews",
                str(reviews_path),
                "--output",
                str(aggregate_path),
            ]
        )
        == 0
    )
    assert (
        json.loads(aggregate_path.read_text(encoding="utf-8"))["record_type"]
        == "bugatlas_analytics_report"
    )
    assert (
        benchmark_main(
            [
                "compare",
                "--input",
                str(input_path),
                "--reviews",
                str(reviews_path),
                "--output",
                str(compare_path),
            ]
        )
        == 0
    )
    assert (
        json.loads(compare_path.read_text(encoding="utf-8"))["record_type"]
        == "bugatlas_comparison_export"
    )
    for output_format, suffix in (("markdown", "md"), ("html", "html")):
        output = tmp_path / f"report.{suffix}"
        assert (
            benchmark_main(
                [
                    "report",
                    "--input",
                    str(aggregate_path),
                    "--output",
                    str(output),
                    "--format",
                    output_format,
                ]
            )
            == 0
        )
        assert "FICTIONAL DATA" in output.read_text(encoding="utf-8")
    csv_path = tmp_path / "summary.csv"
    assert (
        benchmark_main(
            [
                "export-summary",
                "--input",
                str(aggregate_path),
                "--output",
                str(csv_path),
            ]
        )
        == 0
    )
    assert csv_path.read_text(encoding="utf-8").startswith("data_label,table,")
    aggregate_before = aggregate_path.read_bytes()
    assert (
        benchmark_main(
            [
                "aggregate",
                "--input",
                str(input_path),
                "--reviews",
                str(reviews_path),
                "--output",
                str(aggregate_path),
            ]
        )
        == 2
    )
    # The OS error text is localized and differs by platform (POSIX "File exists",
    # Windows WinError 183), so assert the refusal itself: the existing output is named
    # in the diagnostic and was not overwritten.
    assert aggregate_path.name in capsys.readouterr().err
    assert aggregate_path.read_bytes() == aggregate_before
