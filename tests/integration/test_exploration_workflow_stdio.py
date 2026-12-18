"""End-to-end compact exploration through separate official MCP STDIO clients."""

import asyncio
import json
import os
import sqlite3
import sys
import time
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from jsonschema import Draft202012Validator
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from bugatlas import recommendation
from bugatlas.context import slug
from bugatlas.exploration_workflow import (
    ExploreNext,
    ExploreResponse,
    StartExploration,
    ToolError,
    _candidate_surface,
    _compact_explore_response,
    _has_remaining_execution_budget,
    _related_spontaneous_investigation,
    register_exploration_tools,
)
from bugatlas.sessions.analysis import opportunity_id, surfaces
from bugatlas.sessions.models import (
    BudgetMeter,
    BudgetStatus,
    SessionContext,
    SessionScope,
    StoredObservation,
    Target,
)
from bugatlas.sessions.observations import (
    Observation as StoredObservationRecord,
)
from bugatlas.sessions.observations import (
    ObservationDraft,
    ObservationSnapshot,
)
from bugatlas.sessions.service import SessionService
from bugatlas.sessions.store import SessionError

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW_TOOLS = {
    "start_exploration",
    "explore_next",
    "record_outcomes",
    "finish_exploration",
}
RESPONSE_LIMIT_BYTES = 16_526  # Phase 09.4.6.3 median serialized planner payload.
WORKFLOW_METRICS = {
    "calls": 0,
    "request_bytes": 0,
    "response_bytes": 0,
    "rejected": 0,
    "intentional_negative_tests": 0,
    "unexpected_rejections": 0,
    "recovery_attempts": 0,
    "latency_ms": 0.0,
    "by_operation": {},
}


def test_discovery_execution_budget_gate_preserves_unknown_budget() -> None:
    unlimited_unknown = BudgetMeter(limit=None, used=0, remaining=None, source="agent")
    no_active_limit = BudgetMeter(limit=None, used=0, remaining=None, source="system")
    unknown = BudgetStatus(
        investigations=unlimited_unknown,
        hypotheses=unlimited_unknown,
        active_seconds=no_active_limit,
        interactions=unlimited_unknown,
        exhausted=(),
    )
    exhausted = unknown.model_copy(
        update={
            "interactions": BudgetMeter(limit=1, used=1, remaining=0, source="agent"),
            "exhausted": ("interactions",),
        }
    )

    assert _has_remaining_execution_budget(unknown)
    assert not _has_remaining_execution_budget(exhausted)


def test_compact_projection_rejects_snapshot_from_another_revision(
    tmp_path: Path,
) -> None:
    response = ExploreResponse(
        session_id="SES-" + "a" * 32,
        revision=2,
        planning_revision=2,
        lifecycle_state="active",
        observation_count=0,
        relationship_count=0,
        candidates=(),
        next_action="Refresh the shortlist.",
    )
    request = ExploreNext.model_validate(
        {"session_id": response.session_id, "response_profile": "compact"}
    )
    stale_snapshot = SimpleNamespace(
        session=SimpleNamespace(revision=1, authorization_manifest=None)
    )
    service = SessionService(tmp_path / "stale-compact-projection.sqlite3", "0" * 64)

    with pytest.raises(SessionError, match="changed before the compact response"):
        _compact_explore_response(response, request, service, stale_snapshot)


def test_allowlisted_observation_surface_matches_registration_eligibility() -> None:
    scope = SessionScope(
        environment="fictional shipment fixture",
        targets=(
            Target(
                id="shipment_queue",
                label="Shipment queue",
                components=("shipment_list",),
                operations=("read",),
                conditions=("standard_state",),
            ),
        ),
    )
    draft = ObservationDraft(
        subject="A standard shipment row is visible",
        target="shipment_queue",
        component="Shipment List",
        operation="READ",
        condition="Standard State",
        provenance="observed",
    )
    observation = StoredObservationRecord(
        id="OBS-" + "1" * 24,
        session_revision=1,
        created_revision=1,
        updated_revision=1,
        observation=draft,
        fingerprint="a" * 64,
    )
    snapshot = ObservationSnapshot(
        session_revision=1,
        charter="Explore the fictional shipment queue.",
        scope=scope,
        observations=(observation,),
        relationships=(),
    )
    candidate = SimpleNamespace(observation_ids=(observation.id,))

    registered_surface = _candidate_surface(candidate, snapshot, scope, ())
    stored = StoredObservation(
        id=observation.id,
        fingerprint=observation.fingerprint,
        created_revision=1,
        updated_revision=1,
        document={"observation": draft.model_dump(mode="json")},
    )
    enumerated_surfaces = surfaces(
        scope,
        SessionContext(summary="A standard shipment row was observed."),
        (stored,),
    )

    expected = {
        "target": "shipment_queue",
        "component": slug("Shipment List"),
        "operation": slug("READ"),
        "condition": slug("Standard State"),
    }
    assert registered_surface is not None
    assert registered_surface.model_dump(include=set(expected)) == expected
    assert enumerated_surfaces[opportunity_id(registered_surface)] == registered_surface


def test_planner_reuses_only_an_exact_related_spontaneous_investigation() -> None:
    surface = Target.model_validate(
        {
            "id": "parcel_panel",
            "label": "Parcel panel",
            "components": ["status_badge"],
            "operations": ["read"],
        }
    )
    functional_surface = surfaces(
        SessionScope(
            environment="fictional parcel fixture",
            targets=(surface,),
            seeds=(
                {
                    "target": "parcel_panel",
                    "component": "status_badge",
                    "operation": "read",
                },
            ),
        ),
        SessionContext(summary="Synthetic parcel badge"),
    )
    opportunity = next(iter(functional_surface.values()))
    spontaneous = SimpleNamespace(
        surface=opportunity,
        spec=SimpleNamespace(
            spontaneous_discovery=SimpleNamespace(observation_ids=("OBS-1",)),
            hypothesis="Delivered parcels remain pending.",
            oracle="Delivered parcels show delivered.",
        ),
    )
    candidate = SimpleNamespace(
        observation_ids=("OBS-1",),
        objective="Delivered parcels remain pending.",
        oracle="Delivered parcels show delivered.",
    )

    assert (
        _related_spontaneous_investigation(candidate, opportunity, (spontaneous,))
        is spontaneous
    )
    distinct = SimpleNamespace(
        **{
            **candidate.__dict__,
            "objective": "Parcel tracking reference disappears.",
        }
    )
    assert (
        _related_spontaneous_investigation(distinct, opportunity, (spontaneous,))
        is None
    )


def test_authorized_condition_discovery_over_real_stdio(tmp_path: Path) -> None:
    async def exercise() -> None:
        transport, client = await _connect(tmp_path)
        try:
            start = await _call(
                client,
                "start_exploration",
                {
                    "request": {
                        "objective": "Explore a fictional shipment queue",
                        "request_id": "condition-discovery-start",
                        "scope": {
                            "environment": "fictional shipment fixture",
                            "statement": "Read the synthetic shipment list and discover its functional states.",
                            "targets": [
                                {
                                    "label": "Shipment queue",
                                    "components": ["shipment list"],
                                    "operations": ["read"],
                                    "discover_conditions": True,
                                }
                            ],
                            "excluded_conditions": ["archived shipment"],
                        },
                    }
                },
            )
            session_id = start["session_id"]
            checkpoint = await _call(
                client,
                "finish_exploration",
                {
                    "request": {
                        "session_id": session_id,
                        "expected_revision": start["revision"],
                        "request_id": "condition-discovery-checkpoint",
                        "complete": False,
                    }
                },
            )
            assert (
                checkpoint["report"]["checkpoint"]["authorization_manifest"]["digest"]
                == start["authorization_digest"]
            )

            unauthorized = await client.call_tool(
                "explore_next",
                {
                    "request": {
                        "session_id": session_id,
                        "expected_revision": checkpoint["revision"],
                        "request_id": "condition-discovery-operation-negative",
                        "observations": {
                            "observations": [
                                {
                                    "subject": "An export action is visible",
                                    "target": "Shipment queue",
                                    "component": "shipment list",
                                    "operation": "export",
                                    "condition": "delayed shipment",
                                }
                            ]
                        },
                    }
                },
            )
            assert unauthorized.isError
            assert "authorization_operation" in unauthorized.content[0].text
            assert "delayed shipment" not in unauthorized.content[0].text

            discovered = await _call(
                client,
                "explore_next",
                {
                    "request": {
                        "session_id": session_id,
                        "expected_revision": checkpoint["revision"],
                        "request_id": "condition-discovery-observation",
                        "response_profile": "compact",
                        "observations": {
                            "observations": [
                                {
                                    "key": "delayed-row",
                                    "kind": "state",
                                    "subject": "A delayed shipment appears in the synthetic queue",
                                    "target": "Shipment queue",
                                    "component": "shipment list",
                                    "operation": "read",
                                    "condition": "delayed shipment",
                                    "evidence": ["shipment-fixture-row"],
                                },
                                {
                                    "key": "queue-count",
                                    "kind": "value",
                                    "subject": "The displayed queue count includes the delayed shipment",
                                    "target": "Shipment queue",
                                    "component": "shipment list",
                                    "operation": "read",
                                    "condition": "delayed shipment",
                                    "value": 1,
                                    "evidence": ["shipment-fixture-count"],
                                },
                            ],
                            "relationships": [
                                {
                                    "kind": "shared_data",
                                    "observation_keys": ["delayed-row", "queue-count"],
                                    "description": "The queue count reflects rows shown under the same functional state.",
                                    "provenance": "observed",
                                }
                            ],
                        },
                    }
                },
            )
            assert discovered["observation_count"] == 2
            assert discovered["condition_discovery_authorized"] is True
            assert discovered["authorization_scope"]["excluded_conditions"] == [
                "archived_shipment"
            ]
            eligible = [
                item for item in discovered["candidates"] if item["outcome_eligible"]
            ]
            assert eligible, json.dumps(discovered, indent=2)
            coverage = await _call(
                client, "get_exploration_coverage", {"session_id": session_id}
            )
            discovered_opportunity = next(
                item
                for item in coverage["opportunities"]
                if item["surface"]["condition"] == "delayed_shipment"
            )
            assert discovered_opportunity["status"] == "in_progress"
            assert discovered_opportunity["authorization_diagnostic"] is None
            await _close(transport, client)
            transport, client = await _connect(tmp_path)
            resumed = await _call(
                client,
                "start_exploration",
                {
                    "request": {
                        "mode": "resume",
                        "resume_session_id": session_id,
                        "expected_authorization_digest": start["authorization_digest"],
                    }
                },
            )
            assert resumed["resumed"] is True
            assert resumed["authorization_digest"] == start["authorization_digest"]
            recovered = await _call(
                client,
                "finish_exploration",
                {
                    "request": {
                        "session_id": session_id,
                        "expected_revision": discovered["revision"],
                        "request_id": "condition-discovery-final-checkpoint",
                        "complete": False,
                    }
                },
            )
            assert (
                recovered["report"]["checkpoint"]["authorization_manifest"]["digest"]
                == start["authorization_digest"]
            )

            excluded = await client.call_tool(
                "explore_next",
                {
                    "request": {
                        "session_id": session_id,
                        "expected_revision": recovered["revision"],
                        "request_id": "condition-discovery-exclusion-negative",
                        "observations": {
                            "observations": [
                                {
                                    "subject": "An archived shipment is hidden",
                                    "target": "Shipment queue",
                                    "component": "shipment list",
                                    "operation": "read",
                                    "condition": "archived shipment",
                                }
                            ]
                        },
                    }
                },
            )
            assert excluded.isError
            assert "authorization_prohibited" in excluded.content[0].text
            assert "archived shipment" not in excluded.content[0].text
        finally:
            await _close(transport, client)

    asyncio.run(exercise())


