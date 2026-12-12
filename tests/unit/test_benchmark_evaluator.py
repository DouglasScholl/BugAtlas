"""Regression tests for deterministic benchmark calculation and blind review export."""

from __future__ import annotations

import copy
import importlib
import json
import os
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
evaluator = importlib.import_module("benchmark.evaluator")
contracts = importlib.import_module("benchmark.validate")
cli = importlib.import_module("benchmark.cli")
evaluate_run = evaluator.evaluate_run
prepare_review_export = evaluator.prepare_review_export
map_review_ledger = evaluator.map_review_ledger
validate_adjudications = evaluator.validate_adjudications
validate_contract = contracts.validate_contract


@pytest.fixture
def bundle() -> dict[str, Any]:
    value = json.loads((ROOT / "benchmark/fixtures/fictional_bundle.json").read_text())
    value["reviewer_ledger"] = json.loads(
        (ROOT / "benchmark/fixtures/reviewer_ledger.v1.json").read_text()
    )
    return value


def test_manually_calculated_run_metrics_for_all_arms(bundle: dict[str, Any]) -> None:
    control = evaluate_run(bundle, "run-A-01")
    skills = evaluate_run(bundle, "run-B-01")
    full = evaluate_run(bundle, "run-C-01")

    assert control["unique_confirmed_defect_count"] == 0
    assert control["known_defect_recall"]["value"] == 0
    assert control["precision_conclusive"]["status"] == "not_applicable"
    assert control["defects_per_100_browser_calls"]["value"] == 0

    assert skills["unique_confirmed_defect_count"] == 1
    assert skills["novel_confirmed_count"] == 1
    assert skills["inconclusive_count"] == 1
    assert skills["precision_conclusive"]["value"] == 1
    assert skills["known_defect_recall"]["value"] == 0
    assert skills["evidence_quality"]["value"] == 1.5
    assert skills["defects_per_100_browser_calls"]["value"] == pytest.approx(100 / 9)

    assert full["unique_confirmed_defect_count"] == 1
    assert full["matched_known_defect_ids"] == ["D-quantity-rounding"]
    assert full["duplicate_finding_count"] == 1
    assert full["duplicate_finding_rate"]["value"] == 0.5
    assert full["known_defect_recall"]["value"] == 1
    assert full["actual_variation_diversity"] == 1
    assert full["functional_relationship_exploration"]["value"] == 1
    assert full["browser_calls"]["value"] == 8
    assert full["bugatlas_calls"]["value"] == 12
    assert full["token_count"]["value"] == 4120
    assert full["defects_per_100_browser_calls"]["value"] == 12.5


def test_result_is_deterministic_and_records_input_digests(
    bundle: dict[str, Any],
) -> None:
    first = evaluate_run(bundle, "run-C-01")
    second = evaluate_run(bundle, "run-C-01")
    assert first == second
    assert first["input_digests"] == evaluate_run(bundle, "run-C-01")["input_digests"]
    assert set(first["input_digests"]) == {
        "run_manifest",
        "benchmark_definition",
        "application_environment",
        "arm_configuration",
        "raw_report",
        "findings",
        "evidence",
        "adjudications",
        "reviewer_ledger",
        "investigations",
        "ground_truth",
    }
    assert all(len(value) == 64 for value in first["input_digests"].values())
    validate_contract("validated_run_result", first)


def test_rejects_missing_adjudication_before_final_result(
    bundle: dict[str, Any],
) -> None:
    bundle["adjudication_decision"].pop()
    with pytest.raises(ValueError, match="exactly one adjudication"):
        evaluate_run(bundle, "run-C-01")


def test_final_evaluation_requires_independent_reviewer_ledger(
    bundle: dict[str, Any],
) -> None:
    bundle.pop("reviewer_ledger")
    with pytest.raises(ValueError, match="requires the independent reviewer ledger"):
        evaluate_run(bundle, "run-C-01")


