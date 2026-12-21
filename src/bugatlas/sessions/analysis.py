"""Explicit coverage denominators, budget accounting and scoped next steps."""

import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from typing import Literal, cast

from ..context import CapabilityEvidence, CapabilityStatus, Query, slug
from ..domain_intelligence import declared_in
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
    ExplorationLifecycle,
    Header,
    Investigation,
    Metric,
    Opportunity,
    OpportunityStatus,
    Recommendation,
    SessionContext,
    SessionExport,
    SessionScope,
    StoredObservation,
    Surface,
    Target,
    VariationCoverage,
    authorization_diagnostic,
    surface_key,
)


def _effective_discovery_targets(bundle: SessionExport) -> tuple[Target, ...]:
    """Return targets with at least one operation permitted after explicit exclusions."""
    effective: list[Target] = []
    for target in bundle.session.scope.targets:
        components = target.components or ("discovery_probe",)
        if any(
            bundle.session.scope.permits(
                Surface(target=target.id, component=component, operation=operation)
            )
            for component in components
            for operation in target.operations
        ):
            effective.append(target)
    return tuple(effective)


def _observed_unregistered_functionality(
    observations: tuple[object, ...], opportunities: tuple[Opportunity, ...]
) -> bool:
    """Detect functional coordinates that have no compatible registered surface."""
    registered = tuple(
        (item.surface.target, item.surface.component, item.surface.operation)
        for item in opportunities
    )
    for record in observations:
        document = getattr(record, "document", {})
        raw = document.get("observation", {}) if isinstance(document, dict) else {}
        if not isinstance(raw, dict):
            continue
        if raw.get("provenance") != "observed" or raw.get("capability_status") not in {
            None,
            "observed",
        }:
            continue
        if raw.get("component") is None and raw.get("operation") is None:
            continue
        coordinates = (raw.get("target"), raw.get("component"), raw.get("operation"))
        if not any(
            all(
                value is None or value == candidate
                for value, candidate in zip(coordinates, surface, strict=True)
            )
            for surface in registered
        ):
            return True
    return False


TERMINAL = {"completed", "cancelled"}
COVERAGE_EXCLUSIONS = {"out_of_scope", "not_applicable"}
EVIDENCE_OUTCOMES = {"passed", "confirmed_defect", "suspected_defect", "inconclusive"}
# One effort adjustment (the value-model multiplier); feasibility is checked
# per recommendation against the remaining interactions, never accumulated.
EFFORT_MULTIPLIER: dict[Cost, float] = {
    "low": 1.00,
    "medium": 0.95,
    "high": 0.88,
    "unknown": 0.95,
}
ESTIMATED_INTERACTIONS: dict[Cost, int | None] = {
    "low": 1,
    "medium": 3,
    "high": 6,
    "unknown": None,
}
IMPACT_POINTS: dict[RiskLevel, int] = {"critical": 12, "high": 9, "medium": 5, "low": 2}


def opportunity_id(surface: Surface) -> str:
    payload = json.dumps(surface_key(surface), separators=(",", ":")).encode()
    return "OPP-" + hashlib.sha256(payload).hexdigest()[:20]


def surfaces(
    scope: SessionScope,
    context: SessionContext,
    observations: tuple[StoredObservation, ...] = (),
) -> dict[str, Surface]:
    """Return explicit opportunities plus newly observed, policy-authorized surfaces."""
    result = {
        opportunity_id(surface): surface
        for surface in (*scope.seeds, *context.surfaces)
    }
    for record in observations:
        document = record.document.get("observation", {})
        if not isinstance(document, dict) or document.get("provenance") not in {
            "observed",
            "stated_requirement",
        }:
            continue
        target_id = document.get("target")
        raw_component = document.get("component")
        raw_operation = document.get("operation")
        raw_condition = document.get("condition")
        if (
            not isinstance(target_id, str)
            or not isinstance(raw_component, str)
            or not isinstance(raw_operation, str)
        ):
            continue
        component = slug(raw_component)
        operation = slug(raw_operation)
        condition = slug(raw_condition) if isinstance(raw_condition, str) else None
        if not component or not operation:
            continue
        target = next((item for item in scope.targets if item.id == target_id), None)
        if target is None:
            continue
        if document.get("provenance") != "observed" and condition is None:
            continue
        if document.get("capability_status") in {
            "absent",
            "unknown",
            "inferred",
            "out_of_scope",
        }:
            continue
        surface = Surface(
            target=target_id,
            component=component,
            operation=operation,
            condition=condition if isinstance(condition, str) else None,
        )
        if scope.permits(surface):
            result.setdefault(opportunity_id(surface), surface)
    return result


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


