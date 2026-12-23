"""Typed session requests, records and portable reports."""

import hashlib
import json
import re
import unicodedata
from collections.abc import Iterable
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    SerializationInfo,
    SerializerFunctionWrapHandler,
    StringConstraints,
    WithJsonSchema,
    model_serializer,
    model_validator,
)
from pydantic.json_schema import SkipJsonSchema

from ..hypothesis_models import HypothesisID, Origin
from ..knowledge.models import Cost, Fact, RiskLevel
from ..telemetry import TelemetrySummary

SECRET_SHAPE = re.compile(
    r"://|\b(?:authorization|cookie|set-cookie|password|secret|api[-_ ]?key|access[-_ ]?token)\s*[:=]"
    r"|\bbearer\s+[\w.\-]{12,}|-----BEGIN .*PRIVATE KEY-----",
    re.IGNORECASE,
)


# Checked only on incoming calls and files, never on stored text: a session saved
# before these shapes were known must stay readable, exportable and deletable.
INCOMING_CREDENTIAL = re.compile(
    r"\bgh[pousr]_[A-Za-z0-9]{20,}"
    r"|\bgithub_pat_[A-Za-z0-9_]{20,}"
    r"|\bsk-(?=[A-Za-z_-]*[0-9])[A-Za-z0-9_-]{16,}"
    r"|\beyJ[\w-]{8,}\.[\w-]{8,}\."
    r"|\bAKIA[0-9A-Z]{16}\b"
    r"|\b(?i:senha|chave[-_ ](?:de[-_ ]|da[-_ ])?api|token[-_ ]de[-_ ]acesso)\s*[:=]\s*\S"
)


def credential_paths(
    value: object, path: tuple[str | int, ...] = ()
) -> list[tuple[str | int, ...]]:
    """Where incoming data carries a credential. Never returns the text itself."""
    if isinstance(value, str):
        return [path] if INCOMING_CREDENTIAL.search(value) else []
    items: Iterable[tuple[str | int, object]] = (
        value.items()
        if isinstance(value, dict)
        else enumerate(value)
        if isinstance(value, list | tuple)
        else ()
    )
    return [
        found for key, item in items for found in credential_paths(item, (*path, key))
    ]


class SanitizedTextError(ValueError):
    """A known, safe category for a rejected sanitized text value."""

    def __init__(self, category: str) -> None:
        self.category = category
        super().__init__("Sanitized text violates a content restriction.")


def sanitized(value: str) -> str:
    if "\n" in value or "\r" in value:
        raise SanitizedTextError("multiline")
    if any(ord(char) < 32 for char in value):
        raise SanitizedTextError("control")
    if "://" in value:
        raise SanitizedTextError("url")
    if SECRET_SHAPE.search(value):
        raise SanitizedTextError("credential")
    return value


def canonical_evidence_handle(session_id: str, artifact_locator: str) -> str:
    """Return a deterministic opaque handle without reading or retaining a locator."""
    if not re.fullmatch(r"SES-[0-9a-f]{32}", session_id):
        raise ValueError("A valid session ID is required to scope an evidence handle.")
    if (
        not artifact_locator
        or len(artifact_locator) > 4096
        or any(ord(char) < 32 for char in artifact_locator)
    ):
        raise ValueError(
            "The artifact locator is empty or outside the accepted bounds."
        )
    digest = hashlib.sha256(f"{session_id}\0{artifact_locator}".encode()).hexdigest()
    return f"playwright_{digest}"


type Text = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=500),
    AfterValidator(sanitized),
    Field(
        description="1–500 characters. Single-line sanitized text; URLs, credential-like values and control characters are rejected. Do not send secrets or raw private data.",
    ),
]
type Charter = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=2000),
    AfterValidator(sanitized),
    Field(
        description="1–2000 characters. The operator's authorization statement, copied faithfully; single-line sanitized text.",
    ),
]
type Label = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
    AfterValidator(sanitized),
    Field(
        description="1–100 characters. Single-line sanitized label; URLs, credential-like values and control characters are rejected. Do not send secrets or raw private data.",
    ),
]
Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,63}$")]


def _descriptive_key(value: object) -> object:
    """Normalize a descriptive label such as 'Filtered list' to 'filtered_list'."""
    if not isinstance(value, str):
        return value
    folded = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", folded.casefold()).strip("_") or value


