import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from bugatlas.cli import main
from bugatlas.heuristic_engine import HeuristicEngine
from bugatlas.retrieval import Retrieval
from bugatlas.retrieval_index import IndexError as RetrievalIndexError
from bugatlas.retrieval_index import fingerprint
from bugatlas.sessions.analysis import (
    _recommendation,
    budget_for,
    coverage_for,
    lifecycle_for,
    opportunity_id,
    recommend,
)
from bugatlas.sessions.models import (
    AssociateCandidate,
    Budget,
    ContextChange,
    CreateSession,
    FindingReport,
    FindingWrite,
    HypothesisSource,
    InvestigationOutcome,
    InvestigationSpec,
    ProgressInvestigation,
    Receipt,
    RecordOutcomes,
    RegisterInvestigation,
    ReportInteractions,
    SessionContext,
    SessionScope,
    SpontaneousDiscovery,
    StatusChange,
    Surface,
    Target,
    authorization_digest,
    canonical_evidence_handle,
)
from bugatlas.sessions.models import TestResult as ResultWrite
from bugatlas.sessions.observations import (
    ObservationBatch,
    ObservationDraft,
    RelationshipDraft,
)
from bugatlas.sessions.service import SessionService
from bugatlas.sessions.store import SCHEMA_VERSION, SessionError, SessionStore

ROOT = Path(__file__).resolve().parents[2]
DIGEST = "a" * 64


def test_playwright_evidence_handles_are_deterministic_and_session_scoped() -> None:
    locator = r"C:\private\playwright\trace.zip"
    session_one = "SES-" + "1" * 32
    session_two = "SES-" + "2" * 32
    first = canonical_evidence_handle(session_one, locator)
    assert first == canonical_evidence_handle(session_one, locator)
    assert first != canonical_evidence_handle(session_one, locator.replace("\\", "/"))
    assert first != canonical_evidence_handle(session_two, locator)
    assert len(first) <= 80
    assert "/" not in first and "private" not in first


EDIT = Surface(
    target="tickets",
    component="form",
    operation="update",
    condition="dependent_values",
    workflow="ticket_edit",
    relationship="category_options",
)
DROPDOWN = Surface(
    target="tickets",
    component="dropdown",
    operation="update",
    condition="dependent_values",
)
READ = Surface(target="tickets", component="form", operation="read", state="saved")
OUT = Surface(target="production", component="form", operation="read")
OBSERVATION = {
    "reference": "fixture-reopen-1",
    "observation": "The dedicated ticket showed its previous title.",
}


@dataclass
class Clock:
    now: datetime = datetime(2026, 12, 1, 13, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


def charter(
    *,
    budget: Budget | None = None,
    seeds: tuple[Surface, ...] = (EDIT,),
    observed: tuple[Surface, ...] = (),
) -> CreateSession:
    return CreateSession(
        objective="Explore synthetic ticket editing",
        charter="Check authorized field dependencies on disposable tickets.",
        scope=SessionScope(
            environment="Fictional helpdesk fixture",
            targets=(
                Target(
                    id="tickets",
                    label="Dedicated tickets",
                    components=("form", "dropdown"),
                    operations=("update", "read"),
                    conditions=("dependent_values",),
                ),
            ),
            excluded_operations=("delete",),
            exclusions=("Production records are excluded.",),
            narrative_resolution="represented_by_structured_scope",
            seeds=seeds,
        ),
        context=SessionContext(
            summary="A ticket editor was supplied.",
            surfaces=observed,
            facts={"feature_dependency": "observed", "editable_record": "specified"},
        ),
        budget=budget or Budget(),
    )


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def service(tmp_path: Path, clock: Clock) -> SessionService:
    return SessionService(tmp_path / "sessions.db", DIGEST, clock=clock)


def status(
    service: SessionService, receipt: Receipt, target: str, key: str = "status"
) -> Receipt:
    return service.change_status(
        receipt.session_id,
        StatusChange.model_validate(
            {
                "expected_revision": receipt.revision,
                "request_id": f"{key}-{receipt.revision}",
                "status": target,
                "rationale": "Session fixture transition.",
            }
        ),
    )


def active(service: SessionService, setup: CreateSession | None = None) -> Receipt:
    return status(service, service.create(setup or charter(), "setup"), "active")


def register(
    service: SessionService,
    session: Receipt,
    *,
    scope: Surface = EDIT,
    oracle: bool = True,
    hypothesis: str = "An updated title may revert when reopened.",
    repeat: str | None = None,
    source: HypothesisSource | None = None,
    request: str = "register",
    cost: str = "low",
) -> Receipt:
    return service.manage_investigation(
        session.session_id,
        RegisterInvestigation(
            action="register",
            expected_revision=session.revision,
            request_id=f"{request}-{session.revision}",
            investigation=InvestigationSpec(
                opportunity_id=opportunity_id(scope),
                hypothesis=hypothesis,
                source=source or HypothesisSource(),
                oracle="The title persists after successful save." if oracle else None,
                oracle_source="Fictional charter save contract" if oracle else None,
                repeat_rationale=repeat,
                cost=cost,
            ),
        ),
    )


def progress(
    service: SessionService,
    session: Receipt,
    target: str = "in_progress",
    key: str | None = None,
) -> Receipt:
    return service.manage_investigation(
        session.session_id,
        ProgressInvestigation.model_validate(
            {
                "action": "progress",
                "expected_revision": session.revision,
                "request_id": f"progress-{session.revision}",
                "investigation_id": key or session.entity_id,
                "status": target,
                "rationale": "Fixture progress.",
            }
        ),
    )


def finish(
    service: SessionService,
    session: Receipt,
    outcome: str = "passed",
    *,
    evidence: bool = True,
    interactions: int = 1,
) -> Receipt:
    return service.record_result(
        session.session_id,
        ResultWrite.model_validate(
            {
                "expected_revision": session.revision,
                "request_id": f"result-{session.revision}",
                "investigation_id": session.entity_id,
                "outcome": outcome,
                "observations": ["Observed the synthetic ticket after reopen."],
                "evidence": [OBSERVATION] if evidence else [],
                "confidence": "high",
                "interactions": interactions,
            }
        ),
    )


def error_code(code: str) -> pytest.RaisesExc[SessionError]:
    return pytest.raises(SessionError, check=lambda error: error.code == code)


STATES = ("created", "active", "paused", "blocked", "completed", "cancelled")
LEGAL = {
    "created": {"active", "cancelled"},
    "active": {"paused", "blocked", "completed", "cancelled"},
    "paused": {"active", "blocked", "completed", "cancelled"},
    "blocked": {"active", "paused", "completed", "cancelled"},
    "completed": set(),
    "cancelled": set(),
}


@pytest.mark.parametrize("old", STATES)
@pytest.mark.parametrize("new", STATES)
def test_all_session_lifecycle_edges(
    service: SessionService, old: str, new: str
) -> None:
    record = service.create(charter(), "setup")
    if old != "created":
        record = status(service, record, "active", "prep")
        if old != "active":
            record = status(service, record, old, "prep")
    if new in LEGAL[old]:
        updated = status(service, record, new)
        assert service.show(record.session_id).status == new
        assert updated.revision == record.revision + 1
        if new in {"completed", "cancelled"}:
            lifecycle = service.checkpoint(record.session_id).lifecycle
            assert lifecycle.session_terminated
            assert lifecycle.session_completed is (new == "completed")
            assert lifecycle.termination_reason == (
                "agent_selected" if new == "completed" else "session_cancelled"
            )
    else:
        code = (
            "session_closed"
            if old in {"completed", "cancelled"}
            else "invalid_transition"
        )
        with error_code(code):
            status(service, record, new)
        assert service.show(record.session_id).revision == record.revision


def test_sqlite_schema_migrates_and_keeps_data(
    service: SessionService, clock: Clock
) -> None:
    record = service.create(charter(), "before-migration")
    path = service.store.path
    with sqlite3.connect(path) as db:
        db.execute("DROP TABLE requests")
        db.execute("DROP TABLE relationship_observations")
        db.execute("DROP TABLE relationships")
        db.execute("DROP TABLE observations")
        db.execute("PRAGMA user_version = 1")
    recovered = SessionService(path, DIGEST, clock=clock)
    assert recovered.show(record.session_id).revision == 1
    assert status(recovered, record, "active").revision == 2
    with recovered.store.transaction() as db:
        assert db.execute("PRAGMA user_version").fetchone() == (SCHEMA_VERSION,)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_non_session_db_and_future_version_are_preserved(tmp_path: Path) -> None:
    path = tmp_path / "foreign.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE elsewhere(value INTEGER)")
        db.execute("INSERT INTO elsewhere VALUES (7)")
    before = path.read_bytes()
    with error_code("invalid_store"):
        SessionStore(path)
    assert path.read_bytes() == before
    future = tmp_path / "future.db"
    SessionStore(future)
    with sqlite3.connect(future) as db:
        db.execute("PRAGMA user_version = 99")
    with error_code("invalid_store"):
        SessionStore(future)
    bad = tmp_path / "corrupt.db"
    bad.write_bytes(b"unreadable data fixture")
    with error_code("storage_error"):
        SessionStore(bad)
    assert bad.read_bytes() == b"unreadable data fixture"


