"""Transactional exploration sessions shared by CLI and MCP."""

import hashlib
import json
import re
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import ValidationError

from ..context import clean, slug
from ..heuristic_engine import HeuristicEngine
from ..retrieval import Retrieval
from .analysis import (
    ESTIMATED_INTERACTIONS,
    TERMINAL,
    budget_for,
    coverage_for,
    elapsed,
    lifecycle_for,
    opportunity_id,
    recommend,
    surfaces,
)
from .models import (
    Activity,
    ActivityOutcome,
    AssociateCandidate,
    AuthorizationManifest,
    BudgetStatus,
    Checkpoint,
    ContextChange,
    ContextVersion,
    Coverage,
    CreateSession,
    Detail,
    EventKind,
    Evidence,
    Finding,
    FindingReport,
    FindingSummary,
    FindingWrite,
    Header,
    Investigation,
    InvestigationOutcome,
    InvestigationSpec,
    InvestigationStatus,
    InvestigationSummary,
    ManageInvestigation,
    ProgressInvestigation,
    Receipt,
    Recommendation,
    RecordOutcomes,
    RegisterInvestigation,
    ReportInteractions,
    RequestID,
    SessionContext,
    SessionExport,
    SessionReport,
    SessionScope,
    SessionStatus,
    SessionSummary,
    SpontaneousDiscovery,
    StatusChange,
    Surface,
    SurfaceScopeNote,
    Target,
    TestResult,
    Write,
    authorization_diagnostic,
    authorization_digest,
    scope_authorization_conflicts,
    surface_key,
)
from .observations import (
    ENTITY_LINK_DESCRIPTION,
    Observation,
    ObservationBatch,
    ObservationDraft,
    ObservationSnapshot,
    Provenance,
    Relationship,
    RelationshipDraft,
    observation_fingerprint,
    relationship_fingerprint,
    stable_id,
)
from .references import canonical_term, resolve_surface
from .store import (
    SessionError,
    SessionStore,
    get_header,
    insert_activity,
    insert_context,
    insert_finding,
    insert_investigation,
    load_session,
    store_session,
)

MAX_EXPORT_BYTES = 4 * 1024 * 1024
MAX_OBSERVATIONS = 1200
MAX_RELATIONSHIPS = 1200
SESSION_TRANSITIONS: dict[SessionStatus, set[SessionStatus]] = {
    "created": {"active", "cancelled"},
    "active": {"paused", "blocked", "completed", "cancelled"},
    "paused": {"active", "blocked", "completed", "cancelled"},
    "blocked": {"active", "paused", "completed", "cancelled"},
    "completed": set(),
    "cancelled": set(),
}
INVESTIGATION_TRANSITIONS: dict[InvestigationStatus, set[InvestigationStatus]] = {
    "planned": {"in_progress", "blocked", "deferred"},
    "in_progress": {"blocked", "deferred"},
    "blocked": {"planned", "in_progress", "deferred"},
    "deferred": {"planned", "in_progress", "blocked"},
    "finished": set(),
}
Mutation = Callable[
    [sqlite3.Connection, SessionExport, datetime],
    tuple[dict[str, object], str | None, str | None],
]


@dataclass(frozen=True)
class RoutineChange:
    """What a routine write recorded, for its activity entry and receipt."""

    note: str
    outcomes: tuple[ActivityOutcome, ...] = ()
    finding_ids: tuple[str, ...] = ()
    # Investigations registered and started before the outcome activity, each
    # with an optional repeat rationale; each one takes two revisions.
    registered: tuple[tuple[str, str | None], ...] = ()


RoutineMutation = Callable[
    [sqlite3.Connection, SessionExport, datetime, int], RoutineChange
]


def utc_now() -> datetime:
    return datetime.now(UTC)


def _id(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex}"


def _digest(value: object) -> str:
    payload = json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode()
    return hashlib.sha256(payload).hexdigest()


def _has_restriction_language(value: str) -> bool:
    """Flag obvious restriction prose for resolution without executing it as policy."""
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


def investigation_identity(
    spec: InvestigationSpec, surface: Surface, context_revision: int
) -> str:
    source = spec.source
    hypothesis = source.hypothesis_id or (source.pattern_id, clean(spec.hypothesis))
    return _digest(
        (
            hypothesis,
            surface.target,
            surface.component,
            surface.operation,
            surface.condition,
            context_revision,
        )
    )


def _summary(header: Header) -> SessionSummary:
    return SessionSummary(
        id=header.id,
        revision=header.revision,
        context_revision=header.context_revision,
        status=header.status,
        objective=header.objective,
        updated_at=header.updated_at,
    )


def _find_investigation(bundle: SessionExport, investigation_id: str) -> Investigation:
    for item in bundle.investigations:
        if item.id == investigation_id:
            return item
    raise SessionError(
        "investigation_not_found", "Use an investigation from this session."
    )


def _merge_evidence(
    existing: tuple[Evidence, ...], incoming: tuple[Evidence, ...]
) -> tuple[Evidence, ...]:
    """Merge by opaque handle without exceeding the persisted evidence contract."""
    merged = tuple({note.reference: note for note in (*existing, *incoming)}.values())
    if len(merged) > 8:
        raise SessionError(
            "invalid_result",
            "Investigation evidence is limited to eight distinct handles; keep the most relevant references.",
        )
    return merged


def _row_conditions(target: Target | None, component: str) -> str:
    """What a refusal says about conditions that differ by component."""
    assert target is not None
    own = [item for owner, item in target.row_conditions if owner == component]
    if component in target.row_condition_discovery:
        own.append("any observed")
    return f" (conditions: {', '.join(own[:8]) or 'none'})"


def _observation_in_scope(scope: SessionScope, draft: ObservationDraft) -> bool:
    """Check supplied target, component, operation and condition against the charter."""
    targets = {target.id: target for target in scope.targets}
    target = targets.get(draft.target or "")
    operation = slug(draft.operation) if draft.operation else None
    component = slug(draft.component) if draft.component else None
    condition = slug(draft.condition) if draft.condition else None
    has_scope_anchor = any(
        value is not None for value in (component, operation, condition)
    )
    in_scope = (
        (
            target is not None
            and (component is None or target.permits_component(component))
            and (operation is None or target.permits_operation(component, operation))
            and target.permits_condition(component, condition)
        )
        if draft.target
        else any(
            (component is None or candidate.permits_component(component))
            and (operation is None or candidate.permits_operation(component, operation))
            and candidate.permits_condition(component, condition)
            for candidate in scope.targets
        )
    )
    return not (
        ((draft.target is not None or has_scope_anchor) and not in_scope)
        or (draft.target is not None and draft.target in scope.excluded_targets)
        or (operation is not None and operation in scope.excluded_operations)
        or (condition is not None and condition in scope.excluded_conditions)
    )


_EVIDENCE_HANDLE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")


def _executed(item: ObservationDraft) -> bool:
    return item.provenance == "observed" and item.capability_status in {
        None,
        "observed",
    }


def verified_absence(item: ObservationDraft) -> bool:
    """A named record looked for on a named surface and not found.

    ``absent`` alone still means a capability the application lacks. Only an
    observed absence that names the entity, target, component and operation is
    the result of an interaction (a reload, a search, a selector opened) and may
    be cited like one. A load failure, a missing permission or a search that was
    not made is not recorded this way, so it cannot become evidence of absence.
    """
    return bool(
        item.provenance == "observed"
        and item.capability_status == "absent"
        and item.entity_id
        and item.target
        and item.component
        and item.operation
    )


def _interaction(item: ObservationDraft) -> bool:
    return _executed(item) or verified_absence(item)


def discovery_grounding(
    bundle: SessionExport,
    observation_ids: tuple[str, ...],
    evidence: tuple[str, ...],
    field: str,
    surface: Surface | None = None,
    declared: tuple[str, ...] = (),
) -> tuple[Surface, tuple[str, ...]]:
    """Check an executed primary surface and explicitly linked supporting reads.

    A second authorized surface requires an observed link to the primary
    observation, or a matching entity within the same target. Without ``surface`` the first cited
    observation defines it. Evidence handles must already be attached to the
    cited executed observations; when none are supplied, those attached
    handles are reused instead of being copied by the caller. ``declared`` are
    the handles of the outcome that cites the discovery: when the cited
    observations carry none, they are accepted instead, since the observations
    already pin the surface; saved observations are never rewritten.
    """
    by_id = {record.id: record for record in bundle.observations}
    cited: list[tuple[str, ObservationDraft]] = []
    for index, observation_id in enumerate(observation_ids):
        record = by_id.get(observation_id)
        if record is None:
            raise SessionError(
                "observation_not_found",
                "Use saved observation IDs from this session.",
                field=f"{field}.observation_ids.{index}",
            )
        cited.append(
            (observation_id, Observation.model_validate(record.document).observation)
        )

    def key(value: str | None, dimension: str) -> str | None:
        return canonical_term(value, dimension) if value else None

    if surface is None:
        anchor = cited[0][1]
        if not (anchor.target and anchor.component and anchor.operation):
            raise SessionError(
                "invalid_discovery_evidence",
                "The first cited observation must name a target, component and operation.",
                field=f"{field}.observation_ids.0",
            )
        surface = Surface(
            target=anchor.target,
            component=anchor.component,
            operation=anchor.operation,
            condition=anchor.condition,
        )
    coordinates = (
        surface.target,
        key(surface.component, "components"),
        key(surface.operation, "operations"),
        key(surface.condition, "conditions"),
    )
    primary_id, primary = cited[0]

    def supports(index: int, item: ObservationDraft) -> bool:
        if not index or not _interaction(primary) or not _interaction(item):
            return False
        if not (item.target and item.component and item.operation):
            return False
        support = Surface(
            target=item.target,
            component=item.component,
            operation=item.operation,
            condition=item.condition,
        )
        if not bundle.session.scope.permits(support):
            return False
        if (
            primary.target == item.target
            and primary.entity_id
            and primary.entity_id == item.entity_id
        ):
            return True
        return any(
            primary_id in link.observation_ids
            and cited[index][0] in link.observation_ids
            and link.document.get("provenance") == "observed"
            for link in bundle.relationships
        )

    off_surface = [
        index
        for index, (_, item) in enumerate(cited)
        if (
            item.provenance not in {"observed", "stated_requirement"}
            or (
                item.capability_status not in {None, "observed", "documented"}
                and not verified_absence(item)
            )
            or (
                item.target,
                key(item.component, "components"),
                key(item.operation, "operations"),
                key(item.condition, "conditions"),
            )
            != coordinates
            and not supports(index, item)
        )
    ]
    if off_surface or not any(_interaction(item) for _, item in cited):
        reason = (
            _unsupported(bundle, cited, off_surface[0], surface)
            if off_surface
            else "no cited observation is an executed interaction"
        )
        primary_off = not off_surface or off_surface[0] == 0
        raise SessionError(
            "invalid_discovery_evidence",
            f"{reason}.",
            field=f"{field}.observation_ids"
            + (f".{off_surface[0]}" if off_surface else ""),
            # A wrong primary is fixed by citing one of the saved steps on the
            # result's surface first; otherwise the citations that did fit remain valid.
            valid_references=_on_surface(bundle, coordinates, key)
            if primary_off
            else tuple(
                observation_id
                for index, (observation_id, _) in enumerate(cited)
                if index not in off_surface
            ),
        )
    attached = tuple(
        dict.fromkeys(
            handle
            for _, item in cited
            if _interaction(item)
            for handle in item.evidence
            if _EVIDENCE_HANDLE.fullmatch(handle)
        )
    )
    if not evidence:
        merged = tuple(dict.fromkeys((*attached, *declared)))
        if not merged:
            raise SessionError(
                "invalid_discovery_evidence",
                "The cited executed observations carry no evidence handles and the outcome cites none. Cite an evidence ref in the outcome, or save the observation with an evidence label.",
                field=f"{field}.evidence",
            )
        return surface, merged[:8]
    for index, handle in enumerate(evidence):
        if handle not in attached:
            raise SessionError(
                "invalid_discovery_evidence",
                "Use evidence attached to a cited actual interaction.",
                field=f"{field}.evidence.{index}",
                valid_references=attached[:12],
            )
    return surface, evidence