# Descriptive surface qualifiers keep one canonical key form; a human-readable
# label is normalized deterministically instead of being rejected.
DescriptiveKey = Annotated[
    Key,
    BeforeValidator(_descriptive_key),
    WithJsonSchema(
        {
            "type": "string",
            "minLength": 1,
            "maxLength": 64,
            "description": "Short descriptive label; normalized to a lower-case key (e.g. 'Filtered list' -> filtered_list).",
        }
    ),
]
EvidenceID = Annotated[
    str,
    StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$"),
    Field(
        description="Opaque 1–80 character handle matching ^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$. For Playwright artifacts, derive a session-scoped handle with canonical_evidence_handle; never use a filesystem path as the reference."
    ),
]
RequestID = Annotated[
    str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$")
]
SessionID = Annotated[str, StringConstraints(pattern=r"^SES-[0-9a-f]{32}$")]
InvestigationID = Annotated[str, StringConstraints(pattern=r"^INV-[0-9a-f]{32}$")]
FindingID = Annotated[str, StringConstraints(pattern=r"^FND-[0-9a-f]{32}$")]
OpportunityID = Annotated[str, StringConstraints(pattern=r"^OPP-[0-9a-f]{20}$")]
KnowledgeID = Annotated[
    str, StringConstraints(pattern=r"^[A-Z][A-Z0-9]+-[0-9]{3}$", max_length=20)
]
Fingerprint = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Revision = Annotated[int, Field(strict=True, ge=1, le=501)]
PositiveCount = Annotated[int, Field(strict=True, ge=1, le=100_000)]
CounterValue = Annotated[int, Field(strict=True, ge=0, le=100_000)]
PageLimit = Annotated[int, Field(strict=True, ge=1, le=20)]
PageOffset = Annotated[int, Field(strict=True, ge=0, le=500)]
Notes = Annotated[tuple[Text, ...], Field(max_length=8)]
# Relation keys are distinct from traditional catalog IDs. Keep the latter
# strict, including single pattern_id fields, and preserve both endpoint types.
RelationID = Annotated[
    str, StringConstraints(pattern=r"^relation(:[a-z][a-z0-9_]*){4}$", max_length=512)
]
KnowledgeIDs = Annotated[tuple[KnowledgeID, ...], Field(max_length=12)]
SourceIDs = Annotated[tuple[KnowledgeID | RelationID, ...], Field(max_length=12)]
Keys = Annotated[tuple[Key, ...], Field(max_length=16)]
SessionStatus = Literal[
    "created", "active", "paused", "blocked", "completed", "cancelled"
]
InvestigationStatus = Literal[
    "planned", "in_progress", "blocked", "deferred", "finished"
]
Outcome = Literal[
    "passed",
    "confirmed_defect",
    "suspected_defect",
    "inconclusive",
    "not_applicable",
    "not_evaluated",
]
OpportunityStatus = Literal[
    "unexplored",
    "planned",
    "in_progress",
    "evaluated",
    "partially_evaluated",
    "blocked",
    "deferred",
    "not_applicable",
    "out_of_scope",
]
Confidence = Literal["low", "medium", "high"]
Classification = Literal[
    "confirmed_defect",
    "suspected_defect",
    "requirement_ambiguity",
    "usability_observation",
    "environment_failure",
    "inconclusive",
    "not_a_defect",
]
Detail = Literal["compact", "detailed", "handoff", "defects"]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


class Target(Record):
    id: Key
    label: Label
    components: Keys
    operations: Keys
    conditions: Keys = ()
    discover_components: bool = Field(
        default=False,
        description="Allow recording newly observed components on this target; this does not authorize their operations.",
    )
    discover_conditions: bool = Field(
        default=False,
        description=(
            "Allow planning newly observed functional conditions for this target, "
            "within its authorized components and operations. Explicit exclusions prevail."
        ),
    )
    # Exact component/operation pairs. Empty keeps the historical meaning: every
    # listed operation on every listed component. When present, only these pairs
    # are authorized and newly discovered components receive no operation.
    # Omitted from published schemas and from serialization when empty, so
    # historical documents and authorization digests are unchanged.
    allowed_pairs: SkipJsonSchema[
        Annotated[tuple[tuple[Key, Key], ...], Field(max_length=256)]
    ] = ()
    # Conditions that hold on some components only: exact component/condition
    # pairs, and the components where new conditions may be observed. When either
    # is present, ``conditions`` is their union for display and vetoes, and grants
    # nothing by itself. Hidden and omitted when empty, like ``allowed_pairs``.
    row_conditions: SkipJsonSchema[
        Annotated[tuple[tuple[Key, Key], ...], Field(max_length=256)]
    ] = ()
    row_condition_discovery: SkipJsonSchema[Keys] = ()

    @model_validator(mode="after")
    def rows_within_lists(self) -> Self:
        if not (self.row_conditions or self.row_condition_discovery):
            return self
        if self.discover_conditions:
            raise ValueError("Per-component conditions replace discover_conditions.")
        if len(set(self.row_conditions)) != len(self.row_conditions) or len(
            set(self.row_condition_discovery)
        ) != len(self.row_condition_discovery):
            raise ValueError("Per-component conditions must be distinct.")
        if {condition for _, condition in self.row_conditions} != set(self.conditions):
            raise ValueError("Conditions must be the union of the per-component ones.")
        if not {
            *(component for component, _ in self.row_conditions),
            *self.row_condition_discovery,
        } <= set(self.components):
            raise ValueError("Per-component conditions must use listed components.")
        return self

    @model_validator(mode="after")
    def pairs_within_lists(self) -> Self:
        if len(set(self.allowed_pairs)) != len(self.allowed_pairs):
            raise ValueError("Allowed component/operation pairs must be distinct.")
        if any(
            component not in self.components or operation not in self.operations
            for component, operation in self.allowed_pairs
        ):
            raise ValueError(
                "Each allowed pair must use a listed component and a listed operation."
            )
        return self

    @model_serializer(mode="wrap")
    def omit_empty_pairs(
        self, handler: SerializerFunctionWrapHandler, info: SerializationInfo
    ) -> dict[str, object]:
        data: dict[str, object] = handler(self)
        for name in ("allowed_pairs", "row_conditions", "row_condition_discovery"):
            if not getattr(self, name):
                data.pop(name, None)
        return data

    def permits_operation(self, component: str | None, operation: str) -> bool:
        """Check one operation on an optional component of this target."""
        if operation not in self.operations:
            return False
        if not self.allowed_pairs:
            return (
                component is None
                or component in self.components
                or self.discover_components
            )
        if component is None:
            return any(item == operation for _, item in self.allowed_pairs)
        return (component, operation) in self.allowed_pairs

    @property
    def conditions_by_component(self) -> bool:
        return bool(self.row_conditions or self.row_condition_discovery)

    @property
    def discovers_conditions(self) -> bool:
        """New conditions may be observed on at least one component."""
        return self.discover_conditions or bool(self.row_condition_discovery)

    def permits_condition(self, component: str | None, condition: str | None) -> bool:
        """Check one condition; without a component it must hold on all of them."""
        if condition is None:
            return True
        if not self.conditions_by_component:
            return condition in self.conditions or self.discover_conditions
        return all(
            (item, condition) in self.row_conditions
            or item in self.row_condition_discovery
            for item in (self.components if component is None else (component,))
        )

    def permits_component(self, component: str) -> bool:
        return component in self.components or self.discover_components