def test_index_cannot_rebuild_over_durable_sessions(service: SessionService) -> None:
    record = service.create(charter(), "durable")
    retrieval = Retrieval(ROOT / "knowledge", service.store.path)
    before = service.store.path.read_bytes()
    with pytest.raises(RetrievalIndexError, match="separate"):
        retrieval.build_index()
    assert service.store.path.read_bytes() == before
    assert service.show(record.session_id).status == "created"


def test_context_revision_staleness_and_coverage_denominator(
    service: SessionService,
) -> None:
    running = active(service)
    result = finish(service, progress(service, register(service, running)))
    prior = service.coverage(result.session_id)
    assert prior.applicable_opportunities.model_dump() == {
        "numerator": 1,
        "denominator": 1,
        "ratio": 1,
    }
    changed = service.update_context(
        result.session_id,
        ContextChange(
            expected_revision=result.revision,
            request_id="discover",
            context=SessionContext(
                summary="Discovered a supported reopen view.", surfaces=(READ, OUT)
            ),
        ),
    )
    coverage = service.coverage(result.session_id)
    assert coverage.applicable_opportunities.ratio == 0.5
    assert coverage.counts == {"evaluated": 1, "out_of_scope": 1, "unexplored": 1}
    assert coverage.distribution["workflow"]["ticket_edit"]["evaluated"] == 1
    assert coverage.distribution["state"]["saved"]["unexplored"] == 1
    evaluated = next(
        item for item in coverage.opportunities if item.status == "evaluated"
    )
    assert evaluated.evaluated_context_revision == 1
    checkpoint = service.checkpoint(result.session_id, result.revision)
    assert checkpoint.stale and checkpoint.session.revision == changed.revision
    assert checkpoint.current_context.revision == 2
    with error_code("future_revision"):
        service.checkpoint(result.session_id, changed.revision + 1)
    with error_code("out_of_scope"):
        register(service, changed, scope=OUT)
    assert len(service.snapshot(result.session_id).contexts) == 2


def test_missing_denominator_and_dispositions(service: SessionService) -> None:
    setup = charter(seeds=(), observed=(OUT,))
    first = active(service, setup)
    coverage = service.coverage(first.session_id)
    assert coverage.applicable_opportunities.ratio is None
    assert coverage.structural_evidence.ratio is None
    blocked = EDIT.model_copy(
        update={"disposition": "blocked", "rationale": "Fixture unavailable."}
    )
    deferred = READ.model_copy(
        update={"disposition": "deferred", "rationale": "Outside this timebox."}
    )
    service.update_context(
        first.session_id,
        ContextChange(
            context=SessionContext(
                summary="Two unresolved opportunities.", surfaces=(blocked, deferred)
            ),
            expected_revision=first.revision,
            request_id="defer",
        ),
    )
    coverage = service.coverage(first.session_id)
    assert coverage.counts == {"deferred": 1, "blocked": 1}
    assert coverage.applicable_opportunities.denominator == 2
    assert coverage.applicable_opportunities.ratio == 0
    recommendations = service.recommendations(first.session_id)
    assert recommendations[0].kind == "discover"
    assert recommendations[0].termination_reason == "further_authorized_discovery"


def test_completed_registered_work_keeps_authorized_discovery_open(
    service: SessionService,
) -> None:
    setup = charter()
    discovery_scope = setup.scope.model_copy(
        update={
            "targets": (
                setup.scope.targets[0].model_copy(update={"discover_components": True}),
            )
        }
    )
    session = active(service, setup.model_copy(update={"scope": discovery_scope}))
    registered = register(service, session)
    in_progress = progress(service, registered)
    finish(service, in_progress, "passed")

    checkpoint = service.checkpoint(session.session_id)

    assert checkpoint.lifecycle.registered_investigations == 1
    assert checkpoint.lifecycle.resolved_investigations == 1
    assert checkpoint.lifecycle.unresolved_investigations == 0
    assert checkpoint.lifecycle.registered_opportunities_exhausted
    assert checkpoint.lifecycle.functional_discovery == "incomplete"
    assert not checkpoint.lifecycle.product_exploration_complete
    assert any(item.kind == "discover" for item in checkpoint.recommendations)


def test_empty_component_allowlist_can_discover_within_allowed_operation(
    service: SessionService,
) -> None:
    setup = charter(seeds=())
    discoverable_target = Target(
        id="tickets",
        label="Dedicated tickets",
        components=(),
        operations=("read",),
        discover_components=True,
    )
    scope = setup.scope.model_copy(update={"targets": (discoverable_target,)})
    session = active(service, setup.model_copy(update={"scope": scope}))

    checkpoint = service.checkpoint(session.session_id)

    assert checkpoint.lifecycle.functional_discovery == "incomplete"
    assert checkpoint.lifecycle.termination_reason == "further_authorized_discovery"
    assert any(item.kind == "discover" for item in checkpoint.recommendations)


def test_legacy_exclusions_block_discovery_recommendations(
    service: SessionService,
) -> None:
    session = active(service, charter(seeds=()))
    bundle = service.snapshot(session.session_id)
    restricted = bundle.session.scope.model_copy(
        update={
            "excluded_targets": ("tickets",),
            "excluded_operations": ("read", "update"),
        }
    )
    header = bundle.session.model_copy(update={"scope": restricted})
    bundle = bundle.model_copy(update={"session": header})
    coverage = coverage_for(bundle)
    budget = budget_for(bundle, service.clock())
    lifecycle = lifecycle_for(bundle, coverage, budget)
    recommendations = recommend(bundle, coverage, budget, None, None, 5)

    assert lifecycle.functional_discovery == "blocked"
    assert lifecycle.termination_reason == "authorization_prevents_progress"
    assert not any(item.kind == "discover" for item in recommendations)


