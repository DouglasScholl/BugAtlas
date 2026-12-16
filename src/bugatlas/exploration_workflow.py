"""Compact MCP operations that compose existing session and planning services."""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from functools import cache
from typing import Annotated, Any, Literal, cast

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    GetJsonSchemaHandler,
    StringConstraints,
    ValidationError,
    model_serializer,
    model_validator,
)
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import CoreSchema

from . import recommendation
from .context import clean, slug
from .diagnostics import domain_diagnostic, tool_error_message, validation_diagnostic
from .heuristic_engine import HeuristicEngine
from .hypothesis_models import HypothesisID
from .hypothesis_planner import (
    HypothesisPlanner,
    InvestigationCandidate,
)
from .sessions.analysis import (
    budget_for,
    coverage_for,
    lifecycle_for,
    opportunity_id,
    surfaces,
)
from .sessions.models import (
    AssociateCandidate,
    Budget,
    BudgetStatus,
    CreateSession,
    EvidenceID,
    ExplorationLifecycle,
    HypothesisSource,
    Investigation,
    InvestigationID,
    InvestigationOutcome,
    InvestigationSpec,
    OutcomeReceipt,
    PlannedVariation,
    ProgressInvestigation,
    RecordOutcomes,
    RegisterInvestigation,
    SessionContext,
    SessionExport,
    SessionID,
    SessionReport,
    SessionScope,
    SessionStatus,
    SpontaneousDiscovery,
    StatusChange,
    Surface,
    Target,
    Text,
    authorization_diagnostic,
    sanitized,
)
from .sessions.observations import (
    InputDimension,
    ObservationBatch,
    ObservationDraft,
    ObservationSnapshot,
    RelationshipDraft,
    Scalar,
)
from .sessions.references import (
    TargetResolver,
    canonical_target_id,
    canonical_term,
    reference_collisions,
)
from .sessions.service import SessionService, discovery_grounding
from .sessions.store import SessionError
from .telemetry import TelemetryStore, enrich_session_report

READ = ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
)
WRITE = ToolAnnotations(
    readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False
)
type Term = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
    AfterValidator(sanitized),
    Field(
        description="1–100 characters; single-line sanitized text without URLs, credential-like values, or control characters.",
    ),
]
SmallLimit = Annotated[int, Field(strict=True, ge=1, le=20)]


_PLAN_GUIDANCE = {
    "missing_application_context": "Record an observed component and operation, or document a missing capability on the authorized target.",
    "taxonomy_normalization": "Use recognizable component and operation labels, such as data_table, search, filter or sort.",
    "authorization_exclusions": "Review the saved target, operation and condition restrictions before selecting other work.",
    "incompatible_capabilities": "Choose an authorized surface with matching capabilities or confirm conflicting capability evidence.",
    "previously_investigated": "Review prior outcomes or report a different mechanism or newly available evidence.",
    "budget_restrictions": "Review the remaining budget and checkpoint before attempting additional work.",
    "no_relevant_knowledge": "Report a concrete new observation if one is available, or finish with the current uncertainty.",
    "no_eligible_combination_rules": "No composed rule applies to the supplied target context and authorization.",
}


def _has_remaining_execution_budget(budget: BudgetStatus) -> bool:
    """Discovery advice must stop when a configured hard execution meter is exhausted."""
    return not {"active_seconds", "interactions"}.intersection(budget.exhausted)


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


class ScopeTarget(Contract):
    label: Term = Field(
        description="Human-readable product area label, not a URL. BugAtlas returns its canonical target ID in start_exploration.targets; either may be used later."
    )
    components: Annotated[tuple[Term, ...], Field(min_length=1, max_length=16)] = Field(
        description="UI components in this target, e.g. data_table, dialog, detail_view or a custom label. Known aliases are canonicalized; other words keep their own key."
    )
    operations: Annotated[tuple[Term, ...], Field(min_length=1, max_length=16)] = Field(
        description="Authorized operations, e.g. read, search, filter, sort, navigate. Unlisted operations stay unauthorized."
    )
    conditions: Annotated[tuple[Term, ...], Field(max_length=16)] = Field(
        default=(),
        description="Authorized functional conditions, e.g. empty_data or boundary_values.",
    )
    opportunities: Annotated[tuple[OpportunityInput, ...], Field(max_length=30)] = ()
    discover_components: bool = Field(
        default=False,
        description="Allow observations to add components on this target; operations stay limited.",
    )
    discover_conditions: bool = Field(
        default=False,
        description="Allow newly observed conditions within listed components and operations; exclusions prevail.",
    )


class OpportunityInput(Contract):
    component: Term
    operation: Term
    condition: Term | None = None


class AuthorizedScope(Contract):
    environment: Term = Field(
        description="Short human-readable environment label, such as 'Fictional staging fixture'. URLs, paths and credentials are rejected; keep addresses outside BugAtlas."
    )
    statement: Text = Field(
        description="The operator's authorization statement, copied faithfully, including its restrictions. Do not replace it with a neutral summary."
    )
    targets: Annotated[tuple[ScopeTarget, ...], Field(min_length=1, max_length=12)]
    excluded_targets: Annotated[tuple[Term, ...], Field(max_length=12)] = Field(
        default=(), description="Labels of areas the operator excluded."
    )
    excluded_operations: Annotated[tuple[Term, ...], Field(max_length=16)] = Field(
        default=(),
        description="Operations the statement prohibits, such as delete, export or submit.",
    )
    excluded_conditions: Annotated[tuple[Term, ...], Field(max_length=16)] = Field(
        default=(), description="Functional conditions the statement prohibits."
    )
    restriction_resolution: (
        Literal["represented_by_structured_scope", "context_only"] | None
    ) = Field(
        default=None,
        description="Required when the statement contains restriction words (only, do not, never, except, without, no...). Use represented_by_structured_scope after every prohibition is in excluded_* fields or omitted from target operations; context_only cannot resolve a direct prohibition. Records the caller's interpretation, not human approval.",
    )


class WorkflowObservation(Contract):
    key: str | None = None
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
        description="Optional applicability evidence for a feature observation; it does not authorize execution.",
    )
    subject: Term = Field(description="Short statement; longer text goes in detail.")
    detail: Text | None = None
    target: Term | None = Field(
        default=None,
        description="Authorized target reference: the canonical target ID returned in start_exploration.targets (target_...), or its exact label. Component names are not targets.",
    )
    component: Term | None = None
    condition: Term | None = None
    entity_id: Term | None = None
    parent_entity_id: Term | None = None
    attribute: Term | None = None
    operation: Term | None = None
    state: Term | None = None
    value: Scalar = None
    provenance: Literal[
        "observed",
        "stated_requirement",
        "inferred",
        "hypothesis",
        "unknown",
        "excluded",
    ] = "observed"
    confidence: Literal["low", "medium", "high"] | None = None
    evidence: Annotated[tuple[EvidenceID, ...], Field(max_length=8)] = Field(
        default=(),
        description="Handle strings such as shot-1, not objects.",
    )
    dimensions: Annotated[tuple[InputDimension, ...], Field(max_length=8)] = ()


class ObservationInput(Contract):
    observations: Annotated[
        tuple[WorkflowObservation, ...], Field(min_length=1, max_length=30)
    ]
    relationships: Annotated[tuple[RelationshipDraft, ...], Field(max_length=50)] = ()


def _observation_shorthand(value: object) -> object:
    """Accept a bare observation array as shorthand for {"observations": [...]}."""
    if isinstance(value, (list, tuple)):
        return {"observations": value}
    return value


class _ObservationShorthandSchema:
    """Advertise the bare-array shorthand next to the batch object in JSON Schema."""

    def __get_pydantic_json_schema__(
        self, core_schema: CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        schema = handler(core_schema)
        options = schema.get("anyOf")
        if isinstance(options, list):
            options.insert(
                1,
                {
                    "type": "array",
                    "items": handler(WorkflowObservation.__pydantic_core_schema__),
                    "minItems": 1,
                    "maxItems": 30,
                    "description": "Shorthand for {observations: [...]} without relationships.",
                },
            )
        return schema


ObservationPayload = Annotated[
    ObservationInput | None,
    BeforeValidator(_observation_shorthand),
    _ObservationShorthandSchema(),
]


_OBSERVATION_EXAMPLE: Any = {
    "kind": "feature",
    "capability_status": "observed",
    "subject": "Status filter narrows the visible rows",
    "target": "target_0123456789ab",
    "component": "data_table",
    "operation": "filter",
    "evidence": ["shot-1"],
}


class SpontaneousDiscoveryInput(Contract):
    target: Term = Field(
        description="Canonical target ID returned by start_exploration, or its exact authorized label."
    )
    component: Term
    operation: Term
    condition: Term | None = None
    observation_ids: Annotated[tuple[str, ...], Field(min_length=1, max_length=12)]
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


class StartExploration(Contract):
    """Start an authorized exploration or resume one existing session.

    The server validates different fields for each mode. Start requires an
    objective, explicit authorized scope, and request ID. Resume accepts only
    the mode, session ID, and optional expected authorization digest.
    """

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
        json_schema_extra={
            "description": (
                "Start needs objective, scope, and request_id. Resume accepts "
                "resume_session_id and an optional digest. Runtime rejects "
                "fields from the other mode."
            ),
            "examples": [
                {
                    "objective": "Check sorting on a fictional inventory panel",
                    "request_id": "inventory-start-1",
                    "scope": {
                        "environment": "Fictional inventory fixture",
                        "statement": "Read-only. Do not export data.",
                        "targets": [
                            {
                                "label": "Inventory panel",
                                "components": ["table"],
                                "operations": ["sort", "filter"],
                                "conditions": [],
                            }
                        ],
                        "excluded_operations": ["export"],
                        "restriction_resolution": "represented_by_structured_scope",
                    },
                    "initial_observations": [
                        {
                            "kind": "feature",
                            "capability_status": "observed",
                            "subject": "Inventory rows can be sorted by name",
                            "target": "Inventory panel",
                            "component": "table",
                            "operation": "sort",
                        }
                    ],
                },
                {"mode": "resume", "resume_session_id": "SES-" + "0" * 32},
            ],
        },
    )
    mode: Literal["start", "resume"] = Field(
        default="start",
        description="Use `start` for a new authorized session or `resume` for one existing session. If omitted, mode defaults to start.",
    )
    objective: Text | None = Field(
        default=None,
        description="Required for start; omit on resume. 1–500 characters, no URLs, credentials, control characters or raw logs.",
    )
    scope: AuthorizedScope | None = Field(
        default=None,
        description="Required for start; omit on resume. Targets use human-readable labels, not low-level canonical IDs.",
    )
    budget: Budget = Field(default_factory=Budget)
    context_summary: Text | None = Field(
        default=None,
        description="Optional descriptive context for start; omit on resume. Put observations here, not free-form taxonomy facts.",
    )
    initial_observations: ObservationPayload = Field(
        default=None,
        description="Optional observations saved atomically with the new session. Use {observations: [...], relationships: [...]} or a bare observation array; each target may be a scope label.",
    )
    request_id: (
        Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")]
        | None
    ) = Field(
        default=None,
        description="Required for start; stable idempotency key. Omit on resume.",
    )
    resume_session_id: SessionID | None = Field(
        default=None,
        description="Required for resume; omit on start.",
    )
    expected_authorization_digest: (
        Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")] | None
    ) = Field(
        default=None,
        description="Optional on resume; verifies the saved authorization digest.",
    )

    @model_validator(mode="after")
    def mode_fields(self) -> StartExploration:
        if self.mode == "start":
            if (
                not self.objective
                or not self.scope
                or not self.request_id
                or self.resume_session_id
            ):
                raise ValueError(
                    "Starting requires objective, explicit scope and request_id; omit resume_session_id."
                )
        elif not self.resume_session_id or self.model_fields_set - {
            "mode",
            "resume_session_id",
            "expected_authorization_digest",
        }:
            raise ValueError(
                "Resuming requires only resume_session_id and mode='resume'."
            )
        return self


