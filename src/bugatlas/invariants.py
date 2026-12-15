"""Deterministic, provenance-aware invariant candidates from session observations."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict

from .sessions.observations import Observation, Relationship

Applicability = Literal["ready", "conditional", "context_discovery", "inapplicable"]
OracleStrength = Literal["stated_requirement", "observed_relationship", "exploratory"]


class InvariantDefinition(BaseModel):
    """A reusable invariant family and the evidence needed to consider it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    label: str
    relationship_kinds: tuple[str, ...]
    required_kinds: tuple[str, ...]
    oracle: str
    failure_mechanism: str
    operation: str


class InvariantCandidate(BaseModel):
    """An investigation idea, never a claim that a defect exists."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    family: str
    applicability: Applicability
    objective: str
    observation_ids: tuple[str, ...]
    relationship_ids: tuple[str, ...]
    required_observations: tuple[str, ...]
    prerequisites: tuple[str, ...]
    failure_mechanism: str
    procedure: tuple[str, ...]
    expected_relationship: str
    oracle: str
    oracle_strength: OracleStrength
    uncertainty: str
    effort: Literal["low", "medium", "high"]


@dataclass(frozen=True)
class InvariantEvaluation:
    candidates: tuple[InvariantCandidate, ...]
    inapplicable: tuple[tuple[str, str], ...]
    unsupported: tuple[tuple[str, str], ...]


def _id(
    family: str, observations: tuple[str, ...], relationships: tuple[str, ...]
) -> str:
    payload = json.dumps(
        [family, sorted(observations), sorted(relationships)],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode()
    return "INVH-" + hashlib.sha256(payload).hexdigest()[:24]


_DEFINITIONS = (
    InvariantDefinition(
        id="view_consistency",
        label="Data consistency across views",
        relationship_kinds=("shared_data",),
        required_kinds=("entity", "attribute"),
        oracle="Read the same explicitly identified entity through each observed view and compare the same attribute after a documented save or refresh.",
        failure_mechanism="A write or refresh path updates one representation while another view remains stale.",
        operation="Compare equivalent reads across the cited views.",
    ),
    InvariantDefinition(
        id="derived_value",
        label="Derived value consistency",
        relationship_kinds=("derived_calculation",),
        required_kinds=("derived_value",),
        oracle="Recalculate from the observed source values and the stated formula; if no formula is stated, compare only two recorded calculation paths.",
        failure_mechanism="A derived value uses stale, incomplete, or differently rounded inputs.",
        operation="Change one supported input and compare the recomputed value.",
    ),
    InvariantDefinition(
        id="boundary",
        label="Boundary enforcement",
        relationship_kinds=("business_constraint",),
        required_kinds=("constraint",),
        oracle="Use only a structured boundary or stated constraint; the application response must be compared with that source.",
        failure_mechanism="A validation path accepts an explicitly disallowed value or rejects an explicitly allowed boundary.",
        operation="Exercise the cited constraint boundary and adjacent values when defined.",
    ),
    InvariantDefinition(
        id="persistence",
        label="Persistence",
        relationship_kinds=("cross_feature_persistence",),
        required_kinds=("entity", "operation"),
        oracle="Read the same entity and attribute after the cited save and reopen/reload operation.",
        failure_mechanism="A successful write is not durable or a later view reads a stale copy.",
        operation="Save, leave the view, reopen the same entity, and compare.",
    ),
    InvariantDefinition(
        id="reversibility",
        label="Reversibility",
        relationship_kinds=("operation_sequence",),
        required_kinds=("operation",),
        oracle="Compare the relevant state before and after an explicitly paired operation and its inverse; require a product rule for irreversible side effects.",
        failure_mechanism="An operation and its documented inverse do not restore the promised state.",
        operation="Apply the operation, apply its inverse, and compare scoped state.",
    ),
    InvariantDefinition(
        id="idempotency",
        label="Idempotency",
        relationship_kinds=("operation_sequence",),
        required_kinds=("operation",),
        oracle="Only test as an invariant when the cited requirement says the operation is idempotent or repeat-safe; otherwise label repetition as exploratory.",
        failure_mechanism="A repeat-safe operation applies duplicate state changes on retry.",
        operation="Repeat the same operation with the same input and compare state and response.",
    ),
    InvariantDefinition(
        id="equivalent_operations",
        label="Equivalent operation consistency",
        relationship_kinds=("shared_data", "operation_sequence", "equivalent_paths"),
        required_kinds=("operation",),
        oracle="Compare outcomes only for operations observed to express the same user intent on the same entity and condition.",
        failure_mechanism="Equivalent paths implement different validation or persistence behavior.",
        operation="Perform the equivalent operations on comparable synthetic state and compare results.",
    ),
    InvariantDefinition(
        id="operation_order",
        label="Operation ordering",
        relationship_kinds=("operation_sequence",),
        required_kinds=("operation",),
        oracle="Compare the observed sequences only where the requirements say order is equivalent or specify the intended transition.",
        failure_mechanism="Order-dependent state updates lose, overwrite, or misapply an earlier change.",
        operation="Run the cited sequence and a supported alternative sequence, then compare the defined final state.",
    ),
    InvariantDefinition(
        id="state_transition",
        label="State transitions",
        relationship_kinds=("state_dependent_operation",),
        required_kinds=("state", "transition", "operation"),
        oracle="Compare the attempted transition with an explicitly stated transition rule; observed transitions alone support exploratory comparison.",
        failure_mechanism="An operation is available or produces an outcome inconsistent with the current state rule.",
        operation="Exercise the cited operation from each observed source state.",
    ),
    InvariantDefinition(
        id="dependent_attribute",
        label="Dependent attribute updates",
        relationship_kinds=("dependent_attribute",),
        required_kinds=("attribute",),
        oracle="Use a stated dependency rule when available; otherwise compare only the recorded source and dependent attributes as an exploratory relation.",
        failure_mechanism="Changing a source attribute leaves a dependent attribute stale or inconsistent.",
        operation="Change the cited source attribute and inspect the dependent attribute.",
    ),
    InvariantDefinition(
        id="parent_child",
        label="Parent-child consistency",
        relationship_kinds=("parent_child",),
        required_kinds=("entity",),
        oracle="Compare the child's observed parent reference with the explicitly identified parent record and stated lifecycle rule.",
        failure_mechanism="A child refers to a missing, wrong, or stale parent after an allowed parent operation.",
        operation="Inspect the cited child and parent before and after an allowed parent update.",
    ),
    InvariantDefinition(
        id="workflow_transfer",
        label="Workflow data transfer",
        relationship_kinds=("workflow_transfer",),
        required_kinds=("attribute", "operation"),
        oracle="Compare the transferred fields with the observed source values and any stated mapping or transformation.",
        failure_mechanism="A workflow handoff drops, duplicates, or transforms a transferred value unexpectedly.",
        operation="Move a synthetic item through the cited handoff and compare mapped fields.",
    ),
    InvariantDefinition(
        id="recovery",
        label="Recovery after interruption",
        relationship_kinds=("operation_sequence",),
        required_kinds=("operation",),
        oracle="A recovery expectation requires an observed recovery rule or explicit authorization for a controlled interruption; do not infer rollback semantics.",
        failure_mechanism="A retry or resume leaves a partial or duplicated state after an interruption.",
        operation="Interrupt only at a documented safe point, resume, and reconcile the resulting state.",
    ),
)


def invariant_definitions() -> tuple[InvariantDefinition, ...]:
    return _DEFINITIONS


def _normalized(value: str | None) -> str:
    return re.sub(r"\s+", " ", (value or "").strip().casefold())


def _affirmative_idempotency_requirement(records: tuple[Observation, ...]) -> bool:
    affirmative = re.compile(
        r"\b(?:is|are|must be|shall be|should be|required to be)\s+(?:idempotent|repeat[- ]safe)\b"
    )
    return any(
        item.observation.provenance == "stated_requirement"
        and affirmative.search(_normalized(item.observation.detail)) is not None
        for item in records
    )


def _status(
    definition: InvariantDefinition,
    records: tuple[Observation, ...],
    relationship: Relationship,
) -> tuple[Applicability, tuple[str, ...], OracleStrength, str]:
    notes: list[str] = []
    cited = tuple(item for item in records if item.id in relationship.observation_ids)
    kinds = {item.observation.kind for item in cited}
    missing = sorted(set(definition.required_kinds) - kinds)
    if missing:
        notes.append("Need an observation of: " + ", ".join(missing) + ".")
    origins = {item.observation.provenance for item in cited}
    stated = "stated_requirement" in origins
    if relationship.provenance in {"unknown", "excluded"} or "excluded" in origins:
        return (
            "inapplicable",
            ("The cited relationship or evidence is explicitly excluded.",),
            "exploratory",
            "",
        )
    if not cited:
        return (
            "context_discovery",
            ("The relationship has no available cited observations.",),
            "exploratory",
            "",
        )
    if relationship.provenance == "hypothesis" or "hypothesis" in origins:
        notes.append(
            "Confirm the hypothesized relationship before treating it as applicable."
        )
    if relationship.provenance == "inferred" or "inferred" in origins:
        notes.append(
            "Verify the inferred relationship in the application or its documentation."
        )
    if "unknown" in origins:
        notes.append(
            "Resolve unknown evidence before treating this relationship as applicable."
        )
    if missing:
        status: Applicability = "context_discovery"
    elif notes:
        status = "conditional"
    else:
        status = "ready"
    strength: OracleStrength = (
        "stated_requirement"
        if stated
        else (
            "observed_relationship"
            if relationship.provenance == "observed"
            else "exploratory"
        )
    )
    uncertain = (
        " ".join(notes)
        if notes
        else (
            "No explicit product requirement was cited; this is an exploratory comparison."
            if not stated
            else "The oracle is grounded in a cited stated requirement."
        )
    )
    return status, tuple(notes), strength, uncertain


def evaluate_invariants(
    observations: tuple[Observation, ...], relationships: tuple[Relationship, ...]
) -> InvariantEvaluation:
    """Derive stable invariant candidates only from explicit relationship records."""
    by_id = {item.id: item for item in observations}
    candidates: list[InvariantCandidate] = []
    inapplicable: list[tuple[str, str]] = []
    supported: set[str] = set()
    for definition in _DEFINITIONS:
        for relationship in relationships:
            if relationship.kind not in definition.relationship_kinds:
                continue
            cited = tuple(
                by_id[item] for item in relationship.observation_ids if item in by_id
            )
            status, prereqs, oracle_strength, uncertainty = _status(
                definition, cited, relationship
            )
            if status == "inapplicable":
                inapplicable.append((definition.id, prereqs[0]))
                continue
            supported.add(definition.id)
            # Repeated create is not generically idempotent. Require an explicit statement.
            if (
                definition.id == "idempotency"
                and not _affirmative_idempotency_requirement(cited)
            ):
                status = "conditional"
                prereqs = (
                    *prereqs,
                    "Confirm that this operation is specified as idempotent or repeat-safe; create operations are not assumed idempotent.",
                )
                uncertainty = "Repetition is exploratory until an idempotency requirement is observed."
                oracle_strength = "exploratory"
            # Interruption is only suggested when scope explicitly records safe authorization.
            if definition.id == "recovery" and not any(
                "controlled_interruption" in _normalized(item.observation.detail)
                and item.observation.provenance == "stated_requirement"
                for item in cited
            ):
                status = "conditional"
                prereqs = (
                    *prereqs,
                    "Confirm an authorized, controlled interruption point and recovery expectation.",
                )
            cited_ids = tuple(sorted(item.id for item in cited))
            rel_ids = (relationship.id,)
            observations_text = [item.observation.subject for item in cited]
            objective = f"Check {definition.label.casefold()} for {', '.join(observations_text[:3])}."
            procedure = (
                definition.operation,
                "Record the before state, action, after state, and sanitized evidence references.",
                "Report an unexpected difference as a finding only when the stated oracle supports it.",
            )
            candidates.append(
                InvariantCandidate(
                    id=_id(definition.id, cited_ids, rel_ids),
                    family=definition.id,
                    applicability=status,
                    objective=objective,
                    observation_ids=cited_ids,
                    relationship_ids=rel_ids,
                    required_observations=definition.required_kinds,
                    prerequisites=prereqs,
                    failure_mechanism=definition.failure_mechanism,
                    procedure=procedure,
                    expected_relationship=relationship.description or definition.oracle,
                    oracle=definition.oracle,
                    oracle_strength=oracle_strength,
                    uncertainty=uncertainty,
                    effort="medium" if len(cited) > 1 else "low",
                )
            )
    unsupported = tuple(
        (
            item.id,
            "No cited relationship kind supports this invariant with current context.",
        )
        for item in _DEFINITIONS
        if item.id not in supported
    )
    unique = {item.id: item for item in candidates}
    ordered = tuple(
        sorted(
            unique.values(),
            key=lambda item: (item.applicability != "ready", item.family, item.id),
        )
    )
    return InvariantEvaluation(ordered, tuple(sorted(set(inapplicable))), unsupported)
