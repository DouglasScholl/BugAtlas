"""Local-only operator commands for benchmark collection and evaluation."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from .analytics import (
    aggregate_bundles,
    render_csv,
    render_html,
    render_markdown,
    validate_analytics,
)
from .evaluator import (
    evaluate_run,
    map_review_ledger,
    prepare_review_export,
    validate_adjudications,
)
from .schedule import generate_schedule
from .validate import validate_bundle, validate_contract


def restrict_to_owner(directory: Path) -> None:
    """Make ``directory`` and everything created inside it private to the current user.

    POSIX relies on the 0o700/0o600 modes. Windows ignores those modes, so the directory
    gets a protected (non-inherited) ACL that grants only the current user, inherited by
    new children. It fails closed: if the ACL cannot be applied the store is not created.
    """
    if os.name != "nt":
        directory.chmod(0o700)
        return
    who = subprocess.run(
        ["whoami", "/user", "/fo", "csv", "/nh"],
        capture_output=True,
        text=True,
        check=False,
    )
    sid = who.stdout.strip().split(",")[-1].strip().strip('"')
    if who.returncode != 0 or not sid.startswith("S-1-"):
        raise OSError("cannot determine the current user to restrict the store")
    done = subprocess.run(
        ["icacls", str(directory), "/inheritance:r", "/grant:r", f"*{sid}:(OI)(CI)F"],
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        raise OSError("cannot restrict the collection store to the current user")


def _read(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise TypeError(f"expected a JSON object in {path}")
    return value


def _write(path: Path, value: Any, *, exclusive: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as stream:
            temporary = Path(stream.name)
            json.dump(value, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        temporary.chmod(0o600)
        if exclusive:
            os.link(temporary, path)
            temporary.unlink()
        else:
            os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _write_text(path: Path, value: str, *, exclusive: bool = True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as stream:
            temporary = Path(stream.name)
            stream.write(value)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.chmod(0o600)
        if exclusive:
            os.link(temporary, path)
            temporary.unlink()
        else:
            os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _load_reviews(path: Path | None) -> list[dict[str, Any]] | None:
    if path is None:
        return None
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, list) or not all(isinstance(row, dict) for row in value):
        raise ValueError("review ledger must be a JSON array of objects")
    return value


def _verify_adjudication_history(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    history: list[dict[str, Any]] = []
    previous_by_finding: dict[str, str] = {}
    seen_ids: set[str] = set()
    for index, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line:
            continue
        row = json.loads(line)
        if not isinstance(row, dict) or not isinstance(row.get("record"), dict):
            raise TypeError(f"adjudication history entry {index} is malformed")
        unsigned = dict(row)
        digest = unsigned.pop("entry_sha256", None)
        actual = hashlib.sha256(
            json.dumps(
                unsigned, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
        ).hexdigest()
        if digest is not None and digest != actual:
            raise ValueError(f"adjudication history digest changed at entry {index}")
        record = row["record"]
        validate_contract("adjudication_decision", record)
        finding_id = record["finding_id"]
        expected_prior = previous_by_finding.get(finding_id)
        if (
            row.get("sequence") != index
            or row.get("record_id") != record["record_id"]
            or row.get("supersedes_record_id") != expected_prior
            or record["record_id"] in seen_ids
        ):
            raise ValueError(f"adjudication history chain is invalid at entry {index}")
        previous_by_finding[finding_id] = record["record_id"]
        seen_ids.add(record["record_id"])
        history.append(row)
    return history


def collect(
    bundle: dict[str, Any], target: Path, reviews: list[dict[str, Any]] | None = None
) -> None:
    if target.exists():
        raise FileExistsError(f"collection store already exists: {target}")
    candidate = dict(bundle)
    candidate.pop("validated_run_result", None)
    candidate.pop("aggregate_summary", None)
    validate_bundle(candidate, allow_partial_blocks=True)
    if reviews is None and isinstance(bundle.get("reviewer_ledger"), list):
        reviews = bundle["reviewer_ledger"]
    if reviews is not None:
        validate_adjudications(bundle, reviews)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    staging = Path(
        tempfile.mkdtemp(prefix=f".{target.name}.staging-", dir=target.parent)
    )
    try:
        restrict_to_owner(staging)
        _collect_into(bundle, staging, reviews)
        if target.exists():
            raise FileExistsError(f"collection store already exists: {target}")
        os.rename(staging, target)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def _collect_into(
    bundle: dict[str, Any], target: Path, reviews: list[dict[str, Any]] | None
) -> None:
    for name in (
        "raw-execution",
        "reviewer-materials",
        "ground-truth",
        "adjudications",
        "validated-results",
    ):
        (target / name).mkdir(mode=0o700)
    raw_dir = target / "raw-execution"
    for name in (
        "benchmark_definition",
        "run_manifest",
        "application_environment",
        "arm_configuration",
        "investigation_record",
        "evidence_record",
    ):
        records = bundle.get(name, [])
        _write(raw_dir / f"{name}.json", records, exclusive=True)
    reports = bundle.get("raw_agent_report", [])
    report_dir = raw_dir / "raw-reports"
    report_dir.mkdir(mode=0o700)
    for report in reports:
        payload = json.dumps(
            report, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        path = report_dir / f"{report['record_id']}.json"
        with path.open("xb") as stream:
            stream.write(payload)
        path.chmod(0o600)
    _write(
        target / "ground-truth" / "evaluator_ground_truth.json",
        bundle["evaluator_ground_truth"],
        exclusive=True,
    )
    _write(
        target / "adjudications" / "adjudication_decisions.json",
        bundle.get("adjudication_decision", []),
        exclusive=True,
    )
    if reviews is not None:
        _write(
            target / "adjudications" / "independent_review_ledger.json",
            reviews,
            exclusive=True,
        )
    _write(
        raw_dir / "submitted_findings.json",
        bundle.get("submitted_finding", []),
        exclusive=True,
    )
    inventory = [
        {
            "path": str(path.relative_to(target)),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        for path in sorted(target.rglob("*"))
        if path.is_file()
    ]
    _write(
        target / "intake-integrity.json",
        {"sha256_inventory": inventory},
        exclusive=True,
    )
    os.chmod(target, 0o700)


def verify_store(target: Path) -> None:
    inventory_file = target / "intake-integrity.json"
    inventory = _read(inventory_file).get("sha256_inventory")
    if not isinstance(inventory, list):
        raise TypeError("intake integrity inventory is missing or invalid")
    seen: set[str] = set()
    for item in inventory:
        relative = Path(item["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("integrity inventory contains an unsafe path")
        if item["path"] in seen:
            raise ValueError(f"integrity inventory repeats {item['path']}")
        seen.add(item["path"])
        path = target / relative
        if not path.is_file():
            raise ValueError(f"integrity input is missing: {item['path']}")
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != item["sha256"]:
            raise ValueError(f"integrity digest changed: {item['path']}")
    history_path = target / "adjudications" / "adjudication_history.jsonl"
    _verify_adjudication_history(history_path)
    history_relative = str(history_path.relative_to(target))
    expected_paths = seen | ({history_relative} if history_path.exists() else set())
    actual_paths = {
        str(path.relative_to(target))
        for path in target.rglob("*")
        if path.is_file() and path != inventory_file
    }
    if actual_paths != expected_paths:
        added = sorted(actual_paths - expected_paths)
        missing = sorted(expected_paths - actual_paths)
        raise ValueError(
            f"integrity inventory contents changed: added={added}, missing={missing}"
        )


def append_adjudication(store: Path, record_path: Path) -> None:
    record = _read(record_path)
    validate_contract("adjudication_decision", record)
    history_path = store / "adjudications" / "adjudication_history.jsonl"
    if not history_path.parent.is_dir():
        raise FileNotFoundError(
            "collection store adjudications directory does not exist"
        )
    history: list[dict[str, Any]] = []
    if history_path.exists():
        history = _verify_adjudication_history(history_path)
    if any(row["record"]["record_id"] == record["record_id"] for row in history):
        raise ValueError(f"adjudication record already exists: {record['record_id']}")
    previous = next(
        (
            row
            for row in reversed(history)
            if row["record"]["finding_id"] == record["finding_id"]
        ),
        None,
    )
    entry = {
        "sequence": len(history) + 1,
        "record_id": record["record_id"],
        "supersedes_record_id": previous["record"]["record_id"] if previous else None,
        "record": record,
    }
    entry["entry_sha256"] = hashlib.sha256(
        json.dumps(
            entry, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
    ).hexdigest()
    existing = history_path.read_text(encoding="utf-8") if history_path.exists() else ""
    appended = json.dumps(
        entry, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    _write_text(history_path, existing + appended + "\n", exclusive=False)
    history_path.chmod(0o600)


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description=__doc__)
    commands = root.add_subparsers(dest="command", required=True)
    for name, help_text in (
        ("validate-bundle", "validate collection records and references"),
        (
            "validate-adjudications",
            "validate every finding decision and optional reviewer ledger",
        ),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--input", type=Path, required=True)
        if name == "validate-adjudications":
            command.add_argument("--reviews", type=Path)
    command = commands.add_parser(
        "collect",
        help="import one explicit JSON bundle into restricted local directories",
    )
    command.add_argument("--input", type=Path, required=True)
    command.add_argument("--store", type=Path, required=True)
    command.add_argument(
        "--reviews", type=Path, help="optional independent reviewer ledger"
    )
    command = commands.add_parser("verify-store", help="verify imported intake digests")
    command.add_argument("--store", type=Path, required=True)
    command = commands.add_parser(
        "append-adjudication",
        help="append an adjudication correction without replacing history",
    )
    command.add_argument("--store", type=Path, required=True)
    command.add_argument("--input", type=Path, required=True)
    command = commands.add_parser(
        "prepare-review",
        help="export opaque reviewer materials and a separate join map",
    )
    command.add_argument("--input", type=Path, required=True)
    command.add_argument("--output", type=Path, required=True)
    command.add_argument("--join-map", type=Path, required=True)
    command = commands.add_parser(
        "map-reviews", help="map opaque reviewer records back to restricted source IDs"
    )
    command.add_argument("--reviews", type=Path, required=True)
    command.add_argument("--join-map", type=Path, required=True)
    command.add_argument("--output", type=Path, required=True)
    command = commands.add_parser(
        "evaluate", help="calculate one deterministic per-run result"
    )
    command.add_argument("--input", type=Path, required=True)
    command.add_argument("--run-id", required=True)
    command.add_argument("--output", type=Path, required=True)
    command.add_argument("--reviews", type=Path)
    command = commands.add_parser(
        "evaluate-bundle",
        help="evaluate every run with the existing evaluator into one validated bundle",
    )
    command.add_argument("--input", type=Path, required=True)
    command.add_argument("--output", type=Path, required=True)
    command.add_argument("--reviews", type=Path)
    command = commands.add_parser(
        "randomize-schedule",
        help="write a reproducible matched-block arm order from an explicit seed",
    )
    command.add_argument("--block", action="append", required=True)
    command.add_argument("--seed", required=True)
    command.add_argument("--output", type=Path, required=True)
    command = commands.add_parser(
        "export-result", help="validate and export one existing result"
    )
    command.add_argument("--input", type=Path, required=True)
    command.add_argument("--run-id", required=True)
    command.add_argument("--output", type=Path, required=True)
    command.add_argument("--reviews", type=Path)
    for name, help_text in (
        ("aggregate", "freshness-check results and build deterministic arm summaries"),
        ("compare", "export matched-block comparison tables from validated inputs"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--input", type=Path, action="append", required=True)
        command.add_argument("--output", type=Path, required=True)
        command.add_argument("--reviews", type=Path)
        command.add_argument("--include-defect-identities", action="store_true")
    command = commands.add_parser(
        "report", help="render a portable Markdown or self-contained HTML report"
    )
    command.add_argument("--input", type=Path, required=True)
    command.add_argument("--output", type=Path, required=True)
    command.add_argument("--format", choices=("markdown", "html"), required=True)
    command = commands.add_parser(
        "export-summary", help="export run-level and paired comparison CSV"
    )
    command.add_argument("--input", type=Path, required=True)
    command.add_argument("--output", type=Path, required=True)
    return root


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "collect":
            collect(_read(args.input), args.store, _load_reviews(args.reviews))
            print(f"Imported fictional or explicitly supplied records to {args.store}")
        elif args.command == "verify-store":
            verify_store(args.store)
            print("Imported intake digests are unchanged.")
        elif args.command == "append-adjudication":
            append_adjudication(args.store, args.input)
            print("Adjudication appended to the immutable history.")
        elif args.command == "validate-bundle":
            validate_bundle(_read(args.input), allow_partial_blocks=True)
            print("Bundle contracts and references are valid.")
        elif args.command == "validate-adjudications":
            bundle = _read(args.input)
            validate_adjudications(bundle, _load_reviews(args.reviews))
            print("Adjudications and finding coverage are valid.")
        elif args.command == "prepare-review":
            if args.output.resolve() == args.join_map.resolve():
                raise ValueError("review export and join map must use different paths")
            if args.output.exists() or args.join_map.exists():
                raise FileExistsError(
                    "review export and join-map paths must not already exist"
                )
            export, join = prepare_review_export(_read(args.input))
            _write(args.output, export, exclusive=True)
            _write(args.join_map, join, exclusive=True)
            print(
                f"Prepared reviewer materials at {args.output}; restricted join map at {args.join_map}"
            )
        elif args.command == "map-reviews":
            if args.output.exists():
                raise FileExistsError(
                    f"mapped reviewer ledger already exists: {args.output}"
                )
            reviews = _load_reviews(args.reviews)
            if reviews is None:
                raise ValueError("reviewer ledger is required")
            mapped = map_review_ledger(reviews, _read(args.join_map))
            _write(args.output, mapped, exclusive=True)
            print(f"Mapped reviewer decisions to source IDs at {args.output}")
        elif args.command == "evaluate":
            result = evaluate_run(
                _read(args.input), args.run_id, _load_reviews(args.reviews)
            )
            _write(args.output, result, exclusive=True)
            print(f"Validated result {result['record_id']} written to {args.output}")
        elif args.command == "evaluate-bundle":
            bundle = _read(args.input)
            reviews = _load_reviews(args.reviews)
            run_ids = [row["record_id"] for row in bundle.get("run_manifest", [])]
            if not run_ids:
                raise ValueError(f"input bundle has no runs: {args.input}")
            output_bundle = copy.deepcopy(bundle)
            # Keep prior results in the source file; stale results are replaced only
            # in this new, exclusively created output artifact.
            output_bundle["validated_run_result"] = []
            output_bundle["aggregate_summary"] = []
            results = [
                evaluate_run(output_bundle, run_id, reviews) for run_id in run_ids
            ]
            output_bundle["validated_run_result"] = results
            validate_bundle(output_bundle, allow_partial_blocks=True)
            _write(args.output, output_bundle, exclusive=True)
            print(f"Evaluated {len(results)} runs from {args.input} into {args.output}")
        elif args.command == "randomize-schedule":
            schedule = generate_schedule(args.block, args.seed)
            _write(args.output, schedule, exclusive=True)
            print(f"Randomized matched-block schedule written to {args.output}")
        elif args.command == "export-result":
            bundle = _read(args.input)
            validate_bundle(bundle, allow_partial_blocks=True)
            rows = [
                row
                for row in bundle.get("validated_run_result", [])
                if row.get("run_id") == args.run_id
            ]
            if len(rows) != 1:
                raise ValueError(
                    f"expected exactly one existing validated result for {args.run_id}"
                )
            validate_contract("validated_run_result", rows[0])
            result = evaluate_run(bundle, args.run_id, _load_reviews(args.reviews))
            if rows[0].get("contract_version") == "1.2.0" and rows[0] != result:
                raise ValueError(
                    f"existing validated result for {args.run_id} does not match deterministic recalculation"
                )
            _write(args.output, result, exclusive=True)
            if rows[0].get("contract_version") == "1.2.0":
                print(f"Exported {result['record_id']} to {args.output}")
            else:
                print(
                    f"Re-evaluated legacy result {result['record_id']} as v1.2 at {args.output}"
                )
        elif args.command in {"aggregate", "compare"}:
            report = aggregate_bundles(
                [_read(path) for path in args.input],
                reviews=_load_reviews(args.reviews),
                include_defect_identities=args.include_defect_identities,
            )
            if args.command == "aggregate":
                _write(args.output, report, exclusive=True)
            else:
                comparisons = {
                    "record_type": "bugatlas_comparison_export",
                    "schema_version": "1.0.0",
                    "data_label": report["data_label"],
                    "sources": report["sources"],
                    "cohorts": [
                        {
                            "cohort_id": cohort["cohort_id"],
                            "comparisons": cohort["comparisons"],
                        }
                        for cohort in report["cohorts"]
                    ],
                }
                _write(args.output, comparisons, exclusive=True)
            print(f"{args.command.capitalize()} results written to {args.output}")
        elif args.command == "report":
            report = _read(args.input)
            validate_analytics(report)
            rendered = (
                render_markdown(report)
                if args.format == "markdown"
                else render_html(report)
            )
            _write_text(args.output, rendered, exclusive=True)
            print(f"{args.format.capitalize()} report written to {args.output}")
        elif args.command == "export-summary":
            report = _read(args.input)
            validate_analytics(report)
            _write_text(args.output, render_csv(report), exclusive=True)
            print(f"CSV summary written to {args.output}")
        return 0
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as error:
        print(f"benchmark: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