def test_short_budget_keeps_lifecycle_advice_for_costly_investigations(
    service: SessionService,
) -> None:
    session = active(service, charter(budget=Budget(interactions=8)))
    costly = register(service, session, cost="high")
    cheap = register(
        service,
        costly,
        hypothesis="A saved title may differ between list and editor.",
    )
    finish(service, progress(service, cheap), "passed", interactions=3)

    checkpoint = service.checkpoint(session.session_id)

    assert checkpoint.budget.interactions.remaining == 5
    assert any(
        item.kind == "resume" and item.investigation_id == costly.entity_id
        for item in checkpoint.recommendations
    )
    assert checkpoint.lifecycle.termination_reason != "budget_exhausted"


def test_exhausted_reported_interaction_budget_has_explicit_reason(
    service: SessionService,
) -> None:
    session = active(service, charter(budget=Budget(interactions=1)))
    registered = register(service, session)
    in_progress = progress(service, registered)
    finish(service, in_progress, "passed", interactions=1)

    checkpoint = service.checkpoint(session.session_id)

    assert checkpoint.session.status == "active"
    assert checkpoint.lifecycle.termination_reason == "budget_exhausted"
    assert checkpoint.recommendations[0].kind == "stop"
    assert checkpoint.recommendations[0].termination_reason == "budget_exhausted"


def test_empty_authorized_scope_reports_authorization_block(
    service: SessionService,
) -> None:
    setup = charter(seeds=())
    empty_scope = setup.scope.model_copy(update={"targets": (), "seeds": ()})
    session = active(service, setup.model_copy(update={"scope": empty_scope}))

    checkpoint = service.checkpoint(session.session_id)

    assert checkpoint.lifecycle.functional_discovery == "blocked"
    assert checkpoint.lifecycle.termination_reason == "authorization_prevents_progress"
    assert checkpoint.recommendations[0].termination_reason == (
        "authorization_prevents_progress"
    )


@pytest.mark.parametrize("target_count", (3, 4, 12))
def test_discovery_recommendations_bound_reason_and_preserve_targets(
    tmp_path: Path, clock: Clock, target_count: int
) -> None:
    targets = tuple(
        Target(
            id=f"target_{index:02d}",
            label=("界é" * 50)
            if index == 1
            else f"Target {index} " + "x" * (100 - len(f"Target {index} ")),
            components=("panel",),
            operations=("read",),
            discover_components=True,
        )
        for index in range(1, target_count + 1)
    )
    setup = CreateSession(
        objective="Map authorized synthetic targets",
        charter="Use only the listed fictional targets.",
        scope=SessionScope(
            environment="Synthetic fixture",
            targets=targets,
            narrative_resolution="represented_by_structured_scope",
            seeds=(),
        ),
        context=SessionContext(
            summary="The fixture is available.",
            questions=("Which panel states exist?",),
        ),
    )
    service = SessionService(
        tmp_path / f"targets-{target_count}.sqlite3", DIGEST, clock=clock
    )
    created = active(service, setup)
    before = service.snapshot(created.session_id)

    recommendations = service.recommendations(created.session_id)
    checkpoint = service.checkpoint(created.session_id)
    report = service.report(created.session_id)
    after = service.snapshot(created.session_id)

    discovery = next(item for item in recommendations if item.kind == "discover")
    checkpoint_discovery = next(
        item for item in checkpoint.recommendations if item.kind == "discover"
    )
    report_discovery = next(
        item for item in report.checkpoint.recommendations if item.kind == "discover"
    )
    assert len(discovery.reason) <= 500
    assert discovery.discovery_targets == targets
    assert checkpoint_discovery.discovery_targets == targets
    assert report_discovery.discovery_targets == targets
    assert "Which panel states exist?" in discovery.known_gaps
    assert discovery.termination_reason == "further_authorized_discovery"
    assert before.session.revision == after.session.revision == created.revision
    assert before.session.status == after.session.status == "active"
    assert before.session.scope == after.session.scope == setup.scope
    assert before.session.authorization_manifest == after.session.authorization_manifest


def test_recommendation_reason_accepts_text_boundary() -> None:
    recommendation = _recommendation("discover", "r" * 500)

    assert len(recommendation.reason) == 500


def test_sufficient_context_reports_diminishing_returns_not_exhaustion(
    service: SessionService,
) -> None:
    not_applicable = Surface(
        target="tickets",
        component="form",
        operation="read",
        disposition="not_applicable",
        rationale="This fixture has no readable result state.",
    )
    session = active(service, charter(seeds=(), observed=(not_applicable,)))
    receipt = service.record_observations(
        session.session_id,
        ObservationBatch(
            expected_revision=session.revision,
            request_id="sufficient-context-observation",
            observations=(
                ObservationDraft(
                    key="authorized-read",
                    kind="component",
                    subject="Ticket form",
                    target="tickets",
                    component="form",
                    operation="read",
                ),
                ObservationDraft(
                    key="context-note",
                    kind="note",
                    subject="The fixture was quiet during the check.",
                ),
            ),
            relationships=(
                RelationshipDraft(
                    kind="operation_sequence",
                    observation_keys=("authorized-read", "context-note"),
                    description="The note records the context of the read.",
                    provenance="observed",
                ),
            ),
        ),
    )

    checkpoint = service.checkpoint(session.session_id)

    assert checkpoint.lifecycle.termination_reason == "diminishing_returns"
    assert checkpoint.lifecycle.functional_discovery == "authorized"
    assert checkpoint.lifecycle.known_gaps == ()
    assert checkpoint.recommendations[0].kind == "stop"
    assert checkpoint.recommendations[0].termination_reason == "diminishing_returns"
    assert any(
        "application may contain functionality" in line
        for line in checkpoint.recommendations[0].uncertainty
    )
    assert receipt.revision == session.revision + 1


@pytest.mark.parametrize(
    "outcome,expected",
    [
        ("passed", "evaluated"),
        ("suspected_defect", "partially_evaluated"),
        ("inconclusive", "partially_evaluated"),
        ("not_applicable", "not_applicable"),
        ("not_evaluated", "unexplored"),
        ("confirmed_defect", "evaluated"),
    ],
)
def test_outcome_is_independent_of_finished_progress(
    service: SessionService, outcome: str, expected: str
) -> None:
    first = active(service)
    record = register(service, first)
    assert service.coverage(first.session_id).counts == {"planned": 1}
    started = progress(service, record)
    assert service.coverage(first.session_id).counts == {"in_progress": 1}
    finish(service, started, outcome)
    result = service.coverage(first.session_id)
    assert result.investigation_completion.ratio == 1
    assert result.counts == {expected: 1}


def test_replays_duplicates_and_deliberate_regression(service: SessionService) -> None:
    first = active(service)
    assert service.create(charter(), "setup").revision == 1
    with error_code("request_conflict"):
        service.create(charter(seeds=()), "setup")
    original = register(service, first)
    assert register(service, first) == original
    with error_code("request_conflict"):
        register(service, first, hypothesis="A different hypothesis.")
    with error_code("duplicate_investigation"):
        register(
            service,
            original,
            hypothesis="  AN updated title may revert when reopened. ",
        )
    repeat = register(
        service, original, repeat="Reproduce on the second controlled fixture."
    )
    assert original.entity_id != repeat.entity_id
    with error_code("revision_conflict"):
        status(service, first, "paused")
    bundle = service.snapshot(first.session_id)
    assert len(bundle.activities) == repeat.revision == 4
    assert bundle.investigations[0].identity == bundle.investigations[1].identity