def test_rejects_circular_duplicate_relationships(bundle: dict[str, Any]) -> None:
    decisions = [
        row for row in bundle["adjudication_decision"] if row["run_id"] == "run-C-01"
    ]
    first, second = decisions
    for row, parent in ((first, second), (second, first)):
        row["decision"] = "duplicate_finding"
        row["finding_confirmed"] = False
        row["matched_defect_id"] = {
            "status": "not_applicable",
            "value": None,
            "reason": "Circular synthetic duplicate fixture.",
        }
        row["novel_defect_id"] = {
            "status": "not_applicable",
            "value": None,
            "reason": "Duplicate fixture.",
        }
        row["duplicate_of_finding_id"] = {
            "status": "measured",
            "value": parent["finding_id"],
            "source": "fictional circular relationship",
        }
    with pytest.raises(ValueError, match="target is not a primary finding"):
        evaluate_run(bundle, "run-C-01")


def test_rejects_contradictory_known_and_novel_identity(
    bundle: dict[str, Any],
) -> None:
    duplicate = next(
        row
        for row in bundle["adjudication_decision"]
        if row["finding_id"] == "finding-C-02"
    )
    duplicate["decision"] = "confirmed_novel"
    duplicate["finding_confirmed"] = True
    duplicate["duplicate_of_finding_id"] = {
        "status": "not_applicable",
        "value": None,
        "reason": "Changed to a contradictory fictional identity.",
    }
    duplicate["novel_defect_id"] = {
        "status": "measured",
        "value": "D-quantity-rounding",
        "source": "fictional conflicting identity",
    }
    for review in bundle["reviewer_ledger"]:
        if review["finding_id"] == "finding-C-02":
            review["decision"] = "confirmed_novel"
    with pytest.raises(ValueError, match="both known and novel"):
        evaluate_run(bundle, "run-C-01")


def test_zero_and_unavailable_call_telemetry_remain_distinct(
    bundle: dict[str, Any],
) -> None:
    run = next(row for row in bundle["run_manifest"] if row["record_id"] == "run-A-01")
    run["browser_calls"] = {
        "status": "measured",
        "value": 0,
        "source": "fictional trace",
    }
    run["rejected_browser_calls"] = {
        "status": "measured",
        "value": 0,
        "source": "fictional trace",
    }
    result = evaluate_run(bundle, "run-A-01")
    assert result["browser_calls"]["value"] == 0
    assert result["defects_per_100_browser_calls"]["status"] == "not_applicable"

    run["browser_calls"] = {
        "status": "unavailable",
        "value": None,
        "reason": "fictional trace missing",
    }
    run["rejected_browser_calls"] = {
        "status": "unavailable",
        "value": None,
        "reason": "fictional trace missing",
    }
    result = evaluate_run(bundle, "run-A-01")
    assert result["defects_per_100_browser_calls"]["status"] == "unavailable"
    assert result["unique_confirmed_defect_count"] == 0


def test_zero_eligible_ground_truth_is_not_zero_recall(bundle: dict[str, Any]) -> None:
    bundle["evaluator_ground_truth"]["eligible_defects"] = []
    bundle["submitted_finding"] = [
        row for row in bundle["submitted_finding"] if row["run_id"] != "run-C-01"
    ]
    bundle["adjudication_decision"] = [
        row for row in bundle["adjudication_decision"] if row["run_id"] != "run-C-01"
    ]
    bundle["reviewer_ledger"] = [
        row for row in bundle["reviewer_ledger"] if row["run_id"] != "run-C-01"
    ]
    result = evaluate_run(bundle, "run-C-01")
    assert result["known_defect_recall"]["status"] == "not_applicable"
    assert result["known_defect_recall"]["value"] is None


def test_over_budget_run_remains_invalid_with_measured_calls(
    bundle: dict[str, Any],
) -> None:
    run = next(row for row in bundle["run_manifest"] if row["record_id"] == "run-A-01")
    run["status"] = "invalid"
    run["invalid_reasons"] = ["Fictional trace crossed the declared ceiling."]
    run["invalid_reason_codes"] = ["browser_call_limit_exceeded"]
    run["browser_calls"]["value"] = 121
    result = evaluate_run(bundle, "run-A-01")
    assert result["run_status"] == "invalid"
    assert result["browser_calls"]["value"] == 121
    assert result["defects_per_100_browser_calls"]["status"] == "measured"


def test_executed_diversity_excludes_planned_variations(bundle: dict[str, Any]) -> None:
    planned = copy.deepcopy(bundle["investigation_record"][2])
    planned.update(
        {
            "record_id": "investigation:planned-only",
            "executed": False,
            "executed_steps": [],
            "actual_variation_signature": "sig:planned-only",
            "evidence_ids": [],
        }
    )
    bundle["investigation_record"].append(planned)
    result = evaluate_run(bundle, "run-C-01")
    assert result["actual_variation_diversity"] == 1
    assert result["actual_variation_signatures"] == ["sig:invest-C-01"]
    assert result["executed_investigation_count"] == 1


