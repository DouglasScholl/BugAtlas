"""Evaluate the offline observation planner on independent fictional fixtures."""

from __future__ import annotations

import argparse
import json
import platform
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter
from typing import Any, Literal, cast

from bugatlas.context import Query
from bugatlas.heuristic_engine import HeuristicEngine
from bugatlas.hypothesis_models import HypothesisQuery
from bugatlas.hypothesis_planner import HypothesisPlanner
from bugatlas.invariants import InvariantDefinition, invariant_definitions
from bugatlas.retrieval import Retrieval
from bugatlas.sessions.observations import (
    InputDimension,
    Observation,
    ObservationDraft,
    Provenance,
    Relationship,
)

ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE = ROOT / "knowledge"
FIXTURE_DIR = ROOT / "evaluation/invariants"


Fixture = dict[str, Any]
ObservationKind = Literal[
    "feature",
    "component",
    "entity",
    "attribute",
    "operation",
    "value",
    "constraint",
    "state",
    "transition",
    "derived_value",
    "condition",
    "note",
]


def fixtures() -> tuple[Fixture, ...]:
    result: list[Fixture] = []
    for filename in ("development_cases.json", "held_out_cases.json"):
        suite = cast(
            dict[str, Any],
            json.loads((FIXTURE_DIR / filename).read_text(encoding="utf-8")),
        )
        result.extend(cast(list[Fixture], suite["cases"]))
    return tuple(result)


def make_records(
    case: Fixture, index: int, definitions: dict[str, InvariantDefinition]
) -> tuple[tuple[Observation, ...], tuple[Relationship, ...]]:
    definition = definitions[case["expected_family"]]
    provenance: Provenance = (
        "stated_requirement" if case.get("requires_condition") else "observed"
    )
    dimensions = tuple(
        InputDimension.model_validate(item) for item in case.get("dimensions", ())
    )
    records: list[Observation] = []
    for offset, kind in enumerate(definition.required_kinds, start=1):
        observation_id = f"OBS-{index:08x}{offset:016x}"
        draft = ObservationDraft(
            kind=cast(ObservationKind, kind),
            subject=f"{case['domain']} {kind}",
            detail=case.get("requires_condition"),
            target="synthetic_target",
            operation="update",
            attribute="value",
            provenance=provenance,
            confidence="medium" if provenance == "inferred" else None,
            state=case.get("state") if kind == "state" else None,
            dimensions=dimensions if offset == 1 else (),
        )
        records.append(
            Observation(
                id=observation_id,
                session_revision=1,
                created_revision=1,
                updated_revision=1,
                observation=draft,
                fingerprint=(f"{index:032x}{offset:032x}"),
            )
        )
    relationship_id = f"REL-{index:024x}"
    relationship = Relationship(
        id=relationship_id,
        session_revision=1,
        created_revision=1,
        updated_revision=1,
        kind=case["relationship"],
        observation_ids=tuple(item.id for item in records),
        description=f"Observed {case['relationship'].replace('_', ' ')} in fictional {case['domain']} fixture.",
        provenance="observed",
        fingerprint=(f"{index:064x}"),
    )
    return tuple(records), (relationship,)


def query_for(case: Fixture, observations: tuple[Observation, ...]) -> HypothesisQuery:
    return HypothesisQuery(
        objective=f"Investigate the recorded {case['domain']} behavior",
        context=Query(
            domains=(case["domain"],),
            components=("form",),
            operations=("update",),
            observations=tuple(item.observation.subject for item in observations),
            origins={"components": "observed", "operations": "observed"},
        ),
        limit=5,
        max_candidates=60,
        max_generated=30,
    )


def payload_size(value: object) -> int:
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


