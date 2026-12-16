import json
import sqlite3
from pathlib import Path

import pytest
from pydantic import ValidationError

from bugatlas.cli import main
from bugatlas.hypothesis_models import HypothesisQuery
from bugatlas.hypothesis_planner import HypothesisPlanner, generate_session_hypotheses
from bugatlas.sessions.models import (
    CreateSession,
    SessionContext,
    SessionScope,
    Target,
)
from bugatlas.sessions.observations import ObservationBatch
from bugatlas.sessions.service import SessionService
from bugatlas.sessions.store import SCHEMA_VERSION, SessionError

DIGEST = "b" * 64


def create_service(path: Path) -> tuple[SessionService, str]:
    service = SessionService(path, DIGEST)
    receipt = service.create(
        CreateSession(
            objective="Explore a fictional helpdesk workflow",
            charter="Inspect only the sandbox ticket and reporting views.",
            scope=SessionScope(
                environment="Fictional fixture",
                targets=(
                    Target(
                        id="ticket_editor",
                        label="Ticket editor",
                        components=("form",),
                        operations=("read", "update"),
                    ),
                    Target(
                        id="support_dashboard",
                        label="Support dashboard",
                        components=("table",),
                        operations=("read",),
                    ),
                    Target(
                        id="parent_view",
                        label="Parent record view",
                        components=("form",),
                        operations=("read",),
                    ),
                ),
                excluded_targets=("production",),
                narrative_resolution="represented_by_structured_scope",
            ),
            context=SessionContext(
                summary="Only partial application details are known."
            ),
        ),
        "create-observation-test",
    )
    return service, receipt.session_id


def batch(service: SessionService, session_id: str, request_id: str, **data: object):
    return service.record_observations(
        session_id,
        ObservationBatch(
            expected_revision=service.show(session_id).revision,
            request_id=request_id,
            **data,
        ),
    )


def test_progressive_observations_preserve_uncertainty_and_contradictions(
    tmp_path: Path,
) -> None:
    service, session_id = create_service(tmp_path / "sessions.db")
    receipt = batch(
        service,
        session_id,
        "first-observations",
        observations=(
            {
                "key": "observed-total",
                "kind": "derived_value",
                "subject": "Ticket total",
                "target": "ticket_editor",
                "value": 24,
                "provenance": "observed",
                "evidence": ["evidence-reopen-1"],
                "dimensions": [
                    {
                        "name": "priority score",
                        "supported_values": [0, 1, 2],
                        "boundaries": [
                            {"kind": "minimum", "value": 0},
                            {"kind": "above", "value": 2},
                        ],
                        "equivalence_classes": [
                            {"label": "negative", "values": [-1, -100]}
                        ],
                        "operation_sequences": [["set priority", "save", "reopen"]],
                    }
                ],
            },
            {
                "key": "requirement",
                "kind": "constraint",
                "subject": "Ticket totals should be nonnegative",
                "target": "ticket_editor",
                "provenance": "stated_requirement",
                "evidence": ["specification-section-3"],
            },
            {
                "key": "unknown-rule",
                "kind": "note",
                "subject": "Meaning of the amber status is unclear",
                "provenance": "unknown",
            },
            {
                "key": "excluded",
                "kind": "operation",
                "subject": "Bulk deletion",
                "provenance": "excluded",
            },
        ),
    )
    assert receipt.revision == 2
    records = service.observations(session_id)
    assert sorted(record.observation.provenance for record in records) == sorted(
        [
            "observed",
            "stated_requirement",
            "unknown",
            "excluded",
        ]
    )
    observed = next(
        record for record in records if record.observation.provenance == "observed"
    )
    assert observed.observation.dimensions[0].operation_sequences == (
        ("set priority", "save", "reopen"),
    )
    assert len(service.observation_summary(session_id)["recent_observations"]) == 4

    batch(
        service,
        session_id,
        "contradiction",
        observations=(
            {
                "kind": "value",
                "subject": "Ticket total",
                "target": "ticket_editor",
                "value": 25,
                "provenance": "observed",
            },
        ),
    )
    assert len(service.observations(session_id)) == 5