def test_incomplete_and_failed_runs_are_preserved(bundle: dict[str, Any]) -> None:
    run_b = next(
        row for row in bundle["run_manifest"] if row["record_id"] == "run-B-01"
    )
    run_b["status"] = "incomplete"
    run_b["incomplete_reason"] = {
        "status": "measured",
        "value": "stopped early",
        "source": "fictional host",
    }
    assert evaluate_run(bundle, "run-B-01")["run_status"] == "incomplete"
    run_b["status"] = "failed"
    run_b["incomplete_reason"] = {
        "status": "not_applicable",
        "value": None,
        "reason": "Run failed during setup.",
    }
    assert evaluate_run(bundle, "run-B-01")["run_status"] == "failed"


def test_reviewer_ledger_preserves_independent_decisions_and_disagreement(
    bundle: dict[str, Any],
) -> None:
    reviews: list[dict[str, Any]] = []
    for decision in bundle["adjudication_decision"]:
        for reviewer_id in decision["reviewer_ids"]:
            vote = decision["decision"]
            if decision["finding_id"] == "finding-B-01" and reviewer_id == "reviewer-x":
                vote = "false_positive"
            reviews.append(
                {
                    "record_type": "independent_review_decision",
                    "contract_version": "1.0.0",
                    "record_id": f"review:{decision['finding_id']}:{reviewer_id}",
                    "run_id": decision["run_id"],
                    "finding_id": decision["finding_id"],
                    "reviewer_id": reviewer_id,
                    "decision": vote,
                    "rationale": "Fictional independent decision with a cited requirement and evidence.",
                    "evidence_ids": decision["evidence_ids"],
                    "arm_blinded": False,
                    "blinding_limitations": "The report wording may reveal tool availability.",
                    "reviewed_at": "2026-12-07T11:00:00Z",
                }
            )
    bundle["adjudication_decision"][0]["reviewer_disagreement"] = True
    bundle["adjudication_decision"][0]["resolved_by"] = {
        "status": "measured",
        "value": "reviewer-z",
        "source": "fictional third reviewer",
    }
    reviews.append(
        {
            **reviews[0],
            "record_id": "review:finding-B-01:reviewer-z",
            "reviewer_id": "reviewer-z",
            "decision": "inconclusive",
        }
    )
    validate_adjudications(bundle, reviews)
    assert evaluate_run(bundle, "run-B-01", reviews)["inconclusive_count"] == 1


def test_reviewer_ledger_requires_blinding_limitations(bundle: dict[str, Any]) -> None:
    review = {
        "record_type": "independent_review_decision",
        "contract_version": "1.0.0",
        "record_id": "review:one",
        "run_id": "run-B-01",
        "finding_id": "finding-B-01",
        "reviewer_id": "reviewer-x",
        "decision": "inconclusive",
        "rationale": "Fictional.",
        "evidence_ids": ["evidence-B-01"],
        "arm_blinded": False,
        "reviewed_at": "2026-12-07T11:00:00Z",
    }
    with pytest.raises(ValueError, match="blinding_limitations"):
        validate_adjudications(bundle, [review])


def test_review_export_uses_opaque_structured_identifiers(
    bundle: dict[str, Any],
) -> None:
    export, join = prepare_review_export(bundle)
    serialized = json.dumps(export).lower()
    assert "bugatlas" not in serialized
    assert "skills only" not in serialized
    assert "full bugatlas" not in serialized
    assert "reviewer-x" not in serialized
    assert "arm" in export["blinding_notice"]
    original_ids = {row["record_id"] for row in bundle["evidence_record"]}
    exported_ids = {
        reference
        for finding in export["findings"]
        for reference in finding["finding"].get("evidence_ids", [])
    }
    assert not original_ids & exported_ids
    opaque_evidence_ids = {row["opaque_evidence_id"] for row in export["evidence"]}
    assert len(opaque_evidence_ids) == len(bundle["evidence_record"])
    assert all(item.startswith("E-") for item in opaque_evidence_ids)
    assert not original_ids & opaque_evidence_ids
    assert join["mapping"]
    assert all("arm" not in item for item in export["runs"])


