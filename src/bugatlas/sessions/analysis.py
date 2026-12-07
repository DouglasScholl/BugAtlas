"""Explicit coverage denominators, budget accounting and scoped next steps."""

import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime

from ..context import Query
from ..heuristic_engine import HeuristicEngine
from ..hypothesis_models import HypothesisQuery
from ..knowledge.models import Cost, RiskLevel
from ..retrieval import Retrieval
from ..retrieval_index import IndexError as RetrievalIndexError
from .models import (
    BudgetMeter,
    BudgetStatus,
    Coverage,
    CoverageDimension,
    Header,
    Investigation,
    Metric,
    Opportunity,
    OpportunityStatus,
    Recommendation,
    SessionContext,
    SessionExport,
    SessionScope,
    Surface,
    VariationCoverage,
    surface_key,
)

TERMINAL = {"completed", "cancelled"}
COVERAGE_EXCLUSIONS = {"out_of_scope", "not_applicable"}
EVIDENCE_OUTCOMES = {"passed", "confirmed_defect", "suspected_defect", "inconclusive"}
COST_PENALTY: dict[Cost, int] = {"low": 0, "medium": 3, "high": 7, "unknown": 2}
ESTIMATED_INTERACTIONS: dict[Cost, int | None] = {
    "low": 1,
    "medium": 3,
    "high": 6,
    "unknown": None,
}
EFFORT_POINTS: dict[Cost, float] = {
    "low": 2.0,
    "medium": 0.0,
    "high": -6.0,
    "unknown": -2.0,
}
IMPACT_POINTS: dict[RiskLevel, int] = {"critical": 12, "high": 9, "medium": 5, "low": 2}


def opportunity_id(surface: Surface) -> str:
    payload = json.dumps(surface_key(surface), separators=(",", ":")).encode()
    return "OPP-" + hashlib.sha256(payload).hexdigest()[:20]


def surfaces(scope: SessionScope, context: SessionContext) -> dict[str, Surface]:
    return {
        opportunity_id(surface): surface
        for surface in (*scope.seeds, *context.surfaces)
    }


def _opportunity_state(
    scope: SessionScope, surface: Surface, linked: list[Investigation]
) -> tuple[OpportunityStatus, int | None]:
    if not scope.permits(surface):
        return "out_of_scope", None
    if surface.disposition != "unexplored":
        return surface.disposition, None
    evaluation_states: tuple[tuple[OpportunityStatus, set[str]], ...] = (
        ("evaluated", {"passed", "confirmed_defect"}),
        ("partially_evaluated", {"inconclusive", "suspected_defect"}),
    )
    for state, outcomes in evaluation_states:
        revisions = [
            item.context_revision for item in linked if item.outcome in outcomes
        ]
        if revisions:
            return state, max(revisions)
    for progress in ("in_progress", "planned", "blocked", "deferred"):
        if any(item.status == progress for item in linked):
            return progress, None
    if linked and all(item.outcome == "not_applicable" for item in linked):
        return "not_applicable", None
    return "unexplored", None


def metric(numerator: int, denominator: int) -> Metric:
    return Metric(
        numerator=numerator,
        denominator=denominator,
        ratio=numerator / denominator if denominator else None,
    )


def evidence_complete(item: Investigation) -> bool:
    return bool(
        item.spec.oracle
        and item.spec.oracle_source
        and item.observations
        and item.evidence
    )


