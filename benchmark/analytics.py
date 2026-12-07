"""Deterministic, local-only analytics and portable reports for benchmark results."""

from __future__ import annotations

import copy
import csv
import hashlib
import html
import io
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker  # type: ignore[import-untyped]

from .evaluator import evaluate_run
from .validate import validate_bundle, validate_contract

ANALYTICS_VERSION = "1.0.0"
SCHEMA_PATH = Path(__file__).parent / "schemas" / "analytics.v1.schema.json"
SCHEMA: dict[str, Any] = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
ARMS = ("A", "B", "C")
COMPARISONS = (("B", "A"), ("C", "B"), ("C", "A"))
METRICS: dict[str, str] = {
    "unique_confirmed_defect_count": "Unique confirmed defects",
    "known_defect_recall": "Known-defect recall",
    "precision_conclusive": "Precision among conclusive findings",
    "false_positive_count": "False positives",
    "inconclusive_count": "Inconclusive findings",
    "novel_confirmed_count": "Novel confirmed defects",
    "duplicate_finding_count": "Duplicate findings",
    "duplicate_finding_rate": "Duplicate finding rate",
    "defects_per_100_browser_calls": "Defects per 100 browser calls",
    "actual_variation_diversity": "Executed variation diversity",
    "investigation_depth": "Investigation depth",
    "evidence_quality": "Evidence quality (0–2 reviewer rubric)",
    "evidence_quality_scored_count": "Evidence quality scored findings",
    "functional_relationship_exploration": "Tested functional relationships",
    "browser_calls": "Browser calls",
    "bugatlas_calls": "BugAtlas calls",
    "rejected_browser_calls": "Rejected browser calls",
    "rejected_bugatlas_calls": "Rejected BugAtlas calls",
    "execution_seconds": "Execution time (seconds)",
    "token_count": "Measured tokens",
}


