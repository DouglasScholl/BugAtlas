"""Pilot-shaped session recovery through separate official STDIO clients.

All recorded outcomes are explicit synthetic fixture markers. This test does not
launch a browser, claim application observations, or count browser interactions.
"""

import asyncio
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]


async def connect(store: Path, index: Path):
    executable = Path(sys.executable).parent / (
        "bugatlas.exe" if sys.platform == "win32" else "bugatlas"
    )
    parameters = StdioServerParameters(
        command=str(executable),
        cwd=str(ROOT),
        args=[
            "mcp",
            "serve",
            "--transport",
            "stdio",
            "--root",
            str(ROOT / "knowledge"),
            "--index",
            str(index),
            "--session-store",
            str(store),
        ],
    )
    transport = stdio_client(parameters)
    read, write = await transport.__aenter__()
    client = ClientSession(read, write)
    await client.__aenter__()
    await client.initialize()
    return transport, client


async def close(transport, client) -> None:
    await client.__aexit__(None, None, None)
    await transport.__aexit__(None, None, None)


async def call(client: ClientSession, name: str, arguments: dict) -> dict:
    tools = {item.name: item for item in (await client.list_tools()).tools}
    Draft202012Validator(tools[name].inputSchema).validate(arguments)
    result = await client.call_tool(name, arguments)
    assert not result.isError, result.content
    assert result.structuredContent is not None
    Draft202012Validator(tools[name].outputSchema).validate(result.structuredContent)
    return result.structuredContent


