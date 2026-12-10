Warning: truncated output (original token count: 26544)
Total output lines: 2603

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

from bugatlas import exploration_workflow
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
    tools = {tool.name: tool for tool in (await client.list_to…17544 tokens truncated…                                     "observation": "Captured synthetic status badge after refresh.",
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
    generate = exploration_workflow.generate_session_hypotheses

    def fail_after_commit(*_args, **_kwargs):
        raise RuntimeError("injected planning failure")

    monkeypatch.setattr(
        exploration_workflow, "generate_session_hypotheses", fail_after_commit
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
        exploration_workflow,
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

    monkeypatch.setattr(
        exploration_workflow, "generate_session_hypotheses", synthetic_plan
    )
    monkeypatch.setattr(
        exploration_workflow, "adapt_plan", lambda plan, *_a, **_k: plan
    )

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