def _canonical(value: Any) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def _digest(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _condition_key(
    bundle: dict[str, Any], run: dict[str, Any], arm_configs: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    env = next(
        row
        for row in bundle["application_environment"]
        if row["record_id"] == run["environment_id"]
    )
    configuration = {
        arm: _public_arm_configuration(config)
        for arm, config in sorted(arm_configs.items())
    }
    return {
        "benchmark_id": run["benchmark_id"],
        "protocol_revision": bundle["benchmark_definition"]["protocol_revision"],
        "application_id_digest": _digest(env["application_id"]),
        "application_revision": env["application_revision"],
        "dataset_revision": env["dataset_revision"],
        "environment_revision": env["environment_revision"],
        "task_revision": run["task_revision"],
        "task_instruction_digest": _digest(run["task_instruction_reference"]),
        "arm_configurations": configuration,
    }


def _public_arm_configuration(config: dict[str, Any]) -> dict[str, Any]:
    """Retain comparison conditions while omitting host names and free-text sources."""
    public_keys = (
        "arm",
        "label",
        "playwright_mcp",
        "bugatlas_agent_skills",
        "bugatlas_mcp",
        "model",
        "model_version",
        "reasoning_effort",
        "agent_client",
        "agent_client_version",
        "browser_tool_version",
        "fresh_isolated_session",
        "browser_call_limit",
    )
    result = {key: config[key] for key in public_keys}
    result["agent_client"] = config.get("agent_client", "not_recorded")
    result["agent_client_version"] = config.get("agent_client_version", "not_recorded")
    result["host_digest"] = _digest(config["host"])
    for key in ("bugatlas_mcp_version", "skills_revision"):
        reference = config[key]
        result[key] = {field: reference[field] for field in ("status", "value")}
    return result


def _value(
    result: dict[str, Any], metric: str
) -> tuple[float | int | None, str | None]:
    raw = result[metric]
    if isinstance(raw, dict):
        if raw.get("status") == "measured":
            return raw["value"], None
        return None, str(raw.get("reason", raw["status"]))
    return raw, None


def _distribution(
    values: list[int | float],
    missing: int,
    not_applicable: int,
    *,
    mean_value: float | None = None,
    mean_denominator: int | None = None,
) -> dict[str, Any]:
    return {
        "n": len(values),
        "missing": missing,
        "not_applicable": not_applicable,
        "median": median(values) if values else None,
        "minimum": min(values) if values else None,
        "maximum": max(values) if values else None,
        "mean": mean_value,
        "mean_denominator": mean_denominator,
        "values": values,
    }


def validate_analytics(report: dict[str, Any]) -> None:
    """Validate a complete deterministic analytics artifact."""
    errors = sorted(
        Draft202012Validator(SCHEMA, format_checker=FormatChecker()).iter_errors(
            report
        ),
        key=lambda error: list(error.path),
    )
    if errors:
        details = "; ".join(
            f"/{'/'.join(str(part) for part in error.path)}: {error.message}"
            for error in errors
        )
        raise ValueError(f"invalid analytics report: {details}")
    for source in report["sources"]:
        if not re.fullmatch(r"[a-f0-9]{64}", source["digest"]):
            raise ValueError("analytics source digest is malformed")
        if any(
            not re.fullmatch(r"[a-f0-9]{64}", digest)
            for digest in source["result_digests"].values()
        ):
            raise ValueError("analytics result digest is malformed")
    _validate_report_invariants(report)


def _validate_report_invariants(report: dict[str, Any]) -> None:
    """Cross-check metric denominators, result references and paired statistics."""
    known_sources = {
        run_id for source in report["sources"] for run_id in source["result_digests"]
    }
    result_digest_map = {
        run_id: digest
        for source in report["sources"]
        for run_id, digest in source["result_digests"].items()
    }
    seen_runs: set[str] = set()
    for cohort in report["cohorts"]:
        runs = {run["run_id"]: run for run in cohort["runs"]}
        if len(runs) != len(cohort["runs"]):
            raise ValueError("analytics cohort has duplicate run identities")
        if seen_runs & set(runs):
            raise ValueError("analytics report repeats a run identity across cohorts")
        seen_runs.update(runs)
        if not set(runs).issubset(known_sources):
            raise ValueError("analytics run has no source result digest")
        if cohort["block_count"] != len({run["block_id"] for run in cohort["runs"]}):
            raise ValueError("analytics block count disagrees with run records")
        for run in cohort["runs"]:
            if run["arm"] not in ARMS or run["status"] not in {
                "valid",
                "incomplete",
                "invalid",
                "failed",
            }:
                raise ValueError("analytics run has an invalid arm or status")
            if run["result_contract_version"] != "1.2.0":
                raise ValueError(
                    "analytics run does not use the fresh v1.2 result contract"
                )
            if run["run_contract_version"] != "1.0.0":
                raise ValueError(
                    "analytics run uses an unsupported run-manifest contract"
                )
            if (
                not isinstance(run["evaluator_version"], str)
                or not run["evaluator_version"]
            ):
                raise ValueError(
                    "analytics run is missing evaluator version provenance"
                )
            for digest in run["input_digests"].values():
                if not isinstance(digest, str) or not re.fullmatch(
                    r"[a-f0-9]{64}", digest
                ):
                    raise ValueError("analytics run contains an invalid source digest")
            if run["result_digest"] != result_digest_map[run["run_id"]]:
                raise ValueError(
                    "analytics result digest disagrees with its source map"
                )
            if set(run["metrics"]) != set(METRICS):
                raise ValueError(f"{run['run_id']} does not include every metric")
            for metric in METRICS:
                value = run["metrics"][metric]
                if value["status"] not in {"measured", "unavailable", "not_applicable"}:
                    raise ValueError(f"{run['run_id']} {metric} has an invalid status")
                if value["status"] == "measured":
                    if not isinstance(
                        value["value"], (int, float)
                    ) or not math.isfinite(value["value"]):
                        raise ValueError(
                            f"{run['run_id']} {metric} is not a finite measured value"
                        )
                elif value["value"] is not None or not value["reason"]:
                    raise ValueError(
                        f"{run['run_id']} {metric} loses its missing-data reason"
                    )
                if value["reason_digest"] is not None and not re.fullmatch(
                    r"[a-f0-9]{64}", value["reason_digest"]
                ):
                    raise ValueError(
                        f"{run['run_id']} {metric} reason digest is malformed"
                    )
        for arm in ARMS:
            summary = cohort["arm_summaries"][arm]
            arm_runs = [run for run in cohort["runs"] if run["arm"] == arm]
            if summary["run_count"] != len(arm_runs):
                raise ValueError(
                    f"arm {arm} run count disagrees with individual results"
                )
            if sum(summary["status_counts"].values()) != len(arm_runs):
                raise ValueError(
                    f"arm {arm} status counts disagree with individual results"
                )
            if summary["status_counts"] != dict(
                sorted(Counter(run["status"] for run in arm_runs).items())
            ):
                raise ValueError(f"arm {arm} status breakdown is inconsistent")
            if set(summary["distributions"]) != set(METRICS):
                raise ValueError(f"arm {arm} does not summarize every metric")
            for metric, distribution in summary["distributions"].items():
                if distribution["n"] + distribution["missing"] + distribution[
                    "not_applicable"
                ] != len(arm_runs):
                    raise ValueError(f"arm {arm} {metric} denominator is inconsistent")
                if len(distribution["values"]) != distribution["n"]:
                    raise ValueError(
                        f"arm {arm} {metric} values disagree with its denominator"
                    )
                metric_values = [run["metrics"][metric] for run in arm_runs]
                expected_values = [
                    item["value"]
                    for item in metric_values
                    if item["status"] == "measured"
                ]
                expected_missing = sum(
                    item["status"] == "unavailable" for item in metric_values
                )
                expected_na = sum(
                    item["status"] == "not_applicable" for item in metric_values
                )
                if distribution["values"] != expected_values:
                    raise ValueError(
                        f"arm {arm} {metric} values disagree with individual runs"
                    )
                if (
                    distribution["missing"] != expected_missing
                    or distribution["not_applicable"] != expected_na
                ):
                    raise ValueError(
                        f"arm {arm} {metric} missing counts disagree with individual runs"
                    )
                values = distribution["values"]
                expected = (
                    median(values) if values else None,
                    min(values) if values else None,
                    max(values) if values else None,
                )
                if (
                    distribution["median"],
                    distribution["minimum"],
                    distribution["maximum"],
                ) != expected:
                    raise ValueError(f"arm {arm} {metric} statistics are inconsistent")
                if metric == "evidence_quality":
                    scored = sum(
                        run["metrics"]["evidence_quality_scored_count"]["value"] or 0
                        for run in arm_runs
                    )
                    weighted = sum(
                        (run["metrics"]["evidence_quality"]["value"] or 0)
                        * run["metrics"]["evidence_quality_scored_count"]["value"]
                        for run in arm_runs
                    )
                    expected_mean = weighted / scored if scored else None
                    if distribution["mean_denominator"] != scored:
                        raise ValueError(
                            f"arm {arm} evidence-quality denominator is inconsistent"
                        )
                    if expected_mean is None:
                        if distribution["mean"] is not None:
                            raise ValueError(
                                f"arm {arm} evidence-quality mean lacks scored findings"
                            )
                    elif distribution["mean"] is None or not math.isclose(
                        distribution["mean"],
                        expected_mean,
                        rel_tol=1e-12,
                        abs_tol=1e-12,
                    ):
                        raise ValueError(
                            f"arm {arm} evidence-quality mean is inconsistent"
                        )
                elif (
                    distribution["mean"] is not None
                    or distribution["mean_denominator"] is not None
                ):
                    raise ValueError(f"arm {arm} {metric} contains an unsupported mean")
        expected_directions = [
            (f"{high} minus {low}", high, low) for high, low in COMPARISONS
        ]
        actual_directions = [
            (row["direction"], row["higher_arm"], row["lower_arm"])
            for row in cohort["comparisons"]
        ]
        if actual_directions != expected_directions:
            raise ValueError("analytics comparison directions are invalid")
        for comparison in cohort["comparisons"]:
            high, low = comparison["higher_arm"], comparison["lower_arm"]
            if set(comparison["metrics"]) != set(METRICS):
                raise ValueError("analytics comparison omits a metric")
            for metric, data in comparison["metrics"].items():
                pairs = data["pairs"]
                differences = [pair["difference"] for pair in pairs]
                if (
                    data["missing_metric_blocks"]
                    != data["not_applicable_metric_blocks"]
                    + data["unavailable_metric_blocks"]
                ):
                    raise ValueError(
                        f"{comparison['direction']} {metric} missing counts are inconsistent"
                    )
                if (
                    data["pair_count"]
                    + data["missing_metric_blocks"]
                    + data["ineligible_blocks"]
                    != cohort["block_count"]
                ):
                    raise ValueError(
                        f"{comparison['direction']} {metric} block denominator is inconsistent"
                    )
                if len(differences) != data["pair_count"]:
                    raise ValueError(
                        f"{comparison['direction']} {metric} pair count is inconsistent"
                    )
                blocks: set[str] = set()
                for pair in pairs:
                    if pair["block_id"] in blocks:
                        raise ValueError(
                            f"{comparison['direction']} {metric} repeats a block"
                        )
                    blocks.add(pair["block_id"])
                    high_run = runs.get(pair["high_run_id"])
                    low_run = runs.get(pair["low_run_id"])
                    if (
                        high_run is None
                        or low_run is None
                        or high_run["arm"] != high
                        or low_run["arm"] != low
                    ):
                        raise ValueError(
                            f"{comparison['direction']} {metric} has invalid run references"
                        )
                    if (
                        high_run["block_id"] != pair["block_id"]
                        or low_run["block_id"] != pair["block_id"]
                    ):
                        raise ValueError(
                            f"{comparison['direction']} {metric} crosses matched blocks"
                        )
                    if high_run["status"] != "valid" or low_run["status"] != "valid":
                        raise ValueError(
                            f"{comparison['direction']} {metric} includes an ineligible run"
                        )
                    high_value = high_run["metrics"][metric]["value"]
                    low_value = low_run["metrics"][metric]["value"]
                    if (
                        high_value is None
                        or low_value is None
                        or high_value - low_value != pair["difference"]
                    ):
                        raise ValueError(
                            f"{comparison['direction']} {metric} difference is inconsistent"
                        )
                if data["median_paired_difference"] != (
                    median(differences) if differences else None
                ):
                    raise ValueError(
                        f"{comparison['direction']} {metric} paired median is inconsistent"
                    )
                if data["minimum_paired_difference"] != (
                    min(differences) if differences else None
                ):
                    raise ValueError(
                        f"{comparison['direction']} {metric} paired minimum is inconsistent"
                    )
                if data["maximum_paired_difference"] != (
                    max(differences) if differences else None
                ):
                    raise ValueError(
                        f"{comparison['direction']} {metric} paired maximum is inconsistent"
                    )
                high_median = cohort["arm_summaries"][high]["distributions"][metric][
                    "median"
                ]
                low_median = cohort["arm_summaries"][low]["distributions"][metric][
                    "median"
                ]
                expected_independent = (
                    high_median - low_median
                    if high_median is not None and low_median is not None
                    else None
                )
                if data["independent_median_difference"] != expected_independent:
                    raise ValueError(
                        f"{comparison['direction']} {metric} independent median difference is inconsistent"
                    )
    if seen_runs != known_sources:
        raise ValueError("analytics report omits or adds source run results")


def aggregate_bundles(
    bundles: list[dict[str, Any]],
    *,
    reviews: list[dict[str, Any]] | None = None,
    include_defect_identities: bool = False,
) -> dict[str, Any]:
    """Validate, freshness-check, cohort and aggregate evaluator bundles."""
    if not bundles:
        raise ValueError("at least one input bundle is required")
    source_rows: list[dict[str, Any]] = []
    seen_benchmarks: set[str] = set()
    seen_runs: set[str] = set()
    cohorts: dict[str, dict[str, Any]] = {}
    for bundle in bundles:
        source_bundle = copy.deepcopy(bundle)
        # P1 aggregate_summary is a derived, fixed-five-block record; P3 owns a
        # versioned analytics artifact, so it is deliberately not an input.
        source_bundle.pop("aggregate_summary", None)
        validate_bundle(source_bundle, allow_partial_blocks=True)
        benchmark_id = bundle["benchmark_definition"]["record_id"]
        if benchmark_id in seen_benchmarks:
            raise ValueError(f"duplicate benchmark identity: {benchmark_id}")
        seen_benchmarks.add(benchmark_id)
        runs = {row["record_id"]: row for row in bundle["run_manifest"]}
        bundle_reviews = (
            [row for row in reviews if row["run_id"] in runs]
            if reviews is not None
            else None
        )
        configs = {row["record_id"]: row for row in bundle["arm_configuration"]}
        configs_by_arm: dict[str, dict[str, Any]] = {}
        for config in bundle["arm_configuration"]:
            previous = configs_by_arm.get(config["arm"])
            if previous is not None and {
                k: v for k, v in previous.items() if k != "record_id"
            } != {k: v for k, v in config.items() if k != "record_id"}:
                raise ValueError(
                    f"contradictory arm configurations for arm {config['arm']}; split configured cohorts into separate inputs"
                )
            configs_by_arm[config["arm"]] = config
        results_by_run: dict[str, dict[str, Any]] = {}
        for result in bundle.get("validated_run_result", []):
            validate_contract("validated_run_result", result)
            if result.get("contract_version") != "1.2.0":
                raise ValueError(
                    f"{result['record_id']} lacks v1.2 freshness provenance; re-export with the current evaluator"
                )
            run_id = result["run_id"]
            if run_id in seen_runs:
                raise ValueError(f"duplicate run identity: {run_id}")
            seen_runs.add(run_id)
            if run_id not in runs:
                raise ValueError(f"result {result['record_id']} has no source run")
            run = runs[run_id]
            if result["arm"] != run["arm"]:
                raise ValueError(f"{result['record_id']} arm disagrees with its run")
            recomputed = evaluate_run(bundle, run_id, bundle_reviews)
            if result != recomputed:
                raise ValueError(f"stale or inconsistent result for {run_id}")
            results_by_run[run_id] = result
        if set(results_by_run) != set(runs):
            missing = sorted(set(runs) - set(results_by_run))
            raise ValueError(
                f"every source run needs one validated result; missing={missing}"
            )

        blocks: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for run in runs.values():
            blocks[run["matched_block_id"]].append(run)
        for block_id, block_runs in blocks.items():
            arm_names = [run["arm"] for run in block_runs]
            if len(arm_names) != len(set(arm_names)):
                raise ValueError(
                    f"matched block {block_id} has ambiguous replacement runs"
                )
            if len(block_runs) > 3:
                raise ValueError(
                    f"matched block {block_id} has more than one result per arm"
                )
        grouped: dict[str, dict[str, Any]] = {}
        for run in runs.values():
            condition = _condition_key(bundle, run, configs_by_arm)
            cohort_id = "cohort-" + _digest(condition)[:16]
            group = grouped.setdefault(
                cohort_id,
                {
                    "conditions": condition,
                    "runs": [],
                    "blocks": defaultdict(dict),
                    "benchmark": bundle["benchmark_definition"],
                    "truth": bundle["evaluator_ground_truth"],
                },
            )
            if run["arm"] in group["blocks"][run["matched_block_id"]]:
                raise ValueError(
                    f"contradictory arm configuration in block {run['matched_block_id']}"
                )
            group["blocks"][run["matched_block_id"]][run["arm"]] = (
                run,
                results_by_run[run["record_id"]],
            )
            group["runs"].append(
                (
                    run,
                    results_by_run[run["record_id"]],
                    configs[run["arm_configuration_id"]],
                )
            )
        for cohort_id, group in grouped.items():
            if cohort_id in cohorts:
                raise ValueError(
                    f"duplicate cohort identity across input bundles: {cohort_id}"
                )
            cohorts[cohort_id] = group
        source_rows.append(
            {
                "benchmark_id": benchmark_id,
                "digest": _digest(source_bundle),
                "result_digests": {
                    run_id: _digest(result)
                    for run_id, result in sorted(results_by_run.items())
                },
                "fictional_data": bundle["evaluator_ground_truth"][
                    "storage_access_class"
                ]
                == "synthetic_fixture_only",
            }
        )

    output_cohorts = []
    for cohort_id, group in sorted(cohorts.items()):
        run_rows = sorted(
            group["runs"],
            key=lambda item: (
                item[0]["matched_block_id"],
                item[0]["arm"],
                item[0]["record_id"],
            ),
        )
        arm_summaries: dict[str, Any] = {}
        for arm in ARMS:
            members = [
                (run, result) for run, result, _config in run_rows if run["arm"] == arm
            ]
            distributions: dict[str, Any] = {}
            for metric in METRICS:
                values: list[int | float] = []
                missing_count = not_applicable = 0
                for _run, result in members:
                    value, reason = _value(result, metric)
                    if value is not None:
                        values.append(value)
                    elif reason and result[metric].get("status") == "not_applicable":
                        not_applicable += 1
                    else:
                        missing_count += 1
                score_count = None
                mean_value = None
                if metric == "evidence_quality":
                    score_count = sum(
                        result["evidence_quality_score_distribution"][str(score)]
                        for _run, result in members
                        for score in range(3)
                    )
                    score_total = sum(
                        score
                        * result["evidence_quality_score_distribution"][str(score)]
                        for _run, result in members
                        for score in range(3)
                    )
                    mean_value = score_total / score_count if score_count else None
                distributions[metric] = _distribution(
                    values,
                    missing_count,
                    not_applicable,
                    mean_value=mean_value,
                    mean_denominator=score_count,
                )
            arm_summaries[arm] = {
                "label": {"A": "Control", "B": "Skills Only", "C": "Full BugAtlas"}[
                    arm
                ],
                "run_count": len(members),
                "status_counts": dict(
                    sorted(
                        Counter(
                            result["run_status"] for _run, result in members
                        ).items()
                    )
                ),
                "distributions": distributions,
            }
        comparisons = []
        for high, low in COMPARISONS:
            metric_comparisons: dict[str, Any] = {}
            for metric in METRICS:
                differences = []
                missing_metric_blocks = 0
                not_applicable_metric_blocks = 0
                unavailable_metric_blocks = 0
                ineligible_blocks = 0
                for block_id, arm_map in sorted(group["blocks"].items()):
                    if high not in arm_map or low not in arm_map:
                        ineligible_blocks += 1
                        continue
                    high_run, high_result = arm_map[high]
                    low_run, low_result = arm_map[low]
                    if (
                        high_run["status"] != "completed"
                        or low_run["status"] != "completed"
                    ):
                        ineligible_blocks += 1
                        continue
                    high_value, _high_reason = _value(high_result, metric)
                    low_value, _low_reason = _value(low_result, metric)
                    if high_value is None or low_value is None:
                        missing_metric_blocks += 1
                        high_raw = high_result[metric]
                        low_raw = low_result[metric]
                        if (
                            isinstance(high_raw, dict)
                            and high_raw.get("status") == "not_applicable"
                        ) or (
                            isinstance(low_raw, dict)
                            and low_raw.get("status") == "not_applicable"
                        ):
                            not_applicable_metric_blocks += 1
                        else:
                            unavailable_metric_blocks += 1
                        continue
                    differences.append(
                        {
                            "block_id": block_id,
                            "high_run_id": high_run["record_id"],
                            "low_run_id": low_run["record_id"],
                            "difference": high_value - low_value,
                        }
                    )
                numbers = [row["difference"] for row in differences]
                metric_comparisons[metric] = {
                    "pair_count": len(differences),
                    "missing_metric_blocks": missing_metric_blocks,
                    "not_applicable_metric_blocks": not_applicable_metric_blocks,
                    "unavailable_metric_blocks": unavailable_metric_blocks,
                    "ineligible_blocks": ineligible_blocks,
                    "median_paired_difference": median(numbers) if numbers else None,
                    "minimum_paired_difference": min(numbers) if numbers else None,
                    "maximum_paired_difference": max(numbers) if numbers else None,
                    "pairs": differences,
                    "independent_median_difference": _median_difference(
                        arm_summaries[high]["distributions"][metric],
                        arm_summaries[low]["distributions"][metric],
                    ),
                }
            comparisons.append(
                {
                    "direction": f"{high} minus {low}",
                    "higher_arm": high,
                    "lower_arm": low,
                    "metrics": metric_comparisons,
                }
            )
        defect_analysis = _defect_analysis(run_rows, include_defect_identities)
        individual = []
        for run, result, _config in run_rows:
            metrics: dict[str, Any] = {}
            for metric in METRICS:
                value, reason = _value(result, metric)
                raw = result[metric]
                safe_reason = (
                    f"{raw['status']} measurement; source note withheld"
                    if reason and isinstance(raw, dict)
                    else None
                )
                metrics[metric] = {
                    "status": raw.get("status", "measured")
                    if isinstance(raw, dict)
                    else "measured",
                    "value": value,
                    "reason": safe_reason,
                    "reason_digest": _digest(reason) if reason else None,
                }
            individual.append(
                {
                    "run_id": run["record_id"],
                    "block_id": run["matched_block_id"],
                    "arm": run["arm"],
                    "status": result["run_status"],
                    "metrics": metrics,
                    "input_digests": result["input_digests"],
                    "result_digest": _digest(result),
                    "run_contract_version": run.get("contract_version", "1.0.0"),
                    "result_contract_version": result["contract_version"],
                    "evaluator_version": result["evaluator_version"],
                    "adjudication_revision": result["adjudication_revision"],
                    "protocol_revision": result["protocol_revision"],
                    "ground_truth_revision": result["ground_truth_revision"],
                }
            )
        deviations = sorted(
            {
                code
                for run, _result, _config in run_rows
                for code in run.get("invalid_reason_codes", [])
            }
            | {
                "Invalid run recorded; reason text withheld."
                for run, _result, _config in run_rows
                if run.get("status") == "invalid"
                and not run.get("invalid_reason_codes")
            }
            | {
                "Incomplete run recorded; reason text withheld."
                for run, _result, _config in run_rows
                if run.get("incomplete_reason", {}).get("status") == "measured"
            }
        )
        output_cohorts.append(
            {
                "cohort_id": cohort_id,
                "conditions": group["conditions"],
                "block_count": len(group["blocks"]),
                "planned_runs_per_arm": group["benchmark"]["formal_executions_per_arm"],
                "ground_truth_revision": group["truth"]["freeze_digest"],
                "arm_summaries": arm_summaries,
                "runs": individual,
                "comparisons": comparisons,
                "defect_discovery": defect_analysis,
                "limitations": [
                    "Descriptive sample only; no statistical power or population effect is implied.",
                    "Arm medians describe independent observations; paired medians are calculated from block-level differences.",
                    "Observed exclusive discovery is sample-specific and not causal evidence.",
                ],
                "protocol_deviations": deviations,
            }
        )
    source_rows.sort(key=lambda row: row["benchmark_id"])
    fictional = all(source["fictional_data"] for source in source_rows)
    report = {
        "record_type": "bugatlas_analytics_report",
        "schema_version": "1.0.0",
        "analytics_version": ANALYTICS_VERSION,
        "data_label": "FICTIONAL DATA — demonstration only; not actual agent performance."
        if fictional
        else None,
        "sources": source_rows,
        "aggregation_rules": {
            "pairing": "same matched_block_id; both source runs completed and result status valid; metric measured in both",
            "comparison_direction": "higher-named arm minus lower-named arm",
            "cohorting": "separate cohort per benchmark, protocol, app/data/environment/task and complete arm configuration signature",
            "median_difference": "median of individual paired differences; independent median difference is shown separately",
            "missing_data": "unavailable and not_applicable remain distinct; numeric zero remains measured",
            "metric_denominators": "each arm metric reports measured, missing/unavailable and not_applicable counts; evidence-quality mean denominator is scored findings",
            "exclusions": "incomplete, failed and invalid runs remain descriptive and are excluded from primary paired differences",
            "relative_changes": "not calculated; percentage change is undefined for zero or unavailable denominators",
            "token_estimation": "none",
            "pricing": "not estimated",
        },
        "cohorts": output_cohorts,
    }
    validate_analytics(report)
    return report


def _median_difference(left: dict[str, Any], right: dict[str, Any]) -> float | None:
    a, b = left["median"], right["median"]
    return a - b if a is not None and b is not None else None


def _defect_analysis(
    run_rows: list[tuple[dict[str, Any], dict[str, Any], dict[str, Any]]],
    include_ids: bool,
) -> dict[str, Any]:
    per_run: dict[str, set[str]] = {}
    known_per_run: dict[str, set[str]] = {}
    novel_per_run: dict[str, set[str]] = {}
    frequency: Counter[str] = Counter()
    arm_hits: dict[str, set[str]] = defaultdict(set)
    for run, result, _config in run_rows:
        ids = set(result["matched_known_defect_ids"]) | set(
            result["confirmed_novel_defect_ids"]
        )
        per_run[run["record_id"]] = ids
        known_per_run[run["record_id"]] = set(result["matched_known_defect_ids"])
        novel_per_run[run["record_id"]] = set(result["confirmed_novel_defect_ids"])
        frequency.update(ids)
        arm_hits[run["arm"]].update(ids)
    per_arm: dict[str, Any] = {}
    for arm in ARMS:
        rows = [(run, result) for run, result, _cfg in run_rows if run["arm"] == arm]
        summed = sum(result["unique_confirmed_defect_count"] for _run, result in rows)
        identities = (
            set().union(*(per_run[run["record_id"]] for run, _ in rows))
            if rows
            else set()
        )
        known = (
            set().union(*(known_per_run[run["record_id"]] for run, _ in rows))
            if rows
            else set()
        )
        novel = (
            set().union(*(novel_per_run[run["record_id"]] for run, _ in rows))
            if rows
            else set()
        )
        per_arm[arm] = {
            "unique_confirmed_per_run": {
                run["record_id"]: result["unique_confirmed_defect_count"]
                for run, result in rows
            },
            "sum_of_per_run_counts": summed,
            "cumulative_distinct_across_runs": len(identities),
            "cumulative_distinct_known_across_runs": len(known),
            "cumulative_distinct_novel_across_runs": len(novel),
        }
    defect_result: dict[str, Any] = {
        "per_arm": per_arm,
        "cumulative_is_distinct_not_sum": True,
        "identity_analysis_included": include_ids,
    }
    if include_ids:
        all_arms = set().union(*arm_hits.values())
        kinds = {
            defect_id: (
                "known"
                if any(defect_id in found for found in known_per_run.values())
                else "novel"
            )
            for defect_id in all_arms
        }
        defect_result["per_defect"] = [
            {
                "defect_id": defect_id,
                "kind": kinds[defect_id],
                "run_frequency": frequency[defect_id],
                "arms": [arm for arm in ARMS if defect_id in arm_hits[arm]],
                "discovered_in_multiple_arms": sum(
                    defect_id in arm_hits[arm] for arm in ARMS
                )
                > 1,
            }
            for defect_id in sorted(all_arms)
        ]
        defect_result["consistently_discovered"] = sorted(
            defect_id for defect_id in all_arms if frequency[defect_id] == len(run_rows)
        )
        defect_result["discovered_by_multiple_arms"] = sorted(
            defect_id
            for defect_id in all_arms
            if sum(defect_id in arm_hits[arm] for arm in ARMS) > 1
        )
        defect_result["arm_exclusive_in_observed_sample"] = {
            arm: sorted(
                defect_id
                for defect_id in arm_hits[arm]
                if all(
                    defect_id not in arm_hits[other] for other in ARMS if other != arm
                )
            )
            for arm in ARMS
        }
    return defect_result


def render_markdown(report: dict[str, Any]) -> str:
    validate_analytics(report)

    def md(value: Any) -> str:
        return html.escape(
            str(value)
            .replace("\\", "\\\\")
            .replace("|", "\\|")
            .replace("`", "\\`")
            .replace("\r", " ")
            .replace("\n", " "),
            quote=False,
        )

    lines = [
        "# BugAtlas benchmark analytics",
        "",
        "This report is descriptive. It does not establish statistical power, causal certainty, or general effectiveness.",
        "",
    ]
    if all(source.get("fictional_data") for source in report["sources"]):
        lines.insert(
            1, "**FICTIONAL DATA — demonstration only; not actual agent performance.**"
        )
    for cohort in report["cohorts"]:
        lines += [
            f"## Cohort `{md(cohort['cohort_id'])}`",
            "",
            f"Protocol `{md(cohort['conditions']['protocol_revision'])}`; application revision `{md(cohort['conditions']['application_revision'])}`; dataset `{md(cohort['conditions']['dataset_revision'])}`; task `{md(cohort['conditions']['task_revision'])}`. Ground-truth freeze `{md(cohort['ground_truth_revision'])}`.",
            "",
            "### Recorded execution configuration",
            "",
            "| Arm | Model | Client | Host digest | Browser tool | Skills / MCP |",
            "|---|---|---|---|---|---|",
        ]
        for arm in ARMS:
            config = cohort["conditions"]["arm_configurations"].get(arm)
            if config is None:
                lines.append(f"| {arm} | — | — | — | — | — |")
                continue
            skills = config["skills_revision"]
            mcp = config["bugatlas_mcp_version"]
            lines.append(
                f"| {arm} | {md(config['model'])} {md(config['model_version'])} | {md(config['agent_client'])} {md(config['agent_client_version'])} | {md(config['host_digest'])} | {md(config['browser_tool_version'])} | Skills {md(skills['status'])}; MCP {md(mcp['status'])} |"
            )
        lines += [
            "",
            "### Run status and arm distributions",
            "",
            "| Arm | Runs | Statuses | Unique confirmed median (min–max) |",
            "|---|---:|---|---:|",
        ]
        for arm in ARMS:
            summary = cohort["arm_summaries"][arm]
            d = summary["distributions"]["unique_confirmed_defect_count"]
            lines.append(
                f"| {arm} — {md(summary['label'])} | {summary['run_count']} | {md(json.dumps(summary['status_counts'], sort_keys=True))} | {d['median']} ({d['minimum']}–{d['maximum']}) |"
            )
        lines += [
            "",
            "### Arm metric distributions",
            "",
            "Each cell gives measured n and median (minimum–maximum). Evidence-quality means use scored findings as the denominator.",
            "",
            "| Metric | A | B | C |",
            "|---|---:|---:|---:|",
        ]
        for metric, label in METRICS.items():
            values = []
            for arm in ARMS:
                distribution = cohort["arm_summaries"][arm]["distributions"][metric]
                cell = (
                    f"n={distribution['n']}; {distribution['median']} "
                    f"({distribution['minimum']}–{distribution['maximum']})"
                )
                if metric == "evidence_quality":
                    cell += f"; mean={distribution['mean']} / {distribution['mean_denominator']} scored"
                values.append(md(cell))
            lines.append(f"| {label} | {values[0]} | {values[1]} | {values[2]} |")
        lines += [
            "",
            "### Matched comparisons",
            "",
            "Paired median is the median of block-level differences. The independent median difference is shown separately.",
            "",
            "| Direction | Metric | Pairs | Paired median (range) | Independent median difference |",
            "|---|---|---:|---:|---:|",
        ]
        for comparison in cohort["comparisons"]:
            for metric, value in comparison["metrics"].items():
                lines.append(
                    f"| {comparison['direction']} | {METRICS[metric]} | {value['pair_count']} | {value['median_paired_difference']} ({value['minimum_paired_difference']}–{value['maximum_paired_difference']}) | {value['independent_median_difference']} |"
                )
        lines += [
            "",
            "### Defect discovery and missing data",
            "",
            "| Arm | Sum of per-run unique counts | Cumulative distinct | Distinct known | Distinct novel |",
            "|---|---:|---:|---:|---:|",
        ]
        for arm in ARMS:
            defect = cohort["defect_discovery"]["per_arm"][arm]
            lines.append(
                f"| {arm} | {defect['sum_of_per_run_counts']} | {defect['cumulative_distinct_across_runs']} | {defect['cumulative_distinct_known_across_runs']} | {defect['cumulative_distinct_novel_across_runs']} |"
            )
        lines += [
            "",
            "| Metric | Missing/unavailable observations | Not applicable |",
            "|---|---:|---:|",
        ]
        for metric, label in METRICS.items():
            missing = sum(
                cohort["arm_summaries"][arm]["distributions"][metric]["missing"]
                for arm in ARMS
            )
            not_applicable = sum(
                cohort["arm_summaries"][arm]["distributions"][metric]["not_applicable"]
                for arm in ARMS
            )
            lines.append(f"| {label} | {missing} | {not_applicable} |")
        lines += [
            "",
            "### Missing data, deviations and limits",
            "",
            f"Protocol deviations: {html.escape('; '.join(cohort['protocol_deviations']) or 'None recorded')}.",
        ]
        for limitation in cohort["limitations"]:
            lines.append(f"- {limitation}")
        lines.append("")
    return "\n".join(lines)


def render_html(report: dict[str, Any]) -> str:
    validate_analytics(report)
    title = "BugAtlas benchmark analytics"
    body = [
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>BugAtlas benchmark analytics</title><style>body{font:16px system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;color:#182230}table{border-collapse:collapse;width:100%;margin:1rem 0 2rem}th,td{border:1px solid #ccd3dc;padding:.45rem;text-align:left}th{background:#eef2f7}svg{max-width:100%}.fictional{padding:1rem;background:#fff2cc;font-weight:bold}small{color:#536273}</style><body>',
        f"<h1>{html.escape(title)}</h1>",
    ]
    if all(source.get("fictional_data") for source in report["sources"]):
        body.append(
            '<p class="fictional">FICTIONAL DATA — demonstration only; not actual agent performance.</p>'
        )
    for cohort in report["cohorts"]:
        cond = cohort["conditions"]
        body.append(
            f"<section><h2>Cohort {html.escape(cohort['cohort_id'])}</h2><p>Protocol {html.escape(str(cond['protocol_revision']))}; application {html.escape(str(cond['application_revision']))}; dataset {html.escape(str(cond['dataset_revision']))}; task {html.escape(str(cond['task_revision']))}; ground-truth freeze {html.escape(str(cohort['ground_truth_revision']))}.</p>"
        )
        body.append(
            "<h3>Experimental arm configurations</h3><table><thead><tr><th>Arm</th><th>Model revision</th><th>Reasoning effort</th><th>Agent client</th><th>Client version</th><th>Host digest</th><th>Browser tool</th><th>Skills revision</th><th>BugAtlas MCP revision</th></tr></thead><tbody>"
        )
        for arm in ARMS:
            config = cond["arm_configurations"].get(arm)
            if config is None:
                body.append(
                    f'<tr><td>{arm}</td><td colspan="8">No configured arm in this cohort</td></tr>'
                )
                continue
            skills = config["skills_revision"]
            mcp = config["bugatlas_mcp_version"]
            cells = (
                arm,
                f"{config['model']} {config['model_version']}",
                config["reasoning_effort"],
                config["agent_client"],
                config["agent_client_version"],
                config["host_digest"],
                config["browser_tool_version"],
                f"{skills['status']}: {skills['value']}",
                f"{mcp['status']}: {mcp['value']}",
            )
            body.append(
                "<tr>"
                + "".join(f"<td>{html.escape(str(value))}</td>" for value in cells)
                + "</tr>"
            )
        body.append("</tbody></table>")
        body.append(
            "<h3>Run status and distributions</h3><table><thead><tr><th>Arm</th><th>Runs</th><th>Statuses</th><th>Unique confirmed median (range)</th></tr></thead><tbody>"
        )
        for arm in ARMS:
            s = cohort["arm_summaries"][arm]
            d = s["distributions"]["unique_confirmed_defect_count"]
            body.append(
                f"<tr><td>{arm} — {html.escape(s['label'])}</td><td>{s['run_count']}</td><td>{html.escape(json.dumps(s['status_counts'], sort_keys=True))}</td><td>{d['median']} ({d['minimum']}–{d['maximum']})</td></tr>"
            )
        body.append(
            '</tbody></table><h3>Median unique confirmed defects</h3><svg role="img" aria-label="Median confirmed defects by arm" viewBox="0 0 700 150" xmlns="http://www.w3.org/2000/svg"><title>Median unique confirmed defects by arm</title>'
        )
        chart_max = max(
            (
                cohort["arm_summaries"][arm]["distributions"][
                    "unique_confirmed_defect_count"
                ]["maximum"]
                or 0
                for arm in ARMS
            ),
            default=0,
        )
        for index, arm in enumerate(ARMS):
            value = cohort["arm_summaries"][arm]["distributions"][
                "unique_confirmed_defect_count"
            ]["median"]
            width = (
                0 if value is None or chart_max == 0 else round(500 * value / chart_max)
            )
            y = 24 + index * 40
            body.append(
                f'<text x="4" y="{y + 15}">{arm}</text><rect x="45" y="{y}" width="{width}" height="22" fill="#2463a6"/><text x="{52 + width}" y="{y + 16}">{html.escape(str(value))}</text>'
            )
        body.append(
            "</svg><h3>Matched differences</h3><table><thead><tr><th>Direction</th><th>Metric</th><th>Eligible pairs</th><th>Paired median (range)</th><th>Independent median difference</th></tr></thead><tbody>"
        )
        for comp in cohort["comparisons"]:
            for metric, data in comp["metrics"].items():
                body.append(
                    f"<tr><td>{html.escape(comp['direction'])}</td><td>{html.escape(METRICS[metric])}</td><td>{data['pair_count']}</td><td>{data['median_paired_difference']} ({data['minimum_paired_difference']}–{data['maximum_paired_difference']})</td><td>{data['independent_median_difference']}</td></tr>"
                )
        body.append(
            "</tbody></table><h3>Arm-level metric distributions</h3><table><thead><tr><th>Arm</th><th>Metric</th><th>Measured n</th><th>Missing</th><th>Not applicable</th><th>Median</th><th>Minimum</th><th>Maximum</th><th>Mean (where defined)</th><th>Mean denominator</th></tr></thead><tbody>"
        )
        for arm in ARMS:
            for metric, distribution in cohort["arm_summaries"][arm][
                "distributions"
            ].items():
                body.append(
                    "<tr>"
                    + "".join(
                        f"<td>{html.escape(str(value))}</td>"
                        for value in (
                            arm,
                            METRICS[metric],
                            distribution["n"],
                            distribution["missing"],
                            distribution["not_applicable"],
                            distribution["median"],
                            distribution["minimum"],
                            distribution["maximum"],
                            distribution["mean"],
                            distribution["mean_denominator"],
                        )
                    )
                    + "</tr>"
                )
        body.append(
            "</tbody></table><h3>Individual run results</h3><table><thead><tr><th>Run</th><th>Block</th><th>Arm</th><th>Status</th><th>All metric values and availability</th></tr></thead><tbody>"
        )
        for run in cohort["runs"]:
            body.append(
                "<tr>"
                + "".join(
                    f"<td>{html.escape(str(value))}</td>"
                    for value in (
                        run["run_id"],
                        run["block_id"],
                        run["arm"],
                        run["status"],
                    )
                )
                + "<td><pre>"
                + html.escape(json.dumps(run["metrics"], sort_keys=True))
                + "</pre></td></tr>"
            )
        body.append(
            "</tbody></table><h3>Defect discovery</h3><pre>"
            + html.escape(
                json.dumps(cohort["defect_discovery"], indent=2, sort_keys=True)
            )
            + "</pre><h3>Missing data and protocol deviations</h3><p>Missing measurements are preserved per metric and run in the JSON source.</p><p>"
            + html.escape("; ".join(cohort["protocol_deviations"]) or "None recorded")
            + "</p><ul>"
            + "".join(f"<li>{html.escape(item)}</li>" for item in cohort["limitations"])
            + "</ul></section>"
        )
    body.append("</body></html>")
    return "\n".join(body)


def render_csv(report: dict[str, Any]) -> str:
    """Export documented run-level and paired-comparison rows safely for spreadsheets."""
    validate_analytics(report)
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        [
            "data_label",
            "table",
            "cohort_id",
            "run_id",
            "block_id",
            "arm",
            "status",
            "metric",
            "value",
            "measurement_status",
            "reason",
            "direction",
            "pair_count",
            "paired_difference",
            "median_paired_difference",
            "minimum_paired_difference",
            "maximum_paired_difference",
            "independent_median_difference",
        ]
    )
    label = report["data_label"] or ""

    def safe(row: list[Any]) -> list[Any]:
        result: list[Any] = []
        for item in row:
            if not isinstance(item, str):
                result.append(item)
                continue
            first = item.lstrip(" \t\r\n")
            formula_like = first.startswith(("=", "+", "@")) or (
                first.startswith("-") and not re.fullmatch(r"-\d+(?:\.\d+)?", first)
            )
            leading_control = item.startswith(("\t", "\r", "\n"))
            result.append("'" + item if formula_like or leading_control else item)
        return result

    for cohort in report["cohorts"]:
        for run in cohort["runs"]:
            for metric, value in run["metrics"].items():
                writer.writerow(
                    safe(
                        [
                            label,
                            "run",
                            cohort["cohort_id"],
                            run["run_id"],
                            run["block_id"],
                            run["arm"],
                            run["status"],
                            metric,
                            value["value"],
                            value["status"],
                            value["reason"],
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                        ]
                    )
                )
        for comparison in cohort["comparisons"]:
            for metric, data in comparison["metrics"].items():
                if not data["pairs"]:
                    writer.writerow(
                        safe(
                            [
                                label,
                                "comparison",
                                cohort["cohort_id"],
                                "",
                                "",
                                "",
                                "",
                                metric,
                                "",
                                "",
                                "",
                                comparison["direction"],
                                data["pair_count"],
                                "",
                                data["median_paired_difference"],
                                data["minimum_paired_difference"],
                                data["maximum_paired_difference"],
                                data["independent_median_difference"],
                            ]
                        )
                    )
                for pair in data["pairs"]:
                    writer.writerow(
                        safe(
                            [
                                label,
                                "comparison",
                                cohort["cohort_id"],
                                pair["high_run_id"] + " vs " + pair["low_run_id"],
                                pair["block_id"],
                                "",
                                "",
                                metric,
                                "",
                                "",
                                "",
                                comparison["direction"],
                                data["pair_count"],
                                pair["difference"],
                                data["median_paired_difference"],
                                data["minimum_paired_difference"],
                                data["maximum_paired_difference"],
                                data["independent_median_difference"],
                            ]
                        )
                    )
    return stream.getvalue()