def coverage_for(bundle: SessionExport) -> Coverage:
    current = surfaces(bundle.session.scope, bundle.contexts[-1].context)
    linked: dict[str, list[Investigation]] = defaultdict(list)
    for item in bundle.investigations:
        linked[item.spec.opportunity_id].append(item)
    records = []
    distribution: dict[str, dict[str, dict[OpportunityStatus, int]]] = {}
    for key, surface in sorted(current.items()):
        status, revision = _opportunity_state(
            bundle.session.scope, surface, linked[key]
        )
        records.append(
            Opportunity(
                id=key,
                surface=surface,
                status=status,
                evaluated_context_revision=revision,
            )
        )
        for dimension in (
            "target",
            "component",
            "operation",
            "condition",
            "workflow",
            "state",
            "relationship",
        ):
            value = getattr(surface, dimension)
            if value is not None:
                counts = distribution.setdefault(dimension, {}).setdefault(value, {})
                counts[status] = counts.get(status, 0) + 1
    counts = Counter(record.status for record in records)
    evidence_items = [
        item for item in bundle.investigations if item.outcome in EVIDENCE_OUTCOMES
    ]
    # Keep every view's denominator separate. These are evidence-accounting
    # measures, not estimates of total application coverage.
    observations: list[dict[str, object]] = []
    for record in bundle.observations:
        observation_document = record.document.get("observation", {})
        if isinstance(observation_document, dict):
            observations.append(observation_document)
    known_surfaces = tuple(
        item for item in records if item.status not in COVERAGE_EXCLUSIONS
    )
    observed_surface_keys = {
        (
            observation.get("target"),
            observation.get("component"),
            observation.get("operation"),
        )
        for observation in observations
        if observation.get("provenance") not in {"excluded", "unknown"}
    }
    observed_surface_count = sum(
        1
        for opportunity in known_surfaces
        if (
            opportunity.surface.target,
            opportunity.surface.component,
            opportunity.surface.operation,
        )
        in observed_surface_keys
    )
    finished_opportunities = {
        item.spec.opportunity_id
        for item in bundle.investigations
        if item.status == "finished"
    }
    relationship_ids = {item.id for item in bundle.relationships}
    relationship_evaluated = {
        relationship_id
        for item in bundle.investigations
        if item.status == "finished"
        for relationship_id in item.spec.planned_relationship_ids
        if relationship_id in relationship_ids
    }
    proposed = [
        (investigation, variation)
        for investigation in bundle.investigations
        for variation in investigation.spec.planned_variations
    ]
    variation_status_counts: Counter[str] = Counter()
    variation_status_rows: list[tuple[str, tuple[str, ...], str]] = []
    outcome_status = {
        "passed": "passed",
        "suspected_defect": "failed",
        "confirmed_defect": "failed",
        "blocked": "blocked",
        "inconclusive": "inconclusive",
    }
    for investigation, variation in proposed:
        reported = set(investigation.executed_variations) | set(
            investigation.partial_executed_variations
        )
        if variation.id in reported:
            state = (
                "blocked"
                if investigation.status == "blocked"
                else outcome_status.get(investigation.outcome, "executed")
            )
        elif investigation.status == "finished":
            state = "untested"
        else:
            state = "proposed"
        variation_status_counts[state] += 1
        variation_status_rows.append((variation.kind, variation.dimensions, state))
    planned_ids = {
        variation.id
        for investigation, variation in proposed
        if investigation.spec.source.hypothesis_id
    }
    legacy_executed = [
        (investigation, variation_id)
        for investigation in bundle.investigations
        for variation_id in (
            *investigation.executed_variations,
            *investigation.partial_executed_variations,
        )
        if variation_id not in planned_ids
    ]
    for investigation, _variation_id in legacy_executed:
        state = (
            "blocked"
            if investigation.status == "blocked"
            else outcome_status.get(investigation.outcome, "executed")
        )
        variation_status_counts[state] += 1
    generated = tuple(
        item for item in bundle.investigations if item.spec.source.hypothesis_id
    )
    surface_denominator = len(known_surfaces)
    known_surface_ids = {item.id for item in known_surfaces}
    finished_surface_numerator = len(finished_opportunities & known_surface_ids)
    variation_executed = sum(
        variation_status_counts[state]
        for state in ("passed", "failed", "blocked", "inconclusive", "executed")
    )

    def variation_groups(index: int) -> dict[str, VariationCoverage]:
        grouped: dict[str, Counter[str]] = defaultdict(Counter)
        for kind, variation_dimensions, state in variation_status_rows:
            labels = (kind,) if index == 0 else variation_dimensions
            for label in labels:
                grouped[label][state] += 1
        return {
            label: VariationCoverage(
                denominator=sum(counts.values()),
                proposed=counts["proposed"],
                executed=counts["executed"]
                + counts["passed"]
                + counts["failed"]
                + counts["blocked"]
                + counts["inconclusive"],
                passed=counts["passed"],
                failed=counts["failed"],
                blocked=counts["blocked"],
                inconclusive=counts["inconclusive"],
                untested=counts["untested"],
                applicability="partial",
            )
            for label, counts in sorted(grouped.items())
        }

    variation_kinds = variation_groups(0)
    variation_dimensions = variation_groups(1)
    dimensions = {
        "observed_feature": CoverageDimension(
            numerator=observed_surface_count,
            denominator=surface_denominator,
            ratio=observed_surface_count / surface_denominator
            if surface_denominator
            else None,
            applicability="partial" if surface_denominator else "unknown",
            evidence=(
                f"{observed_surface_count} registered opportunities have a matching non-excluded observation",
            ),
            limitations=(
                "Denominator contains only explicitly registered in-scope opportunities; undiscovered features are not counted.",
            ),
        ),
        "entity_operation": CoverageDimension(
            numerator=finished_surface_numerator,
            denominator=surface_denominator,
            ratio=finished_surface_numerator / surface_denominator
            if surface_denominator
            else None,
            applicability="partial" if surface_denominator else "unknown",
            evidence=(
                "Finished investigation outcomes linked to registered opportunities.",
            ),
            limitations=(
                "Does not establish coverage of every entity, state, or operation in the application.",
            ),
        ),
        "functional_relationship": CoverageDimension(
            numerator=len(relationship_evaluated),
            denominator=len(relationship_ids),
            ratio=len(relationship_evaluated) / len(relationship_ids)
            if relationship_ids
            else None,
            applicability="partial" if relationship_ids else "unknown",
            evidence=(
                f"{len(relationship_ids)} persisted relationships; evaluated links come from registered candidates citing those IDs.",
            ),
            limitations=(
                "Only generated investigations that retain relationship IDs are counted.",
            ),
        ),
        "failure_mechanism": CoverageDimension(
            numerator=sum(item.status == "finished" for item in bundle.investigations),
            denominator=len(bundle.investigations),
            ratio=sum(item.status == "finished" for item in bundle.investigations)
            / len(bundle.investigations)
            if bundle.investigations
            else None,
            applicability="partial" if bundle.investigations else "unknown",
            evidence=("Persisted investigation outcomes and named hypotheses.",),
            limitations=(
                "The denominator contains registered investigations only, not all possible failure mechanisms.",
            ),
        ),
        "executed_variation": CoverageDimension(
            numerator=variation_executed,
            denominator=len(proposed) + len(legacy_executed),
            ratio=variation_executed / (len(proposed) + len(legacy_executed))
            if proposed or legacy_executed
            else None,
            applicability="partial" if proposed or legacy_executed else "unknown",
            evidence=(f"Variation states: {dict(variation_status_counts)}",),
            limitations=(
                "Known generated proposals and separately reported legacy variations form this denominator; legacy labels cannot be classified by dimension.",
            ),
        ),
        "hypothesis_evaluation": CoverageDimension(
            numerator=sum(item.status == "finished" for item in generated),
            denominator=len(generated),
            ratio=sum(item.status == "finished" for item in generated) / len(generated)
            if generated
            else None,
            applicability="partial" if generated else "unknown",
            evidence=("Generated hypothesis candidates persisted as investigations.",),
            limitations=(
                "Unregistered or omitted planner candidates are not in the denominator.",
            ),
        ),
    }
    observed_targets = {
        observation.get("target")
        for observation in observations
        if observation.get("provenance") not in {"excluded", "unknown"}
    }
    unknown_areas = tuple(
        f"Target {target.label} has no non-excluded observation in this session."
        for target in bundle.session.scope.targets
        if target.id not in observed_targets
    )
    return Coverage(
        session_revision=bundle.session.revision,
        context_revision=bundle.session.context_revision,
        applicable_opportunities=metric(
            counts["evaluated"],
            sum(n for state, n in counts.items() if state not in COVERAGE_EXCLUSIONS),
        ),
        investigation_completion=metric(
            sum(item.status == "finished" for item in bundle.investigations),
            len(bundle.investigations),
        ),
        structural_evidence=metric(
            sum(evidence_complete(item) for item in evidence_items), len(evidence_items)
        ),
        counts=dict(counts),
        distribution=distribution,
        opportunities=tuple(records),
        dimensions=dimensions,
        unknown_areas=unknown_areas,
        variation_status_counts=dict(variation_status_counts),
        variation_kinds=variation_kinds,
        variation_dimensions=variation_dimensions,
    )


