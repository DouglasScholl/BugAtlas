"""Compose catalog, relationship and invariant investigation candidates."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from .context import ALIASES, CapabilityEvidence, CapabilityStatus, slug
from .heuristic_engine import HeuristicEngine
from .hypothesis_models import (
    Applicability,
    HypothesisQuery,
    HypothesisResult,
)
from .input_variation import VariationPlan, plan_variations
from .invariants import InvariantCandidate, evaluate_invariants
from .sessions.observations import Observation, ObservationSnapshot, Relationship

CandidateSource = Literal["catalog", "relationship", "invariant"]
CandidateState = Literal["ready", "conditional", "context_discovery", "inapplicable"]
InvestigationStrategy = Literal[
    "explore_functionality",
    "investigate_relationship",
    "vary_conditions",
    "increase_depth",
    "verify_suspected_defect",
    "compare_equivalent_operations",
    "switch_functional_area",
]
MAX_PLAN_BYTES = 192 * 1024
MAX_RELATIONSHIPS_SCANNED = 200
_CATALOG_STATES: dict[Applicability, CandidateState] = {
    "compatible": "ready",
    "conditional": "conditional",
    "insufficient_context": "context_discovery",
    "incompatible": "inapplicable",
    "out_of_scope": "inapplicable",
}


def _catalog_state(applicability: Applicability) -> CandidateState:
    return _CATALOG_STATES[applicability]


class InvestigationCandidate(BaseModel):
    """Unified investigation envelope; catalog hypotheses remain separately referenced."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    strategy: InvestigationStrategy = "explore_functionality"
    parent_candidate_id: str | None = None
    target_id: str | None = None
    source: CandidateSource
    state: CandidateState
    objective: str
    observation_ids: tuple[str, ...] = ()
    relationship_ids: tuple[str, ...] = ()
    catalog_hypothesis_id: str | None = None
    invariant_family: str | None = None
    deduplication_context: str = ""
    failure_mechanism: str
    applicability_rationale: str
    prerequisites: tuple[str, ...] = ()
    procedure: tuple[str, ...]
    variations: VariationPlan
    expected_relationship: str
    oracle: str
    oracle_provenance: Literal[
        "stated_requirement", "observed_relationship", "catalog_rule", "exploratory"
    ]
    oracle_uncertainty: str
    effort: Literal["low", "medium", "high"]
    expected_evidence: tuple[str, ...]
    authorization_constraints: tuple[str, ...]
    score: float = Field(ge=0, le=100)
    ranking_signals: tuple[str, ...]