class TargetReference(Contract):
    id: str = Field(
        description="Canonical target ID. Reuse it unchanged as an observation or discovery target."
    )
    label: str = Field(description="Exact authorized label; also accepted as a target.")
    components: tuple[str, ...]
    operations: tuple[str, ...]
    conditions: tuple[str, ...] = ()
    discover_components: bool = False
    discover_conditions: bool = False


class StartResponse(Contract):
    session_id: SessionID
    revision: int
    status: SessionStatus
    resumed: bool
    authorization_digest: str | None = None
    targets: tuple[TargetReference, ...] = Field(
        default=(),
        description="Authorized targets with canonical IDs, canonical components, operations, conditions and discovery policies. Reuse these references in later calls.",
    )
    excluded_targets: tuple[str, ...] = ()
    excluded_operations: tuple[str, ...] = ()
    excluded_conditions: tuple[str, ...] = ()
    guidance: tuple[str, ...]


def _target_references(scope: SessionScope) -> dict[str, Any]:
    return {
        "targets": tuple(
            TargetReference(
                id=item.id,
                label=item.label,
                components=item.components,
                operations=item.operations,
                conditions=item.conditions,
                discover_components=item.discover_components,
                discover_conditions=item.discover_conditions,
            )
            for item in scope.targets
        ),
        "excluded_targets": scope.excluded_targets,
        "excluded_operations": scope.excluded_operations,
        "excluded_conditions": scope.excluded_conditions,
    }