class Surface(Record):
    target: Key = Field(
        description="Canonical target ID from the session scope (start_exploration returns targets[].id). A lower-case form of the exact label is resolved when unambiguous."
    )
    component: Key = Field(
        description="Canonical component key authorized for the target, e.g. data_table."
    )
    operation: Key = Field(
        description="Canonical operation key authorized for the target, e.g. filter."
    )
    condition: Key | None = Field(
        default=None, description="Optional canonical condition key, e.g. empty_data."
    )
    workflow: DescriptiveKey | None = None
    state: DescriptiveKey | None = None
    relationship: DescriptiveKey | None = None
    hypothesis_id: HypothesisID | None = None
    knowledge_ids: KnowledgeIDs = ()
    disposition: Literal["unexplored", "blocked", "deferred", "not_applicable"] = (
        "unexplored"
    )
    rationale: Text | None = None

    @model_validator(mode="after")
    def disposition_rationale(self) -> Self:
        if self.disposition != "unexplored" and self.rationale is None:
            raise ValueError("A non-default disposition requires a rationale.")
        return self


Surfaces = Annotated[tuple[Surface, ...], Field(max_length=30)]


def surface_key(surface: Surface) -> tuple[str | None, ...]:
    return (
        surface.target,
        surface.component,
        surface.operation,
        surface.condition,
        surface.workflow,
        surface.state,
        surface.relationship,
        surface.hypothesis_id,
    )


class SessionScope(Record):
    environment: Label = Field(
        description="Human-readable authorized test environment; never a filesystem path."
    )
    targets: Annotated[tuple[Target, ...], Field(max_length=12)] = ()
    exclusions: Notes = ()
    excluded_targets: Keys = ()
    excluded_operations: Keys = ()
    excluded_conditions: Keys = ()
    seeds: Surfaces = ()
    narrative_resolution: (
        Literal["represented_by_structured_scope", "context_only"] | None
    ) = None

    def permits(self, surface: Surface) -> bool:
        if (
            surface.target in self.excluded_targets
            or surface.operation in self.excluded_operations
            or (
                surface.condition is not None
                and (
                    surface.condition in self.excluded_conditions
                    or _covered(surface.condition, self.excluded_conditions)
                )
            )
        ):
            return False
        return any(
            target.id == surface.target
            and target.permits_operation(surface.component, surface.operation)
            and target.permits_condition(surface.component, surface.condition)
            for target in self.targets
        )

    @model_validator(mode="after")
    def validate_scope(self) -> Self:
        if len({item.id for item in self.targets}) != len(self.targets):
            raise ValueError("Target identifiers must be distinct.")
        if len({surface_key(item) for item in self.seeds}) != len(self.seeds):
            raise ValueError("Seed opportunities must be distinct.")
        if any(not self.permits(item) for item in self.seeds):
            raise ValueError("Seed opportunities must be within scope.")
        return self


def _covered(term: str, vetoes: tuple[str, ...]) -> bool:
    """A veto covers a term that contains all of its words (narrowing only)."""
    words = set(term.split("_"))
    return any(veto and set(veto.split("_")) <= words for veto in vetoes)


def scope_authorization_conflicts(scope: SessionScope) -> tuple[str, ...]:
    """Return canonical allow/deny overlaps without changing legacy read behavior."""
    conflicts: list[str] = []
    if {item.id for item in scope.targets} & set(scope.excluded_targets):
        conflicts.append("target")
    allowed_operations = {
        operation for target in scope.targets for operation in target.operations
    }
    if allowed_operations & set(scope.excluded_operations):
        conflicts.append("operation")
    allowed_conditions = {
        condition for target in scope.targets for condition in target.conditions
    }
    if allowed_conditions & set(scope.excluded_conditions):
        conflicts.append("condition")
    return tuple(conflicts)


class SessionContext(Record):
    schema_version: Literal["1.0"] = "1.0"
    summary: Text = Field(
        description="Known context summary; unknown details may be omitted."
    )
    surfaces: Surfaces = ()
    facts: dict[Fact, Origin] = Field(
        default_factory=dict,
        description="Enumerated canonical taxonomy fact keys and origin values. Put descriptive notes in summary, questions, or observations; arbitrary keys are not accepted.",
    )
    questions: Notes = ()

    @model_validator(mode="after")
    def distinct_surfaces(self) -> Self:
        if len({surface_key(item) for item in self.surfaces}) != len(self.surfaces):
            raise ValueError("Context opportunity dimensions must be distinct.")
        return self