def evaluate() -> dict[str, Any]:
    cases = fixtures()
    definitions: dict[str, InvariantDefinition] = {
        item.id: item for item in invariant_definitions()
    }
    previous_counts: list[int] = []
    candidate_counts: list[int] = []
    grounded: list[float] = []
    labeled_family_hits = 0
    family_denominator = 0
    duplicate_counts: list[int] = []
    payloads: list[int] = []
    latencies: list[float] = []
    variation_kinds: set[str] = set()
    oracle_counts: dict[str, int] = {}
    effort_steps: list[int] = []
    disclosed_assumptions: set[str] = set()
    deterministic = True
    excluded_violations = 0
    per_case: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="bugatlas-invariant-eval-") as tmp:
        retrieval = Retrieval(KNOWLEDGE, Path(tmp) / "index.sqlite3")
        if retrieval.get_index_status().state != "valid":
            retrieval.build_index()
        previous_engine = HeuristicEngine(KNOWLEDGE, retrieval)
        planner = HypothesisPlanner(previous_engine)
        for index, case in enumerate(cases, start=1):
            observations, relationships = make_records(case, index, definitions)
            query = query_for(case, observations)
            started = perf_counter()
            previous = previous_engine.generate_hypotheses(query)
            plan = planner.generate(
                query, observations=observations, relationships=relationships, budget=12
            )
            elapsed_ms = (perf_counter() - started) * 1000
            again = planner.generate(
                query, observations=observations, relationships=relationships, budget=12
            )
            deterministic = deterministic and plan.model_dump(
                mode="json"
            ) == again.model_dump(mode="json")
            previous_counts.append(len(previous.results))
            candidate_counts.append(len(plan.candidates))
            cited = sum(
                bool(
                    item.observation_ids
                    or item.relationship_ids
                    or item.catalog_hypothesis_id
                )
                for item in plan.candidates
            )
            grounded.append(cited / len(plan.candidates) if plan.candidates else 1.0)
            duplicates = plan.duplicate_count
            duplicate_counts.append(duplicates)
            family_denominator += 1
            labeled_family_hits += any(
                item.invariant_family == case["expected_family"]
                for item in plan.candidates
            )
            for item in plan.candidates:
                oracle_counts[item.oracle_provenance] = (
                    oracle_counts.get(item.oracle_provenance, 0) + 1
                )
                variation_kinds.update(
                    case_item.kind for case_item in item.variations.cases
                )
                disclosed_assumptions.update(
                    assumption
                    for variation in item.variations.cases
                    for assumption in variation.assumptions
                )
                setup_steps = item.variations.estimated_setup_operations
                verification_steps = item.variations.estimated_verification_checks
                if setup_steps is not None and verification_steps is not None:
                    effort_steps.append(setup_steps + verification_steps)
                excluded_violations += any(
                    reference
                    for reference in item.observation_ids
                    if any(
                        row.id == reference and row.observation.provenance == "excluded"
                        for row in observations
                    )
                )
            record = plan.model_dump(mode="json")
            payload = payload_size(record)
            payloads.append(payload)
            latencies.append(elapsed_ms)
            per_case.append(
                {
                    "id": case["id"],
                    "split": case["split"],
                    "catalog_candidates_before": len(previous.results),
                    "candidates_after": len(plan.candidates),
                    "ready": len(plan.ready),
                    "conditional": len(plan.conditional),
                    "context_suggestions": len(plan.context_suggestions),
                    "labeled_family_present": any(
                        item.invariant_family == case["expected_family"]
                        for item in plan.candidates
                    ),
                    "payload_bytes": payload,
                    "latency_ms": round(elapsed_ms, 3),
                }
            )

        negative = cast(
            dict[str, Any],
            json.loads(
                (FIXTURE_DIR / "negative_cases.json").read_text(encoding="utf-8")
            ),
        )
        negative_results = []
        for case in negative["cases"]:
            mode = case["mode"]
            if mode == "empty":
                plan = planner.generate(
                    HypothesisQuery(objective="Discover what can be investigated")
                )
            else:
                case_fixture = {
                    "expected_family": case.get("expected_family", "view_consistency"),
                    "domain": "fictional",
                    "relationship": case.get("relationship", "shared_data"),
                }
                eval_records, eval_relationships = make_records(
                    case_fixture,
                    1000,
                    definitions,
                )
                if mode == "conflict":
                    eval_records = tuple(
                        item.model_copy(
                            update={
                                "observation": item.observation.model_copy(
                                    update={
                                        "target": "view_one"
                                        if index == 0
                                        else "view_two",
                                        "value": "value-one"
                                        if index == 0
                                        else "value-two",
                                    }
                                )
                            }
                        )
                        for index, item in enumerate(eval_records)
                    )
                elif mode in {"unknown", "excluded"}:
                    provenance = "unknown" if mode == "unknown" else "excluded"
                    eval_records = tuple(
                        item.model_copy(
                            update={
                                "observation": item.observation.model_copy(
                                    update={"provenance": provenance}
                                )
                            }
                        )
                        for item in eval_records
                    )
                rel = eval_relationships[0]
                if mode in {"weak", "excluded"}:
                    provenance = "inferred" if mode == "weak" else "excluded"
                    rel = rel.model_copy(
                        update={
                            "provenance": provenance,
                            "confidence": "low" if mode == "weak" else None,
                        }
                    )
                plan = planner.generate(
                    HypothesisQuery(objective="Check the recorded fictional context"),
                    observations=eval_records,
                    relationships=(rel,),
                    budget=1,
                )
            ready = bool(plan.ready)
            unsupported_visible = any(
                "No cited relationship kind supports this invariant" in reason
                for _, reason in plan.omitted
            )
            passed = ready is case["expected_ready"]
            if case.get("unsupported_visible"):
                passed = passed and unsupported_visible
            negative_results.append(
                {
                    "id": case["id"],
                    "ready": ready,
                    "expected_ready": case["expected_ready"],
                    "unsupported_visible": unsupported_visible,
                    "pass": passed,
                }
            )

    return {
        "schema_version": "1",
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
        },
        "method": "Same independent fictional observation records and HypothesisQuery are passed to the previous catalog generator and the new composite planner. Labels identify expected invariant families only; they do not represent defects or real-world quality.",
        "development_cases": sum(item["split"] == "development" for item in cases),
        "held_out_cases": sum(item["split"] == "held_out" for item in cases),
        "metrics": {
            "previous_catalog_candidate_median": median(previous_counts),
            "new_candidate_median": median(candidate_counts),
            "labeled_family_availability": labeled_family_hits / family_denominator,
            "contextual_grounding_mean": round(sum(grounded) / len(grounded), 4),
            "oracle_provenance_counts": dict(sorted(oracle_counts.items())),
            "variation_kinds": sorted(variation_kinds),
            "duplicate_candidates": sum(duplicate_counts),
            "duplicate_rate": round(
                sum(duplicate_counts)
                / max(1, sum(candidate_counts) + sum(duplicate_counts)),
                4,
            ),
            "explicit_exclusion_violations": excluded_violations,
            "deterministic": deterministic,
            "estimated_setup_plus_verification_median": median(effort_steps)
            if effort_steps
            else 0,
            "payload_bytes_median": median(payloads),
            "payload_bytes_max": max(payloads, default=0),
            "planning_latency_ms_median": round(median(latencies), 3)
            if latencies
            else 0,
            "disclosed_variation_assumptions": len(disclosed_assumptions),
        },
        "negative_cases": negative_results,
        "cases": per_case,
        "limitations": [
            "Fixture labels are author judgments and have not undergone independent semantic review.",
            "Counts, timing, and structural matching do not establish defect discovery improvements.",
            "The previous engine can use catalog and query context but does not consume structured observation relationships.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=FIXTURE_DIR / "report.json")
    args = parser.parse_args()
    report = evaluate()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report["metrics"], ensure_ascii=False, indent=2))
    return (
        0
        if report["metrics"]["deterministic"]
        and all(item["pass"] for item in report["negative_cases"])
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