def _ambiguous_authorization(bundle: SessionExport) -> bool:
    if bundle.session.scope.narrative_resolution is not None:
        return False
    narrative = " ".join((bundle.session.charter, *bundle.session.scope.exclusions))
    return (
        re.search(
            r"\b(?:do\s+not|don't|must\s+not|never|only|except|exclud(?:e|es|ed|ing)|without|outside|restricted\s+to|prohibit(?:ed)?|forbid(?:den)?)\b",
            narrative,
            re.IGNORECASE,
        )
        is not None
    )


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
    current = surfaces(
        bundle.session.scope, bundle.contexts[-1].context, bundle.observations
    )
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
                authorization_diagnostic=(
                    authorization_diagnostic(
                        bundle.session.scope,
                        surface,
                        ambiguous=_ambiguous_authorization(bundle),
                    )
                    if status == "out_of_scope"
                    else None
                ),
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
            observation.get("condition"),
        )
        for observation in observations
        if observation.get("provenance") == "observed"
        and observation.get("capability_status") in {None, "observed"}
    }
    observed_surface_count = sum(
        1
        for opportunity in known_surfaces
        if (
            opportunity.surface.target,
            opportunity.surface.component,
            opportunity.surface.operation,
            opportunity.surface.condition,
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
    identified_surfaces = {
        opportunity_id(surface)
        for surface in (
            *bundle.session.scope.seeds,
            *bundle.contexts[-1].context.surfaces,
        )
    }
    documented_keys = {
        (
            item.get("target"),
            item.get("component"),
            item.get("operation"),
            item.get("condition"),
        )
        for item in observations
        if (
            item.get("provenance") == "stated_requirement"
            or item.get("capability_status") == "documented"
        )
        and item.get("capability_status")
        not in {"absent", "out_of_scope", "inferred", "unknown"}
    }
    identified_count = sum(
        1
        for item in known_surfaces
        if item.id in identified_surfaces
        or (
            item.surface.target,
            item.surface.component,
            item.surface.operation,
            item.surface.condition,
        )
        in documented_keys
    )
    dimensions = {
        "identified_feature": CoverageDimension(
            numerator=identified_count,
            denominator=surface_denominator,
            ratio=identified_count / surface_denominator
            if surface_denominator
            else None,
            applicability="partial" if surface_denominator else "unknown",
            evidence=(
                "Inventory, documentation and explicitly declared opportunities.",
            ),
            limitations=(
                "Identification alone provides no evidence of interaction or investigation.",
            ),
        ),
        "observed_feature": CoverageDimension(
            numerator=observed_surface_count,
            denominator=surface_denominator,
            ratio=observed_surface_count / surface_denominator
            if surface_denominator
            else None,
            applicability="partial" if surface_denominator else "unknown",
            evidence=(
                f"{observed_surface_count} in-scope opportunities have evidence of actual interaction",
            ),
            limitations=(
                "Denominator contains known in-scope opportunities, including explicit inventory and observed coordinates; total application functionality is unknown.",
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
                candidate_id
                for item in bundle.investigations
                for candidate_id in item.candidate_ids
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
            candidate_id
            for item in bundle.investigations
            for candidate_id in item.candidate_ids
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
            capability_evidence: list[CapabilityEvidence] = []
            provenance_status: dict[str, CapabilityStatus] = {
                "observed": "observed",
                "stated_requirement": "documented",
                "inferred": "inferred",
                "unknown": "unknown",
                "hypothesis": "unknown",
                "excluded": "out_of_scope",
            }
            for record in bundle.observations:
                observation = record.document.get("observation", {})
                if (
                    not isinstance(observation, dict)
                    or observation.get("kind") != "feature"
                    or observation.get("target") != target
                ):
                    continue
                capability = slug(str(observation.get("subject", "")))
                if not re.fullmatch(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*", capability):
                    continue
                status = observation.get("capability_status") or provenance_status.get(
                    observation.get("provenance", "")
                )
                if status not in {
                    "observed",
                    "documented",
                    "inferred",
                    "absent",
                    "unknown",
                    "out_of_scope",
                }:
                    continue
                capability_evidence.append(
                    CapabilityEvidence(
                        capability=capability,
                        status=cast(CapabilityStatus, status),
                        target=target,
                        confidence=observation.get("confidence"),
                        provenance=str(observation.get("provenance", "")),
                    )
                )
            summary = context.summary
            query = Query(
                components=components,
                operations=operations,
                conditions=conditions,
                domains=declared_in((summary,)),
                text=summary,
                capability_evidence=tuple(capability_evidence),
                target=target,
                limit=5,
                diversify=False,
            )
            patterns = retrieval.search_patterns(query).results
            discovery_added = False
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
                        if match.prerequisite_status in {"satisfied", "not_defined"}:
                            pattern_signals[opportunity.id] = (match.score, match.id)
                        elif (
                            match.prerequisite_status == "conditional"
                            and match.missing_capabilities
                            and not discovery_added
                        ):
                            target_record = next(
                                (
                                    item
                                    for item in bundle.session.scope.targets
                                    if item.id == target
                                ),
                                None,
                            )
                            if target_record is not None:
                                proposals.append(
                                    _recommendation(
                                        "discover",
                                        "Confirm relevant application capabilities before selecting a specific catalog investigation.",
                                        discovery_targets=(target_record,),
                                        uncertainty=tuple(
                                            f"Capability {name} is unknown or inferred for this target."
                                            for name in match.missing_capabilities
                                        ),
                                        known_gaps=(
                                            f"Applicability of {match.id} is unresolved.",
                                        ),
                                        cost="low",
                                        relevance=match.score,
                                    )
                                )
                                discovery_added = True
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
    termination_reason: str | None = None,
    uncertainty: tuple[str, ...] = (),
    known_gaps: tuple[str, ...] = (),
    discovery_targets: tuple[Target, ...] = (),
    **links: object,
) -> Recommendation:
    points = {
        "relevance": round(0.40 * relevance, 4),
        "coverage_contribution": float(contribution),
        "prerequisites": float(readiness),
        "impact": float(IMPACT_POINTS[impact] if impact else 0),
        "remaining_budget": -float(budget_penalty),
    }
    base = sum(points.values())
    # Effort enters once, as the value-model multiplier expressed additively.
    points["execution_effort"] = round(base * (EFFORT_MULTIPLIER[cost] - 1), 4)
    return Recommendation.model_validate(
        {
            "kind": kind,
            "reason": reason,
            "relevance": relevance,
            "contributions": points,
            "priority": round(base * EFFORT_MULTIPLIER[cost], 4),
            "cost": cost,
            "estimated_interactions": ESTIMATED_INTERACTIONS[cost],
            "impact": impact,
            "termination_reason": termination_reason,
            "uncertainty": uncertainty,
            "known_gaps": known_gaps,
            "discovery_targets": discovery_targets,
            **links,
        }
    )


def all_known_gaps(bundle: SessionExport, coverage: Coverage) -> tuple[str, ...]:
    """Every known gap line, deduplicated; the lifecycle summary shows the first 8."""
    unresolved = [item for item in bundle.investigations if item.status != "finished"]
    gaps = [
        f"{item.id}: registered opportunity is {item.status}"
        for item in coverage.opportunities
        if item.status not in {"evaluated", "not_applicable", "out_of_scope"}
    ]
    gaps.extend(f"{item.id}: investigation is {item.status}" for item in unresolved)
    gaps.extend(bundle.contexts[-1].context.questions)
    if _observed_unregistered_functionality(
        bundle.observations, coverage.opportunities
    ):
        gaps.append(
            "Observed functional coordinates are not represented by a registered opportunity."
        )
    if not coverage.opportunities:
        gaps.append("No functional opportunities are registered.")
    return tuple(dict.fromkeys(gaps))


def lifecycle_for(
    bundle: SessionExport, coverage: Coverage, budget: BudgetStatus
) -> ExplorationLifecycle:
    """Describe recorded-work completion without inferring product exhaustion."""
    actionable = [
        item for item in coverage.opportunities if item.status == "unexplored"
    ]
    unresolved = [item for item in bundle.investigations if item.status != "finished"]
    known_gaps = list(all_known_gaps(bundle, coverage))
    observed_unregistered = _observed_unregistered_functionality(
        bundle.observations, coverage.opportunities
    )
    targets = _effective_discovery_targets(bundle)
    functional_discovery: Literal["incomplete", "authorized", "blocked", "unknown"] = (
        "authorized" if targets else "blocked"
    )
    uncertainty = [
        "The application may contain functionality that has not been observed or registered.",
        "Registered opportunity coverage does not estimate total product coverage.",
    ]
    if any(not target.discover_components for target in targets):
        uncertainty.append(
            "Unlisted components may be recorded only on targets with component discovery enabled; new targets and operations still require explicit authorization."
        )
    if budget.interactions.limit is None:
        uncertainty.append(
            "The configured agent-reported interaction limit is unknown; external browser calls are not observed."
        )
    exhausted = bool(
        budget.interactions.remaining == 0 or budget.active_seconds.remaining == 0
    )
    observed_targets: set[object] = set()
    for observation_record in bundle.observations:
        raw = observation_record.document.get("observation", {})
        if isinstance(raw, dict):
            observed_targets.add(raw.get("target"))
    missing_target_context = any(
        target.id not in observed_targets for target in targets
    )
    context_incomplete = (
        not bundle.observations
        or bool(bundle.contexts[-1].context.questions)
        or (len(bundle.observations) > 1 and not bundle.relationships)
    )
    discovery_needed = (
        context_incomplete or missing_target_context or observed_unregistered
    )
    if functional_discovery == "authorized" and discovery_needed:
        functional_discovery = "incomplete"
    termination_reason: (
        Literal[
            "no_registered_actionable_opportunities",
            "further_authorized_discovery",
            "budget_exhausted",
            "authorization_prevents_progress",
            "investigation_blocked",
            "diminishing_returns",
            "agent_selected",
            "session_cancelled",
        ]
        | None
    ) = (
        "agent_selected"
        if bundle.session.status == "completed"
        else "session_cancelled"
        if bundle.session.status == "cancelled"
        else "budget_exhausted"
        if exhausted
        else "investigation_blocked"
        if not actionable
        and (
            any(item.status == "blocked" for item in unresolved)
            or any(item.status == "blocked" for item in coverage.opportunities)
        )
        else "further_authorized_discovery"
        if not actionable and functional_discovery == "incomplete" and discovery_needed
        else "authorization_prevents_progress"
        if not actionable and functional_discovery == "blocked"
        else "diminishing_returns"
        if not actionable and functional_discovery == "authorized"
        else "no_registered_actionable_opportunities"
        if not actionable
        else None
    )
    return ExplorationLifecycle(
        session_completed=bundle.session.status == "completed",
        session_terminated=bundle.session.status in TERMINAL,
        registered_investigations=len(bundle.investigations),
        resolved_investigations=len(bundle.investigations) - len(unresolved),
        unresolved_investigations=len(unresolved),
        registered_opportunities=len(coverage.opportunities),
        actionable_registered_opportunities=len(actionable),
        registered_opportunities_exhausted=not actionable,
        functional_discovery=functional_discovery,
        termination_reason=termination_reason,
        uncertainty=tuple(dict.fromkeys(uncertainty)),
        known_gaps=tuple(known_gaps)[:8],
    )


def recommend(
    bundle: SessionExport,
    coverage: Coverage,
    budget: BudgetStatus,
    retrieval: Retrieval | None,
    planner: HeuristicEngine | None,
    limit: int,
    ranked: tuple[Recommendation, ...] | None = None,
) -> tuple[Recommendation, ...]:
    """Lifecycle recommendations plus the ranked candidate shortlist.

    ``ranked`` is the authoritative shortlist from ``bugatlas.recommendation``
    (the same order routine ``explore_next`` shows). When it is available, even
    empty, it replaces the opportunity- and catalog-based investigation
    suggestions, so there is one ranking mechanism. ``None`` (no planner, a
    changed catalog, failed planning, or no application context to plan from)
    keeps those suggestions as the fallback.
    """
    status = bundle.session.status
    lifecycle = lifecycle_for(bundle, coverage, budget)
    if status in TERMINAL:
        return (
            _recommendation(
                "stop",
                f"The session is {status}. Review its report; this status does not establish that product exploration is complete.",
                termination_reason=(
                    "agent_selected" if status == "completed" else "session_cancelled"
                ),
                uncertainty=lifecycle.uncertainty,
                known_gaps=lifecycle.known_gaps,
            ),
        )
    hard = {"active_seconds", "interactions"}.intersection(budget.exhausted)
    if hard:
        return (
            _recommendation(
                "stop",
                "Execution budget exhausted. Record existing evidence and close or pause the session.",
                termination_reason="budget_exhausted",
                uncertainty=lifecycle.uncertainty,
                known_gaps=lifecycle.known_gaps,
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
    registration_available = (
        bool(bundle.registration_slots) and "investigations" not in budget.exhausted
    )
    authoritative = ranked is not None
    signals, suggestions = (
        ({}, list(ranked or ()) if registration_available else [])
        if ranked is not None
        else _catalog_signals(
            bundle,
            available if registration_available else [],
            retrieval,
            planner,
            "hypotheses" not in budget.exhausted,
        )
    )
    if registration_available and not authoritative:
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
    observed_targets: set[object] = set()
    for observation_record in bundle.observations:
        raw = observation_record.document.get("observation", {})
        if isinstance(raw, dict):
            observed_targets.add(raw.get("target"))
    discovery_targets = tuple(
        target
        for target in _effective_discovery_targets(bundle)
        if target.id not in observed_targets
    )
    context_incomplete = (
        not bundle.observations
        or bool(bundle.contexts[-1].context.questions)
        or (len(bundle.observations) > 1 and not bundle.relationships)
    )
    observed_unregistered = _observed_unregistered_functionality(
        bundle.observations, coverage.opportunities
    )
    if lifecycle.functional_discovery in {"authorized", "incomplete"} and (
        context_incomplete or discovery_targets or observed_unregistered
    ):
        suggestions.append(
            _recommendation(
                "discover",
                "Observe and map authorized context before refreshing investigations. Record new components only where enabled; new operations or targets require explicit authorization.",
                relevance=48,
                contribution=16,
                readiness=5,
                cost="low",
                termination_reason="further_authorized_discovery",
                uncertainty=lifecycle.uncertainty,
                known_gaps=lifecycle.known_gaps,
                discovery_targets=discovery_targets,
            )
        )
    if not suggestions:
        reason_code = (
            lifecycle.termination_reason or "no_registered_actionable_opportunities"
        )
        stop_reason = (
            "Further authorized discovery is available."
            if reason_code == "further_authorized_discovery"
            else "Authorization prevents progress because no target with allowed components and operations is available."
            if reason_code == "authorization_prevents_progress"
            else "Known gaps are blocked; change a prerequisite before retrying."
            if reason_code == "investigation_blocked"
            else "The current context has limited new information to guide another investigation. Further work may have diminishing returns, and undiscovered functionality remains uncertain."
            if reason_code == "diminishing_returns"
            else "No registered opportunity is currently actionable. This does not mean product functionality is exhausted; review the known gaps and uncertainty before selecting completion."
        )
        suggestions.append(
            _recommendation(
                "stop",
                stop_reason,
                termination_reason=reason_code,
                uncertainty=lifecycle.uncertainty,
                known_gaps=lifecycle.known_gaps,
            )
        )
    remaining = budget.interactions.remaining
    if remaining is not None:
        # Per-recommendation feasibility replaces the old short-budget penalty.
        # Only new product work is filtered: resuming, completing evidence or
        # reproducing an existing investigation is lifecycle advice.
        suggestions = [
            item
            for item in suggestions
            if item.kind not in {"investigate", "underexplored", "hypothesis"}
            or item.estimated_interactions is None
            or item.estimated_interactions <= remaining
        ] or [
            _recommendation(
                "stop",
                "No recommendation fits the remaining interaction budget. Record existing evidence and close or pause the session.",
                termination_reason="budget_exhausted",
                uncertainty=lifecycle.uncertainty,
                known_gaps=lifecycle.known_gaps,
            )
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
