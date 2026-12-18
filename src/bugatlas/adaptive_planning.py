"""Deterministic outcome-aware ranking over the existing hypothesis planner."""

from __future__ import annotations

import hashlib
import os
from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from typing import Literal

from . import value_model
from .evidence_quality import entity_key
from .hypothesis_planner import (
    HypothesisPlan,
    InvestigationCandidate,
    InvestigationStrategy,
)
from .investigation_memory import newer_readings
from .sessions.models import Investigation, SessionExport, Surface
from .sessions.observations import Observation as SavedObservation

REPRODUCE_PREFIX = "Reproduce and validate the suspected behavior:"
# Sources whose single fact a passing, evidenced result closes: re-testing them
# "with other variations" would only restate the verified fact.
CLOSED_BY_PASS = frozenset({"domain", "invariant"})
_REOPENABLE = frozenset(
    {"passed", "suspected_defect", "confirmed_defect", "inconclusive"}
)

_EFFORT_UNITS = {"low": 1, "medium": 3, "high": 6}
# Internal rollback switch for controlled comparison (R2 section 5.4). It is
# not a public contract and never changes authorization or candidate content.
RANKING_ENV = "BUGATLAS_RANKING_MODEL"


def resolve_ranking_model(value: str | None = None) -> Literal["v1", "v2"]:
    """Explicit value, else the environment switch; anything but v1 means v2."""
    chosen = value or os.environ.get(RANKING_ENV) or "v2"
    return "v1" if chosen == "v1" else "v2"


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
        or (
            candidate.fact_key is not None
            and item.spec.source.fact_key == candidate.fact_key
        )
        # The agent's own test that cited the candidate's stated requirement on
        # the same target already investigated that requirement.
        or (
            bool(candidate.requirement_ids)
            and item.spec.spontaneous_discovery is not None
            and (
                candidate.target_id is None
                or item.surface.target == candidate.target_id
            )
            and set(candidate.requirement_ids)
            <= set(item.spec.spontaneous_discovery.observation_ids)
        )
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
    later = _newer_evidence(candidate, item, session)
    if later and item.outcome in {
        "passed",
        "suspected_defect",
        "confirmed_defect",
        "inconclusive",
    }:
        return candidate.model_copy(
            update={
                "id": _followup_id(candidate.id, "new-evidence:" + ":".join(later[:8])),
                "parent_candidate_id": candidate.id,
                "strategy": "increase_depth",
                "objective": f"Re-check after a later reading: {candidate.objective}",
                "score": min(100.0, candidate.score + 15),
                "ranking_signals": (
                    *candidate.ranking_signals,
                    f"reopened: {len(later)} later reading(s) re-read what the earlier {item.outcome} result covered",
                    "the earlier result is kept; the later reading may confirm or contradict it",
                ),
            }
        )
    if item.outcome == "suspected_defect" and any(
        record.spec.hypothesis.startswith(REPRODUCE_PREFIX) for record in history
    ):
        # The suspicion was already reproduced once; repeating the same
        # reproduction adds no information without a new reading.
        return None
    if (
        item.outcome == "passed"
        and item.evidence
        and candidate.source in CLOSED_BY_PASS
        and candidate.fact_key is not None
    ):
        return None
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
                "objective": f"{REPRODUCE_PREFIX} {candidate.objective}",
                "procedure": (
                    "Repeat the recorded read-only steps and the same reported variation, if available.",
                    "Capture the expected and actual result with a sanitized evidence reference.",
                    "Vary one displayed control at a time only where the charter authorizes that operation; otherwise record what stays unverified.",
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


def _newer_evidence(
    candidate: InvestigationCandidate, item: Investigation, session: SessionExport
) -> tuple[str, ...]:
    """Later readings of what a finished investigation checked (see investigation_memory)."""
    if not candidate.observation_ids or item.outcome not in _REOPENABLE:
        return ()
    after = item.outcome_revision or item.context_revision
    records = []
    for stored in session.observations:
        try:
            records.append(SavedObservation.model_validate(stored.document))
        except ValueError:
            continue  # a malformed record is never evidence
    cited = tuple(r for r in records if r.id in candidate.observation_ids)
    return newer_readings(cited, records, after) if cited else ()


_EQUIVALENT_OUTCOMES = frozenset({"passed", "suspected_defect", "confirmed_defect"})


def _records(session: SessionExport) -> dict[str, SavedObservation]:
    records: dict[str, SavedObservation] = {}
    for stored in session.observations:
        try:
            record = SavedObservation.model_validate(stored.document)
        except ValueError:
            continue  # a malformed record is never evidence
        records[record.id] = record
    return records


def _covered_views(
    item: Investigation,
    cited: dict[str, tuple[str, ...]],
    records: dict[str, SavedObservation],
) -> dict[object, set[str]]:
    """Targets an executed check actually read, per entity.

    The readings are those its candidate cited plus those its evidence names.
    """
    ids = {value for key in item.candidate_ids for value in cited.get(key, ())}
    refs = {note.reference for note in (*item.evidence, *item.partial_evidence)}
    covered: dict[object, set[str]] = {}
    for record in records.values():
        draft = record.observation
        if record.id not in ids and not refs.intersection(draft.evidence):
            continue
        key = entity_key(record)
        if key and draft.target:
            covered.setdefault(key, set()).add(draft.target)
    return covered


def equivalent_check(
    candidate: InvestigationCandidate,
    plan: HypothesisPlan,
    session: SessionExport,
    records: dict[str, SavedObservation] | None = None,
) -> Investigation | None:
    """A finished check, under another title, that already read the same views.

    It applies when every reading the candidate cites names one entity and a
    target that a finished cross-view check (two or more targets of that same
    entity) already read. Two routes to one source are one target, so they never
    stand in for an independent consumer.
    """
    if candidate.id not in plan.agreement:
        return None
    records = _records(session) if records is None else records
    cited = [records[value] for value in candidate.observation_ids if value in records]
    keys = {entity_key(record) for record in cited}
    targets = {record.observation.target for record in cited}
    if not cited or len(keys) != 1 or None in keys or None in targets:
        return None
    (key,) = keys
    by_candidate = {item.id: item.observation_ids for item in plan.candidates}
    found: list[Investigation] = []
    for item in session.investigations:
        if (
            item.outcome not in _EQUIVALENT_OUTCOMES
            or candidate.id in item.candidate_ids
            or not any(key in plan.agreement for key in item.candidate_ids)
        ):
            continue
        views = _covered_views(item, by_candidate, records).get(key, set())
        if len(views) >= 2 and targets <= views:
            found.append(item)
    return max(found, key=lambda item: (item.updated_at, item.id)) if found else None


def _tie(item: InvestigationCandidate) -> tuple[str, str, str]:
    """Order for equal scores that the same facts reproduce in every session.

    Candidate IDs hash session-specific observation IDs, so ordering ties by ID
    alone made the shortlist differ between sessions with identical facts.
    """
    return (item.objective, item.failure_mechanism, item.id)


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
            # A follow-up offered but not yet executed has no investigation of
            # its own; rebuild it from the parent's history.
            offered = _adapt_candidate(original, history, session)
            if offered is not None and offered.id == candidate_id:
                return offered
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
    ranking_model: str | None = None,
    focus: str | None = None,
    surface_of: Callable[[InvestigationCandidate], Surface | None] | None = None,
    anchored_only: bool = False,
) -> HypothesisPlan:
    """Use persisted outcomes and budgets to rank a bounded, diverse shortlist."""
    if resolve_ranking_model(ranking_model) == "v1":
        return adapt_plan_v1(
            plan,
            session,
            candidate_limit=candidate_limit,
            remaining_interactions=remaining_interactions,
        )
    return adapt_plan_v2(
        plan,
        session,
        candidate_limit=candidate_limit,
        remaining_interactions=remaining_interactions,
        focus=focus,
        surface_of=surface_of,
        anchored_only=anchored_only,
    )