def test_deduplication_merge_and_exact_request_replay(tmp_path: Path) -> None:
    service, session_id = create_service(tmp_path / "sessions.db")
    payload = {
        "observations": (
            {
                "kind": "attribute",
                "subject": "Ticket title",
                "target": "ticket_editor",
                "attribute": "title",
                "value": "Network outage",
                "evidence": ["edit-view-1"],
            },
        )
    }
    first = batch(service, session_id, "record-one", **payload)
    second = batch(
        service,
        session_id,
        "record-two",
        observations=(
            {
                "kind": "attribute",
                "subject": "Ticket title",
                "target": "ticket_editor",
                "attribute": "title",
                "value": "Network outage",
                "evidence": ["reopened-view-2"],
            },
        ),
    )
    assert first.entity_id == second.entity_id
    assert len(service.observations(session_id)) == 1
    assert service.observations(session_id)[0].observation.evidence == (
        "edit-view-1",
        "reopened-view-2",
    )
    replay = service.record_observations(
        session_id,
        ObservationBatch(
            expected_revision=1,
            request_id="record-one",
            **payload,
        ),
    )
    assert replay == first


def test_relationship_discovery_requires_structured_identity(tmp_path: Path) -> None:
    service, session_id = create_service(tmp_path / "sessions.db")
    batch(
        service,
        session_id,
        "cross-view",
        observations=(
            {
                "key": "editor-ticket",
                "kind": "entity",
                "subject": "Ticket 19",
                "entity_id": "ticket-19",
                "target": "ticket_editor",
            },
            {
                "key": "dashboard-ticket",
                "kind": "entity",
                "subject": "Ticket row",
                "entity_id": "ticket-19",
                "target": "support_dashboard",
            },
            {
                "kind": "entity",
                "subject": "An unrelated ticket in another view",
                "target": "support_dashboard",
            },
            {
                "kind": "entity",
                "subject": "Ticket 20",
                "entity_id": "ticket-20",
                "parent_entity_id": "ticket-19",
                "target": "parent_view",
            },
        ),
    )
    relationships = service.relationships(session_id)
    shared = [item for item in relationships if item.kind == "shared_data"]
    parent_child = [item for item in relationships if item.kind == "parent_child"]
    assert len(shared) == 1
    assert shared[0].provenance == "inferred"
    assert len(shared[0].observation_ids) == 2
    assert len(parent_child) == 1
    assert parent_child[0].provenance == "observed"
    assert all(item.observation_ids for item in relationships)
    batch(
        service,
        session_id,
        "unrelated-note",
        observations=({"subject": "Unrelated UI label", "provenance": "unknown"},),
    )
    assert service.relationships(session_id) == relationships


def test_shared_data_discovery_bounds_evidence_for_large_batches(
    tmp_path: Path,
) -> None:
    service, session_id = create_service(tmp_path / "sessions.db")
    observations = tuple(
        {
            "key": f"ticket-{index}",
            "kind": "entity",
            "subject": f"Ticket observation {index}",
            "entity_id": "ticket-shared",
            "target": "ticket_editor" if index < 13 else "support_dashboard",
        }
        for index in range(26)
    )

    batch(service, session_id, "many-shared-observations", observations=observations)

    shared = [
        item for item in service.relationships(session_id) if item.kind == "shared_data"
    ]
    assert len(shared) == 1
    assert len(shared[0].observation_ids) == 2
    assert len(shared[0].observation_ids) <= 12


