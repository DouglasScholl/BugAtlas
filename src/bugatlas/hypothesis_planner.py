"""Compose catalog, relationship and invariant investigation candidates."""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from . import reading_terms, symptoms
from .applicability import (
    domain_blocks,
    entry_text,
    locale_blocks,
    presumption_blocks,
    taxonomy_domains,
)
from .catalog_discovery import discovery_recipe, evidence_steps, retrieval_recipe
from .context import (
    ALIASES,
    CapabilityEvidence,
    CapabilityStatus,
    assess_capabilities,
    normalize,
    slug,
)
from .contextual import (
    CRITERIA_KINDS,
    STATE_KINDS,
    VALUE_KINDS,
    Divergence,
    agreements,
    clip,
    facts,
    find_divergences,
)
from .domain_classification import classify_evidence, usable_record
from .domain_intelligence import (
    SATISFIABLE,
    DomainMatch,
    Grounding,
    authorized_text,
    declared_in,
    fold,
    groundings,
    hits,
    mutates,
    observation_text,
    read_only_surface,
    traits,
    veto_terms,
)
from .evidence_quality import assess, number, view
from .heuristic_engine import HeuristicEngine
from .hypothesis_models import (
    Applicability,
    HypothesisQuery,
    HypothesisResult,
)
from .input_variation import VariationCase, VariationPlan, plan_variations
from .invariants import InvariantCandidate, evaluate_invariants
from .investigation_memory import fact_key as make_fact_key
from .knowledge.models import DefectPattern, Domain, DomainRule
from .retrieval import Results
from .sessions.observations import Observation, ObservationSnapshot, Relationship

CandidateSource = Literal["catalog", "relationship", "invariant", "domain"]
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
    pattern_ids: tuple[str, ...] = ()
    requirement_ids: tuple[str, ...] = ()

    @property
    def knowledge_ids(self) -> tuple[str, ...]:
        """Translate current and pre-recovery relation offers without losing identity."""
        if (
            self.deduplication_context.startswith("relation:")
            and self.source == "domain"
        ):
            domain, pattern = self.pattern_ids[0].split(":")
            _, mechanism, left, right = self.deduplication_context.split(":")
            if mechanism != pattern:
                raise ValueError("Inconsistent relation source")
            return (f"relation:{domain}:{mechanism}:{left}:{right}",)
        return tuple(
            dict.fromkeys(
                (
                    *self.pattern_ids,
                    *((self.rule_id,) if self.rule_id else ()),
                    *self.heuristic_guidance,
                )
            )
        )[:12]

    rule_id: str | None = None
    heuristic_guidance: dict[str, str] = Field(default_factory=dict)
    required_capabilities: tuple[str, ...] = ()
    capability_evidence: tuple[CapabilityEvidence, ...] = ()
    operation_scope: tuple[str, ...] = ()
    primary_component: str | None = None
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
        "stated_requirement",
        "observed_relationship",
        "catalog_rule",
        "catalog_pattern",
        "domain_knowledge",
        "exploratory",
    ]
    oracle_uncertainty: str
    effort: Literal["low", "medium", "high"]
    expected_evidence: tuple[str, ...]
    authorization_constraints: tuple[str, ...]
    score: float = Field(ge=0, le=100)
    ranking_signals: tuple[str, ...]
    risk: Literal["low", "medium", "high", "critical"] | None = None
    fact_key: str | None = None  # what this verifies, independent of wording and IDs
    # How closely the saved facts describe this, from 1 (just enough). Used to rank
    # one answer only; never stored, so an older version can still read an offer.
    fit: float | None = Field(default=None, exclude=True)