class SessionContextPatch(Record):
    """A progressive update; omitted fields preserve their prior values."""

    # Checkpoint metadata must not change the persisted request digest.
    schema_version: Literal["1.0"] = Field(default="1.0", exclude=True)

    summary: Text | None = Field(
        default=None, description="Replace the summary when supplied."
    )
    surfaces: Surfaces | None = Field(
        default=None,
        description="Add or update explicitly observed opportunity surfaces.",
    )
    facts: dict[Fact, Origin] | None = Field(
        default=None,
        description="Merge enumerated canonical taxonomy facts; use unknown for unknown origins. Omit to preserve existing facts. Put prose in summary, questions, or observations.",
    )
    questions: Notes | None = Field(
        default=None, description="Replace the unresolved questions when supplied."
    )

    @model_validator(mode="after")
    def has_changes(self) -> Self:
        if not self.model_fields_set - {"schema_version"}:
            raise ValueError("Supply at least one context field to update.")
        if any(getattr(self, name) is None for name in self.model_fields_set):
            raise ValueError(
                "Omit context fields that are unknown; null is not a valid update value."
            )
        return self


class Budget(Record):
    investigations: PositiveCount | None = None
    hypotheses: PositiveCount | None = None
    active_seconds: PositiveCount | None = None
    interactions: PositiveCount | None = None


class BudgetMeter(Record):
    limit: int | None
    used: int
    remaining: int | None
    source: Literal["system", "agent"]


class BudgetStatus(Record):
    investigations: BudgetMeter
    hypotheses: BudgetMeter
    active_seconds: BudgetMeter
    interactions: BudgetMeter
    exhausted: tuple[str, ...]


class AuthorizationManifest(Record):
    """Request-recorded scope content; its digest is not proof of human approval."""

    schema_version: Literal["1.0"] = "1.0"
    digest: Fingerprint
    provenance: Literal["request_recorded"] = "request_recorded"
    narrative_status: Literal["clear", "resolved_by_request"] = "clear"


class CreateSession(Record):
    objective: Text = Field(description="Session objective.")
    charter: Charter = Field(description="User-authorized scope and constraints.")
    scope: SessionScope = Field(
        description="Fixed authorization boundary for this session."
    )
    context: SessionContext = Field(
        description="Initial known context; unknown facts are allowed."
    )
    constraints: Notes = ()
    budget: Budget = Field(default_factory=Budget)


class Write(Record):
    expected_revision: Revision = Field(
        description="Current session revision from the latest read or receipt."
    )
    request_id: RequestID = Field(
        description="Stable ID for an exact retry; use a new ID for a new write."
    )


class ContextChange(Write):
    context: SessionContextPatch = Field(
        description="Progressive context patch; omitted fields are preserved."
    )
    replace_context: bool = Field(
        default=False,
        description="Set true only to intentionally replace the entire context.",
    )

    @model_validator(mode="before")
    @classmethod
    def accept_legacy_context(cls, value: object) -> object:
        # Python callers that pass the original full model retain replacement semantics.
        if isinstance(value, dict) and isinstance(value.get("context"), SessionContext):
            converted = value.copy()
            converted["context"] = value["context"].model_dump(
                mode="python", exclude_unset=True, exclude={"schema_version"}
            )
            converted["replace_context"] = True
            return converted
        return value

    @model_validator(mode="after")
    def validate_replacement(self) -> Self:
        if self.replace_context and self.context.summary is None:
            raise ValueError("A replacement context must include its summary.")
        return self


class StatusChange(Write):
    status: SessionStatus
    rationale: Text


ScopeReason = Literal[
    "target_not_authorized",
    "component_not_authorized",
    "operation_not_authorized",
    "condition_not_authorized",
    "explicit_exclusion",
    "discovery_policy_disabled",
    "ambiguous_authorization",
]


class SurfaceScopeNote(Record):
    """Immediate classification of a context surface outside the saved scope."""

    target: Key
    component: Key
    operation: Key
    condition: Key | None = None
    status: Literal["out_of_scope"] = "out_of_scope"
    reason: ScopeReason


class Receipt(Record):
    investigation_ids: tuple[InvestigationID, ...] = ()
    session_id: SessionID
    revision: Revision
    entity_id: str | None = None
    recorded: int | None = Field(default=None, ge=1, le=20)
    finding_ids: tuple[FindingID, ...] = ()
    scope_diagnostics: Annotated[tuple[SurfaceScopeNote, ...], Field(max_length=30)] = (
        Field(
            default=(),
            description="Context surfaces saved by this write that are out of scope and therefore never eligible for investigation. Use targets[].id and authorized components and operations instead.",
        )
    )


PLANNING_CHARTER = "BugAtlas routine-3 structured planning scope."