def _parameters(directory: Path) -> StdioServerParameters:
    external_distribution = "BUGATLAS_VALIDATION_CLI" in os.environ
    executable = Path(
        os.environ.get("BUGATLAS_VALIDATION_CLI")
        or Path(sys.executable).parent
        / ("bugatlas.exe" if sys.platform == "win32" else "bugatlas")
    )
    args = ["mcp", "serve", "--transport", "stdio"]
    if not external_distribution:
        args.extend(["--root", str(ROOT / "knowledge")])
    args.extend(
        [
            "--index",
            str(directory / "index.sqlite3"),
            "--session-store",
            str(directory / "sessions.sqlite3"),
        ]
    )
    return StdioServerParameters(
        command=str(executable),
        cwd=str(ROOT),
        args=args,
    )


async def _connect(directory: Path):
    transport = stdio_client(_parameters(directory))
    reader, writer = await transport.__aenter__()
    client = ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=30))
    await client.__aenter__()
    await client.initialize()
    return transport, client


async def _close(transport, client) -> None:
    await client.__aexit__(None, None, None)
    await transport.__aexit__(None, None, None)


async def _call(
    client: ClientSession,
    name: str,
    arguments: dict,
    *,
    recovery: bool = False,
) -> dict:
    tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    Draft202012Validator(tools[name].inputSchema).validate(arguments)
    started = time.perf_counter()
    response = await client.call_tool(name, arguments)
    elapsed_ms = (time.perf_counter() - started) * 1000
    _measure(arguments, response, elapsed_ms, recovery=recovery, name=name)
    assert not response.isError, response.content
    assert response.structuredContent is not None
    assert tools[name].outputSchema is not None
    Draft202012Validator(tools[name].outputSchema).validate(response.structuredContent)
    return response.structuredContent


async def _rejected(client: ClientSession, name: str, arguments: dict) -> str:
    tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    Draft202012Validator(tools[name].inputSchema).validate(arguments)
    started = time.perf_counter()
    response = await client.call_tool(name, arguments)
    _measure(
        arguments,
        response,
        (time.perf_counter() - started) * 1000,
        intentional_negative=True,
        name=name,
    )
    assert response.isError
    return response.content[0].text