@pytest.mark.parametrize("provenance", ["unknown", "excluded"])
def test_parent_child_discovery_ignores_unknown_and_excluded_children(
    tmp_path: Path, provenance: str
) -> None:
    service, session_id = create_service(tmp_path / "sessions.db")
    batch(
        service,
        session_id,
        "uncertain-child",
        observations=(
            {"kind": "entity", "subject": "Parent", "entity_id": "parent-1"},
            {
                "kind": "entity",
                "subject": "Unconfirmed child",
                "entity_id": "child-1",
                "parent_entity_id": "parent-1",
                "provenance": provenance,
            },
        ),
    )
    assert not [
        item
        for item in service.relationships(session_id)
        if item.kind == "parent_child"
    ]


def test_parent_child_discovery_preserves_hypothetical_status_and_confidence(
    tmp_path: Path,
) -> None:
    service, session_id = create_service(tmp_path / "sessions.db")
    batch(
        service,
        session_id,
        "hypothetical-child",
        observations=(
            {"kind": "entity", "subject": "Parent", "entity_id": "parent-1"},
            {
                "kind": "entity",
                "subject": "Possible child",
                "entity_id": "child-1",
                "parent_entity_id": "parent-1",
                "provenance": "hypothesis",
                "confidence": "low",
            },
        ),
    )

    parent_child = [
        item
        for item in service.relationships(session_id)
        if item.kind == "parent_child"
    ]
    assert len(parent_child) == 1
    assert parent_child[0].provenance == "hypothesis"
    assert parent_child[0].confidence == "low"


def test_relationship_requires_valid_evidence_or_explicit_inference(
    tmp_path: Path,
) -> None:
    service, session_id = create_service(tmp_path / "sessions.db")
    with pytest.raises(ValidationError):
        ObservationBatch(
            expected_revision=1,
            request_id="invalid-unmarked",
            observations=({"subject": "Something"},),
            relationships=({"kind": "shared_data", "provenance": "observed"},),
        )
    with pytest.raises(ValidationError):
        ObservationBatch(
            expected_revision=1,
            request_id="inferred-without-confidence",
            observations=({"subject": "Calculated total", "provenance": "inferred"},),
        )
    with pytest.raises(SessionError, match="outside this session"):
        batch(
            service,
            session_id,
            "invalid-reference",
            observations=({"key": "one", "subject": "Ticket", "kind": "entity"},),
            relationships=(
                {
                    "kind": "shared_data",
                    "observation_ids": ["OBS-000000000000000000000000"],
                    "provenance": "observed",
                },
            ),
        )
    assert service.show(session_id).revision == 1
    assert not service.observations(session_id)


def test_scope_rejects_unauthorized_target_and_unknown_terms_are_accepted(
    tmp_path: Path,
) -> None:
    service, session_id = create_service(tmp_path / "sessions.db")
    with pytest.raises(SessionError, match="outside the recorded authorization"):
        batch(
            service,
            session_id,
            "out-of-scope",
            observations=({"subject": "Production dashboard", "target": "production"},),
        )
    with pytest.raises(SessionError, match="outside the recorded authorization"):
        batch(
            service,
            session_id,
            "excluded-operation",
            observations=(
                {
                    "subject": "Bulk deletion",
                    "kind": "operation",
                    "target": "ticket_editor",
                    "operation": "delete",
                },
            ),
        )
    batch(
        service,
        session_id,
        "unknown-words",
        observations=(
            {
                "subject": "Polder coefficient",
                "attribute": "polder coefficient",
                "value": "unsure",
                "provenance": "unknown",
            },
        ),
    )
    assert (
        service.observations(session_id)[0].observation.subject == "Polder coefficient"
    )


