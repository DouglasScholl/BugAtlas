#!/usr/bin/env python3
"""Compare static and outcome-aware rankings on fictional fixed sequences."""

from __future__ import annotations

import json
import statistics
import time
from datetime import UTC, datetime
from pathlib import Path

from bugatlas.adaptive_planning import adapt_plan
from bugatlas.hypothesis_planner import HypothesisPlan, InvestigationCandidate
from bugatlas.input_variation import VariationCase, VariationPlan
from bugatlas.sessions.analysis import coverage_for, opportunity_id
from bugatlas.sessions.models import (
    Activity,
    Budget,
    ContextVersion,
    Header,
    HypothesisSource,
    Investigation,
    InvestigationSpec,
    SessionContext,
    SessionExport,
    SessionScope,
    StoredObservation,
    StoredRelationship,
    Surface,
    Target,
)

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 7, tzinfo=UTC)
FINGERPRINT = "f" * 64
VARIATION_KINDS = ("equivalence_class", "boundary", "valid")


def stable_id(prefix: str, index: int, size: int) -> str:
    return f"{prefix}-{index:0>{size}}"


def make_candidate(
    case: dict[str, object], index: int, *, source: str
) -> InvestigationCandidate:
    case_id = str(case["id"])
    variations = tuple(
        VariationCase(
            id=f"VAR-{index:08x}{position:012x}",
            kind=kind,
            values={"observed_value": f"representative-{position}"},
            observation_dimensions=(str(case["area"]),),
        )
        for position, kind in enumerate(VARIATION_KINDS, start=1)
    )
    candidate_id = f"HYP-{index:024x}"
    return InvestigationCandidate(
        id=candidate_id,
        source=source,  # type: ignore[arg-type]
        state="ready",
        objective=f"Check the observed relationship in {case_id}.",
        observation_ids=(f"OBS-{index:024x}",),
        relationship_ids=(f"REL-{index:024x}",),
        failure_mechanism=f"The observed result may differ in {case_id}.",
        applicability_rationale="Grounded in the fictional observation sequence.",
        procedure=("Run one representative and compare the recorded result.",),
        variations=VariationPlan(
            cases=variations, omitted=(), assumptions=(), pairwise_bounded=False
        ),
        expected_relationship="The recorded relationship is retained.",
        oracle="Compare the observed outcomes.",
        oracle_provenance="observed_relationship",
        oracle_uncertainty="An observed example does not imply universal behavior.",
        effort="low" if source == "relationship" else "medium",
        expected_evidence=("Observed result",),
        authorization_constraints=("Use only the fictional authorized fixture.",),
        score=65 if source == "relationship" else 58,
        ranking_signals=("static source score",),
    )