def test_outcome_batch_rejects_aliases_for_same_investigation(
    service: SessionService,
) -> None:
    candidate_id = "HYP-" + "a" * 24
    running = active(service, charter(seeds=(EDIT,)))
    registered = register(
        service,
        running,
        source=HypothesisSource(
            kind="generated",
            hypothesis_id=candidate_id,
            catalog_fingerprint=DIGEST,
        ),
    )
    started = progress(service, registered)
    batch = RecordOutcomes(
        expected_revision=started.revision,
        request_id="alias-outcomes",
        outcomes=(
            InvestigationOutcome(
                candidate_id=candidate_id,
                outcome="passed",
                observations=("The value persisted after reopening.",),
            ),
            InvestigationOutcome(
                investigation_id=registered.entity_id,
                outcome="passed",
                observations=("The same value persisted after reopening.",),
            ),
        ),
    )

    with error_code("duplicate_investigation"):
        service.record_outcomes(started.session_id, batch)

    assert service.show(started.session_id).revision == started.revision
    service.validate(started.session_id)


@pytest.mark.parametrize("write_kind", ("result", "outcomes"))
def test_merged_spontaneous_evidence_limit_rejects_without_corrupting_session(
    service: SessionService, write_kind: str
) -> None:
    running = active(service)
    evidence_ids = tuple(f"fixture-evidence-{index}" for index in range(8))
    registered = service.manage_investigation(
        running.session_id,
        RegisterInvestigation(
            action="register",
            expected_revision=running.revision,
            request_id=f"spontaneous-eight-evidence-{write_kind}",
            investigation=InvestigationSpec(
                opportunity_id=opportunity_id(EDIT),
                hypothesis="The synthetic editor loses the saved title.",
                oracle="The title remains after reopening.",
                oracle_source="Fictional helpdesk contract",
                spontaneous_discovery=SpontaneousDiscovery(
                    observation_ids=("OBS-fixture-evidence",),
                    observed_inconsistency="The reopened title differs.",
                    expected_behavior="The saved title remains.",
                    expected_source="Fictional helpdesk contract",
                    actual_behavior="The reopened title is blank.",
                    evidence=evidence_ids,
                    confidence="medium",
                    uncertainty="A delayed refresh could affect the display.",
                    reproduction="Save a title and reopen the synthetic ticket.",
                ),
            ),
        ),
    )
    started = progress(service, registered)
    extra = {
        "reference": "fixture-evidence-8",
        "observation": "An additional reproduction capture.",
    }

    with error_code("invalid_result"):
        if write_kind == "result":
            service.record_result(
                running.session_id,
                ResultWrite(
                    expected_revision=started.revision,
                    request_id="spontaneous-evidence-overflow-result",
                    investigation_id=registered.entity_id,
                    outcome="passed",
                    observations=("The reproduction was completed.",),
                    evidence=(extra,),
                ),
            )
        else:
            service.record_outcomes(
                running.session_id,
                RecordOutcomes(
                    expected_revision=started.revision,
                    request_id="spontaneous-evidence-overflow-outcomes",
                    outcomes=(
                        InvestigationOutcome(
                            investigation_id=registered.entity_id,
                            outcome="passed",
                            observations=("The reproduction was completed.",),
                            evidence=(extra,),
                        ),
                    ),
                ),
            )

    recovered = service.validate(running.session_id)
    item = next(
        investigation
        for investigation in recovered.investigations
        if investigation.id == registered.entity_id
    )
    assert recovered.session.revision == started.revision
    assert item.status == "in_progress"
    assert len(item.evidence) == 8


def test_spontaneous_investigation_candidate_alias_resolves_outcome_and_replays(
    service: SessionService,
) -> None:
    candidate_id = "HYP-" + "b" * 24
    running = active(service)
    registered = register(service, running)
    started = progress(service, registered)
    association = AssociateCandidate(
        expected_revision=started.revision,
        request_id="associate-planner-candidate",
        investigation_id=registered.entity_id,
        candidate_id=candidate_id,
    )

    linked = service.associate_candidate(running.session_id, association)
    assert service.associate_candidate(running.session_id, association) == linked
    item = service.snapshot(running.session_id).investigations[0]
    assert item.candidate_ids == (candidate_id,)
    assert item.spec.source.kind == "manual"

    outcome = service.record_outcomes(
        running.session_id,
        RecordOutcomes(
            expected_revision=linked.revision,
            request_id="outcome-through-candidate-alias",
            outcomes=(
                InvestigationOutcome(
                    candidate_id=candidate_id,
                    outcome="passed",
                    observations=("The title persisted after reopening.",),
                ),
            ),
        ),
    )
    assert outcome.recorded == 1
    assert service.snapshot(running.session_id).investigations[0].outcome == "passed"


def test_progress_reset_and_context_prevents_stale_start(
    service: SessionService,
) -> None:
    running = active(service, charter(seeds=(), observed=(EDIT,)))
    registered = register(service, running)
    with error_code("invalid_transition"):
        finish(service, registered)
    blocked = progress(service, registered, "blocked")
    assert service.coverage(running.session_id).counts == {"blocked": 1}
    planned = progress(service, blocked, "planned")
    updated = service.update_context(
        running.session_id,
        ContextChange(
            expected_revision=planned.revision,
            context=SessionContext(summary="The observed edit entry is gone."),
            request_id="remove-surface",
        ),
    )
    with error_code("out_of_scope"):
        progress(service, updated, key=registered.entity_id)
    assert service.coverage(running.session_id).applicable_opportunities.ratio is None


def test_budget_counts_actual_reports_and_time(
    service: SessionService, clock: Clock
) -> None:
    running = active(
        service,
        charter(budget=Budget(active_seconds=12, interactions=2, investigations=1)),
    )
    registered = register(service, running)
    started = progress(service, registered)
    clock.now += timedelta(seconds=5)
    delta = ReportInteractions(
        action="account_interactions",
        request_id="actual-count",
        expected_revision=started.revision,
        investigation_id=started.entity_id,
        interactions=2,
    )
    count = service.manage_investigation(started.session_id, delta)
    assert service.manage_investigation(started.session_id, delta) == count
    budget = service.checkpoint(started.session_id).budget
    assert budget.active_seconds.used == 5 and budget.active_seconds.source == "system"
    assert budget.interactions.used == 2 and budget.interactions.source == "agent"
    assert service.recommendations(started.session_id)[0].kind == "stop"
    with error_code("budget_exhausted"):
        register(service, count)
    paused = status(service, count, "paused")
    clock.now += timedelta(seconds=40)
    assert service.checkpoint(started.session_id).budget.active_seconds.used == 5
    with error_code("budget_exhausted"):
        status(service, paused, "active")
    continued = count.model_copy(update={"revision": paused.revision})
    finish(service, continued, interactions=0)
    assert service.snapshot(started.session_id).investigations[0].interactions == 2


