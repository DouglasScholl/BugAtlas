"""Observation, relationship and input-variation contracts."""

from __future__ import annotations

import hashlib
import json
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    Field,
    StringConstraints,
    WithJsonSchema,
    model_validator,
)

from .models import (
    Charter,
    Label,
    Record,
    SessionScope,
    Text,
    Write,
    sanitized,
)

ObservationID = Annotated[str, StringConstraints(pattern=r"^OBS-[0-9a-f]{24}$")]
RelationshipID = Annotated[str, StringConstraints(pattern=r"^REL-[0-9a-f]{24}$")]
ObservationKey = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{0,39}$")]
ScalarText = Annotated[
    str,
    StringConstraints(max_length=500),
    AfterValidator(sanitized),
    Field(
        description="Optional descriptive scalar, up to 500 characters; URL, credential-like and control text is rejected.",
    ),
]
Scalar = ScalarText | int | float | bool | None
# Description of the link the service infers when one entity ID names records on
# several views (the agent supplied that identity; only the link is inferred).
ENTITY_LINK_DESCRIPTION = (
    "The same structured entity identifier was reported in multiple views."
)
RelationshipKind = Literal[
    "shared_data",
    "parent_child",
    "dependent_attribute",
    "derived_calculation",
    "state_dependent_operation",
    "cross_feature_persistence",
    "configuration_dependent",
    "workflow_transfer",
    "business_constraint",
    "operation_sequence",
    "equivalent_paths",
    "related",
]
# The legacy tool schema is frozen (byte-pinned); it keeps publishing the original
# ten kinds while validation also accepts the routine additions.
_LEGACY_KINDS = [
    "shared_data",
    "parent_child",
    "dependent_attribute",
    "derived_calculation",
    "state_dependent_operation",
    "cross_feature_persistence",
    "configuration_dependent",
    "workflow_transfer",
    "business_constraint",
    "operation_sequence",
]
DraftKind = Annotated[
    RelationshipKind, WithJsonSchema({"enum": _LEGACY_KINDS, "type": "string"})
]
Provenance = Literal[
    "observed", "stated_requirement", "inferred", "hypothesis", "unknown", "excluded"
]


class Boundary(Record):
    kind: Literal[
        "minimum", "maximum", "below", "above", "empty", "null", "zero", "custom"
    ]
    value: Scalar = None
    note: Label | None = None


class EquivalenceClass(Record):
    label: Label
    values: tuple[Scalar, ...] = Field(default=(), max_length=12)
    rationale: Text | None = None


class InputDimension(Record):
    name: Label
    supported_values: tuple[Scalar, ...] = Field(default=(), max_length=20)
    boundaries: tuple[Boundary, ...] = Field(default=(), max_length=12)
    equivalence_classes: tuple[EquivalenceClass, ...] = Field(default=(), max_length=12)
    operation_sequences: tuple[tuple[Label, ...], ...] = Field(
        default=(), max_length=12
    )


class ObservationDraft(Record):
    key: ObservationKey | None = Field(
        default=None,
        description="Optional batch-local key for linking supplied relationships.",
    )
    kind: Literal[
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
    ] = "note"
    capability_status: (
        Literal[
            "observed", "documented", "inferred", "absent", "unknown", "out_of_scope"
        ]
        | None
    ) = Field(
        default=None,
        description="Optional applicability evidence for a feature observation; this does not grant execution authorization.",
    )
    subject: Label
    detail: Text | None = None
    target: Label | None = None
    component: Label | None = None
    condition: Label | None = None
    entity_id: Label | None = None
    parent_entity_id: Label | None = None
    attribute: Label | None = None
    operation: Label | None = None
    state: Label | None = None
    basis: Label | None = Field(
        default=None,
        description="Filters, period, page, currency or load state in force for this reading.",
    )
    value: Scalar = None
    provenance: Provenance = "observed"
    confidence: Literal["low", "medium", "high"] | None = None
    evidence: tuple[Label, ...] = Field(default=(), max_length=8)
    dimensions: tuple[InputDimension, ...] = Field(default=(), max_length=8)

    @model_validator(mode="after")
    def inferred_confidence(self) -> ObservationDraft:
        if self.provenance == "inferred" and self.confidence is None:
            raise ValueError("Inferred observations require a confidence level.")
        if self.capability_status is not None and self.kind != "feature":
            raise ValueError("Capability status is only valid on feature observations.")
        if self.capability_status == "inferred" and self.confidence is None:
            raise ValueError("Inferred capability status requires a confidence level.")
        return self


class RelationshipDraft(Record):
    kind: DraftKind
    observation_keys: tuple[ObservationKey, ...] = Field(default=(), max_length=12)
    observation_ids: tuple[ObservationID, ...] = Field(default=(), max_length=12)
    description: Text | None = None
    provenance: Provenance = "inferred"
    confidence: Literal["low", "medium", "high"] | None = None

    @model_validator(mode="after")
    def grounded_or_inferred(self) -> RelationshipDraft:
        if (
            not self.observation_keys
            and not self.observation_ids
            and self.provenance != "inferred"
        ):
            raise ValueError(
                "A relationship must cite observations or be marked inferred."
            )
        if self.provenance == "inferred" and self.confidence is None:
            raise ValueError("Inferred relationships require a confidence level.")
        return self


class ObservationBatch(Write):
    observations: tuple[ObservationDraft, ...] = Field(min_length=1, max_length=30)
    relationships: tuple[RelationshipDraft, ...] = Field(default=(), max_length=50)


class Observation(Record):
    id: ObservationID
    session_revision: int = Field(ge=1, le=500)
    created_revision: int = Field(ge=1, le=500)
    updated_revision: int = Field(ge=1, le=500)
    observation: ObservationDraft
    fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


class Relationship(Record):
    id: RelationshipID
    session_revision: int = Field(ge=1, le=500)
    created_revision: int = Field(ge=1, le=500)
    updated_revision: int = Field(ge=1, le=500)
    kind: RelationshipKind
    observation_ids: tuple[ObservationID, ...] = Field(default=(), max_length=12)
    description: Text | None = None
    provenance: Provenance
    confidence: Literal["low", "medium", "high"] | None = None
    fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")


class ObservationSnapshot(Record):
    """Revision-consistent session records and fixed authorization context."""

    session_revision: int = Field(ge=1, le=500)
    charter: Charter
    context_summary: Text | None = None
    scope: SessionScope
    observations: tuple[Observation, ...] = Field(max_length=1200)
    relationships: tuple[Relationship, ...] = Field(max_length=1200)


def stable_id(prefix: str, value: object) -> str:
    payload = json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )
    return f"{prefix}-{hashlib.sha256(payload.encode()).hexdigest()[:24]}"


def observation_fingerprint(observation: ObservationDraft) -> str:
    data = observation.model_dump(mode="json", exclude={"key", "evidence"})
    if data.get("basis") is None:
        # Absent basis keeps the fingerprint (and therefore the observation ID)
        # that records saved before the field existed already carry.
        data.pop("basis", None)
    return hashlib.sha256(
        json.dumps(
            data, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
    ).hexdigest()


def relationship_fingerprint(
    relationship: RelationshipDraft, ids: tuple[str, ...]
) -> str:
    data = {
        "kind": relationship.kind,
        "observation_ids": sorted(ids),
        "description": relationship.description,
        "provenance": relationship.provenance,
        "confidence": relationship.confidence,
    }
    return hashlib.sha256(
        json.dumps(
            data, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
    ).hexdigest()