def test_pilot_session_lifecycle_survives_stdio_restart(tmp_path: Path) -> None:
    store, index = tmp_path / "sessions.sqlite3", tmp_path / "index.sqlite3"

    async def exercise() -> None:
        transport, client = await connect(store, index)
        try:
            session = await call(
                client,
                "create_test_session",
                {
                    "request_id": "pilot-create",
                    "session": {
                        "objective": "Exercise fictional storefront session tracking.",
                        "charter": "Use only the synthetic commerce fixture scope.",
                        "scope": {
                            "environment": "Fictional e-commerce fixture",
                            "narrative_resolution": "represented_by_structured_scope",
                            "targets": [
                                {
                                    "id": "storefront",
                                    "label": "Storefront fixture",
                                    "components": [
                                        "catalog",
                                        "filter",
                                        "cart",
                                        "checkout",
                                    ],
                                    "operations": ["read", "update", "submit"],
                                    "conditions": ["empty_cart", "discount_applied"],
                                }
                            ],
                            "seeds": [
                                {
                                    "target": "storefront",
                                    "component": "catalog",
                                    "operation": "read",
                                }
                            ],
                        },
                        "context": {
                            "summary": "A fictional storefront is available; details remain unknown.",
                            "facts": {"documented_rule": "unknown"},
                        },
                        "budget": {"investigations": 6, "interactions": 20},
                    },
                },
            )
            session_id = session["session_id"]
            activated = await call(
                client,
                "manage_session_status",
                {
                    "session_id": session_id,
                    "change": {
                        "expected_revision": 1,
                        "request_id": "pilot-activate",
                        "status": "active",
                        "rationale": "Begin the synthetic session record.",
                    },
                },
            )
            assert activated["revision"] == 2

            # Progressive update: preserve the unknown rule fact and add surfaces.
            context_result = await call(
                client,
                "update_session_context",
                {
                    "session_id": session_id,
                    "change": {
                        "expected_revision": 2,
                        "request_id": "pilot-context-1",
                        "context": {
                            "summary": "Categories and filters are now represented in the fixture context.",
                            "surfaces": [
                                {
                                    "target": "storefront",
                                    "component": "filter",
                                    "operation": "update",
                                },
                                {
                                    "target": "storefront",
                                    "component": "cart",
                                    "operation": "update",
                                    "condition": "empty_cart",
                                },
                                {
                                    "target": "storefront",
                                    "component": "checkout",
                                    "operation": "submit",
                                    "condition": "discount_applied",
                                },
                            ],
                        },
                    },
                },
            )
            assert context_result["revision"] == 3

            knowledge = await call(
                client,
                "search_bug_patterns",
                {"query": {"text": "e-commerce cart checkout discount", "limit": 3}},
            )
            assert "results" in knowledge
            coverage = await call(
                client, "get_exploration_coverage", {"session_id": session_id}
            )
            opportunities = coverage["opportunities"]
            assert len(opportunities) == 4

            investigation_ids = []
            revision = 3
            for i, opportunity in enumerate(opportunities[:3]):
                receipt = await call(
                    client,
                    "manage_investigation",
                    {
                        "session_id": session_id,
                        "change": {
                            "action": "register",
                            "expected_revision": revision,
                            "request_id": f"pilot-register-{i}",
                            "investigation": {
                                "opportunity_id": opportunity["id"],
                                "hypothesis": f"Synthetic regression marker {i} can be recorded.",
                            },
                        },
                    },
                )
                revision = receipt["revision"]
                investigation_ids.append(receipt["entity_id"])

            # Record successful and inconclusive fixture outcomes with no browser counts.
            for i, outcome in enumerate(("passed", "inconclusive")):
                iid = investigation_ids[i]
                started = await call(
                    client,
                    "manage_investigation",
                    {
                        "session_id": session_id,
                        "change": {
                            "action": "progress",
                            "expected_revision": revision,
                            "request_id": f"pilot-start-{i}",
                            "investigation_id": iid,
                            "status": "in_progress",
                            "rationale": "Start the recorded synthetic scenario.",
                        },
                    },
                )
                revision = started["revision"]
                finished = await call(
                    client,
                    "record_test_result",
                    {
                        "session_id": session_id,
                        "result": {
                            "expected_revision": revision,
                            "request_id": f"pilot-result-{i}",
                            "investigation_id": iid,
                            "outcome": outcome,
                            "observations": [
                                f"Synthetic regression fixture outcome marker: {outcome}; no browser was run."
                            ],
                            "interactions": 0,
                        },
                    },
                )
                revision = finished["revision"]

            blocked = await call(
                client,
                "manage_investigation",
                {
                    "session_id": session_id,
                    "change": {
                        "action": "progress",
                        "expected_revision": revision,
                        "request_id": "pilot-blocked",
                        "investigation_id": investigation_ids[2],
                        "status": "blocked",
                        "rationale": "Keep this synthetic opportunity visibly blocked.",
                    },
                },
            )
            revision = blocked["revision"]

            invalid_args = {
                "session_id": session_id,
                "change": {
                    "expected_revision": revision,
                    "request_id": "pilot-invalid-context",
                    "context": {
                        "surfaces": [{"target": "storefront", "component": "cart"}]
                    },
                },
            }
            error = await client.call_tool("update_session_context", invalid_args)
            assert error.isError
            diagnostic = json.loads(error.content[0].text)
            assert diagnostic["error"] == "invalid_arguments"
            assert diagnostic["tool"] == "update_session_context"
            assert diagnostic["state_changed"] is False
            assert diagnostic["retryable"] is True
            assert diagnostic["details"][0]["field"].endswith("surfaces.0.operation")
            assert (await call(client, "get_test_session", {"session_id": session_id}))[
                "revision"
            ] == revision

            corrected = await call(
                client,
                "update_session_context",
                {
                    "session_id": session_id,
                    "change": {
                        "expected_revision": revision,
                        "request_id": "pilot-context-corrected",
                        "context": {
                            "facts": {"documented_rule": "unknown"},
                            "questions": ["Which checkout rules are documented?"],
                        },
                    },
                },
            )
            revision = corrected["revision"]
            coverage = await call(
                client, "get_exploration_coverage", {"session_id": session_id}
            )
            checkpoint = await call(
                client, "get_session_checkpoint", {"session_id": session_id}
            )
            assert (
                coverage["session_revision"]
                == checkpoint["session"]["revision"]
                == revision
            )
            assert coverage["applicable_opportunities"]["denominator"] == 4
            assert coverage["counts"]["evaluated"] == 1
            assert coverage["counts"]["partially_evaluated"] == 1
            assert coverage["counts"]["blocked"] == 1
            assert checkpoint["budget"]["interactions"]["used"] == 0
            assert checkpoint["budget"]["interactions"]["remaining"] == 20
            assert len(checkpoint["completed"]) == 2
            assert len(checkpoint["active"]) == 1
            assert {item["outcome"] for item in checkpoint["completed"]} == {
                "passed",
                "inconclusive",
            }
            assert checkpoint["active"][0]["status"] == "blocked"
            assert checkpoint["gaps"]
        finally:
            await close(transport, client)

        # New server process and fresh official client recover the committed state.
        transport, client = await connect(store, index)
        try:
            recovered = await call(
                client,
                "get_session_checkpoint",
                {"session_id": session_id, "known_revision": revision - 1},
            )
            assert recovered["stale"] is True
            assert recovered["session"]["revision"] == revision
            assert recovered["authorization_manifest"]["schema_version"] == "1.0"
            assert len(recovered["authorization_manifest"]["digest"]) == 64
            assert (
                recovered["authorization_manifest"]["provenance"] == "request_recorded"
            )
            assert (
                recovered["current_context"]["context"]["facts"]["documented_rule"]
                == "unknown"
            )
            assert recovered["budget"]["interactions"]["used"] == 0
            completed = await call(
                client,
                "manage_session_status",
                {
                    "session_id": session_id,
                    "change": {
                        "expected_revision": revision,
                        "request_id": "pilot-complete",
                        "status": "completed",
                        "rationale": "Close the synthetic session with one opportunity still blocked.",
                    },
                },
            )
            report = await call(
                client,
                "generate_session_report",
                {"session_id": session_id, "detail": "handoff"},
            )
            final_state = await call(
                client, "get_test_session", {"session_id": session_id}
            )
            assert completed["revision"] == report["checkpoint"]["session"]["revision"]
            assert report["coverage"]["session_revision"] == completed["revision"]
            assert final_state["status"] == "completed"
            assert final_state["revision"] == completed["revision"]
            assert report["coverage"]["counts"]["blocked"] == 1
            assert len(report["checkpoint"]["active"]) == 1
            assert report["checkpoint"]["active"][0]["status"] == "blocked"
            assert {item["outcome"] for item in report["checkpoint"]["completed"]} == {
                "passed",
                "inconclusive",
            }
            assert report["checkpoint"]["completion_rationale"]
        finally:
            await close(transport, client)

    asyncio.run(exercise())