def make_session(
    case: dict[str, object], primary: InvestigationCandidate, index: int
) -> SessionExport:
    target_id = f"target_{index:08x}"
    surface = Surface(target=target_id, component="component", operation="inspect")
    scope = SessionScope(
        environment="fictional disposable evaluation fixture",
        targets=(
            Target(
                id=target_id,
                label="Fictional area",
                components=("component",),
                operations=("inspect",),
            ),
        ),
        seeds=(surface,),
    )
    header = Header(
        id=f"SES-{index:032x}",
        objective="Compare static and adaptive exploratory priorities.",
        charter="Only fictional, synthetic records in the named disposable fixture are authorized.",
        scope=scope,
        constraints=(),
        budget=Budget(),
        catalog_fingerprint=FINGERPRINT,
        status="active",
        revision=4,
        context_revision=1,
        created_at=NOW,
        updated_at=NOW,
    )
    observation = StoredObservation(
        id=f"OBS-{index:024x}",
        fingerprint="a" * 64,
        created_revision=2,
        updated_revision=2,
        document={
            "observation": {
                "target": target_id,
                "component": "component",
                "operation": "inspect",
                "provenance": "observed",
            }
        },
    )
    observation_records = [observation]
    if bool(case["new_observation"]):
        observation_records.append(
            StoredObservation(
                id=f"OBS-{index + 1000:024x}",
                fingerprint="b" * 64,
                created_revision=4,
                updated_revision=4,
                document={
                    "observation": {
                        "target": target_id,
                        "component": "component",
                        "operation": "inspect",
                        "provenance": "observed",
                    }
                },
            )
        )
    outcome = str(case["outcome"])
    executed_case = case["executed_case"]
    executed = (
        ()
        if executed_case is None
        else (primary.variations.cases[int(executed_case)].id,)
    )
    status = "blocked" if outcome == "blocked" else "finished"
    normalized_outcome = "not_evaluated" if status == "blocked" else outcome
    prior = Investigation(
        id=f"INV-{index:032x}",
        context_revision=1,
        outcome_revision=3,
        spec=InvestigationSpec(
            opportunity_id=opportunity_id(surface),
            hypothesis=primary.objective,
            source=HypothesisSource(
                kind="generated",
                hypothesis_id=primary.id,
                catalog_fingerprint=FINGERPRINT,
            ),
            planned_variations=tuple(
                {
                    "id": item.id,
                    "kind": item.kind,
                    "dimensions": item.observation_dimensions,
                }
                for item in primary.variations.cases
            ),
            parent_candidate_id=primary.id,
            planned_relationship_ids=primary.relationship_ids,
        ),
        surface=surface,
        identity="c" * 64,
        status=status,
        outcome=normalized_outcome,  # type: ignore[arg-type]
        executed_variations=executed,
        partial_executed_variations=executed if status == "blocked" else (),
        progress_rationale="A prerequisite was unavailable."
        if status == "blocked"
        else None,
        created_at=NOW,
        updated_at=NOW,
    )
    return SessionExport(
        session=header,
        contexts=(
            ContextVersion(
                revision=1,
                session_revision=1,
                context=SessionContext(summary="Fictional evaluation context."),
                created_at=NOW,
            ),
        ),
        investigations=(prior,),
        activities=(Activity(revision=1, kind="created", timestamp=NOW),),
        observations=tuple(observation_records),
        relationships=(
            StoredRelationship(
                id=f"REL-{index:024x}",
                fingerprint="d" * 64,
                created_revision=2,
                updated_revision=2,
                document={"kind": "shared_data"},
                observation_ids=(observation.id,),
            ),
        ),
    )