def test_opaque_reviewer_references_map_back_only_through_join_key(
    bundle: dict[str, Any],
) -> None:
    _export, join = prepare_review_export(bundle)
    entries = join["mapping"]
    run_map = {
        row["source_run_id"]: row["opaque_run_id"]
        for row in entries
        if "source_run_id" in row and "opaque_run_id" in row
    }
    finding_map = {
        row["source_finding_id"]: row["opaque_finding_id"]
        for row in entries
        if "source_finding_id" in row
    }
    evidence_map = {
        row["source_evidence_id"]: row["opaque_evidence_id"]
        for row in entries
        if "source_evidence_id" in row
    }
    opaque_reviews = copy.deepcopy(bundle["reviewer_ledger"])
    for review in opaque_reviews:
        review["run_id"] = run_map[review["run_id"]]
        review["finding_id"] = finding_map[review["finding_id"]]
        review["evidence_ids"] = [evidence_map[item] for item in review["evidence_ids"]]
    restored = map_review_ledger(opaque_reviews, join)
    assert restored == bundle["reviewer_ledger"]
    validate_adjudications(bundle, restored)


def _assert_owner_only_acl(path: Path, *, root: bool = True) -> None:
    """Windows: the DACL has exactly one principal, the current user, and is protected."""
    import subprocess
    import tempfile

    who = subprocess.run(
        ["whoami", "/user", "/fo", "csv", "/nh"],
        capture_output=True,
        text=True,
        check=True,
    )
    sid = who.stdout.strip().split(",")[-1].strip().strip('"')
    with tempfile.TemporaryDirectory() as raw:
        saved = Path(raw) / "acl.txt"
        subprocess.run(
            ["icacls", str(path), "/save", str(saved)],
            capture_output=True,
            check=True,
        )
        text = saved.read_bytes().decode("utf-16", errors="replace")
    sddl = next(line for line in text.splitlines() if line.startswith("D:"))
    if root:
        assert "P" in sddl.split("(")[0], f"DACL is inherited, not protected: {sddl}"
    principals = {ace.split(";")[5].rstrip(")") for ace in sddl.split("(")[1:]}
    # The owner always keeps access; SYSTEM, Administrators and Owner Rights are the
    # accounts Windows grants on a private directory. Any broader principal (Everyone WD,
    # Users BU, Authenticated Users AU, Interactive IU, ...) would be a regression.
    allowed = {sid, "SY", "BA", "OW"}
    assert (not root or sid in principals) and principals <= allowed, (
        f"{path}: unexpected principals {principals - allowed} in {sddl}"
    )


