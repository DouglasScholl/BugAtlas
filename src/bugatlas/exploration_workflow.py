"""Compact MCP operations that compose existing session and planning services."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import cache
from typing import Annotated, Literal

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    model_validator,
)

from .adaptive_planning import adapt_plan, recover_registered_followup
from .context import ALIASES, Application, Query, slug
from .heuristic_engine import HeuristicEngine
from .hypothesis_models import HypothesisQuery
from .hypothesis_planner import (
    HypothesisPlanner,
    InvestigationCandidate,
    generate_session_hypotheses,
)
from .sessions.analysis import budget_for, opportunity_id
from .sessions.models import (
    Budget,
    CreateSession,
    HypothesisSource,
    InvestigationOutcome,
    InvestigationSpec,
    OutcomeReceipt,
    PlannedVariation,
    ProgressInvestigation,
    RecordOutcomes,
    RegisterInvestigation,
    SessionContext,
    SessionID,
    SessionReport,
    SessionScope,
    SessionStatus,
    StatusChange,
    Surface,
    Target,
    Text,
)
from .sessions.observations import (
    InputDimension,
    ObservationBatch,
    ObservationDraft,
    ObservationSnapshot,
    RelationshipDraft,
)
from .sessions.service import SessionService
from .sessions.store import SessionError

READ = ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
)
WRITE = ToolAnnotations(
    readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False
)
Term = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
SmallLimit = Annotated[int, Field(strict=True, ge=1, le=20)]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


class ScopeTarget(Contract):
    label: Term
    components: Annotated[tuple[Term, ...], Field(min_length=1, max_length=16)]
    operations: Annotated[tuple[Term, ...], Field(min_length=1, max_length=16)]
    conditions: Annotated[tuple[Term, ...], Field(max_length=16)] = ()
    opportunities: Annotated[tuple[OpportunityInput, ...], Field(max_length=30)] = ()
    discover_components: bool = False


class OpportunityInput(Contract):
    component: Term
    operation: Term
    condition: Term | None = None


class AuthorizedScope(Contract):
    environment: Term
    statement: Text = Field(
        description="Explicit user authorization for this test scope."
    )
    targets: Annotated[tuple[ScopeTarget, ...], Field(min_length=1, max_length=12)]
    excluded_targets: Annotated[tuple[Term, ...], Field(max_length=12)] = ()
    excluded_operations: Annotated[tuple[Term, ...], Field(max_length=16)] = ()
    excluded_conditions: Annotated[tuple[Term, ...], Field(max_length=16)] = ()
    restriction_resolution: (
        Literal["represented_by_structured_scope", "context_only"] | None
    ) = Field(
        default=None,
        description="Resolve restriction-like narrative explicitly; this records the caller's interpretation and does not prove human approval.",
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
    subject: Term
    detail: Text | None = None
    target: Term | None = Field(
        default=None, description="Authorized target label, when known."
    )
    component: Term | None = None
    condition: Term | None = None
    entity_id: Term | None = None
    parent_entity_id: Term | None = None
    attribute: Term | None = None
    operation: Term | None = None
    state: Term | None = None
    value: str | int | float | bool | None = None
    provenance: Literal[
        "observed",
        "stated_requirement",
        "inferred",
        "hypothesis",
        "unknown",
        "excluded",
    ] = "observed"
    confidence: Literal["low", "medium", "high"] | None = None
    evidence: Annotated[tuple[Term, ...], Field(max_length=8)] = ()
    dimensions: Annotated[tuple[InputDimension, ...], Field(max_length=8)] = ()


class ObservationInput(Contract):
    observations: Annotated[
        tuple[WorkflowObservation, ...], Field(min_length=1, max_length=30)
    ]
    relationships: Annotated[tuple[RelationshipDraft, ...], Field(max_length=50)] = ()


class StartExploration(Contract):
    mode: Literal["start", "resume"] = "start"
    objective: Text | None = None
    scope: AuthorizedScope | None = None
    budget: Budget = Field(default_factory=Budget)
    context_summary: Text | None = None
    initial_observations: ObservationInput | None = None
    request_id: (
        Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")]
        | None
    ) = None
    resume_session_id: SessionID | None = None
    expected_authorization_digest: (
        Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")] | None
    ) = None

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


class StartResponse(Contract):
    session_id: SessionID
    revision: int
    status: SessionStatus
    resumed: bool
    authorization_digest: str | None = None
    guidance: tuple[str, ...]


class ExploreNext(Contract):
    session_id: SessionID
    expected_revision: int | None = Field(default=None, ge=1, le=501)
    request_id: (
        Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$")]
        | None
    ) = None
    observations: ObservationInput | None = None
    focus: Text | None = None
    remaining_budget: SmallLimit = 3
    detail_candidate_id: (
        Annotated[str, StringConstraints(pattern=r"^HYP-[0-9a-f]{24}$")] | None
    ) = None

    @model_validator(mode="after")
    def write_revision(self) -> ExploreNext:
        if self.observations is not None and (
            self.expected_revision is None or self.request_id is None
        ):
            raise ValueError(
                "Observation writes require expected_revision and request_id; retry with the same request_id."
            )
        if self.observations is None and self.request_id is not None:
            raise ValueError("Omit request_id when no observation batch is supplied.")
        return self


class CandidateBrief(Contract):
    id: str
    strategy: str
    investigation_id: str | None = None
    state: str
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


class ExploreResponse(Contract):
    session_id: SessionID
    revision: int
    planning_revision: int
    observation_count: int
    relationship_count: int
    candidates: tuple[CandidateBrief, ...]
    detail: InvestigationCandidate | None = None
    detail_investigation_id: str | None = None
    next_action: str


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
    report: SessionReport


class UnresolvedInvestigation(Contract):
    investigation_id: str
    objective: str
    status: str
    progress: str | None
    partial_observations: tuple[str, ...]


def _canonical(value: str, dimension: str) -> str:
    normalized = slug(value)
    normalized = ALIASES.get(dimension, {}).get(normalized, normalized)
    decomposed = (
        unicodedata.normalize("NFKD", normalized).encode("ascii", "ignore").decode()
    )
    safe = re.sub(r"[^a-z0-9_]+", "_", decomposed).strip("_")
    return safe[:64] or "unknown"


def _target_id(label: str) -> str:
    digest = hashlib.sha256(slug(label).encode()).hexdigest()[:12]
    return f"target_{digest}"


def _has_restriction_language(value: str) -> bool:
    """Flag obvious restriction wording for caller resolution; never parse it as policy."""
    return (
        re.search(
            r"\b(?:do\s+not|don't|must\s+not|never|only|except|exclud(?:e|es|ed|ing)|without|outside|restricted\s+to|prohibit(?:ed)?|forbid(?:den)?)\b",
            value,
            re.IGNORECASE,
        )
        is not None
    )


def _has_direct_prohibition(value: str) -> bool:
    return (
        re.search(
            r"\b(?:do\s+not|don't|must\s+not|should\s+not|never|no|cannot|can't|prohibit(?:ed)?|forbid(?:den)?)\b",
            value,
            re.IGNORECASE,
        )
        is not None
    )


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
        )
        for item in value.targets
    )
    if len({item.id for item in targets}) != len(targets):
        raise SessionError(
            "invalid_scope", "Target labels must be distinct after normalization."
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
            if condition is not None and condition not in target.conditions:
                raise SessionError(
                    "invalid_scope",
                    "Each opportunity condition must be explicitly listed for that target.",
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


def _observations(value: ObservationInput, scope: SessionScope) -> ObservationBatch:
    target_by_label = {slug(item.label): item.id for item in scope.targets}
    target_by_id = {item.id: item for item in scope.targets}
    records: list[ObservationDraft] = []
    for item in value.observations:
        if item.target and slug(item.target) not in target_by_label:
            raise SessionError(
                "authorization_unknown_target",
                "The target is not in the authorized session scope. Recover the original authorization or obtain explicit authorization before adding a target.",
            )
        target_label = slug(item.target) if item.target else ""
        target = target_by_id.get(target_by_label.get(target_label, ""))
        operation = _canonical(item.operation, "operations") if item.operation else None
        if operation and operation in scope.excluded_operations:
            raise SessionError(
                "authorization_prohibited",
                "This operation is explicitly prohibited by the session scope. Preserve the prohibition and request explicit scope resolution from the authorizing person.",
            )
        if target and operation and operation not in target.operations:
            raise SessionError(
                "authorization_operation",
                "This operation is not authorized for the target. Recover the saved scope or obtain explicit authorization before expanding it.",
            )
        records.append(
            ObservationDraft(
                key=item.key,
                kind=item.kind,
                subject=item.subject,
                detail=item.detail,
                target=target_by_label.get(slug(item.target)) if item.target else None,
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
    candidate: InvestigationCandidate, investigation_id: str | None = None
) -> CandidateBrief:
    return CandidateBrief(
        id=candidate.id,
        strategy=candidate.strategy,
        investigation_id=investigation_id,
        state=candidate.state,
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
            record.observation.component,
            record.observation.operation,
            record.observation.condition,
        )
        for record in records
        if record.id in observation_ids
        and record.observation.target
        and record.observation.component
        and record.observation.operation
    }
    if len(triples) != 1:
        return None
    target, component, operation, condition = next(iter(triples))
    allowed = {
        item
        for item in (*session_scope.seeds, *context_surfaces)
        if session_scope.permits(item)
    }
    return next(
        (
            surface
            for surface in allowed
            if (surface.target, surface.component, surface.operation, surface.condition)
            == (target, component, operation, condition)
        ),
        None,
    )


def register_exploration_tools(
    app: FastMCP,
    factory: Callable[[], SessionService],
    engine: HeuristicEngine | None,
) -> None:
    service = cache(factory)
    hypothesis_planner = HypothesisPlanner(engine)

    @contextmanager
    def configured() -> Iterator[SessionService]:
        try:
            yield service()
        except SessionError as error:
            raise ToolError(f"{error.code}: {error}") from None
        except ValidationError as error:
            issues = error.errors(include_input=False)
            fields = ", ".join(
                f"{'.'.join(str(part) for part in issue.get('loc', ())) or 'arguments'}:{issue.get('type', 'invalid')}"
                for issue in issues[:6]
            )
            raise ToolError(
                f"invalid_exploration: Correct the reported fields ({fields}); see the current session revision before retrying."
            ) from None

    @app.tool(annotations=WRITE)
    def start_exploration(request: StartExploration) -> StartResponse:
        """Start with explicit authorized targets or explicitly resume a named session."""
        with configured() as sessions:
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
                    guidance=(
                        "Continue only within the saved charter and target scope.",
                        "A legacy session without a manifest must be resolved from its original scope before it can be resumed.",
                        "Call explore_next with the latest revision when recording new observations.",
                        "Use finish_exploration for checkpoint, gaps and final report.",
                    ),
                )
            assert request.objective and request.scope and request.request_id
            if _has_restriction_language(request.scope.statement) and (
                request.scope.restriction_resolution is None
            ):
                raise SessionError(
                    "authorization_ambiguous",
                    "The narrative contains restriction-like wording. Resolve its meaning in restriction_resolution and encode each prohibition in the structured exclusion fields before starting; do not remove a restriction to bypass this check.",
                )
            if _has_direct_prohibition(request.scope.statement) and (
                request.scope.restriction_resolution == "context_only"
                or not (
                    request.scope.excluded_targets
                    or request.scope.excluded_operations
                    or request.scope.excluded_conditions
                )
            ):
                raise SessionError(
                    "authorization_ambiguous",
                    "A direct narrative prohibition must remain preserved and also be represented in structured exclusions before starting.",
                )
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
                payload = _observations(request.initial_observations, scope)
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
            activation = StatusChange(
                expected_revision=receipt.revision,
                request_id=f"{request.request_id[:88]}-activate",
                status="active",
                rationale="Begin the explicitly authorized exploration.",
            )
            receipt = sessions.change_status(receipt.session_id, activation)
            summary = sessions.show(receipt.session_id)
            manifest = sessions.snapshot(
                receipt.session_id
            ).session.authorization_manifest
            return StartResponse(
                session_id=receipt.session_id,
                revision=summary.revision,
                status=summary.status,
                resumed=False,
                authorization_digest=manifest.digest if manifest else None,
                guidance=(
                    "The charter and scope are fixed. Missing scope information never grants access.",
                    "Use explore_next to add observations and request a shortlist of one to three candidates.",
                    "Candidate procedures are suggestions; verify each oracle and preserve evidence.",
                    "Use record_outcomes once for a batch, then finish_exploration to checkpoint and report.",
                ),
            )

    @app.tool(annotations=WRITE)
    def explore_next(request: ExploreNext) -> ExploreResponse:
        """Record an optional observation batch and return up to three grounded candidates."""
        with configured() as sessions:
            if request.observations is not None:
                header = sessions.snapshot(request.session_id).session
                payload = _observations(request.observations, header.scope)
                payload = payload.model_copy(
                    update={
                        "expected_revision": request.expected_revision,
                        "request_id": request.request_id,
                    }
                )
                receipt = sessions.record_observations(request.session_id, payload)
                revision = receipt.revision
            else:
                revision = sessions.show(request.session_id).revision
            snapshot = sessions.observation_snapshot(request.session_id)
            objective = request.focus or snapshot.charter
            query = HypothesisQuery(
                objective=objective,
                context=Query(
                    application=Application(description=snapshot.charter),
                    observations=tuple(
                        item.observation.detail or item.observation.subject
                        for item in snapshot.observations[-30:]
                    ),
                    text=request.focus or "",
                    limit=50,
                ),
                limit=50,
                max_candidates=200,
                max_generated=100,
                detail="detailed",
            )
            plan = generate_session_hypotheses(
                hypothesis_planner,
                sessions,
                request.session_id,
                query,
                budget=50,
            )
            planning_bundle = sessions.snapshot(request.session_id)
            execution_budget = budget_for(planning_bundle, sessions.clock())
            if request.detail_candidate_id and not any(
                item.id == request.detail_candidate_id for item in plan.candidates
            ):
                recovered = recover_registered_followup(
                    plan, planning_bundle, request.detail_candidate_id
                )
                if recovered is not None:
                    plan = plan.model_copy(update={"candidates": (recovered,)})
            if not (
                request.detail_candidate_id
                and any(
                    item.id == request.detail_candidate_id for item in plan.candidates
                )
            ):
                plan = adapt_plan(
                    plan,
                    planning_bundle,
                    candidate_limit=request.remaining_budget,
                    remaining_interactions=(
                        None
                        if request.detail_candidate_id
                        else execution_budget.interactions.remaining
                    ),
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
                    raise SessionError(
                        "candidate_not_found",
                        "That candidate is no longer available at the current observation revision; request a fresh shortlist.",
                    )
            selected = () if detail else actionable[: request.remaining_budget]
            latest = sessions.snapshot(request.session_id)
            owned_revision = sessions.show(request.session_id).revision
            if owned_revision != planning_revision:
                raise SessionError(
                    "revision_conflict",
                    f"The session changed from revision {planning_revision} to {owned_revision} while planning. Retry with a fresh shortlist.",
                )
            registered: dict[str, str] = {}
            registration_budget_available = all(
                meter.remaining is None or meter.remaining > 0
                for meter in (
                    execution_budget.investigations,
                    execution_budget.hypotheses,
                    execution_budget.active_seconds,
                    execution_budget.interactions,
                )
            )
            for candidate in selected:
                if not registration_budget_available:
                    break
                if candidate.state != "ready":
                    continue
                if sessions.show(request.session_id).revision != owned_revision:
                    raise SessionError(
                        "revision_conflict",
                        "The session changed while candidates were being registered. Refresh before retrying.",
                    )
                surface = _candidate_surface(
                    candidate,
                    snapshot,
                    latest.session.scope,
                    latest.contexts[-1].context.surfaces,
                )
                if surface is None:
                    continue
                existing = next(
                    (
                        item
                        for item in latest.investigations
                        if item.spec.source.hypothesis_id == candidate.id
                    ),
                    None,
                )
                investigation_id = existing.id if existing is not None else None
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
                            opportunity_id=opportunity_id(surface),
                            hypothesis=candidate.objective,
                            source=HypothesisSource(
                                kind="generated",
                                hypothesis_id=candidate.id,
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
                    sessions.manage_investigation(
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
                    owned_revision = sessions.show(request.session_id).revision
                    investigation_id = existing.id
                elif existing is not None:
                    investigation_id = existing.id
                if investigation_id is not None:
                    registered[candidate.id] = investigation_id
                    latest = sessions.snapshot(request.session_id)
            observation_summary = sessions.observation_summary(
                request.session_id, limit=0
            )
            observation_count = observation_summary["observation_count"]
            relationship_count = observation_summary["relationship_count"]
            assert isinstance(observation_count, int)
            assert isinstance(relationship_count, int)
            if detail is not None:
                detail_investigation = next(
                    (
                        item
                        for item in sessions.snapshot(request.session_id).investigations
                        if item.spec.source.hypothesis_id == detail.id
                    ),
                    None,
                )
                detail_investigation_id = (
                    detail_investigation.id if detail_investigation else None
                )
            else:
                detail_investigation_id = None
            final_revision = sessions.show(request.session_id).revision
            if final_revision != owned_revision:
                raise SessionError(
                    "revision_conflict",
                    "The session changed after planning. Refresh and request a new shortlist.",
                )
            return ExploreResponse(
                session_id=request.session_id,
                revision=final_revision,
                planning_revision=planning_revision,
                observation_count=observation_count,
                relationship_count=relationship_count,
                candidates=()
                if detail
                else tuple(_brief(item, registered.get(item.id)) for item in selected),
                detail=detail,
                detail_investigation_id=detail_investigation_id,
                next_action=(
                    "Inspect the requested candidate procedure, then record its outcome."
                    if detail
                    else (
                        "The declared investigation budget is reached; review these suggestions and authorize more work only if appropriate."
                        if not registration_budget_available
                        else "Investigate a shortlist item within the charter; report new observations or outcomes next."
                    )
                ),
            )

    @app.tool(annotations=WRITE)
    def record_outcomes(request: OutcomeBatchInput) -> OutcomeReceipt:
        """Persist up to twenty outcomes, evidence, variations and effort in one revision."""
        with configured() as sessions:
            data = RecordOutcomes(
                expected_revision=request.expected_revision,
                request_id=request.request_id,
                outcomes=request.outcomes,
            )
            receipt = sessions.record_outcomes(request.session_id, data)
            return OutcomeReceipt(
                session_id=receipt.session_id,
                revision=receipt.revision,
                recorded=receipt.recorded or len(data.outcomes),
                finding_ids=receipt.finding_ids,
            )

    @app.tool(annotations=WRITE)
    def finish_exploration(request: FinishExploration) -> FinishResponse:
        """Validate and checkpoint a session, returning paged unresolved work and findings."""
        with configured() as sessions:
            snapshot = sessions.validate(request.session_id)
            summary = sessions.show(request.session_id)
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
                )
            unresolved_records = tuple(
                item for item in snapshot.investigations if item.status != "finished"
            )
            completed = False
            if replayed_completion:
                revision = summary.revision
                completed = True
            elif request.complete and (
                not unresolved_records or request.acknowledge_unresolved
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
            return FinishResponse(
                session_id=request.session_id,
                revision=revision,
                status=summary.status,
                completed=completed,
                unresolved=unresolved,
                unresolved_has_more=len(unresolved_records)
                > request.offset + request.limit,
                report=report,
            )