def _measure(
    arguments: dict,
    response,
    elapsed_ms: float = 0.0,
    *,
    intentional_negative: bool = False,
    recovery: bool = False,
    name: str = "unknown",
) -> None:
    WORKFLOW_METRICS["calls"] += 1
    WORKFLOW_METRICS["request_bytes"] += len(
        json.dumps(arguments, ensure_ascii=False, separators=(",", ":")).encode()
    )
    if response.isError:
        WORKFLOW_METRICS["rejected"] += 1
        WORKFLOW_METRICS[
            "intentional_negative_tests"
            if intentional_negative
            else "unexpected_rejections"
        ] += 1
    payload = response.structuredContent
    if payload is None:
        payload = [item.model_dump(mode="json") for item in response.content]
    WORKFLOW_METRICS["response_bytes"] += len(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
    )
    operation = WORKFLOW_METRICS["by_operation"].setdefault(
        name,
        {
            "calls": 0,
            "accepted": 0,
            "rejected": 0,
            "request_bytes": 0,
            "structured_result_bytes": 0,
            "unavailable_result_sizes": 0,
        },
    )
    request_size = len(
        json.dumps(arguments, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    )
    operation["calls"] += 1
    operation["request_bytes"] += request_size
    if response.isError:
        operation["rejected"] += 1
        operation["unavailable_result_sizes"] += 1
    else:
        operation["accepted"] += 1
        operation["structured_result_bytes"] += len(
            json.dumps(
                response.structuredContent,
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")
        )
    WORKFLOW_METRICS["latency_ms"] += elapsed_ms
    if recovery:
        WORKFLOW_METRICS["recovery_attempts"] += 1


def test_complete_workflow_survives_restart_and_batch_retry(tmp_path: Path) -> None:
    async def exercise() -> None:
        WORKFLOW_METRICS.update(
            calls=0,
            request_bytes=0,
            response_bytes=0,
            rejected=0,
            intentional_negative_tests=0,
            unexpected_rejections=0,
            recovery_attempts=0,
            latency_ms=0.0,
            by_operation={},
        )
        transport, client = await _connect(tmp_path)
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
        assert WORKFLOW_TOOLS <= tools.keys()
        assert len(tools) == 26
        for name in WORKFLOW_TOOLS:
            annotations = tools[name].annotations
            assert annotations and annotations.destructiveHint is False
            assert annotations.idempotentHint is True

        start = await _call(
            client,
            "start_exploration",
            {
                "request": {
                    "objective": "Explore whether a saved ticket title stays consistent.",
                    "request_id": "workflow-create",
                    "scope": {
                        "environment": "fictional disposable helpdesk fixture",
                        "statement": "The user authorizes read and update checks on the synthetic ticket editor only.",
                        "restriction_resolution": "represented_by_structured_scope",
                        "targets": [
                            {
                                "label": "Ticket editor",
                                "components": ["form"],
                                "operations": ["edit"],
                            }
                        ],
                    },
                    "initial_observations": {
                        "observations": [
                            {
                                "key": "title-field",
                                "kind": "attribute",
                                "subject": "ticket title",
                                "detail": "The title field shows the value Draft.",
                                "target": "Ticket editor",
                                "component": "form",
                                "operation": "edit",
                                "entity_id": "synthetic-ticket-1",
                                "attribute": "title",
                                "value": "Draft",
                                "evidence": ["fixture-title-before"],
                                "dimensions": [
                                    {
                                        "name": "title",
                                        "supported_values": ["Draft", "Final"],
                                        "boundaries": [{"kind": "empty"}],
                                    }
                                ],
                            },
                            {
                                "key": "save-action",
                                "kind": "operation",
                                "subject": "save ticket title",
                                "target": "Ticket editor",
                                "component": "form",
                                "operation": "edit",
                                "entity_id": "synthetic-ticket-1",
                                "evidence": ["fixture-save-action"],
                            },
                        ],
                        "relationships": [
                            {
                                "kind": "operation_sequence",
                                "observation_keys": ["title-field", "save-action"],
                                "description": "Editing the title and saving should preserve the reported title value.",
                                "provenance": "observed",
                            }
                        ],
                    },
                }
            },
        )
        assert start["status"] == "active" and start["revision"] == 3
        session_id = start["session_id"]

        shortlist = await _call(
            client,
            "explore_next",
            {
                "request": {
                    "session_id": session_id,
                    "remaining_budget": 3,
                    "response_profile": "compact",
                }
            },
        )
        assert shortlist["response_profile"] == "compact"
        assert shortlist["authorization_digest"] == start["authorization_digest"]
        assert shortlist["authorization_scope"]
        assert shortlist["omitted_sections"]
        shortlist_bytes = len(
            json.dumps(shortlist, ensure_ascii=False, separators=(",", ":")).encode()
        )
        assert shortlist_bytes < RESPONSE_LIMIT_BYTES
        assert shortlist["observation_count"] == 2
        ready = [item for item in shortlist["candidates"] if item["state"] == "ready"]
        assert ready, json.dumps(shortlist, indent=2)
        registered = [item for item in ready if item["investigation_id"]]
        assert registered
        assert all(item["lifecycle"] == "registered_in_progress" for item in registered)
        assert all(item["outcome_eligible"] is True for item in registered)
        assert all(item["investigation_id"].startswith("INV-") for item in registered)
        candidate_id = ready[0]["id"]

        detail = await _call(
            client,
            "explore_next",
            {
                "request": {
                    "session_id": session_id,
                    "detail_candidate_id": candidate_id,
                    "response_profile": "compact",
                }
            },
        )
        assert detail["detail"]["id"] == candidate_id
        assert detail["detail"]["procedure"]
        detail_bytes = len(
            json.dumps(detail, ensure_ascii=False, separators=(",", ":")).encode()
        )
        assert detail_bytes < RESPONSE_LIMIT_BYTES
        assert detail["detail_investigation_id"] == ready[0]["investigation_id"]
        assert detail["detail_oracle_source"] == next(
            item["oracle_source"] for item in registered if item["id"] == candidate_id
        )
        current_revision = detail["revision"]
        await _close(transport, client)

        transport, client = await _connect(tmp_path)
        bad_scope = await client.call_tool(
            "explore_next",
            {
                "request": {
                    "session_id": session_id,
                    "expected_revision": current_revision,
                    "request_id": "workflow-out-of-scope",
                    "observations": {
                        "observations": [
                            {"subject": "other target", "target": "Production"}
                        ]
                    },
                }
            },
        )
        _measure(
            {
                "request": {
                    "session_id": session_id,
                    "expected_revision": current_revision,
                    "request_id": "workflow-out-of-scope",
                    "observations": {
                        "observations": [
                            {"subject": "other target", "target": "Production"}
                        ]
                    },
                }
            },
            bad_scope,
            intentional_negative=True,
        )
        assert bad_scope.isError
        unchanged = await _call(
            client,
            "get_test_session",
            {"session_id": session_id},
            recovery=True,
        )
        assert unchanged["revision"] == current_revision

        outcome = {
            "session_id": session_id,
            "expected_revision": current_revision,
            "request_id": "workflow-results",
            "outcomes": [
                {
                    "candidate_id": item["id"],
                    "outcome": (
                        "blocked"
                        if index == 1
                        else "suspected_defect"
                        if index == 3
                        else "passed"
                    ),
                    "observations": [
                        "The saved title remained Draft after reopening."
                        if index != 1
                        else "The fixture account did not have permission to reopen the synthetic ticket."
                    ],
                    "evidence": [
                        {
                            "reference": f"fixture-title-after-{index}",
                            "observation": "Title remained Draft after reopen.",
                        }
                    ],
                    "executed_variations": [
                        item["variations"][0]["id"]
                        if item["variations"]
                        else "edit title, save, reopen"
                    ],
                    "interactions": 4,
                    "agent_effort_seconds": 42,
                    **(
                        {"blocked_reason": "The fixture denied the reopen operation."}
                        if index == 1
                        else {}
                    ),
                }
                for index, item in enumerate(registered, start=1)
            ],
        }
        # Audit regression: planner-shaped IDs alone are insufficient unless the
        # corresponding investigation was persisted in this session.
        unregistered = dict(
            outcome,
            request_id="workflow-unregistered-candidate",
            outcomes=[
                {
                    "candidate_id": "HYP-" + "0" * 24,
                    "outcome": "passed",
                    "observations": [
                        "Synthetic candidate without a stored investigation."
                    ],
                }
            ],
        )
        unregistered_response = await client.call_tool(
            "record_outcomes", {"request": unregistered}
        )
        _measure(
            {"request": unregistered},
            unregistered_response,
            intentional_negative=True,
        )
        assert unregistered_response.isError

        # Dots, path separators and overlong values are rejected by the public
        # EvidenceID pattern/bounds and return field-specific diagnostics.
        for index, reference in enumerate(
            (".playwright-mcp/page-1", "/page-1", "e" * 81), start=1
        ):
            malformed = dict(
                outcome,
                request_id=f"workflow-bad-evidence-{index}",
                outcomes=[
                    dict(
                        outcome["outcomes"][0],
                        evidence=[
                            {
                                "reference": reference,
                                "observation": "Synthetic fixture evidence.",
                            }
                        ],
                    )
                ],
            )
            malformed_response = await client.call_tool(
                "record_outcomes", {"request": malformed}
            )
            _measure(
                {"request": malformed},
                malformed_response,
                intentional_negative=True,
            )
            assert malformed_response.isError
            diagnostic = json.loads(malformed_response.content[0].text)
            assert diagnostic["error"] == "invalid_arguments"
            detail = diagnostic["details"][0]
            assert detail["field"].endswith("reference")
            assert (
                "pattern" in detail["expected"]
                or "maximum length" in detail["expected"]
            )
            assert reference not in json.dumps(diagnostic)

        unchanged = await _call(client, "get_test_session", {"session_id": session_id})
        assert unchanged["revision"] == current_revision

        stale = dict(outcome, expected_revision=current_revision - 1)
        stale_response = await client.call_tool("record_outcomes", {"request": stale})
        _measure({"request": stale}, stale_response, intentional_negative=True)
        assert stale_response.isError
        # The invalid second item proves that a batch rolls back its valid first item.
        rollback = dict(outcome)
        rollback["outcomes"] = [
            *outcome["outcomes"],
            {
                "investigation_id": "INV-" + "0" * 32,
                "outcome": "passed",
                "observations": ["Must roll back with the invalid batch item."],
            },
        ]
        rollback_response = await client.call_tool(
            "record_outcomes", {"request": rollback}
        )
        _measure({"request": rollback}, rollback_response, intentional_negative=True)
        assert rollback_response.isError
        unchanged = await _call(client, "get_test_session", {"session_id": session_id})
        assert unchanged["revision"] == current_revision

        result = await _call(
            client, "record_outcomes", {"request": outcome}, recovery=True
        )
        replay = await _call(client, "record_outcomes", {"request": outcome})
        assert result == replay and result["recorded"] == len(registered)
        adaptive = await _call(
            client,
            "explore_next",
            {"request": {"session_id": session_id, "remaining_budget": 3}},
        )
        passed_item = next(
            item for item in outcome["outcomes"] if item["outcome"] == "passed"
        )
        executed_id = passed_item["executed_variations"][0]
        followups = [
            item
            for item in adaptive["candidates"]
            if item["id"] != passed_item["candidate_id"]
            and "unexecuted variations after the passed representative"
            in item["objective"]
        ]
        assert followups
        assert all(
            executed_id not in {variation["id"] for variation in item["variations"]}
            for item in followups
        )
        blocked_item = next(
            item for item in outcome["outcomes"] if item["outcome"] == "blocked"
        )
        assert blocked_item["candidate_id"] not in {
            item["id"] for item in adaptive["candidates"]
        }
        assert any(
            item["strategy"] == "verify_suspected_defect"
            and "Reproduce and validate the suspected behavior" in item["objective"]
            for item in adaptive["candidates"]
        )
        coverage = await _call(
            client, "get_exploration_coverage", {"session_id": session_id}
        )
        assert {
            "observed_feature",
            "entity_operation",
            "functional_relationship",
            "failure_mechanism",
            "executed_variation",
            "hypothesis_evaluation",
        } <= coverage["dimensions"].keys()
        assert coverage["variation_status_counts"].get("passed", 0) >= 1
        assert coverage["variation_status_counts"].get("blocked", 0) >= 1
        assert coverage["variation_status_counts"].get("failed", 0) >= 1
        assert coverage["variation_kinds"]
        assert coverage["variation_dimensions"]["title"]["denominator"] >= 1
        assert all(
            {"numerator", "denominator", "applicability", "evidence", "limitations"}
            <= dimension.keys()
            and dimension["limitations"]
            for dimension in coverage["dimensions"].values()
        )
        prerequisite_change = await _call(
            client,
            "explore_next",
            {
                "request": {
                    "session_id": session_id,
                    "expected_revision": adaptive["revision"],
                    "request_id": "workflow-access-restored",
                    "observations": {
                        "observations": [
                            {
                                "kind": "state",
                                "subject": "Reopen permission is now available",
                                "target": "Ticket editor",
                                "component": "form",
                                "operation": "edit",
                            }
                        ]
                    },
                }
            },
        )
        assert any(
            item["strategy"] == "increase_depth"
            for item in prerequisite_change["candidates"]
        )
        followup = next(
            item
            for item in prerequisite_change["candidates"]
            if item["strategy"] == "increase_depth"
        )
        followup_detail = await _call(
            client,
            "explore_next",
            {
                "request": {
                    "session_id": session_id,
                    "detail_candidate_id": followup["id"],
                }
            },
        )
        assert followup_detail["detail"]["id"] == followup["id"]
        assert followup_detail["detail"]["procedure"]
        assert (
            followup_detail["detail_investigation_id"] == followup["investigation_id"]
        )
        finished_candidate_ids = {
            item["candidate_id"]
            for item in outcome["outcomes"]
            if item["outcome"] != "blocked"
        }
        assert finished_candidate_ids
        next_shortlist = await _call(
            client,
            "explore_next",
            {"request": {"session_id": session_id, "remaining_budget": 3}},
        )
        assert not (
            finished_candidate_ids
            & {item["id"] for item in next_shortlist["candidates"]}
        )
        # The first finished outcome, in response order: picking from the set
        # made the run depend on string-hash ordering.
        historical_id = next(
            item["candidate_id"]
            for item in outcome["outcomes"]
            if item["candidate_id"] in finished_candidate_ids
        )
        historical_detail = await _call(
            client,
            "explore_next",
            {
                "request": {
                    "session_id": session_id,
                    "detail_candidate_id": historical_id,
                }
            },
        )
        assert historical_detail["detail"]["id"] == historical_id
        assert historical_detail["detail_investigation_id"]
        finish = await _call(
            client,
            "finish_exploration",
            {
                "request": {
                    "session_id": session_id,
                    "expected_revision": historical_detail["revision"],
                    "request_id": "workflow-finish",
                }
            },
        )
        blocked = [item for item in finish["unresolved"] if item["status"] == "blocked"]
        assert blocked
        assert not finish["completed"] and finish["status"] == "active"
        assert finish["report"]["checkpoint"]["findings"] == []
        completion_request = {
            "request": {
                "session_id": session_id,
                "expected_revision": finish["revision"],
                "request_id": "workflow-finish-ack",
                "acknowledge_unresolved": True,
            }
        }
        acknowledged = await _call(
            client, "finish_exploration", completion_request, recovery=True
        )
        assert acknowledged["completed"]
        assert acknowledged["unresolved"] == finish["unresolved"]
        completion_replay = await _call(
            client, "finish_exploration", completion_request
        )
        replay_telemetry = completion_replay["report"]["checkpoint"].pop("telemetry")
        acknowledged_telemetry = acknowledged["report"]["checkpoint"].pop("telemetry")
        assert completion_replay == acknowledged
        assert replay_telemetry["observed_calls"] == (
            acknowledged_telemetry["observed_calls"] + 1
        )
        assert WORKFLOW_METRICS["calls"] == 24
        assert WORKFLOW_METRICS["rejected"] == 7
        assert WORKFLOW_METRICS["intentional_negative_tests"] == 7
        assert WORKFLOW_METRICS["unexpected_rejections"] == 0
        assert WORKFLOW_METRICS["recovery_attempts"] == 3
        print(
            "SCRIPTED_MCP_METRICS "
            + json.dumps(
                {
                    **WORKFLOW_METRICS,
                    "registered_candidates": len(registered),
                    "default_shortlist_response_bytes": shortlist_bytes,
                    "candidate_detail_response_bytes": detail_bytes,
                },
                sort_keys=True,
            )
        )
        await _close(transport, client)

    asyncio.run(exercise())


def test_minimal_scope_normalizes_open_terms_and_resume_is_explicit(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        transport, client = await _connect(tmp_path)
        start = await _call(
            client,
            "start_exploration",
            {
                "request": {
                    "objective": "Inspect a fictional widget renderer",
                    "request_id": "minimal-start",
                    "scope": {
                        "environment": "disposable local fixture",
                        "statement": "The user authorizes checks on this fictional widget only.",
                        "restriction_resolution": "represented_by_structured_scope",
                        "targets": [
                            {
                                "label": "Widget renderer",
                                "components": ["glyph render"],
                                "operations": ["publish record"],
                            }
                        ],
                    },
                }
            },
        )
        assert start["status"] == "active" and start["revision"] == 2
        invalid_resume = await client.call_tool(
            "start_exploration",
            {
                "request": {
                    "mode": "resume",
                    "resume_session_id": start["session_id"],
                    "budget": {"investigations": 3},
                }
            },
        )
        assert invalid_resume.isError
        resumed = await _call(
            client,
            "start_exploration",
            {
                "request": {
                    "mode": "resume",
                    "resume_session_id": start["session_id"],
                }
            },
        )
        assert resumed["resumed"] and resumed["revision"] == start["revision"]
        await _close(transport, client)

    asyncio.run(exercise())


def test_eight_investigation_batch_uses_one_outcome_and_finish_call(
    tmp_path: Path,
) -> None:
    async def exercise() -> None:
        WORKFLOW_METRICS.update(
            calls=0,
            request_bytes=0,
            response_bytes=0,
            rejected=0,
            intentional_negative_tests=0,
            unexpected_rejections=0,
            recovery_attempts=0,
            latency_ms=0.0,
            by_operation={},
        )
        transport, client = await _connect(tmp_path)
        opportunities = [
            {"component": f"field {index}", "operation": "edit"}
            for index in range(1, 9)
        ]
        observations = []
        relationships = []
        for index in range(1, 9):
            before_key = f"before-{index}"
            save_key = f"save-{index}"
            component = f"field {index}"
            observations.extend(
                [
                    {
                        "key": before_key,
                        "kind": "attribute",
                        "subject": f"synthetic profile field {index}",
                        "detail": f"Field {index} initially contains Sample {index}.",
                        "target": "Synthetic profile",
                        "component": component,
                        "operation": "edit",
                        "entity_id": f"profile-{index}",
                        "attribute": "value",
                        "value": f"Sample {index}",
                        "evidence": [f"before-{index}"],
                    },
                    {
                        "key": save_key,
                        "kind": "operation",
                        "subject": f"save synthetic profile field {index}",
                        "target": "Synthetic profile",
                        "component": component,
                        "operation": "edit",
                        "entity_id": f"profile-{index}",
                        "evidence": [f"save-action-{index}"],
                    },
                ]
            )
            relationships.append(
                {
                    "kind": "operation_sequence",
                    "observation_keys": [before_key, save_key],
                    "description": f"Saving field {index} should preserve its entered value.",
                    "provenance": "observed",
                }
            )
        start = await _call(
            client,
            "start_exploration",
            {
                "request": {
                    "objective": "Explore persistence of eight independent synthetic profile fields.",
                    "request_id": "eight-start",
                    "scope": {
                        "environment": "fictional disposable profile fixture",
                        "statement": "The user authorizes edits to the synthetic profile fixture only.",
                        "restriction_resolution": "represented_by_structured_scope",
                        "targets": [
                            {
                                "label": "Synthetic profile",
                                "components": [
                                    f"field {index}" for index in range(1, 9)
                                ],
                                "operations": ["edit"],
                                "opportunities": opportunities,
                            }
                        ],
                    },
                    "initial_observations": {
                        "observations": observations,
                        "relationships": relationships,
                    },
                }
            },
        )
        exploration = await _call(
            client,
            "explore_next",
            {
                "request": {
                    "session_id": start["session_id"],
                    "remaining_budget": 8,
                }
            },
        )
        candidates = [
            item
            for item in exploration["candidates"]
            if item["state"] == "ready" and item["investigation_id"]
        ][:8]
        assert len(candidates) == 8, json.dumps(exploration, indent=2)
        outcome = await _call(
            client,
            "record_outcomes",
            {
                "request": {
                    "session_id": start["session_id"],
                    "expected_revision": exploration["revision"],
                    "request_id": "eight-outcomes",
                    "outcomes": [
                        {
                            "candidate_id": item["id"],
                            "outcome": "inconclusive" if index == 1 else "passed",
                            "observations": [
                                f"Field {index} retained its value after reopening."
                            ],
                            "evidence": [
                                {
                                    "reference": f"after-{index}",
                                    "observation": f"Field {index} was retained.",
                                }
                            ],
                            "executed_variations": [
                                f"edit field {index}, save, reopen"
                            ],
                            "interactions": 3,
                            "agent_effort_seconds": 30,
                        }
                        for index, item in enumerate(candidates, start=1)
                    ],
                }
            },
        )
        finish = await _call(
            client,
            "finish_exploration",
            {
                "request": {
                    "session_id": start["session_id"],
                    "expected_revision": outcome["revision"],
                    "request_id": "eight-finish",
                    "acknowledge_unresolved": True,
                    "rationale": "Finish after acknowledging the inconclusive result and remaining registered gaps.",
                }
            },
        )
        assert outcome["recorded"] == 8
        assert finish["completed"] and not finish["unresolved"]
        coverage = finish["report"]["coverage"]
        assert (
            coverage["counts"]["evaluated"]
            + len(finish["report"]["checkpoint"]["gaps"])
            == 8
        )
        assert WORKFLOW_METRICS["calls"] == 4
        assert WORKFLOW_METRICS["rejected"] == 0

        high_level_metrics = WORKFLOW_METRICS.copy()
        WORKFLOW_METRICS.update(
            calls=0,
            request_bytes=0,
            response_bytes=0,
            rejected=0,
            intentional_negative_tests=0,
            unexpected_rejections=0,
            recovery_attempts=0,
            latency_ms=0.0,
            by_operation={},
        )
        low_scope = {
            "environment": "fictional disposable profile fixture",
            "narrative_resolution": "represented_by_structured_scope",
            "targets": [
                {
                    "id": "synthetic_profile",
                    "label": "Synthetic profile",
                    "components": [f"field_{index}" for index in range(1, 9)],
                    "operations": ["edit"],
                }
            ],
            "seeds": [
                {
                    "target": "synthetic_profile",
                    "component": f"field_{index}",
                    "operation": "edit",
                }
                for index in range(1, 9)
            ],
        }
        low_create = await _call(
            client,
            "create_test_session",
            {
                "request_id": "low-create",
                "session": {
                    "objective": "Explore persistence of eight independent synthetic profile fields.",
                    "charter": "The user authorizes edits to the synthetic profile fixture only.",
                    "scope": low_scope,
                    "context": {
                        "summary": "Eight synthetic fields are available for editing."
                    },
                    "budget": {"investigations": 8},
                },
            },
        )
        low_session_id = low_create["session_id"]
        activation = await _call(
            client,
            "manage_session_status",
            {
                "session_id": low_session_id,
                "change": {
                    "expected_revision": low_create["revision"],
                    "request_id": "low-activate",
                    "status": "active",
                    "rationale": "Start the synthetic field exploration.",
                },
            },
        )
        low_revision = activation["revision"]
        for index in range(1, 9):
            progressive = await _call(
                client,
                "update_session_context",
                {
                    "session_id": low_session_id,
                    "change": {
                        "expected_revision": low_revision,
                        "request_id": f"low-observation-{index}",
                        "context": {
                            "surfaces": [
                                {
                                    "target": "synthetic_profile",
                                    "component": f"field_{index}",
                                    "operation": "edit",
                                }
                            ]
                        },
                    },
                },
            )
            low_revision = progressive["revision"]
        checkpoint = await _call(
            client,
            "get_session_checkpoint",
            {"session_id": low_session_id, "known_revision": low_revision},
        )
        assert len(checkpoint["gaps"]) == 8
        for index, gap in enumerate(checkpoint["gaps"], start=1):
            registered = await _call(
                client,
                "manage_investigation",
                {
                    "session_id": low_session_id,
                    "change": {
                        "expected_revision": low_revision,
                        "request_id": f"low-register-{index}",
                        "action": "register",
                        "investigation": {
                            "opportunity_id": gap["id"],
                            "hypothesis": f"Field {index} may not retain its saved value.",
                            "oracle": f"Field {index} should retain the submitted value.",
                            "cost": "low",
                        },
                    },
                },
            )
            low_revision = registered["revision"]
            started = await _call(
                client,
                "manage_investigation",
                {
                    "session_id": low_session_id,
                    "change": {
                        "expected_revision": low_revision,
                        "request_id": f"low-start-{index}",
                        "action": "progress",
                        "investigation_id": registered["entity_id"],
                        "status": "in_progress",
                        "rationale": "Run this field's representative save and reopen check.",
                    },
                },
            )
            low_revision = started["revision"]
            result = await _call(
                client,
                "record_test_result",
                {
                    "session_id": low_session_id,
                    "result": {
                        "expected_revision": low_revision,
                        "request_id": f"low-result-{index}",
                        "investigation_id": registered["entity_id"],
                        "outcome": "inconclusive" if index == 1 else "passed",
                        "observations": [
                            f"Field {index} retained its value after reopening."
                        ],
                        "evidence": [
                            {
                                "reference": f"low-after-{index}",
                                "observation": f"Field {index} was retained.",
                            }
                        ],
                        "executed_variations": [f"edit field {index}, save, reopen"],
                        "interactions": 3,
                        "agent_effort_seconds": 30,
                    },
                },
            )
            low_revision = result["revision"]
        await _call(
            client,
            "get_session_checkpoint",
            {"session_id": low_session_id, "known_revision": low_revision},
        )
        completed = await _call(
            client,
            "manage_session_status",
            {
                "session_id": low_session_id,
                "change": {
                    "expected_revision": low_revision,
                    "request_id": "low-finish",
                    "status": "completed",
                    "rationale": "All eight synthetic investigations are complete.",
                },
            },
        )
        low_report = await _call(
            client,
            "generate_session_report",
            {
                "session_id": low_session_id,
                "detail": "detailed",
                "limit": 20,
            },
        )
        assert completed["revision"] == low_report["checkpoint"]["session"]["revision"]
        assert len(low_report["investigations"]) == 8
        assert len(low_report["findings"]) == 0
        assert WORKFLOW_METRICS["calls"] == 38
        assert WORKFLOW_METRICS["rejected"] == 0
        print(
            "SCRIPTED_EIGHT_METRICS "
            + json.dumps(
                {"high_level": high_level_metrics, "low_level": WORKFLOW_METRICS},
                sort_keys=True,
            )
        )
        await _close(transport, client)

    asyncio.run(exercise())


def test_fictional_cross_domain_lifecycles_persist_zero_defect_results(
    tmp_path: Path,
) -> None:
    """Exercise the high-level contract with unrelated open application vocabulary."""

    async def exercise() -> None:
        WORKFLOW_METRICS.update(
            calls=0, request_bytes=0, response_bytes=0, rejected=0, latency_ms=0.0
        )
        domains = (
            ("e-commerce", "product editor", "line item total", "change quantity"),
            ("helpdesk", "ticket editor", "priority label", "change priority"),
            ("CRM", "lead workspace", "lead stage", "move stage"),
            ("inventory", "stock ledger", "available units", "adjust stock"),
            ("scheduling", "appointment board", "appointment time", "reschedule"),
            ("generic CRUD", "access form", "member role", "update role"),
        )
        transport, client = await _connect(tmp_path)
        completed: list[tuple[str, str]] = []
        investigations_recorded = 0
        for index, (domain, target, component, operation) in enumerate(domains):
            start = await _call(
                client,
                "start_exploration",
                {
                    "request": {
                        "objective": f"Explore one authorized {domain} update.",
                        "request_id": f"{index}-start",
                        "scope": {
                            "environment": f"fictional disposable {domain} fixture",
                            "statement": f"The user authorizes a synthetic {operation} in this fixture.",
                            "targets": [
                                {
                                    "label": target,
                                    "components": [component],
                                    "operations": [operation],
                                    "opportunities": [
                                        {"component": component, "operation": operation}
                                    ],
                                }
                            ],
                        },
                    }
                },
            )
            assert start["status"] == "active" and start["revision"] == 2

            exploration = await _call(
                client,
                "explore_next",
                {
                    "request": {
                        "session_id": start["session_id"],
                        "expected_revision": start["revision"],
                        "request_id": f"{index}-observations",
                        "remaining_budget": 4,
                        "observations": {
                            "observations": [
                                {
                                    "key": "before",
                                    "kind": "attribute",
                                    "subject": f"{component} before update",
                                    "detail": "A fictional sample value is displayed.",
                                    "target": target,
                                    "component": component,
                                    "operation": operation,
                                    "entity_id": f"synthetic-{index}",
                                    "attribute": "sample value",
                                    "value": "sample A",
                                    "evidence": [f"fictional-{index}-before"],
                                    "dimensions": [
                                        {
                                            "name": "sample value",
                                            "supported_values": [
                                                "sample A",
                                                "sample B",
                                            ],
                                        }
                                    ],
                                },
                                {
                                    "key": "save",
                                    "kind": "operation",
                                    "subject": f"save {component}",
                                    "target": target,
                                    "component": component,
                                    "operation": operation,
                                    "entity_id": f"synthetic-{index}",
                                    "evidence": [f"fictional-{index}-save"],
                                },
                            ],
                            "relationships": [
                                {
                                    "kind": "operation_sequence",
                                    "observation_keys": ["before", "save"],
                                    "description": "Saving the sample update should preserve the displayed value.",
                                    "provenance": "observed",
                                }
                            ],
                        },
                    }
                },
            )
            candidates = [
                item
                for item in exploration["candidates"]
                if item["state"] == "ready" and item["investigation_id"]
            ]
            assert candidates, (
                f"No grounded candidate for fictional {domain}: {exploration}"
            )
            assert all(item["procedure"] for item in candidates)
            assert exploration["observation_count"] == 2

            outcome = await _call(
                client,
                "record_outcomes",
                {
                    "request": {
                        "session_id": start["session_id"],
                        "expected_revision": exploration["revision"],
                        "request_id": f"{index}-passed",
                        "outcomes": [
                            {
                                "candidate_id": item["id"],
                                "outcome": "passed",
                                "observations": [
                                    "The fictional sample value remained consistent after reopening."
                                ],
                                "evidence": [
                                    {
                                        "reference": f"fictional-{index}-after-{candidate_index}",
                                        "observation": "The sample value remained consistent.",
                                    }
                                ],
                                "executed_variations": [
                                    item["variations"][0]["id"]
                                    if item["variations"]
                                    else f"update {component}, save, reopen"
                                ],
                                "interactions": 3,
                                "agent_effort_seconds": 20,
                            }
                            for candidate_index, item in enumerate(candidates)
                        ],
                    }
                },
            )
            assert outcome["recorded"] == len(candidates)
            investigations_recorded += outcome["recorded"]
            next_plan = await _call(
                client,
                "explore_next",
                {"request": {"session_id": start["session_id"], "remaining_budget": 4}},
            )
            assert not (
                {item["id"] for item in candidates}
                & {item["id"] for item in next_plan["candidates"]}
            )
            finish = await _call(
                client,
                "finish_exploration",
                {
                    "request": {
                        "session_id": start["session_id"],
                        "expected_revision": next_plan["revision"],
                        "request_id": f"{index}-finish",
                        "acknowledge_unresolved": True,
                    }
                },
            )
            assert finish["completed"]
            assert finish["report"]["findings"] == []
            assert (
                finish["report"]["checkpoint"]["session"]["revision"]
                == finish["revision"]
            )
            assert finish["report"]["coverage"]["counts"]["evaluated"] == 1
            assert isinstance(finish["unresolved"], list)
            completed.append((domain, start["session_id"]))

        assert WORKFLOW_METRICS["calls"] == 30
        assert WORKFLOW_METRICS["rejected"] == 0
        await _close(transport, client)

        with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
            for domain, session_id in completed:
                session_document = db.execute(
                    "SELECT document FROM sessions WHERE id = ?", (session_id,)
                ).fetchone()[0]
                observation_count = db.execute(
                    "SELECT count(*) FROM observations WHERE session_id = ?",
                    (session_id,),
                ).fetchone()[0]
                relationship_count = db.execute(
                    "SELECT count(*) FROM relationships WHERE session_id = ?",
                    (session_id,),
                ).fetchone()[0]
                investigation_rows = db.execute(
                    "SELECT document FROM investigations WHERE session_id = ?",
                    (session_id,),
                ).fetchall()
                assert observation_count == 2, domain
                assert relationship_count == 1, domain
                investigations = [json.loads(row[0]) for row in investigation_rows]
                assert any(item["outcome"] == "passed" for item in investigations), (
                    domain
                )
                assert all(
                    item["outcome"] in {"passed", "not_evaluated"}
                    for item in investigations
                ), domain
                assert all(
                    item["executed_variations"]
                    for item in investigations
                    if item["outcome"] == "passed"
                ), domain
                finding_count = db.execute(
                    "SELECT count(*) FROM findings WHERE session_id = ?", (session_id,)
                ).fetchone()[0]
                assert json.loads(session_document)["status"] == "completed", domain
                assert finding_count == 0, domain

        print(
            "CROSS_DOMAIN_MCP_METRICS "
            + json.dumps(
                {
                    **WORKFLOW_METRICS,
                    "bugatlas_calls": WORKFLOW_METRICS["calls"],
                    "domains": len(domains),
                    "admin_calls": 0,
                    "candidate_detail_requests": 0,
                    "investigations_recorded": investigations_recorded,
                },
                sort_keys=True,
            )
        )

    asyncio.run(exercise())


def test_explore_next_recommend_detail_register_journey_over_stdio(
    tmp_path: Path,
) -> None:
    """An agent can inspect a suggestion before opting into persisted work."""

    async def exercise() -> None:
        WORKFLOW_METRICS.update(
            calls=0,
            request_bytes=0,
            response_bytes=0,
            rejected=0,
            intentional_negative_tests=0,
            unexpected_rejections=0,
            recovery_attempts=0,
            latency_ms=0.0,
            by_operation={},
        )
        transport, client = await _connect(tmp_path)
        try:
            started = await _call(
                client,
                "start_exploration",
                {
                    "request": {
                        "objective": "Explore a fictional ticket title editor.",
                        "request_id": "imp038-journey-start",
                        "scope": {
                            "environment": "fictional helpdesk fixture",
                            "statement": "Read and edit synthetic ticket titles.",
                            "excluded_operations": ["delete"],
                            "targets": [
                                {
                                    "label": "Ticket editor",
                                    "components": ["title field"],
                                    "operations": ["edit"],
                                    "opportunities": [
                                        {
                                            "component": "title field",
                                            "operation": "edit",
                                        }
                                    ],
                                }
                            ],
                        },
                        "initial_observations": {
                            "observations": [
                                {
                                    "key": "title",
                                    "kind": "attribute",
                                    "subject": "The title field shows a draft title.",
                                    "target": "Ticket editor",
                                    "component": "title field",
                                    "operation": "edit",
                                    "entity_id": "synthetic-ticket-038",
                                    "attribute": "title",
                                    "value": "Draft",
                                    "evidence": ["fixture-title-before"],
                                    "dimensions": [
                                        {
                                            "name": "title",
                                            "supported_values": ["Draft", "Final"],
                                        }
                                    ],
                                },
                                {
                                    "key": "save",
                                    "kind": "operation",
                                    "subject": "Save the synthetic title.",
                                    "target": "Ticket editor",
                                    "component": "title field",
                                    "operation": "edit",
                                    "entity_id": "synthetic-ticket-038",
                                    "evidence": ["fixture-save"],
                                },
                            ],
                            "relationships": [
                                {
                                    "kind": "operation_sequence",
                                    "observation_keys": ["title", "save"],
                                    "description": "Saving should retain the reported title.",
                                    "provenance": "observed",
                                }
                            ],
                        },
                    }
                },
            )
            session_id = started["session_id"]
            recommendation = await _call(
                client,
                "explore_next",
                {
                    "request": {
                        "session_id": session_id,
                        "expected_revision": started["revision"],
                        "register_candidates": False,
                        "response_profile": "compact",
                    }
                },
            )
            ready = [
                item
                for item in recommendation["candidates"]
                if item["state"] == "ready"
            ]
            assert ready, recommendation
            assert all(item["investigation_id"] is None for item in ready)
            assert all(item["outcome_eligible"] is False for item in ready)
            assert recommendation["response_profile"] == "compact"
            assert recommendation["authorization_digest"]
            assert recommendation["authorization_scope"]["targets"]
            assert recommendation["authorization_scope"]["excluded_operations"] == [
                "delete"
            ]
            assert recommendation["lifecycle_state"] == "active"
            assert recommendation["lifecycle"]["termination_reason"] is None
            assert recommendation["budget"]
            assert recommendation["condition_discovery_authorized"] is False
            assert recommendation["omitted_sections"]
            assert all(item["procedure"] == [] for item in ready)
            assert all(
                item["variation_count"] >= len(item["variations"]) for item in ready
            )
            compact_size = len(
                json.dumps(
                    recommendation,
                    ensure_ascii=False,
                    separators=(",", ":"),
                ).encode("utf-8")
            )
            assert compact_size < 6427  # Paired IMP-041 standard shortlist baseline.
            assert recommendation["revision"] == started["revision"]
            with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
                assert (
                    db.execute(
                        "SELECT count(*) FROM investigations WHERE session_id = ?",
                        (session_id,),
                    ).fetchone()[0]
                    == 0
                )

            candidate_id = ready[0]["id"]
            detail = await _call(
                client,
                "explore_next",
                {
                    "request": {
                        "session_id": session_id,
                        "detail_candidate_id": candidate_id,
                        "register_candidates": False,
                    }
                },
            )
            assert detail["detail"]["id"] == candidate_id
            assert detail["detail"]["procedure"]
            assert "response_profile" not in detail
            assert detail["detail_investigation_id"] is None

            registered = await _call(
                client,
                "explore_next",
                {
                    "request": {
                        "session_id": session_id,
                        "expected_revision": detail["revision"],
                        "register_candidates": True,
                    }
                },
            )
            eligible = [
                item for item in registered["candidates"] if item["outcome_eligible"]
            ]
            assert eligible, registered
            assert all(item["investigation_id"].startswith("INV-") for item in eligible)
            assert all(
                item["lifecycle"] == "registered_in_progress" for item in eligible
            )
            revision_after_registration = registered["revision"]

            retry_arguments = {
                "request": {
                    "session_id": session_id,
                    "expected_revision": detail["revision"],
                    "register_candidates": True,
                }
            }
            retry_started = time.perf_counter()
            retry = await client.call_tool("explore_next", retry_arguments)
            _measure(
                retry_arguments,
                retry,
                (time.perf_counter() - retry_started) * 1000,
                intentional_negative=True,
            )
            assert retry.isError
            assert "revision_conflict" in str(retry.content)
            with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
                current_revision = db.execute(
                    "SELECT revision FROM sessions WHERE id = ?", (session_id,)
                ).fetchone()[0]
                registered_count = db.execute(
                    "SELECT count(*) FROM investigations WHERE session_id = ?",
                    (session_id,),
                ).fetchone()[0]
            assert current_revision == revision_after_registration
            assert registered_count == len(eligible)
            assert WORKFLOW_METRICS["calls"] == 5
            assert WORKFLOW_METRICS["rejected"] == 1
            assert WORKFLOW_METRICS["unexpected_rejections"] == 0
            assert WORKFLOW_METRICS["recovery_attempts"] == 0
            print(
                "IMP038_MCP_METRICS "
                + json.dumps(
                    {
                        **WORKFLOW_METRICS,
                        "low_level_fallback_calls": 0,
                        "compact_shortlist_response_bytes": compact_size,
                    },
                    sort_keys=True,
                )
            )
            with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
                assert db.execute(
                    "SELECT count(*) FROM investigations WHERE session_id = ?",
                    (session_id,),
                ).fetchone()[0] == len(eligible)
        finally:
            await _close(transport, client)

    asyncio.run(exercise())


def test_spontaneous_discovery_registers_and_validates_without_planner_candidate(
    tmp_path: Path,
) -> None:
    """A cited discovery enters the ordinary authorized outcome lifecycle."""

    async def exercise() -> None:
        WORKFLOW_METRICS.update(
            calls=0,
            request_bytes=0,
            response_bytes=0,
            rejected=0,
            intentional_negative_tests=0,
            unexpected_rejections=0,
            recovery_attempts=0,
            latency_ms=0.0,
            by_operation={},
        )
        transport, client = await _connect(tmp_path)
        try:
            start = await _call(
                client,
                "start_exploration",
                {
                    "request": {
                        "objective": "Inspect a fictional parcel status panel.",
                        "request_id": "spontaneous-start",
                        "scope": {
                            "environment": "fictional parcel fixture",
                            "statement": "Read the synthetic parcel status panel.",
                            "excluded_conditions": ["cancelled"],
                            "targets": [
                                {
                                    "label": "Parcel panel",
                                    "components": ["status badge"],
                                    "operations": ["read"],
                                    "discover_conditions": True,
                                    "opportunities": [
                                        {
                                            "component": "status badge",
                                            "operation": "read",
                                        }
                                    ],
                                }
                            ],
                        },
                        "initial_observations": {
                            "observations": [
                                {
                                    "subject": "The delivered parcel badge shows pending.",
                                    "target": "Parcel panel",
                                    "component": "status badge",
                                    "operation": "read",
                                    "condition": "delivered",
                                    "evidence": ["fixture-parcel-status"],
                                }
                            ]
                        },
                    }
                },
            )
            session_id = start["session_id"]
            shortlist = await _call(
                client,
                "explore_next",
                {
                    "request": {
                        "session_id": session_id,
                        "register_candidates": False,
                    }
                },
            )
            observation_id = shortlist["observation_references"][0]["id"]
            assert "response_profile" not in shortlist
            assert "authorization_digest" not in shortlist
            assert all(item["procedure"] for item in shortlist["candidates"])
            assert all(
                "variation_count" not in item for item in shortlist["candidates"]
            )
            discovery_request = {
                "request": {
                    "session_id": session_id,
                    "expected_revision": start["revision"],
                    "request_id": "parcel-spontaneous-001",
                    "register_candidates": False,
                    "discovery": {
                        "target": "Parcel panel",
                        "component": "status badge",
                        "operation": "read",
                        "condition": "delivered",
                        "observation_ids": [observation_id],
                        "observed_inconsistency": "Delivered parcels remain labeled pending.",
                        "expected_behavior": "A delivered parcel shows delivered.",
                        "expected_source": "fixture requirement: delivered state label",
                        "actual_behavior": "The displayed badge remains pending after delivery.",
                        "evidence": ["fixture-parcel-status"],
                        "confidence": "medium",
                        "uncertainty": "The status may update after a delayed refresh.",
                        "reproduction": "Open the synthetic parcel panel after marking a parcel delivered and refresh once.",
                    },
                }
            }
            missing_evidence = json.loads(json.dumps(discovery_request))
            missing_evidence["request"]["request_id"] = "parcel-missing-evidence"
            missing_evidence["request"]["discovery"]["evidence"] = [
                "unlinked-fixture-artifact"
            ]
            assert "fixture-parcel-status" in await _rejected(
                client, "explore_next", missing_evidence
            )
            for suffix, field, value, diagnostic in (
                (
                    "target",
                    "target",
                    "Other panel",
                    "authorization_target_not_authorized",
                ),
                (
                    "component",
                    "component",
                    "private notes",
                    "authorization_component_not_authorized",
                ),
                (
                    "operation",
                    "operation",
                    "delete",
                    "authorization_operation_not_authorized",
                ),
                (
                    "condition",
                    "condition",
                    "cancelled",
                    "authorization_explicit_exclusion",
                ),
            ):
                unauthorized = json.loads(json.dumps(discovery_request))
                unauthorized["request"]["request_id"] = f"parcel-unauthorized-{suffix}"
                unauthorized["request"]["discovery"][field] = value
                assert diagnostic in await _rejected(
                    client, "explore_next", unauthorized
                )
            conflict = json.loads(json.dumps(discovery_request))
            conflict["request"]["request_id"] = "parcel-revision-conflict"
            conflict["request"]["expected_revision"] += 1
            assert "revision_conflict" in await _rejected(
                client, "explore_next", conflict
            )
            registered = await _call(client, "explore_next", discovery_request)
            investigation_id = registered["discovery_investigation_id"]
            assert investigation_id
            assert registered["revision"] == start["revision"] + 2

            # Lost response recovery must return the same stable persisted ID.
            await _close(transport, client)
            transport, client = await _connect(tmp_path)
            replay = await _call(
                client, "explore_next", discovery_request, recovery=True
            )
            assert replay["discovery_investigation_id"] == investigation_id
            assert replay["revision"] == registered["revision"]

            # A second defect on the same component and operation keeps its identity.
            second_discovery = json.loads(json.dumps(discovery_request))
            second_discovery["request"]["expected_revision"] = registered["revision"]
            second_discovery["request"]["request_id"] = "parcel-spontaneous-002"
            second_discovery["request"]["discovery"].update(
                {
                    "observed_inconsistency": "Delivered parcels lose their tracking reference after refresh.",
                    "expected_source": "inferred: same parcel reference remains linked before and after refresh",
                    "actual_behavior": "The tracking reference disappears after refresh.",
                    "uncertainty": "The reference may be hidden by a collapsed panel.",
                    "reproduction": "Open the parcel details, note the reference, refresh, and inspect the same panel.",
                }
            )
            second_registered = await _call(client, "explore_next", second_discovery)
            second_investigation_id = second_registered["discovery_investigation_id"]
            assert second_investigation_id != investigation_id
            with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
                discovery_doc = json.loads(
                    db.execute(
                        "SELECT document FROM investigations WHERE id = ?",
                        (second_investigation_id,),
                    ).fetchone()[0]
                )
                findings_before_outcome = db.execute(
                    "SELECT count(*) FROM findings WHERE session_id = ?",
                    (session_id,),
                ).fetchone()[0]
            assert discovery_doc["spec"]["source"]["kind"] == "manual"
            assert discovery_doc["spec"]["spontaneous_discovery"][
                "expected_source"
            ].startswith("inferred:")
            assert discovery_doc["status"] == "in_progress"
            assert discovery_doc["outcome"] == "not_evaluated"
            assert findings_before_outcome == 0

            # Agent assertion alone did not create a finding.
            assert replay["discovery_investigation_id"] is not None
            findings = await _call(
                client,
                "record_outcomes",
                {
                    "request": {
                        "session_id": session_id,
                        "expected_revision": second_registered["revision"],
                        "request_id": "parcel-spontaneous-outcome",
                        "outcomes": [
                            {
                                "investigation_id": investigation_id,
                                "outcome": "confirmed_defect",
                                "observations": [
                                    "Reproduction after refresh still showed pending for a delivered parcel."
                                ],
                                "evidence": [
                                    {
                                        "reference": "fixture-parcel-status",
                                        "observation": "Captured synthetic status badge after refresh.",
                                    }
                                ],
                                "confidence": "high",
                                "finding": {
                                    "title": "Delivered parcel shows pending status",
                                    "classification": "confirmed_defect",
                                    "expected_behavior": "A delivered parcel shows delivered.",
                                    "oracle_source": "fixture requirement: delivered state label",
                                    "actual_behavior": "The displayed badge remains pending after delivery.",
                                    "evidence": [
                                        {
                                            "reference": "fixture-parcel-status",
                                            "observation": "Captured synthetic status badge after refresh.",
                                        }
                                    ],
                                    "reproducibility": "Reproduced after one refresh.",
                                    "steps": [
                                        "Mark parcel delivered",
                                        "Refresh the panel",
                                    ],
                                    "confidence": "high",
                                    "confidence_rationale": "The same mismatch persisted after a second observation.",
                                },
                            },
                            {
                                "investigation_id": second_investigation_id,
                                "outcome": "inconclusive",
                                "observations": [
                                    "The reference disappeared once after refresh, but the panel state was not fully inspected."
                                ],
                                "evidence": [
                                    {
                                        "reference": "fixture-parcel-status",
                                        "observation": "Synthetic parcel detail captured after refresh.",
                                    }
                                ],
                                "confidence": "low",
                            },
                        ],
                    }
                },
            )
            assert len(findings["finding_ids"]) == 1
            finished = await _call(
                client,
                "finish_exploration",
                {
                    "request": {
                        "session_id": session_id,
                        "expected_revision": findings["revision"],
                        "request_id": "parcel-spontaneous-finish",
                        "complete": True,
                    }
                },
            )
            assert finished["report"]["checkpoint"]["findings"]
            assert (
                finished["report"]["checkpoint"]["findings"][0]["id"]
                == findings["finding_ids"][0]
            )
            schemas = {tool.name: tool for tool in (await client.list_tools()).tools}
            workflow_schema_bytes = sum(
                len(
                    json.dumps(
                        schemas[name].inputSchema,
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ).encode("utf-8")
                )
                for name in (
                    "start_exploration",
                    "explore_next",
                    "record_outcomes",
                    "finish_exploration",
                )
            )
            print(
                "IMP-037 synthetic journey metrics:",
                json.dumps(
                    {
                        **WORKFLOW_METRICS,
                        "accepted_requests": WORKFLOW_METRICS["calls"]
                        - WORKFLOW_METRICS["rejected"],
                        "low_level_fallback_calls": 0,
                        "explore_next_schema_bytes": len(
                            json.dumps(
                                schemas["explore_next"].inputSchema,
                                ensure_ascii=False,
                                separators=(",", ":"),
                            ).encode("utf-8")
                        ),
                        "four_tool_schema_bytes": workflow_schema_bytes,
                    },
                    sort_keys=True,
                ),
            )
        finally:
            await _close(transport, client)

    asyncio.run(exercise())


def test_partial_spontaneous_registration_reports_committed_state_and_recovers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class ToolRegistry:
        def __init__(self) -> None:
            self.tools = {}

        def tool(self, **_kwargs):
            def register(function):
                self.tools[function.__name__] = function
                return function

            return register

    service = SessionService(tmp_path / "partial-discovery.sqlite3", "0" * 64)
    app = ToolRegistry()
    register_exploration_tools(app, lambda: service, None)
    started = app.tools["start_exploration"](
        StartExploration.model_validate(
            {
                "objective": "Inspect a fictional greenhouse sensor.",
                "request_id": "partial-discovery-start",
                "scope": {
                    "environment": "fictional greenhouse fixture",
                    "statement": "Read the synthetic moisture sensor.",
                    "targets": [
                        {
                            "label": "Moisture panel",
                            "components": ["sensor display"],
                            "operations": ["read"],
                        }
                    ],
                },
                "initial_observations": {
                    "observations": [
                        {
                            "subject": "The synthetic sensor reads 63 percent.",
                            "target": "Moisture panel",
                            "component": "sensor display",
                            "operation": "read",
                            "evidence": ["fixture-moisture"],
                        }
                    ]
                },
            }
        )
    )
    observation_id = service.observation_snapshot(started.session_id).observations[0].id
    request = ExploreNext.model_validate(
        {
            "session_id": started.session_id,
            "expected_revision": started.revision,
            "request_id": "partial-discovery-request",
            "register_candidates": False,
            "discovery": {
                "target": "Moisture panel",
                "component": "sensor display",
                "operation": "read",
                "observation_ids": [observation_id],
                "observed_inconsistency": "A saved 63 percent reading is below the panel's low-moisture warning.",
                "expected_behavior": "The low-moisture warning appears below 70 percent.",
                "expected_source": "fictional fixture requirement: warning threshold",
                "actual_behavior": "No low-moisture warning appeared at 63 percent.",
                "evidence": ["fixture-moisture"],
                "confidence": "medium",
                "uncertainty": "The warning may appear after a later refresh.",
                "reproduction": "Read the sensor at 63 percent, then refresh the panel once.",
            },
        }
    )
    original_manage = service.manage_investigation

    def fail_start(session_id, change):
        if getattr(change, "action", None) == "progress":
            raise SessionError("budget_exhausted", "injected start failure")
        return original_manage(session_id, change)

    monkeypatch.setattr(service, "manage_investigation", fail_start)
    with pytest.raises(ToolError, match="partial_discovery") as caught:
        app.tools["explore_next"](request)
    assert "is committed with status planned" in str(caught.value)
    saved = service.snapshot(started.session_id)
    assert len(saved.investigations) == 1
    assert saved.investigations[0].status == "planned"
    registration_revision = saved.session.revision

    monkeypatch.setattr(service, "manage_investigation", original_manage)
    recovered = app.tools["explore_next"](request)
    assert recovered.discovery_investigation_id == saved.investigations[0].id
    resumed = service.snapshot(started.session_id)
    assert len(resumed.investigations) == 1
    assert resumed.investigations[0].status == "in_progress"
    assert resumed.session.revision == registration_revision + 1


def test_explore_next_partial_commit_reports_revision_and_recovers_without_duplicate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class ToolRegistry:
        def __init__(self) -> None:
            self.tools = {}

        def tool(self, **_kwargs):
            def register(function):
                self.tools[function.__name__] = function
                return function

            return register

    service = SessionService(tmp_path / "partial-recovery.sqlite3", "0" * 64)
    app = ToolRegistry()
    register_exploration_tools(app, lambda: service, None)
    started = app.tools["start_exploration"](
        StartExploration.model_validate(
            {
                "objective": "Observe a fictional greenhouse panel.",
                "request_id": "partial-recovery-start",
                "scope": {
                    "environment": "fictional greenhouse fixture",
                    "statement": "Read the synthetic moisture sensor.",
                    "targets": [
                        {
                            "label": "Moisture panel",
                            "components": ["sensor display"],
                            "operations": ["read"],
                        }
                    ],
                },
            }
        )
    )
    request = ExploreNext.model_validate(
        {
            "session_id": started.session_id,
            "expected_revision": started.revision,
            "request_id": "partial-recovery-observation",
            "register_candidates": False,
            "observations": {
                "observations": [
                    {
                        "key": "sensor",
                        "kind": "attribute",
                        "subject": "The synthetic sensor displays a moisture value.",
                        "target": "Moisture panel",
                        "component": "sensor display",
                        "operation": "read",
                        "evidence": ["fixture-sensor"],
                    }
                ]
            },
        }
    )
    generate = recommendation.generate_session_hypotheses

    def fail_after_commit(*_args, **_kwargs):
        raise RuntimeError("injected planning failure")

    # The single recommendation path (bugatlas.recommendation) is the seam.
    monkeypatch.setattr(
        recommendation, "generate_session_hypotheses", fail_after_commit
    )
    with pytest.raises(ToolError, match="partial_exploration") as caught:
        app.tools["explore_next"](request)

    committed_revision = started.revision + 1
    assert f"revision {committed_revision}" in str(caught.value)
    assert f"expected_revision={committed_revision}" in str(caught.value)
    assert "Do not resubmit the batch" in str(caught.value)
    assert service.show(started.session_id).revision == committed_revision
    assert len(service.observation_snapshot(started.session_id).observations) == 1

    monkeypatch.setattr(
        recommendation,
        "generate_session_hypotheses",
        generate,
    )
    recovered = app.tools["explore_next"](
        ExploreNext.model_validate(
            {
                "session_id": started.session_id,
                "expected_revision": committed_revision,
                "register_candidates": False,
            }
        )
    )
    assert recovered.revision == committed_revision
    assert len(service.observation_snapshot(started.session_id).observations) == 1


def test_candidate_registration_limit_failure_reports_committed_candidate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bugatlas.hypothesis_planner import HypothesisPlan, InvestigationCandidate
    from bugatlas.input_variation import VariationPlan

    class ToolRegistry:
        def __init__(self) -> None:
            self.tools = {}

        def tool(self, **_kwargs):
            def register(function):
                self.tools[function.__name__] = function
                return function

            return register

    database = tmp_path / "partial-candidate-registration.sqlite3"
    service = SessionService(database, "0" * 64)
    app = ToolRegistry()
    register_exploration_tools(app, lambda: service, None)
    started = app.tools["start_exploration"](
        StartExploration.model_validate(
            {
                "objective": "Inspect a fictional greenhouse sensor.",
                "request_id": "partial-candidate-start",
                "scope": {
                    "environment": "fictional greenhouse fixture",
                    "statement": "Read the synthetic moisture sensor.",
                    "targets": [
                        {
                            "label": "Moisture panel",
                            "components": ["sensor display"],
                            "operations": ["read"],
                            "opportunities": [
                                {"component": "sensor display", "operation": "read"}
                            ],
                        }
                    ],
                },
                "initial_observations": {
                    "observations": [
                        {
                            "subject": "The synthetic sensor displays a moisture value.",
                            "target": "Moisture panel",
                            "component": "sensor display",
                            "operation": "read",
                            "evidence": ["fixture-sensor"],
                        }
                    ]
                },
            }
        )
    )

    # Synthetic boundary fixture: registration at revision 498 commits as 499,
    # where SessionService correctly rejects the follow-up progress mutation.
    with sqlite3.connect(database) as db:
        row = db.execute(
            "SELECT document FROM sessions WHERE id = ?", (started.session_id,)
        ).fetchone()
        assert row is not None
        document = json.loads(row[0])
        document["revision"] = 498
        db.execute(
            "UPDATE sessions SET revision = 498, document = ? WHERE id = ?",
            (json.dumps(document), started.session_id),
        )

    observation_id = service.observation_snapshot(started.session_id).observations[0].id
    candidate_id = "HYP-" + "a" * 24
    candidate = InvestigationCandidate(
        id=candidate_id,
        source="relationship",
        state="ready",
        objective="Read the saved synthetic moisture value.",
        observation_ids=(observation_id,),
        failure_mechanism="A saved reading may differ from the displayed reading.",
        applicability_rationale="The current authorized opportunity has supporting evidence.",
        procedure=("Read the synthetic moisture value.",),
        variations=VariationPlan(
            cases=(), omitted=(), assumptions=(), pairwise_bounded=True
        ),
        expected_relationship="The displayed value matches the saved reading.",
        oracle="The saved synthetic reading is displayed.",
        oracle_provenance="exploratory",
        oracle_uncertainty="The fixture reading may change.",
        effort="low",
        expected_evidence=("fixture-sensor",),
        authorization_constraints=("Use only the authorized moisture panel.",),
        score=90,
        ranking_signals=("Grounded in a saved observation.",),
    )

    def synthetic_plan(*_args, **_kwargs):
        return HypothesisPlan(
            candidates=(candidate,),
            session_revision=498,
            ready=(candidate_id,),
            conditional=(),
            context_discovery=(),
            inapplicable=(),
            omitted=(),
            context_suggestions=(),
            catalog_result=None,
            invariant_count=0,
            relationship_count=0,
            duplicate_count=0,
            truncated=False,
        )

    monkeypatch.setattr(recommendation, "generate_session_hypotheses", synthetic_plan)
    monkeypatch.setattr(recommendation, "adapt_plan", lambda plan, *_a, **_k: plan)

    with pytest.raises(ToolError, match="partial_planning") as caught:
        app.tools["explore_next"](
            ExploreNext.model_validate(
                {
                    "session_id": started.session_id,
                    "expected_revision": 498,
                    "register_candidates": True,
                }
            )
        )

    diagnostic = json.loads(str(caught.value))
    assert diagnostic["code"] == "partial_planning"
    assert diagnostic["state_changed"] is True
    assert diagnostic["retryable"] is False
    assert diagnostic["committed_revision"] == 499
    assert diagnostic["current_revision"] == 499
    assert diagnostic["candidate_id"] == candidate_id
    assert diagnostic["lifecycle"] == "planned"
    assert "do not register it again" in diagnostic["details"][0]["suggestion"]
    saved = service.snapshot(started.session_id)
    assert saved.session.revision == 499
    assert len(saved.investigations) == 1
    assert saved.investigations[0].status == "planned"