def elapsed(header: Header, now: datetime) -> float:
    live = (
        max(0.0, (max(now, header.updated_at) - header.active_since).total_seconds())
        if header.active_since
        else 0.0
    )
    return header.elapsed_seconds + live


def budget_for(bundle: SessionExport, now: datetime) -> BudgetStatus:
    limits = bundle.session.budget
    counts = {
        "investigations": len(bundle.investigations),
        "hypotheses": len(
            {
                item.spec.source.hypothesis_id
                for item in bundle.investigations
                if item.spec.source.hypothesis_id
            }
        ),
        "active_seconds": int(elapsed(bundle.session, now)),
        "interactions": sum(item.interactions for item in bundle.investigations),
    }
    meters: dict[str, BudgetMeter] = {}
    for name, used in counts.items():
        limit = getattr(limits, name)
        meters[name] = BudgetMeter(
            limit=limit,
            used=used,
            remaining=max(0, limit - used) if limit is not None else None,
            source="agent" if name == "interactions" else "system",
        )
    return BudgetStatus(
        **meters,
        exhausted=tuple(name for name, meter in meters.items() if meter.remaining == 0),
    )


def _catalog_signals(
    bundle: SessionExport,
    available: list[Opportunity],
    retrieval: Retrieval | None,
    planner: HeuristicEngine | None,
    allow_hypotheses: bool,
) -> tuple[dict[str, tuple[float, str]], list[Recommendation]]:
    if retrieval is None or not available:
        return {}, []
    context = bundle.contexts[-1].context
    grouped: dict[str, list[Opportunity]] = defaultdict(list)
    for opportunity in available:
        grouped[opportunity.surface.target].append(opportunity)
    known = tuple(
        dict.fromkeys(
            item.spec.source.hypothesis_id
            for item in bundle.investigations
            if item.spec.source.hypothesis_id
        )
    )
    pattern_signals: dict[str, tuple[float, str]] = {}
    proposals = []
    try:
        for target, options in sorted(grouped.items())[:4]:
            components = tuple(sorted({item.surface.component for item in options}))
            operations = tuple(sorted({item.surface.operation for item in options}))
            conditions = tuple(
                sorted(
                    {
                        item.surface.condition
                        for item in options
                        if item.surface.condition is not None
                    }
                )
            )
            query = Query(
                components=components,
                operations=operations,
                conditions=conditions,
                limit=5,
                diversify=False,
            )
            patterns = retrieval.search_patterns(query).results
            for opportunity in options:
                surface = opportunity.surface
                for match in patterns:
                    applies = retrieval.get_pattern(match.id).applicability
                    if (
                        surface.component in applies.components
                        and surface.operation in applies.operations
                        and (
                            surface.condition is None
                            or surface.condition in applies.conditions
                        )
                    ):
                        pattern_signals[opportunity.id] = (match.score, match.id)
                        break
            if planner is None or not allow_hypotheses or not conditions:
                continue
            generated = planner.generate_hypotheses(
                HypothesisQuery(
                    objective=bundle.session.objective[:400],
                    context=query,
                    facts=context.facts,
                    entity=target,
                    allowed_components=components,
                    allowed_operations=operations,
                    allowed_conditions=conditions,
                    investigated=known[:50],
                    max_candidates=24,
                    max_generated=8,
                    limit=5,
                    detail="detailed",
                )
            )
            for item in generated.results:
                if item.applicability != "compatible" or item.id in known:
                    continue
                match_option = next(
                    (
                        option
                        for option in options
                        if option.surface.condition == item.dimensions.condition
                        and option.surface.component in item.dimensions.components
                        and option.surface.operation in item.dimensions.operations
                        and option.surface.hypothesis_id in {None, item.id}
                    ),
                    None,
                )
                if match_option is None:
                    continue
                proposals.append(
                    _recommendation(
                        "hypothesis",
                        f"Consider catalog hypothesis {item.id} for this untested opportunity.",
                        opportunity_id=match_option.id,
                        hypothesis_id=item.id,
                        knowledge_ids=tuple(
                            dict.fromkeys(
                                (
                                    *item.sources.patterns,
                                    *item.sources.heuristics,
                                    item.sources.rule_id,
                                )
                            )
                        ),
                        cost=item.cost,
                        impact=item.details.risk.default if item.details else None,
                        relevance=item.relevance,
                        contribution=25,
                        readiness=10,
                    )
                )
    except (RetrievalIndexError, ValueError):
        # Recommendations still work from the persisted charter when the derived index is unavailable.
        return pattern_signals, proposals
    return pattern_signals, proposals