class HypothesisPlan(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    candidates: tuple[InvestigationCandidate, ...]
    session_revision: int | None = None
    # Candidates asking whether one entity's value reads the same on several
    # views (never a count): a finished one covers its rewordings (ranking only).
    agreement: tuple[str, ...] = ()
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
    diagnostics: tuple[str, ...] = ()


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
    # A note that names its component says where it was read; only a note without
    # one ("Component: grid") carries the name in its subject. Vetoes still look at
    # both, so an excluded name in the subject keeps blocking.
    component_values = {
        (item.observation.component or item.observation.subject).casefold().strip()
        for item in cited
        if item.observation.component or item.observation.kind == "component"
    }
    component_mentions = component_values | {
        item.observation.subject.casefold().strip()
        for item in cited
        if item.observation.kind == "component"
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
        dimension = label + "s"
        aliases = ALIASES.get(dimension, {})
        allowed_values = {aliases.get(slug(item), slug(item)) for item in allowed}
        observed = {aliases.get(slug(item), slug(item)) for item in observed}
        if not observed and label != "condition":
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
        ("component", component_mentions),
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
        kind_text = relationship.kind.replace("_", " ")
        context_step = f"Start from the observed facts: {facts(cited)}."
        procedure: tuple[str, ...]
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
        surfaces = sorted(
            {
                "/".join(
                    (
                        item.observation.target,
                        slug(item.observation.component),
                        slug(item.observation.operation),
                    )
                )
                + (
                    f"[{slug(item.observation.condition)}]"
                    if item.observation.condition
                    else ""
                )
                for item in cited
                if item.observation.target
                and item.observation.component
                and item.observation.operation
            }
        )
        if len(surfaces) > 1:
            # One coherent investigation: keep every related surface visible.
            procedure = (
                *procedure,
                "Cover every related surface: " + "; ".join(surfaces) + ".",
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
                objective=(
                    _relation_title(cited, kind_text)
                    or f"Check whether {clip(labels[0], 45)} and {clip(labels[1], 45)} stay consistent ({kind_text})."
                    if len(labels) > 1
                    else f"Explore whether the observed {kind_text} relationship remains consistent."
                ),
                observation_ids=ids,
                relationship_ids=rel_ids,
                fact_key=_relation_fact_key(cited),
                deduplication_context=relationship.kind,
                failure_mechanism=mechanism,
                applicability_rationale=f"Grounded in relationship {relationship.id} and {len(cited)} cited observation(s)."
                + (
                    f" Related surfaces: {'; '.join(surfaces)}."
                    if len(surfaces) > 1
                    else ""
                ),
                prerequisites=prerequisites,
                procedure=(context_step, *procedure),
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


def _shared_entity(cited: tuple[Observation, ...]) -> str | None:
    entities = {
        item.observation.entity_id for item in cited if item.observation.entity_id
    }
    return next(iter(entities)) if len(entities) == 1 else None


def _relation_title(cited: tuple[Observation, ...], kind_text: str) -> str | None:
    """Name the entity and the surfaces, not the observation text, when one entity is cited."""
    entity = _shared_entity(cited)
    if entity is None:
        return None
    surfaces = sorted(
        {item.observation.target for item in cited if item.observation.target}
    )
    where = " / ".join(clip(name, 24) for name in surfaces[:3])
    return f"{clip(entity, 40)} across {where} ({kind_text})" if where else None


def _relation_fact_key(cited: tuple[Observation, ...]) -> str | None:
    """One recommendation per entity relation, whatever kinds or links reached it."""
    if _shared_entity(cited) is None and any(
        item.observation.entity_id for item in cited
    ):
        # Entities that disagree name different facts; no single identity exists.
        return None
    # Without any entity the subject text and the surface are the identity.
    return make_fact_key("relation", cited, by_view=False)


_RESTATEMENTS = frozenset({"equivalent_operations", "view_consistency"})


def _divergence_candidates(
    observations: tuple[Observation, ...], relationships: tuple[Relationship, ...]
) -> tuple[list[InvestigationCandidate], frozenset[str], tuple[frozenset[str], ...]]:
    """Contradictions the records show, as one hypothesis each (never a verdict).

    Also returns the relationships whose generic candidate they supersede and the
    observation sets that make generic restatements (view consistency) redundant.
    """
    by_id = {item.id: item for item in observations}
    found = find_divergences(observations, relationships)
    covered = tuple(frozenset(item.observation_ids) for item in found)
    # A relationship is replaced only when the divergence tests its own mechanism.
    tested = {
        "value": VALUE_KINDS,
        "criteria": CRITERIA_KINDS,
        "state": STATE_KINDS,
        "reference": frozenset({"dependent_attribute"}),
    }
    superseded = frozenset(
        rel.id
        for rel in relationships
        if any(
            set(rel.observation_ids) <= set(item.observation_ids)
            and rel.kind in tested.get(item.kind, ())
            for item in found
        )
    )
    return [_divergence_candidate(item, by_id) for item in found], superseded, covered


def _divergence_candidate(
    item: Divergence, by_id: dict[str, Observation]
) -> InvestigationCandidate:
    cited = tuple(by_id[i] for i in item.observation_ids if i in by_id)
    targets = {record.observation.target for record in cited}
    ready = item.observed and not item.needs
    state: CandidateState = "ready" if ready else "conditional"
    provenance: Literal["observed_relationship", "exploratory"] = (
        "observed_relationship" if item.observed else "exploratory"
    )
    return InvestigationCandidate(
        id=_identifier(
            "contradiction", item.kind, item.observation_ids, item.relationship_ids
        ),
        source="relationship",
        target_id=next(iter(targets)) if len(targets) == 1 else None,
        state=state,
        objective=item.title or item.objective,
        observation_ids=item.observation_ids,
        relationship_ids=item.relationship_ids,
        fact_key=make_fact_key(item.fact, cited),
        deduplication_context=item.family,
        failure_mechanism=item.mechanism,
        applicability_rationale=f"{item.rationale} {item.unknown}",
        prerequisites=(
            *item.needs,
            *(
                ()
                if item.observed
                else (
                    "Confirm the cited observations before execution; some are not directly observed.",
                )
            ),
        ),
        procedure=item.procedure,
        variations=plan_variations(
            tuple(d for record in cited for d in record.observation.dimensions),
            budget=8,
            state_values=tuple(
                r.observation.state for r in cited if r.observation.state
            ),
            relationships=(),
        ),
        expected_relationship=item.unknown,
        oracle=item.oracle,
        oracle_provenance=provenance,
        oracle_uncertainty=f"{item.unknown} The observed difference is not proof of a defect.",
        effort="medium",
        expected_evidence=(
            "Cited observation IDs",
            "Both readings with the criteria each surface shows",
            "Sanitized evidence handle for each execution",
        ),
        authorization_constraints=(
            "Follow the session charter and target exclusions.",
            "Use synthetic or otherwise authorized data; the difference is a question, not a finding.",
        ),
        score=78.0 if item.observed else 48.0,
        ranking_signals=(
            f"records show a {item.kind} contradiction; cause and intent unknown",
            "oracle is observational unless a requirement is cited",
        ),
    )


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
    context_records = tuple(
        observation
        for observation in observations
        if observation.id in item.observation_ids
    )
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
        applicability_rationale=f"Invariant family {item.family} applies when its cited relationship and prerequisites hold."
        + (f" Observed: {facts(context_records)}." if context_records else ""),
        prerequisites=item.prerequisites,
        procedure=(
            (f"Start from the observed facts: {facts(context_records)}.",)
            if context_records
            else ()
        )
        + item.procedure,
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


_DOMAIN_SCORE = {"critical": 80.0, "high": 72.0, "medium": 60.0, "low": 50.0}


DOMAIN_PER_DOMAIN = 3
DOMAIN_TOTAL = 6
UNIVERSAL_LIMIT = 2
GENERIC_FACTS = frozenset({"paging_stability"})
# Facts that compare one entity's value or set across views. Counts are left
# out on purpose: equal counts can hide different sets.
AGREEMENT_FACTS = frozenset(
    {
        "interval_membership",
        "value_across_surfaces",
        "state_across_surfaces",
        "applied_vs_saved",
        "roundtrip",
        "propagation",
        "reference_propagation",
    }
)


def _domain_candidates(
    matches: tuple[DomainMatch, ...],
    observations: tuple[Observation, ...],
    target_id: str | None,
    relationships: tuple[Relationship, ...] = (),
    covered: tuple[frozenset[str], ...] = (),
    vetoed: frozenset[str] = frozenset(),
    allowed: frozenset[str] | None = None,
    agreement: set[str] | None = None,
    text_of: Callable[[Observation], str] = observation_text,
) -> list[InvestigationCandidate]:
    """Domain rules grounded in this target's own observations (never invented).

    Bounded so domain knowledge informs the shortlist without flooding it:
    the strongest few per domain (observed, higher risk, more matching words).
    """
    rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    satisfied = frozenset(
        i
        for item in agreements(observations, relationships)
        for i in item.observation_ids
    )
    ordered = sorted(
        (
            g
            for g in groundings(matches, observations, satisfied, text_of=text_of)
            if g.status != "blocked"
        ),
        key=lambda item: (
            item.interval is None,
            item.status != "ready",
            not item.observed,
            item.rule.fact in GENERIC_FACTS,
            not item.rule.signal_groups,
            item.domain.id == "universal",
            rank.get(item.rule.risk, 4),
            -len(item.signals),
            item.rule.id,
            # Ties are settled by the evidence itself (oldest first, then its
            # content), never by observation IDs, which differ between sessions:
            # the same facts must select the same candidates every time.
            tuple(
                (record.created_revision, getattr(record, "fingerprint", "") or "")
                for record in item.records
            ),
        ),
    )
    per_domain: dict[str, int] = {}
    result: list[InvestigationCandidate] = []
    checked: set[tuple[str, tuple[str, ...]]] = set()
    for item in ordered:
        limit = UNIVERSAL_LIMIT if item.domain.id == "universal" else DOMAIN_PER_DOMAIN
        if per_domain.get(item.domain.id, 0) >= limit or len(result) >= DOMAIN_TOTAL:
            continue
        # A generic check (paging) is not offered once evidence-backed ones exist.
        if item.rule.fact in GENERIC_FACTS and result:
            continue
        cited_ids = {record.id for record in item.records}
        # A comparison a detected divergence already formulates is not repeated as
        # a generic rule over the same readings.
        if item.fact in SATISFIABLE and any(cited_ids <= ids for ids in covered):
            continue
        # One check per fact and entity, however many surfaces show the entity.
        who = tuple(
            sorted(
                {
                    str(record.observation.entity_id).casefold()
                    for record in item.records
                    if record.observation.entity_id
                }
            )
        )
        if who and (item.fact, who) in checked:
            continue
        candidate = _domain_candidate(item, target_id, vetoed, allowed)
        if candidate is None:
            continue
        checked.add((item.fact, who))
        if agreement is not None and item.fact in AGREEMENT_FACTS:
            agreement.add(candidate.id)
        per_domain[item.domain.id] = per_domain.get(item.domain.id, 0) + 1
        result.append(candidate)
    return result


RELATION_TOTAL = 3
_RELATION_SCORE = {"critical": 78.0, "high": 70.0, "medium": 58.0, "low": 48.0}


def _entity_records(
    domain: Domain, observations: tuple[Observation, ...]
) -> dict[str, tuple[Observation, ...]]:
    """Usable observations that name each entity of the domain (by label or alias)."""
    found: dict[str, tuple[Observation, ...]] = {}
    for entity in domain.entities:
        words = (entity.label, *entity.aliases)
        cited = tuple(
            record
            for record in observations
            if record.observation.provenance == "observed"
            and record.observation.capability_status not in {"absent", "out_of_scope"}
            and hits(fold(observation_text(record)), words)
        )
        if cited:
            found[entity.id] = cited
    return found


def _vet_candidate(
    candidate: InvestigationCandidate,
    observations: tuple[Observation, ...],
    relationships: tuple[Relationship, ...],
    query: HypothesisQuery,
    divergence_ids: set[str] | frozenset[str] = frozenset(),
) -> tuple[InvestigationCandidate, str | None]:
    """Request scope, target capability and view comparability of one candidate.

    One rule for every observation-backed candidate, whichever planner produced it.
    Returns the (possibly conditional) candidate and the reason it is omitted, if any.
    """
    reason = _candidate_scope_violation(candidate, observations, query)
    cited = tuple(
        item.observation
        for item in observations
        if item.id in candidate.observation_ids
    )
    anchor_targets = {item.target or query.target_id for item in cited}
    failures: list[str] = []
    uncertainty: list[str] = []
    for target_id in anchor_targets:
        capability_anchors = {
            slug(value)
            for item in cited
            if (item.target or query.target_id) == target_id
            for value in (
                item.component,
                item.operation,
                item.subject if item.kind == "feature" else None,
            )
            if value
        }
        if any(
            item.kind == "parent_child" and item.id in candidate.relationship_ids
            for item in relationships
        ):
            capability_anchors.add("hierarchical_relationships")
        requirements = tuple(
            sorted(
                capability_anchors.intersection(
                    item.capability
                    for item in query.context.capability_evidence
                    if item.target == target_id
                )
            )
        )
        gate, gate_reasons, _ = assess_capabilities(
            requirements, query.context.capability_evidence, target_id
        )
        if gate in {"incompatible", "out_of_scope"}:
            failures.extend(gate_reasons)
        elif gate == "conditional":
            uncertainty.extend(gate_reasons)
    if failures:
        return candidate, failures[0]
    readings = {
        view(item)
        for item in observations
        if item.id in candidate.observation_ids and item.observation.value is not None
    }
    if len(readings) > 1 and candidate.id not in divergence_ids:
        # Not comparable as written: say which views differ and ask for one view.
        candidate = candidate.model_copy(
            update={
                "state": "conditional",
                "prerequisites": (
                    "The cited readings were taken under different views ("
                    + "; ".join(sorted(r or "no filter" for r in readings))[:90]
                    + "); compare them only under the same filters, period or currency.",
                    *candidate.prerequisites,
                ),
            }
        )
    if uncertainty:
        candidate = candidate.model_copy(
            update={
                "state": "conditional",
                "prerequisites": tuple(
                    dict.fromkeys((*candidate.prerequisites, *uncertainty))
                ),
            }
        )
    return candidate, reason


def _relation_candidates(
    matches: tuple[DomainMatch, ...],
    observations: tuple[Observation, ...],
    target_id: str | None,
    relationships: tuple[Relationship, ...] = (),
    vetoed: frozenset[str] = frozenset(),
    allowed: frozenset[str] | None = None,
    across_targets: bool = False,
) -> list[InvestigationCandidate]:
    """Checks between two entities the session has already observed.

    The classification only selects which catalog relations to consider; it never
    widens scope. Both ends must appear in saved observations (nothing is
    invented). The check is *observed* when its ends are observed facts and no
    requirement is needed, a *requirement* when a stated requirement is cited, and
    otherwise a *hypothesis* that asks for the documented requirement first.
    """
    patterns = {
        pattern.id: pattern
        for match in matches
        for pattern in match.domain.relation_patterns
    }
    ranked: list[tuple[tuple[object, ...], InvestigationCandidate]] = []
    seen: set[tuple[str, str, str]] = set()
    # One check per pattern and footprint of cited observations, however many overlapping
    # domains name the same relation (an order and a sales order are one fact here).
    checked: list[tuple[str, set[str], set[str]]] = []
    for match in matches:
        if match.origin == "universal" or match.confidence == "unconfirmed":
            continue
        entities = _entity_records(match.domain, observations)
        labels = {item.id: item.label for item in match.domain.entities}
        for relation in match.domain.relations:
            pattern = patterns.get(relation.pattern)
            key = (relation.pattern, relation.a, relation.b)
            if pattern is None or key in seen:
                continue
            first, second = entities.get(relation.a), entities.get(relation.b)
            if not first or not (second or pattern.single_entity):
                continue
            seen.add(key)
            cited = tuple(
                {
                    r.id: r for r in (*first[:2], *(second[:2] if second else ()))
                }.values()
            )
            texts = {r.id: fold(observation_text(r)) for r in cited}
            if not set(pattern.requires) <= traits(cited, texts):
                continue
            a_ids = {r.id for r in first}
            b_ids = {r.id for r in second or ()}
            if any(
                name == pattern.id and a_ids | b_ids == old_a | old_b
                for name, old_a, old_b in checked
            ):
                continue
            # A requirement is not an observed endpoint. Only a statement about
            # the measured relation can establish its expected value.
            requirements = {}
            if pattern.needs_requirement:
                endpoints = [
                    entity
                    for entity in match.domain.entities
                    if entity.id in {relation.a, relation.b}
                ]
                for record in observations:
                    rule = record.observation
                    if (
                        rule.provenance != "stated_requirement"
                        or rule.capability_status in {"absent", "out_of_scope"}
                    ):
                        continue
                    statement = fold(rule.detail or rule.subject)
                    if not hits(statement, pattern.cues):
                        continue
                    if not any(
                        rule.target == end.observation.target
                        and all(
                            not getattr(rule, key_name)
                            or getattr(rule, key_name)
                            == getattr(end.observation, key_name)
                            for key_name in (
                                "entity_id",
                                "condition",
                                "state",
                                "attribute",
                                "basis",
                            )
                        )
                        for end in cited
                    ):
                        continue
                    # A measurement word alone ("quantity") is not a link. Allow
                    # the referring verb ("delivered") when the other side uses it.
                    named = {
                        e.id
                        for e in endpoints
                        if hits(statement, (e.label, *e.aliases))
                    }
                    verbs = {
                        word
                        for word in hits(statement, relation.via)
                        if word.endswith(("ed", "ado", "ada", "ido", "ida"))
                        or word == "entregue"
                    }
                    if len(named) == 2 or (
                        relation.a in named
                        and any(hits(texts[r.id], verbs) for r in (second or ())[:2])
                    ):
                        requirements[statement] = record
            required = len(requirements) == 1
            rule_record = next(iter(requirements.values())) if required else None
            rule_ids = (rule_record.id,) if rule_record else ()
            linked_ids = tuple(
                link.id
                for link in relationships
                if link.provenance == "observed"
                and set(link.observation_ids) & a_ids
                and set(link.observation_ids) & b_ids
                and set(link.observation_ids) <= {r.id for r in cited}
            )[:12]
            joined = bool(linked_ids)
            # Across targets two entities are only linked by evidence: an observed relation
            # between them or a word of the catalog's `via` in what the referring side shows (a mailbox list
            # that shows an owner column). Sharing a vocabulary is not a link.
            if (
                across_targets
                and not joined
                and not hits(
                    " ".join(texts[r.id] for r in first[:2] if r.id in texts),
                    relation.via,
                )
            ):
                continue
            ready = not pattern.needs_requirement or required
            read_only = read_only_surface(cited) or bool(
                pattern.operations
                and not {slug(r.observation.operation or "") for r in cited}
                & {slug(op) for op in pattern.operations}
            )
            a_label, b_label = (
                labels[relation.a],
                labels.get(relation.b, labels[relation.a]),
            )
            steps = tuple(
                kept
                for step in pattern.procedure
                if (
                    kept := authorized_text(
                        step.replace("{a}", a_label).replace("{b}", b_label),
                        vetoed,
                        allowed,
                    )
                )
                is not None
                and not (read_only and mutates(kept))
            )
            if not steps:
                continue
            selector = (
                pattern.id == "dangling_reference"
                and any(
                    hits(text, ("selector", "dropdown", "options", "seletor", "opcoes"))
                    for text in texts.values()
                )
                and not any(
                    hits(
                        text,
                        (
                            "persisted",
                            "saved",
                            "gravado",
                            "salvo",
                            "linked",
                            "vinculado",
                        ),
                    )
                    for text in texts.values()
                )
            )
            if selector:
                steps = (
                    f"Compare available {b_label} options with eligible records under identical filters.",
                    "Distinguish available options from selected and persisted references. Record any missing eligibility rule.",
                )
                pattern = pattern.model_copy(
                    update={
                        "short": "Selector membership",
                        "oracle": "Only options meeting the documented eligibility criteria should appear. An option alone does not establish a saved reference.",
                        "unknown": "Which records are eligible, and is there evidence of a persisted reference?",
                        "mechanism": "A selector may use a stale or differently filtered registry.",
                        "title": "Selector membership may differ from the eligible set.",
                    }
                )
            checked.append((pattern.id, a_ids, b_ids))
            base = f"{a_label} \u2192 {b_label}"
            handle = f"relation:{pattern.id}:{relation.a}:{relation.b}"
            # The fact is the relation on these readings and targets: the same relation
            # on another target is another check, the same one reached twice is one.
            fact = make_fact_key(
                handle
                + (":options" if selector else "")
                + "@"
                + ",".join(sorted({str(r.observation.target or "") for r in cited})),
                cited,
                by_view=False,
            )
            requirement = (
                "documented requirement cited"
                if required
                else "no requirement recorded"
                if pattern.needs_requirement
                else "no requirement needed"
            )
            candidate = InvestigationCandidate(
                id=_identifier(
                    "relation", fact, rule_ids, tuple(sorted(r.id for r in cited))
                ),
                source="domain",
                # A check across two targets starts on the surface of its first end.
                target_id=first[0].observation.target or target_id,
                state="ready" if ready else "conditional",
                objective=f"{pattern.short}: {base}"
                if not pattern.single_entity
                else f"{pattern.short}: {a_label}",
                observation_ids=(*sorted(r.id for r in cited), *rule_ids),
                requirement_ids=rule_ids,
                relationship_ids=linked_ids,
                fact_key=fact,
                pattern_ids=(f"{match.domain.id}:{pattern.id}",),
                invariant_family=f"relation_{pattern.kind}",
                deduplication_context=handle,
                failure_mechanism=pattern.mechanism.replace("{a}", a_label).replace(
                    "{b}", b_label
                ),
                applicability_rationale=(
                    f"Observed: {facts(cited)}. "
                    f"Classification: {match.label()}. "
                    f"Requirement: {requirement}. "
                    "Hypothesis: "
                    + pattern.title.replace("{a}", a_label).replace("{b}", b_label)
                ),
                prerequisites=(
                    "Read-only surface: steps that change data were omitted."
                    if read_only
                    else "Change data only through an authorized operation on this surface.",
                    *(
                        ()
                        if ready
                        else (
                            (
                                "Record the documented requirement for "
                                f"{a_label.lower()} and {b_label.lower()} "
                                "(source and wording) before treating a difference as a defect."
                            ),
                        )
                    ),
                ),
                procedure=(f"Start from the observed facts: {facts(cited)}.", *steps),
                variations=VariationPlan(
                    cases=(),
                    omitted=(),
                    assumptions=("Relation checks are typical for this domain.",),
                    pairwise_bounded=False,
                ),
                expected_relationship=pattern.unknown.replace("{a}", a_label).replace(
                    "{b}", b_label
                ),
                oracle=(
                    "The documented requirement decides: "
                    + (
                        rule_record.observation.detail
                        or rule_record.observation.subject
                    )[:300]
                    + ". A difference it allows is not a defect."
                    if rule_record
                    else pattern.oracle.replace("{a}", a_label).replace("{b}", b_label)
                ),
                oracle_provenance="stated_requirement"
                if pattern.needs_requirement and required
                else "observed_relationship"
                if joined
                else "domain_knowledge",
                oracle_uncertainty=(
                    pattern.unknown.replace("{a}", a_label).replace("{b}", b_label)
                    + " Domain knowledge is a hypothesis; only a stated requirement or "
                    "two surfaces of this product that disagree make a difference a defect."
                ),
                effort="medium",
                expected_evidence=(
                    "Cited observation IDs",
                    f"Readings of {a_label.lower()} and {b_label.lower()} under the same filters",
                    "Sanitized evidence handle for each execution",
                ),
                authorization_constraints=(
                    "Follow the session charter and target exclusions.",
                    "Classification does not authorize any operation.",
                    "Use synthetic or otherwise authorized data; stop where an operation is not authorized.",
                ),
                score=_RELATION_SCORE[pattern.risk] - (0 if ready else 20),
                ranking_signals=(
                    f"relation {pattern.id} between observed entities ({requirement})",
                    "relation check is a hypothesis unless a requirement is cited",
                ),
                risk=pattern.risk,
            )
            # Readings of a value or state on both ends make the comparison concrete;
            # such a check goes before a structural one even if it still needs its requirement.
            concrete = bool(first and second) and all(
                any(
                    number(r.observation.value) is not None or r.observation.state
                    for r in group
                )
                for group in (first, second or ())
            )
            order = (
                not concrete,
                not ready,
                not joined,
                pattern.needs_requirement and not required,
                {"critical": 0, "high": 1, "medium": 2, "low": 3}[pattern.risk],
                key,
            )
            ranked.append((order, candidate))
    ranked.sort(key=lambda item: item[0])
    return [item for _, item in ranked[:RELATION_TOTAL]]


def _one_per_fact(items: list[InvestigationCandidate]) -> list[InvestigationCandidate]:
    """Keep the strongest candidate for each verified fact (same entities, surfaces and view).

    Two candidates with different titles or rules that verify one fact are one
    investigation; the executable, observed-relationship one is kept.
    """

    def strength(item: InvestigationCandidate) -> tuple[bool, bool, float]:
        return item.state == "ready", item.source == "relationship", item.score

    best: dict[str, InvestigationCandidate] = {}
    for item in items:
        if item.fact_key is not None and (
            item.fact_key not in best or strength(item) > strength(best[item.fact_key])
        ):
            best[item.fact_key] = item
    return [
        item for item in items if item.fact_key is None or best[item.fact_key] is item
    ]


def _domain_title(item: Grounding) -> str:
    """Rule handle plus the concrete subject: short, never the observation's text."""
    rule = item.rule
    first = item.records[0].observation
    anchor = first.entity_id or first.subject
    if len(anchor) > 36:
        anchor = anchor[:35].rstrip() + "…"
    if rule.short is None:
        return rule.title
    shown = f"{rule.short}: {anchor}"
    if (
        first.value is not None
        and first.entity_id
        and {"summary_value", "quantity"} & set(rule.requires)
        and number(first.value) is not None
    ):
        shown += f" ({str(first.value)[:14]})"
    return shown


def _domain_candidate(
    item: Grounding,
    target_id: str | None,
    vetoed: frozenset[str] = frozenset(),
    allowed: frozenset[str] | None = None,
) -> InvestigationCandidate | None:
    """None when every step would need a change the cited surface cannot make.

    The surface's own operation is the only authorized action the procedure may
    use; on a read-only surface, steps and variations that change data are
    omitted rather than asked for.
    """
    rule = item.rule
    cited = item.records
    interval = item.interval
    if interval:
        lo, hi, unit = interval
        # Values already observed for this count need no new test; when every
        # boundary value was seen, the stated range is covered.
        values = sorted(
            {max(0, lo - 1), lo, lo + 1, hi - 1, hi, hi + 1} - set(item.exercised)
        )
        if not values:
            return None
        seen = (
            f" Seen: {', '.join(map(str, item.exercised[:6]))}; untested: "
            f"{', '.join(map(str, values))}."
            if item.exercised
            else ""
        )
        rule = rule.model_copy(
            update={
                "short": f"Limit boundary {lo}–{hi} {unit}",
                "oracle": f"Documented range {lo}–{hi} {unit}.{seen} "
                + cited[0].observation.subject,
                "unknown": "Confirm endpoint inclusion, validation stage and the counting unit.",
                "procedure": [
                    "Verify the visible constraints and the count of distinct valid entries.",
                    "If authorized, edit only a disposable draft. Hold all other values fixed and compare both endpoints with their neighbors.",
                    "Check that rejection preserves previously valid entries.",
                ],
                "variations": [f"{v} {unit}" for v in values],
            }
        )
    read_only = read_only_surface(cited) or bool(
        rule.operations
        and not {slug(r.observation.operation or "") for r in cited}
        & {slug(op) for op in rule.operations}
    )
    # Vetoed or unauthorized operations leave neither the procedure nor the
    # variations, whatever the surface can change; a conditional step keeps its
    # authorized alternative.
    steps = tuple(
        kept
        for step in rule.procedure
        if (kept := authorized_text(step, vetoed, allowed)) is not None
        and not (read_only and mutates(kept))
    )
    if not steps:
        return None
    operation = cited[0].observation.operation
    guard = (
        "Read-only surface: steps that change data were omitted; do not change any "
        "record to complete this check."
        if read_only
        else f"Change data only through the authorized '{operation}' operation on this "
        "surface and only where no exclusion applies; skip any step that needs another operation."
    )
    targets = {record.observation.target for record in cited}
    target = next(iter(targets)) if len(targets) == 1 else target_id
    observed = item.observed and item.status == "ready"
    if interval and (operation not in {"create", "update", "edit_draft"} or read_only):
        observed = False
        guard = "Identify an authorized disposable editor for this count. This reading alone cannot test enforcement."
    signals = ", ".join(item.signals[:4]) or "capability words"
    cases = tuple(
        VariationCase(
            id="VAR-" + hashlib.sha256(f"{rule.id}|{text}".encode()).hexdigest()[:20],
            kind="metamorphic",
            comparison=kept,
        )
        for text in rule.variations[:6]
        if (kept := authorized_text(text, vetoed, allowed)) is not None
        and not (read_only and mutates(kept))
    )
    return InvestigationCandidate(
        id=_identifier("domain", rule.id, tuple(r.id for r in cited), (target or "",)),
        source="domain",
        target_id=target,
        state="ready" if observed else "conditional",
        objective=(
            f"{rule.short}: {cited[0].observation.entity_id or interval[2]}"
            if interval
            else _domain_title(item)
        ),
        requirement_ids=(cited[0].id,) if interval else (),
        observation_ids=tuple(sorted(record.id for record in cited)),
        fact_key=make_fact_key(
            item.fact + (f":{interval}" if interval else ""),
            cited,
            by_view=bool(interval),
        ),
        pattern_ids=(rule.id, *rule.refs),
        invariant_family=f"domain_{rule.kind}",
        deduplication_context=f"domain:{rule.id}",
        failure_mechanism=rule.mechanism,
        applicability_rationale=(
            f"{item.domain.label} / {item.capability.label} ({rule.id}, {rule.kind}); "
            f"{rule.title} "
            f"observed words: {signals}. Observed: {facts(cited)}."
            + (
                f" Related catalog patterns: {', '.join(rule.refs)}."
                if rule.refs
                else ""
            )
            + (
                f" {item.elsewhere} more matching observation(s) on other surfaces."
                if item.elsewhere
                else ""
            )
        ),
        prerequisites=(guard,)
        if observed
        else (
            *item.needs,
            guard,
            *(
                ()
                if item.status == "needs"
                else ("Confirm the cited facts by observing them before execution.",)
            ),
        ),
        procedure=(
            f"Start from the observed facts: {facts(cited)}.",
            *steps,
            f"Open question: {rule.unknown}",
        ),
        variations=VariationPlan(
            cases=cases,
            omitted=(),
            assumptions=("Variations are typical for this domain, not requirements.",),
            pairwise_bounded=False,
        ),
        expected_relationship=rule.unknown,
        oracle=rule.oracle,
        oracle_provenance="stated_requirement" if interval else "domain_knowledge",
        oracle_uncertainty=(
            f"{rule.unknown} Domain knowledge describes common practice, not this "
            "product's requirement; a difference is a question unless a stated "
            "requirement or two of the product's own surfaces disagree."
        ),
        effort="medium"
        if rule.affinity == "read"
        else "high"
        if rule.risk == "critical"
        else "medium",
        expected_evidence=(
            "Cited observation IDs",
            "Values or states on every compared surface",
            "Sanitized evidence handle for each execution",
        ),
        authorization_constraints=(
            "Follow the session charter and target exclusions.",
            *rule.safety,
            "Use synthetic or otherwise authorized data; stop where an operation is not authorized.",
        ),
        score=_DOMAIN_SCORE[rule.risk] - (0 if observed else 20),
        ranking_signals=(
            f"domain knowledge {rule.id} grounded in {len(cited)} observation(s)",
            "domain rule is a hypothesis, not a product requirement",
        ),
        risk=rule.risk,
    )


# A pattern retrieved this strongly for the observed readings may be offered
# without a reviewed recipe, anchored to one reading of a surface it covers.
RETRIEVAL_ANCHOR_MIN_SCORE = 75.0
RETRIEVAL_ANCHOR_TOP = 3
RETRIEVAL_ANCHOR_MIN_SHARED = 2
RETRIEVAL_ANCHOR_MIN_RARITY = 6.0  # natural-log rarity, summed over shared stems


# Development-only funnel trace. Evaluation scripts set this to a list to see
# why a pattern did or did not become a candidate; it is None in normal use,
# so nothing is recorded and no response changes.
PLANNER_TRACE: list[dict[str, Any]] | None = None


def _trace(event: str, **data: Any) -> None:
    if PLANNER_TRACE is not None:
        PLANNER_TRACE.append({"event": event, **data})


_GROUNDED = frozenset({"observed", "stated_requirement"})
OBSERVED_TEXT_LIMIT = 1000


def _readings(
    observations: tuple[Observation, ...], target: str | None
) -> list[Observation]:
    return [
        record
        for record in observations
        if record.observation.target == target
        and record.observation.provenance in _GROUNDED
    ]


def observed_text(observations: tuple[Observation, ...], target: str | None) -> str:
    """The newest grounded readings of one target, as retrieval text.

    Newest first until the limit, so a long old reading never pushes out a
    recent one; each reading is clipped to a quarter of the limit.
    """
    kept: list[str] = []
    size = 0
    for record in reversed(_readings(observations, target)[-8:]):
        text = observation_text(record)[: OBSERVED_TEXT_LIMIT // 4]
        if size + len(text) > OBSERVED_TEXT_LIMIT:
            break
        kept.append(text)
        size += len(text) + 1
    return " ".join(reversed(kept))


def _facet_stems(facets: Iterable[str]) -> frozenset[str]:
    return frozenset(
        reading_terms.stem(word)
        for value in facets
        for word in value.split("_")
        if len(word) >= 4
    )


def reading_support(
    pattern: DefectPattern,
    observations: tuple[Observation, ...],
    target: str | None,
    ignored: frozenset[str],
) -> dict[str, frozenset[str]]:
    """Per grounded reading, the distinctive stems it shares with the pattern.

    Only affirmative clauses count, so "no autosave" never supports an
    autosave pattern. Portuguese readings are compared through their concepts.
    """
    own = reading_terms.stems(entry_text(pattern), ignored, bilingual=False)
    support: dict[str, frozenset[str]] = {}
    for record in _readings(observations, target):
        shared = (
            reading_terms.affirmed_stems(observation_text(record)) - ignored
        ) & own
        if shared:
            support[record.id] = shared
    return support


_RANK = {"observed": 2}
# Who acts or what holds the data is not what a precondition asks for: "lets
# the user edit several rows" turns on the rows, not on the user.
_ACTOR_STEMS = frozenset(
    reading_terms.stem(word)
    for word in ("user", "users", "product", "system", "record", "records", "item")
)


def _resolve(said: list[tuple[int, int, str]]) -> str | None:
    """``affirm``/``deny`` from (revision, provenance rank, polarity) statements.

    The newest revision decides; within it, or against an older statement,
    only stronger provenance (observed over stated) overrides. Anything else
    stays unresolved (``None``), as does silence.
    """
    if not said:
        return None
    newest = max(revision for revision, _, _ in said)
    latest = [item for item in said if item[0] == newest]
    best = max(rank for _, rank, _ in latest)
    leading = {polarity for _, rank, polarity in latest if rank == best}
    if len(leading) > 1:
        return None
    verdict = leading.pop()
    opposed = [rank for _, rank, polarity in said if polarity != verdict]
    if opposed and max(opposed) > best:
        return None
    return verdict


def _conjuncts(sentence: str) -> list[str]:
    """The parts of a precondition sentence joined by commas or "and"."""
    return [
        part.strip() for part in re.split(r"[,;]|\band\b", sentence) if part.strip()
    ]


def applicability_readings(
    pattern: DefectPattern,
    observations: tuple[Observation, ...],
    target: str | None,
    ignored: frozenset[str],
) -> tuple[str, str | None]:
    """How the grounded readings of ``target`` bear on the pattern's own terms.

    Each part of an ``applies_when`` precondition ("a later distinct draft")
    is *confirmed* by an affirmative clause sharing one of its distinctive
    stems, *denied* by a clause saying such a thing does not exist ("não
    existe rascunho separado"), and otherwise unknown; doubt ("talvez") is
    never confirmation. The pattern is ``unknown`` only when the readings
    confirm one part and leave another part of two or more distinctive stems
    open; silence on every part is left to retrieval. When readings disagree, the newest revision decides
    unless the other side has stronger provenance (observed over stated), and
    then the part stays unresolved; readings of one revision are simultaneous. An exception (``does_not_apply_when``) is confirmed
    only by one affirmative clause carrying every one of its distinctive
    stems (two at least).

    Returns ``("denied" | "excluded" | "unknown" | "confirmed", detail)``.
    Component and operation words never count.
    """
    readings = [
        record
        for record in observations
        if record.observation.target == target
        and record.observation.provenance in _GROUNDED
    ]
    # The pattern's own surfaces and operations ("a form or table") say where,
    # not whether, so they count no more than the query's.
    app = pattern.applicability
    ignored = ignored | _facet_stems((*app.components, *app.operations))
    texts = [observation_text(record) for record in readings]
    affirmed = [reading_terms.affirmed_stems(text) - ignored for text in texts]
    absent = [reading_terms.absent_stems(text) for text in texts]
    ranks = [_RANK.get(record.observation.provenance, 1) for record in readings]
    revisions = [record.updated_revision for record in readings]
    for exception in app.does_not_apply_when:
        own = reading_terms.stems(exception, ignored, bilingual=False)
        if len(own) < 2:
            continue
        for text in texts:
            for clause in reading_terms.clauses(reading_terms.unnamed(text)):
                if reading_terms.clause_affirms(clause) and own <= reading_terms.stems(
                    clause
                ):
                    return "excluded", exception
    unknown: str | None = None
    confirmed = False
    for sentence in app.applies_when:
        for part in _conjuncts(sentence):
            own = reading_terms.stems(part, ignored, bilingual=False)
            if not own or not reading_terms.clause_affirms(reading_terms.fold(part)):
                continue
            said = [
                (revisions[index], ranks[index], polarity)
                for index in range(len(readings))
                for polarity in (
                    *(("affirm",) if affirmed[index] & own else ()),
                    *(("deny",) if any(own & item for item in absent[index]) else ()),
                )
            ]
            verdict = _resolve(said)
            if verdict == "deny":
                return "denied", part
            if verdict == "affirm":
                confirmed = True
            elif len(own - _ACTOR_STEMS) >= 2:
                unknown = unknown or part
    # A gap counts only beside a confirmed part: readings that confirm the
    # schedule but say nothing of the draft leave the draft open, while
    # readings silent on every part leave the decision to retrieval.
    return ("unknown", unknown) if unknown and confirmed else ("confirmed", None)


def stem_rarity(patterns: Iterable[DefectPattern]) -> dict[str, float]:
    """How unusual each stem is across the catalog's pattern descriptions."""
    counted: Counter[str] = Counter()
    total = 0
    for pattern in patterns:
        total += 1
        counted.update(reading_terms.stems(entry_text(pattern), bilingual=False))
    return {stem: math.log(total / count) for stem, count in counted.items()}


def strong_matches(
    results: Results,
    readings: str,
    pattern_of: Callable[[str], DefectPattern],
    facets: Iterable[str],
    rarity: dict[str, float] | None = None,
) -> dict[str, float]:
    """The few applicable patterns the readings themselves point to.

    Structure alone (component and operation) scores every pattern of a surface
    highly, so a pattern also needs two distinctive word stems shared between
    the readings' affirmative clauses and its own description. The reading's
    component and operation words do not count. With ``rarity`` (how unusual a
    stem is in the catalog) the shared stems must also be telling ones: "user" and
    "document" together say less than "recurrence" alone.
    """
    ignored = _facet_stems(facets)
    said = reading_terms.affirmed_stems(readings) - ignored
    ranked: list[tuple[float, float, str]] = []
    for match in results.results:
        if (
            match.applicability != "applicable"
            or match.score < RETRIEVAL_ANCHOR_MIN_SCORE
        ):
            continue
        own = reading_terms.stems(
            entry_text(pattern_of(match.id)), ignored, bilingual=False
        )
        shared = said & own
        _trace(
            "retrieved",
            pattern=match.id,
            score=round(match.score, 1),
            shared=sorted(shared),
        )
        weight = float(len(shared))
        if rarity is not None:
            weight = sum(rarity.get(stem, 0.0) for stem in shared)
            if weight < RETRIEVAL_ANCHOR_MIN_RARITY:
                continue
        if len(shared) >= RETRIEVAL_ANCHOR_MIN_SHARED:
            ranked.append((weight, match.score, match.id))
    ranked.sort(key=lambda item: (-item[0], -item[1], item[2]))
    chosen = {
        pattern_id: score for _, score, pattern_id in ranked[:RETRIEVAL_ANCHOR_TOP]
    }
    _trace("strong", patterns=list(chosen))
    return chosen


def text_capabilities(
    required: tuple[str, ...],
    observations: tuple[Observation, ...],
    target: str,
) -> tuple[CapabilityEvidence, ...]:
    """Capabilities a grounded reading names outright, such as facet counts.

    One affirmative clause of a reading on this target must name every word
    of four or more letters in the capability (Portuguese concepts included).
    A clause with a denial, a contraction such as "aren't", or doubt
    ("talvez", "maybe") is never evidence; negative capabilities are never
    inferred.
    """
    found: list[CapabilityEvidence] = []
    for capability in required:
        for record in reversed(observations):
            item = record.observation
            if (
                item.target != target
                or item.provenance not in _GROUNDED
                or item.capability_status
                in {"absent", "out_of_scope", "unknown", "inferred"}
            ):
                continue
            if reading_terms.names_capability(capability, observation_text(record)):
                found.append(
                    CapabilityEvidence(
                        capability=capability,
                        status="observed"
                        if item.provenance == "observed"
                        else "documented",
                        target=target,
                        confidence=item.confidence,
                        provenance=item.provenance,
                    )
                )
                break
    return tuple(found)


def _catalog_direct_candidates(
    engine: HeuristicEngine,
    query: HypothesisQuery,
    matches: tuple[Results, Results],
    observations: tuple[Observation, ...],
    strong: dict[str, float] | None = None,
) -> tuple[list[InvestigationCandidate], set[str]]:
    """Ground reviewed pattern procedures in the same target and authorized operations.

    A pattern without a reviewed recipe needs an observed reading that names its
    mechanism, or (``strong``) a top retrieval score for the readings plus an
    observed reading of a surface it covers.
    """
    strong = strong or {}
    if query.allowed_operations is None or query.allowed_components is None:
        return [], set()
    taxonomy = engine.retrieval.catalog.taxonomy
    facets, excluded, _ = normalize(query.context, taxonomy)
    components = set(facets.get("components", ()))
    operations = set(facets.get("operations", ()))
    pattern_scores = {match.id: match.score for match in matches[0].results}
    heuristic_scores = {match.id: match.score for match in matches[1].results}
    candidates: list[InvestigationCandidate] = []
    diagnostics: set[str] = set()
    if not components or not operations:
        return candidates, {"missing_application_context"}
    facet_stems = _facet_stems((*components, *operations))

    for pattern in engine.retrieval.catalog.patterns:
        app = pattern.applicability
        recipe = app.direct
        discovery = None
        kind = "direct"
        if recipe is None and pattern.status == "active":
            discovery = discovery_recipe(pattern, observations, query.target_id)
            kind = "mechanism"
            support: dict[str, frozenset[str]] = {}
            if discovery is None and pattern.id in strong:
                support = reading_support(
                    pattern, observations, query.target_id, facet_stems
                )
                discovery = retrieval_recipe(
                    pattern, observations, query.target_id, support
                )
                kind = "retrieval"
                _trace(
                    "anchor",
                    pattern=pattern.id,
                    anchored=discovery is not None,
                    support={key: sorted(value) for key, value in support.items()},
                )
            if discovery is None:
                if pattern.id in pattern_scores:
                    diagnostics.add("no_matching_pattern_evidence")
                continue
            recipe, anchor = discovery
        if (
            pattern.status != "active"
            or recipe is None
            or recipe.component not in components
            or not (operations & set(recipe.operations))
        ):
            if discovery is not None:
                _trace("dropped", pattern=pattern.id, kind=kind, reason="surface")
            continue
        if (
            recipe.component not in query.allowed_components
            or not set(recipe.operations).issubset(query.allowed_operations)
            or set(recipe.operations).intersection(excluded.get("operations", ()))
            or set(app.conditions).intersection(query.excluded_conditions)
        ):
            diagnostics.add("authorization_exclusions")
            _trace("dropped", pattern=pattern.id, kind=kind, reason="authorization")
            continue
        if (
            domain_blocks(
                query.context,
                pattern,
                facets.get("domains", ()),
                app.domains,
                taxonomy,
            )
            or locale_blocks(query.context, pattern)
            or presumption_blocks(query.context, pattern, operations)
        ):
            diagnostics.add("incompatible_capabilities")
            _trace(
                "dropped",
                pattern=pattern.id,
                kind=kind,
                reason="locale"
                if locale_blocks(query.context, pattern)
                else "presumption"
                if presumption_blocks(query.context, pattern, operations)
                else "domain",
            )
            continue
        bearing, _ = applicability_readings(
            pattern, observations, query.target_id, facet_stems
        )
        if bearing in {"denied", "excluded"}:
            # The readings say the pattern's own precondition does not hold
            # here, or that its documented exception does.
            diagnostics.add("incompatible_capabilities")
            _trace("dropped", pattern=pattern.id, kind=kind, reason=bearing)
            continue
        explicit_coordinates = {recipe.component, *recipe.operations}.intersection(
            item.capability
            for item in query.context.capability_evidence
            if item.target == query.target_id
        )
        requirements = tuple(
            dict.fromkeys((*app.required_capabilities, *sorted(explicit_coordinates)))
        )
        named = text_capabilities(requirements, observations, query.target_id)
        available = (*query.context.capability_evidence, *named)
        gate, _, missing = assess_capabilities(requirements, available, query.target_id)
        if gate in {"out_of_scope", "incompatible"}:
            diagnostics.add(
                "authorization_exclusions"
                if gate == "out_of_scope"
                else "incompatible_capabilities"
            )
            _trace("dropped", pattern=pattern.id, kind=kind, reason=gate)
            continue
        if missing:
            diagnostics.add("missing_application_context")
            if discovery is None:
                continue

        referenced = tuple(
            item
            for item in observations
            if item.observation.provenance in {"observed", "stated_requirement"}
            and item.observation.target == query.target_id
            and item.observation.component == recipe.component
            and item.observation.operation in recipe.operations
        )
        if discovery is not None:
            referenced = (anchor,)
        if kind == "retrieval":
            # Cite the reading that carries the evidence too, when the anchor
            # is only the surface it was seen on (at most two citations).
            backing = max(
                (key for key in support if key != anchor.id),
                key=lambda key: (len(support[key]), key),
                default=None,
            )
            if backing is not None and len(support[backing]) > len(
                support.get(anchor.id, ())
            ):
                referenced = (
                    next(item for item in observations if item.id == backing),
                    anchor,
                )
        has_observed_path = (
            any(item.observation.provenance == "observed" for item in referenced)
            or query.context.origins.get("operations") == "observed"
        )
        missing_operations = tuple(sorted(set(recipe.operations) - operations))
        state: CandidateState = (
            "ready" if has_observed_path and not missing_operations else "conditional"
        )
        if kind == "mechanism":
            state = "context_discovery"
        elif kind == "retrieval" and (missing or bearing == "unknown"):
            # A retrieval match is ready only when the readings confirm every
            # part of the pattern's precondition, not just its vocabulary.
            state = "conditional"
        prerequisites = (
            *(
                f"Verify the missing capability {term} from authorized evidence."
                for term in missing
            ),
            *app.applies_when,
            *(
                f"Stop if this exception applies: {item}"
                for item in app.does_not_apply_when
            ),
            *(
                f"Verify that {term} is available on this target."
                for term in missing_operations
            ),
            *(
                ("Verify the documented interaction in the application first.",)
                if not has_observed_path
                else ()
            ),
        )
        heuristic_guidance = {}
        for heuristic_id in sorted(
            pattern.related_heuristics,
            key=lambda item: (-heuristic_scores.get(item, 0.0), item),
        ):
            heuristic = engine.retrieval.get_heuristic(heuristic_id)
            if (
                heuristic.status == "active"
                and pattern.category in heuristic.compatible_categories
                and (
                    recipe.component in heuristic.components
                    or operations.intersection(heuristic.operations)
                )
            ):
                heuristic_guidance[heuristic.id] = heuristic.reasoning_principle
                break
        oracle = pattern.oracles[0]
        relevance = (
            strong[pattern.id]
            if kind == "retrieval"
            else pattern_scores.get(pattern.id, 0.0)
        )
        base = {"direct": 62, "retrieval": 50}.get(kind, 62) if state == "ready" else 42
        if kind == "retrieval" and state != "ready":
            base = 34
        candidates.append(
            InvestigationCandidate(
                id=_identifier(
                    "pattern",
                    pattern.id,
                    (anchor.id,) if discovery else (),
                    (query.target_id,),
                ),
                fact_key=make_fact_key(pattern.id, referenced) if discovery else None,
                source="catalog",
                target_id=query.target_id or None,
                state=state,
                objective=f"Check whether {pattern.name.rstrip('.').lower()}."
                + (
                    f' (observed: "{clip(referenced[-1].observation.subject, 40)}")'
                    if referenced
                    else ""
                ),
                observation_ids=tuple(item.id for item in referenced[-8:]),
                pattern_ids=(pattern.id,),
                heuristic_guidance=heuristic_guidance,
                required_capabilities=requirements,
                capability_evidence=tuple(
                    item
                    for item in available
                    if item.target == query.target_id
                    and item.capability in requirements
                )[:12],
                operation_scope=tuple(recipe.operations),
                primary_component=recipe.component,
                deduplication_context=recipe.component,
                failure_mechanism=pattern.failure_mechanism,
                applicability_rationale=(
                    f"{pattern.id} matches {recipe.component} and "
                    f"{', '.join(sorted(set(recipe.operations) & operations))} on this target."
                    + (f" Observed: {facts(referenced[-3:])}." if referenced else "")
                ),
                prerequisites=prerequisites,
                procedure=(
                    (f"Start from the observed context: {facts(referenced[-3:])}.",)
                    if referenced
                    else ()
                )
                + tuple(recipe.procedure),
                variations=plan_variations((), budget=1),
                expected_relationship=pattern.expected_behavior,
                oracle=oracle.check
                + (
                    f" Baseline observed: {facts(referenced[-2:], 2)}; "
                    "the expected value is unknown unless a requirement is cited."
                    if referenced
                    else ""
                ),
                oracle_provenance="catalog_pattern",
                risk=pattern.risk.default,
                oracle_uncertainty=oracle.uncertainty,
                effort=recipe.effort,
                expected_evidence=tuple(pattern.evidence),
                authorization_constraints=(
                    *pattern.safety,
                    "Use the recorded target and operations; stop if the fixture needs extra permissions or setup.",
                ),
                score=min(92.0, base + relevance * 0.26),
                ranking_signals=(
                    {
                        "mechanism": "catalog mechanism requires applicability review",
                        "retrieval": "catalog pattern retrieved for an observed reading of a surface it covers",
                    }.get(
                        kind, "direct catalog pattern matched structured target context"
                    ),
                    f"retrieval relevance={relevance:.1f}",
                ),
            )
        )
    for item in candidates:
        _trace(
            "candidate",
            pattern=item.pattern_ids[0],
            state=item.state,
            score=round(item.score, 1),
        )
    if not candidates and not diagnostics:
        diagnostics.add("no_relevant_knowledge")
    return candidates, diagnostics


def _has_reason(
    candidate: InvestigationCandidate,
    read: Sequence[symptoms.Facts],
    lex: symptoms.Lexicon,
    rules: dict[str, DomainRule],
) -> bool:
    """Whether a domain rule has something in the facts to start from.

    Its vocabulary alone ("list", "address") says where the tester is, not that
    anything is worth a check. A rule that names its signs needs exactly those. A
    rule whose own evidence is compound (several word groups, or a stated
    condition that was read) already describes its mechanism. Any other needs a
    surprise in a fact it cites. None survives a later fact that says the thing
    was checked and is right.
    """
    if candidate.source != "domain" or candidate.requirement_ids:
        return True
    rule = rules.get(candidate.pattern_ids[0]) if candidate.pattern_ids else None
    cited = set(candidate.observation_ids)
    for facts_read in read:
        mine = cited & set(facts_read.texts)
        if not mine or mine & facts_read.calm(lex) or facts_read.closed(lex):
            continue
        if rule is not None and rule.signs:
            affirmed = facts_read.affirmed(lex)
            because = set(rule.signs) if set(rule.signs) <= affirmed else set()
            if affirmed & set(rule.unless_signs):
                because = set()
        elif rule is not None and (
            len(rule.signal_groups) > 1
            # Any application has dates and totals: a universal rule's single
            # condition is still no reason to check them.
            or (
                rule.requires
                and candidate.state == "ready"
                and not rule.id.startswith("UNIV-")
            )
        ):
            because = {"own_evidence"}
        else:
            because = facts_read.surprising(lex, mine) - symptoms.ABSENCES
        if because:
            _trace("domain", pattern=candidate.pattern_ids[0], because=sorted(because))
            return True
    return False


def _signed_domains(
    known: tuple[Domain, ...],
    matches: tuple[DomainMatch, ...],
    read: Sequence[symptoms.Facts],
    lex: symptoms.Lexicon,
) -> tuple[DomainMatch, ...]:
    """Domains whose vocabulary is thin here but one of whose rules names exactly
    what the facts show (two saved networks that overlap); only those rules."""
    seen = {match.domain.id for match in matches}
    found: list[DomainMatch] = []
    for domain in known:
        if domain.id in seen or domain.status != "active":
            continue
        capabilities = []
        for capability in domain.capabilities:
            rules = [
                rule
                for rule in capability.rules
                if rule.signs
                and any(set(rule.signs) <= item.affirmed(lex) for item in read)
            ]
            if rules:
                capabilities.append(capability.model_copy(update={"rules": rules}))
        if capabilities:
            found.append(
                DomainMatch(
                    domain.model_copy(update={"capabilities": capabilities}),
                    "inferred",
                    tuple(capabilities[0].rules[0].signs),
                    "unconfirmed",
                )
            )
    return tuple(found)


def _surface(record: Observation) -> bool:
    item = record.observation
    return bool(
        item.provenance == "observed"
        and item.target
        and item.component
        and item.operation
    )


def _symptom_candidates(
    engine: HeuristicEngine,
    query: HypothesisQuery,
    read: Sequence[symptoms.Facts],
    lex: symptoms.Lexicon,
) -> list[InvestigationCandidate]:
    """Patterns the facts describe from the screen, each as one comparison.

    Independent of the taxonomy: testers name components after the screen
    ("Loans"), and the fact, not the label, says what is worth comparing. The
    suggestion stays on the surface of the fact it starts from and only compares;
    it never asks for a change.
    """
    # Vetoes may use words outside the taxonomy; they are applied when candidates
    # are vetted, not here.
    open_context = query.context.model_copy(
        update={"excluded_components": (), "excluded_operations": ()}
    )
    facets, _, _ = normalize(open_context, engine.retrieval.catalog.taxonomy)
    operations = set(facets.get("operations", ()))
    best: dict[str, tuple[symptoms.Recognition, symptoms.Facts]] = {}
    for facts_read in read:
        for item in symptoms.recognize(lex, facts_read):
            known = best.get(item.pattern_id)
            if known is None or item.score > known[0].score:
                best[item.pattern_id] = (item, facts_read)
    found: list[InvestigationCandidate] = []
    for pattern_id, (item, facts_read) in best.items():
        pattern = engine.retrieval.get_pattern(pattern_id)
        app = pattern.applicability
        records = {record.id: record for record in facts_read.records}
        referenced = tuple(records[key] for key in item.records)
        # The surface to work on: a requirement or a loose note names none, so an
        # observed fact told with it does.
        anchor = next(
            (
                record
                for record in (*referenced, *facts_read.records)
                if _surface(record)
            ),
            referenced[0],
        )
        if anchor not in referenced:
            referenced = (*referenced, anchor)
        standing, open_part = applicability_readings(
            pattern, facts_read.records, anchor.observation.target or "", frozenset()
        )
        # A precondition nobody has seen yet is asked for first.
        doubts = [
            *(
                ["Confirm on screen the part of the fact still in doubt."]
                if item.doubtful
                else []
            ),
            *(
                [f"Confirm on screen: {open_part}"]
                if standing == "unknown" and open_part
                else []
            ),
        ]
        if not doubts and not any(
            record.observation.provenance == "stated_requirement"
            for record in facts_read.records
        ):
            # The catalog says so where only an explicit rule makes it a defect.
            doubts = [
                f"Confirm on screen or in the documentation: {sentence}"
                for sentence in app.applies_when
                if "explicitly" in sentence
            ][:1]
        reason = None
        if pattern.status != "active":
            reason = "status"
        elif set(app.conditions) & set(query.excluded_conditions):
            reason = "authorization"
        elif presumption_blocks(query.context, pattern, operations):
            reason = "presumption"
        elif standing in {"denied", "excluded"}:
            reason = "denied"
        else:
            # Only what is known to be missing here silences it; an unknown
            # capability is what the comparison itself would show.
            surface = anchor.observation.target or query.target_id or ""
            gate, _, _ = assess_capabilities(
                tuple(app.required_capabilities),
                query.context.capability_evidence,
                surface,
            )
            if gate in {"out_of_scope", "incompatible"}:
                reason = gate
        _trace(
            "symptom",
            pattern=pattern_id,
            signs=list(item.signs),
            score=item.score,
            dropped=reason,
        )
        if reason:
            continue
        target = anchor.observation.target or query.target_id or ""
        oracle = pattern.oracles[0]
        found.append(
            InvestigationCandidate(
                id=_identifier("symptom", pattern_id, (anchor.id,), (target,)),
                fact_key=make_fact_key(pattern_id, referenced),
                source="catalog",
                target_id=target or None,
                state="conditional" if doubts else "ready",
                objective=f"Check whether {pattern.name.rstrip('.').lower()}.",
                observation_ids=tuple(record.id for record in referenced[:8]),
                pattern_ids=(pattern_id,),
                operation_scope=(slug(anchor.observation.operation),)
                if anchor.observation.operation
                else (),
                primary_component=slug(anchor.observation.component or "") or None,
                deduplication_context=pattern_id,
                failure_mechanism=pattern.failure_mechanism,
                applicability_rationale=(
                    f"{pattern_id}: the saved facts read like this pattern "
                    f"({', '.join(name.replace('_', ' ') for name in item.signs)}). "
                    f"Observed: {facts(referenced[:3])}."
                ),
                prerequisites=(
                    *doubts,
                    *app.applies_when,
                    *(
                        f"Stop if this exception applies: {text}"
                        for text in app.does_not_apply_when
                    ),
                ),
                procedure=(
                    f"Start from the observed facts: {facts(referenced[:3])}.",
                    item.compare,
                    *evidence_steps(pattern),
                    f"Open question: {oracle.uncertainty}",
                ),
                variations=plan_variations((), budget=1),
                expected_relationship=pattern.expected_behavior,
                oracle=item.compare,
                oracle_provenance="catalog_pattern",
                oracle_uncertainty=oracle.uncertainty,
                effort="low",
                expected_evidence=tuple(pattern.evidence),
                authorization_constraints=(
                    *pattern.safety,
                    "Use the recorded target and operations; stop if the fixture needs extra permissions or setup.",
                ),
                # 74-94: a described symptom outranks a generic rule, not a
                # contradiction between the session's own readings.
                score=min(94.0, 70.0 + 5 * item.score + (3 if item.tense else 0)),
                ranking_signals=(
                    "saved facts describe this pattern from the screen",
                    f"signs={', '.join(item.signs)}",
                ),
                risk=pattern.risk.default,
                fit=max(1.0, item.score / symptoms.ENOUGH_SURPRISE),
            )
        )
    return found


class HypothesisPlanner:
    """Reusable service over the existing catalog engine and session observation records."""

    def __init__(
        self, catalog: HeuristicEngine | None = None, *, contextual: bool = False
    ) -> None:
        """``contextual``: suggest only what the saved facts themselves point to
        (routine-3). The other profiles keep the broader, structural plan."""
        self.catalog = catalog
        self.contextual = contextual
        self._rarity: dict[str, float] | None = None

    def _stem_rarity(self) -> dict[str, float]:
        if self._rarity is None:
            assert self.catalog is not None
            self._rarity = stem_rarity(self.catalog.retrieval.catalog.patterns)
        return self._rarity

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
        domain_matches: tuple[DomainMatch, ...] = (),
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
        # A reading a later capture replaced is not evidence: every generator below
        # sees only the current readings, and relations follow the newest one.
        current = assess(observations).current(observations)
        current_ids = {item.id for item in current}
        live_relationships = tuple(
            item
            for item in considered_relationships
            if set(item.observation_ids) <= current_ids
        )
        agreed = tuple(
            frozenset(item.observation_ids)
            for item in agreements(observations, considered_relationships)
        )
        invariant_evaluation = evaluate_invariants(current, live_relationships)
        agreement: set[str] = set()
        candidates = [
            item
            for item in _relationship_candidates(current, live_relationships)
            # Readings that already agree owe no further check of the same pair.
            if not any(set(item.observation_ids) <= ids for ids in agreed)
        ]
        divergences, superseded, covered = _divergence_candidates(
            observations, considered_relationships
        )
        covered = (*covered, *agreed)
        divergence_ids = {item.id for item in divergences}
        # A contradiction replaces the generic candidate for the same relationship.
        candidates = [
            item for item in candidates if not set(item.relationship_ids) & superseded
        ]
        candidates.extend(divergences)
        candidates.extend(
            _invariant_candidate(item, observations, considered_relationships)
            for item in invariant_evaluation.candidates
            # A generic restatement adds nothing once a contradiction covers the
            # pair it would compare (it may cite extra records it never contrasts).
            if not (
                item.family in _RESTATEMENTS
                and any(len(set(item.observation_ids) & ids) >= 2 for ids in covered)
            )
        )
        lex = None
        read: list[symptoms.Facts] = []
        if self.contextual and self.catalog:
            known_symptoms = self.catalog.retrieval.catalog.symptoms
            if known_symptoms:
                lex = symptoms.lexicon(known_symptoms)
                read = symptoms.groups(
                    lex,
                    (
                        item
                        for item in current
                        if not query.target_id
                        or item.observation.target in {None, query.target_id}
                    ),
                )
                candidates.extend(_symptom_candidates(self.catalog, query, read, lex))
                domain_matches = (
                    *domain_matches,
                    *_signed_domains(
                        self.catalog.retrieval.catalog.domains,
                        domain_matches,
                        read,
                        lex,
                    ),
                )
        candidates.extend(
            _domain_candidates(
                domain_matches,
                current,
                query.target_id or None,
                considered_relationships,
                covered,
                veto_terms(query.context.excluded_operations),
                frozenset(
                    value.casefold().strip() for value in query.allowed_operations
                )
                if query.allowed_operations is not None
                else None,
                agreement,
                symptoms.domain_text if lex else observation_text,
            )
        )
        candidates.extend(
            _relation_candidates(
                domain_matches,
                current,
                query.target_id or None,
                live_relationships,
                veto_terms(query.context.excluded_operations),
                frozenset(
                    value.casefold().strip() for value in query.allowed_operations
                )
                if query.allowed_operations is not None
                else None,
            )
        )
        if lex:
            rules = {
                rule.id: rule
                for match in domain_matches
                for capability in match.domain.capabilities
                for rule in capability.rules
            }
            candidates = [
                item for item in candidates if _has_reason(item, read, lex, rules)
            ]
            if any(item.source == "catalog" for item in candidates):
                # A check any application would get adds nothing to a specific one.
                candidates = [
                    item
                    for item in candidates
                    if not (
                        item.pattern_ids and item.pattern_ids[0].startswith("UNIV-")
                    )
                ]
        scope_omitted = []
        observation_candidates = []
        for candidate in candidates:
            candidate, omission = _vet_candidate(
                candidate,
                observations,
                considered_relationships,
                query,
                divergence_ids,
            )
            if omission:
                _trace("omitted", candidate=candidate.id, reason=omission)
                scope_omitted.append((candidate.id, omission))
            else:
                observation_candidates.append(candidate)
        candidates = _one_per_fact(observation_candidates)
        same_fact = len(observation_candidates) - len(candidates)
        catalog_result = None
        diagnostics = {"authorization_exclusions"} if scope_omitted else set()
        if self.catalog:
            taxonomy = self.catalog.retrieval.catalog.taxonomy

            def known(values: tuple[str, ...], dimension: str) -> tuple[str, ...]:
                aliases = ALIASES.get(dimension, {})
                accepted = getattr(taxonomy, dimension)
                return tuple(
                    canonical
                    for value in values
                    if (canonical := aliases.get(slug(value), slug(value))) in accepted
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
            if catalog_query.context.components and catalog_query.context.operations:
                matches = self.catalog.retrieve_context(catalog_query)
                readings = observed_text(current, catalog_query.target_id or None)
                strong: dict[str, float] = {}
                if readings:
                    # Retrieval with the readings themselves, so a reading that
                    # describes a mechanism can lift the pattern that names it.
                    read_context = catalog_query.context.model_copy(
                        update={
                            # Portuguese readings also carry their English
                            # catalog concepts, so lexical retrieval sees them.
                            "text": " ".join(
                                filter(
                                    None,
                                    (
                                        catalog_query.context.text,
                                        readings,
                                        reading_terms.expand(readings),
                                    ),
                                )
                            )[:1500],
                            "limit": 50,
                            "detail": "detailed",
                            "diversify": False,
                        }
                    )
                    read_facets, _, _ = normalize(read_context, taxonomy)
                    strong = strong_matches(
                        self.catalog.retrieval.search_patterns(read_context),
                        readings,
                        self.catalog.retrieval.get_pattern,
                        (
                            *read_facets.get("components", ()),
                            *read_facets.get("operations", ()),
                        ),
                        self._stem_rarity() if lex else None,
                    )
                direct, direct_diagnostics = _catalog_direct_candidates(
                    self.catalog, catalog_query, matches, current, strong
                )
                if lex:
                    # Shared words are the second choice: only when no symptom was
                    # recognized, and only for facts still open. The right screen
                    # alone (a "direct" pattern) is no reason to suggest.
                    recognized = any(item.source == "catalog" for item in candidates)
                    settled = bool(read) and all(item.closed(lex) for item in read)
                    direct = [
                        item
                        for item in direct
                        if not (recognized or settled) and item.fact_key
                    ]
                candidates.extend(direct)
                diagnostics.update(direct_diagnostics)
            else:
                matches = None
                diagnostics.add("missing_application_context")
            catalog_result = self.catalog.generate_hypotheses(
                catalog_query, matches=matches
            )
            if not catalog_result.metadata.accepted:
                diagnostics.add("no_eligible_combination_rules")
            if catalog_result.diagnostics:
                diagnostics.add("taxonomy_normalization")
            if any(item.status == "out_of_scope" for item in catalog_result.rejections):
                diagnostics.add("authorization_exclusions")
            if any(item.status == "incompatible" for item in catalog_result.rejections):
                diagnostics.add("incompatible_capabilities")
        if catalog_result and self.catalog:
            for hypothesis in () if lex else catalog_result.results:
                if hypothesis.applicability in {"out_of_scope", "incompatible"}:
                    diagnostics.add(
                        "authorization_exclusions"
                        if hypothesis.applicability == "out_of_scope"
                        else "incompatible_capabilities"
                    )
                if hypothesis.applicability == "insufficient_context" and observations:
                    diagnostics.add("missing_application_context")
                    continue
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
                        pattern_ids=hypothesis.sources.patterns,
                        rule_id=hypothesis.sources.rule_id,
                        required_capabilities=tuple(
                            dict.fromkeys(
                                capability
                                for pattern_id in hypothesis.sources.patterns
                                for capability in self.catalog.retrieval.get_pattern(
                                    pattern_id
                                ).applicability.required_capabilities
                            )
                        ),
                        operation_scope=hypothesis.dimensions.operations,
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
        if any(item.id in exclude_candidate_ids for item in candidates):
            diagnostics.add("previously_investigated")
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
        # Prefer the grounded direct procedure over an equivalent authored composition.
        direct_mechanisms = {
            (item.target_id, item.failure_mechanism.casefold())
            for item in candidates
            if item.pattern_ids and item.rule_id is None
        }
        candidates = [
            item
            for item in candidates
            if not (
                item.rule_id
                and (item.target_id, item.failure_mechanism.casefold())
                in direct_mechanisms
            )
        ]
        unique: dict[
            tuple[str | None, str, str, tuple[str, ...], tuple[str, ...]],
            InvestigationCandidate,
        ] = {}
        duplicates = same_fact
        for candidate in candidates:
            key = (
                candidate.target_id,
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
                # Equal scores: keep the same duplicate in every session.
                if (candidate.score, candidate.objective, candidate.id) > (
                    prior.score,
                    prior.objective,
                    prior.id,
                ):
                    unique[key] = candidate
        ordered = sorted(
            unique.values(),
            key=lambda item: (
                -item.score,
                item.source,
                item.failure_mechanism.casefold(),
                item.objective,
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
            diagnostics=tuple(sorted(diagnostics)),
            candidates=selected,
            session_revision=session_revision,
            agreement=tuple(
                item.id
                for item in selected
                if item.id in agreement
                or (
                    item.source == "relationship"
                    and item.deduplication_context == "shared_data"
                )
            ),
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


def session_domains(
    planner: HypothesisPlanner, snapshot: ObservationSnapshot
) -> tuple[DomainMatch, ...]:
    """Declared and inferred domains for one session snapshot."""
    retrieval = getattr(getattr(planner, "catalog", None), "retrieval", None)
    domains = getattr(getattr(retrieval, "catalog", None), "domains", ())
    if not domains:
        return ()
    matches, _ = classify_snapshot(snapshot, domains)
    return matches


def classify_snapshot(
    snapshot: ObservationSnapshot, domains: tuple[Domain, ...]
) -> tuple[tuple[DomainMatch, ...], tuple[str, ...]]:
    # Absent, out-of-scope or discarded observations are neither evidence nor framing.
    usable = tuple(record for record in snapshot.observations if usable_record(record))
    notes = [
        " ".join(
            part
            for part in (record.observation.subject, record.observation.detail)
            if part
        )
        for record in usable
    ]
    # Framing is what the operator declared: charter, context and target labels.
    texts = [
        snapshot.charter,
        snapshot.context_summary or "",
        *(target.label for target in snapshot.scope.targets),
    ]
    declared = declared_in((snapshot.context_summary or "", *notes))
    result = classify_evidence(texts, declared, domains, usable, snapshot.relationships)
    return result.matches, result.unknown


class SessionObservationReader(Protocol):
    def observation_snapshot(self, session_id: str) -> ObservationSnapshot: ...


def generate_session_hypotheses(
    planner: HypothesisPlanner,
    session_service: SessionObservationReader,
    session_id: str,
    query: HypothesisQuery,
    *,
    snapshot: ObservationSnapshot | None = None,
    budget: int | None = None,
    exclude_candidate_ids: frozenset[str] = frozenset(),
) -> HypothesisPlan:
    """Convenience integration point that consumes one session's stored records."""
    if snapshot is None:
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
        if condition and (
            condition.casefold().strip() in excluded_conditions
            or (condition not in target.conditions and not target.discover_conditions)
        ):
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
    matches = session_domains(planner, snapshot)
    carried = tuple(
        dict.fromkeys(
            (
                *query.context.domains,
                *taxonomy_domains(
                    match.domain.id
                    for match in matches
                    if match.origin == "declared"
                    or (
                        match.origin == "inferred"
                        and match.confidence in {"strong", "moderate"}
                    )
                ),
            )
        )
    )
    if carried != query.context.domains:
        query = query.model_copy(
            update={"context": query.context.model_copy(update={"domains": carried})}
        )
    if carried != scoped_query.context.domains:
        scoped_query = scoped_query.model_copy(
            update={
                "context": scoped_query.context.model_copy(update={"domains": carried})
            }
        )
    plans: list[HypothesisPlan] = []
    evidence_by_target: list[CapabilityEvidence] = []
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
            item.model_copy(update={"target": target.id})
            for item in query.context.capability_evidence
            if item.target == target.id
            or (len(permitted_targets) == 1 and not item.target)
        ]
        for item in target_observations:
            observation = item.observation
            if observation.kind != "feature":
                continue
            capability = slug(observation.subject)
            if len(capability) > 100 or not re.fullmatch(
                r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*", capability
            ):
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
        grounded = tuple(
            item.observation
            for item in target_observations
            if item.observation.provenance in {"observed", "stated_requirement"}
            and item.observation.capability_status
            not in {"absent", "out_of_scope", "unknown", "inferred"}
        )
        observed_components = tuple(
            dict.fromkeys(
                item.component or item.subject
                for item in grounded
                if item.component or item.kind == "component"
            )
        )[:30]
        observed_operations = tuple(
            dict.fromkeys(
                item.operation or item.subject
                for item in grounded
                if item.operation or item.kind == "operation"
            )
        )[:30]
        observed_conditions = tuple(
            dict.fromkeys(
                item.condition or item.subject
                for item in grounded
                if item.condition or item.kind == "condition"
            )
        )[:30]
        unique_evidence = {(item.capability, item.status): item for item in evidence}
        bounded_evidence = tuple(
            sorted(
                unique_evidence.values(),
                key=lambda item: (
                    item.status not in {"absent", "out_of_scope"},
                    item.capability,
                    item.status,
                ),
            )
        )[:80]
        evidence_by_target.extend(bounded_evidence)
        scoped_target_query = scoped_query.model_copy(
            update={
                "target_id": target.id,
                "allowed_components": tuple(
                    sorted(
                        (
                            set(target.components)
                            | (
                                set(observed_components)
                                if target.discover_components
                                else set()
                            )
                        )
                        & (
                            set(query.allowed_components)
                            if query.allowed_components is not None
                            else set(target.components) | set(observed_components)
                        )
                    )
                ),
                "allowed_operations": tuple(
                    sorted(
                        set(target.operations).intersection(
                            target.operations
                            if query.allowed_operations is None
                            else query.allowed_operations
                        )
                        - excluded_operations
                    )
                ),
                "allowed_conditions": (
                    query.allowed_conditions
                    if target.discover_conditions
                    else tuple(
                        sorted(
                            set(target.conditions).intersection(
                                target.conditions
                                if query.allowed_conditions is None
                                else query.allowed_conditions
                            )
                        )
                    )
                ),
                "context": scoped_query.context.model_copy(
                    update={
                        "components": tuple(
                            dict.fromkeys(
                                (*query.context.components, *observed_components)
                            )
                        )[:40],
                        "operations": tuple(
                            dict.fromkeys(
                                (*query.context.operations, *observed_operations)
                            )
                        )[:40],
                        "conditions": tuple(
                            dict.fromkeys(
                                (*query.context.conditions, *observed_conditions)
                            )
                        )[:40],
                        "observations": tuple(
                            dict.fromkeys(
                                (
                                    *query.context.observations,
                                    *(
                                        item.detail or item.subject
                                        for item in grounded[-24:]
                                    ),
                                )
                            )
                        )[-30:],
                        "capability_evidence": bounded_evidence,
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
                domain_matches=matches,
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
            domain_matches=matches,
        )
    if len(plans) == 1:
        return plans[0]

    cap = min(
        max(budget if budget is not None else query.limit, 1),
        query.limit,
        query.max_generated,
        50,
    )
    relationship_plan = HypothesisPlanner().generate(
        scoped_query.model_copy(
            update={
                "context": scoped_query.context.model_copy(
                    update={"capability_evidence": tuple(evidence_by_target)}
                )
            }
        ),
        observations=tuple(scoped_observations),
        relationships=tuple(
            item
            for item in scoped_relationships
            if len(
                {
                    record.observation.target
                    for record in scoped_observations
                    if record.id in item.observation_ids
                }
            )
            > 1
        ),
        authorization=authorization,
        session_revision=snapshot.session_revision,
        budget=budget,
        exclude_candidate_ids=exclude_candidate_ids,
    )
    by_id = {item.id: item for plan in plans for item in plan.candidates}
    # Per-target plans cannot see a relation whose two ends are on different targets
    # (a mailbox list and a user list): offered here, from the current readings.
    current_all = assess(tuple(scoped_observations)).current(tuple(scoped_observations))
    # The merged observations were already authorized per target (discovery included), so
    # only the caller's own component restriction applies here, not the seed lists.
    vet_query = scoped_query.model_copy(
        update={
            "allowed_components": query.allowed_components,
            "context": scoped_query.context.model_copy(
                update={"capability_evidence": tuple(evidence_by_target)}
            ),
        }
    )
    current_ids = {item.id for item in current_all}
    for candidate in _relation_candidates(
        matches,
        current_all,
        None,
        tuple(r for r in scoped_relationships if set(r.observation_ids) <= current_ids),
        veto_terms(scoped_query.context.excluded_operations),
        frozenset(value.casefold().strip() for value in scoped_query.allowed_operations)
        if scoped_query.allowed_operations is not None
        else None,
        across_targets=True,
    ):
        if (
            len(
                {
                    r.observation.target
                    for r in current_all
                    if r.id in candidate.observation_ids
                }
            )
            > 1
            # Not again when a per-target plan already offers this check on the same readings.
            and not any(
                other.deduplication_context == candidate.deduplication_context
                and set(other.observation_ids) & set(candidate.observation_ids)
                for other in by_id.values()
            )
        ):
            vetted, omission = _vet_candidate(
                candidate,
                current_all,
                tuple(
                    r
                    for r in scoped_relationships
                    if set(r.observation_ids) <= current_ids
                ),
                vet_query,
            )
            if omission is None:
                by_id.setdefault(candidate.id, vetted)
    for candidate in relationship_plan.candidates:
        if candidate.target_id is None and candidate.relationship_ids:
            by_id.setdefault(candidate.id, candidate)
    if exclude_candidate_ids:
        by_id = {k: v for k, v in by_id.items() if k not in exclude_candidate_ids}
    # Per-target plans cannot see each other: collapse what verifies one fact.
    by_id = {item.id: item for item in _one_per_fact(list(by_id.values()))}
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
        diagnostics=tuple(
            sorted({code for plan in plans for code in plan.diagnostics})
        ),
        candidates=candidates,
        session_revision=snapshot.session_revision,
        agreement=tuple(
            dict.fromkeys(
                (
                    *(item for plan in plans for item in plan.agreement),
                    *(
                        item.id
                        for item in candidates
                        if item.source == "relationship"
                        and item.deduplication_context == "shared_data"
                    ),
                )
            )
        ),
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