def test_restart_migration_export_roundtrip_and_old_export_defaults(
    tmp_path: Path,
) -> None:
    path = tmp_path / "sessions.db"
    service, session_id = create_service(path)
    batch(
        service,
        session_id,
        "persisted",
        observations=(
            {
                "key": "ticket",
                "subject": "Ticket",
                "entity_id": "ticket-1",
                "target": "ticket_editor",
                "kind": "entity",
            },
        ),
    )
    resumed = SessionService(path, DIGEST)
    assert len(resumed.observations(session_id)) == 1
    legacy_path = tmp_path / "pre-observation.db"
    _, legacy_id = create_service(legacy_path)
    with sqlite3.connect(legacy_path) as db:
        db.execute("DROP TABLE relationship_observations")
        db.execute("DROP TABLE relationships")
        db.execute("DROP TABLE observations")
        db.execute("PRAGMA user_version = 2")
    resumed = SessionService(legacy_path, DIGEST)
    assert resumed.observations(legacy_id) == ()
    batch(
        resumed,
        legacy_id,
        "after-migration",
        observations=({"subject": "Ticket reopened", "kind": "state"},),
    )
    payload = resumed.export(legacy_id)
    destination, _ = create_service(tmp_path / "restored.db")
    destination.import_bundle(payload)
    assert json.loads(destination.export(legacy_id)) == json.loads(payload)
    exported = json.loads(payload)
    assert exported["observations"]
    previous_service, previous_id = create_service(tmp_path / "pre-schema-export.db")
    exported = json.loads(previous_service.export(previous_id))
    exported.pop("observations")
    exported.pop("relationships")
    old_import, _ = create_service(tmp_path / "old-export-import.db")
    old_import.import_bundle(json.dumps(exported).encode())
    assert old_import.observations(previous_id) == ()
    with resumed.store.transaction() as db:
        assert db.execute("PRAGMA user_version").fetchone() == (SCHEMA_VERSION,)


def test_compact_payload_size_and_operation_count(tmp_path: Path) -> None:
    service, session_id = create_service(tmp_path / "sessions.db")
    payload = ObservationBatch(
        expected_revision=1,
        request_id="measured-payload",
        observations=tuple(
            {
                "key": f"item-{index}",
                "kind": "attribute",
                "subject": f"Queue field {index}",
                "target": "ticket_editor",
                "attribute": f"field-{index}",
                "value": index,
                "provenance": "observed",
                "evidence": [f"screen-{index}"],
            }
            for index in range(5)
        ),
        relationships=(
            {
                "kind": "dependent_attribute",
                "observation_keys": ["item-0", "item-1"],
                "provenance": "inferred",
                "confidence": "low",
            },
        ),
    )
    payload_bytes = len(payload.model_dump_json().encode())
    assert 0 < payload_bytes < 4_000
    receipt = service.record_observations(session_id, payload)
    assert receipt.revision == 2  # One transaction for five facts and one relationship.
    assert len(service.observations(session_id)) == 5


def test_snapshot_planning_uses_one_revision_and_fixed_session_scope(
    tmp_path: Path,
) -> None:
    service, session_id = create_service(tmp_path / "sessions.db")
    batch(
        service,
        session_id,
        "planner-observations",
        observations=(
            {
                "key": "editor-value",
                "kind": "attribute",
                "subject": "Ticket status",
                "target": "ticket_editor",
                "component": "form",
                "entity_id": "ticket-1",
                "attribute": "status",
                "operation": "read",
                "value": "open",
                "provenance": "observed",
            },
            {
                "key": "dashboard-value",
                "kind": "attribute",
                "subject": "Dashboard status",
                "target": "support_dashboard",
                "component": "table",
                "entity_id": "ticket-1",
                "attribute": "status",
                "operation": "read",
                "value": "closed",
                "provenance": "observed",
            },
        ),
    )
    plan = generate_session_hypotheses(
        HypothesisPlanner(),
        service,
        session_id,
        HypothesisQuery(objective="Compare the observed ticket views", limit=8),
    )
    assert plan.session_revision == service.show(session_id).revision
    assert plan.candidates
    assert all(candidate.observation_ids for candidate in plan.candidates)
    authorization = " ".join(
        constraint
        for candidate in plan.candidates
        for constraint in candidate.authorization_constraints
    )
    assert "Fictional fixture" in authorization
    assert "production" in authorization
    assert "sandbox ticket" in authorization

    snapshot = service.observation_snapshot(session_id)
    outside_scope = snapshot.observations[0].model_copy(
        update={
            "id": "OBS-" + "c" * 24,
            "observation": snapshot.observations[0].observation.model_copy(
                update={"target": "production"}
            ),
            "fingerprint": "c" * 64,
        }
    )
    cross_scope_edge = snapshot.relationships[0].model_copy(
        update={
            "id": "REL-" + "d" * 24,
            "observation_ids": (snapshot.observations[0].id, outside_scope.id),
            "fingerprint": "d" * 64,
        }
    )
    untrusted_snapshot = snapshot.model_copy(
        update={
            "observations": (*snapshot.observations, outside_scope),
            "relationships": (*snapshot.relationships, cross_scope_edge),
        }
    )

    class SnapshotReader:
        def observation_snapshot(self, requested_id: str):
            assert requested_id == session_id
            return untrusted_snapshot

    defensive_plan = generate_session_hypotheses(
        HypothesisPlanner(),
        SnapshotReader(),
        session_id,
        HypothesisQuery(objective="Compare the observed ticket views", limit=8),
    )
    assert defensive_plan.candidates
    assert all(
        outside_scope.id not in candidate.observation_ids
        for candidate in defensive_plan.candidates
    )