class ExploreNext(Contract):
    """Plan from the saved session and optionally write observations/register work."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
        json_schema_extra={
            "examples": [
                {
                    "session_id": "SES-" + "0" * 32,
                    "expected_revision": 2,
                    "request_id": "obs-filter-1",
                    "observations": [_OBSERVATION_EXAMPLE],
                },
                {"session_id": "SES-" + "0" * 32, "response_profile": "compact"},
            ]
        },
    )

    session_id: SessionID
    response_profile: Literal["standard", "compact"] = Field(
        default="standard",
        description="standard preserves the complete legacy result; compact returns a typed brief and declares omitted sections. Retrieve a selected candidate with detail_candidate_id.",
    )
    expected_revision: int | None = Field(
        default=None,
        strict=True,
        ge=1,
        le=501,
        description="Required with observation writes; otherwise, when supplied, it must match the current revision.",
    )
    request_id: (
        Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$")]
        | None
    ) = Field(
        default=None,
        description="Required for an observation batch or discovery; stable idempotency key. Optional and ignored on a planning-only call, whose registrations are already idempotent per candidate.",
    )
    observations: ObservationPayload = Field(
        default=None,
        description="Omitted or null means no write. Send {observations: [...], relationships: [...]} or a bare array of 1–30 observations; a write needs expected_revision and request_id. Reference targets by the returned canonical ID or exact label.",
    )
    known_candidate_ids: Annotated[tuple[HypothesisID, ...], Field(max_length=30)] = (
        Field(
            default=(),
            description="Current session candidates already planned or performed independently. Suppresses them for this shortlist without recording work.",
        )
    )
    focus: Text | None = Field(
        default=None,
        description="Planning focus; affects recommendations and detail lookup, not authorization.",
    )
    remaining_budget: SmallLimit = Field(
        default=3,
        description="Shortlist size and registration cap (1–20); omit for detail requests.",
    )
    register_candidates: bool = Field(
        default=True,
        description="Default true preserves automatic registration of ready candidates on authorized opportunities. False returns suggestions without registering investigations.",
    )
    detail_candidate_id: (
        Annotated[str, StringConstraints(pattern=r"^HYP-[0-9a-f]{24}$")] | None
    ) = Field(
        default=None,
        description="Retrieve details for a current-session shortlist ID; do not combine with observations or remaining_budget.",
    )
    discovery: SpontaneousDiscoveryInput | None = Field(
        default=None,
        description="Register one spontaneous discovery grounded in existing saved observations. Requires expected_revision and request_id; no planner hypothesis is needed.",
    )

    @model_validator(mode="after")
    def write_revision(self) -> ExploreNext:
        if self.observations is not None and (
            self.expected_revision is None or self.request_id is None
        ):
            raise ValueError(
                "Observation writes require expected_revision and request_id; retry with the same request_id."
            )
        if self.discovery is not None and (
            self.expected_revision is None or self.request_id is None
        ):
            raise ValueError(
                "Spontaneous discovery registration requires expected_revision and request_id."
            )
        if self.discovery is not None and self.detail_candidate_id is not None:
            raise ValueError(
                "Do not combine spontaneous discovery registration with detail_candidate_id."
            )
        if self.observations is not None and self.detail_candidate_id is not None:
            raise ValueError(
                "Do not combine observations with detail_candidate_id. Record the batch first, then request details using a candidate ID returned at the committed revision."
            )
        if (
            self.detail_candidate_id is not None
            and "remaining_budget" in self.model_fields_set
        ):
            raise ValueError(
                "remaining_budget controls shortlist size and does not apply to detail_candidate_id requests; omit it when retrieving one candidate."
            )
        return self


class CandidateBrief(Contract):
    id: HypothesisID
    pattern_ids: tuple[str, ...] = ()
    rule_id: str | None = None
    origin: str | None = Field(
        default=None,
        description="Candidate source category; present in the compact profile.",
    )
    strategy: str
    investigation_id: InvestigationID | None = Field(
        default=None,
        description="Persisted same-session investigation ID; absent means no investigation is registered.",
    )
    state: str
    lifecycle: Literal[
        "suggestion",
        "conditionally_applicable",
        "ready_to_register",
        "registered_in_progress",
        "registered_not_in_progress",
    ] = Field(
        default="suggestion",
        description="Lifecycle stage: suggestions and conditional items are not persisted; ready items may need an authorized opportunity; registered_in_progress is ready for outcome recording.",
    )
    outcome_eligible: bool = Field(
        default=False,
        description="True only when this candidate is linked to a persisted investigation currently in progress. Use its investigation_id for record_outcomes.",
    )
    oracle_provenance: Literal[
        "stated_requirement",
        "observed_relationship",
        "catalog_rule",
        "catalog_pattern",
        "exploratory",
    ] = Field(
        default="exploratory",
        description="Source category for the suggested oracle; this does not itself prove an oracle source was saved.",
    )
    oracle_source: str | None = Field(
        default=None,
        description="Exact saved provenance string for a registered investigation; copy literally into confirmed finding.oracle_source.",
    )
    objective: str
    why: str
    prerequisites: tuple[str, ...]
    procedure: tuple[str, ...]
    variations: tuple[dict[str, object], ...]
    expected_relationship: str
    oracle: str
    uncertainty: str
    effort: str
    selection_reasons: tuple[str, ...] = ()
    variation_count: int | None = Field(
        default=None,
        description="Number of planned variation examples omitted from a compact brief.",
    )


class ObservationReference(Contract):
    id: str = Field(
        description="Stable session-owned observation ID for later relationships.observation_ids."
    )
    kind: str
    subject: str
    provenance: str
    target: str | None = None


class ExploreResponse(Contract):
    response_profile: Literal["standard", "compact"] = "standard"
    session_id: SessionID
    revision: int
    planning_revision: int
    lifecycle_state: SessionStatus | None = None
    authorization_digest: str | None = None
    authorization_scope: SessionScope | None = None
    condition_discovery_authorized: bool = False
    lifecycle: ExplorationLifecycle | None = None
    budget: BudgetStatus | None = None
    observation_count: int
    relationship_count: int
    candidates: tuple[CandidateBrief, ...]
    detail: InvestigationCandidate | None = None
    detail_investigation_id: InvestigationID | None = None
    detail_oracle_source: str | None = Field(
        default=None,
        description="Exact saved oracle source for this registered investigation. Copy it literally for confirmed findings; do not paraphrase.",
    )
    discovery_investigation_id: InvestigationID | None = None
    observation_references: tuple[ObservationReference, ...] = Field(
        default=(),
        description="Bounded stable references to recent session observations. Use an existing ID in a later relationship without resubmitting the original observation.",
    )
    discovery_guidance: tuple[str, ...] = Field(
        default=(),
        description="Deterministic guidance to observe and map already authorized functionality when registered candidates are absent or insufficient.",
    )
    planning_diagnostics: tuple[str, ...] = ()
    next_action: str
    omitted_sections: tuple[str, ...] = Field(
        default=(),
        description="Sections intentionally omitted from a compact shortlist; empty in the standard profile.",
    )

    @model_serializer(mode="wrap")
    def response_profile_fields(self, handler: Callable[[Any], Any]) -> dict[str, Any]:
        result = cast(dict[str, Any], handler(self))
        if self.response_profile == "standard":
            for key in (
                "response_profile",
                "lifecycle_state",
                "authorization_digest",
                "authorization_scope",
                "condition_discovery_authorized",
                "lifecycle",
                "budget",
                "omitted_sections",
            ):
                result.pop(key, None)
            for candidate in result.get("candidates", []):
                candidate.pop("origin", None)
                candidate.pop("variation_count", None)
        return result


class OutcomeBatchInput(Contract):
    session_id: SessionID
    expected_revision: Annotated[int, Field(strict=True, ge=1, le=501)]
    request_id: Annotated[
        str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$")
    ]
    outcomes: Annotated[
        tuple[InvestigationOutcome, ...], Field(min_length=1, max_length=20)
    ]


class FinishExploration(Contract):
    session_id: SessionID
    expected_revision: Annotated[int, Field(strict=True, ge=1, le=501)]
    request_id: Annotated[
        str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$")
    ]
    rationale: Text = (
        "Exploration finished; unresolved items are listed in this report."
    )
    complete: bool = True
    acknowledge_unresolved: bool = False
    limit: SmallLimit = 20
    offset: Annotated[int, Field(strict=True, ge=0, le=500)] = 0


class FinishResponse(Contract):
    session_id: SessionID
    revision: int
    status: SessionStatus
    completed: bool
    unresolved: tuple[UnresolvedInvestigation, ...]
    unresolved_has_more: bool
    unresolved_work_acknowledged: bool = False
    acknowledged_gaps: tuple[str, ...] = ()
    report: SessionReport


class UnresolvedInvestigation(Contract):
    investigation_id: InvestigationID
    objective: str
    status: str
    progress: str | None
    partial_observations: tuple[str, ...]


def _canonical(value: str, dimension: str) -> str:
    return canonical_term(value, dimension)


def _target_id(label: str) -> str:
    return canonical_target_id(label)


def _scope(value: AuthorizedScope) -> SessionScope:
    targets = tuple(
        Target(
            id=_target_id(item.label),
            label=item.label,
            components=tuple(
                dict.fromkeys(
                    _canonical(term, "components") for term in item.components
                )
            ),
            operations=tuple(
                dict.fromkeys(
                    _canonical(term, "operations") for term in item.operations
                )
            ),
            conditions=tuple(
                dict.fromkeys(
                    _canonical(term, "conditions") for term in item.conditions
                )
            ),
            discover_components=item.discover_components,
            discover_conditions=item.discover_conditions,
        )
        for item in value.targets
    )
    if len({item.id for item in targets}) != len(targets) or reference_collisions(
        targets
    ):
        raise SessionError(
            "invalid_scope",
            "Target labels must be distinct after case, accent, spacing and punctuation normalization, so every reference names one target.",
            field="request.scope.targets",
        )
    input_targets = {_target_id(item.label): item for item in value.targets}
    seeds: list[Surface] = []
    for target in targets:
        raw_target = input_targets[target.id]
        opportunities = raw_target.opportunities
        if not opportunities and len(target.components) == len(target.operations) == 1:
            opportunities = (
                OpportunityInput(
                    component=raw_target.components[0],
                    operation=raw_target.operations[0],
                ),
            )
        for opportunity in opportunities:
            component = _canonical(opportunity.component, "components")
            operation = _canonical(opportunity.operation, "operations")
            condition = (
                _canonical(opportunity.condition, "conditions")
                if opportunity.condition
                else None
            )
            if component not in target.components or operation not in target.operations:
                raise SessionError(
                    "invalid_scope",
                    "Each opportunity must use a component and operation explicitly listed for that target.",
                )
            if (
                condition is not None
                and condition not in target.conditions
                and not target.discover_conditions
            ):
                raise SessionError(
                    "invalid_scope",
                    "Each opportunity condition must be listed or covered by explicit condition discovery for that target.",
                )
            seeds.append(
                Surface(
                    target=target.id,
                    component=component,
                    operation=operation,
                    condition=condition,
                )
            )
    if len(seeds) > 30:
        raise SessionError(
            "invalid_scope", "List at most 30 explicit opportunities per session."
        )
    excluded_targets = tuple(
        dict.fromkeys(_target_id(term) for term in value.excluded_targets)
    )
    excluded_operations = tuple(
        dict.fromkeys(
            _canonical(term, "operations") for term in value.excluded_operations
        )
    )
    excluded_conditions = tuple(
        dict.fromkeys(
            _canonical(term, "conditions") for term in value.excluded_conditions
        )
    )
    if (
        {item.id for item in targets} & set(excluded_targets)
        or {operation for item in targets for operation in item.operations}
        & set(excluded_operations)
        or {condition for item in targets for condition in item.conditions}
        & set(excluded_conditions)
    ):
        raise SessionError(
            "authorization_conflict",
            "A canonical target, operation or condition is both authorized and explicitly prohibited. Correct the structured scope before starting.",
        )
    return SessionScope(
        environment=value.environment,
        targets=targets,
        excluded_targets=excluded_targets,
        excluded_operations=excluded_operations,
        excluded_conditions=excluded_conditions,
        seeds=tuple(seeds),
        narrative_resolution=value.restriction_resolution,
    )


def _only_permitting_target(
    scope: SessionScope, item: WorkflowObservation
) -> Target | None:
    """Return the one authorized target that can hold an untargeted observation.

    An observation without a target but with a component or operation is
    attributed to a target only when exactly one authorized target permits all
    of its coordinates. Otherwise it stays untargeted, as before.
    """
    if not (item.component or item.operation):
        return None
    component = _canonical(item.component, "components") if item.component else None
    operation = _canonical(item.operation, "operations") if item.operation else None
    condition = _canonical(item.condition, "conditions") if item.condition else None
    matches = [
        target
        for target in scope.targets
        if target.id not in scope.excluded_targets
        and (component is None or target.permits_component(component))
        and (operation is None or target.permits_operation(component, operation))
        and (
            condition is None
            or condition in target.conditions
            or target.discover_conditions
        )
    ]
    return matches[0] if len(matches) == 1 else None


def _observations(
    value: ObservationInput,
    scope: SessionScope,
    *,
    field: str = "request.observations.observations",
) -> ObservationBatch:
    resolver = TargetResolver(scope)
    records: list[ObservationDraft] = []
    for index, item in enumerate(value.observations):
        prefix = f"{field}.{index}"
        if item.capability_status is not None and item.kind != "feature":
            raise SessionError(
                "invalid_capability",
                "Use a feature observation for capability_status.",
                field=f"{prefix}.capability_status",
            )
        if (
            item.provenance == "inferred" or item.capability_status == "inferred"
        ) and not item.confidence:
            raise SessionError(
                "observation_confidence_required",
                "Supply a confidence for inferred observations.",
                field=f"{prefix}.confidence",
            )
        target = (
            resolver.resolve(item.target, field=f"{prefix}.target")
            if item.target
            else _only_permitting_target(scope, item)
        )
        operation = _canonical(item.operation, "operations") if item.operation else None
        if operation and operation in scope.excluded_operations:
            raise SessionError(
                "authorization_prohibited",
                "This operation is explicitly prohibited by the session scope. Preserve the prohibition and request explicit scope resolution from the authorizing person.",
                field=f"{prefix}.operation",
            )
        if (
            target
            and operation
            and (
                operation not in target.operations
                or (
                    target.allowed_pairs
                    and (
                        not item.component
                        or target.permits_component(
                            _canonical(item.component, "components")
                        )
                    )
                    and not target.permits_operation(
                        _canonical(item.component, "components")
                        if item.component
                        else None,
                        operation,
                    )
                )
            )
        ):
            raise SessionError(
                "authorization_operation",
                "This operation is not authorized for the target. Recover the saved scope or obtain explicit authorization before expanding it.",
                field=f"{prefix}.operation",
            )
        if (
            item.condition
            and _canonical(item.condition, "conditions") in scope.excluded_conditions
        ):
            # Discovery policies and unknown conditions never override an exclusion.
            raise SessionError(
                "authorization_prohibited",
                "This condition is explicitly prohibited by the session scope. Preserve the prohibition and request explicit scope resolution from the authorizing person.",
                field=f"{prefix}.condition",
            )
        records.append(
            ObservationDraft(
                key=item.key,
                kind=item.kind,
                capability_status=item.capability_status,
                subject=item.subject,
                detail=item.detail,
                target=target.id if target else None,
                component=_canonical(item.component, "components")
                if item.component
                else None,
                condition=_canonical(item.condition, "conditions")
                if item.condition
                else None,
                entity_id=item.entity_id,
                parent_entity_id=item.parent_entity_id,
                attribute=item.attribute,
                operation=_canonical(item.operation, "operations")
                if item.operation
                else None,
                state=item.state,
                value=item.value,
                provenance=item.provenance,
                confidence=item.confidence,
                evidence=item.evidence,
                dimensions=item.dimensions,
            )
        )
    return ObservationBatch(
        expected_revision=1,
        request_id="workflow-initial-observations",
        observations=tuple(records),
        relationships=value.relationships,
    )


def _brief(
    candidate: InvestigationCandidate,
    investigation_id: InvestigationID | None = None,
    investigation_status: str | None = None,
    oracle_source: str | None = None,
) -> CandidateBrief:
    outcome_eligible = investigation_status == "in_progress"
    lifecycle: Literal[
        "suggestion",
        "conditionally_applicable",
        "ready_to_register",
        "registered_in_progress",
        "registered_not_in_progress",
    ] = (
        "registered_in_progress"
        if outcome_eligible
        else "registered_not_in_progress"
        if investigation_id is not None
        else "conditionally_applicable"
        if candidate.state in {"conditional", "context_discovery"}
        else "ready_to_register"
        if candidate.state == "ready"
        else "suggestion"
    )
    return CandidateBrief(
        id=candidate.id,
        origin=candidate.source,
        pattern_ids=candidate.pattern_ids,
        rule_id=candidate.rule_id,
        strategy=candidate.strategy,
        investigation_id=investigation_id,
        state=candidate.state,
        lifecycle=lifecycle,
        outcome_eligible=outcome_eligible,
        # Frozen legacy enum: a domain rule is versioned catalog knowledge.
        oracle_provenance="catalog_pattern"
        if candidate.oracle_provenance == "domain_knowledge"
        else candidate.oracle_provenance,
        oracle_source=oracle_source,
        objective=candidate.objective,
        why=candidate.applicability_rationale,
        prerequisites=candidate.prerequisites,
        procedure=candidate.procedure,
        variations=tuple(
            item.model_dump(mode="json") for item in candidate.variations.cases[:8]
        ),
        expected_relationship=candidate.expected_relationship,
        oracle=candidate.oracle,
        uncertainty=candidate.oracle_uncertainty,
        effort=candidate.effort,
        selection_reasons=candidate.ranking_signals[-4:],
        variation_count=len(candidate.variations.cases),
    )


def _compact_explore_response(
    response: ExploreResponse,
    request: ExploreNext,
    sessions: SessionService,
    snapshot: SessionExport,
) -> ExploreResponse:
    if (
        request.detail_candidate_id is not None
        or response.discovery_investigation_id is not None
    ):
        return response
    if snapshot.session.revision != response.revision:
        raise SessionError(
            "revision_conflict",
            "The session changed before the compact response was built. Refresh and request a new shortlist.",
        )
    manifest = snapshot.session.authorization_manifest
    if manifest is None:
        raise SessionError(
            "authorization_provenance_missing",
            "Compact responses require the persisted authorization manifest. Recover the original scope before continuing.",
        )
    budget = budget_for(snapshot, sessions.clock())
    lifecycle = lifecycle_for(snapshot, coverage_for(snapshot), budget)
    compact_candidates = tuple(
        item.model_copy(
            update={
                "procedure": (),
                "variations": (),
                "expected_relationship": "",
                "effort": "",
                "selection_reasons": (),
            }
        )
        for item in response.candidates
    )
    return response.model_copy(
        update={
            "response_profile": "compact",
            "authorization_digest": manifest.digest,
            "authorization_scope": snapshot.session.scope,
            "condition_discovery_authorized": any(
                snapshot.session.scope.permits(
                    Surface(
                        target=target.id,
                        component=target.components[0]
                        if target.components
                        else "imp041_discovered_component",
                        operation=operation,
                        condition="imp041_discovered_condition",
                    )
                )
                for target in snapshot.session.scope.targets
                if target.discover_conditions
                and (target.components or target.discover_components)
                for operation in target.operations
                if "imp041_discovered_condition"
                not in snapshot.session.scope.excluded_conditions
            ),
            "lifecycle": lifecycle,
            "budget": budget,
            "candidates": compact_candidates,
            "omitted_sections": (
                "candidate.procedure; retrieve selected candidate detail by its current id",
                "candidate.variations; retrieve selected candidate detail by its current id; variation_count is retained",
                "candidate.expected_relationship; retrieve selected candidate detail by its current id",
                "candidate.effort and selection_reasons; retrieve selected candidate detail by its current id",
                "full observation text; use existing observation and report retrieval",
            ),
        }
    )


def _candidate_surface(
    candidate: InvestigationCandidate,
    observation_snapshot: ObservationSnapshot,
    session_scope: SessionScope,
    context_surfaces: tuple[Surface, ...],
) -> Surface | None:
    observation_ids = set(candidate.observation_ids)
    records = observation_snapshot.observations
    triples = {
        (
            record.observation.target,
            slug(record.observation.component)
            if record.observation.component
            else None,
            slug(record.observation.operation)
            if record.observation.operation
            else None,
            slug(record.observation.condition)
            if record.observation.condition
            else None,
        )
        for record in records
        if record.id in observation_ids
        and record.observation.target
        and record.observation.component
        and record.observation.operation
    }
    if (
        getattr(candidate, "primary_component", None)
        and candidate.pattern_ids
        and not candidate.rule_id
    ):
        triples = {
            triple
            for triple in triples
            if triple[0] == candidate.target_id
            and triple[1] == candidate.primary_component
            and triple[2] in candidate.operation_scope
        }
        if triples:
            triples = {
                min(
                    triples,
                    key=lambda triple: (
                        triple[3] is not None,
                        triple[2] or "",
                        triple[3] or "",
                    ),
                )
            }
    if getattr(candidate, "source", None) == "relationship" or str(
        getattr(candidate, "deduplication_context", "")
    ).startswith("relation:"):
        # A relational hypothesis stays one investigation over every cited
        # surface. Any incomplete or unauthorized surface blocks it whole; the
        # primary anchor never widens the secondary surfaces' permissions.
        cited = [record for record in records if record.id in observation_ids]
        if len(cited) != len(observation_ids) or any(
            not (
                record.observation.target
                and record.observation.component
                and record.observation.operation
            )
            for record in cited
        ):
            return None
        if len(triples) > 1:
            if not all(
                session_scope.permits(
                    Surface(
                        target=item[0],
                        component=item[1] or "",
                        operation=item[2] or "",
                        condition=item[3],
                    )
                )
                for item in triples
            ):
                return None
            triples = {
                min(
                    triples,
                    key=lambda item: (
                        item[3] is not None,
                        item[0] or "",
                        item[1] or "",
                        item[2] or "",
                        item[3] or "",
                    ),
                )
            }
    if len(triples) != 1:
        return None
    target, component, operation, condition = next(iter(triples))
    if not component or not operation:
        return None
    allowed = {
        item
        for item in (*session_scope.seeds, *context_surfaces)
        if session_scope.permits(item)
    }
    registered = next(
        (
            surface
            for surface in allowed
            if (surface.target, surface.component, surface.operation, surface.condition)
            == (target, component, operation, condition)
        ),
        None,
    )
    if registered is not None:
        return registered
    # An observed condition can become an actionable planning surface only when
    # its target explicitly opted into condition discovery and all existing
    # target/component/operation/exclusion checks still pass.
    source_records = [
        record
        for record in records
        if record.id in observation_ids
        and (
            record.observation.provenance == "observed"
            or (
                condition is not None
                and record.observation.provenance == "stated_requirement"
            )
        )
        and (
            record.observation.target,
            slug(record.observation.component)
            if record.observation.component
            else None,
            slug(record.observation.operation)
            if record.observation.operation
            else None,
            slug(record.observation.condition)
            if record.observation.condition
            else None,
        )
        == (target, component, operation, condition)
    ]
    if not source_records:
        return None
    discovered = Surface(
        target=target,
        component=component,
        operation=operation,
        condition=condition,
    )
    if not session_scope.permits(discovered):
        return None
    return discovered


def _unanchored_reason(
    candidate: InvestigationCandidate,
    observation_snapshot: ObservationSnapshot,
    session_scope: SessionScope,
) -> str:
    """Why no single authorized surface anchors the candidate (read-only)."""
    ids = set(candidate.observation_ids)
    cited = [item for item in observation_snapshot.observations if item.id in ids]
    if not cited:
        return "It cites no saved observation, so no surface can be derived."
    for record in cited:
        item = record.observation
        missing = [
            name
            for name in ("target", "component", "operation")
            if not getattr(item, name)
        ]
        if missing:
            return (
                f"Observation {record.id} lacks {', '.join(missing)}; record it with "
                "target, component and operation."
            )
    surfaces = {
        (item.observation.target, slug(item.observation.component or ""))
        + (slug(item.observation.operation or ""), item.observation.condition)
        for item in cited
    }
    for target, component, operation, condition in sorted(
        surfaces, key=lambda row: tuple(map(str, row))
    ):
        if not session_scope.permits(
            Surface(
                target=target or "",
                component=component,
                operation=operation,
                condition=slug(condition) if condition else None,
            )
        ):
            return (
                f"Surface {target}/{component}/{operation} is outside the saved "
                "authorization; scope is not widened."
            )
    if len({item[:3] for item in surfaces}) > 1:
        return "It cites several surfaces and this kind of candidate needs exactly one."
    return "No authorized surface matches the observations it cites."


def _related_spontaneous_investigation(
    candidate: InvestigationCandidate,
    surface: Surface,
    investigations: tuple[Investigation, ...],
) -> Investigation | None:
    """Reuse only the same claim, oracle, surface and cited observation."""
    candidate_observations = set(candidate.observation_ids)
    for item in investigations:
        discovery = item.spec.spontaneous_discovery
        if (
            discovery is not None
            and opportunity_id(item.surface) == opportunity_id(surface)
            and clean(item.spec.hypothesis).casefold()
            == clean(candidate.objective).casefold()
            and item.spec.oracle is not None
            and clean(item.spec.oracle).casefold() == clean(candidate.oracle).casefold()
            and candidate_observations.intersection(discovery.observation_ids)
        ):
            return item
    return None


def register_exploration_tools(
    app: FastMCP,
    factory: Callable[[], SessionService],
    engine: HeuristicEngine | None,
    telemetry: TelemetryStore | None = None,
) -> None:
    service = cache(factory)
    hypothesis_planner = HypothesisPlanner(engine)
    committed_observation_revision: ContextVar[tuple[str, int] | None] = ContextVar(
        "explore_next_committed_observation_revision", default=None
    )
    committed_discovery: ContextVar[tuple[str, str] | None] = ContextVar(
        "explore_next_committed_discovery", default=None
    )
    committed_candidate_alias: ContextVar[tuple[str, str, str, int] | None] = (
        ContextVar("explore_next_committed_candidate_alias", default=None)
    )
    committed_candidate_registration: ContextVar[tuple[str, str, str, int] | None] = (
        ContextVar("explore_next_committed_candidate_registration", default=None)
    )
    committed_finish_revision: ContextVar[tuple[str, int] | None] = ContextVar(
        "finish_exploration_committed_revision", default=None
    )
    committed_direct_revision: ContextVar[tuple[str, int] | None] = ContextVar(
        "exploration_direct_commit_revision", default=None
    )

    @contextmanager
    def configured(tool: str) -> Iterator[SessionService]:
        sessions = service()
        token = committed_observation_revision.set(None)
        discovery_token = committed_discovery.set(None)
        alias_token = committed_candidate_alias.set(None)
        registration_token = committed_candidate_registration.set(None)
        finish_token = committed_finish_revision.set(None)
        direct_token = committed_direct_revision.set(None)

        def partial_failure(committed: tuple[str, int], reason: str) -> ToolError:
            session_id, observation_revision = committed
            try:
                current_revision = sessions.show(session_id).revision
            except SessionError:
                current_revision = None
            if current_revision is None:
                recovery = (
                    "Refresh the session to read its current revision, then call "
                    "explore_next without observations using that revision."
                )
                revision_state = "the current revision could not be read"
            else:
                recovery = (
                    "Call explore_next without observations using "
                    f"expected_revision={current_revision}; if it conflicts, "
                    "refresh the session revision and retry."
                )
                revision_state = f"the current session revision is {current_revision}"
            return ToolError(
                "partial_exploration: the observation batch is committed at "
                f"revision {observation_revision}, but {revision_state}; "
                f"{reason}. Do not resubmit the batch. {recovery}"
            )

        def partial_discovery_failure(
            committed: tuple[str, str], reason: str
        ) -> ToolError:
            session_id, investigation_id = committed
            status: str
            revision: int | None
            try:
                bundle = sessions.snapshot(session_id)
                item = next(
                    record
                    for record in bundle.investigations
                    if record.id == investigation_id
                )
                status = item.status
                revision = bundle.session.revision
            except (SessionError, StopIteration):
                status = "state_unavailable"
                revision = None
            revision_text = (
                f"session revision {revision}"
                if revision is not None
                else "unknown revision"
            )
            return ToolError(
                f"partial_discovery: investigation {investigation_id} is committed "
                f"with status {status} at {revision_text}; {reason}. Replay the exact "
                "explore_next request with its original request_id to recover the same "
                "investigation and continue its lifecycle."
            )

        def partial_candidate_alias_failure(
            committed: tuple[str, str, str, int], reason: str
        ) -> ToolError:
            session_id, investigation_id, candidate_id, alias_revision = committed
            try:
                current_revision = sessions.show(session_id).revision
            except SessionError:
                current_revision = None
            revision_text = (
                f"The current session revision is {current_revision}."
                if current_revision is not None
                else "The current session revision could not be read."
            )
            return ToolError(
                f"partial_planning: planner candidate {candidate_id} is associated "
                f"with investigation {investigation_id}, committed at revision "
                f"{alias_revision}; {revision_text} {reason}. Refresh the session and "
                "request a new shortlist at its current revision; do not register a duplicate."
            )

        def partial_candidate_registration_failure(
            committed: tuple[str, str, str, int], reason: str
        ) -> ToolError:
            session_id, investigation_id, candidate_id, committed_revision = committed
            status: str
            try:
                snapshot = sessions.snapshot(session_id)
                current_revision = snapshot.session.revision
                investigation = next(
                    item
                    for item in snapshot.investigations
                    if item.id == investigation_id
                )
                status = investigation.status
            except (SessionError, StopIteration):
                current_revision = None
                status = "unavailable"
            diagnostic: dict[str, Any] = {
                "error": "invalid_exploration",
                "code": "partial_planning",
                "tool": tool,
                "details": [
                    {
                        "code": "partial_planning",
                        "field": "request.register_candidates",
                        "reason": "Candidate registration committed before a later lifecycle or response step failed.",
                        "expected": "the saved candidate and its current lifecycle status",
                        "suggestion": "Refresh the session checkpoint. This candidate is already registered; do not register it again or resubmit observations. If the session history limit blocks further changes, create a follow-up session for additional work.",
                    }
                ],
                "retryable": False,
                "state_changed": True,
                "committed_revision": committed_revision,
                "candidate_id": candidate_id,
                "investigation_id": investigation_id,
                "lifecycle": status,
                "message": f"partial_planning: candidate registration committed at revision {committed_revision}; {reason}.",
            }
            if current_revision is not None:
                diagnostic["current_revision"] = current_revision
            return ToolError(tool_error_message(diagnostic))

        def partial_finish_failure(
            committed: tuple[str, int], reason: str
        ) -> ToolError:
            session_id, committed_revision = committed
            try:
                current_revision = sessions.show(session_id).revision
            except SessionError:
                current_revision = None
            diagnostic: dict[str, Any] = {
                "error": "invalid_exploration",
                "code": "partial_finish",
                "tool": tool,
                "details": [
                    {
                        "code": "partial_finish",
                        "field": "request.complete",
                        "reason": "Session completion was committed before a later response step failed.",
                        "expected": "the committed completion and its current checkpoint",
                        "suggestion": "Read the current checkpoint. If retrying, replay only this exact finish request with its original request_id; do not resubmit observations or outcomes.",
                    }
                ],
                "retryable": True,
                "state_changed": True,
                "committed_revision": committed_revision,
                "message": f"partial_finish: completion committed at revision {committed_revision}; {reason}.",
            }
            if current_revision is not None:
                diagnostic["current_revision"] = current_revision
            return ToolError(tool_error_message(diagnostic))

        def partial_response_failure(
            committed: tuple[str, int],
        ) -> ToolError:
            session_id, committed_revision = committed
            try:
                current_revision = sessions.show(session_id).revision
            except SessionError:
                current_revision = None
            diagnostic: dict[str, Any] = {
                "error": "invalid_exploration",
                "code": "partial_response",
                "tool": tool,
                "details": [
                    {
                        "code": "partial_response",
                        "field": "request",
                        "reason": "The request committed before its response could be constructed.",
                        "expected": "the committed session revision and the saved idempotency receipt",
                        "suggestion": "Read the current checkpoint. If recovering the same write, replay the exact original request with its original request_id; do not create a replacement write.",
                    }
                ],
                "retryable": True,
                "state_changed": True,
                "committed_revision": committed_revision,
            }
            if current_revision is not None:
                diagnostic["current_revision"] = current_revision
            diagnostic["message"] = (
                f"partial_response: the request committed at revision {committed_revision}."
            )
            return ToolError(tool_error_message(diagnostic))

        try:
            yield sessions
        except SessionError as error:
            finish = committed_finish_revision.get()
            if finish is not None:
                raise partial_finish_failure(
                    finish, f"a later step failed ({error.code})"
                ) from None
            direct = committed_direct_revision.get()
            if direct is not None:
                raise partial_response_failure(direct) from None
            registration = committed_candidate_registration.get()
            if registration is not None:
                raise partial_candidate_registration_failure(
                    registration, f"a later session step failed ({error.code})"
                ) from None
            alias = committed_candidate_alias.get()
            if alias is not None:
                raise partial_candidate_alias_failure(
                    alias, f"a later planning step failed ({error.code})"
                ) from None
            discovery = committed_discovery.get()
            if discovery is not None:
                raise partial_discovery_failure(
                    discovery, f"a later step failed ({error.code})"
                ) from None
            committed = committed_observation_revision.get()
            if committed is not None:
                raise partial_failure(
                    committed, f"planning or registration failed ({error.code})"
                ) from None
            guidance = {
                "authorization_ambiguous": "Keep the statement unchanged. Represent each prohibition in scope.excluded_targets, scope.excluded_operations or scope.excluded_conditions (or leave the operation out of the target), then set scope.restriction_resolution to represented_by_structured_scope. Ask the authorizing person if a restriction cannot be represented.",
                "authorization_unknown_target": "Use one of valid_references: a canonical target ID from start_exploration.targets or its exact label. Component names are not targets, and observations cannot add targets.",
                "authorization_ambiguous_target": "Use one canonical target ID from valid_references; BugAtlas does not choose between targets.",
                "authorization_conflict": "Preserve all exclusions and resolve the allowed/denied conflict with the authorizing person before retrying.",
                "authorization_provenance_missing": "Recover the original authorization record and resolve its scope before resuming.",
                "authorization_provenance_altered": "Recover the original authorization manifest and resolve the digest mismatch before resuming.",
                "revision_conflict": "Read the current session revision and rebuild the request from current state.",
                "investigation_not_found": "Use an investigation_id or candidate id returned by this session only when its response says outcome_eligible=true; register a ready candidate before recording an outcome.",
                "invalid_discovery_evidence": "Cite saved observations on one target, component, operation and condition, at least one observed in an executed interaction. valid_references lists the usable cited IDs or attached handles. Omit evidence to reuse the handles attached to those observations.",
                "evidence_surface_mismatch": "Cite evidence that shows this investigation's own surface. valid_references lists handles attached to observations on its target; a handle attached to no observation is accepted as opaque.",
                "observation_not_found": "Use stable observation IDs returned by this session; recover the latest checkpoint after a restart.",
                "opportunity_not_found": "Record an in-scope observation that establishes the current opportunity before registering the discovery.",
                "authorization_explicit_exclusion": "An explicit target, operation, or condition exclusion blocks this discovery. Exclusions take precedence over discovery policies.",
                "authorization_target_not_authorized": "Use a target in the persisted authorization manifest; observations cannot add targets.",
                "authorization_operation_not_authorized": "Use an operation explicitly authorized for this target; observations cannot add operations.",
                "authorization_component_not_authorized": "Use an authorized component or a component discovery policy enabled for this target.",
                "authorization_condition_not_authorized": "Use an allowlisted condition or an explicitly enabled condition discovery policy.",
                "authorization_discovery_policy_disabled": "The condition is not allowlisted and condition discovery is disabled for this target.",
                "authorization_ambiguous_authorization": "Resolve ambiguous restriction language in the saved authorization before registering a discovery.",
                "candidate_unknown": "Use a candidate ID returned by this session's current explore_next response.",
                "candidate_obsolete": "Request a fresh shortlist at the current revision; this earlier candidate's full detail cannot be recovered.",
                "candidate_unavailable": "Refresh the shortlist and use a candidate in an actionable state.",
                "relationship_evidence_required": "Cite same-batch observation_keys or saved same-session observation_ids; an uncited relationship must be explicitly inferred with confidence.",
                "relationship_confidence_required": "Set confidence to low, medium, or high for inferred relationships.",
                "invalid_relationship_reference": "Use keys from this batch or stable observation IDs returned for this same session.",
                "invalid_transition": "Start the registered investigation before recording its outcome.",
                "invalid_finding": "Record a valid result first, then use only evidence handles saved for that investigation and copy its oracle_source exactly.",
                "out_of_scope": "Keep the observation within the saved authorized target, component and operation scope; new authorization requires an explicit scope update by the operator.",
                "authorization_condition_discovery_disabled": "This condition was not in the target allowlist and condition discovery is disabled. Continue only after explicit scope authorization or an authorized discovery policy.",
                "authorization_condition": "This condition is not authorized by the saved target scope or discovery policy. Review the structured scope and exclusions.",
                "authorization_prohibited": "An explicit exclusion blocks this opportunity; discovery settings cannot override it.",
                "session_closed": "Resume is unavailable for a terminal session; start a new explicitly authorized session if appropriate.",
                "session_inactive": "Check the session status and resume or activate it through the supported lifecycle before investigating.",
            }.get(
                error.code,
                "Refresh the session state and correct the request using the published contract.",
            )
            diagnostic = domain_diagnostic(error, tool=tool)
            diagnostic["details"][0]["suggestion"] = guidance
            raise ToolError(tool_error_message(diagnostic)) from None
        except ValidationError as error:
            finish = committed_finish_revision.get()
            if finish is not None:
                raise partial_finish_failure(
                    finish, "a later response validation step failed"
                ) from None
            direct = committed_direct_revision.get()
            if direct is not None:
                raise partial_response_failure(direct) from None
            registration = committed_candidate_registration.get()
            if registration is not None:
                raise partial_candidate_registration_failure(
                    registration, "later response construction failed"
                ) from None
            alias = committed_candidate_alias.get()
            if alias is not None:
                raise partial_candidate_alias_failure(
                    alias, "later response construction failed"
                ) from None
            discovery = committed_discovery.get()
            if discovery is not None:
                raise partial_discovery_failure(
                    discovery, "later response construction failed"
                ) from None
            committed = committed_observation_revision.get()
            if committed is not None:
                raise partial_failure(
                    committed, "later response construction failed"
                ) from None
            registered = app._tool_manager.get_tool(tool)
            diagnostic = validation_diagnostic(
                error,
                tool=tool,
                input_schema=registered.parameters if registered else None,
                envelope="invalid_exploration",
                max_details=8,
            )
            raise ToolError(tool_error_message(diagnostic)) from None
        except Exception as error:
            finish = committed_finish_revision.get()
            if finish is not None:
                raise partial_finish_failure(
                    finish, f"a later step failed ({type(error).__name__})"
                ) from None
            direct = committed_direct_revision.get()
            if direct is not None:
                raise partial_response_failure(direct) from None
            registration = committed_candidate_registration.get()
            if registration is not None:
                raise partial_candidate_registration_failure(
                    registration,
                    f"a later session step failed ({type(error).__name__})",
                ) from None
            alias = committed_candidate_alias.get()
            if alias is not None:
                raise partial_candidate_alias_failure(
                    alias, f"a later planning step failed ({type(error).__name__})"
                ) from None
            discovery = committed_discovery.get()
            if discovery is not None:
                raise partial_discovery_failure(
                    discovery, f"a later step failed ({type(error).__name__})"
                ) from None
            committed = committed_observation_revision.get()
            if committed is not None:
                raise partial_failure(
                    committed, f"a later step failed ({type(error).__name__})"
                ) from None
            raise
        finally:
            committed_candidate_alias.reset(alias_token)
            committed_candidate_registration.reset(registration_token)
            committed_discovery.reset(discovery_token)
            committed_finish_revision.reset(finish_token)
            committed_direct_revision.reset(direct_token)
            committed_observation_revision.reset(token)

    @app.tool(annotations=WRITE)
    def start_exploration(request: StartExploration) -> StartResponse:
        """Start an explicitly authorized session or resume one by its saved ID.

        For mode=start, supply objective, scope and request_id. For mode=resume,
        supply resume_session_id and optionally expected_authorization_digest.
        BugAtlas enforces the mode-specific fields and rejects unknown fields.
        Target labels are human-readable; BugAtlas derives canonical IDs. See
        schema examples for both modes.
        """
        with configured("start_exploration") as sessions:
            if request.mode == "resume":
                assert request.resume_session_id is not None
                bundle = sessions.snapshot(request.resume_session_id)
                header = bundle.session
                saved_digest = (
                    header.authorization_manifest.digest
                    if header.authorization_manifest
                    else None
                )
                if saved_digest is None:
                    raise SessionError(
                        "authorization_provenance_missing",
                        "This linked session is legacy and has no authorization manifest. Recover its original scope and restrictions, then resolve authorization before resuming; do not substitute a weaker scope.",
                    )
                if request.expected_authorization_digest is not None and (
                    request.expected_authorization_digest != saved_digest
                ):
                    raise SessionError(
                        "authorization_provenance_altered",
                        "The linked session authorization manifest is missing or differs. Recover the original manifest and resolve the mismatch before resuming.",
                    )
                return StartResponse(
                    session_id=header.id,
                    revision=header.revision,
                    status=header.status,
                    resumed=True,
                    authorization_digest=saved_digest,
                    **_target_references(header.scope),
                    guidance=(
                        "Continue only within the saved charter and target scope; reference targets by targets[].id.",
                        "A legacy session without a manifest must be resolved from its original scope before it can be resumed.",
                        "Call explore_next with the latest revision when recording new observations.",
                        "Use finish_exploration for checkpoint, gaps and final report.",
                    ),
                )
            assert request.objective and request.scope and request.request_id
            scope = _scope(request.scope)
            session = CreateSession(
                objective=request.objective,
                charter=request.scope.statement,
                scope=scope,
                context=SessionContext(
                    summary=request.context_summary
                    or "Context is incomplete; collect concrete observations before drawing conclusions."
                ),
                budget=request.budget,
            )
            initial = None
            if request.initial_observations is not None:
                payload = _observations(
                    request.initial_observations,
                    scope,
                    field="request.initial_observations.observations",
                )
                digest = hashlib.sha256(
                    request.initial_observations.model_dump_json().encode()
                ).hexdigest()[:12]
                initial = payload.model_copy(
                    update={
                        "expected_revision": 1,
                        "request_id": f"{request.request_id[:70]}-obs-{digest}",
                    }
                )
            receipt = sessions.create(session, request.request_id, initial)
            committed_direct_revision.set((receipt.session_id, receipt.revision))
            activation = StatusChange(
                expected_revision=receipt.revision,
                request_id=f"{request.request_id[:88]}-activate",
                status="active",
                rationale="Begin the explicitly authorized exploration.",
            )
            receipt = sessions.change_status(receipt.session_id, activation)
            committed_direct_revision.set((receipt.session_id, receipt.revision))
            summary = sessions.show(receipt.session_id)
            created = sessions.snapshot(receipt.session_id).session
            manifest = created.authorization_manifest
            return StartResponse(
                session_id=receipt.session_id,
                revision=summary.revision,
                status=summary.status,
                resumed=False,
                authorization_digest=manifest.digest if manifest else None,
                **_target_references(created.scope),
                guidance=(
                    "The charter and scope are fixed. Missing scope information never grants access.",
                    f"Use explore_next with expected_revision={summary.revision} to add observations; set each observation target to a targets[].id or its exact label.",
                    "Candidate procedures are suggestions; verify each oracle and preserve evidence.",
                    "Use record_outcomes once for a batch, then finish_exploration to checkpoint and report.",
                ),
            )

    @app.tool(annotations=WRITE)
    def explore_next(request: ExploreNext) -> ExploreResponse:
        """Record observations, request recommendations/details, and optionally register ready work.

        ``register_candidates`` defaults to true for compatibility with the earlier
        workflow. Set it false when the call should recommend only. Observation writes
        always require the current expected revision and a stable request ID. Set
        ``response_profile`` to ``compact`` for a bounded shortlist; selected detail
        and spontaneous-registration responses remain complete.
        """
        with configured("explore_next") as sessions:
            initial_revision = sessions.show(request.session_id).revision
            if (
                request.observations is None
                and request.discovery is None
                and request.expected_revision is not None
                and request.expected_revision != initial_revision
            ):
                raise SessionError(
                    "revision_conflict",
                    f"Expected revision {request.expected_revision}, but the current revision is {initial_revision}; refresh and rebuild the request.",
                    expected_revision=request.expected_revision,
                    current_revision=initial_revision,
                    state_changed=False,
                )
            if request.observations is not None:
                if request.discovery is not None:
                    raise SessionError(
                        "invalid_discovery",
                        "Save observations first, then register the discovery using their returned stable IDs.",
                    )
                header = sessions.snapshot(request.session_id).session
                payload = _observations(request.observations, header.scope)
                known_observation_ids = {
                    item.id
                    for item in sessions.observation_snapshot(
                        request.session_id
                    ).observations
                }
                batch_keys = {
                    item.key for item in payload.observations if item.key is not None
                }
                for relationship in payload.relationships:
                    if (
                        not relationship.observation_keys
                        and not relationship.observation_ids
                        and relationship.provenance != "inferred"
                    ):
                        raise SessionError(
                            "relationship_evidence_required",
                            "This relationship provenance requires evidence references. Cite observation_keys from this batch or observation_ids from this session; use inferred provenance with confidence only for an inference.",
                        )
                    if (
                        relationship.provenance == "inferred"
                        and relationship.confidence is None
                    ):
                        raise SessionError(
                            "relationship_confidence_required",
                            "Inferred relationships require an explicit low, medium, or high confidence value.",
                        )
                    if not set(relationship.observation_keys) <= batch_keys:
                        raise SessionError(
                            "invalid_relationship_reference",
                            "Relationship observation_keys must name observations in this batch. Use observation_ids for saved observations.",
                        )
                    if not set(relationship.observation_ids) <= known_observation_ids:
                        raise SessionError(
                            "invalid_relationship_reference",
                            "Relationship observation_ids must belong to this session. Retrieve recent observation_references and use one of those IDs.",
                        )
                payload = payload.model_copy(
                    update={
                        "expected_revision": request.expected_revision,
                        "request_id": request.request_id,
                    }
                )
                receipt = sessions.record_observations(request.session_id, payload)
                revision = receipt.revision
                committed_observation_revision.set((str(request.session_id), revision))
            else:
                revision = sessions.show(request.session_id).revision
            discovery_investigation_id = None
            if request.discovery is not None:
                discovery_bundle = sessions.snapshot(request.session_id)
                discovery = request.discovery
                if discovery_bundle.session.authorization_manifest is None:
                    raise SessionError(
                        "authorization_provenance_missing",
                        "Spontaneous registration needs a persisted authorization manifest. Recover the original scope or create a new explicitly authorized session.",
                    )
                try:
                    target_id = (
                        TargetResolver(discovery_bundle.session.scope)
                        .resolve(discovery.target, field="request.discovery.target")
                        .id
                    )
                except SessionError as error:
                    if error.code != "authorization_unknown_target":
                        raise
                    # Unknown targets keep the established policy diagnostic below.
                    target_id = _target_id(discovery.target)
                surface = Surface(
                    target=target_id,
                    component=_canonical(discovery.component, "components"),
                    operation=_canonical(discovery.operation, "operations"),
                    condition=_canonical(discovery.condition, "conditions")
                    if discovery.condition
                    else None,
                )
                if not discovery_bundle.session.scope.permits(surface):
                    reason = authorization_diagnostic(
                        discovery_bundle.session.scope, surface
                    )
                    raise SessionError(
                        f"authorization_{reason or 'blocked'}",
                        f"Discovery registration is blocked by the persisted authorization policy ({reason or 'surface_not_permitted'}). Adjust scope only through explicit authorization; observations cannot grant access.",
                    )
                _, evidence = discovery_grounding(
                    discovery_bundle,
                    discovery.observation_ids,
                    discovery.evidence,
                    "request.discovery",
                    surface,
                )
                known_surfaces = surfaces(
                    discovery_bundle.session.scope,
                    discovery_bundle.contexts[-1].context,
                    discovery_bundle.observations,
                )
                current_surface = known_surfaces.get(opportunity_id(surface))
                if current_surface is None:
                    raise SessionError(
                        "opportunity_not_found",
                        "The authorized surface is not represented by a current opportunity. Record an in-scope observation before registration.",
                    )
                discovery_record = SpontaneousDiscovery(
                    observation_ids=discovery.observation_ids,
                    observed_inconsistency=discovery.observed_inconsistency,
                    expected_behavior=discovery.expected_behavior,
                    expected_source=discovery.expected_source,
                    actual_behavior=discovery.actual_behavior,
                    evidence=evidence,
                    confidence=discovery.confidence,
                    uncertainty=discovery.uncertainty,
                    reproduction=discovery.reproduction,
                )
                assert request.request_id is not None
                token = hashlib.sha256(request.request_id.encode()).hexdigest()[:32]
                registration = RegisterInvestigation(
                    expected_revision=request.expected_revision or initial_revision,
                    request_id=f"workflow-discovery-{token}",
                    action="register",
                    investigation=InvestigationSpec(
                        opportunity_id=opportunity_id(current_surface),
                        hypothesis=discovery.observed_inconsistency,
                        oracle=discovery.expected_behavior,
                        oracle_source=discovery.expected_source,
                        spontaneous_discovery=discovery_record,
                    ),
                )
                receipt = sessions.manage_investigation(
                    request.session_id, registration
                )
                owned_revision = receipt.revision
                discovery_investigation_id = receipt.entity_id
                assert discovery_investigation_id is not None
                committed_discovery.set(
                    (str(request.session_id), discovery_investigation_id)
                )
                current = next(
                    item
                    for item in sessions.snapshot(request.session_id).investigations
                    if item.id == discovery_investigation_id
                )
                if current.status == "planned":
                    start_revision = sessions.show(request.session_id).revision
                    sessions.manage_investigation(
                        request.session_id,
                        ProgressInvestigation(
                            expected_revision=start_revision,
                            request_id=f"workflow-discovery-start-{token}",
                            action="progress",
                            investigation_id=current.id,
                            status="in_progress",
                            rationale="Start validation of an authorized spontaneous discovery.",
                        ),
                    )
                    owned_revision = sessions.show(request.session_id).revision
                revision = owned_revision
                summary = sessions.observation_summary(request.session_id, limit=12)
                observation_count = summary["observation_count"]
                relationship_count = summary["relationship_count"]
                recent_observations = summary["recent_observations"]
                assert isinstance(observation_count, int)
                assert isinstance(relationship_count, int)
                assert isinstance(recent_observations, tuple)
                response = ExploreResponse(
                    session_id=request.session_id,
                    revision=sessions.show(request.session_id).revision,
                    planning_revision=sessions.show(request.session_id).revision,
                    lifecycle_state=sessions.show(request.session_id).status,
                    observation_count=observation_count,
                    relationship_count=relationship_count,
                    candidates=(),
                    discovery_investigation_id=discovery_investigation_id,
                    observation_references=tuple(
                        ObservationReference.model_validate(item)
                        for item in recent_observations
                    ),
                    next_action=(
                        "Reproduce the recorded inconsistency against its saved oracle, then submit the actual result through record_outcomes. Registration is not a confirmed finding."
                    ),
                )
                return (
                    _compact_explore_response(
                        response, request, sessions, discovery_bundle
                    )
                    if request.response_profile == "compact"
                    else response
                )
            planned = recommendation.candidate_plan(
                hypothesis_planner,
                sessions,
                request.session_id,
                focus=request.focus,
                exclude=request.known_candidate_ids,
                detail=request.detail_candidate_id,
            )
            snapshot, plan, planning_bundle = (
                planned.snapshot,
                planned.plan,
                planned.bundle,
            )
            execution_budget = budget_for(planning_bundle, sessions.clock())
            if not (
                request.detail_candidate_id
                and any(
                    item.id == request.detail_candidate_id for item in plan.candidates
                )
            ):
                plan = recommendation.rank(
                    plan,
                    planning_bundle,
                    limit=request.remaining_budget,
                    remaining_interactions=(
                        None
                        if request.detail_candidate_id
                        else execution_budget.interactions.remaining
                    ),
                    focus=request.focus,
                    snapshot=snapshot,
                )
            planning_revision = plan.session_revision or revision
            if snapshot.session_revision != planning_revision:
                raise SessionError(
                    "revision_conflict",
                    f"The observation snapshot at revision {snapshot.session_revision} changed before planning at revision {planning_revision}; refresh and retry.",
                )
            actionable = tuple(
                item
                for item in plan.candidates
                if item.state in {"ready", "conditional", "context_discovery"}
            )
            detail = None
            if request.detail_candidate_id:
                detail = next(
                    (
                        item
                        for item in actionable
                        if item.id == request.detail_candidate_id
                    ),
                    None,
                )
                if detail is None:
                    if any(
                        item.id == request.detail_candidate_id
                        for item in plan.candidates
                    ):
                        code = "candidate_unavailable"
                        message = "The candidate is known to this plan but is not currently available for detail. Refresh the shortlist and use an actionable candidate ID."
                    elif any(
                        request.detail_candidate_id in item.candidate_ids
                        for item in planning_bundle.investigations
                    ):
                        code = "candidate_obsolete"
                        message = "This candidate belongs to an earlier planning context and its full detail is no longer recoverable. Request a fresh shortlist at the current revision."
                    else:
                        code = "candidate_unknown"
                        message = "No candidate with this ID is known in the current session. Copy a candidate ID returned by this session's current explore_next response."
                    raise SessionError(
                        code,
                        message,
                    )
            # An automatic shortlist must not fill the last slot and then
            # fail halfway through registering its remaining candidates.
            limit = request.remaining_budget
            if request.register_candidates:
                limit = min(limit, planning_bundle.registration_slots)
            selected = () if detail else actionable[:limit]
            latest = sessions.snapshot(request.session_id)
            owned_revision = sessions.show(request.session_id).revision
            if owned_revision != planning_revision:
                raise SessionError(
                    "revision_conflict",
                    f"The session changed from revision {planning_revision} to {owned_revision} while planning. Retry with a fresh shortlist.",
                )
            registered: dict[str, tuple[InvestigationID, str, str | None]] = {}
            registration_budget_available = all(
                meter.remaining is None or meter.remaining > 0
                for meter in (
                    execution_budget.investigations,
                    execution_budget.hypotheses,
                    execution_budget.active_seconds,
                    execution_budget.interactions,
                )
            )
            for candidate in selected if request.register_candidates else ():
                if not registration_budget_available:
                    break
                if candidate.state != "ready":
                    continue
                if sessions.show(request.session_id).revision != owned_revision:
                    raise SessionError(
                        "revision_conflict",
                        "The session changed while candidates were being registered. Refresh before retrying.",
                    )
                candidate_surface = _candidate_surface(
                    candidate,
                    snapshot,
                    latest.session.scope,
                    latest.contexts[-1].context.surfaces,
                )
                if candidate_surface is None:
                    continue
                existing = next(
                    (
                        item
                        for item in latest.investigations
                        if candidate.id in item.candidate_ids
                        or _related_spontaneous_investigation(
                            candidate, candidate_surface, (item,)
                        )
                        is not None
                    ),
                    None,
                )
                investigation_id = existing.id if existing is not None else None
                if (
                    existing is not None
                    and existing.spec.spontaneous_discovery is not None
                    and candidate.id not in existing.candidate_ids
                ):
                    alias_receipt = sessions.associate_candidate(
                        request.session_id,
                        AssociateCandidate(
                            expected_revision=owned_revision,
                            request_id=f"workflow-alias-{candidate.id[4:]}",
                            investigation_id=existing.id,
                            candidate_id=candidate.id,
                        ),
                    )
                    owned_revision = alias_receipt.revision
                    committed_candidate_alias.set(
                        (
                            request.session_id,
                            existing.id,
                            candidate.id,
                            alias_receipt.revision,
                        )
                    )
                    latest = sessions.snapshot(request.session_id)
                    existing = next(
                        item
                        for item in latest.investigations
                        if item.id == investigation_id
                    )
                if existing is None:
                    source_ids = candidate.observation_ids
                    source_ref = (
                        "stated_requirement:" + ",".join(source_ids)
                        if candidate.oracle_provenance == "stated_requirement"
                        else None
                    )
                    registration = RegisterInvestigation(
                        expected_revision=owned_revision,
                        request_id=f"workflow-register-{candidate.id[4:]}",
                        action="register",
                        investigation=InvestigationSpec(
                            opportunity_id=opportunity_id(candidate_surface),
                            hypothesis=candidate.objective,
                            source=HypothesisSource(
                                kind="generated",
                                hypothesis_id=candidate.id,
                                knowledge_ids=(
                                    *candidate.pattern_ids,
                                    *candidate.heuristic_guidance,
                                )[:12],
                                catalog_fingerprint=latest.session.catalog_fingerprint,
                            ),
                            oracle=candidate.oracle,
                            oracle_source=source_ref,
                            preconditions=candidate.prerequisites[:8],
                            cost=candidate.effort,
                            planned_variations=tuple(
                                PlannedVariation(
                                    id=variation.id,
                                    kind=variation.kind,
                                    dimensions=variation.observation_dimensions,
                                )
                                for variation in candidate.variations.cases
                            ),
                            parent_candidate_id=(
                                candidate.parent_candidate_id or candidate.id
                            ),
                            planned_relationship_ids=candidate.relationship_ids,
                        ),
                    )
                    receipt = sessions.manage_investigation(
                        request.session_id, registration
                    )
                    owned_revision = receipt.revision
                    investigation_id = receipt.entity_id
                    assert investigation_id is not None
                    committed_candidate_registration.set(
                        (
                            request.session_id,
                            investigation_id,
                            candidate.id,
                            receipt.revision,
                        )
                    )
                    latest = sessions.snapshot(request.session_id)
                    existing = next(
                        (
                            item
                            for item in latest.investigations
                            if item.id == investigation_id
                        ),
                        None,
                    )
                if existing is not None and existing.status == "planned":
                    if sessions.show(request.session_id).revision != owned_revision:
                        raise SessionError(
                            "revision_conflict",
                            "The session changed before a candidate could be started. Refresh before retrying.",
                        )
                    progress_receipt = sessions.manage_investigation(
                        request.session_id,
                        ProgressInvestigation(
                            expected_revision=owned_revision,
                            request_id=f"workflow-start-{candidate.id[4:]}",
                            action="progress",
                            investigation_id=existing.id,
                            status="in_progress",
                            rationale="Start the ready candidate within its recorded authorized opportunity.",
                        ),
                    )
                    owned_revision = progress_receipt.revision
                    committed_candidate_registration.set(
                        (
                            request.session_id,
                            existing.id,
                            candidate.id,
                            progress_receipt.revision,
                        )
                    )
                    investigation_id = existing.id
                elif existing is not None:
                    investigation_id = existing.id
                if investigation_id is not None:
                    latest = sessions.snapshot(request.session_id)
                    registered_item = next(
                        item
                        for item in latest.investigations
                        if item.id == investigation_id
                    )
                    registered[candidate.id] = (
                        investigation_id,
                        registered_item.status,
                        registered_item.spec.oracle_source,
                    )
            observation_summary = sessions.observation_summary(
                request.session_id, limit=12
            )
            observation_count = observation_summary["observation_count"]
            relationship_count = observation_summary["relationship_count"]
            recent_observations = observation_summary["recent_observations"]
            assert isinstance(observation_count, int)
            assert isinstance(relationship_count, int)
            assert isinstance(recent_observations, tuple)
            references = tuple(
                ObservationReference.model_validate(item)
                for item in recent_observations
            )
            if detail is not None:
                detail_investigation = next(
                    (
                        item
                        for item in sessions.snapshot(request.session_id).investigations
                        if detail.id in item.candidate_ids
                    ),
                    None,
                )
                detail_investigation_id = (
                    detail_investigation.id if detail_investigation else None
                )
                detail_oracle_source = (
                    detail_investigation.spec.oracle_source
                    if detail_investigation
                    else None
                )
            else:
                detail_investigation_id = None
                detail_oracle_source = None
            final_revision = sessions.show(request.session_id).revision
            if final_revision != owned_revision:
                raise SessionError(
                    "revision_conflict",
                    "The session changed after planning. Refresh and request a new shortlist.",
                )
            current_budget = budget_for(latest, sessions.clock())
            current_lifecycle = lifecycle_for(
                latest, coverage_for(latest), current_budget
            )
            diagnostics = (
                set(plan.diagnostics) if not selected and not detail else set()
            )
            if not selected and not detail and not registration_budget_available:
                diagnostics.add("budget_restrictions")
            response = ExploreResponse(
                session_id=request.session_id,
                revision=final_revision,
                planning_diagnostics=tuple(sorted(diagnostics)),
                planning_revision=planning_revision,
                lifecycle_state=latest.session.status,
                observation_count=observation_count,
                relationship_count=relationship_count,
                candidates=()
                if detail
                else tuple(
                    _brief(
                        item,
                        *registered.get(item.id, (None, None, None)),
                    )
                    for item in selected
                ),
                detail=detail,
                detail_investigation_id=detail_investigation_id,
                detail_oracle_source=detail_oracle_source,
                discovery_investigation_id=discovery_investigation_id,
                observation_references=references,
                discovery_guidance=(
                    *(
                        (
                            "Observe and map the existing authorized targets before requesting another shortlist. Record a newly observed component only when that target has discover_components=true; a new target or operation requires explicit authorization.",
                        )
                        if (
                            latest.session.status == "active"
                            and not detail
                            and len(actionable) < request.remaining_budget
                            and current_lifecycle.functional_discovery == "incomplete"
                            and _has_remaining_execution_budget(current_budget)
                        )
                        else ()
                    ),
                    *(
                        _PLAN_GUIDANCE[code]
                        for code in _PLAN_GUIDANCE
                        if latest.session.status == "active"
                        and code in diagnostics
                        and (
                            code == "budget_restrictions"
                            or _has_remaining_execution_budget(current_budget)
                        )
                    ),
                )[:3],
                next_action=(
                    "Start a new session with explicit authorization before continuing exploration."
                    if latest.session.status in {"completed", "cancelled"}
                    else "Resolve the blocking condition and reactivate the session before continuing."
                    if latest.session.status == "blocked"
                    else "Activate or resume the session before continuing exploration."
                    if latest.session.status in {"created", "paused"}
                    else "Inspect the requested candidate procedure, then record its outcome."
                    if detail
                    else "Investigation capacity reached. Finish existing work or close the session."
                    if not latest.registration_slots
                    else "Review the suggestions; no investigation was registered. Set register_candidates=true on an authorized workflow call if registration is intended."
                    if not request.register_candidates
                    else (
                        "The declared investigation budget is reached; review these suggestions and authorize more work only if appropriate."
                        if not registration_budget_available
                        else "Investigate a shortlist item within the charter; report new observations or outcomes next."
                    )
                ),
            )
            return (
                _compact_explore_response(response, request, sessions, latest)
                if request.response_profile == "compact"
                else response
            )

    @app.tool(annotations=WRITE)
    def record_outcomes(request: OutcomeBatchInput) -> OutcomeReceipt:
        """Record an atomic batch for in-progress persisted investigations. Prefer each returned investigation_id; use a candidate_id only when that same-session candidate says outcome_eligible=true. Copy a saved oracle_source literally for confirmed findings."""
        with configured("record_outcomes") as sessions:
            data = RecordOutcomes(
                expected_revision=request.expected_revision,
                request_id=request.request_id,
                outcomes=request.outcomes,
            )
            receipt = sessions.record_outcomes(request.session_id, data)
            committed_direct_revision.set((receipt.session_id, receipt.revision))
            return OutcomeReceipt(
                session_id=receipt.session_id,
                revision=receipt.revision,
                recorded=receipt.recorded or len(data.outcomes),
                finding_ids=receipt.finding_ids,
                investigation_ids=receipt.investigation_ids,
            )

    @app.tool(annotations=WRITE)
    def finish_exploration(request: FinishExploration) -> FinishResponse:
        """Validate and checkpoint a session, returning paged unresolved work and findings."""
        with configured("finish_exploration") as sessions:
            snapshot = sessions.validate(request.session_id)
            summary = sessions.show(request.session_id)
            lifecycle = lifecycle_for(
                snapshot,
                coverage_for(snapshot),
                budget_for(snapshot, sessions.clock()),
            )
            known_gaps = lifecycle.known_gaps
            replayed_completion = False
            if (
                request.complete
                and summary.status == "completed"
                and summary.revision != request.expected_revision
            ):
                # Let SessionService replay an exact completion receipt before
                # the workflow applies its current-revision check.
                sessions.change_status(
                    request.session_id,
                    StatusChange(
                        expected_revision=request.expected_revision,
                        request_id=request.request_id,
                        status="completed",
                        rationale=request.rationale,
                    ),
                )
                summary = sessions.show(request.session_id)
                replayed_completion = True
            if (
                summary.revision != request.expected_revision
                and not replayed_completion
            ):
                raise SessionError(
                    "revision_conflict",
                    f"Current session revision is {summary.revision}; refresh and retry intentionally.",
                    expected_revision=request.expected_revision,
                    current_revision=summary.revision,
                    state_changed=False,
                )
            unresolved_records = tuple(
                item for item in snapshot.investigations if item.status != "finished"
            )
            unresolved_work = bool(unresolved_records or known_gaps)
            completed = False
            if replayed_completion:
                revision = summary.revision
                completed = True
            elif request.complete and (
                not unresolved_work or request.acknowledge_unresolved
            ):
                if summary.status != "completed":
                    receipt = sessions.change_status(
                        request.session_id,
                        StatusChange(
                            expected_revision=request.expected_revision,
                            request_id=request.request_id,
                            status="completed",
                            rationale=request.rationale,
                        ),
                    )
                    committed_finish_revision.set(
                        (request.session_id, receipt.revision)
                    )
                    summary = sessions.show(request.session_id)
                    revision = receipt.revision
                else:
                    revision = summary.revision
                completed = True
            else:
                if summary.revision != request.expected_revision:
                    raise SessionError(
                        "revision_conflict",
                        f"Current session revision is {summary.revision}; refresh and retry.",
                        expected_revision=request.expected_revision,
                        current_revision=summary.revision,
                        state_changed=False,
                    )
                revision = summary.revision
            report = sessions.report(
                request.session_id,
                "compact",
                limit=request.limit,
                offset=request.offset,
            )
            if report.checkpoint.session.revision != revision:
                raise SessionError(
                    "revision_conflict",
                    f"The report checkpoint is at revision {report.checkpoint.session.revision}, expected {revision}; refresh and retry.",
                )
            unresolved = tuple(
                UnresolvedInvestigation(
                    investigation_id=item.id,
                    objective=item.spec.hypothesis,
                    status=item.status,
                    progress=item.progress_rationale,
                    partial_observations=item.partial_observations,
                )
                for item in unresolved_records[
                    request.offset : request.offset + request.limit
                ]
            )
            response = FinishResponse(
                session_id=request.session_id,
                revision=revision,
                status=summary.status,
                completed=completed,
                unresolved=unresolved,
                unresolved_has_more=len(unresolved_records)
                > request.offset + request.limit,
                unresolved_work_acknowledged=(
                    bool(request.acknowledge_unresolved and unresolved_work)
                ),
                acknowledged_gaps=(
                    known_gaps if request.acknowledge_unresolved else ()
                ),
                report=enrich_session_report(report, telemetry),
            )
            return response
