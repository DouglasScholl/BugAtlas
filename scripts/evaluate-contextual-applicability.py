"""Measure fictional applicability cases and synthetic catalog index scales."""

from __future__ import annotations

import json
import shutil
import tempfile
import time
from pathlib import Path
from statistics import median

from bugatlas.context import CapabilityEvidence, Query
from bugatlas.heuristic_engine import HeuristicEngine
from bugatlas.hypothesis_models import HypothesisQuery
from bugatlas.hypothesis_planner import HypothesisPlanner
from bugatlas.retrieval import Retrieval

ROOT = Path(__file__).resolve().parents[1] / "knowledge"
NEW_IDS = {
    "INPUT-011",
    "DATA-013",
    "DATA-014",
    "DATA-015",
    "DATA-016",
    "RULE-011",
    "RULE-012",
    "RECOV-011",
    "RECOV-012",
    "STATE-013",
    "ROLE-007",
    "ROLE-008",
}
CASES: dict[str, tuple[Query, dict[str, str], str | None]] = {
    "positive_audit": (
        Query(
            components=("workflow", "data_table"),
            operations=("update", "read"),
            conditions=("historical_data",),
            categories=("data_integrity",),
            text="ordinary permit history after parent change",
            target="permit",
            limit=10,
        ),
        {
            "audit_history": "documented",
            "parent_lifecycle_operation": "documented",
            "scoped_mutation_policy": "documented",
            "owner_scoped_records": "documented",
            "configurable_report_grouping": "documented",
        },
        "DATA-013",
    ),
    "positive_recurrence": (
        Query(
            components=("background_job", "notification"),
            operations=("submit", "read"),
            conditions=("partial_completion",),
            categories=("state_workflow",),
            text="next occurrence after recurring run",
            target="scheduler",
            limit=10,
        ),
        {
            "recurring_schedule": "observed",
            "resource_lifecycle_management": "observed",
            "dependent_background_operation": "observed",
        },
        "STATE-013",
    ),
    "positive_protected": (
        Query(
            components=("settings_page", "form"),
            operations=("update", "read"),
            conditions=("configuration_change",),
            categories=("permissions_roles",),
            text="synthetic field masked after editor reopen",
            target="settings",
            limit=10,
        ),
        {
            "protected_configuration_fields": "documented",
            "supported_configuration_upgrade": "documented",
            "scoped_mutation_policy": "documented",
        },
        "ROLE-007",
    ),
    "negative_no_scheduler": (
        Query(
            components=("data_table", "search_field"),
            operations=("search", "filter"),
            excluded_components=("background_job", "notification"),
            target="public_catalog",
            limit=10,
        ),
        {
            "recurring_schedule": "absent",
            "resource_lifecycle_management": "absent",
            "dependent_background_operation": "absent",
            "parent_lifecycle_operation": "absent",
            "configurable_report_grouping": "absent",
            "owner_scoped_records": "absent",
        },
        None,
    ),
    "negative_no_protected_settings": (
        Query(
            components=("data_table", "search_field"),
            operations=("search", "read"),
            excluded_components=("settings_page", "form"),
            target="public_directory",
            limit=10,
        ),
        {
            "protected_configuration_fields": "absent",
            "audit_history": "absent",
            "configurable_report_grouping": "absent",
            "parent_lifecycle_operation": "absent",
            "owner_scoped_records": "absent",
        },
        None,
    ),
    "incomplete_history": (
        Query(
            domains=("generic_web",),
            text="history after a record change",
            target="history_registry",
            limit=10,
        ),
        {},
        "DATA-013",
    ),
}


def _evidence(
    query: Query, assertions: dict[str, str]
) -> tuple[CapabilityEvidence, ...]:
    return tuple(
        CapabilityEvidence(
            capability=name,
            status=status,  # type: ignore[arg-type]
            target=query.target,
            provenance="fictional context fixture",
        )
        for name, status in assertions.items()
    )