def _on_surface(
    bundle: SessionExport,
    coordinates: tuple[str | None, ...],
    key: Callable[[str | None, str], str | None],
) -> tuple[str, ...]:
    """Saved executed steps on the result's surface, newest first (at most 3)."""
    found = []
    for record in reversed(bundle.observations):
        item = Observation.model_validate(record.document).observation
        if (
            _interaction(item)
            and (
                item.target,
                key(item.component, "components"),
                key(item.operation, "operations"),
                key(item.condition, "conditions"),
            )
            == coordinates
        ):
            found.append(record.id)
        if len(found) == 3:
            break
    return tuple(found)


def _unsupported(
    bundle: SessionExport,
    cited: list[tuple[str, ObservationDraft]],
    index: int,
    surface: Surface,
) -> str:
    """Why citation ``index`` does not support the result, in concrete words."""
    primary_id, primary = cited[0]
    observation_id, item = cited[index]
    where = f"citation {index} ({_coordinates(item.component, item.operation, item.condition)})"
    if item.provenance == "stated_requirement":
        return (
            f"{where} is a requirement: cite it after an executed step, never first"
            if index == 0
            else f"{where} is a requirement on another surface; cite requirements of the result's surface only"
        )
    if item.capability_status == "absent" and not verified_absence(item):
        return (
            f"{where} records a missing capability; to cite a record you looked for and did "
            "not find, save it with absent, entity, target, component and operation"
        )
    if item.provenance != "observed" or item.capability_status not in {
        None,
        "observed",
        "absent",
    }:
        return f"{where} is not an observed interaction (source {item.provenance})"
    if index == 0:
        differs = _differences(bundle, item, surface)
        detail = ""
        if "condition" in differs:
            detail = (
                f"; condition differs (citation {item.condition or 'none'}, result "
                f"{surface.condition or 'none'}): declare the cited condition if the result is about it, or"
            )
        elif differs:
            detail = f"; differs in {', '.join(differs)}. Otherwise"
        return (
            f"citation 0 is {item.component or '?'} {item.operation or '?'} but the result is "
            f"{surface.component} {surface.operation}{detail}"
            f"{';' if not detail else ''} cite the step that performed "
            f"{surface.operation} first (valid_references lists saved ones)"
        )
    if not _interaction(primary):
        return "the first citation must be the executed primary interaction"
    if not (item.target and item.component and item.operation):
        return f"{where} names no target, component and operation"
    support = Surface(
        target=item.target,
        component=item.component,
        operation=item.operation,
        condition=item.condition,
    )
    if not bundle.session.scope.permits(support):
        return f"{where} is outside the authorized pairs"
    links = [
        link
        for link in bundle.relationships
        if primary_id in link.observation_ids and observation_id in link.observation_ids
    ]
    if links:
        return f"{where} is linked to the primary only by an inferred relation; resave the link with source observed if you saw it"
    if primary.target != item.target:
        return f"{where} is on another target with no observed relation to the primary; link them in explore_next (relations, source observed)"
    if not primary.entity_id or not item.entity_id:
        return f"{where} and the primary do not both name an entity, and no observed relation links them"
    return (
        f"{where} names another entity ('{item.entity_id[:40]}') than the primary "
        f"('{primary.entity_id[:40]}'); cite steps on the primary's entity or link them with an observed relation"
    )


def _coordinates(
    component: str | None, operation: str | None, condition: str | None
) -> str:
    return f"{component or 'no component'} {operation or 'no operation'} " + (
        f"[condition {condition}]" if condition else "[no condition]"
    )


def _differences(
    bundle: SessionExport, item: ObservationDraft, surface: Surface
) -> list[str]:
    """The surface fields on which a cited observation differs from the result."""

    def key(value: str | None, dimension: str) -> str | None:
        return canonical_term(value, dimension) if value else None

    found = []
    if item.target != surface.target:
        found.append("target")
    for name, dimension in (
        ("component", "components"),
        ("operation", "operations"),
        ("condition", "conditions"),
    ):
        if key(getattr(item, name), dimension) != key(
            getattr(surface, name), dimension
        ):
            found.append(name)
    return found


def _followed_finding(
    bundle: SessionExport,
    investigations: dict[str, Investigation],
    item: Investigation,
    report: FindingReport,
    revised: dict[str, Finding],
) -> Finding | None:
    """The finding a follow-up would only repeat: its parent's, same class and title."""
    parent = item.spec.parent_candidate_id
    if parent is None:
        return None
    parents = {
        other.id
        for other in investigations.values()
        if other.id != item.id and parent in other.candidate_ids
    }
    # ``revised`` holds findings already updated earlier in this batch, so a later
    # follow-up appends to the current document instead of overwriting it.
    return next(
        (
            revised.get(finding.id, finding)
            for finding in bundle.findings
            if finding.investigation_id in parents
            and finding.report.classification == report.classification
            and clean(finding.report.title) == clean(report.title)
        ),
        None,
    )


def evidence_targets(bundle: SessionExport) -> dict[str, set[str | None]]:
    """Map each evidence handle to the targets of the observations it is attached to."""
    owners: dict[str, set[str | None]] = {}
    for record in bundle.observations:
        item = Observation.model_validate(record.document).observation
        for handle in item.evidence:
            owners.setdefault(handle, set()).add(item.target)
    return owners


def related_targets(bundle: SessionExport, item: Investigation) -> frozenset[str]:
    """Targets of the observations cited by the investigation's planned relationships."""
    ids = set(item.spec.planned_relationship_ids)
    cited = {
        observation
        for relationship in bundle.relationships
        if relationship.id in ids
        for observation in relationship.observation_ids
    }
    if item.spec.spontaneous_discovery:
        cited.update(item.spec.spontaneous_discovery.observation_ids)
    return frozenset(
        target
        for record in bundle.observations
        if record.id in cited
        and (target := Observation.model_validate(record.document).observation.target)
    )


def check_evidence_target(
    owners: dict[str, set[str | None]],
    item: Investigation,
    references: tuple[str, ...],
    field: str,
    related: frozenset[str] = frozenset(),
) -> None:
    """Reject a handle that saved observations attach only to other targets.

    The runtime knows a handle's surface only through the observations it is
    attached to. A handle attached nowhere is accepted as opaque; one attached
    only to observations on other targets cannot support this investigation.
    A relational investigation also accepts the targets of its cited relationships.
    """
    target = item.surface.target
    for index, handle in enumerate(references):
        known = owners.get(handle)
        if known and not ({target, *related} & known) and None not in known:
            raise SessionError(
                "evidence_surface_mismatch",
                "This evidence handle is attached only to observations on another target.",
                field=f"{field}.evidence.{index}.reference",
                valid_references=tuple(
                    sorted(
                        name for name, targets in owners.items() if target in targets
                    )
                )[:12],
            )


def _check_revision(header: Header, expected: int) -> None:
    if header.revision != expected:
        raise SessionError(
            "revision_conflict",
            f"Current session revision is {header.revision}. Reload and retry intentionally.",
            expected_revision=expected,
            current_revision=header.revision,
            state_changed=False,
        )


def _active(
    bundle: SessionExport, now: datetime, *, require_execution_budget: bool = True
) -> None:
    if bundle.session.status != "active":
        raise SessionError(
            "session_inactive", "Activate the session before starting an investigation."
        )
    if require_execution_budget and {"interactions", "active_seconds"}.intersection(
        budget_for(bundle, now).exhausted
    ):
        raise SessionError(
            "budget_exhausted",
            "The execution budget is exhausted. You can still record existing results.",
        )


def _checked_finding(item: Investigation, report: FindingReport) -> None:
    if item.status != "finished":
        raise SessionError(
            "invalid_finding", "Record an investigation result before the finding."
        )
    recorded = {note.reference for note in item.evidence}
    if not {note.reference for note in report.evidence} <= recorded:
        raise SessionError(
            "invalid_finding",
            "Use evidence handles already recorded for this investigation.",
        )
    if report.classification == "confirmed_defect" and (
        item.outcome != "confirmed_defect"
        or report.oracle_source != item.spec.oracle_source
    ):
        raise SessionError(
            "invalid_finding",
            "A confirmed finding needs the confirmed outcome and its recorded oracle source.",
        )
    if (
        report.classification == "suspected_defect"
        and item.outcome != "suspected_defect"
    ):
        raise SessionError(
            "invalid_finding",
            "A suspected finding requires a suspected investigation outcome.",
        )


def _checked_result(item: Investigation) -> None:
    if len({note.reference for note in item.evidence}) != len(item.evidence):
        raise SessionError("invalid_result", "Evidence handles must be distinct.")
    if item.outcome == "confirmed_defect" and not (
        item.spec.oracle
        and item.spec.oracle_source
        and item.observations
        and item.evidence
        and item.confidence
    ):
        raise SessionError(
            "invalid_result",
            "A confirmed outcome requires a sourced oracle, observations, evidence and confidence.",
        )


def _store_request(
    db: sqlite3.Connection, request_id: str, digest: str, receipt: Receipt
) -> None:
    db.execute(
        "INSERT INTO requests VALUES (?, ?, ?, ?)",
        (request_id, receipt.session_id, digest, receipt.model_dump_json()),
    )


def _replay(db: sqlite3.Connection, request_id: str, digest: str) -> Receipt | None:
    row = db.execute(
        "SELECT digest, receipt FROM requests WHERE id = ?", (request_id,)
    ).fetchone()
    if row is None:
        return None
    if row[0] != digest:
        raise SessionError(
            "request_conflict",
            "This request ID belongs to a different write. Use a new request ID.",
        )
    return Receipt.model_validate_json(row[1])