def test_distinct_hypothesis_budget_and_catalog_fingerprint(
    service: SessionService,
) -> None:
    running = active(service, charter(budget=Budget(hypotheses=1)))
    first = HypothesisSource(
        kind="generated", hypothesis_id="HYP-" + "a" * 24, catalog_fingerprint=DIGEST
    )
    second = HypothesisSource(
        kind="generated", hypothesis_id="HYP-" + "b" * 24, catalog_fingerprint=DIGEST
    )
    with error_code("catalog_mismatch"):
        register(
            service,
            running,
            source=first.model_copy(update={"catalog_fingerprint": "b" * 64}),
        )
    register_one = register(service, running, source=first)
    with error_code("budget_exhausted"):
        register(service, register_one, source=second)
    repeat = register(
        service, register_one, source=first, repeat="Controlled reproduction."
    )
    assert service.checkpoint(repeat.session_id).budget.hypotheses.used == 1


def finding() -> FindingReport:
    return FindingReport.model_validate(
        {
            "title": "Ticket title reverts after save",
            "classification": "confirmed_defect",
            "steps": ["Open the disposable ticket.", "Save and reopen it."],
            "expected_behavior": "The new title is visible.",
            "actual_behavior": "The old title is visible.",
            "oracle_source": "Fictional charter save contract",
            "evidence": [OBSERVATION],
            "reproducibility": "One controlled fixture.",
            "confidence": "high",
            "confidence_rationale": "The saved and reopened values differed.",
        }
    )


def test_confirmed_findings_and_skill_schema(service: SessionService) -> None:
    running = active(service)
    started = progress(service, register(service, running))
    with error_code("invalid_result"):
        finish(service, started, "confirmed_defect", evidence=False)
    result = finish(service, started, "confirmed_defect")
    report = finding()
    schema = json.loads(
        (ROOT / "skills/bug-reporting/assets/bug-report.schema.json").read_text()
    )
    Draft202012Validator(schema).validate(report.model_dump(mode="json"))
    invalid = FindingWrite(
        expected_revision=result.revision,
        request_id="bad-oracle",
        investigation_id=result.entity_id,
        report=report.model_copy(update={"oracle_source": "Other requirement"}),
    )
    with error_code("invalid_finding"):
        service.record_finding(running.session_id, invalid)
    good = invalid.model_copy(update={"request_id": "finding", "report": report})
    assert service.record_finding(running.session_id, good).entity_id.startswith("FND-")
    report_result = service.report(running.session_id, "defects")
    assert report_result.findings[0].report == report
    assert report_result.coverage.structural_evidence.ratio == 1


def test_recommendations_missing_evidence_and_reproduction(
    service: SessionService,
) -> None:
    running = active(service, charter(seeds=(EDIT, READ)))
    done = finish(
        service,
        progress(service, register(service, running)),
        "suspected_defect",
        evidence=False,
    )
    kinds = {item.kind for item in service.recommendations(running.session_id, 20)}
    assert {"missing_evidence", "underexplored"} <= kinds
    finish(
        service,
        progress(service, register(service, done, scope=READ)),
        "suspected_defect",
    )
    recommendations = service.recommendations(running.session_id, 20)
    assert "reproduce" in {item.kind for item in recommendations}
    assert all(
        item.priority == pytest.approx(sum(item.contributions.values()))
        for item in recommendations
    )
    assert all("execution_effort" in item.contributions for item in recommendations)
    estimates = {"low": 1, "medium": 3, "high": 6, "unknown": None}
    assert all(
        item.estimated_interactions == estimates[item.cost] for item in recommendations
    )


def test_actual_retrieval_and_heuristic_recommendations(
    tmp_path: Path, clock: Clock
) -> None:
    retrieval = Retrieval(ROOT / "knowledge", tmp_path / "index.db")
    retrieval.build_index()
    planner = HeuristicEngine(ROOT / "knowledge", retrieval)
    subject = SessionService(
        tmp_path / "sessions.db",
        fingerprint(retrieval.catalog),
        retrieval=retrieval,
        planner=planner,
        clock=clock,
    )
    running = active(subject, charter(seeds=(EDIT, DROPDOWN), observed=(OUT,)))
    recommendations = subject.recommendations(running.session_id, 20)
    assert any(
        item.kind == "hypothesis" and "COMB-001" in item.knowledge_ids
        for item in recommendations
    )
    assert any(
        item.kind == "underexplored" and item.knowledge_ids for item in recommendations
    )
    assert any(
        item.estimated_interactions in {1, 3, 6}
        for item in recommendations
        if item.cost != "unknown"
    )
    assert all(item.opportunity_id != opportunity_id(OUT) for item in recommendations)
    changed = SessionService(
        subject.store.path, DIGEST, retrieval=retrieval, planner=planner, clock=clock
    )
    assert changed.checkpoint(running.session_id).catalog_state == "changed"
    assert not any(
        item.hypothesis_id for item in changed.recommendations(running.session_id)
    )


def test_export_import_collision_roundtrip_and_tamper(
    service: SessionService, tmp_path: Path, clock: Clock
) -> None:
    running = active(service)
    done = finish(
        service, progress(service, register(service, running)), "confirmed_defect"
    )
    record = service.record_finding(
        done.session_id,
        FindingWrite(
            expected_revision=done.revision,
            request_id="finding",
            investigation_id=done.entity_id,
            report=finding(),
        ),
    )
    closed = status(service, record, "completed")
    data = service.export(closed.session_id)
    other = SessionService(tmp_path / "restored.db", DIGEST, clock=clock)
    assert other.import_bundle(data).revision == closed.revision
    assert other.export(closed.session_id) == data
    with error_code("session_collision"):
        other.import_bundle(data)
    forged = json.loads(data)
    forged["investigations"][0]["interactions"] = 900
    fresh = SessionService(tmp_path / "fresh.db", DIGEST, clock=clock)
    with error_code("invalid_import"):
        fresh.import_bundle(json.dumps(forged).encode())
    assert not fresh.list()
    with pytest.raises(ValidationError):
        fresh.import_bundle(b"not json")


def test_authorization_manifest_survives_export_and_rejects_altered_or_legacy_scope(
    service: SessionService, tmp_path: Path, clock: Clock
) -> None:
    created = service.create(charter(), "authorization-create")
    header = service.snapshot(created.session_id).session
    manifest = header.authorization_manifest
    assert manifest is not None
    assert manifest.provenance == "request_recorded"
    assert len(manifest.digest) == 64
    checkpoint = service.checkpoint(created.session_id)
    assert checkpoint.authorization_manifest == manifest

    update = ContextChange(
        expected_revision=1,
        request_id="authorization-context-only",
        context={"summary": "An updated fictional observation context."},
    )
    service.update_context(created.session_id, update)
    assert (
        service.snapshot(created.session_id).session.authorization_manifest == manifest
    )

    historical_payload = json.loads(service.export(created.session_id))
    for target in historical_payload["session"]["scope"]["targets"]:
        target.pop("discover_conditions", None)
    historical = SessionService(
        tmp_path / "historical-condition-schema.db", DIGEST, clock=clock
    )
    historical.import_bundle(json.dumps(historical_payload).encode())
    restored_manifest = historical.snapshot(
        created.session_id
    ).session.authorization_manifest
    assert restored_manifest == manifest
    assert (
        not historical.snapshot(created.session_id)
        .session.scope.targets[0]
        .discover_conditions
    )

    payload = json.loads(service.export(created.session_id))
    payload["session"]["charter"] += " Altered in transit."
    tampered = SessionService(tmp_path / "tampered.db", DIGEST, clock=clock)
    with error_code("authorization_provenance_altered"):
        tampered.import_bundle(json.dumps(payload).encode())
    assert not tampered.list()

    legacy_payload = json.loads(service.export(created.session_id))
    legacy_payload["session"].pop("authorization_manifest")
    legacy = SessionService(tmp_path / "legacy.db", DIGEST, clock=clock)
    legacy.import_bundle(json.dumps(legacy_payload).encode())
    assert legacy.snapshot(created.session_id).session.authorization_manifest is None
    with error_code("authorization_provenance_missing"):
        legacy.change_status(
            created.session_id,
            StatusChange(
                expected_revision=2,
                request_id="legacy-activation",
                status="active",
                rationale="Request activation of a legacy fixture.",
            ),
        )
    assert legacy.show(created.session_id).revision == 2


