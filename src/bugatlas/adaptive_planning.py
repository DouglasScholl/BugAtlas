"""Deterministic outcome-aware ranking over the existing hypothesis planner."""

from __future__ import annotations

import hashlib

from .hypothesis_planner import HypothesisPlan, InvestigationCandidate
from .sessions.models import Investigation, SessionExport

_EFFORT_UNITS = {"low": 1, "medium": 3, "high": 6}


def _followup_id(candidate_id: str, discriminator: str) -> str:
    digest = hashlib.sha256(f"{candidate_id}:{discriminator}".encode()).hexdigest()[:24]
    return f"HYP-{digest}"


def _history(
    candidate: InvestigationCandidate, investigations: tuple[Investigation, ...]
) -> tuple[Investigation, ...]:
    return tuple(
        item
        for item in investigations
        if candidate.id in item.candidate_ids
        or item.spec.parent_candidate_id == candidate.id
    )


def _adapt_candidate(
    candidate: InvestigationCandidate,
    history: tuple[Investigation, ...],
    session: SessionExport,
) -> InvestigationCandidate | None:
    if not history:
        return candidate
    item = max(history, key=lambda record: (record.updated_at, record.id))
    if item.status in {"planned", "in_progress", "deferred"}:
        return None
    if item.status == "blocked":
        cited: list[dict[str, object]] = []
        for record in session.observations:
            raw = record.document.get("observation", {})
            if record.id in candidate.observation_ids and isinstance(raw, dict):
                cited.append(raw)
        cited_anchors = tuple(
            {
                name: record.get(name)
                for name in ("target", "component", "operation", "condition")
                if record.get(name) is not None
            }
            for record in cited
        )
        newer: list[str] = []
        for record in session.observations:
            raw = record.document.get("observation", {})
            newer_than_outcome = max(
                record.created_revision, record.updated_revision
            ) > (item.outcome_revision or item.context_revision)
            agrees = isinstance(raw, dict) and any(
                all(raw.get(name) == value for name, value in anchor.items())
                for anchor in cited_anchors
                if anchor.get("target") is not None
                and anchor.get("operation") is not None
            )
            if newer_than_outcome and agrees:
                newer.append(record.id)
        if not newer:
            return None
        executed = {
            value
            for record in history
            for value in (
                *record.executed_variations,
                *record.partial_executed_variations,
            )
        }
        blocked_cases = tuple(
            case.model_copy(
                update={"status": "blocked" if case.id in executed else "untested"}
            )
            for case in candidate.variations.cases
        )
        return candidate.model_copy(
            update={
                "id": _followup_id(
                    candidate.id, "prerequisite-change:" + ":".join(newer[:8])
                ),
                "parent_candidate_id": candidate.id,
                "strategy": "increase_depth",
                "variations": candidate.variations.model_copy(
                    update={"cases": blocked_cases}
                ),
                "score": min(100.0, candidate.score + 20),
                "ranking_signals": (
                    *candidate.ranking_signals,
                    "blocked investigation reconsidered after newer observations changed available prerequisites",
                ),
            }
        )
    if item.outcome == "suspected_defect":
        executed = {value for record in history for value in record.executed_variations}
        focused = tuple(
            case.model_copy(
                update={"status": "failed" if case.id in executed else "proposed"}
            )
            for case in candidate.variations.cases
            if not executed or case.id in executed
        )
        return candidate.model_copy(
            update={
                "id": _followup_id(candidate.id, "focused-reproduction"),
                "parent_candidate_id": candidate.id,
                "strategy": "verify_suspected_defect",
                "objective": f"Reproduce and validate the suspected behavior: {candidate.objective}",
                "procedure": (
                    "Repeat the recorded conditions and the same reported variation, if available.",
                    "Capture the expected and actual result with a sanitized evidence reference.",
                    "Change one condition at a time to check whether the behavior is repeatable.",
                ),
                "variations": candidate.variations.model_copy(
                    update={"cases": focused}
                ),
                "score": min(100.0, candidate.score + 35),
                "ranking_signals": (
                    *candidate.ranking_signals,
                    "focused follow-up selected because a prior outcome was suspected_defect",
                    "reproduction evidence is needed; this signal is not a defect probability",
                ),
            }
        )
    if item.outcome in {"passed", "confirmed_defect", "inconclusive"}:
        executed = {value for record in history for value in record.executed_variations}
        remaining = tuple(
            case.model_copy(update={"status": "untested"})
            for case in candidate.variations.cases
            if case.id not in executed
        )
        if not remaining:
            return None
        label = "passed representative" if item.outcome == "passed" else item.outcome
        return candidate.model_copy(
            update={
                "id": _followup_id(
                    candidate.id, "remaining:" + ":".join(case.id for case in remaining)
                ),
                "parent_candidate_id": candidate.id,
                "strategy": "vary_conditions",
                "objective": f"Test unexecuted variations after the {label}: {candidate.objective}",
                "variations": candidate.variations.model_copy(
                    update={"cases": remaining}
                ),
                "score": max(
                    0.0, candidate.score - (8 if item.outcome == "passed" else 3)
                ),
                "ranking_signals": (
                    *candidate.ranking_signals,
                    f"prior outcome was {item.outcome}; only unexecuted variation cases remain available",
                    "a passing representative does not validate other input conditions",
                ),
            }
        )
    return None