def _recommendation(
    kind: str,
    reason: str,
    *,
    relevance: float = 0,
    contribution: int = 0,
    readiness: int = 0,
    budget_penalty: int = 0,
    cost: Cost = "unknown",
    impact: RiskLevel | None = None,
    **links: object,
) -> Recommendation:
    points = {
        "relevance": round(0.40 * relevance, 4),
        "coverage_contribution": float(contribution),
        "prerequisites": float(readiness),
        "impact": float(IMPACT_POINTS[impact] if impact else 0),
        "cost": -float(COST_PENALTY[cost]),
        "execution_effort": EFFORT_POINTS[cost],
        "remaining_budget": -float(budget_penalty),
    }
    return Recommendation.model_validate(
        {
            "kind": kind,
            "reason": reason,
            "relevance": relevance,
            "contributions": points,
            "priority": round(sum(points.values()), 4),
            "cost": cost,
            "estimated_interactions": ESTIMATED_INTERACTIONS[cost],
            "impact": impact,
            **links,
        }
    )


def recommend(
    bundle: SessionExport,
    coverage: Coverage,
    budget: BudgetStatus,
    retrieval: Retrieval | None,
    planner: HeuristicEngine | None,
    limit: int,
) -> tuple[Recommendation, ...]:
    status = bundle.session.status
    if status in TERMINAL:
        return (
            _recommendation("stop", f"The session is {status}. Review its report."),
        )
    hard = {"active_seconds", "interactions"}.intersection(budget.exhausted)
    if hard:
        return (
            _recommendation(
                "stop",
                "Execution budget exhausted. Record existing evidence and close or pause the session.",
            ),
        )
    if status != "active":
        return (
            _recommendation(
                "resume",
                "Review the charter and explicitly activate the session before continuing.",
            ),
        )
    available = [item for item in coverage.opportunities if item.status == "unexplored"]
    opportunities = {item.id: item for item in coverage.opportunities}
    evaluated_targets = {
        item.surface.target
        for item in coverage.opportunities
        if item.status == "evaluated"
    }
    registration_available = "investigations" not in budget.exhausted
    short_budget = budget.investigations.remaining == 1 or (
        budget.interactions.remaining is not None and budget.interactions.remaining <= 2
    )
    signals, suggestions = _catalog_signals(
        bundle,
        available if registration_available else [],
        retrieval,
        planner,
        "hypotheses" not in budget.exhausted,
    )
    if registration_available:
        for item in available:
            relevance, source = signals.get(item.id, (35.0, ""))
            kind = (
                "investigate"
                if item.surface.target in evaluated_targets
                else "underexplored"
            )
            knowledge = (
                (*item.surface.knowledge_ids, source)
                if source
                else item.surface.knowledge_ids
            )
            suggestions.append(
                _recommendation(
                    kind,
                    "This authorized opportunity has no investigation outcome.",
                    opportunity_id=item.id,
                    relevance=relevance,
                    contribution=25,
                    readiness=6,
                    knowledge_ids=tuple(dict.fromkeys(knowledge))[:12],
                )
            )
    for investigation in bundle.investigations:
        opportunity = opportunities.get(investigation.spec.opportunity_id)
        if (
            opportunity is None
            or not bundle.session.scope.permits(opportunity.surface)
            or opportunity.status == "not_applicable"
            or opportunity.surface.disposition != "unexplored"
        ):
            continue
        kind = ""
        reason = ""
        if investigation.status in {"planned", "in_progress"}:
            kind, reason = (
                "resume",
                "Continue this existing investigation after checking its prerequisites.",
            )
        elif investigation.outcome in EVIDENCE_OUTCOMES and not evidence_complete(
            investigation
        ):
            kind, reason = (
                "missing_evidence",
                "Review the recorded oracle, observations and evidence references.",
            )
        elif (
            investigation.outcome == "suspected_defect"
            and registration_available
            and not any(
                other.id != investigation.id
                and other.identity == investigation.identity
                for other in bundle.investigations
            )
        ):
            kind, reason = (
                "reproduce",
                "Consider a controlled reproduction with an explicit rationale.",
            )
        if kind:
            suggestions.append(
                _recommendation(
                    kind,
                    reason,
                    opportunity_id=opportunity.id,
                    investigation_id=investigation.id,
                    cost=investigation.spec.cost,
                    relevance=55,
                    contribution=20,
                    readiness=8 if investigation.spec.oracle else 2,
                    budget_penalty=8
                    if short_budget and investigation.spec.cost == "high"
                    else 0,
                )
            )
    if bundle.contexts[-1].context.questions:
        suggestions.append(
            _recommendation(
                "clarify",
                "Resolve the outstanding product or oracle questions.",
                relevance=50,
                contribution=18,
            )
        )
    if not suggestions:
        suggestions.append(
            _recommendation(
                "stop",
                "No actionable in-scope opportunities remain under the current charter and budget.",
            )
        )
    if short_budget:
        budget_adjustments: dict[Cost, float] = {
            "low": 0.0,
            "medium": -3.0,
            "high": -8.0,
            "unknown": 0.0,
        }
        suggestions = [
            item.model_copy(
                update={
                    "contributions": {
                        **item.contributions,
                        "remaining_budget": budget_adjustments[item.cost],
                    },
                    "priority": item.priority + budget_adjustments[item.cost],
                }
            )
            if item.cost != "unknown"
            else item
            for item in suggestions
        ]
    return tuple(
        sorted(
            suggestions,
            key=lambda item: (
                -item.priority,
                item.kind,
                item.opportunity_id or "",
                item.investigation_id or "",
                item.hypothesis_id or "",
            ),
        )[:limit]
    )
