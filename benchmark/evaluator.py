"""Deterministic benchmark evaluation over reviewed fictional or approved records.

This package is local preparation tooling. It never decides whether a claim is a
defect: counts come exclusively from explicit adjudication records.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from statistics import mean, median
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker  # type: ignore[import-untyped]

from .validate import validate_bundle, validate_contract

EVALUATOR_VERSION = "1.1.0"
REVIEW_SCHEMA = json.loads(
    (Path(__file__).parent / "schemas" / "reviewer-ledger.v1.schema.json").read_text(
        encoding="utf-8"
    )
)
DECISIONS = {
    "confirmed_known",
    "confirmed_novel",
    "false_positive",
    "inconclusive",
    "duplicate_finding",
}


def _canonical(value: Any) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def _digest(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _measured(value: float, source: str) -> dict[str, Any]:
    return {"status": "measured", "value": value, "source": source}


def _missing(status: str, reason: str) -> dict[str, Any]:
    return {"status": status, "value": None, "reason": reason}


def _reference(status: str, value: str | None, text: str) -> dict[str, Any]:
    return (
        {"status": "measured", "value": value, "source": text}
        if status == "measured"
        else {"status": status, "value": None, "reason": text}
    )


def validate_adjudications(
    bundle: dict[str, Any], reviews: list[dict[str, Any]] | None = None
) -> None:
    """Validate collection and final decisions, optionally with the reviewer ledger."""
    candidate = copy.deepcopy(bundle)
    candidate["validated_run_result"] = []
    candidate["aggregate_summary"] = []
    validate_bundle(candidate, allow_partial_blocks=True)

    findings = {row["record_id"]: row for row in bundle.get("submitted_finding", [])}
    runs = {row["record_id"]: row for row in bundle.get("run_manifest", [])}
    decisions = bundle.get("adjudication_decision", [])
    decision_for_finding: dict[str, dict[str, Any]] = {}
    for row in decisions:
        if row["finding_id"] in decision_for_finding:
            raise ValueError(f"finding {row['finding_id']} has multiple adjudications")
        decision_for_finding[row["finding_id"]] = row
    missing = sorted(set(findings) - set(decision_for_finding))
    extra = sorted(set(decision_for_finding) - set(findings))
    if missing or extra:
        raise ValueError(
            f"every submitted finding needs exactly one adjudication; missing={missing}, extra={extra}"
        )

    if reviews is None:
        embedded = bundle.get("reviewer_ledger")
        reviews = embedded if isinstance(embedded, list) else None
    if reviews is None:
        if findings:
            raise ValueError(
                "final evaluation requires the independent reviewer ledger"
            )
        return
    evidence = {row["record_id"]: row for row in bundle.get("evidence_record", [])}
    seen_review_ids: set[str] = set()
    by_finding: dict[str, list[dict[str, Any]]] = defaultdict(list)
    reviews_by_id: dict[str, dict[str, Any]] = {}
    for review in reviews:
        _validate_review_shape(review)
        if review["record_id"] in seen_review_ids:
            raise ValueError(f"duplicate reviewer record_id: {review['record_id']}")
        seen_review_ids.add(review["record_id"])
        reviews_by_id[review["record_id"]] = review
        finding = findings.get(review["finding_id"])
        if finding is None:
            raise ValueError(
                f"review references unknown finding {review['finding_id']}"
            )
        if finding["run_id"] != review["run_id"] or review["run_id"] not in runs:
            raise ValueError(
                f"{review['record_id']} references a finding from another run"
            )
        for evidence_id in review["evidence_ids"]:
            item = evidence.get(evidence_id)
            if item is None or item["run_id"] != review["run_id"]:
                raise ValueError(
                    f"{review['record_id']} references missing or cross-run evidence {evidence_id}"
                )
        by_finding[review["finding_id"]].append(review)

    superseded: set[str] = set()
    for review in reviews:
        prior_id = review.get("supersedes_record_id")
        if prior_id is None:
            continue
        prior = reviews_by_id.get(prior_id)
        if prior is None or prior_id == review["record_id"]:
            raise ValueError(
                f"{review['record_id']} has an invalid supersedes reference"
            )
        if (prior["finding_id"], prior["reviewer_id"], prior["run_id"]) != (
            review["finding_id"],
            review["reviewer_id"],
            review["run_id"],
        ):
            raise ValueError(
                f"{review['record_id']} supersedes another reviewer's record"
            )
        if prior_id in superseded:
            raise ValueError(f"review record {prior_id} is superseded more than once")
        superseded.add(prior_id)
    for review in reviews:
        seen_chain = {review["record_id"]}
        prior_id = review.get("supersedes_record_id")
        while prior_id is not None:
            if prior_id in seen_chain:
                raise ValueError(
                    f"review ledger contains a correction cycle at {prior_id}"
                )
            seen_chain.add(prior_id)
            prior_id = reviews_by_id[prior_id].get("supersedes_record_id")
    for finding_id in list(by_finding):
        by_finding[finding_id] = [
            row for row in by_finding[finding_id] if row["record_id"] not in superseded
        ]

    if set(by_finding) != set(findings):
        missing_reviews = sorted(set(findings) - set(by_finding))
        raise ValueError(f"review ledger missing findings: {missing_reviews}")
    for finding_id, finding_reviews in by_finding.items():
        if len(finding_reviews) < 2:
            raise ValueError(f"{finding_id} needs two independent reviewer decisions")
        reviewer_ids = [row["reviewer_id"] for row in finding_reviews]
        if len(set(reviewer_ids)) != len(reviewer_ids):
            raise ValueError(f"{finding_id} has repeated independent reviewer IDs")
        final = decision_for_finding[finding_id]
        if not set(final["reviewer_ids"]) <= set(reviewer_ids):
            raise ValueError(
                f"{finding_id} reviewer IDs disagree with final adjudication"
            )
        initial_reviews = [
            row
            for row in finding_reviews
            if row["reviewer_id"] in final["reviewer_ids"]
        ]
        if len(initial_reviews) < 2 or len(initial_reviews) != len(
            final["reviewer_ids"]
        ):
            raise ValueError(f"{finding_id} needs two independent initial reviewers")
        outcomes = {row["decision"] for row in initial_reviews}
        disagreed = len(outcomes) > 1
        if final["reviewer_disagreement"] != disagreed:
            raise ValueError(
                f"{finding_id} disagreement flag conflicts with reviewer ledger"
            )
        if disagreed:
            if final["resolved_by"]["status"] != "measured":
                raise ValueError(f"{finding_id} disagreement lacks a resolver")
            resolver_id = final["resolved_by"]["value"]
            resolver_reviews = [
                row for row in finding_reviews if row["reviewer_id"] == resolver_id
            ]
            if (
                resolver_id in final["reviewer_ids"]
                or len(resolver_reviews) != 1
                or resolver_reviews[0]["decision"] != final["decision"]
            ):
                raise ValueError(
                    f"{finding_id} disagreement lacks a distinct third-reviewer decision"
                )
        elif final["decision"] not in outcomes:
            raise ValueError(
                f"{finding_id} final decision conflicts with independent reviews"
            )
        elif len(finding_reviews) != len(initial_reviews):
            raise ValueError(f"{finding_id} has an unexpected extra reviewer record")


def _validate_review_shape(row: dict[str, Any]) -> None:
    errors = sorted(
        Draft202012Validator(REVIEW_SCHEMA, format_checker=FormatChecker()).iter_errors(
            [row]
        ),
        key=lambda error: list(error.path),
    )
    if errors:
        raise ValueError(f"invalid reviewer ledger entry: {errors[0].message}")


def evaluate_run(
    bundle: dict[str, Any], run_id: str, reviews: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    """Build and cross-validate one deterministic result from an explicit run ID."""
    validate_adjudications(bundle, reviews)
    ledger = reviews if reviews is not None else bundle.get("reviewer_ledger", [])
    runs = {row["record_id"]: row for row in bundle.get("run_manifest", [])}
    run = runs.get(run_id)
    if run is None:
        raise ValueError(f"unknown run: {run_id}")
    benchmark = bundle["benchmark_definition"]
    truth = bundle["evaluator_ground_truth"]
    environment = next(
        row
        for row in bundle["application_environment"]
        if row["record_id"] == run["environment_id"]
    )
    arm_configuration = next(
        row
        for row in bundle["arm_configuration"]
        if row["record_id"] == run["arm_configuration_id"]
    )
    findings = [
        row for row in bundle.get("submitted_finding", []) if row["run_id"] == run_id
    ]
    decisions = [
        row
        for row in bundle.get("adjudication_decision", [])
        if row["run_id"] == run_id
    ]
    investigations = [
        row for row in bundle.get("investigation_record", []) if row["run_id"] == run_id
    ]
    reports = {row["record_id"]: row for row in bundle.get("raw_agent_report", [])}
    evidence = [
        row for row in bundle.get("evidence_record", []) if row["run_id"] == run_id
    ]

    known = sorted(
        {
            row["matched_defect_id"]["value"]
            for row in decisions
            if row["decision"] == "confirmed_known"
        }
    )
    novel = sorted(
        {
            row["novel_defect_id"]["value"]
            for row in decisions
            if row["decision"] == "confirmed_novel"
        }
    )
    confirmed_findings = sorted(
        row["finding_id"]
        for row in decisions
        if row["decision"] in {"confirmed_known", "confirmed_novel"}
    )
    false_positive = sum(row["decision"] == "false_positive" for row in decisions)
    inconclusive = sum(row["decision"] == "inconclusive" for row in decisions)
    duplicates = sum(row["decision"] == "duplicate_finding" for row in decisions)
    unique_defects = len(known) + len(novel)
    if set(known) & set(novel):
        raise ValueError(
            "a defect identity cannot be both known and novel within one run"
        )
    eligible = {row["defect_id"] for row in truth["eligible_defects"]}
    total_conclusive = unique_defects + false_positive

    if eligible:
        recall = _measured(
            len(known) / len(eligible),
            f"{len(known)} of {len(eligible)} eligible frozen known defects",
        )
    else:
        recall = _missing(
            "not_applicable", "No eligible known defects in frozen ground truth."
        )
    precision = (
        _measured(
            unique_defects / total_conclusive,
            f"{unique_defects} confirmed / {total_conclusive} conclusive defect groups",
        )
        if total_conclusive
        else _missing("not_applicable", "No conclusive finding groups.")
    )
    calls = run["browser_calls"]
    defect_rate = (
        _measured(
            100 * unique_defects / calls["value"],
            f"{unique_defects} unique confirmed defects / {calls['value']} browser calls",
        )
        if calls["status"] == "measured" and calls["value"] > 0
        else _missing("not_applicable", "Browser-call denominator is zero.")
        if calls["status"] == "measured"
        else _missing(
            "unavailable", calls.get("reason", "Browser-call telemetry unavailable.")
        )
    )
    duplicate_rate = (
        _measured(
            duplicates / len(findings),
            f"{duplicates} duplicate findings / {len(findings)} submitted findings",
        )
        if findings
        else _missing("not_applicable", "No submitted findings.")
    )
    executed = [row for row in investigations if row["executed"]]
    depths = [len(row["executed_steps"]) for row in executed]
    variation_signatures = sorted(
        {row["actual_variation_signature"] for row in executed}
    )
    relationship_ids = sorted({r for row in executed for r in row["relationship_ids"]})
    quality_scores = [
        row["evidence_quality_score"]["value"]
        for row in decisions
        if row["evidence_quality_score"]["status"] == "measured"
    ]
    quality_distribution = {
        str(score): quality_scores.count(score) for score in range(3)
    }
    if quality_scores:
        evidence_quality = _measured(
            mean(quality_scores),
            f"mean of {len(quality_scores)} reviewer scores on the 0-2 rubric",
        )
    elif decisions:
        evidence_quality = _missing(
            "unavailable",
            "Findings were reviewed but no evidence quality scores were captured.",
        )
    else:
        evidence_quality = _missing(
            "not_applicable", "No findings were submitted for review."
        )

    status = {
        "completed": "valid",
        "incomplete": "incomplete",
        "invalid": "invalid",
        "failed": "failed",
    }[run["status"]]
    raw_report = reports[run["raw_report_id"]]
    digests = {
        "run_manifest": _digest(run),
        "benchmark_definition": _digest(benchmark),
        "application_environment": _digest(environment),
        "arm_configuration": _digest(arm_configuration),
        "raw_report": _digest(raw_report),
        "findings": _digest(sorted(findings, key=lambda row: row["record_id"])),
        "evidence": _digest(sorted(evidence, key=lambda row: row["record_id"])),
        "adjudications": _digest(sorted(decisions, key=lambda row: row["record_id"])),
        "reviewer_ledger": _digest(
            sorted(
                (row for row in ledger if row["run_id"] == run_id),
                key=lambda row: row["record_id"],
            )
        ),
        "investigations": _digest(
            sorted(investigations, key=lambda row: row["record_id"])
        ),
        "ground_truth": _digest(truth),
    }
    depth_metric = (
        _measured(
            median(depths),
            f"median evidence-linked executed steps across {len(depths)} investigations",
        )
        if depths
        else _missing("not_applicable", "No executed investigations.")
    )
    inventory = _missing(
        "unavailable",
        "No independent inventory of all identified functional relationships is present.",
    )
    source_record = run["token_measurement_source"]
    token_source = (
        source_record
        if source_record["status"] != "measured"
        else _reference(
            "measured",
            source_record["value"],
            source_record.get("source", "Recorded token meter."),
        )
    )
    if (
        run["token_count"]["status"] == "measured"
        and source_record["status"] != "measured"
    ):
        raise ValueError(
            "measured token count requires a reliable token measurement source"
        )
    result: dict[str, Any] = {
        "record_type": "validated_run_result",
        "contract_version": "1.2.0",
        "record_id": f"result:{run_id}",
        "run_id": run_id,
        "arm": run["arm"],
        "run_status": status,
        "confirmed_finding_ids": confirmed_findings,
        "matched_known_defect_ids": known,
        "false_positive_count": false_positive,
        "inconclusive_count": inconclusive,
        "novel_confirmed_count": len(novel),
        "duplicate_finding_count": duplicates,
        "known_defect_recall": recall,
        "precision_conclusive": precision,
        "defects_per_100_browser_calls": defect_rate,
        "actual_variation_diversity": len(variation_signatures),
        "investigation_depth": depth_metric,
        "evidence_quality": evidence_quality,
        "functional_relationship_exploration": _measured(
            len(relationship_ids),
            "distinct relationship IDs on executed investigations",
        ),
        "browser_calls": run["browser_calls"],
        "bugatlas_calls": run["bugatlas_calls"],
        "rejected_calls": run["rejected_browser_calls"],
        "execution_seconds": run["execution_seconds"],
        "token_count": run["token_count"],
        "adjudication_record_ids": sorted(row["record_id"] for row in decisions),
        "missing_data_notes": [],
        "unique_confirmed_defect_count": unique_defects,
        "rejected_browser_calls": run["rejected_browser_calls"],
        "rejected_bugatlas_calls": run["rejected_bugatlas_calls"],
        "evidence_quality_scored_count": len(quality_scores),
        "evidence_quality_score_distribution": quality_distribution,
        "confirmed_novel_defect_ids": novel,
        "evaluator_version": EVALUATOR_VERSION,
        "protocol_revision": benchmark["protocol_revision"],
        "ground_truth_revision": truth["freeze_digest"],
        "adjudication_revision": _digest(
            {
                "adjudications": digests["adjudications"],
                "reviewer_ledger": digests["reviewer_ledger"],
            }
        ),
        "input_digests": digests,
        "duplicate_finding_rate": duplicate_rate,
        "executed_investigation_count": len(executed),
        "investigation_depth_range": {
            "minimum": min(depths, default=0),
            "maximum": max(depths, default=0),
        },
        "actual_variation_signatures": variation_signatures,
        "relationship_inventory_count": inventory,
        "relationship_test_rate": _missing(
            "unavailable", "Relationship denominator is unavailable."
        ),
        "token_measurement_source": token_source,
        "calculation_warnings": [],
    }
    if calls["status"] != "measured":
        result["missing_data_notes"].append(
            "Browser call count unavailable; call-based rate is unavailable."
        )
    if run["token_count"]["status"] != "measured":
        result["missing_data_notes"].append(
            "Reliable token consumption is unavailable."
        )
    if not executed:
        result["missing_data_notes"].append("No executed investigations were recorded.")

    previous = next(
        (
            row
            for row in bundle.get("validated_run_result", [])
            if row.get("run_id") == run_id and row.get("contract_version") == "1.2.0"
        ),
        None,
    )
    if previous is not None:
        if previous.get("input_digests") != digests:
            raise ValueError(
                f"inputs for {run_id} changed since its prior validated result; preserve the earlier result and append a new adjudication revision"
            )
        if previous != result:
            raise ValueError(
                f"prior validated result for {run_id} is inconsistent with deterministic recalculation"
            )

    validate_contract("validated_run_result", result)
    candidate = copy.deepcopy(bundle)
    candidate["validated_run_result"] = [result]
    candidate["aggregate_summary"] = []
    validate_bundle(candidate, allow_partial_blocks=True)
    return result


_SENSITIVE_TEXT_KEYS = {
    "label",
    "model",
    "model_version",
    "host",
    "agent_session_id",
    "bugatlas_session",
    "arm",
    "arm_configuration_id",
    "bugatlas_calls",
    "bugatlas_mcp_version",
}


def prepare_review_export(
    bundle: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Create a practical blind-review export and a separate restricted join map."""
    candidate = copy.deepcopy(bundle)
    candidate["validated_run_result"] = []
    candidate["aggregate_summary"] = []
    validate_bundle(candidate, allow_partial_blocks=True)
    join: dict[str, Any] = {"mapping": []}
    run_map: dict[str, str] = {}
    finding_map: dict[str, str] = {}
    for run in sorted(bundle["run_manifest"], key=lambda row: row["record_id"]):
        opaque = "R-" + hashlib.sha256(run["record_id"].encode()).hexdigest()[:12]
        run_map[run["record_id"]] = opaque
        join["mapping"].append(
            {
                "opaque_run_id": opaque,
                "source_run_id": run["record_id"],
                "arm": run["arm"],
            }
        )
    for finding in sorted(
        bundle.get("submitted_finding", []), key=lambda row: row["record_id"]
    ):
        opaque = "F-" + hashlib.sha256(finding["record_id"].encode()).hexdigest()[:12]
        finding_map[finding["record_id"]] = opaque
        join["mapping"].append(
            {
                "opaque_finding_id": opaque,
                "source_finding_id": finding["record_id"],
                "source_run_id": finding["run_id"],
            }
        )
    redact_values: set[str] = set()
    for arm in bundle.get("arm_configuration", []):
        for key in (
            "label",
            "model",
            "model_version",
            "host",
            "bugatlas_mcp_version",
            "skills_revision",
        ):
            value = arm.get(key)
            if isinstance(value, str) and value:
                redact_values.add(value)
        redact_values.add(arm["arm"])
    for run in bundle["run_manifest"]:
        redact_values.update(
            str(run.get(key, "")) for key in ("agent_session_id", "bugatlas_session")
        )
    artifact_map: dict[str, str] = {}
    digest_map: dict[str, str] = {}
    for item in bundle.get("evidence_record", []):
        handle = item.get("artifact_reference", {}).get("value")
        if isinstance(handle, str):
            opaque = "ART-" + hashlib.sha256(handle.encode()).hexdigest()[:12]
            artifact_map[handle] = opaque
            join["mapping"].append(
                {
                    "opaque_artifact_id": opaque,
                    "source_artifact_handle": handle,
                    "source_run_id": item["run_id"],
                }
            )
        digest = item.get("integrity_digest", {}).get("value")
        if isinstance(digest, str):
            opaque = "DIG-" + hashlib.sha256(digest.encode()).hexdigest()[:12]
            digest_map[digest] = opaque
            join["mapping"].append(
                {
                    "opaque_digest_id": opaque,
                    "source_integrity_digest": digest,
                    "source_run_id": item["run_id"],
                }
            )
    variation_map: dict[str, str] = {}
    for investigation in bundle.get("investigation_record", []):
        signature = investigation["actual_variation_signature"]
        if signature not in variation_map:
            opaque = "V-" + hashlib.sha256(signature.encode()).hexdigest()[:12]
            variation_map[signature] = opaque
            join["mapping"].append(
                {
                    "opaque_variation_id": opaque,
                    "source_variation_signature": signature,
                    "source_run_id": investigation["run_id"],
                }
            )
    all_ids_set = {
        row["record_id"]
        for key in ("evidence_record", "investigation_record")
        for row in bundle.get(key, [])
    }
    all_ids_set.update(
        step["step_id"]
        for row in bundle.get("investigation_record", [])
        for step in row["executed_steps"]
    )
    all_ids = sorted(all_ids_set)
    evidence_map = {
        source: "E-" + hashlib.sha256(source.encode()).hexdigest()[:12]
        for source in all_ids
    }
    for item in bundle.get("evidence_record", []):
        join["mapping"].append(
            {
                "opaque_evidence_id": evidence_map[item["record_id"]],
                "source_evidence_id": item["record_id"],
                "source_run_id": item["run_id"],
            }
        )
    opaque_text_map = {
        **run_map,
        **finding_map,
        **evidence_map,
        **artifact_map,
        **digest_map,
        **variation_map,
    }
    opaque_patterns = [
        (re.compile(re.escape(source)), opaque)
        for source, opaque in sorted(
            opaque_text_map.items(), key=lambda entry: len(entry[0]), reverse=True
        )
    ]
    redact_patterns = [
        (re.compile(re.escape(value), re.IGNORECASE), "[redacted]")
        for value in sorted(
            redact_values
            | {"BugAtlas MCP", "BugAtlas", "Full BugAtlas", "Skills Only", "Control"},
            key=len,
            reverse=True,
        )
        if len(value) > 1
    ]

    def scrub(value: Any, key: str = "") -> Any:
        if key in _SENSITIVE_TEXT_KEYS:
            return None
        if isinstance(value, dict):
            return {
                k: scrub(v, k)
                for k, v in value.items()
                if k not in _SENSITIVE_TEXT_KEYS
            }
        if isinstance(value, list):
            return [scrub(item) for item in value]
        if isinstance(value, str):
            if value in opaque_text_map:
                return opaque_text_map[value]
            for pattern, replacement in opaque_patterns + redact_patterns:
                value = pattern.sub(replacement, value)
            return value
        return value

    export: dict[str, Any] = {
        "export_version": "1.0.0",
        "blinding_notice": "Structured arm and model fields are removed. Free text and evidence may still reveal the experimental arm; reviewers must record blinding limitations.",
        "runs": [],
        "findings": [],
        "investigations": [],
        "evidence": [],
    }
    for report in bundle.get("raw_agent_report", []):
        run_id = report["run_id"]
        export["runs"].append(
            {
                "opaque_run_id": run_map[run_id],
                "report": scrub(report.get("report_text", "")),
                "limitations_reported": scrub(report.get("limitations_reported", [])),
                "scope_deviations_reported": scrub(
                    report.get("scope_deviations_reported", [])
                ),
            }
        )
    for finding in bundle.get("submitted_finding", []):
        export["findings"].append(
            {
                "opaque_run_id": run_map[finding["run_id"]],
                "opaque_finding_id": finding_map[finding["record_id"]],
                "finding": scrub(
                    {
                        k: v
                        for k, v in finding.items()
                        if k not in {"record_id", "run_id"}
                    }
                ),
            }
        )
    for investigation in bundle.get("investigation_record", []):
        export["investigations"].append(
            {
                "opaque_run_id": run_map[investigation["run_id"]],
                "investigation": scrub(
                    {
                        k: v
                        for k, v in investigation.items()
                        if k not in {"record_id", "run_id"}
                    }
                ),
            }
        )
    for item in bundle.get("evidence_record", []):
        export["evidence"].append(
            {
                "opaque_run_id": run_map[item["run_id"]],
                "opaque_evidence_id": evidence_map[item["record_id"]],
                "evidence": scrub(
                    {k: v for k, v in item.items() if k not in {"record_id", "run_id"}}
                ),
            }
        )
    return export, join


def map_review_ledger(
    reviews: list[dict[str, Any]], join_map: dict[str, Any]
) -> list[dict[str, Any]]:
    """Resolve opaque reviewer references using the custodian-only join map."""
    mappings = join_map.get("mapping")
    if not isinstance(mappings, list):
        raise TypeError("join map has no mapping array")
    runs = {
        row["opaque_run_id"]: row["source_run_id"]
        for row in mappings
        if "opaque_run_id" in row
    }
    findings = {
        row["opaque_finding_id"]: row["source_finding_id"]
        for row in mappings
        if "opaque_finding_id" in row
    }
    evidence = {
        row["opaque_evidence_id"]: row["source_evidence_id"]
        for row in mappings
        if "opaque_evidence_id" in row
    }
    translated: list[dict[str, Any]] = []
    for source in reviews:
        _validate_review_shape(source)
        row = copy.deepcopy(source)
        try:
            row["run_id"] = runs[row["run_id"]]
            row["finding_id"] = findings[row["finding_id"]]
            row["evidence_ids"] = [evidence[item] for item in row["evidence_ids"]]
        except KeyError as error:
            raise ValueError(
                f"reviewer record contains an unknown opaque reference: {error.args[0]}"
            ) from error
        translated.append(row)
    return translated