class SessionService:
    def __init__(
        self,
        path: Path,
        catalog_fingerprint: str,
        *,
        retrieval: Retrieval | None = None,
        planner: HeuristicEngine | None = None,
        clock: Callable[[], datetime] = utc_now,
        routine3: bool = False,
    ) -> None:
        if retrieval is not None and path.resolve() == retrieval.index:
            raise SessionError(
                "invalid_store", "Choose separate session and knowledge database paths."
            )
        self.routine3 = routine3
        self.store = SessionStore(path, routine3=routine3)
        self.catalog_fingerprint = catalog_fingerprint
        self.retrieval = retrieval
        self.planner = planner
        self.clock = clock

    def create(
        self,
        data: CreateSession,
        request_id: RequestID,
        initial_observations: ObservationBatch | None = None,
        *,
        restrictions_assessed: bool = False,
        session_id: str | None = None,
    ) -> Receipt:
        """Create a session.

        ``restrictions_assessed`` is set only by the routine contract after its
        declared-restriction checks passed; those checks require every detected
        clause, a superset of the English heuristics below, to be represented
        structurally. Structural allow/deny conflicts are always checked.
        ``session_id`` lets the routine contract derive the identity from its
        request key, so evidence labels map to the same handles on a retry.
        """
        conflicts = scope_authorization_conflicts(data.scope)
        if conflicts:
            categories = ", ".join(conflicts)
            raise SessionError(
                "authorization_conflict",
                f"The structured {categories} scope is both allowed and explicitly prohibited. Correct the scope before creating the session; prohibitions remain controlling.",
            )
        narrative = " ".join((data.charter, *data.scope.exclusions))
        read_only_statement = re.fullmatch(
            r"read[ -]only(?: functional)?(?: (?:testing|exploration))?\.?",
            narrative.strip(),
            flags=re.IGNORECASE,
        )
        if read_only_statement and any(
            set(target.operations)
            - {"read", "search", "filter", "sort", "navigate", "refresh"}
            for target in data.scope.targets
        ):
            raise SessionError(
                "authorization_conflict",
                "The read-only statement requires read, search, filter, sort, navigate or refresh operations.",
                field="request.scope.targets",
            )
        if (
            not restrictions_assessed
            and not read_only_statement
            and _has_restriction_language(narrative)
            and data.scope.narrative_resolution is None
        ):
            raise SessionError(
                "authorization_ambiguous",
                "Restriction-like narrative must be resolved and represented in structured exclusions before session creation.",
                field="request.scope.statement",
            )
        if (not restrictions_assessed and _has_direct_prohibition(narrative)) and (
            data.scope.narrative_resolution == "context_only"
            or not (
                data.scope.excluded_targets
                or data.scope.excluded_operations
                or data.scope.excluded_conditions
            )
        ):
            raise SessionError(
                "authorization_ambiguous",
                "A direct narrative prohibition must remain preserved and also be represented in structured exclusions before session creation.",
            )
        if (
            initial_observations is not None
            and initial_observations.expected_revision != 1
        ):
            raise SessionError(
                "invalid_observation",
                "Initial observations use expected_revision 1.",
            )
        digest_payload = ("create", data.model_dump(mode="json"))
        digest = _digest(
            digest_payload
            if initial_observations is None
            else (*digest_payload, initial_observations.model_dump(mode="json"))
        )
        with self.store.transaction(write=True) as db:
            previous = _replay(db, request_id, digest)
            if previous:
                return previous
            now = self.clock()
            manifest = AuthorizationManifest(
                digest=authorization_digest(
                    data.charter, data.scope, "routine-3" if self.routine3 else None
                ),
                narrative_status=(
                    "resolved_by_request"
                    if data.scope.narrative_resolution is not None
                    else "clear"
                ),
            )
            header = Header(
                planning_contract="routine-3" if self.routine3 else None,
                id=session_id or _id("SES"),
                objective=data.objective,
                charter=data.charter,
                scope=data.scope,
                constraints=data.constraints,
                budget=data.budget,
                catalog_fingerprint=self.catalog_fingerprint,
                status="created",
                revision=1,
                context_revision=1,
                created_at=now,
                updated_at=now,
                authorization_manifest=manifest,
            )
            bundle = SessionExport(
                session=header,
                contexts=(
                    ContextVersion(
                        revision=1,
                        session_revision=1,
                        context=data.context,
                        created_at=now,
                    ),
                ),
                activities=(Activity(revision=1, kind="created", timestamp=now),),
            )
            store_session(db, bundle)
            revision = 1
            if initial_observations is not None:
                _, note, _ = self._record_observations_in_transaction(
                    db,
                    header.id,
                    initial_observations,
                    bundle,
                    now,
                    2,
                )
                revision = 2
                updated_header = header.model_copy(
                    update={"revision": revision, "updated_at": now}
                )
                db.execute(
                    "UPDATE sessions SET revision=?, updated_at=?, document=? WHERE id=?",
                    (
                        revision,
                        now.isoformat(),
                        updated_header.model_dump_json(),
                        header.id,
                    ),
                )
                insert_activity(
                    db,
                    header.id,
                    Activity(
                        revision=revision,
                        kind="observations_recorded",
                        timestamp=now,
                        note=note,
                    ),
                )
            receipt = Receipt(session_id=header.id, revision=revision)
            _store_request(db, request_id, digest, receipt)
            return receipt

    def list(self, limit: int = 10, offset: int = 0) -> tuple[SessionSummary, ...]:
        with self.store.transaction() as db:
            return tuple(
                _summary(Header.model_validate_json(row[0]))
                for row in db.execute(
                    "SELECT document FROM sessions ORDER BY updated_at DESC, id LIMIT ? OFFSET ?",
                    (limit, offset),
                )
            )

    def snapshot(self, session_id: str) -> SessionExport:
        with self.store.transaction() as db:
            return load_session(db, session_id)

    def validate(self, session_id: str) -> SessionExport:
        """Read a session and verify cross-record consistency before handoff."""
        bundle = self.snapshot(session_id)
        _validate_bundle(bundle)
        return bundle

    def show(self, session_id: str) -> SessionSummary:
        with self.store.transaction() as db:
            return _summary(get_header(db, session_id))

    def _mutate(
        self, session_id: str, data: Write, kind: EventKind, mutate: Mutation
    ) -> Receipt:
        # Serialize the subclass fields so distinct requests cannot share a receipt.
        digest = _digest((kind, session_id, data.model_dump(mode="json")))
        with self.store.transaction(write=True) as db:
            previous = _replay(db, data.request_id, digest)
            if previous:
                return previous
            bundle = load_session(db, session_id)
            header = bundle.session
            _check_revision(header, data.expected_revision)
            if header.status in TERMINAL:
                raise SessionError(
                    "session_closed", "This session has reached its terminal state."
                )
            if header.revision >= 499 and kind != "status_changed":
                raise SessionError(
                    "session_limit",
                    "The session history is full. Close it and start a follow-up session.",
                )
            if header.revision >= 500:
                raise SessionError("session_limit", "The session history is full.")
            now = max(self.clock(), header.updated_at)
            updates, entity, note = mutate(db, bundle, now)
            revision = header.revision + 1
            updated = header.model_copy(
                update={**updates, "revision": revision, "updated_at": now}
            )
            cursor = db.execute(
                "UPDATE sessions SET revision=?, updated_at=?, document=? WHERE id=? AND revision=?",
                (
                    revision,
                    now.isoformat(),
                    updated.model_dump_json(),
                    session_id,
                    data.expected_revision,
                ),
            )
            if cursor.rowcount != 1:
                raise SessionError(
                    "revision_conflict",
                    "Reload the current session before retrying.",
                    expected_revision=data.expected_revision,
                    state_changed=False,
                )
            insert_activity(
                db,
                session_id,
                Activity(
                    revision=revision,
                    kind=kind,
                    entity_id=entity,
                    note=note,
                    timestamp=now,
                    progress_status=data.status
                    if isinstance(data, ProgressInvestigation)
                    else None,
                    interaction_delta=data.interactions
                    if isinstance(data, (TestResult, ReportInteractions))
                    else 0,
                    effort_delta=data.agent_effort_seconds
                    if isinstance(data, TestResult)
                    else 0,
                ),
            )
            receipt = Receipt(
                session_id=session_id, revision=revision, entity_id=entity
            )
            _store_request(db, data.request_id, digest, receipt)
            return receipt

    def update_context(self, session_id: str, data: ContextChange) -> Receipt:
        def change(
            db: sqlite3.Connection, bundle: SessionExport, now: datetime
        ) -> tuple[dict[str, object], str | None, str | None]:
            revision = bundle.session.context_revision + 1
            if revision > 40:
                raise SessionError(
                    "session_limit",
                    "The context revision limit was reached. Create a follow-up session.",
                )
            previous = bundle.contexts[-1].context
            patch = data.context
            if patch.surfaces:
                patch = patch.model_copy(
                    update={
                        "surfaces": tuple(
                            resolve_surface(bundle.session.scope, item)
                            for item in patch.surfaces
                        )
                    }
                )
            if data.replace_context:
                updated_context = SessionContext.model_validate(
                    patch.model_dump(mode="python", exclude_unset=True)
                )
            else:
                updates: dict[str, object] = {}
                if "summary" in patch.model_fields_set:
                    updates["summary"] = patch.summary
                if "facts" in patch.model_fields_set:
                    updates["facts"] = {**previous.facts, **(patch.facts or {})}
                if "questions" in patch.model_fields_set:
                    updates["questions"] = patch.questions
                if "surfaces" in patch.model_fields_set:
                    merged = {surface_key(item): item for item in previous.surfaces}
                    merged.update(
                        {surface_key(item): item for item in patch.surfaces or ()}
                    )
                    updates["surfaces"] = tuple(merged.values())
                updated_context = SessionContext.model_validate(
                    previous.model_dump(mode="python") | updates
                )
            insert_context(
                db,
                session_id,
                ContextVersion(
                    revision=revision,
                    session_revision=bundle.session.revision + 1,
                    context=updated_context,
                    created_at=now,
                ),
            )
            return {"context_revision": revision}, str(revision), None

        receipt = self._mutate(session_id, data, "context_updated", change)
        if not data.context.surfaces:
            return receipt
        scope = self.snapshot(session_id).session.scope
        notes = []
        for item in data.context.surfaces:
            surface = resolve_surface(scope, item)
            if scope.permits(surface):
                # Discovery policies can permit unlisted components or conditions.
                continue
            notes.append(
                SurfaceScopeNote(
                    target=surface.target,
                    component=surface.component,
                    operation=surface.operation,
                    condition=surface.condition,
                    reason=authorization_diagnostic(scope, surface)
                    or "target_not_authorized",
                )
            )
        return receipt.model_copy(update={"scope_diagnostics": tuple(notes)})

    def record_observations(self, session_id: str, data: ObservationBatch) -> Receipt:
        """Record a bounded batch of observations and grounded or inferred links."""

        def change(
            db: sqlite3.Connection, bundle: SessionExport, now: datetime
        ) -> tuple[dict[str, object], str | None, str | None]:
            return self._record_observations_in_transaction(
                db, session_id, data, bundle, now, bundle.session.revision + 1
            )

        return self._mutate(session_id, data, "observations_recorded", change)

    def _record_observations_in_transaction(
        self,
        db: sqlite3.Connection,
        session_id: str,
        data: ObservationBatch,
        bundle: SessionExport,
        now: datetime,
        revision: int,
    ) -> tuple[dict[str, object], str | None, str | None]:
        if data.expected_revision != bundle.session.revision:
            raise SessionError(
                "revision_conflict",
                "Reload the current session before recording observations.",
                expected_revision=data.expected_revision,
                current_revision=bundle.session.revision,
                state_changed=False,
            )
        keys: dict[str, str] = {}
        seen_keys: set[str] = set()
        for index, draft in enumerate(data.observations):
            prefix = f"request.observations.observations.{index}"
            if draft.key is not None:
                if draft.key in seen_keys:
                    raise SessionError(
                        "invalid_observation",
                        "Batch-local observation keys must be unique.",
                        field=f"{prefix}.key",
                    )
                seen_keys.add(draft.key)
            if not _observation_in_scope(bundle.session.scope, draft):
                diagnostic = (
                    authorization_diagnostic(
                        bundle.session.scope,
                        Surface(
                            target=draft.target or "unknown",
                            component=slug(draft.component)
                            if draft.component
                            else "unknown",
                            operation=slug(draft.operation)
                            if draft.operation
                            else "unknown",
                            condition=slug(draft.condition)
                            if draft.condition
                            else None,
                        ),
                    )
                    if draft.target and draft.component and draft.operation
                    else None
                )
                if diagnostic == "explicit_exclusion":
                    code = "authorization_prohibited"
                elif diagnostic == "target_not_authorized":
                    code = "authorization_unknown_target"
                elif diagnostic == "operation_not_authorized":
                    code = "authorization_operation"
                elif diagnostic == "discovery_policy_disabled":
                    code = "authorization_condition_discovery_disabled"
                elif diagnostic == "condition_not_authorized":
                    code = "authorization_condition"
                elif diagnostic == "component_not_authorized":
                    code = "authorization_component_outside_scope"
                else:
                    code = "authorization_component_outside_scope"
                # Atomic batch: nothing is saved. Name every item that is out of
                # scope at once so one corrected resend is enough.
                outside = [
                    position
                    for position, other in enumerate(data.observations)
                    if not _observation_in_scope(bundle.session.scope, other)
                ]
                target = next(
                    (t for t in bundle.session.scope.targets if t.id == draft.target),
                    None,
                )
                grants: dict[str, list[str]] = {}
                for component, operation in (
                    target.allowed_pairs if target is not None else ()
                ) or (
                    (c, o)
                    for c in (target.components if target is not None else ())
                    for o in target.operations  # type: ignore[union-attr]
                ):
                    grants.setdefault(component, []).append(operation)
                by_row = target is not None and target.conditions_by_component
                unnamed = by_row and draft.condition and not draft.component
                raise SessionError(
                    code,
                    (
                        "Conditions differ by component here: name it. "
                        if unnamed
                        else ""
                    )
                    + f"Observation(s) {', '.join(map(str, outside[:12]))} of this batch are outside the "
                    "recorded authorization; nothing was saved. Drop or correct them and resend the rest. "
                    "Exclusions prevail, and discovery cannot add targets or operations.",
                    valid_references=tuple(
                        f"{component}: {', '.join(operations)}"
                        + (_row_conditions(target, component) if by_row else "")
                        for component, operations in list(grants.items())[:8]
                    ),
                    field=f"{prefix}."
                    + {
                        "target_not_authorized": "target",
                        "operation_not_authorized": "operation",
                        "condition_not_authorized": "condition",
                        "discovery_policy_disabled": "condition",
                    }.get(diagnostic or "", "component"),
                )
            fingerprint = observation_fingerprint(draft)
            observation_id = stable_id("OBS", (bundle.session.id, fingerprint))
            lookup = "SELECT document, created_revision FROM observations WHERE session_id = ? AND fingerprint = ?"
            row = db.execute(lookup, (session_id, fingerprint)).fetchone()
            if row is None and draft.target is not None:
                # The same observation saved earlier without a target is enriched
                # in place: identical fields except the missing target. Its ID,
                # creation revision and evidence are kept.
                untargeted = observation_fingerprint(
                    draft.model_copy(update={"target": None})
                )
                row = db.execute(lookup, (session_id, untargeted)).fetchone()
            if row is None and draft.target is None:
                # An untargeted resubmission of an observation that was already
                # enriched: its retained ID is the one derived from this draft.
                # The assigned target is kept.
                row = db.execute(
                    "SELECT document, created_revision FROM observations WHERE session_id = ? AND id = ?",
                    (session_id, observation_id),
                ).fetchone()
            evidence = tuple(sorted(set(draft.evidence)))
            if row:
                current = Observation.model_validate_json(row[0])
                observation_id = current.id
                merged_evidence = tuple(
                    dict.fromkeys((*current.observation.evidence, *evidence))
                )
                if len(merged_evidence) > 8:
                    raise SessionError(
                        "observation_limit",
                        "An observation can retain at most eight evidence references.",
                    )
                merged = current.observation.model_copy(
                    update={
                        "evidence": merged_evidence,
                        "target": draft.target or current.observation.target,
                    }
                )
                fingerprint = observation_fingerprint(merged)
                record = current.model_copy(
                    update={
                        "session_revision": revision,
                        "updated_revision": revision,
                        "observation": merged,
                        "fingerprint": fingerprint,
                    }
                )
                db.execute(
                    "UPDATE observations SET fingerprint = ?, updated_revision = ?, document = ? WHERE session_id = ? AND id = ?",
                    (
                        fingerprint,
                        revision,
                        record.model_dump_json(),
                        session_id,
                        observation_id,
                    ),
                )
            else:
                record = Observation(
                    id=observation_id,
                    session_revision=revision,
                    created_revision=revision,
                    updated_revision=revision,
                    observation=draft,
                    fingerprint=fingerprint,
                )
                db.execute(
                    "INSERT INTO observations VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        session_id,
                        observation_id,
                        fingerprint,
                        revision,
                        revision,
                        record.model_dump_json(),
                    ),
                )
            if draft.key is not None:
                keys[draft.key] = observation_id

        known = {
            row[0]
            for row in db.execute(
                "SELECT id FROM observations WHERE session_id = ?", (session_id,)
            )
        }
        for item in data.relationships:
            missing_keys = set(item.observation_keys) - keys.keys()
            if missing_keys:
                raise SessionError(
                    "invalid_relationship",
                    "Relationships must reference observation keys in this batch.",
                )
            references = tuple(
                sorted(
                    {
                        *item.observation_ids,
                        *(keys[key] for key in item.observation_keys),
                    }
                )
            )
            if not set(references) <= known:
                raise SessionError(
                    "invalid_relationship",
                    "A relationship references an observation outside this session.",
                )
            self._store_relationship(db, session_id, item, references, revision)

        records = tuple(
            Observation.model_validate_json(row[0])
            for row in db.execute(
                "SELECT document FROM observations WHERE session_id = ? ORDER BY id",
                (session_id,),
            )
        )
        for inferred, references in self._discover_relationships(records):
            self._store_relationship(db, session_id, inferred, references, revision)
        if (
            db.execute(
                "SELECT COUNT(*) FROM observations WHERE session_id = ?",
                (session_id,),
            ).fetchone()[0]
            > MAX_OBSERVATIONS
            or db.execute(
                "SELECT COUNT(*) FROM relationships WHERE session_id = ?",
                (session_id,),
            ).fetchone()[0]
            > MAX_RELATIONSHIPS
        ):
            raise SessionError(
                "observation_limit",
                "The session observation history is full. Start a follow-up session.",
            )
        return {}, f"{len(data.observations)} observations", None

    @staticmethod
    def _store_relationship(
        db: sqlite3.Connection,
        session_id: str,
        draft: RelationshipDraft,
        references: tuple[str, ...],
        revision: int,
    ) -> None:
        fingerprint = relationship_fingerprint(draft, references)
        row = db.execute(
            "SELECT 1 FROM relationships WHERE session_id = ? AND fingerprint = ?",
            (session_id, fingerprint),
        ).fetchone()
        if row:
            return
        relationship_id = stable_id("REL", (session_id, fingerprint))
        record = Relationship(
            id=relationship_id,
            session_revision=revision,
            created_revision=revision,
            updated_revision=revision,
            kind=draft.kind,
            observation_ids=references,
            description=draft.description,
            provenance=draft.provenance,
            confidence=draft.confidence,
            fingerprint=fingerprint,
        )
        db.execute(
            "INSERT INTO relationships VALUES (?, ?, ?, ?, ?, ?)",
            (
                session_id,
                relationship_id,
                fingerprint,
                revision,
                revision,
                record.model_dump_json(),
            ),
        )
        for observation_id in references:
            db.execute(
                "INSERT INTO relationship_observations VALUES (?, ?, ?)",
                (session_id, relationship_id, observation_id),
            )

    @staticmethod
    def _discover_relationships(
        observations: tuple[Observation, ...],
    ) -> tuple[tuple[RelationshipDraft, tuple[str, ...]], ...]:
        """Infer only links explicitly supported by entity and parent identifiers."""
        entities: dict[str, list[Observation]] = {}
        for item in observations:
            observation_draft = item.observation
            if observation_draft.entity_id and observation_draft.provenance not in {
                "unknown",
                "excluded",
            }:
                entities.setdefault(clean(observation_draft.entity_id), []).append(item)
        discovered: dict[str, tuple[RelationshipDraft, tuple[str, ...]]] = {}
        for members in entities.values():
            by_target: dict[str, list[Observation]] = {}
            for item in members:
                if item.observation.target:
                    by_target.setdefault(clean(item.observation.target), []).append(
                        item
                    )
            targets = sorted(by_target)
            if len(targets) > 1:
                refs = tuple(
                    sorted(
                        min(group, key=lambda item: item.id).id
                        for group in by_target.values()
                    )
                )
                relationship_draft = RelationshipDraft(
                    kind="shared_data",
                    description=ENTITY_LINK_DESCRIPTION,
                    provenance="inferred",
                    confidence="medium",
                )
                discovered[relationship_fingerprint(relationship_draft, refs)] = (
                    relationship_draft,
                    refs,
                )
        for child in observations:
            parent_id = child.observation.parent_entity_id
            if not parent_id or child.observation.provenance in {"unknown", "excluded"}:
                continue
            parents = [
                item
                for item in entities.get(clean(parent_id), [])
                if item.id != child.id
            ]
            if not parents:
                continue
            parent = min(
                parents,
                key=lambda item: (
                    {
                        "observed": 0,
                        "stated_requirement": 1,
                        "inferred": 2,
                        "hypothesis": 3,
                    }.get(item.observation.provenance, 4),
                    item.id,
                ),
            )
            refs = tuple(sorted({child.id, parent.id}))
            cited = (child.observation, parent.observation)
            provenances = {item.provenance for item in cited}
            provenance: Provenance = (
                "hypothesis"
                if "hypothesis" in provenances
                else "inferred"
                if "inferred" in provenances
                else "stated_requirement"
                if "stated_requirement" in provenances
                else "observed"
            )
            confidences: list[Literal["low", "medium", "high"]] = []
            for evidence_item in cited:
                if evidence_item.confidence is not None:
                    confidences.append(evidence_item.confidence)
            confidence: Literal["low", "medium", "high"] | None = next(
                (level for level in ("low", "medium", "high") if level in confidences),
                None,
            )
            if provenance == "inferred" and confidence is None:
                confidence = "low"
            relationship_draft = RelationshipDraft(
                kind="parent_child",
                observation_ids=refs,
                description="A reported parent entity identifier matches the referenced entity.",
                provenance=provenance,
                confidence=confidence,
            )
            discovered[relationship_fingerprint(relationship_draft, refs)] = (
                relationship_draft,
                refs,
            )
        return tuple(discovered[key] for key in sorted(discovered))

    def observations(self, session_id: str) -> tuple[Observation, ...]:
        with self.store.transaction() as db:
            return tuple(
                Observation.model_validate_json(row[0])
                for row in db.execute(
                    "SELECT document FROM observations WHERE session_id = ? ORDER BY created_revision, id",
                    (session_id,),
                )
            )

    def relationships(self, session_id: str) -> tuple[Relationship, ...]:
        with self.store.transaction() as db:
            return tuple(
                Relationship.model_validate_json(row[0])
                for row in db.execute(
                    "SELECT document FROM relationships WHERE session_id = ? ORDER BY created_revision, id",
                    (session_id,),
                )
            )

    def observation_summary(
        self, session_id: str, limit: int = 12
    ) -> dict[str, object]:
        """Return a compact, deterministic summary for agent recovery context."""
        with self.store.transaction() as db:
            revision = get_header(db, session_id).revision
            observations = tuple(
                Observation.model_validate_json(row[0])
                for row in db.execute(
                    "SELECT document FROM observations WHERE session_id = ? ORDER BY created_revision, id",
                    (session_id,),
                )
            )
            relationships = tuple(
                Relationship.model_validate_json(row[0])
                for row in db.execute(
                    "SELECT document FROM relationships WHERE session_id = ? ORDER BY created_revision, id",
                    (session_id,),
                )
            )
        counts: dict[str, int] = {}
        for item in observations:
            counts[item.observation.provenance] = (
                counts.get(item.observation.provenance, 0) + 1
            )
        bounded_limit = max(0, limit)
        recent = observations[-bounded_limit:] if bounded_limit else ()
        return {
            "session_revision": revision,
            "observation_count": len(observations),
            "relationship_count": len(relationships),
            "provenance_counts": dict(sorted(counts.items())),
            "recent_observations": tuple(
                {
                    "id": item.id,
                    "kind": item.observation.kind,
                    "subject": item.observation.subject,
                    "provenance": item.observation.provenance,
                    "target": item.observation.target,
                }
                for item in recent
            ),
            "truncated": len(observations) > bounded_limit,
        }

    def observation_snapshot(self, session_id: str) -> ObservationSnapshot:
        """Read observation records, revision and fixed authorization in one transaction."""
        with self.store.transaction() as db:
            header = get_header(db, session_id)
            row = db.execute(
                "SELECT document FROM contexts WHERE session_id = ? AND revision = ?",
                (session_id, header.context_revision),
            ).fetchone()
            context_summary = (
                ContextVersion.model_validate_json(row[0]).context.summary
                if row is not None
                else None
            )
            observations = tuple(
                Observation.model_validate_json(row[0])
                for row in db.execute(
                    "SELECT document FROM observations WHERE session_id = ? ORDER BY created_revision, id",
                    (session_id,),
                )
            )
            relationships = tuple(
                Relationship.model_validate_json(row[0])
                for row in db.execute(
                    "SELECT document FROM relationships WHERE session_id = ? ORDER BY created_revision, id",
                    (session_id,),
                )
            )
        return ObservationSnapshot(
            session_revision=header.revision,
            charter=header.charter,
            context_summary=context_summary,
            scope=header.scope,
            observations=observations,
            relationships=relationships,
        )

    def change_status(self, session_id: str, data: StatusChange) -> Receipt:
        def change(
            _db: sqlite3.Connection, bundle: SessionExport, now: datetime
        ) -> tuple[dict[str, object], str | None, str | None]:
            header = bundle.session
            if data.status not in SESSION_TRANSITIONS[header.status]:
                raise SessionError(
                    "invalid_transition",
                    f"Cannot move a session from {header.status} to {data.status}.",
                )
            if data.status == "active" and header.authorization_manifest is None:
                raise SessionError(
                    "authorization_provenance_missing",
                    "This legacy session has no recorded authorization provenance. Recover the original scope and restrictions, or create a new explicitly scoped session before activation.",
                )
            if header.revision >= 499 and data.status not in TERMINAL:
                raise SessionError(
                    "session_limit",
                    "Reserve the final revision for completion or cancellation.",
                )
            if data.status == "active" and {
                "active_seconds",
                "interactions",
            }.intersection(budget_for(bundle, now).exhausted):
                raise SessionError(
                    "budget_exhausted", "The execution budget is exhausted."
                )
            return (
                {
                    "status": data.status,
                    "active_since": now if data.status == "active" else None,
                    "elapsed_seconds": elapsed(header, now),
                    "completion_rationale": data.rationale
                    if data.status in TERMINAL
                    else None,
                },
                data.status,
                data.rationale,
            )

        return self._mutate(session_id, data, "status_changed", change)

    def manage_investigation(
        self, session_id: str, data: ManageInvestigation
    ) -> Receipt:
        if isinstance(data, RegisterInvestigation):
            return self._register(session_id, data)
        if isinstance(data, ReportInteractions):
            return self._record_interactions(session_id, data)

        def change(
            db: sqlite3.Connection, bundle: SessionExport, now: datetime
        ) -> tuple[dict[str, object], str | None, str | None]:
            item = _find_investigation(bundle, data.investigation_id)
            if data.status not in INVESTIGATION_TRANSITIONS[item.status]:
                raise SessionError(
                    "invalid_transition",
                    "Use an allowed investigation transition or record an outcome.",
                )
            if data.status == "in_progress":
                _active(bundle, now)
                current = surfaces(
                    bundle.session.scope,
                    bundle.contexts[-1].context,
                    bundle.observations,
                ).get(item.spec.opportunity_id)
                if (
                    current is None
                    or not bundle.session.scope.permits(current)
                    or current.disposition != "unexplored"
                ):
                    raise SessionError(
                        "out_of_scope",
                        "The current session context does not allow this investigation.",
                    )
            updated = item.model_copy(
                update={
                    "status": data.status,
                    "progress_rationale": data.rationale,
                    "updated_at": now,
                }
            )
            db.execute(
                "UPDATE investigations SET document=? WHERE session_id=? AND id=?",
                (updated.model_dump_json(), session_id, item.id),
            )
            return {}, item.id, data.rationale

        return self._mutate(session_id, data, "investigation_progressed", change)

    def associate_candidate(self, session_id: str, data: AssociateCandidate) -> Receipt:
        """Persist a planner ID that was matched to an existing manual investigation."""

        def change(
            db: sqlite3.Connection, bundle: SessionExport, now: datetime
        ) -> tuple[dict[str, object], str | None, str | None]:
            item = _find_investigation(bundle, data.investigation_id)
            if data.candidate_id in item.candidate_ids:
                raise SessionError(
                    "duplicate_candidate_association",
                    "This planner candidate is already associated with the investigation.",
                )
            if any(
                data.candidate_id in other.candidate_ids
                for other in bundle.investigations
                if other.id != item.id
            ):
                raise SessionError(
                    "candidate_associated_elsewhere",
                    "This planner candidate is already associated with another investigation.",
                )
            if len(item.candidate_aliases) >= 16:
                raise SessionError(
                    "candidate_alias_limit",
                    "The investigation already has the maximum number of planner aliases.",
                )
            updated = item.model_copy(
                update={
                    "candidate_aliases": (*item.candidate_aliases, data.candidate_id),
                    "updated_at": now,
                }
            )
            db.execute(
                "UPDATE investigations SET document=? WHERE session_id=? AND id=?",
                (updated.model_dump_json(), session_id, item.id),
            )
            return {}, item.id, data.candidate_id

        return self._mutate(session_id, data, "candidate_associated", change)

    def _record_interactions(
        self, session_id: str, data: ReportInteractions
    ) -> Receipt:
        def change(
            db: sqlite3.Connection, bundle: SessionExport, now: datetime
        ) -> tuple[dict[str, object], str | None, str | None]:
            item = _find_investigation(bundle, data.investigation_id)
            if item.status != "in_progress":
                raise SessionError(
                    "invalid_transition",
                    "Report interaction deltas for a started investigation.",
                )
            updated = item.model_copy(
                update={
                    "interactions": item.interactions + data.interactions,
                    "updated_at": now,
                }
            )
            db.execute(
                "UPDATE investigations SET document=? WHERE session_id=? AND id=?",
                (updated.model_dump_json(), session_id, item.id),
            )
            return {}, item.id, None

        return self._mutate(session_id, data, "interactions_reported", change)

    def _register(self, session_id: str, data: RegisterInvestigation) -> Receipt:
        def change(
            db: sqlite3.Connection, bundle: SessionExport, now: datetime
        ) -> tuple[dict[str, object], str | None, str | None]:
            item = self._register_in_transaction(
                db, session_id, bundle, now, data.investigation
            )
            return {}, item.id, data.investigation.repeat_rationale

        return self._mutate(session_id, data, "investigation_registered", change)

    def _register_in_transaction(
        self,
        db: sqlite3.Connection,
        session_id: str,
        bundle: SessionExport,
        now: datetime,
        spec: InvestigationSpec,
        *,
        previously_executed: bool = False,
        advisory_budget: bool = False,
    ) -> Investigation:
        _active(bundle, now, require_execution_budget=not previously_executed)
        header = bundle.session
        current = surfaces(
            header.scope, bundle.contexts[-1].context, bundle.observations
        )
        surface = current.get(spec.opportunity_id)
        if (
            surface is None
            or not header.scope.permits(surface)
            or surface.disposition != "unexplored"
        ):
            raise SessionError(
                "out_of_scope",
                "Select a current authorized opportunity without a blocking disposition.",
            )
        if (
            spec.source.kind == "generated"
            and surface.hypothesis_id is not None
            and surface.hypothesis_id != spec.source.hypothesis_id
        ):
            raise SessionError(
                "invalid_source",
                "Use the generated hypothesis linked to the opportunity.",
            )
        if (
            spec.source.catalog_fingerprint is not None
            and spec.source.catalog_fingerprint != header.catalog_fingerprint
        ):
            raise SessionError(
                "catalog_mismatch",
                "Use the catalog fingerprint recorded in the session.",
            )
        identity = investigation_identity(spec, surface, header.context_revision)
        same = [item.id for item in bundle.investigations if item.identity == identity]
        if same and not spec.repeat_rationale:
            raise SessionError(
                "duplicate_investigation",
                "Supply a rationale for a deliberate reproduction or regression investigation.",
                valid_references=(same[-1],),
            )
        budget = budget_for(bundle, now)
        # The 100-investigation cap is a mandatory storage limit; only the
        # declared investigation budget is advisory for executed work.
        if not bundle.registration_slots or (
            "investigations" in budget.exhausted and not advisory_budget
        ):
            raise SessionError(
                "budget_exhausted", "The investigation limit is exhausted."
            )
        if (
            not advisory_budget
            and spec.source.hypothesis_id
            and "hypotheses" in budget.exhausted
            and not any(
                item.spec.source.hypothesis_id == spec.source.hypothesis_id
                for item in bundle.investigations
            )
        ):
            raise SessionError(
                "budget_exhausted",
                "The distinct generated-hypothesis budget is exhausted.",
            )
        item = Investigation(
            id=_id("INV"),
            context_revision=header.context_revision,
            spec=spec,
            surface=surface,
            identity=identity,
            evidence=(
                tuple(
                    Evidence(
                        reference=handle,
                        observation=spec.spontaneous_discovery.actual_behavior,
                    )
                    for handle in spec.spontaneous_discovery.evidence
                )
                if spec.spontaneous_discovery is not None
                else ()
            ),
            created_at=now,
            updated_at=now,
        )
        insert_investigation(db, session_id, item)
        return item

    def _completed_discovery_spec(
        self,
        bundle: SessionExport,
        discovery: SpontaneousDiscovery,
        field: str,
        declared: tuple[str, ...] = (),
    ) -> InvestigationSpec:
        surface, evidence = discovery_grounding(
            bundle,
            discovery.observation_ids,
            discovery.evidence,
            field,
            declared=declared,
        )
        return InvestigationSpec(
            opportunity_id=opportunity_id(surface),
            hypothesis=discovery.observed_inconsistency,
            oracle=discovery.expected_behavior,
            oracle_source=discovery.expected_source,
            spontaneous_discovery=discovery.model_copy(update={"evidence": evidence}),
        )

    def record_result(self, session_id: str, data: TestResult) -> Receipt:
        def change(
            db: sqlite3.Connection, bundle: SessionExport, now: datetime
        ) -> tuple[dict[str, object], str | None, str | None]:
            item = _find_investigation(bundle, data.investigation_id)
            if item.status != "in_progress":
                raise SessionError(
                    "invalid_transition",
                    "Start the investigation before recording its result.",
                )
            if item.agent_effort_seconds + data.agent_effort_seconds > 100_000:
                raise SessionError(
                    "invalid_result",
                    "Cumulative agent-reported effort cannot exceed 100000 seconds.",
                )
            check_evidence_target(
                evidence_targets(bundle),
                item,
                tuple(note.reference for note in data.evidence),
                "result",
                related_targets(bundle, item),
            )
            updated = item.model_copy(
                update={
                    "status": "finished",
                    "outcome": data.outcome,
                    "observations": data.observations,
                    "evidence": _merge_evidence(item.evidence, data.evidence),
                    "confidence": data.confidence,
                    "interactions": item.interactions + data.interactions,
                    "executed_variations": data.executed_variations,
                    "agent_effort_seconds": item.agent_effort_seconds
                    + data.agent_effort_seconds,
                    "updated_at": now,
                }
            )
            _checked_result(updated)
            db.execute(
                "UPDATE investigations SET document=? WHERE session_id=? AND id=?",
                (updated.model_dump_json(), session_id, item.id),
            )
            return {}, item.id, data.outcome

        return self._mutate(session_id, data, "result_recorded", change)

    def record_outcomes(self, session_id: str, data: RecordOutcomes) -> Receipt:
        """Apply a bounded outcome batch in one revision and one SQLite transaction."""
        payload = data.model_dump(mode="json")
        for entry in payload["outcomes"]:
            if entry["completed_discovery"] is None:
                del entry["completed_discovery"]
        digest = _digest(("outcomes_recorded", session_id, payload))
        with self.store.transaction(write=True) as db:
            previous = _replay(db, data.request_id, digest)
            if previous:
                return previous
            bundle = load_session(db, session_id)
            header = bundle.session
            _check_revision(header, data.expected_revision)
            if header.status in TERMINAL:
                raise SessionError(
                    "session_closed", "This session has reached its terminal state."
                )
            if header.revision >= 499:
                raise SessionError(
                    "session_limit",
                    "Reserve the final revision for completion or cancellation.",
                )
            now = max(self.clock(), header.updated_at)
            activity_outcomes, finding_ids = self._apply_outcomes_in_transaction(
                db, session_id, bundle, now, data.outcomes
            )
            revision = header.revision + 1
            updated_header = header.model_copy(
                update={"revision": revision, "updated_at": now}
            )
            cursor = db.execute(
                "UPDATE sessions SET revision=?, updated_at=?, document=? WHERE id=? AND revision=?",
                (
                    revision,
                    now.isoformat(),
                    updated_header.model_dump_json(),
                    session_id,
                    data.expected_revision,
                ),
            )
            if cursor.rowcount != 1:
                raise SessionError(
                    "revision_conflict",
                    "Reload the current session before retrying.",
                    expected_revision=data.expected_revision,
                    state_changed=False,
                )
            insert_activity(
                db,
                session_id,
                Activity(
                    revision=revision,
                    kind="outcomes_recorded",
                    timestamp=now,
                    note=f"Recorded {len(activity_outcomes)} outcomes.",
                    outcomes=tuple(activity_outcomes),
                    finding_ids=tuple(finding_ids),
                ),
            )
            receipt = Receipt(
                session_id=session_id,
                revision=revision,
                recorded=len(activity_outcomes),
                finding_ids=tuple(finding_ids),
                investigation_ids=tuple(
                    item.investigation_id for item in activity_outcomes
                ),
            )
            _store_request(db, data.request_id, digest, receipt)
            return receipt

    def _apply_outcomes_in_transaction(
        self,
        db: sqlite3.Connection,
        session_id: str,
        bundle: SessionExport,
        now: datetime,
        outcomes: tuple[InvestigationOutcome, ...],
        *,
        advisory_budget: bool = False,
        outcome_revision: int | None = None,
        follows: tuple[str | None, ...] = (),
    ) -> tuple[tuple[ActivityOutcome, ...], tuple[str, ...]]:
        """Apply outcome reports inside an open write transaction.

        ``advisory_budget`` accepts already executed work beyond the declared
        investigation budget while the hard investigation limit still applies.
        ``outcome_revision`` is the revision of the outcome activity when a
        routine write records registration events earlier in the transaction.
        ``follows`` names, per report, the saved investigation it continues.
        """
        outcome_revision = outcome_revision or bundle.session.revision + 1
        investigations = {item.id: item for item in bundle.investigations}
        owners = evidence_targets(bundle)
        activity_outcomes: list[ActivityOutcome] = []
        finding_ids: list[str] = []
        revised: dict[str, Finding] = {}
        resolved_investigation_ids: set[str] = set()
        for index, report in enumerate(outcomes):
            field = f"request.outcomes.{index}"
            item = (
                investigations.get(report.investigation_id)
                if report.investigation_id is not None
                else next(
                    (
                        candidate
                        # Prefer an in-progress investigation for this candidate;
                        # finished attempts never absorb a later outcome.
                        for candidate in sorted(
                            bundle.investigations,
                            key=lambda record: record.status != "in_progress",
                        )
                        if report.candidate_id in candidate.candidate_ids
                    ),
                    None,
                )
            )
            registered_in_batch = report.completed_discovery is not None
            continued = follows[index] if index < len(follows) else None
            if report.completed_discovery is not None:
                spec = self._completed_discovery_spec(
                    bundle,
                    report.completed_discovery,
                    f"{field}.completed_discovery",
                    tuple(note.reference for note in report.evidence),
                )
                if continued:
                    spec = spec.model_copy(
                        update={"repeat_rationale": f"Continues {continued}."}
                    )
                try:
                    item = self._register_in_transaction(
                        db,
                        session_id,
                        bundle.model_copy(
                            update={"investigations": tuple(investigations.values())}
                        ),
                        now,
                        spec,
                        previously_executed=True,
                        advisory_budget=advisory_budget,
                    )
                except SessionError as error:
                    error.field = f"{field}.completed_discovery"
                    raise
                investigations[item.id] = item
                item = item.model_copy(update={"status": "in_progress"})
            if item is None:
                raise SessionError(
                    "investigation_not_found",
                    "Use an investigation from this session.",
                    field=f"{field}.{'investigation_id' if report.investigation_id else 'candidate_id'}",
                )
            if item.id in resolved_investigation_ids:
                raise SessionError(
                    "duplicate_investigation",
                    "An investigation can appear only once in an outcome batch, even when aliases are used.",
                )
            resolved_investigation_ids.add(item.id)
            if item.status != "in_progress":
                raise SessionError(
                    "invalid_transition",
                    "Start each investigation before recording its outcome.",
                    field=f"{field}.{'investigation_id' if report.investigation_id else 'candidate_id'}",
                )
            if item.agent_effort_seconds + report.agent_effort_seconds > 100_000:
                raise SessionError(
                    "invalid_result",
                    "Cumulative agent-reported effort cannot exceed 100000 seconds.",
                )
            check_evidence_target(
                owners,
                item,
                tuple(note.reference for note in report.evidence),
                field,
                related_targets(bundle, item),
            )
            if report.outcome == "blocked":
                updated = item.model_copy(
                    update={
                        "status": "blocked",
                        "outcome_revision": outcome_revision,
                        "progress_rationale": report.blocked_reason,
                        "partial_observations": report.observations,
                        "partial_evidence": report.evidence,
                        "partial_executed_variations": report.executed_variations,
                        "interactions": item.interactions + report.interactions,
                        "agent_effort_seconds": item.agent_effort_seconds
                        + report.agent_effort_seconds,
                        "updated_at": now,
                    }
                )
                activity_status: Literal["blocked", "finished"] = "blocked"
                activity_outcome = None
            else:
                updated = item.model_copy(
                    update={
                        "status": "finished",
                        "outcome_revision": outcome_revision,
                        "outcome": report.outcome,
                        "observations": report.observations,
                        "evidence": _merge_evidence(item.evidence, report.evidence),
                        "confidence": report.confidence,
                        "executed_variations": report.executed_variations,
                        "interactions": item.interactions + report.interactions,
                        "agent_effort_seconds": item.agent_effort_seconds
                        + report.agent_effort_seconds,
                        "updated_at": now,
                    }
                )
                _checked_result(updated)
                activity_status = "finished"
                activity_outcome = report.outcome
            if continued:
                updated = updated.model_copy(update={"follows": continued})
            db.execute(
                "UPDATE investigations SET document=? WHERE session_id=? AND id=?",
                (updated.model_dump_json(), session_id, item.id),
            )
            if report.finding is not None:
                try:
                    _checked_finding(updated, report.finding)
                except SessionError as error:
                    error.field = f"{field}.finding"
                    raise
                if len(bundle.findings) + len(finding_ids) >= 100:
                    raise SessionError(
                        "session_limit", "The finding limit was reached."
                    )
                if any(
                    finding.investigation_id == item.id
                    and finding.report.classification == report.finding.classification
                    and clean(finding.report.title) == clean(report.finding.title)
                    for finding in bundle.findings
                ):
                    raise SessionError(
                        "duplicate_finding",
                        "This investigation already has a matching finding.",
                    )
                earlier = _followed_finding(
                    bundle, investigations, item, report.finding, revised
                )
                if earlier is not None:
                    # The same fact seen again by a follow-up: keep one finding and
                    # attach a note to it. Its evidence stays tied to the investigation
                    # that recorded it; the follow-up's own result is kept.
                    seen = f"Seen again in {item.id}: {report.finding.actual_behavior}"[
                        :500
                    ]
                    if (
                        seen not in earlier.report.limitations
                        and len(earlier.report.limitations) < 8
                    ):
                        merged = earlier.model_copy(
                            update={
                                "report": earlier.report.model_copy(
                                    update={
                                        "limitations": (
                                            *earlier.report.limitations,
                                            seen,
                                        )
                                    }
                                )
                            }
                        )
                        db.execute(
                            "UPDATE findings SET document=? WHERE session_id=? AND id=?",
                            (merged.model_dump_json(), session_id, earlier.id),
                        )
                        revised[earlier.id] = merged
                else:
                    finding = Finding(
                        id=_id("FND"),
                        investigation_id=item.id,
                        report=report.finding,
                        created_at=now,
                    )
                    insert_finding(db, session_id, finding)
                    finding_ids.append(finding.id)
            activity_outcomes.append(
                ActivityOutcome(
                    investigation_id=item.id,
                    status=activity_status,
                    registered_in_batch=registered_in_batch,
                    outcome=activity_outcome,
                    interaction_delta=report.interactions,
                    effort_seconds=report.agent_effort_seconds,
                )
            )
        return tuple(activity_outcomes), tuple(finding_ids)

    def lookup_request(self, request_id: str) -> Receipt | None:
        """Return the stored receipt of a committed request, if any."""
        with self.store.transaction() as db:
            row = db.execute(
                "SELECT receipt FROM requests WHERE id = ?", (request_id,)
            ).fetchone()
        return None if row is None else Receipt.model_validate_json(row[0])

    def routine_replayed(
        self, session_id: str, request_id: str, payload: object, kind: EventKind
    ) -> bool:
        """Whether ``routine_write`` would return a stored receipt for this request."""
        digest = _digest(("routine", kind, session_id, payload))
        with self.store.transaction() as db:
            try:
                return _replay(db, request_id, digest) is not None
            except SessionError:
                return False  # a conflicting reuse: routine_write reports it

    def routine_write(
        self,
        session_id: str,
        request_id: str,
        payload: object,
        expected_revision: int | None,
        kind: EventKind,
        apply: RoutineMutation,
    ) -> tuple[Receipt, bool]:
        """Apply one routine-contract write in a single SQLite write transaction.

        The session is read inside the ``BEGIN IMMEDIATE`` transaction, so the
        callback validates against the latest committed state, including
        authorization. ``expected_revision`` is an optional optimistic check;
        without it the write still commits only if the revision read in this
        transaction is unchanged. The callback only appends records or closes
        records whose state it re-reads here. An identical ``request_id`` and
        payload returns the stored receipt and ``True``.
        """
        digest = _digest(("routine", kind, session_id, payload))
        with self.store.transaction(write=True) as db:
            previous = _replay(db, request_id, digest)
            if previous:
                return previous, True
            bundle = load_session(db, session_id)
            header = bundle.session
            if expected_revision is not None:
                _check_revision(header, expected_revision)
            if header.status in TERMINAL:
                raise SessionError(
                    "session_closed", "This session has reached its terminal state."
                )
            if header.revision >= 499:
                raise SessionError(
                    "session_limit",
                    "Reserve the final revision for completion or cancellation.",
                )
            now = max(self.clock(), header.updated_at)
            first = header.revision + 1
            change = apply(db, bundle, now, first)
            revision = first + 2 * len(change.registered)
            if revision >= 500:
                raise SessionError(
                    "session_limit",
                    "This batch would exceed the session history; record fewer outcomes or start a follow-up session.",
                )
            for index, (investigation_id, rationale) in enumerate(change.registered):
                insert_activity(
                    db,
                    session_id,
                    Activity(
                        revision=first + 2 * index,
                        kind="investigation_registered",
                        entity_id=investigation_id,
                        note=rationale,
                        timestamp=now,
                    ),
                )
                insert_activity(
                    db,
                    session_id,
                    Activity(
                        revision=first + 2 * index + 1,
                        kind="investigation_progressed",
                        entity_id=investigation_id,
                        note="Executed work reported with its outcome.",
                        progress_status="in_progress",
                        timestamp=now,
                    ),
                )
            updated = header.model_copy(
                update={"revision": revision, "updated_at": now}
            )
            cursor = db.execute(
                "UPDATE sessions SET revision=?, updated_at=?, document=? WHERE id=? AND revision=?",
                (
                    revision,
                    now.isoformat(),
                    updated.model_dump_json(),
                    session_id,
                    header.revision,
                ),
            )
            if cursor.rowcount != 1:
                raise SessionError(
                    "revision_conflict",
                    "Reload the current session before retrying.",
                    current_revision=header.revision,
                    state_changed=False,
                )
            insert_activity(
                db,
                session_id,
                Activity(
                    revision=revision,
                    kind=kind,
                    timestamp=now,
                    note=change.note,
                    outcomes=change.outcomes,
                    finding_ids=change.finding_ids,
                ),
            )
            receipt = Receipt(
                session_id=session_id,
                revision=revision,
                recorded=len(change.outcomes) or None,
                finding_ids=change.finding_ids,
                investigation_ids=tuple(
                    item.investigation_id for item in change.outcomes
                ),
            )
            _store_request(db, request_id, digest, receipt)
            return receipt, False

    def record_observations_in(
        self,
        db: sqlite3.Connection,
        session_id: str,
        batch: ObservationBatch,
        bundle: SessionExport,
        now: datetime,
        revision: int,
    ) -> SessionExport:
        """Record observations inside a routine write and return the fresh bundle."""
        self._record_observations_in_transaction(
            db,
            session_id,
            batch.model_copy(update={"expected_revision": bundle.session.revision}),
            bundle,
            now,
            revision,
        )
        return load_session(db, session_id)

    def record_relationships_in(
        self,
        db: sqlite3.Connection,
        session_id: str,
        relationships: tuple[RelationshipDraft, ...],
        revision: int,
    ) -> SessionExport:
        """Relate already saved observations inside a routine write (no new facts).

        Every draft must cite saved observation IDs of this session; batch keys
        are not available here because no observation is written.
        """
        known = {
            row[0]
            for row in db.execute(
                "SELECT id FROM observations WHERE session_id = ?", (session_id,)
            )
        }
        for item in relationships:
            references = tuple(sorted(set(item.observation_ids)))
            if item.observation_keys or not set(references) <= known:
                raise SessionError(
                    "invalid_relationship",
                    "A relationship references an observation outside this session.",
                )
            self._store_relationship(db, session_id, item, references, revision)
        if (
            db.execute(
                "SELECT COUNT(*) FROM relationships WHERE session_id = ?",
                (session_id,),
            ).fetchone()[0]
            > MAX_RELATIONSHIPS
        ):
            raise SessionError(
                "observation_limit",
                "The session observation history is full. Start a follow-up session.",
            )
        return load_session(db, session_id)

    def apply_outcomes_in(
        self,
        db: sqlite3.Connection,
        session_id: str,
        bundle: SessionExport,
        now: datetime,
        outcomes: tuple[InvestigationOutcome, ...],
        outcome_revision: int,
        follows: tuple[str | None, ...] = (),
    ) -> tuple[tuple[ActivityOutcome, ...], tuple[str, ...]]:
        """Close investigations inside a routine write; budgets are advisory."""
        return self._apply_outcomes_in_transaction(
            db,
            session_id,
            bundle,
            now,
            outcomes,
            advisory_budget=True,
            outcome_revision=outcome_revision,
            follows=follows,
        )

    def register_executed_in(
        self,
        db: sqlite3.Connection,
        session_id: str,
        bundle: SessionExport,
        now: datetime,
        spec: InvestigationSpec,
    ) -> Investigation:
        """Register already executed work inside a routine write.

        The saved authorization and current surfaces are checked again here.
        The caller records registration and start as separate activities of the
        same transaction, so validators that predate the routine contract can
        still read the history.
        """
        item = self._register_in_transaction(
            db,
            session_id,
            bundle,
            now,
            spec,
            previously_executed=True,
            advisory_budget=True,
        )
        return item.model_copy(update={"status": "in_progress"})

    def record_finding(self, session_id: str, data: FindingWrite) -> Receipt:
        def change(
            db: sqlite3.Connection, bundle: SessionExport, now: datetime
        ) -> tuple[dict[str, object], str | None, str | None]:
            item = _find_investigation(bundle, data.investigation_id)
            _checked_finding(item, data.report)
            if len(bundle.findings) >= 100:
                raise SessionError("session_limit", "The finding limit was reached.")
            if any(
                finding.investigation_id == item.id
                and finding.report.classification == data.report.classification
                and clean(finding.report.title) == clean(data.report.title)
                for finding in bundle.findings
            ):
                raise SessionError(
                    "duplicate_finding",
                    "This investigation already has a matching finding.",
                )
            finding = Finding(
                id=_id("FND"),
                investigation_id=item.id,
                report=data.report,
                created_at=now,
            )
            insert_finding(db, session_id, finding)
            return {}, finding.id, data.report.classification

        return self._mutate(session_id, data, "finding_recorded", change)

    def _recommend(
        self,
        bundle: SessionExport,
        coverage: Coverage,
        budget: BudgetStatus,
        limit: int,
    ) -> tuple[Recommendation, ...]:
        same_catalog = self.catalog_fingerprint == bundle.session.catalog_fingerprint
        return recommend(
            bundle,
            coverage,
            budget,
            self.retrieval if same_catalog else None,
            self.planner if same_catalog else None,
            limit,
            ranked=self._ranked(bundle, budget, limit) if same_catalog else None,
        )

    def _ranked(
        self, bundle: SessionExport, budget: BudgetStatus, limit: int
    ) -> tuple[Recommendation, ...] | None:
        """The authoritative candidate shortlist, as routine explore_next ranks it.

        ``None`` means no authoritative shortlist is available (no planner, or
        planning failed); an empty tuple means the shortlist is empty.
        """
        if self.planner is None:
            return None
        if (
            bundle.session.status != "active"
            or not bundle.registration_slots
            or "investigations" in budget.exhausted
        ):
            return ()
        from ..hypothesis_planner import HypothesisPlanner
        from ..recommendation import shortlist
        from ..retrieval import EntryNotFoundError
        from ..retrieval_index import IndexError as RetrievalIndexError

        try:
            pairs, _, planned = shortlist(
                HypothesisPlanner(self.planner),
                self,
                bundle.session.id,
                remaining_interactions=budget.interactions.remaining,
            )
        except (
            SessionError,
            ValueError,
            sqlite3.Error,
            RetrievalIndexError,
            EntryNotFoundError,
        ):
            # Checkpoints still work, from lifecycle state and the catalog
            # fallback, if planning fails (for example an unreadable index).
            return None
        if not planned.plan.candidates and "missing_application_context" in (
            planned.plan.diagnostics
        ):
            # Without observed application context the planner has nothing to
            # rank; the registered-opportunity suggestions remain the guidance.
            return None
        ranked: list[Recommendation] = []
        floor = 100.0
        for index, (candidate, surface) in enumerate(pairs[: max(limit, 1)]):
            # Keep the shortlist order inside the merged, priority-sorted list.
            floor = round(min(candidate.score, floor - 0.001 if index else floor), 4)
            ranked.append(
                Recommendation.model_validate(
                    {
                        "kind": "investigate",
                        "reason": (
                            f"Ranked candidate ({candidate.state}): {candidate.objective}"
                        )[:400],
                        "opportunity_id": opportunity_id(surface),
                        "hypothesis_id": candidate.id,
                        "knowledge_ids": candidate.knowledge_ids,
                        "cost": candidate.effort,
                        "estimated_interactions": ESTIMATED_INTERACTIONS[
                            candidate.effort
                        ],
                        "relevance": candidate.score,
                        "contributions": {
                            "value_model": candidate.score,
                            "shortlist_order": round(floor - candidate.score, 4),
                        },
                        "priority": floor,
                    }
                )
            )
        return tuple(ranked)

    def coverage(self, session_id: str) -> Coverage:
        return coverage_for(self.snapshot(session_id))

    def recommendations(
        self, session_id: str, limit: int = 5
    ) -> tuple[Recommendation, ...]:
        bundle = self.snapshot(session_id)
        return self._recommend(
            bundle, coverage_for(bundle), budget_for(bundle, self.clock()), limit
        )

    def checkpoint(
        self, session_id: str, known_revision: int | None = None
    ) -> Checkpoint:
        bundle = self.snapshot(session_id)
        return self._checkpoint(bundle, coverage_for(bundle), known_revision)

    def _checkpoint(
        self,
        bundle: SessionExport,
        coverage: Coverage,
        known_revision: int | None = None,
    ) -> Checkpoint:
        header = bundle.session
        if known_revision is not None and known_revision > header.revision:
            raise SessionError(
                "future_revision",
                "This database is older than the supplied checkpoint. Verify the database before writing.",
            )
        current = bundle.contexts[-1]
        budget = budget_for(bundle, self.clock())
        active: list[InvestigationSummary] = []
        completed: list[InvestigationSummary] = []
        for item in bundle.investigations:
            group = completed if item.status == "finished" else active
            group.append(
                InvestigationSummary(
                    id=item.id,
                    opportunity_id=item.spec.opportunity_id,
                    context_revision=item.context_revision,
                    hypothesis=item.spec.hypothesis,
                    status=item.status,
                    outcome=item.outcome,
                )
            )
        findings = [
            FindingSummary(
                id=item.id,
                investigation_id=item.investigation_id,
                title=item.report.title,
                classification=item.report.classification,
            )
            for item in bundle.findings
            if item.report.classification in {"confirmed_defect", "suspected_defect"}
        ]
        gaps = [
            item
            for item in coverage.opportunities
            if item.status not in {"evaluated", "not_applicable", "out_of_scope"}
        ]
        return Checkpoint(
            session=_summary(header),
            charter=header.charter,
            scope=header.scope,
            constraints=header.constraints,
            current_context=current,
            catalog_fingerprint=header.catalog_fingerprint,
            authorization_manifest=header.authorization_manifest,
            completion_rationale=header.completion_rationale,
            catalog_state=(
                "unavailable"
                if self.retrieval is None
                else "matched"
                if self.catalog_fingerprint == header.catalog_fingerprint
                else "changed"
            ),
            active=tuple(active[-6:]),
            completed=tuple(completed[-6:]),
            findings=tuple(findings[-6:]),
            gaps=tuple(gaps[:8]),
            unresolved_questions=current.context.questions,
            budget=budget,
            lifecycle=lifecycle_for(bundle, coverage, budget),
            recommendations=self._recommend(bundle, coverage, budget, 5),
            stale=known_revision is not None and known_revision < header.revision,
            truncated=max(len(active), len(completed), len(findings)) > 6
            or len(gaps) > 8,
        )

    def report(
        self,
        session_id: str,
        detail: Detail = "compact",
        *,
        limit: int = 5,
        offset: int = 0,
    ) -> SessionReport:
        bundle = self.snapshot(session_id)
        coverage = coverage_for(bundle)
        checkpoint = self._checkpoint(bundle, coverage)
        end = offset + limit
        investigations = bundle.investigations if detail == "detailed" else ()
        findings = bundle.findings if detail in {"detailed", "defects"} else ()
        activities = bundle.activities if detail == "detailed" else ()
        return SessionReport(
            checkpoint=checkpoint,
            coverage=coverage,
            detail=detail,
            offset=offset,
            investigations=investigations[offset:end],
            findings=findings[offset:end],
            activities=activities[offset:end],
            has_more=max(len(investigations), len(findings), len(activities)) > end,
        )

    def export(self, session_id: str) -> bytes:
        payload = self.snapshot(session_id).model_dump_json(indent=2).encode()
        if len(payload) > MAX_EXPORT_BYTES:
            raise SessionError(
                "export_limit", "The session export exceeds the supported size."
            )
        return payload

    def import_bundle(self, payload: bytes) -> Receipt:
        if len(payload) > MAX_EXPORT_BYTES:
            raise SessionError("import_limit", "The import exceeds the supported size.")
        try:
            bundle = SessionExport.model_validate_json(payload)
        except ValidationError as error:
            if any(
                "Authorization manifest content" in str(issue.get("msg", ""))
                for issue in error.errors(include_input=False)
            ):
                raise SessionError(
                    "authorization_provenance_altered",
                    "The exported authorization manifest does not match its recorded scope. Recover an intact export and resolve the mismatch before importing.",
                ) from None
            raise
        if bool(bundle.session.planning_contract) != self.routine3:
            raise SessionError(
                "invalid_session_data",
                "Use the original contract and store for this export.",
            )
        if (
            bundle.session.authorization_manifest is not None
            and scope_authorization_conflicts(bundle.session.scope)
        ):
            raise SessionError(
                "authorization_conflict",
                "The imported manifest contains overlapping allowed and prohibited scope. Recover the original structured authorization and resolve the conflict before importing.",
            )
        _validate_bundle(bundle)
        with self.store.transaction(write=True) as db:
            if db.execute(
                "SELECT 1 FROM sessions WHERE id=?", (bundle.session.id,)
            ).fetchone():
                raise SessionError(
                    "session_collision",
                    "That session identifier already exists in this database.",
                )
            store_session(db, bundle)
        return Receipt(session_id=bundle.session.id, revision=bundle.session.revision)

    def delete(
        self,
        session_id: str,
        expected_revision: int,
        confirm: str,
        *,
        forget: Callable[[str], object] | None = None,
    ) -> None:
        """Delete one session.

        ``forget`` clears data kept outside this database. It runs after every check
        and before the session goes, so a failure leaves a deletion that can be
        repeated.
        """
        if confirm != session_id:
            raise SessionError(
                "confirmation_required",
                "Repeat the exact session ID to confirm deletion.",
            )
        with self.store.transaction(write=True) as db:
            header = get_header(db, session_id)
            _check_revision(header, expected_revision)
            if forget is not None:
                forget(session_id)
            db.execute("PRAGMA secure_delete = ON")
            db.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        self.store.compact()