def test_agent_can_submit_and_recover_batch_through_cli(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    service, session_id = create_service(tmp_path / "sessions.db")
    payload = tmp_path / "observations.json"
    payload.write_text(
        json.dumps(
            {
                "expected_revision": 1,
                "request_id": "cli-observations",
                "observations": [
                    {
                        "kind": "state",
                        "subject": "A draft remains after reopening",
                        "provenance": "observed",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    assert (
        main(
            [
                "sessions",
                "--store",
                str(service.store.path),
                "observe",
                session_id,
                "--file",
                str(payload),
            ]
        )
        == 0
    )
    assert '"revision":2' in capsys.readouterr().out
    assert (
        main(
            [
                "sessions",
                "--store",
                str(service.store.path),
                "observation-summary",
                session_id,
            ]
        )
        == 0
    )
    assert '"observation_count":1' in capsys.readouterr().out


@pytest.mark.parametrize(
    ("scenario", "subject"),
    (
        ("ecommerce", "A saved basket retains an item count"),
        ("helpdesk", "A reassigned ticket appears in the open queue"),
        ("crm", "A contact uses an unfamiliar lifecycle label"),
        ("inventory", "The lot quantity displays after adjustment"),
        ("scheduling", "A room is available at an unknown local time"),
        ("administrative dashboard", "The chart has an unexplained amber band"),
        ("generic CRUD", "A custom field remains after reopening the record"),
    ),
)
def test_domain_independent_fictional_scenarios(
    tmp_path: Path, scenario: str, subject: str
) -> None:
    service, session_id = create_service(tmp_path / f"{scenario.replace(' ', '-')}.db")
    batch(
        service,
        session_id,
        f"scenario-{scenario.replace(' ', '-')}",
        observations=(
            {
                "subject": subject,
                "detail": f"Fictional {scenario} interface; meaning not fully known.",
                "provenance": "observed",
                "confidence": "medium",
            },
        ),
    )
    assert service.observations(session_id)[0].observation.subject == subject


def test_target_enrichment_keeps_identity_across_untargeted_resubmission(
    tmp_path: Path,
) -> None:
    service, session_id = create_service(tmp_path / "sessions.sqlite3")
    plain = {"kind": "feature", "subject": "Form saves", "component": "form"}
    first = {**plain, "operation": "read"}
    batch(service, session_id, "u-1", observations=[first])
    batch(service, session_id, "u-2", observations=[{**first, "target": "parent_view"}])
    # Both ticket_editor and parent_view permit this; the target stays assigned.
    batch(service, session_id, "u-3", observations=[{**first, "evidence": ["shot-2"]}])
    observations = service.observations(session_id)
    assert len(observations) == 1
    assert observations[0].observation.target == "parent_view"
    assert observations[0].observation.evidence == ("shot-2",)
    service.validate(session_id)