def test_scope_conflicts_reject_new_records_but_preserve_legacy_reads(
    service: SessionService, tmp_path: Path, clock: Clock
) -> None:
    request = charter()
    target = request.scope.targets[0].model_copy(
        update={"operations": (*request.scope.targets[0].operations, "delete")}
    )
    conflicting_scope = request.scope.model_copy(update={"targets": (target,)})
    conflicting_request = request.model_copy(update={"scope": conflicting_scope})
    with error_code("authorization_conflict"):
        service.create(conflicting_request, "new-conflicting-authorization")
    assert service.list() == ()

    created = service.create(charter(), "legacy-overlap-source")
    legacy_payload = json.loads(service.export(created.session_id))
    legacy_payload["session"].pop("authorization_manifest")
    legacy_payload["session"]["scope"]["targets"][0]["operations"].append("delete")
    legacy = SessionService(tmp_path / "legacy-overlap.db", DIGEST, clock=clock)
    legacy.import_bundle(json.dumps(legacy_payload).encode())
    restored = legacy.snapshot(created.session_id).session
    assert restored.authorization_manifest is None
    assert restored.scope.targets[0].operations == ("update", "read", "delete")
    assert not restored.scope.permits(
        Surface(target="tickets", component="form", operation="delete")
    )
    assert legacy.list()
    assert legacy.export(created.session_id)

    manifest_payload = json.loads(service.export(created.session_id))
    manifest_payload["session"]["scope"]["targets"][0]["operations"].append("delete")
    scope = SessionScope.model_validate(manifest_payload["session"]["scope"])
    manifest_payload["session"]["authorization_manifest"]["digest"] = (
        authorization_digest(manifest_payload["session"]["charter"], scope)
    )
    imported = SessionService(tmp_path / "manifest-overlap.db", DIGEST, clock=clock)
    with error_code("authorization_conflict"):
        imported.import_bundle(json.dumps(manifest_payload).encode())
    assert imported.list() == ()


def test_component_discovery_is_target_and_operation_bounded() -> None:
    broad = SessionScope(
        environment="fictional catalog fixture",
        targets=(
            Target(
                id="catalog",
                label="Catalog panel",
                components=("product_list",),
                operations=("read",),
                discover_components=True,
            ),
        ),
    )
    assert broad.permits(
        Surface(target="catalog", component="recommendations", operation="read")
    )
    assert not broad.permits(
        Surface(target="catalog", component="recommendations", operation="submit")
    )
    assert not broad.permits(
        Surface(target="other", component="recommendations", operation="read")
    )
    narrow = SessionScope(
        environment="fictional narrow fixture",
        targets=(
            Target(
                id="catalog",
                label="Catalog panel",
                components=("product_list",),
                operations=("read",),
            ),
        ),
    )
    assert not narrow.permits(
        Surface(target="catalog", component="recommendations", operation="read")
    )


def test_condition_discovery_is_opt_in_and_keeps_all_other_boundaries() -> None:
    broad = SessionScope(
        environment="fictional catalog fixture",
        targets=(
            Target(
                id="catalog",
                label="Catalog panel",
                components=("product_list",),
                operations=("read",),
                conditions=(),
                discover_conditions=True,
            ),
        ),
        excluded_conditions=("retired_records",),
        excluded_operations=("delete",),
    )
    assert broad.permits(
        Surface(
            target="catalog",
            component="product_list",
            operation="read",
            condition="empty_stock",
        )
    )
    assert not broad.permits(
        Surface(
            target="catalog",
            component="product_list",
            operation="read",
            condition="retired_records",
        )
    )
    assert not broad.permits(
        Surface(
            target="catalog",
            component="product_list",
            operation="delete",
            condition="empty_stock",
        )
    )
    assert not broad.permits(
        Surface(
            target="other",
            component="product_list",
            operation="read",
            condition="empty_stock",
        )
    )
    legacy = broad.model_copy(
        update={
            "targets": (
                broad.targets[0].model_copy(update={"discover_conditions": False}),
            ),
            "excluded_conditions": (),
        }
    )
    assert legacy.permits(
        Surface(target="catalog", component="product_list", operation="read")
    )
    assert not legacy.permits(
        Surface(
            target="catalog",
            component="product_list",
            operation="read",
            condition="empty_stock",
        )
    )
    combined = broad.model_copy(
        update={
            "targets": (
                broad.targets[0].model_copy(
                    update={"components": (), "discover_components": True}
                ),
            )
        }
    )
    assert combined.permits(
        Surface(
            target="catalog",
            component="new_panel",
            operation="read",
            condition="empty_stock",
        )
    )
    assert not combined.permits(
        Surface(
            target="catalog",
            component="new_panel",
            operation="export",
            condition="empty_stock",
        )
    )