def recover_registered_followup(
    plan: HypothesisPlan, session: SessionExport, candidate_id: str
) -> InvestigationCandidate | None:
    """Rebuild the procedure for a registered adaptive follow-up on detail reads."""
    for original in plan.candidates:
        history = _history(original, session.investigations)
        registered = next(
            (item for item in history if candidate_id in item.candidate_ids),
            None,
        )
        if registered is None:
            continue
        previous = tuple(item for item in history if item.id != registered.id)
        recovered = _adapt_candidate(original, previous, session)
        if recovered is not None and recovered.id == candidate_id:
            return recovered
    return None


def adapt_plan(
    plan: HypothesisPlan,
    session: SessionExport,
    *,
    candidate_limit: int,
    remaining_interactions: int | None,
) -> HypothesisPlan:
    """Use persisted outcomes and budgets to rank a bounded, diverse shortlist."""
    if session.session.status != "active":
        return plan
    candidates: list[InvestigationCandidate] = []
    diagnostics = set(plan.diagnostics)
    for original in plan.candidates:
        if original.state == "inapplicable":
            continue
        history = _history(original, session.investigations)
        item = (
            max(history, key=lambda record: (record.updated_at, record.id))
            if history
            else None
        )
        candidate = _adapt_candidate(original, history, session)
        if candidate is None:
            diagnostics.add("previously_investigated")
            continue
        effort = _EFFORT_UNITS.get(candidate.effort, 3)
        if remaining_interactions is not None and remaining_interactions < effort:
            diagnostics.add("budget_restrictions")
            continue
        observed_revision = max(
            (record.created_revision for record in session.observations), default=0
        )
        evidence_baseline = (
            (item.outcome_revision or item.context_revision) if item else 0
        )
        new_evidence = observed_revision > evidence_baseline
        cost_points = {"low": 3.0, "medium": 0.0, "high": -5.0}.get(
            candidate.effort, -1.0
        )
        oracle_points = (
            5.0 if candidate.oracle_provenance == "stated_requirement" else 2.0
        )
        score = (
            candidate.score
            + cost_points
            + oracle_points
            + (8.0 if new_evidence else 0.0)
        )
        strategy = candidate.strategy
        if item is None and candidate.source == "relationship":
            strategy = "investigate_relationship"
        elif item is None and candidate.source == "catalog":
            strategy = "explore_functionality"
        elif item is None and candidate.variations.cases:
            strategy = "vary_conditions"
        if (
            item is None
            and candidate.relationship_ids
            and candidate.oracle_provenance == "stated_requirement"
        ):
            strategy = "compare_equivalent_operations"
        signals = (
            *candidate.ranking_signals,
            f"estimated effort={candidate.effort} ({effort} agent-reported interaction units)",
            "oracle basis=" + candidate.oracle_provenance,
            "newer observation evidence available"
            if new_evidence
            else "no newer observation evidence",
            "candidate score is an explainable ordering signal, not a calibrated defect probability",
        )
        candidates.append(
            candidate.model_copy(
                update={
                    "score": min(100.0, max(0.0, score)),
                    "strategy": strategy,
                    "ranking_signals": signals,
                }
            )
        )

    parent_child_invariants = {
        (
            item.target_id,
            frozenset(item.relationship_ids),
            frozenset(item.observation_ids),
        )
        for item in candidates
        if item.invariant_family == "parent_child" and item.state == "ready"
    }
    candidates = [
        item
        for item in candidates
        if not (
            item.source == "relationship"
            and item.deduplication_context == "parent_child"
            and (
                item.target_id,
                frozenset(item.relationship_ids),
                frozenset(item.observation_ids),
            )
            in parent_child_invariants
        )
    ]

    # Greedy source/relationship diversification prevents a cheap single family
    # from taking every slot when several useful areas have comparable value.
    selected: list[InvestigationCandidate] = []
    remaining = sorted(candidates, key=lambda item: (-item.score, item.id))
    spent_estimate = 0
    while remaining and len(selected) < max(1, min(candidate_limit, 20)):

        def adjusted(item: InvestigationCandidate) -> tuple[float, str]:
            repeated_source = any(prior.source == item.source for prior in selected)
            repeated_rel = any(
                set(prior.relationship_ids) & set(item.relationship_ids)
                for prior in selected
            )
            diversity = (5 if repeated_source else 0) + (4 if repeated_rel else 0)
            return item.score - diversity, item.id

        chosen = min(remaining, key=lambda item: (-adjusted(item)[0], item.id))
        remaining.remove(chosen)
        estimated_effort = _EFFORT_UNITS.get(chosen.effort, 3)
        if (
            remaining_interactions is not None
            and spent_estimate + estimated_effort > remaining_interactions
        ):
            continue
        if selected and any(
            prior.deduplication_context != chosen.deduplication_context
            for prior in selected
        ):
            chosen = chosen.model_copy(
                update={
                    "strategy": "switch_functional_area",
                    "ranking_signals": (
                        *chosen.ranking_signals,
                        "selected a different functional context after accounting for repeated-source marginal value",
                    ),
                }
            )
        selected.append(chosen)
        spent_estimate += estimated_effort
    return plan.model_copy(
        update={
            "candidates": tuple(selected),
            "diagnostics": tuple(sorted(diagnostics)),
        }
    )