def _validate_bundle(bundle: SessionExport) -> None:
    header = bundle.session
    contexts = {item.revision: item for item in bundle.contexts}
    events = {item.revision: item for item in bundle.activities}
    if (
        tuple(item.revision for item in bundle.contexts)
        != tuple(range(1, header.context_revision + 1))
        or tuple(item.revision for item in bundle.activities)
        != tuple(range(1, header.revision + 1))
        or bundle.activities[0].kind != "created"
        or bundle.activities[0].timestamp != header.created_at
        or bundle.activities[-1].timestamp != header.updated_at
        or any(
            left.timestamp > right.timestamp
            for left, right in zip(
                bundle.activities, bundle.activities[1:], strict=False
            )
        )
        or (header.active_since is not None) != (header.status == "active")
        or (header.completion_rationale is not None) != (header.status in TERMINAL)
    ):
        raise SessionError(
            "invalid_import",
            "Export revisions, timestamps or session state are inconsistent.",
        )
    status: SessionStatus = "created"
    active_since = None
    elapsed_seconds = 0.0
    completion_rationale = None
    session_states: dict[int, SessionStatus] = {}
    for event in bundle.activities:
        if status in TERMINAL:
            raise SessionError(
                "invalid_import",
                "The activity history continues after a terminal state.",
            )
        session_states[event.revision] = status
        if event.kind != "status_changed":
            continue
        next_status = next(
            (
                candidate
                for candidate in SESSION_TRANSITIONS[status]
                if candidate == event.entity_id
            ),
            None,
        )
        if next_status is None or not event.note:
            raise SessionError(
                "invalid_import",
                "The imported activity history has an invalid status transition.",
            )
        if active_since is not None:
            elapsed_seconds += (event.timestamp - active_since).total_seconds()
        active_since = event.timestamp if next_status == "active" else None
        completion_rationale = event.note if next_status in TERMINAL else None
        status = next_status
    if (
        status != header.status
        or elapsed_seconds != header.elapsed_seconds
        or active_since != header.active_since
        or completion_rationale != header.completion_rationale
    ):
        raise SessionError(
            "invalid_import",
            "The imported session state or time budget disagrees with its history.",
        )
    if (
        sum(event.kind == "created" for event in bundle.activities) != 1
        or sum(event.kind == "context_updated" for event in bundle.activities)
        != len(contexts) - 1
    ):
        raise SessionError(
            "invalid_import", "The imported context history is incomplete."
        )
    for context in bundle.contexts:
        context_event = events.get(context.session_revision)
        if (
            context_event is None
            or context_event.timestamp != context.created_at
            or (context.revision == 1 and context_event.kind != "created")
            or (
                context.revision > 1
                and (
                    context_event.kind != "context_updated"
                    or context_event.entity_id != str(context.revision)
                )
            )
        ):
            raise SessionError(
                "invalid_import",
                "An imported context does not match its activity record.",
            )
    investigations = {item.id: item for item in bundle.investigations}
    founding = {
        event.entity_id
        for event in bundle.activities
        if event.kind == "investigation_registered"
    }
    founding.update(
        outcome.investigation_id
        for event in bundle.activities
        if event.kind == "outcomes_recorded"
        for outcome in event.outcomes
        if outcome.registered_in_batch
    )
    findings = {
        event.entity_id
        for event in bundle.activities
        if event.kind == "finding_recorded"
    }
    findings.update(
        finding_id
        for event in bundle.activities
        if event.kind == "outcomes_recorded"
        for finding_id in event.finding_ids
    )
    if (
        len(investigations) != len(bundle.investigations)
        or founding != investigations.keys()
        or len({item.id for item in bundle.findings}) != len(bundle.findings)
        or findings != {item.id for item in bundle.findings}
    ):
        raise SessionError(
            "invalid_import",
            "An imported investigation or finding has an invalid identity.",
        )
    progress: dict[str, InvestigationStatus] = {}
    result_outcomes: dict[str, str | None] = {}
    interactions: dict[str, int] = {}
    effort_seconds: dict[str, int] = {}
    for event in bundle.activities:
        if event.kind not in {
            "investigation_registered",
            "investigation_progressed",
            "result_recorded",
            "interactions_reported",
            "outcomes_recorded",
        }:
            continue
        key = event.entity_id or ""
        if event.kind == "investigation_registered":
            if (
                key in progress
                or investigations[key].created_at != event.timestamp
                or session_states[event.revision] != "active"
            ):
                raise SessionError(
                    "invalid_import", "Invalid investigation registration history."
                )
            progress[key] = "planned"
            interactions[key] = 0
            effort_seconds[key] = 0
            continue
        if event.kind == "outcomes_recorded":
            for outcome in event.outcomes:
                target = outcome.investigation_id
                prior_status = progress.get(target)
                if outcome.registered_in_batch:
                    item = investigations.get(target)
                    if (
                        prior_status is not None
                        or item is None
                        or item.created_at != event.timestamp
                        or item.spec.spontaneous_discovery is None
                        or outcome.status != "finished"
                        or not item.executed_variations
                        or session_states[event.revision] != "active"
                    ):
                        raise SessionError(
                            "invalid_import",
                            "Invalid discovery registration in outcome history.",
                        )
                    prior_status = "in_progress"
                    interactions[target] = 0
                    effort_seconds[target] = 0
                if (
                    prior_status is None
                    or prior_status != "in_progress"
                    or (
                        outcome.status != "finished"
                        and outcome.status
                        not in INVESTIGATION_TRANSITIONS[prior_status]
                    )
                ):
                    raise SessionError(
                        "invalid_import",
                        "Outcome batch has an invalid investigation transition.",
                    )
                progress[target] = outcome.status
                interactions[target] += outcome.interaction_delta
                effort_seconds[target] += outcome.effort_seconds
                if outcome.status == "finished":
                    result_outcomes[target] = outcome.outcome
            continue
        state = progress.get(key)
        if state is None:
            raise SessionError(
                "invalid_import", "Investigation activity precedes registration."
            )
        if event.kind == "investigation_progressed":
            if event.progress_status not in INVESTIGATION_TRANSITIONS[state]:
                raise SessionError(
                    "invalid_import", "Invalid investigation progress history."
                )
            if (
                event.progress_status == "in_progress"
                and session_states[event.revision] != "active"
            ):
                raise SessionError(
                    "invalid_import",
                    "An investigation started while its session was inactive.",
                )
            progress[key] = event.progress_status
        else:
            if state != "in_progress":
                raise SessionError(
                    "invalid_import",
                    "Result or interactions require a started investigation.",
                )
            interactions[key] += event.interaction_delta
            effort_seconds[key] += event.effort_delta
            if event.kind == "result_recorded":
                progress[key] = "finished"
                result_outcomes[key] = event.note
    known_identities = set()
    for item in bundle.investigations:
        context_version = contexts.get(item.context_revision)
        pre_result_evidence = (
            tuple(
                Evidence(
                    reference=handle,
                    observation=item.spec.spontaneous_discovery.actual_behavior,
                )
                for handle in item.spec.spontaneous_discovery.evidence
            )
            if item.spec.spontaneous_discovery is not None
            else ()
        )
        if (
            context_version is None
            or item.status != progress[item.id]
            or item.interactions != interactions[item.id]
            or item.agent_effort_seconds != effort_seconds[item.id]
            or (
                item.status == "finished"
                and result_outcomes.get(item.id) != item.outcome
            )
            or surfaces(header.scope, context_version.context, bundle.observations).get(
                item.spec.opportunity_id
            )
            != item.surface
            or not header.scope.permits(item.surface)
            or item.identity
            != investigation_identity(item.spec, item.surface, item.context_revision)
            or (item.identity in known_identities and not item.spec.repeat_rationale)
            or (
                item.status != "finished"
                and (
                    item.outcome != "not_evaluated"
                    or item.evidence != pre_result_evidence
                    or item.observations
                )
            )
            or (item.status == "finished" and not item.observations)
            or (item.follows is not None and item.follows not in investigations)
            or (
                item.spec.source.catalog_fingerprint is not None
                and item.spec.source.catalog_fingerprint != header.catalog_fingerprint
            )
            or not header.created_at
            <= item.created_at
            <= item.updated_at
            <= header.updated_at
        ):
            raise SessionError(
                "invalid_import",
                "The imported investigation conflicts with the recorded scope or context.",
            )
        known_identities.add(item.identity)
        _checked_result(item)
    for finding in bundle.findings:
        record = investigations.get(finding.investigation_id)
        if (
            record is None
            or not record.updated_at <= finding.created_at <= header.updated_at
        ):
            raise SessionError(
                "invalid_import", "A finding has no linked investigation result."
            )
        _checked_finding(record, finding.report)

    observation_records: dict[str, Observation] = {}
    observation_fingerprints: set[str] = set()
    for observation_data in bundle.observations:
        try:
            observation_record = Observation.model_validate(observation_data.document)
            fingerprint = observation_data.fingerprint
            created = observation_data.created_revision
            updated = observation_data.updated_revision
        except (KeyError, TypeError, ValueError) as error:
            raise SessionError(
                "invalid_import", "An imported observation is malformed."
            ) from error
        observation_event = events.get(updated)
        observation_created_event = events.get(created)
        if (
            observation_record.id != observation_data.id
            or observation_record.id
            not in {
                stable_id("OBS", (header.id, fingerprint)),
                # An untargeted observation later enriched with its target
                # keeps the ID derived from its original untargeted fingerprint.
                stable_id(
                    "OBS",
                    (
                        header.id,
                        observation_fingerprint(
                            observation_record.observation.model_copy(
                                update={"target": None}
                            )
                        ),
                    ),
                ),
            }
            or observation_record.fingerprint != fingerprint
            or observation_record.created_revision != created
            or observation_record.updated_revision != updated
            or not 1 <= created <= updated <= header.revision
            or observation_event is None
            or observation_event.kind != "observations_recorded"
            or observation_created_event is None
            or observation_created_event.kind != "observations_recorded"
            or fingerprint in observation_fingerprints
            or observation_record.id in observation_records
            or observation_fingerprint(observation_record.observation) != fingerprint
            or not _observation_in_scope(header.scope, observation_record.observation)
        ):
            raise SessionError(
                "invalid_import", "An imported observation has inconsistent provenance."
            )
        observation_records[observation_record.id] = observation_record
        observation_fingerprints.add(fingerprint)

    relationship_ids: set[str] = set()
    relationship_fingerprints: set[str] = set()
    for relationship_data in bundle.relationships:
        try:
            relationship_record = Relationship.model_validate(
                relationship_data.document
            )
            fingerprint = relationship_data.fingerprint
            created = relationship_data.created_revision
            updated = relationship_data.updated_revision
            references = relationship_data.observation_ids
        except (KeyError, TypeError, ValueError) as error:
            raise SessionError(
                "invalid_import", "An imported relationship is malformed."
            ) from error
        relationship_event = events.get(updated)
        relationship_created_event = events.get(created)
        draft = RelationshipDraft(
            kind=relationship_record.kind,
            observation_ids=references,
            description=relationship_record.description,
            provenance=relationship_record.provenance,
            confidence=relationship_record.confidence,
        )
        if (
            relationship_record.id != relationship_data.id
            or relationship_record.id != stable_id("REL", (header.id, fingerprint))
            or relationship_record.fingerprint != fingerprint
            or relationship_record.created_revision != created
            or relationship_record.updated_revision != updated
            or tuple(sorted(relationship_record.observation_ids))
            != tuple(sorted(references))
            or not set(references) <= observation_records.keys()
            or not 1 <= created <= updated <= header.revision
            or relationship_event is None
            or relationship_event.kind != "observations_recorded"
            or relationship_created_event is None
            or relationship_created_event.kind != "observations_recorded"
            or fingerprint in relationship_fingerprints
            or relationship_record.id in relationship_ids
            or relationship_fingerprint(draft, references) != fingerprint
        ):
            raise SessionError(
                "invalid_import",
                "An imported relationship has inconsistent provenance.",
            )
        relationship_ids.add(relationship_record.id)
        relationship_fingerprints.add(fingerprint)
