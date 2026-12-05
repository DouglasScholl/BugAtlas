"""Transactional exploration sessions shared by CLI and MCP."""

import hashlib
import json
import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from ..context import clean
from ..heuristic_engine import HeuristicEngine
from ..retrieval import Retrieval
from .analysis import TERMINAL, budget_for, coverage_for, elapsed, recommend, surfaces
from .models import (
    Activity,
    BudgetStatus,
    Checkpoint,
    ContextChange,
    ContextVersion,
    Coverage,
    CreateSession,
    Detail,
    EventKind,
    Finding,
    FindingReport,
    FindingSummary,
    FindingWrite,
    Header,
    Investigation,
    InvestigationSpec,
    InvestigationStatus,
    InvestigationSummary,
    ManageInvestigation,
    ProgressInvestigation,
    Receipt,
    Recommendation,
    RegisterInvestigation,
    ReportInteractions,
    RequestID,
    SessionContext,
    SessionExport,
    SessionReport,
    SessionStatus,
    SessionSummary,
    StatusChange,
    Surface,
    TestResult,
    Write,
    surface_key,
)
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


def utc_now() -> datetime:
    return datetime.now(UTC)


def _id(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex}"


def _digest(value: object) -> str:
    payload = json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode()
    return hashlib.sha256(payload).hexdigest()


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


def _check_revision(header: Header, expected: int) -> None:
    if header.revision != expected:
        raise SessionError(
            "revision_conflict",
            f"Current session revision is {header.revision}. Reload and retry intentionally.",
        )


def _active(bundle: SessionExport, now: datetime) -> None:
    if bundle.session.status != "active":
        raise SessionError(
            "session_inactive", "Activate the session before starting an investigation."
        )
    if {"interactions", "active_seconds"}.intersection(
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
    ) -> None:
        if retrieval is not None and path.resolve() == retrieval.index:
            raise SessionError(
                "invalid_store", "Choose separate session and knowledge database paths."
            )
        self.store = SessionStore(path)
        self.catalog_fingerprint = catalog_fingerprint
        self.retrieval = retrieval
        self.planner = planner
        self.clock = clock

    def create(self, data: CreateSession, request_id: RequestID) -> Receipt:
        digest = _digest(("create", data.model_dump(mode="json")))
        with self.store.transaction(write=True) as db:
            previous = _replay(db, request_id, digest)
            if previous:
                return previous
            now = self.clock()
            header = Header(
                id=_id("SES"),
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
            receipt = Receipt(session_id=header.id, revision=1)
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
                    "revision_conflict", "Reload the current session before retrying."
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

        return self._mutate(session_id, data, "context_updated", change)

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
                    bundle.session.scope, bundle.contexts[-1].context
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
            _active(bundle, now)
            header = bundle.session
            spec = data.investigation
            current = surfaces(header.scope, bundle.contexts[-1].context)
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
                surface.hypothesis_id is not None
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
            if (
                any(item.identity == identity for item in bundle.investigations)
                and not spec.repeat_rationale
            ):
                raise SessionError(
                    "duplicate_investigation",
                    "Supply a rationale for a deliberate reproduction or regression investigation.",
                )
            budget = budget_for(bundle, now)
            if (
                len(bundle.investigations) >= 100
                or "investigations" in budget.exhausted
            ):
                raise SessionError(
                    "budget_exhausted", "The investigation limit is exhausted."
                )
            if (
                spec.source.hypothesis_id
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
                created_at=now,
                updated_at=now,
            )
            insert_investigation(db, session_id, item)
            return {}, item.id, spec.repeat_rationale

        return self._mutate(session_id, data, "investigation_registered", change)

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
            updated = item.model_copy(
                update={
                    "status": "finished",
                    "outcome": data.outcome,
                    "observations": data.observations,
                    "evidence": data.evidence,
                    "confidence": data.confidence,
                    "interactions": item.interactions + data.interactions,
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
        )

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
        bundle = SessionExport.model_validate_json(payload)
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

    def delete(self, session_id: str, expected_revision: int, confirm: str) -> None:
        if confirm != session_id:
            raise SessionError(
                "confirmation_required",
                "Repeat the exact session ID to confirm deletion.",
            )
        with self.store.transaction(write=True) as db:
            header = get_header(db, session_id)
            _check_revision(header, expected_revision)
            db.execute("DELETE FROM sessions WHERE id = ?", (session_id,))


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
    findings = {
        event.entity_id
        for event in bundle.activities
        if event.kind == "finding_recorded"
    }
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
    for event in bundle.activities:
        if event.kind not in {
            "investigation_registered",
            "investigation_progressed",
            "result_recorded",
            "interactions_reported",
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
            if event.kind == "result_recorded":
                progress[key] = "finished"
                result_outcomes[key] = event.note
    known_identities = set()
    for item in bundle.investigations:
        context_version = contexts.get(item.context_revision)
        if (
            context_version is None
            or item.status != progress[item.id]
            or item.interactions != interactions[item.id]
            or (
                item.status == "finished"
                and result_outcomes.get(item.id) != item.outcome
            )
            or surfaces(header.scope, context_version.context).get(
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
                    or item.evidence
                    or item.observations
                )
            )
            or (item.status == "finished" and not item.observations)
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