def test_authorization_digest_includes_enabled_condition_policy_but_keeps_legacy() -> (
    None
):
    legacy_scope = charter().scope
    legacy = authorization_digest("fixture charter", legacy_scope)
    legacy_shape = legacy_scope.model_dump(mode="json")
    for target in legacy_shape["targets"]:
        target.pop("discover_conditions", None)
    import hashlib

    old_digest = hashlib.sha256(
        json.dumps(
            {"charter": "fixture charter", "scope": legacy_shape},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    assert legacy == old_digest
    enabled = legacy_scope.model_copy(
        update={
            "targets": (
                legacy_scope.targets[0].model_copy(
                    update={"discover_conditions": True}
                ),
            )
        }
    )
    assert authorization_digest("fixture charter", enabled) != legacy


def test_discovered_condition_survives_sqlite_and_export_import(
    service: SessionService, tmp_path: Path
) -> None:
    setup = charter(seeds=())
    scope = setup.scope.model_copy(
        update={
            "targets": (
                setup.scope.targets[0].model_copy(update={"discover_conditions": True}),
            )
        }
    )
    created = active(service, setup.model_copy(update={"scope": scope}))
    manifest = service.snapshot(created.session_id).session.authorization_manifest
    receipt = service.record_observations(
        created.session_id,
        ObservationBatch(
            expected_revision=created.revision,
            request_id="discover-empty-queue-condition",
            observations=(
                ObservationDraft(
                    subject="The synthetic queue is empty",
                    target="tickets",
                    component="Form",
                    operation="READ",
                    condition="Empty queue",
                    provenance="observed",
                ),
            ),
        ),
    )
    current = service.snapshot(created.session_id)
    assert current.session.revision == receipt.revision
    assert current.session.authorization_manifest == manifest
    opportunity = next(
        item
        for item in service.coverage(created.session_id).opportunities
        if item.surface.condition == "empty_queue"
    )
    assert opportunity.surface.component == "form"
    assert opportunity.surface.operation == "read"
    assert opportunity.status == "unexplored"
    assert opportunity.authorization_diagnostic is None

    restored = SessionService(tmp_path / "condition-import.sqlite3", DIGEST)
    restored.import_bundle(service.export(created.session_id))
    imported = restored.snapshot(created.session_id)
    assert imported.session.authorization_manifest == manifest
    assert imported.session.scope.targets[0].discover_conditions
    imported_opportunity = next(
        item
        for item in restored.coverage(created.session_id).opportunities
        if item.surface.condition == "empty_queue"
    )
    assert imported_opportunity == opportunity


def test_coverage_explains_condition_rejection_without_echoing_input(
    service: SessionService,
) -> None:
    unauthorized = Surface(
        target="tickets",
        component="form",
        operation="read",
        condition="new_availability_state",
    )
    excluded = Surface(
        target="tickets",
        component="form",
        operation="read",
        condition="excluded_archive_state",
    )
    setup = charter(seeds=(), observed=(unauthorized, excluded))
    scope = setup.scope.model_copy(
        update={"excluded_conditions": ("excluded_archive_state",)}
    )
    session = active(service, setup.model_copy(update={"scope": scope}))
    result = service.coverage(session.session_id)
    diagnostics = {item.authorization_diagnostic for item in result.opportunities}
    assert diagnostics == {"discovery_policy_disabled", "explicit_exclusion"}


def test_append_only_history_and_explicit_deletion(service: SessionService) -> None:
    record = active(service)
    for table in ("activities", "contexts"):
        with error_code("storage_error"), service.store.transaction(write=True) as db:
            db.execute(
                f"UPDATE {table} SET document = 'invalid' WHERE session_id = ?",
                (record.session_id,),
            )
    with error_code("confirmation_required"):
        service.delete(record.session_id, record.revision, "incorrect")
    with error_code("revision_conflict"):
        service.delete(record.session_id, 1, record.session_id)
    service.delete(record.session_id, record.revision, record.session_id)
    with error_code("session_not_found"):
        service.show(record.session_id)
    with service.store.transaction() as db:
        assert db.execute("SELECT COUNT(*) FROM activities").fetchone() == (0,)
        assert db.execute("SELECT COUNT(*) FROM requests").fetchone() == (0,)


def test_concurrent_clients_contend_on_one_revision(service: SessionService) -> None:
    record = active(service)
    barrier = Barrier(2)

    def write(target: str) -> str:
        other = SessionService(service.store.path, DIGEST)
        barrier.wait(timeout=5)
        try:
            status(other, record, target, target)
        except SessionError as error:
            return error.code
        return "written"

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(write, ("paused", "blocked"))) == [
            "revision_conflict",
            "written",
        ]
    assert service.show(record.session_id).revision == 3


@pytest.mark.parametrize(
    "value",
    [
        "Cookie: fixture",
        "https://example.invalid/secret",
        "api_key=fixture",
        "Authorization: bearer fixture",
        "Multiline\nraw log fixture",
        "Bearer longopaque987654321",
    ],
)
def test_sensitive_shape_rejected(value: str) -> None:
    with pytest.raises(ValidationError):
        SessionContext(summary=value)


def test_cli_local_portability_and_markdown(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "cli.db"
    script = [
        "sessions",
        "--store",
        str(db),
        "--root",
        str(ROOT / "knowledge"),
        "--index",
        str(tmp_path / "index.db"),
    ]
    setup = tmp_path / "setup.json"
    setup.write_text(charter().model_dump_json())
    assert (
        main([*script, "create", "--file", str(setup), "--request-id", "cli-create"])
        == 0
    )
    key = json.loads(capsys.readouterr().out)["session_id"]
    assert main([*script, "list"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["id"] == key
    assert (
        main(
            [
                *script,
                "resume",
                key,
                "--revision",
                "1",
                "--request-id",
                "cli-active",
                "--reason",
                "Begin fixture QA.",
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert (
        main([*script, "report", key, "--detail", "detailed", "--format", "markdown"])
        == 0
    )
    assert "## Activity page" in capsys.readouterr().out
    destination = tmp_path / "portable.json"
    assert main([*script, "export", key, "--file", str(destination)]) == 0
    capsys.readouterr()
    assert main([*script, "export", key, "--file", str(destination)]) == 1
    assert "file_collision" in capsys.readouterr().err
    imported = [
        "sessions",
        "--store",
        str(tmp_path / "restored.db"),
        "--root",
        str(tmp_path / "missing-catalog"),
    ]
    assert main([*imported, "import", "--file", str(destination)]) == 0
    capsys.readouterr()
    assert main([*imported, "checkpoint", key, "--known-revision", "1"]) == 0
    assert json.loads(capsys.readouterr().out)["stale"]
    assert main([*imported, "delete", key, "--revision", "2", "--confirm", key]) == 0
    capsys.readouterr()
    assert main([*imported, "show", key]) == 1
    assert "session_not_found" in capsys.readouterr().err


def test_revisions_separate_legitimate_contextual_comparisons(
    service: SessionService,
) -> None:
    first = active(service)
    old = register(service, first)
    changed = service.update_context(
        first.session_id,
        ContextChange(
            expected_revision=old.revision,
            request_id="changed-context",
            context=SessionContext(
                summary="New fixture version and saved state observed."
            ),
        ),
    )
    new = register(service, changed)
    records = service.snapshot(new.session_id).investigations
    assert [item.context_revision for item in records] == [1, 2]
    assert records[0].identity != records[1].identity
    assert records[0].spec.opportunity_id == records[1].spec.opportunity_id


def test_uncommitted_process_exit_preserves_last_revision(
    service: SessionService,
) -> None:
    import subprocess
    import sys

    record = active(service)
    child = subprocess.run(
        [
            sys.executable,
            "-c",
            """import os, sqlite3, sys
db = sqlite3.connect(sys.argv[1], isolation_level=None)
db.execute("BEGIN IMMEDIATE")
db.execute("UPDATE sessions SET revision=99")
os._exit(0)
""",
            str(service.store.path),
        ],
        check=True,
        capture_output=True,
        timeout=10,
    )
    assert child.returncode == 0
    reopened = SessionService(service.store.path, DIGEST)
    assert reopened.show(record.session_id).revision == 2
    with reopened.store.transaction() as db:
        assert db.execute("SELECT revision FROM sessions").fetchone() == (2,)


@pytest.mark.parametrize(
    "field",
    [
        "status",
        "active_since",
        "elapsed_seconds",
        "context_revision",
        "completion_rationale",
    ],
)
def test_portable_header_cannot_disagree_with_activity(
    service: SessionService,
    field: str,
) -> None:
    started = active(service)
    payload = json.loads(service.export(started.session_id))
    overrides = {
        "status": "paused",
        "active_since": "2026-01-01T00:00:00Z",
        "elapsed_seconds": 45,
        "context_revision": 2,
        "completion_rationale": "Unexpected completion rationale.",
    }
    payload["session"][field] = overrides[field]
    with error_code("invalid_import"):
        service.import_bundle(json.dumps(payload).encode())


def test_reporting_sections_and_logical_deletion_of_linked_data(
    service: SessionService,
) -> None:
    from bugatlas.session_cli import markdown_report

    running = active(service)
    finished = finish(
        service, progress(service, register(service, running)), "confirmed_defect"
    )
    recorded = service.record_finding(
        finished.session_id,
        FindingWrite(
            expected_revision=finished.revision,
            request_id="finding",
            investigation_id=finished.entity_id,
            report=finding(),
        ),
    )
    detailed = service.report(running.session_id, "detailed", limit=1)
    assert detailed.has_more
    assert "Fixture" in markdown_report(detailed) or "Fictional" in markdown_report(
        detailed
    )
    assert "## Findings" in markdown_report(detailed)
    assert "synthetic ticket" in markdown_report(detailed)
    assert service.report(running.session_id, "handoff").findings == ()
    service.delete(recorded.session_id, recorded.revision, recorded.session_id)
    with service.store.transaction() as db:
        assert db.execute("SELECT COUNT(*) FROM investigations").fetchone() == (0,)
        assert db.execute("SELECT COUNT(*) FROM findings").fetchone() == (0,)


def test_active_time_exhaustion_survives_restart(
    service: SessionService, clock: Clock
) -> None:
    running = active(service, charter(budget=Budget(active_seconds=3)))
    clock.now += timedelta(seconds=4)
    other = SessionService(service.store.path, DIGEST, clock=clock)
    assert other.checkpoint(running.session_id).budget.exhausted == ("active_seconds",)
    with error_code("budget_exhausted"):
        register(other, running)
    paused = status(other, running, "paused")
    with error_code("budget_exhausted"):
        status(other, paused, "active")
    completed = status(other, paused, "completed")
    assert other.checkpoint(running.session_id).session.revision == completed.revision


def test_completed_discovery_can_be_saved_after_execution_budget_expires(
    service: SessionService, clock: Clock
) -> None:
    running = active(service, charter(budget=Budget(active_seconds=3)))
    existing = progress(service, register(service, running))
    observed = service.record_observations(
        running.session_id,
        ObservationBatch(
            expected_revision=existing.revision,
            request_id="late-observation",
            observations=(
                ObservationDraft(
                    kind="operation",
                    subject="Reopened a synthetic ticket",
                    target="tickets",
                    component="form",
                    operation="read",
                    evidence=("fixture-reopen",),
                ),
            ),
        ),
    )
    saved = service.observation_snapshot(running.session_id).observations[0]
    clock.now += timedelta(seconds=4)
    assert service.checkpoint(running.session_id).budget.exhausted == (
        "active_seconds",
    )
    with error_code("budget_exhausted"):
        register(service, observed, request="late-new-registration")
    batch = RecordOutcomes(
        expected_revision=observed.revision,
        request_id="late-results",
        outcomes=(
            InvestigationOutcome(
                investigation_id=existing.entity_id,
                outcome="passed",
                observations=("The supplied title remained unchanged.",),
            ),
            InvestigationOutcome(
                completed_discovery=SpontaneousDiscovery(
                    observation_ids=(saved.id,),
                    observed_inconsistency="The original marker was unavailable.",
                    expected_behavior="The authorized read should show the saved title.",
                    expected_source="Fictional ticket requirements",
                    actual_behavior="The title was visible but had no comparison value.",
                    evidence=("fixture-reopen",),
                    confidence="low",
                    uncertainty="The original fixture title was unavailable.",
                    reproduction="Reopen the same synthetic ticket.",
                ),
                outcome="inconclusive",
                observations=("There was no baseline title to compare.",),
                executed_variations=("Reopen the ticket once",),
            ),
        ),
    )
    receipt = service.record_outcomes(running.session_id, batch)
    assert receipt.revision == observed.revision + 1
    assert receipt.recorded == 2
    assert service.record_outcomes(running.session_id, batch) == receipt
    bundle = service.validate(running.session_id)
    assert {item.outcome for item in bundle.investigations} == {
        "passed",
        "inconclusive",
    }
    with error_code("budget_exhausted"):
        register(service, receipt, request="new-registration-after-batch")


def test_active_seconds_cover_only_active_intervals_and_freeze_at_completion(
    service: SessionService, clock: Clock
) -> None:
    """Active time is wall time while active; call counts and reads never add to it."""
    running = active(service)
    clock.now += timedelta(seconds=100)
    for _ in range(5):
        service.checkpoint(running.session_id)
    paused = status(service, running, "paused")
    clock.now += timedelta(seconds=300)
    resumed = status(service, paused, "active", key="resume")
    clock.now += timedelta(seconds=150)
    completed = status(service, resumed, "completed", key="complete")
    assert service.checkpoint(completed.session_id).budget.active_seconds.used == 250
    clock.now += timedelta(seconds=1_000)
    assert service.checkpoint(completed.session_id).budget.active_seconds.used == 250


def test_version_metadata_preserves_context_write_semantics(
    service: SessionService,
) -> None:
    session = active(service)
    key = session.session_id
    payload = {
        "expected_revision": session.revision,
        "request_id": "patch",
        "context": {"schema_version": "1.0", "summary": "Updated lab notes."},
    }
    patch = ContextChange.model_validate(payload)
    assert "schema_version" not in patch.model_dump(mode="json")["context"]
    first = service.update_context(key, patch)
    assert service.update_context(key, patch) == first
    assert service.snapshot(key).contexts[-1].context.facts == charter().context.facts
    with error_code("revision_conflict"):
        service.update_context(
            key, ContextChange.model_validate({**payload, "request_id": "stale"})
        )
    replace = ContextChange.model_validate(
        {
            **payload,
            "expected_revision": first.revision,
            "request_id": "replace",
            "replace_context": True,
        }
    )
    service.update_context(key, replace)
    assert service.snapshot(key).contexts[-1].context.facts == {}
    assert ContextChange(
        expected_revision=1, request_id="python", context=charter().context
    ).replace_context


def test_last_registration_is_serialized_and_existing_work_can_finish(
    service: SessionService,
) -> None:
    current = active(service, charter(seeds=(EDIT, READ)))
    for index in range(99):
        current = register(
            service, current, hypothesis=f"Fictional ticket case {index}"
        )
    key = current.session_id
    before = service.snapshot(key)
    barrier = Barrier(2)

    def compete(name: str) -> Receipt | str:
        other = SessionService(service.store.path, DIGEST, clock=service.clock)
        barrier.wait(timeout=5)
        try:
            return register(
                other, current, request=name, hypothesis=f"Last ticket {name}"
            )
        except SessionError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(compete, ("left", "right")))
    assert results.count("revision_conflict") == 1
    last = next(item for item in results if isinstance(item, Receipt))
    with error_code("budget_exhausted"):
        register(service, last, hypothesis="One too many")
    closed = finish(service, progress(service, last))
    assert closed.revision == last.revision + 2
    after = service.snapshot(key)
    assert len(after.investigations) == 100

    needs_slot = {"investigate", "underexplored", "hypothesis", "reproduce"}
    for snapshot in (before, after):
        for limit in (None, 50, 100, 150):
            header = snapshot.session.model_copy(
                update={"budget": Budget(investigations=limit)}
            )
            bundle = snapshot.model_copy(update={"session": header})
            budget = budget_for(bundle, service.clock())
            assert budget.investigations.limit == limit
            for ranked in (
                None,
                (_recommendation("hypothesis", "Synthetic suggestion."),),
            ):
                advice = recommend(
                    bundle, coverage_for(bundle), budget, None, None, 200, ranked
                )
                kinds = {item.kind for item in advice}
                assert "resume" in kinds
                assert bool(kinds & needs_slot) == (
                    snapshot is before and limit != 50
                ), (limit, len(snapshot.investigations), kinds)
    assert not needs_slot.intersection(
        item.kind for item in service.checkpoint(key).recommendations
    )