def evaluate_group(cases: list[dict[str, object]]) -> dict[str, object]:
    rows = []
    for ordinal, case in enumerate(cases, start=1):
        primary = make_candidate(case, ordinal, source="relationship")
        secondary = make_candidate(case, ordinal + 100, source="invariant")
        third = make_candidate(case, ordinal + 200, source="catalog")
        static_candidates = tuple(
            sorted(
                (primary, secondary, third), key=lambda item: (-item.score, item.id)
            )[:3]
        )
        plan = HypothesisPlan(
            candidates=(primary, secondary, third),
            ready=(primary.id, secondary.id, third.id),
            conditional=(),
            context_discovery=(),
            inapplicable=(),
            omitted=(),
            context_suggestions=(),
            catalog_result=None,
            invariant_count=0,
            relationship_count=1,
            duplicate_count=0,
            truncated=False,
        )
        session = make_session(case, primary, ordinal)
        coverage = coverage_for(session)
        started = time.perf_counter_ns()
        adaptive = adapt_plan(
            plan,
            session,
            candidate_limit=3,
            remaining_interactions=int(case["budget"]),
        )
        latency_ms = (time.perf_counter_ns() - started) / 1_000_000
        static_repeat = any(item.id == primary.id for item in static_candidates)
        adaptive_repeat = any(item.id == primary.id for item in adaptive.candidates)
        serialized_static = len(
            json.dumps(
                [item.model_dump(mode="json") for item in static_candidates],
                separators=(",", ":"),
            ).encode()
        )
        serialized_adaptive = len(
            json.dumps(
                [item.model_dump(mode="json") for item in adaptive.candidates],
                separators=(",", ":"),
            ).encode()
        )
        rows.append(
            {
                "id": case["id"],
                "static_repeats_completed_candidate": static_repeat,
                "adaptive_repeats_completed_candidate": adaptive_repeat,
                "static_candidate_count": len(static_candidates),
                "adaptive_candidate_count": len(adaptive.candidates),
                "static_variation_kinds": len(
                    {
                        item.kind
                        for candidate in static_candidates
                        for item in candidate.variations.cases
                    }
                ),
                "adaptive_variation_kinds": len(
                    {
                        item.kind
                        for candidate in adaptive.candidates
                        for item in candidate.variations.cases
                    }
                ),
                "proposed_variations": sum(
                    len(item.variations.cases) for item in adaptive.candidates
                ),
                "reported_executed_variations": len(
                    session.investigations[0].executed_variations
                ),
                "variation_status_counts": coverage.variation_status_counts,
                "coverage_dimensions": {
                    name: {
                        "numerator": dimension.numerator,
                        "denominator": dimension.denominator,
                        "applicability": dimension.applicability,
                    }
                    for name, dimension in coverage.dimensions.items()
                },
                "budget_units": case["budget"],
                "estimated_selected_units": sum(
                    {"low": 1, "medium": 3, "high": 6}.get(item.effort, 3)
                    for item in adaptive.candidates
                ),
                "max_candidate_units": max(
                    (
                        {"low": 1, "medium": 3, "high": 6}.get(item.effort, 3)
                        for item in adaptive.candidates
                    ),
                    default=0,
                ),
                "serialized_static_bytes": serialized_static,
                "serialized_adaptive_bytes": serialized_adaptive,
                "adaptive_latency_ms": round(latency_ms, 4),
            }
        )
    return {
        "cases": rows,
        "static_recommendation_redundancy": sum(
            row["static_repeats_completed_candidate"] for row in rows
        ),
        "adaptive_recommendation_redundancy": sum(
            row["adaptive_repeats_completed_candidate"] for row in rows
        ),
        # The shortlist offers alternatives; since R4 each candidate must fit
        # the remaining budget on its own (ADR 0041).
        "adaptive_budget_violations": sum(
            row["max_candidate_units"] > row["budget_units"] for row in rows
        ),
        # Informational: the pre-R4 cumulative reading of the same shortlist.
        "shortlist_total_exceeds_budget": sum(
            row["estimated_selected_units"] > row["budget_units"] for row in rows
        ),
        "median_adaptive_bytes_per_candidate": int(
            statistics.median(
                row["serialized_adaptive_bytes"]
                / max(1, row["adaptive_candidate_count"])
                for row in rows
            )
        ),
        "median_adaptive_latency_ms": round(
            statistics.median(row["adaptive_latency_ms"] for row in rows), 4
        ),
        "median_static_serialized_bytes": int(
            statistics.median(row["serialized_static_bytes"] for row in rows)
        ),
        "median_adaptive_serialized_bytes": int(
            statistics.median(row["serialized_adaptive_bytes"] for row in rows)
        ),
    }


def main() -> None:
    fixtures = json.loads((ROOT / "evaluation/adaptive/scenarios.json").read_text())
    report = {
        "schema_version": "1.0",
        "method": "Static score ordering and the adaptive outcome-aware ranking receive the same three candidate envelopes, persisted prior outcome, variation history, newer observations, and interaction budget for each fictional case.",
        "limitations": fixtures["limitations"]
        + [
            "Local Python ranking latency only; no MCP or browser calls are executed by this offline script."
        ],
        "development": evaluate_group(fixtures["development"]),
        "held_out": evaluate_group(fixtures["held_out"]),
        "mcp_efficiency": "Measured separately by official STDIO regression and the matched Phase 09.4.6.4 workflow comparison.",
        "defect_discovery_claim": False,
    }
    output = ROOT / "evaluation/adaptive/report.json"
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