class Header(Record):
    # Legacy documents must serialize exactly as before. Pre-S3 readers
    # reject a v3 export because Record forbids unrecognized fields.
    planning_contract: Literal["routine-3"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    id: SessionID
    objective: Text
    charter: Charter
    scope: SessionScope
    constraints: Notes
    budget: Budget
    catalog_fingerprint: Fingerprint
    status: SessionStatus
    revision: Revision
    context_revision: Revision
    created_at: AwareDatetime
    updated_at: AwareDatetime
    active_since: AwareDatetime | None = None
    elapsed_seconds: Annotated[float, Field(ge=0, allow_inf_nan=False)] = 0
    completion_rationale: Text | None = None
    authorization_manifest: AuthorizationManifest | None = None

    @model_validator(mode="after")
    def authorization_integrity(self) -> Self:
        if self.planning_contract and (
            self.charter != PLANNING_CHARTER or self.authorization_manifest is None
        ):
            raise ValueError(
                "Authorization manifest content missing or wrong planning charter."
            )
        if self.authorization_manifest is not None:
            expected = authorization_digest(
                self.charter, self.scope, self.planning_contract
            )
            if self.authorization_manifest.digest != expected:
                raise ValueError(
                    "Authorization manifest content does not match its digest."
                )
        return self


def authorization_document(
    charter: str, scope: SessionScope, planning_contract: str | None
) -> dict[str, object]:
    document: dict[str, object] = {
        "charter": charter,
        "scope": scope.model_dump(mode="json"),
    }
    if planning_contract is not None:
        document["planning_contract"] = planning_contract
    return document


def authorization_digest(
    charter: str, scope: SessionScope, planning_contract: str | None = None
) -> str:
    """Identify represented scope content, without asserting who approved it."""
    document = authorization_document(charter, scope, planning_contract)
    # `discover_conditions=false` is the legacy behavior. Omitting its no-op value
    # keeps historical v1.0 authorization digests stable; an enabled policy is
    # included and therefore changes the digest.
    scope_document = document["scope"]
    assert isinstance(scope_document, dict)
    for target in scope_document["targets"]:
        if not target.get("discover_conditions", False):
            target.pop("discover_conditions", None)
    canonical = json.dumps(
        document,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class ContextVersion(Record):
    revision: Revision
    session_revision: Revision
    context: SessionContext
    created_at: AwareDatetime


class Evidence(Record):
    reference: EvidenceID
    observation: Text


EvidenceNotes = Annotated[tuple[Evidence, ...], Field(max_length=8)]


class SpontaneousDiscovery(Record):
    """Agent-reported discovery preserved as provenance, never as a result."""

    observation_ids: Annotated[tuple[Text, ...], Field(min_length=1, max_length=12)]
    observed_inconsistency: Text
    expected_behavior: Text
    expected_source: Text
    actual_behavior: Text
    evidence: Annotated[tuple[EvidenceID, ...], Field(max_length=8)] = Field(
        default=(),
        description="Optional. Omit to reuse the evidence handles already attached to the cited executed observations; otherwise use only those handles.",
    )
    confidence: Literal["low", "medium", "high"]
    uncertainty: Text
    reproduction: Text

    @model_validator(mode="after")
    def unique_references(self) -> Self:
        if len(set(self.observation_ids)) != len(self.observation_ids):
            raise ValueError("Spontaneous discovery observation IDs must be distinct.")
        if len(set(self.evidence)) != len(self.evidence):
            raise ValueError("Spontaneous discovery evidence handles must be distinct.")
        return self


class HypothesisSource(Record):
    kind: Literal["manual", "pattern", "generated"] = "manual"
    hypothesis_id: HypothesisID | None = None
    pattern_id: KnowledgeID | None = None
    knowledge_ids: SourceIDs = ()
    catalog_fingerprint: Fingerprint | None = None
    # What the investigation verifies (see investigation_memory.fact_key). Absent on
    # records saved before it existed; those keep matching by candidate ID only.
    fact_key: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")] | None = None

    @model_validator(mode="after")
    def source_identity(self) -> Self:
        if (self.kind == "generated") != (self.hypothesis_id is not None) or (
            self.kind == "pattern"
        ) != (self.pattern_id is not None):
            raise ValueError(
                "Supply the matching source ID for a pattern or generated hypothesis."
            )
        if self.kind != "manual" and self.catalog_fingerprint is None:
            raise ValueError(
                "Catalog-backed hypotheses require the source fingerprint."
            )
        return self


class PlannedVariation(Record):
    """A bounded proposed variation retained for later outcome accounting."""

    id: Annotated[str, StringConstraints(pattern=r"^VAR-[0-9a-f]{20}$")]
    kind: Label
    dimensions: Annotated[tuple[Label, ...], Field(max_length=8)] = ()


class InvestigationSpec(Record):
    opportunity_id: OpportunityID
    hypothesis: Text
    source: HypothesisSource = Field(default_factory=HypothesisSource)
    oracle: Text | None = None
    oracle_source: Text | None = None
    preconditions: Notes = ()
    potential_impact: Text | None = None
    cost: Cost = "unknown"
    repeat_rationale: Text | None = None
    planned_variations: Annotated[
        tuple[PlannedVariation, ...], Field(max_length=64)
    ] = ()
    parent_candidate_id: (
        Annotated[str, StringConstraints(pattern=r"^HYP-[0-9a-f]{24}$")] | None
    ) = None
    planned_relationship_ids: Annotated[tuple[str, ...], Field(max_length=12)] = ()
    spontaneous_discovery: SpontaneousDiscovery | None = None


class RegisterInvestigation(Write):
    action: Literal["register"]
    investigation: InvestigationSpec


class ProgressInvestigation(Write):
    action: Literal["progress"]
    investigation_id: InvestigationID
    status: InvestigationStatus
    rationale: Text


class AssociateCandidate(Write):
    """Persist a planner candidate that reuses an existing investigation."""

    investigation_id: InvestigationID
    candidate_id: HypothesisID


class ReportInteractions(Write):
    action: Literal["account_interactions"]
    investigation_id: InvestigationID
    interactions: PositiveCount


ManageInvestigation = Annotated[
    RegisterInvestigation | ProgressInvestigation | ReportInteractions,
    Field(discriminator="action"),
]


class TestResult(Write):
    investigation_id: InvestigationID
    outcome: Outcome
    observations: Annotated[tuple[Text, ...], Field(min_length=1, max_length=8)]
    evidence: EvidenceNotes = ()
    confidence: Confidence | None = None
    interactions: CounterValue = 0
    executed_variations: Annotated[tuple[Text, ...], Field(max_length=12)] = ()
    agent_effort_seconds: CounterValue = 0


class Investigation(Record):
    id: InvestigationID
    context_revision: Revision
    spec: InvestigationSpec
    candidate_aliases: Annotated[tuple[HypothesisID, ...], Field(max_length=16)] = ()
    surface: Surface
    identity: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    status: InvestigationStatus = "planned"
    outcome: Outcome = "not_evaluated"
    outcome_revision: Revision | None = None
    observations: Notes = ()
    evidence: EvidenceNotes = ()
    confidence: Confidence | None = None
    interactions: Annotated[int, Field(strict=True, ge=0)] = 0
    executed_variations: Annotated[tuple[Text, ...], Field(max_length=12)] = ()
    agent_effort_seconds: CounterValue = 0
    partial_observations: Notes = ()
    partial_evidence: EvidenceNotes = ()
    partial_executed_variations: Annotated[tuple[Text, ...], Field(max_length=12)] = ()
    progress_rationale: Text | None = None
    # The earlier investigation this one continues, named by the agent. Omitted
    # from published schemas and from serialization when empty, so documents
    # written before it existed are unchanged.
    follows: SkipJsonSchema[InvestigationID | None] = None
    created_at: AwareDatetime
    updated_at: AwareDatetime

    @model_serializer(mode="wrap")
    def omit_empty_follows(
        self, handler: SerializerFunctionWrapHandler, info: SerializationInfo
    ) -> dict[str, object]:
        data: dict[str, object] = handler(self)
        if self.follows is None:
            data.pop("follows", None)
        return data

    @model_validator(mode="after")
    def distinct_candidate_aliases(self) -> Self:
        if len(set(self.candidate_aliases)) != len(self.candidate_aliases):
            raise ValueError("Investigation candidate aliases must be distinct.")
        if self.spec.source.hypothesis_id in self.candidate_aliases:
            raise ValueError("The primary source candidate is not an alias.")
        return self

    @property
    def candidate_ids(self) -> tuple[HypothesisID, ...]:
        """All planner IDs that resolve to this persisted investigation."""
        primary = self.spec.source.hypothesis_id
        return ((primary,) if primary is not None else ()) + self.candidate_aliases


class FindingReport(Record):
    title: Text
    classification: Classification
    environment: Text | None = None
    preconditions: Notes = ()
    test_data: Notes = ()
    steps: Notes = ()
    expected_behavior: Text | None = None
    oracle_source: Text | None = None
    actual_behavior: Text
    evidence: EvidenceNotes = ()
    reproducibility: Text | None = None
    potential_impact: Text | None = None
    severity: RiskLevel | None = None
    severity_rationale: Text | None = None
    confidence: Confidence
    confidence_rationale: Text
    knowledge_ids: KnowledgeIDs = ()
    limitations: Notes = ()
    business_questions: Notes = ()

    @model_validator(mode="after")
    def report_evidence(self) -> Self:
        if self.classification == "confirmed_defect" and not (
            self.expected_behavior
            and self.oracle_source
            and self.reproducibility
            and self.steps
            and self.evidence
        ):
            raise ValueError(
                "Confirmed findings require an oracle, reproduction steps and evidence references."
            )
        if self.severity and not self.severity_rationale:
            raise ValueError("A severity requires a rationale.")
        if len(set(self.knowledge_ids)) != len(self.knowledge_ids):
            raise ValueError("Finding knowledge IDs must be distinct.")
        if len({item.reference for item in self.evidence}) != len(self.evidence):
            raise ValueError("Finding evidence handles must be distinct.")
        return self


class InvestigationOutcome(Record):
    investigation_id: InvestigationID | None = None
    candidate_id: HypothesisID | None = None
    completed_discovery: SpontaneousDiscovery | None = Field(
        default=None,
        description="Register an independent investigation already performed. Cite saved observed evidence on one authorized surface and include executed_variations. Omit investigation_id and candidate_id.",
    )
    outcome: Literal[
        "passed", "suspected_defect", "confirmed_defect", "blocked", "inconclusive"
    ]
    observations: Annotated[tuple[Text, ...], Field(min_length=1, max_length=8)]
    evidence: EvidenceNotes = ()
    confidence: Confidence | None = None
    executed_variations: Annotated[tuple[Text, ...], Field(max_length=12)] = ()
    interactions: CounterValue = 0
    agent_effort_seconds: CounterValue = 0
    blocked_reason: Text | None = None
    finding: FindingReport | None = None

    @model_validator(mode="after")
    def blocked_reason_matches(self) -> Self:
        if (
            sum(
                value is not None
                for value in (
                    self.investigation_id,
                    self.candidate_id,
                    self.completed_discovery,
                )
            )
            != 1
        ):
            raise ValueError(
                "Supply exactly one investigation_id, candidate_id or completed_discovery."
            )
        if self.completed_discovery is not None and (
            self.outcome == "blocked" or not self.executed_variations
        ):
            raise ValueError(
                "Completed discovery requires executed_variations and a non-blocked outcome."
            )
        if (self.outcome == "blocked") != (self.blocked_reason is not None):
            raise ValueError(
                "Blocked outcomes require blocked_reason; other outcomes omit it."
            )
        if self.finding is not None and self.outcome not in {
            "suspected_defect",
            "confirmed_defect",
        }:
            raise ValueError(
                "A finding requires a suspected or confirmed defect outcome."
            )
        if self.outcome == "confirmed_defect" and self.finding is None:
            raise ValueError(
                "Confirmed defect outcomes require a validated finding report."
            )
        if (
            self.finding is not None
            and self.finding.classification in {"suspected_defect", "confirmed_defect"}
            and self.finding.classification != self.outcome
        ):
            raise ValueError(
                "Finding classification must match the recorded defect outcome."
            )
        return self


class RecordOutcomes(Write):
    outcomes: Annotated[
        tuple[InvestigationOutcome, ...], Field(min_length=1, max_length=20)
    ]

    @model_validator(mode="after")
    def unique_investigations(self) -> Self:
        identities = tuple(
            identity
            for item in self.outcomes
            if (identity := item.investigation_id or item.candidate_id) is not None
        )
        if len(set(identities)) != len(identities):
            raise ValueError(
                "An investigation can appear only once in an outcome batch."
            )
        return self


class OutcomeReceipt(Record):
    investigation_ids: tuple[InvestigationID, ...] = ()
    session_id: SessionID
    revision: Revision
    recorded: int = Field(ge=1, le=20)
    finding_ids: tuple[FindingID, ...] = ()


class FindingWrite(Write):
    investigation_id: InvestigationID
    report: FindingReport


class Finding(Record):
    id: FindingID
    investigation_id: InvestigationID
    report: FindingReport
    created_at: AwareDatetime


EventKind = Literal[
    "created",
    "context_updated",
    "status_changed",
    "investigation_registered",
    "investigation_progressed",
    "candidate_associated",
    "interactions_reported",
    "result_recorded",
    "finding_recorded",
    "observations_recorded",
    "outcomes_recorded",
]


class ActivityOutcome(Record):
    investigation_id: InvestigationID
    status: Literal["blocked", "finished"]
    registered_in_batch: bool = False
    outcome: Outcome | None = None
    interaction_delta: CounterValue = 0
    effort_seconds: CounterValue = 0

    @model_validator(mode="after")
    def status_outcome(self) -> Self:
        if (self.status == "finished") != (self.outcome is not None):
            raise ValueError(
                "Finished outcomes require a result; blocked outcomes omit it."
            )
        return self


class Activity(Record):
    revision: Revision
    kind: EventKind
    entity_id: Label | None = None
    progress_status: InvestigationStatus | None = None
    interaction_delta: CounterValue = 0
    effort_delta: CounterValue = 0
    outcomes: Annotated[tuple[ActivityOutcome, ...], Field(max_length=20)] = ()
    finding_ids: Annotated[tuple[FindingID, ...], Field(max_length=20)] = ()
    note: Text | None = None
    timestamp: AwareDatetime


class StoredObservation(Record):
    id: str
    fingerprint: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    created_revision: Revision
    updated_revision: Revision
    document: dict[str, object]


class StoredRelationship(Record):
    id: str
    fingerprint: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
    created_revision: Revision
    updated_revision: Revision
    document: dict[str, object]
    observation_ids: Annotated[tuple[str, ...], Field(max_length=12)]


MAX_INVESTIGATIONS = 100


class SessionExport(Record):
    schema_version: Literal["1.0"] = "1.0"
    session: Header
    contexts: Annotated[tuple[ContextVersion, ...], Field(min_length=1, max_length=40)]
    investigations: Annotated[
        tuple[Investigation, ...], Field(max_length=MAX_INVESTIGATIONS)
    ] = ()
    findings: Annotated[tuple[Finding, ...], Field(max_length=100)] = ()
    activities: Annotated[tuple[Activity, ...], Field(min_length=1, max_length=500)]
    observations: Annotated[tuple[StoredObservation, ...], Field(max_length=1200)] = ()
    relationships: Annotated[
        tuple[StoredRelationship, ...], Field(max_length=1200)
    ] = ()

    @property
    def registration_slots(self) -> int:
        """Physical capacity, independent of the operator's effort budget."""
        return max(0, MAX_INVESTIGATIONS - len(self.investigations))


class Opportunity(Record):
    id: OpportunityID
    surface: Surface
    status: OpportunityStatus
    evaluated_context_revision: Revision | None = None
    authorization_diagnostic: (
        Literal[
            "target_not_authorized",
            "component_not_authorized",
            "operation_not_authorized",
            "condition_not_authorized",
            "explicit_exclusion",
            "discovery_policy_disabled",
            "ambiguous_authorization",
        ]
        | None
    ) = Field(
        default=None,
        description="Safe structured reason when this opportunity is out of scope.",
    )


def authorization_diagnostic(
    scope: SessionScope, surface: Surface, *, ambiguous: bool = False
) -> (
    Literal[
        "target_not_authorized",
        "component_not_authorized",
        "operation_not_authorized",
        "condition_not_authorized",
        "explicit_exclusion",
        "discovery_policy_disabled",
        "ambiguous_authorization",
    ]
    | None
):
    """Explain the first authorization boundary that rejects a surface."""
    if (
        surface.target in scope.excluded_targets
        or surface.operation in scope.excluded_operations
        or (
            surface.condition is not None
            and surface.condition in scope.excluded_conditions
        )
    ):
        return "explicit_exclusion"
    target = next((item for item in scope.targets if item.id == surface.target), None)
    if target is None:
        return "target_not_authorized"
    if ambiguous:
        return "ambiguous_authorization"
    if surface.operation not in target.operations:
        return "operation_not_authorized"
    if surface.component not in target.components and not target.discover_components:
        return "component_not_authorized"
    if not target.permits_operation(surface.component, surface.operation):
        return "operation_not_authorized"
    if not target.permits_condition(surface.component, surface.condition):
        return (
            "condition_not_authorized"
            if target.conditions_by_component
            else "discovery_policy_disabled"
        )
    return None


class Metric(Record):
    numerator: int
    denominator: int
    ratio: float | None


class CoverageDimension(Record):
    """Independent denominator and evidence contract for one coverage view."""

    numerator: int
    denominator: int
    ratio: float | None
    applicability: Literal["applicable", "partial", "unknown", "not_applicable"]
    evidence: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()


class VariationCoverage(Record):
    denominator: int
    proposed: int
    executed: int
    passed: int
    failed: int
    blocked: int
    inconclusive: int
    untested: int
    applicability: Literal["applicable", "partial", "unknown", "not_applicable"]


class Coverage(Record):
    session_revision: Revision
    context_revision: Revision
    applicable_opportunities: Metric
    investigation_completion: Metric
    structural_evidence: Metric
    counts: dict[OpportunityStatus, int]
    distribution: dict[str, dict[str, dict[OpportunityStatus, int]]]
    opportunities: tuple[Opportunity, ...]
    dimensions: dict[str, CoverageDimension] = Field(default_factory=dict)
    unknown_areas: tuple[str, ...] = ()
    variation_status_counts: dict[str, int] = Field(default_factory=dict)
    variation_kinds: dict[str, VariationCoverage] = Field(default_factory=dict)
    variation_dimensions: dict[str, VariationCoverage] = Field(default_factory=dict)


class Recommendation(Record):
    kind: Literal[
        "investigate",
        "underexplored",
        "missing_evidence",
        "reproduce",
        "resume",
        "clarify",
        "discover",
        "stop",
        "hypothesis",
    ]
    reason: Text
    discovery_targets: Annotated[tuple[Target, ...], Field(max_length=12)] = Field(
        default=(),
        description="Authorized targets needing context for a discovery recommendation. Target IDs link these records to the session scope.",
    )
    opportunity_id: OpportunityID | None = None
    investigation_id: InvestigationID | None = None
    hypothesis_id: HypothesisID | None = None
    knowledge_ids: SourceIDs = ()
    cost: Cost = "unknown"
    estimated_interactions: Annotated[int, Field(ge=1, le=12)] | None = None
    impact: RiskLevel | None = None
    relevance: float
    contributions: dict[str, float]
    priority: float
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
    ) = Field(
        default=None,
        description="Why termination is suggested, if applicable. This is distinct from session status and registered-work completion.",
    )
    uncertainty: Notes = Field(
        default=(),
        description="Relevant limits, including functionality not represented by registered opportunities.",
    )
    known_gaps: Notes = Field(
        default=(),
        description="Known unresolved investigations, opportunities, questions, or observed functionality without a matching opportunity.",
    )


class ExplorationLifecycle(Record):
    session_completed: bool
    session_terminated: bool
    registered_investigations: int
    resolved_investigations: int
    unresolved_investigations: int
    registered_opportunities: int
    actionable_registered_opportunities: int
    registered_opportunities_exhausted: bool
    functional_discovery: Literal["incomplete", "authorized", "blocked", "unknown"] = (
        Field(
            description="Whether authorized functional discovery remains incomplete, is available with sufficient current context, or is blocked; never a claim of product completeness."
        )
    )
    product_exploration_complete: Literal[False] = False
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
    ) = None
    uncertainty: Notes = ()
    known_gaps: Notes = ()