def _measure(root: Path, folder: Path) -> dict[str, object]:
    folder.mkdir(parents=True, exist_ok=True)
    retrieval = Retrieval(root, folder / "index.sqlite3")
    started = time.perf_counter()
    retrieval.build_index()
    build_ms = (time.perf_counter() - started) * 1000
    planner = HypothesisPlanner(HeuristicEngine(root, retrieval))
    cases: dict[str, object] = {}
    for name, (query, assertions, expected) in CASES.items():
        before = retrieval.search_patterns(query)
        gated = query.model_copy(
            update={"capability_evidence": _evidence(query, assertions)}
        )
        after = retrieval.search_patterns(gated)
        search_times: list[float] = []
        planning_times: list[float] = []
        for _ in range(15):
            started = time.perf_counter()
            retrieval.search_patterns(gated)
            search_times.append((time.perf_counter() - started) * 1000)
        hypothesis_query = HypothesisQuery(
            objective=query.text or f"Review fictional context {name}.",
            context=gated,
            target_id=query.target,
            limit=5,
            detail="compact",
        )
        for _ in range(5):
            started = time.perf_counter()
            planner.generate(hypothesis_query)
            planning_times.append((time.perf_counter() - started) * 1000)
        new_before = [item.id for item in before.results if item.id in NEW_IDS]
        new_after = [item for item in after.results if item.id in NEW_IDS]
        cases[name] = {
            "expected_rank": next(
                (i for i, item in enumerate(after.results, 1) if item.id == expected),
                None,
            ),
            "new_pattern_matches_before": new_before,
            "prerequisites_after": {
                item.id: item.prerequisite_status for item in new_after
            },
            "incompatible_retrieval_matches_after": sum(
                item.prerequisite_status in {"incompatible", "out_of_scope"}
                for item in new_after
            ),
            "unresolved_prerequisite_matches_after": sum(
                item.prerequisite_status == "conditional" for item in new_after
            ),
            "response_bytes_ungated_current_schema": len(
                before.model_dump_json().encode()
            ),
            "response_bytes_after": len(after.model_dump_json().encode()),
            "warm_search_median_ms": round(median(search_times), 3),
            "planning_median_ms": round(median(planning_times), 3),
        }
    return {
        "patterns": len(retrieval.catalog.patterns),
        "heuristics": len(retrieval.catalog.heuristics),
        "index_bytes": retrieval.index.stat().st_size,
        "build_ms": round(build_ms, 3),
        "cases": cases,
    }


def _scale(pattern_count: int, base: Path, folder: Path) -> dict[str, object]:
    root = folder / f"catalog-{pattern_count}"
    shutil.copytree(base, root)
    template = next((root / "patterns" / "input_validation").glob("INPUT-001.yaml"))
    source = template.read_text(encoding="utf-8")
    for index in range(10_000, 10_000 + pattern_count - 114):
        identifier = f"INPUT-{index}"
        duplicate = source.replace("id: INPUT-001", f"id: {identifier}", 1)
        (root / "patterns" / "input_validation" / f"{identifier}.yaml").write_text(
            duplicate, encoding="utf-8"
        )
    retrieval = Retrieval(root, folder / f"index-{pattern_count}.sqlite3")
    started = time.perf_counter()
    retrieval.build_index()
    build_ms = (time.perf_counter() - started) * 1000
    query = Query(
        components=("form",), operations=("update",), text="parent changes", limit=10
    )
    samples = []
    for _ in range(15):
        started = time.perf_counter()
        retrieval.search_patterns(query)
        samples.append((time.perf_counter() - started) * 1000)
    return {
        "patterns": len(retrieval.catalog.patterns),
        "index_bytes": retrieval.index.stat().st_size,
        "build_ms": round(build_ms, 3),
        "warm_search_median_ms": round(median(samples), 3),
    }


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="bugatlas-applicability-") as raw:
        folder = Path(raw)
        results = {
            "catalog": _measure(ROOT, folder / "current"),
            "synthetic_scale": {
                str(count): _scale(count, ROOT, folder) for count in (500, 1000)
            },
            "measurement_note": "Fictional synthetic cases. Serialized byte counts are not token counts or savings.",
        }
        print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