def _initial_strategy(
    candidate: InvestigationCandidate, item: Investigation | None
) -> InvestigationStrategy:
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
    return strategy


def _without_covered_parent_child(
    candidates: list[InvestigationCandidate],
) -> list[InvestigationCandidate]:
    parent_child_invariants = {
        (
            item.target_id,
            frozenset(item.relationship_ids),
            frozenset(item.observation_ids),
        )
        for item in candidates
        if item.invariant_family == "parent_child" and item.state == "ready"
    }
    return [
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


def _tier(item: InvestigationCandidate) -> int:
    """Executable or supported work first; unsupported conditional work after it.

    A non-ready candidate whose oracle is a stated requirement or an observed
    relationship is supported: its remaining step is prerequisite or context
    discovery toward an authoritative expectation, and the evidence factor
    already discounts it. A non-ready candidate resting on catalog or
    exploratory expectations does not outrank executable work.
    """
    if item.state == "ready" or item.oracle_provenance in {
        "stated_requirement",
        "observed_relationship",
    }:
        return 0
    return 1


_ANCHORABLE_STATES = frozenset({"ready", "conditional", "context_discovery"})


def adapt_plan_v2(
    plan: HypothesisPlan,
    session: SessionExport,
    *,
    candidate_limit: int,
    remaining_interactions: int | None,
    focus: str | None = None,
    surface_of: Callable[[InvestigationCandidate], Surface | None] | None = None,
    anchored_only: bool = False,
) -> HypothesisPlan:
    """Exploratory value model ranking (R2 section 5.2).

    Executable (ready) work comes before conditional and context-discovery
    candidates; a basic check that establishes a conditional candidate's
    prerequisite is promoted as the prerequisite-discovery step. Each candidate
    is checked against the remaining budget on its own.
    """
    if session.session.status != "active":
        return plan
    context = value_model.RankingContext.build(
        session, focus=focus, surface_of=surface_of
    )
    diagnostics = set(plan.diagnostics)
    records = _records(session)
    candidates: list[InvestigationCandidate] = []
    unanchored: list[InvestigationCandidate] = []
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
        twin = (
            equivalent_check(original, plan, session, records)
            if candidate is not None and not history
            else None
        )
        if twin is not None and candidate is not None:
            later = _newer_evidence(candidate, twin, session)
            candidate = (
                candidate.model_copy(
                    update={
                        "ranking_signals": (
                            *candidate.ranking_signals,
                            f"reopened: {len(later)} later reading(s) changed what an equivalent {twin.outcome} check read",
                        )
                    }
                )
                if later
                else None
            )
        if candidate is None:
            diagnostics.add("previously_investigated")
            continue
        units = value_model.EFFORT_UNITS[candidate.effort]
        if remaining_interactions is not None and units > remaining_interactions:
            # Per-candidate feasibility: earlier selections do not consume the budget.
            diagnostics.add("budget_restrictions")
            continue
        if (
            anchored_only
            and surface_of is not None
            and candidate.state in _ANCHORABLE_STATES
            and surface_of(candidate) is None
        ):
            # Rank exactly the set an interface can show; unanchored candidates
            # are listed after the selection so callers can still count them.
            unanchored.append(candidate)
            continue
        candidates.append(
            candidate.model_copy(
                update={"strategy": _initial_strategy(candidate, item)}
            )
        )
    candidates = _without_covered_parent_child(candidates)

    values = {item.id: value_model.valuate(item, context) for item in candidates}
    streak_family, streak = context.streak
    if streak >= value_model.REPETITION_LIMIT and any(
        value.family != streak_family for value in values.values()
    ):
        values = {
            key: replace(
                value,
                priority=round(value.priority * value_model.REPETITION_FACTOR, 4),
                repeated=True,
            )
            if value.family == streak_family
            else value
            for key, value in values.items()
        }
    priority = {key: value.priority for key, value in values.items()}
    promoted: dict[str, str] = {}
    for gated in sorted(candidates, key=lambda item: (-priority[item.id], _tie(item))):
        if gated.state != "conditional":
            continue
        # One prerequisite-discovery step per conditional candidate: the
        # strongest ready basic check that its stated prerequisite names.
        links = [
            check
            for check in candidates
            if check.id not in promoted
            and values[check.id].basic
            and priority[gated.id] > priority[check.id]
            and value_model.gates(check, gated, context)
        ]
        if links:
            check = min(links, key=lambda item: (-priority[item.id], _tie(item)))
            priority[check.id] = priority[gated.id]
            promoted[check.id] = gated.id
    only_low = (
        remaining_interactions is not None
        and remaining_interactions < (value_model.EFFORT_UNITS["medium"])
    )

    limit = max(1, min(candidate_limit, 20))
    selected: list[InvestigationCandidate] = []
    adjusted_scores: dict[str, float] = {}
    deferred_basic: list[str] = []
    pool = sorted(candidates, key=lambda item: (-priority[item.id], _tie(item)))
    while pool and len(selected) < limit:
        tier = min(_tier(item) for item in pool)
        family_counts = Counter(values[item.id].family for item in selected)
        source_counts: Counter[str] = Counter(item.source for item in selected)

        def adjusted(
            item: InvestigationCandidate,
            families: Counter[tuple[str, str]] = family_counts,
            sources: Counter[str] = source_counts,
        ) -> float:
            return (
                priority[item.id]
                * value_model.SAME_FAMILY ** families[values[item.id].family]
                * value_model.SAME_SOURCE ** sources[item.source]
            )

        eligible = [item for item in pool if _tier(item) == tier]
        basic_in_top = sum(1 for item in selected if values[item.id].basic)
        if len(selected) < value_model.TOP and not only_low:
            alternatives = [item for item in eligible if not values[item.id].basic]
            if basic_in_top >= value_model.BASIC_TOP_LIMIT and alternatives:
                held = [
                    item
                    for item in eligible
                    if values[item.id].basic and item.id not in promoted
                ]
                deferred_basic.extend(
                    item.id for item in held if item.id not in deferred_basic
                )
                eligible = [item for item in eligible if item not in held] or eligible
        chosen = min(eligible, key=lambda item: (-adjusted(item), _tie(item)))
        prerequisite = next(
            (item for item in pool if promoted.get(item.id) == chosen.id), None
        )
        if prerequisite is not None:
            # A promoted check is the prerequisite-discovery step: it always
            # comes before the conditional candidate it establishes.
            chosen = prerequisite
        pool.remove(chosen)
        adjusted_scores[chosen.id] = adjusted(chosen)
        selected.append(chosen)

    ranked: list[InvestigationCandidate] = []
    for index, chosen in enumerate(selected):
        value = values[chosen.id]
        signals = [
            *chosen.ranking_signals,
            *value.signals(chosen.effort),
            "oracle basis=" + chosen.oracle_provenance,
            "candidate score is an explainable ordering signal, not a calibrated defect probability",
        ]
        if chosen.id in promoted:
            signals.append(
                f"basic check promoted: it establishes a prerequisite of {promoted[chosen.id]}"
            )
        elif value.basic and only_low:
            signals.append("basic check kept: only low-effort work fits the budget")
        if chosen.state != "ready":
            signals.append(
                "not ready: verify its prerequisites before execution"
                + (
                    "; listed after executable work because its oracle is not a stated requirement or observed relationship"
                    if _tier(chosen)
                    else "; kept with executable work because its oracle is a stated requirement or observed relationship"
                )
            )
        strategy = chosen.strategy
        if (
            index
            and any(
                values[prior.id].family != value.family
                or prior.deduplication_context != chosen.deduplication_context
                for prior in selected[:index]
            )
            and strategy
            in {
                "explore_functionality",
                "investigate_relationship",
                "vary_conditions",
                "compare_equivalent_operations",
            }
        ):
            strategy = "switch_functional_area"
        ranked.append(
            chosen.model_copy(
                update={
                    "score": round(min(100.0, max(0.0, adjusted_scores[chosen.id])), 2),
                    "strategy": strategy,
                    "ranking_signals": tuple(signals),
                }
            )
        )
    for candidate in sorted(unanchored, key=lambda item: (-item.score, _tie(item))):
        if len(ranked) >= limit:
            break
        ranked.append(
            candidate.model_copy(
                update={
                    "ranking_signals": (
                        *candidate.ranking_signals,
                        "listed after anchorable work: no authorized surface",
                    )
                }
            )
        )
    if any(
        item not in {c.id for c in ranked[: value_model.TOP]} for item in deferred_basic
    ):
        diagnostics.add("basic_checks_deferred")
    return plan.model_copy(
        update={
            "candidates": tuple(ranked),
            "diagnostics": tuple(sorted(diagnostics)),
        }
    )


def adapt_plan_v1(
    plan: HypothesisPlan,
    session: SessionExport,
    *,
    candidate_limit: int,
    remaining_interactions: int | None,
) -> HypothesisPlan:
    """Baseline ranking, preserved for controlled comparison and rollback."""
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
    remaining = sorted(candidates, key=lambda item: (-item.score, _tie(item)))
    spent_estimate = 0
    while remaining and len(selected) < max(1, min(candidate_limit, 20)):

        def adjusted(
            item: InvestigationCandidate,
        ) -> tuple[float, tuple[str, str, str]]:
            repeated_source = any(prior.source == item.source for prior in selected)
            repeated_rel = any(
                set(prior.relationship_ids) & set(item.relationship_ids)
                for prior in selected
            )
            diversity = (5 if repeated_source else 0) + (4 if repeated_rel else 0)
            return item.score - diversity, _tie(item)

        chosen = min(remaining, key=lambda item: (-adjusted(item)[0], _tie(item)))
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