def test_maximum_authorized_discovery_targets_over_official_stdio(
    tmp_path: Path,
) -> None:
    store, index = tmp_path / "discovery-sessions.sqlite3", tmp_path / "index.sqlite3"

    async def exercise() -> None:
        transport, client = await connect(store, index)
        try:
            targets = [
                {
                    "id": f"target_{number:02d}",
                    "label": ("界é" * 50)
                    if number == 1
                    else f"Target {number} " + "x" * (100 - len(f"Target {number} ")),
                    "components": ["panel"],
                    "operations": ["read"],
                    "discover_components": True,
                }
                for number in range(1, 13)
            ]
            created = await call(
                client,
                "create_test_session",
                {
                    "request_id": "long-discovery-create",
                    "session": {
                        "objective": "Map authorized synthetic targets",
                        "charter": "Use only the listed fictional targets.",
                        "scope": {
                            "environment": "Synthetic fixture",
                            "narrative_resolution": "represented_by_structured_scope",
                            "targets": targets,
                            "seeds": [],
                        },
                        "context": {
                            "summary": "The fixture is available.",
                            "questions": ["Which panel states exist?"],
                        },
                    },
                },
            )
            session_id = created["session_id"]
            activated = await call(
                client,
                "manage_session_status",
                {
                    "session_id": session_id,
                    "change": {
                        "expected_revision": created["revision"],
                        "request_id": "long-discovery-activate",
                        "status": "active",
                        "rationale": "Start the synthetic fixture session.",
                    },
                },
            )
            revision = activated["revision"]

            checkpoint = await call(
                client,
                "get_session_checkpoint",
                {"session_id": session_id},
            )
            report = await call(
                client,
                "generate_session_report",
                {"session_id": session_id},
            )
            final_checkpoint = await call(
                client,
                "get_session_checkpoint",
                {"session_id": session_id},
            )

            recommendation = next(
                item
                for item in checkpoint["recommendations"]
                if item["kind"] == "discover"
            )
            assert len(recommendation["reason"]) <= 500
            assert recommendation["known_gaps"]
            assert [
                (
                    target["id"],
                    target["label"],
                    target["components"],
                    target["operations"],
                    target["discover_components"],
                )
                for target in recommendation["discovery_targets"]
            ] == [
                (
                    target["id"],
                    target["label"],
                    target["components"],
                    target["operations"],
                    target["discover_components"],
                )
                for target in targets
            ]
            assert (
                report["checkpoint"]["recommendations"] == checkpoint["recommendations"]
            )
            assert final_checkpoint["session"]["revision"] == revision
            assert final_checkpoint["session"]["status"] == "active"
            assert final_checkpoint["scope"] == checkpoint["scope"]
            assert (
                final_checkpoint["authorization_manifest"]
                == checkpoint["authorization_manifest"]
            )
        finally:
            await close(transport, client)

    asyncio.run(exercise())