def test_collection_integrity_and_adjudication_history_are_append_only(
    bundle: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = tmp_path / "collection"
    cli.collect(bundle, store)
    cli.verify_store(store)
    report = bundle["raw_agent_report"][0]
    saved = json.loads(
        (
            store / "raw-execution" / "raw-reports" / f"{report['record_id']}.json"
        ).read_text()
    )
    assert saved["report_text"] == report["report_text"]
    if os.name == "nt":
        # Windows reports synthetic mode bits, so the POSIX 0o700 check cannot hold there.
        # The equivalent guarantee is the access-control list: only the current user (plus
        # SYSTEM and Administrators) may appear in it, it is not inherited from the parent, and it covers the store and
        # a file created inside it.
        _assert_owner_only_acl(store)
        _assert_owner_only_acl(
            store / "raw-execution" / "raw-reports" / f"{report['record_id']}.json",
            root=False,
        )
    else:
        assert (store.stat().st_mode & 0o777) == 0o700

    report_path = (
        store / "raw-execution" / "raw-reports" / f"{report['record_id']}.json"
    )
    report_bytes = report_path.read_bytes()
    report_path.write_bytes(report_bytes + b" ")
    with pytest.raises(ValueError, match="digest changed"):
        cli.verify_store(store)
    report_path.write_bytes(report_bytes)
    extra_path = store / "raw-execution" / "unexpected.json"
    extra_path.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="inventory contents changed"):
        cli.verify_store(store)
    extra_path.unlink()
    ground_truth_path = store / "ground-truth" / "evaluator_ground_truth.json"
    truth_bytes = ground_truth_path.read_bytes()
    ground_truth_path.write_bytes(truth_bytes + b" ")
    with pytest.raises(ValueError, match="digest changed"):
        cli.verify_store(store)
    ground_truth_path.write_bytes(truth_bytes)
    cli.verify_store(store)

    first = copy.deepcopy(bundle["adjudication_decision"][0])
    first["record_id"] = "adj:revision:one"
    first["finding_id"] = "finding-B-01"
    first["run_id"] = "run-B-01"
    cli.append_adjudication(store, _write_record(tmp_path, "first.json", first))
    correction = copy.deepcopy(first)
    correction["record_id"] = "adj:revision:two"
    correction["decision"] = "false_positive"
    correction["finding_confirmed"] = False
    history_path = store / "adjudications" / "adjudication_history.jsonl"
    original_history = history_path.read_bytes()

    def fail_atomic_write(*args: Any, **kwargs: Any) -> None:
        raise OSError("synthetic interrupted history write")

    monkeypatch.setattr(cli, "_write_text", fail_atomic_write)
    with pytest.raises(OSError, match="interrupted history write"):
        cli.append_adjudication(
            store, _write_record(tmp_path, "failed-correction.json", correction)
        )
    assert history_path.read_bytes() == original_history
    monkeypatch.undo()
    cli.append_adjudication(
        store, _write_record(tmp_path, "correction.json", correction)
    )
    history = [
        json.loads(line)
        for line in (store / "adjudications" / "adjudication_history.jsonl")
        .read_text()
        .splitlines()
    ]
    assert len(history) == 2
    assert history[1]["supersedes_record_id"] == "adj:revision:one"
    cli.verify_store(store)
    history_bytes = history_path.read_bytes()
    history_path.write_bytes(
        history_bytes.replace(b"false_positive", b"confirmed_novel")
    )
    with pytest.raises(ValueError, match="adjudication history digest changed"):
        cli.verify_store(store)
    history_path.write_bytes(history_bytes)
    cli.verify_store(store)
    with pytest.raises(FileExistsError, match="already exists"):
        cli.collect(bundle, store)
    cli.verify_store(store)


def test_interrupted_collection_leaves_no_partial_store(
    bundle: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = tmp_path / "interrupted-collection"

    def fail_write(*args: Any, **kwargs: Any) -> None:
        raise OSError("synthetic interrupted write")

    monkeypatch.setattr(cli, "_write", fail_write)
    with pytest.raises(OSError, match="interrupted write"):
        cli.collect(bundle, store)
    assert not store.exists()
    assert not list(tmp_path.glob(".interrupted-collection.staging-*"))


def _write_record(directory: Path, name: str, record: dict[str, Any]) -> Path:
    path = directory / name
    path.write_text(json.dumps(record))
    return path


def test_evaluation_rejects_changed_inputs_against_prior_v11_result(
    bundle: dict[str, Any],
) -> None:
    previous = evaluate_run(bundle, "run-C-01")
    bundle["validated_run_result"] = [previous]
    evidence = next(
        row for row in bundle["evidence_record"] if row["record_id"] == "evidence-C-01"
    )
    evidence["description"] = "Changed fictional evidence content."
    with pytest.raises(ValueError, match="inputs for run-C-01 changed"):
        evaluate_run(bundle, "run-C-01")


def test_investigation_records_are_part_of_prior_result_provenance(
    bundle: dict[str, Any],
) -> None:
    previous = evaluate_run(bundle, "run-C-01")
    bundle["validated_run_result"] = [previous]
    investigation = next(
        row for row in bundle["investigation_record"] if row["run_id"] == "run-C-01"
    )
    investigation["actual_variation_signature"] = "sig:changed-investigation"
    with pytest.raises(ValueError, match="inputs for run-C-01 changed"):
        evaluate_run(bundle, "run-C-01")


def test_export_result_rejects_tampered_metrics(
    bundle: dict[str, Any], tmp_path: Path
) -> None:
    result = evaluate_run(bundle, "run-C-01")
    result["duplicate_finding_rate"]["value"] = 0.25
    bundle["validated_run_result"] = [result]
    input_path = _write_record(tmp_path, "bundle.json", bundle)
    output_path = tmp_path / "result.json"
    assert (
        cli.main(
            [
                "export-result",
                "--input",
                str(input_path),
                "--run-id",
                "run-C-01",
                "--output",
                str(output_path),
            ]
        )
        == 2
    )
    assert not output_path.exists()