class InvestigationSummary(Record):
    id: InvestigationID
    opportunity_id: OpportunityID
    context_revision: Revision
    hypothesis: Text
    status: InvestigationStatus
    outcome: Outcome


class FindingSummary(Record):
    id: FindingID
    investigation_id: InvestigationID
    title: Text
    classification: Classification


class SessionSummary(Record):
    id: SessionID
    revision: Revision
    context_revision: Revision
    status: SessionStatus
    objective: Text
    updated_at: AwareDatetime


class Checkpoint(Record):
    session: SessionSummary
    charter: Charter
    scope: SessionScope
    constraints: Notes
    current_context: ContextVersion
    catalog_fingerprint: Fingerprint
    authorization_manifest: AuthorizationManifest | None = None
    completion_rationale: Text | None = None
    catalog_state: Literal["matched", "changed", "unavailable"]
    active: tuple[InvestigationSummary, ...]
    completed: tuple[InvestigationSummary, ...]
    findings: tuple[FindingSummary, ...]
    gaps: tuple[Opportunity, ...]
    unresolved_questions: Notes
    budget: BudgetStatus
    lifecycle: ExplorationLifecycle
    recommendations: tuple[Recommendation, ...]
    stale: bool
    truncated: bool
    telemetry: TelemetrySummary | None = None


class SessionReport(Record):
    checkpoint: Checkpoint
    coverage: Coverage
    detail: Detail
    investigations: tuple[Investigation, ...] = ()
    findings: tuple[Finding, ...] = ()
    activities: tuple[Activity, ...] = ()
    offset: int = 0
    has_more: bool = False