class HypothesisPlan(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    candidates: tuple[InvestigationCandidate, ...]
    session_revision: int | None = None
    ready: tuple[str, ...]
    conditional: tuple[str, ...]
    context_discovery: tuple[str, ...]
    inapplicable: tuple[tuple[str, str], ...]
    omitted: tuple[tuple[str, str], ...]
    context_suggestions: tuple[str, ...]
    catalog_result: HypothesisResult | None
    invariant_count: int
    relationship_count: int
    duplicate_count: int
    truncated: bool


def _identifier(
    source: str,
    mechanism: str,
    observations: tuple[str, ...],
    relationships: tuple[str, ...],
) -> str:
    data = json.dumps(
        [source, mechanism, sorted(observations), sorted(relationships)],
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return "HYP-" + hashlib.sha256(data.encode()).hexdigest()[:24]


def _candidate_scope_violation(
    candidate: InvestigationCandidate,
    observations: tuple[Observation, ...],
    query: HypothesisQuery,
) -> str | None:
    """Reject observation candidates whose cited operations leave request scope."""
    cited = tuple(item for item in observations if item.id in candidate.observation_ids)
    operation_values = {
        value.casefold().strip()
        for item in cited
        for value in (
            *((item.observation.operation,) if item.observation.operation else ()),
            *(
                (item.observation.subject,)
                if item.observation.kind == "operation"
                and item.observation.operation is None
                else ()
            ),
            *(
                operation
                for dimension in item.observation.dimensions
                for sequence in dimension.operation_sequences
                for operation in sequence
            ),
        )
    }
    component_values = {
        value.casefold().strip()
        for item in cited
        for value in (
            *((item.observation.component,) if item.observation.component else ()),
            *(
                (item.observation.subject,)
                if item.observation.kind == "component"
                else ()
            ),
        )
    }
    condition_values = {
        value.casefold().strip()
        for item in cited
        for value in (
            *((item.observation.condition,) if item.observation.condition else ()),
            *(
                (item.observation.subject,)
                if item.observation.kind == "condition"
                else ()
            ),
        )
    }
    allowed_dimensions = (
        ("operation", query.allowed_operations, operation_values),
        ("component", query.allowed_components, component_values),
        ("condition", query.allowed_conditions, condition_values),
    )
    for label, allowed, observed in allowed_dimensions:
        if allowed is None:
            continue
        allowed_values = {item.casefold().strip() for item in allowed}
        if not observed:
            return f"omitted: request restricts {label}s but cited observations do not identify one"
        outside = sorted(observed - allowed_values)
        if outside:
            return f"omitted: cited {label}s outside request scope: {', '.join(outside[:5])}"

    exclusions = {
        "operation": {
            value.casefold().strip() for value in query.context.excluded_operations
        },
        "component": {
            value.casefold().strip() for value in query.context.excluded_components
        },
        "condition": {value.casefold().strip() for value in query.excluded_conditions},
    }
    for label, observed in (
        ("operation", operation_values),
        ("component", component_values),
        ("condition", condition_values),
    ):
        excluded = sorted(observed & exclusions[label])
        if excluded:
            return f"omitted: cited {label}s explicitly excluded: {', '.join(excluded[:5])}"
    return None


def _relationship_candidates(
    observations: tuple[Observation, ...], relationships: tuple[Relationship, ...]
) -> list[InvestigationCandidate]:
    by_id = {item.id: item for item in observations}
    result: list[InvestigationCandidate] = []
    for relationship in relationships:
        cited = tuple(
            by_id[item] for item in relationship.observation_ids if item in by_id
        )
        if (
            not cited
            or relationship.provenance == "excluded"
            or any(item.observation.provenance == "excluded" for item in cited)
        ):
            continue
        labels = tuple(sorted({item.observation.subject for item in cited}))
        mechanism = f"A {relationship.kind.replace('_', ' ')} relationship may be applied inconsistently across {', '.join(labels[:3])}."
        if relationship.kind == "operation_sequence":
            procedure = (
                "Run only the observed operation sequence and a documented or explicitly supported alternative.",
                "Compare scoped final state and record each intermediate transition.",
            )
        else:
            procedure = (
                f"Exercise the observed {relationship.kind.replace('_', ' ')} path with synthetic or otherwise authorized state.",
                "Compare the cited values, states, or handoff result across the relationship endpoints.",
            )
        provenance: Literal["observed_relationship", "exploratory"] = (
            "observed_relationship"
            if relationship.provenance == "observed"
            else "exploratory"
        )
        uncertainty = (
            "The relationship is an observation, not proof of a required outcome."
            if provenance == "observed_relationship"
            else "The relationship is inferred or hypothetical and must be verified before using it as an oracle."
        )
        state: CandidateState = (
            "ready"
            if relationship.provenance == "observed"
            and all(item.observation.provenance == "observed" for item in cited)
            else "conditional"
        )
        prerequisites = (
            ()
            if state == "ready"
            else (
                "Verify this relationship and any applicable product requirement before execution.",
            )
        )
        ids = tuple(sorted(item.id for item in cited))
        rel_ids = (relationship.id,)
        result.append(
            InvestigationCandidate(
                id=_identifier("relationship", relationship.kind, ids, rel_ids),
                source="relationship",
                target_id=(
                    next(iter({item.observation.target for item in cited}))
                    if len({item.observation.target for item in cited}) == 1
                    else None
                ),
                state=state,
                objective=f"Explore whether the observed {relationship.kind.replace('_', ' ')} relationship remains consistent.",
                observation_ids=ids,
                relationship_ids=rel_ids,
                deduplication_context=relationship.kind,
                failure_mechanism=mechanism,
                applicability_rationale=f"Grounded in relationship {relationship.id} and {len(cited)} cited observation(s).",
                prerequisites=prerequisites,
                procedure=procedure,
                variations=plan_variations(
                    tuple(
                        dimension
                        for item in cited
                        for dimension in item.observation.dimensions
                    ),
                    budget=8,
                    state_values=tuple(
                        item.observation.state
                        for item in cited
                        if item.observation.state
                    ),
                    relationships=(relationship.kind,),
                ),
                expected_relationship=relationship.description
                or f"The application behavior across these observations should preserve the reported {relationship.kind.replace('_', ' ')} relationship.",
                oracle="Compare observed outputs or state across the cited relationship; do not classify a difference as a defect without a stated requirement.",
                oracle_provenance=provenance,
                oracle_uncertainty=uncertainty,
                effort="medium",
                expected_evidence=(
                    "Cited observation IDs",
                    "Before/after values or state",
                    "Sanitized evidence handle for each execution",
                ),
                authorization_constraints=(
                    "Follow the session charter and target exclusions.",
                    "Ordinary create, update, and simulated workflow completion with fictional records is eligible only when the session explicitly authorizes a disposable test environment and the operation is in scope.",
                    "Deletion, real external transactions, or separately restricted operations require their own explicit authorization.",
                ),
                score=55.0 if state == "ready" else 35.0,
                ranking_signals=(
                    "explicit relationship grounding",
                    "oracle is observational unless a requirement is cited",
                ),
            )
        )
    return result


def _invariant_candidate(
    item: InvariantCandidate,
    observations: tuple[Observation, ...],
    relationships: tuple[Relationship, ...],
) -> InvestigationCandidate:
    state: CandidateState = item.applicability
    target_ids = {
        observation.observation.target
        for observation in observations
        if observation.id in item.observation_ids and observation.observation.target
    }
    variation_dimensions = tuple(
        dimension
        for observation in observations
        if observation.id in item.observation_ids
        for dimension in observation.observation.dimensions
    )
    score = {
        "ready": 68.0,
        "conditional": 45.0,
        "context_discovery": 24.0,
        "inapplicable": 0.0,
    }[state]
    variation_plan = plan_variations(
        variation_dimensions,
        budget=12,
        state_values=tuple(
            observation.observation.state
            for observation in observations
            if observation.id in item.observation_ids and observation.observation.state
        ),
        relationships=tuple(
            relationship.kind
            for relationship in relationships
            if relationship.id in item.relationship_ids
        ),
    )
    effort: Literal["low", "medium", "high"] = (
        "low"
        if (variation_plan.estimated_setup_operations or 0) <= 2
        else "medium"
        if (variation_plan.estimated_setup_operations or 0) <= 6
        else "high"
    )
    return InvestigationCandidate(
        id=_identifier(
            "invariant",
            item.failure_mechanism,
            item.observation_ids,
            item.relationship_ids,
        ),
        source="invariant",
        target_id=next(iter(target_ids)) if len(target_ids) == 1 else None,
        state=state,
        objective=item.objective,
        observation_ids=item.observation_ids,
        relationship_ids=item.relationship_ids,
        invariant_family=item.family,
        deduplication_context=item.family,
        failure_mechanism=item.failure_mechanism,
        applicability_rationale=f"Invariant family {item.family} applies when its cited relationship and prerequisites hold.",
        prerequisites=item.prerequisites,
        procedure=item.procedure,
        variations=variation_plan,
        expected_relationship=item.expected_relationship,
        oracle=item.oracle,
        oracle_provenance=item.oracle_strength,
        oracle_uncertainty=item.uncertainty,
        effort=effort,
        expected_evidence=(
            "Before and after state",
            "Cited observation and relationship IDs",
            "Sanitized evidence handles",
        ),
        authorization_constraints=(
            "Follow the session charter and target exclusions.",
            "Ordinary create, update, and simulated workflow completion with fictional records is eligible only when the session explicitly authorizes a disposable test environment and the operation is in scope.",
            "Deletion, real external transactions, or separately restricted operations require their own explicit authorization.",
        ),
        score=score,
        ranking_signals=(
            "structured observation grounding",
            f"{item.oracle_strength} oracle",
        ),
    )


class HypothesisPlanner:
    """Reusable service over the existing catalog engine and session observation records."""

    def __init__(self, catalog: HeuristicEngine | None = None) -> None:
        self.catalog = catalog

    def generate(
        self,
        query: HypothesisQuery,
        *,
        observations: tuple[Observation, ...] = (),
        relationships: tuple[Relationship, ...] = (),
        authorization: tuple[str, ...] = (),
        session_revision: int | None = None,
        budget: int | None = None,
        exclude_candidate_ids: frozenset[str] = frozenset(),
    ) -> HypothesisPlan:
        """Generate a bounded, deterministic merged plan without executing actions."""
        cap = min(
            max(budget if budget is not None else query.limit, 1),
            query.limit,
            query.max_generated,
            50,
        )
        relationship_limit = min(MAX_RELATIONSHIPS_SCANNED, query.max_candidates)
        considered_relationships = relationships[:relationship_limit]
        invariant_evaluation = evaluate_invariants(
            observations, considered_relationships
        )
        candidates = _relationship_candidates(observations, considered_relationships)
        candidates.extend(
            _invariant_candidate(item, observations, considered_relationships)
            for item in invariant_evaluation.candidates
        )
        scope_omitted = []
        observation_candidates = []
        for candidate in candidates:
            reason = _candidate_scope_violation(candidate, observations, query)
            if reason:
                scope_omitted.append((candidate.id, reason))
            else:
                observation_candidates.append(candidate)
        candidates = observation_candidates
        catalog_result = None
        if self.catalog:
            taxonomy = self.catalog.retrieval.catalog.taxonomy

            def known(values: tuple[str, ...], dimension: str) -> tuple[str, ...]:
                aliases = ALIASES.get(dimension, {})
                accepted = getattr(taxonomy, dimension)
                return tuple(
                    value
                    for value in values
                    if aliases.get(slug(value), slug(value)) in accepted
                )

            catalog_context = query.context.model_copy(
                update={
                    f"excluded_{dimension}": known(
                        getattr(query.context, f"excluded_{dimension}"), dimension
                    )
                    for dimension in ("components", "operations")
                }
            )
            catalog_query = query.model_copy(
                update={
                    "context": catalog_context,
                    "allowed_components": (
                        known(query.allowed_components, "components")
                        if query.allowed_components is not None
                        else None
                    ),
                    "allowed_operations": (
                        known(query.allowed_operations, "operations")
                        if query.allowed_operations is not None
                        else None
                    ),
                    "allowed_conditions": (
                        known(query.allowed_conditions, "conditions")
                        if query.allowed_conditions is not None
                        else None
                    ),
                    "excluded_conditions": known(
                        query.excluded_conditions, "conditions"
                    ),
                    "detail": "detailed",
                }
            )
            catalog_result = self.catalog.generate_hypotheses(catalog_query)
        if catalog_result:
            for hypothesis in catalog_result.results:
                detail = hypothesis.details
                mechanism = detail.failure_mechanism if detail else hypothesis.statement
                candidate_id = _identifier("catalog", mechanism, (), (hypothesis.id,))
                candidates.append(
                    InvestigationCandidate(
                        id=candidate_id,
                        source="catalog",
                        target_id=query.target_id or None,
                        state=_catalog_state(hypothesis.applicability),
                        objective=hypothesis.statement,
                        catalog_hypothesis_id=hypothesis.id,
                        deduplication_context="|".join(
                            (
                                hypothesis.dimensions.condition,
                                *hypothesis.dimensions.components,
                                *hypothesis.dimensions.operations,
                            )
                        ),
                        failure_mechanism=mechanism,
                        applicability_rationale=hypothesis.rationale,
                        prerequisites=detail.prerequisites if detail else (),
                        procedure=(detail.investigation,)
                        if detail
                        else (
                            "Follow the catalog investigation procedure after verifying prerequisites.",
                        ),
                        variations=VariationPlan(
                            cases=(),
                            omitted=(
                                "input dimensions were not supplied to the catalog request",
                            ),
                            assumptions=(),
                            pairwise_bounded=False,
                        ),
                        expected_relationship=detail.oracle.check
                        if detail
                        else hypothesis.statement,
                        oracle=detail.oracle.check
                        if detail
                        else "Verify the product-specific oracle before execution.",
                        oracle_provenance="catalog_rule",
                        oracle_uncertainty=detail.oracle.uncertainty
                        if detail
                        else "Catalog oracle requires applicability review.",
                        effort=hypothesis.cost
                        if hypothesis.cost != "unknown"
                        else "medium",
                        expected_evidence=detail.evidence
                        if detail
                        else ("Observed result", "Sanitized evidence handle"),
                        authorization_constraints=(
                            *authorization,
                            "The generated plan does not authorize execution or expand the session scope.",
                        ),
                        score=min(100.0, hypothesis.priority),
                        ranking_signals=(
                            "applicable authored catalog rule",
                            "contextual rule priority is not a defect probability",
                        ),
                    )
                )
            catalog_result = catalog_result.model_copy(
                update={
                    "results": tuple(
                        hypothesis.model_copy(update={"details": None})
                        for hypothesis in catalog_result.results
                    )
                    if query.detail == "compact"
                    else catalog_result.results
                }
            )
        if exclude_candidate_ids:
            candidates = [
                item for item in candidates if item.id not in exclude_candidate_ids
            ]
        previously_investigated = set(query.investigated)
        candidates = [
            item.model_copy(
                update={
                    "score": max(0.0, item.score - 18.0),
                    "ranking_signals": (
                        *item.ranking_signals,
                        "previously investigated",
                    ),
                }
            )
            if item.id in previously_investigated
            or item.catalog_hypothesis_id in previously_investigated
            else item
            for item in candidates
        ]
        # A shared envelope makes the established catalog representation available intact.
        unique: dict[
            tuple[str, str, tuple[str, ...], tuple[str, ...]], InvestigationCandidate
        ] = {}
        duplicates = 0
        for candidate in candidates:
            key = (
                re.sub(r"\W+", " ", candidate.failure_mechanism.casefold()).strip(),
                candidate.deduplication_context,
                candidate.observation_ids,
                candidate.relationship_ids,
            )
            prior = unique.get(key)
            if prior is None:
                unique[key] = candidate
            else:
                duplicates += 1
                if (candidate.score, candidate.id) > (prior.score, prior.id):
                    unique[key] = candidate
        ordered = sorted(
            unique.values(),
            key=lambda item: (
                -item.score,
                item.source,
                item.failure_mechanism.casefold(),
                item.id,
            ),
        )
        if authorization:
            ordered = [
                item.model_copy(
                    update={
                        "authorization_constraints": tuple(
                            dict.fromkeys(
                                (*authorization, *item.authorization_constraints)
                            )
                        )
                    }
                )
                for item in ordered
            ]
        selected_order = ordered.copy()
        diversity_omitted: list[InvestigationCandidate] = []
        if query.diversify:
            selected_order = []
            remaining = ordered.copy()
            while remaining and len(selected_order) < cap:
                index = min(
                    range(len(remaining)),
                    key=lambda position: (
                        -remaining[position].score
                        + max(
                            (
                                3 * (remaining[position].source == prior.source)
                                + 3
                                * (
                                    remaining[position].invariant_family is not None
                                    and remaining[position].invariant_family
                                    == prior.invariant_family
                                )
                                + 2
                                * bool(
                                    set(remaining[position].relationship_ids)
                                    & set(prior.relationship_ids)
                                )
                                for prior in selected_order
                            ),
                            default=0,
                        ),
                        remaining[position].id,
                    ),
                )
                selected_order.append(remaining.pop(index))
            diversity_omitted = remaining
        selected_items: list[InvestigationCandidate] = []
        remaining_bytes = MAX_PLAN_BYTES
        for candidate in selected_order[:cap]:
            candidate_size = len(candidate.model_dump_json().encode())
            if candidate_size > remaining_bytes:
                break
            selected_items.append(candidate)
            remaining_bytes -= candidate_size
        selected = tuple(selected_items)
        omitted = scope_omitted + [
            (
                item.id,
                f"ranked after the result limit (source={item.source}, state={item.state}, score={item.score:.2f})",
            )
            for item in (diversity_omitted if query.diversify else selected_order[cap:])
        ]
        if len(relationships) > relationship_limit:
            omitted.append(
                (
                    "relationships",
                    f"scanned first {relationship_limit} relationships; {len(relationships) - relationship_limit} were beyond the deterministic scan bound",
                )
            )
        if len(selected) < min(len(selected_order), cap):
            omitted.append(
                ("payload", "serialized candidate response reached the 192 KiB bound")
            )
        if not selected and (not observations or not relationships):
            omitted.append(
                (
                    "context",
                    "Record one concrete feature, operation, observed state/value, or stated requirement and its evidence to enable grounded investigation.",
                )
            )
        suggestions: list[str] = []
        related_ids = {
            observation_id
            for relationship in relationships
            for observation_id in relationship.observation_ids
        }
        for item in observations:
            if item.id in related_ids or item.observation.provenance == "excluded":
                continue
            if item.observation.kind == "operation":
                suggestions.append(
                    f"For {item.observation.subject}, record a same-entity before/after value or an explicitly stated operation sequence to support persistence or ordering checks."
                )
            elif item.observation.kind == "constraint":
                suggestions.append(
                    f"For {item.observation.subject}, record structured boundary values or equivalence classes; do not infer limits from the note text."
                )
            elif item.observation.kind in {"state", "transition"}:
                suggestions.append(
                    f"For {item.observation.subject}, record the source state, operation, destination state, and whether that transition is specified."
                )
        if not selected and not suggestions:
            suggestions.append(
                "Record one concrete feature, operation, observed state or value, or stated requirement with its evidence handle to enable meaningful investigation."
            )
        return HypothesisPlan(
            candidates=selected,
            session_revision=session_revision,
            ready=tuple(item.id for item in selected if item.state == "ready"),
            conditional=tuple(
                item.id for item in selected if item.state == "conditional"
            ),
            context_discovery=tuple(
                item.id for item in selected if item.state == "context_discovery"
            ),
            inapplicable=tuple(
                sorted(
                    set(invariant_evaluation.inapplicable)
                    | {
                        (item.id, item.applicability_rationale)
                        for item in selected
                        if item.state == "inapplicable"
                    }
                )
            ),
            omitted=tuple(omitted) + invariant_evaluation.unsupported,
            context_suggestions=tuple(dict.fromkeys(suggestions[:8])),
            catalog_result=catalog_result,
            invariant_count=len(invariant_evaluation.candidates),
            relationship_count=len(relationships),
            duplicate_count=duplicates,
            truncated=len(ordered) > cap,
        )


class SessionObservationReader(Protocol):
    def observation_snapshot(self, session_id: str) -> ObservationSnapshot: ...


def generate_session_hypotheses(
    planner: HypothesisPlanner,
    session_service: SessionObservationReader,
    session_id: str,
    query: HypothesisQuery,
    *,
    budget: int | None = None,
    exclude_candidate_ids: frozenset[str] = frozenset(),
) -> HypothesisPlan:
    """Convenience integration point that consumes one session's stored records."""
    snapshot = session_service.observation_snapshot(session_id)
    permitted_targets = tuple(
        target
        for target in snapshot.scope.targets
        if target.id not in snapshot.scope.excluded_targets
    )
    target_by_id = {target.id: target for target in permitted_targets}
    scoped_components = tuple(
        sorted(
            {
                component
                for target in permitted_targets
                for component in target.components
            }
        )
    )
    scoped_operations = tuple(
        sorted(
            {
                operation
                for target in permitted_targets
                for operation in target.operations
            }
            - set(snapshot.scope.excluded_operations)
        )
    )
    allowed_components = (
        scoped_components
        if query.allowed_components is None
        else tuple(sorted(set(query.allowed_components) & set(scoped_components)))
    )
    allowed_operations = (
        scoped_operations
        if query.allowed_operations is None
        else tuple(sorted(set(query.allowed_operations) & set(scoped_operations)))
    )
    scoped_context = query.context.model_copy(
        update={
            "excluded_components": tuple(
                sorted(
                    set(query.context.excluded_components)
                    | set(query.allowed_components or ()) - set(scoped_components)
                )
            ),
            "excluded_operations": tuple(
                sorted(
                    set(query.context.excluded_operations)
                    | set(snapshot.scope.excluded_operations)
                    | (set(query.allowed_operations or ()) - set(scoped_operations))
                )
            ),
        }
    )
    scoped_query = query.model_copy(
        update={
            "context": scoped_context,
            "allowed_components": allowed_components,
            "allowed_operations": allowed_operations,
            "excluded_conditions": tuple(
                sorted(
                    set(query.excluded_conditions)
                    | set(snapshot.scope.excluded_conditions)
                )
            ),
        }
    )
    excluded_operations = {
        value.casefold().strip() for value in snapshot.scope.excluded_operations
    }
    excluded_conditions = {
        value.casefold().strip() for value in scoped_query.excluded_conditions
    }
    scoped_observations: list[Observation] = []
    for item in snapshot.observations:
        target = target_by_id.get(item.observation.target or "")
        if target is None:
            continue
        operation_values = {
            value.casefold().strip()
            for value in (
                *((item.observation.operation,) if item.observation.operation else ()),
                *(
                    operation
                    for dimension in item.observation.dimensions
                    for sequence in dimension.operation_sequences
                    for operation in sequence
                ),
            )
        }
        if operation_values & excluded_operations or not operation_values.issubset(
            {value.casefold().strip() for value in target.operations}
        ):
            continue
        component = item.observation.component
        if (
            component
            and component.casefold().strip()
            not in {value.casefold().strip() for value in target.components}
            and not target.discover_components
        ):
            continue
        condition = item.observation.condition
        if condition and condition.casefold().strip() in excluded_conditions:
            continue
        scoped_observations.append(item)
    scoped_observation_ids = {item.id for item in scoped_observations}
    scoped_relationships = tuple(
        relationship
        for relationship in snapshot.relationships
        if set(relationship.observation_ids).issubset(scoped_observation_ids)
    )
    targets = tuple(
        f"{target.id}: operations={','.join(target.operations)}; components={','.join(target.components)}"
        for target in permitted_targets
    )
    authorization = (
        f"Authorized test environment: {snapshot.scope.environment}.",
        f"Fixed user charter: {snapshot.charter}",
        *(f"Authorized target scope: {item}." for item in targets),
        *(f"Excluded target: {item}" for item in snapshot.scope.excluded_targets),
        *(f"Excluded operation: {item}" for item in snapshot.scope.excluded_operations),
        *(f"Excluded condition: {item}" for item in snapshot.scope.excluded_conditions),
        *(f"Excluded: {item}" for item in snapshot.scope.exclusions),
        *(
            f"Condition discovery enabled for target: {item.id}"
            for item in snapshot.scope.targets
            if item.discover_conditions
        ),
        "The fixed session charter and exclusions govern every action; this plan cannot expand them.",
    )
    provenance_status: dict[str, CapabilityStatus] = {
        "observed": "observed",
        "stated_requirement": "documented",
        "inferred": "inferred",
        "hypothesis": "unknown",
        "unknown": "unknown",
        "excluded": "out_of_scope",
    }
    plans: list[HypothesisPlan] = []
    for target in permitted_targets:
        target_observations = tuple(
            item for item in scoped_observations if item.observation.target == target.id
        )
        target_observation_ids = {item.id for item in target_observations}
        target_relationships = tuple(
            relationship
            for relationship in scoped_relationships
            if set(relationship.observation_ids).issubset(target_observation_ids)
        )
        evidence = [
            item
            for item in query.context.capability_evidence
            if item.target in {"", target.id}
        ]
        for item in target_observations:
            observation = item.observation
            if observation.kind != "feature":
                continue
            capability = slug(observation.subject)
            if not re.fullmatch(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*", capability):
                continue
            status = observation.capability_status or provenance_status.get(
                observation.provenance
            )
            if status is None:
                continue
            evidence.append(
                CapabilityEvidence(
                    capability=capability,
                    status=status,
                    target=target.id,
                    confidence=observation.confidence,
                    provenance=observation.provenance,
                )
            )
        scoped_target_query = scoped_query.model_copy(
            update={
                "target_id": target.id,
                "allowed_components": tuple(
                    sorted(
                        set(target.components)
                        & set(
                            target.components
                            if query.allowed_components is None
                            else query.allowed_components
                        )
                    )
                ),
                "allowed_operations": tuple(
                    sorted(
                        (
                            set(target.operations)
                            & set(
                                target.operations
                                if query.allowed_operations is None
                                else query.allowed_operations
                            )
                        )
                        - excluded_operations
                    )
                ),
                "context": scoped_query.context.model_copy(
                    update={
                        "capability_evidence": tuple(evidence),
                        "target": target.id,
                    }
                ),
            }
        )
        plans.append(
            planner.generate(
                scoped_target_query,
                observations=target_observations,
                relationships=target_relationships,
                authorization=authorization,
                session_revision=snapshot.session_revision,
                budget=budget,
                exclude_candidate_ids=exclude_candidate_ids,
            )
        )
    if not plans:
        return planner.generate(
            scoped_query,
            observations=tuple(scoped_observations),
            relationships=scoped_relationships,
            authorization=authorization,
            session_revision=snapshot.session_revision,
            budget=budget,
            exclude_candidate_ids=exclude_candidate_ids,
        )
    if len(plans) == 1:
        return plans[0]

    cap = min(
        max(budget if budget is not None else query.limit, 1),
        query.limit,
        query.max_generated,
        50,
    )
    relationship_plan = planner.generate(
        scoped_query,
        observations=tuple(scoped_observations),
        relationships=scoped_relationships,
        authorization=authorization,
        session_revision=snapshot.session_revision,
        budget=budget,
        exclude_candidate_ids=exclude_candidate_ids,
    )
    by_id = {item.id: item for plan in plans for item in plan.candidates}
    for candidate in relationship_plan.candidates:
        if candidate.source != "catalog":
            by_id.setdefault(candidate.id, candidate)
    ranked = sorted(
        by_id.values(),
        key=lambda item: (
            -item.score,
            item.source,
            item.failure_mechanism.casefold(),
            item.id,
        ),
    )
    selected: list[InvestigationCandidate] = []
    merge_omitted: list[tuple[str, str]] = []
    remaining_bytes = MAX_PLAN_BYTES
    for index, candidate in enumerate(ranked):
        if len(selected) >= cap:
            merge_omitted.extend(
                (
                    item.id,
                    "omitted by the merged max_generated/limit/budget bound",
                )
                for item in ranked[index:]
            )
            break
        candidate_size = len(candidate.model_dump_json().encode())
        if candidate_size > remaining_bytes:
            merge_omitted.extend(
                (
                    item.id,
                    "omitted because merged candidates reached the 192 KiB payload bound",
                )
                for item in ranked[index:]
            )
            break
        selected.append(candidate)
        remaining_bytes -= candidate_size
    candidates = tuple(selected)
    merged_omitted = tuple(
        dict.fromkeys(
            (
                *(item for plan in plans for item in plan.omitted),
                *merge_omitted,
            )
        )
    )
    return HypothesisPlan(
        candidates=candidates,
        session_revision=snapshot.session_revision,
        ready=tuple(item.id for item in candidates if item.state == "ready"),
        conditional=tuple(
            item.id for item in candidates if item.state == "conditional"
        ),
        context_discovery=tuple(
            item.id for item in candidates if item.state == "context_discovery"
        ),
        inapplicable=tuple(
            (item.id, item.applicability_rationale)
            for item in candidates
            if item.state == "inapplicable"
        ),
        omitted=merged_omitted,
        context_suggestions=tuple(
            dict.fromkeys(
                suggestion for plan in plans for suggestion in plan.context_suggestions
            )
        ),
        catalog_result=None,
        invariant_count=sum(item.source == "invariant" for item in by_id.values()),
        relationship_count=sum(
            item.source == "relationship" for item in by_id.values()
        ),
        duplicate_count=sum(
            plan.duplicate_count for plan in (*plans, relationship_plan)
        ),
        truncated=any(plan.truncated for plan in (*plans, relationship_plan))
        or bool(merge_omitted),
    )
