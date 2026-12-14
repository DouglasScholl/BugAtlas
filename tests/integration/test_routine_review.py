"""Regressions for the independent R3 review: in-process routine profile."""

import asyncio
import json
import sqlite3
from pathlib import Path

from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.mcp_server import ServerConfig, create_server
from bugatlas.sessions.offers import OfferStore

REPO = Path(__file__).resolve().parents[2]
STATEMENT = (
    "Pode testar a área de Faturas na homologação fictícia: listar, filtrar e editar "
    "rascunhos. Não exclua faturas."
)
SCOPE = {
    "statement": STATEMENT,
    "environment": "Fixture",
    "targets": [
        {
            "label": "Faturas",
            "allow": [
                {"component": "data_table", "operations": ["read", "filter"]},
                {"component": "form", "operations": ["update"]},
            ],
        }
    ],
    "restrictions": [{"text": "Não exclua faturas", "excluded_operations": ["delete"]}],
}
OBSERVATIONS = [
    {
        "text": "Filtro por status Rascunho na lista",
        "component": "data_table",
        "operation": "filter",
        "key": "filtro",
        "evidence": ["lista.png"],
    },
    {
        "text": "Total da linha recalculado no editor",
        "component": "form",
        "operation": "update",
        "key": "editor",
        "evidence": ["editor.png"],
    },
]


def revision(store: Path, session_id: str) -> int:
    with sqlite3.connect(store) as db:
        return db.execute(
            "SELECT revision FROM sessions WHERE id = ?", (session_id,)
        ).fetchone()[0]


async def call(session, tool: str, arguments: dict, error: bool = False) -> dict:
    result = await session.call_tool(tool, arguments)
    assert result.isError == error, result.content
    return json.loads(result.content[0].text)


def test_review_regressions(tmp_path: Path, monkeypatch) -> None:
    store = tmp_path / "sessions.sqlite3"

    async def exercise() -> None:
        server = create_server(
            ServerConfig(
                root=REPO / "knowledge",
                index=tmp_path / "mcp.db",
                session_store=store,
                tool_profile="routine",
            )
        )
        async with create_connected_server_and_client_session(server) as session:
            started = await call(
                session, "start_exploration", {"objective": "Faturas", "scope": SCOPE}
            )
            sid = started["session_id"]

            # I4: a failure after the observation write commits reports
            # state_changed and recovers by replaying the identical request.
            original = OfferStore.offer

            def broken(self, *args, **kwargs):
                raise sqlite3.OperationalError("database is locked")

            monkeypatch.setattr(OfferStore, "offer", broken)
            request = {"session_id": sid, "observations": OBSERVATIONS}
            partial = await call(session, "explore_next", request, error=True)
            assert (partial["error"], partial["state_changed"]) == (
                "partial_response",
                True,
            )
            assert partial["retryable"] is True
            committed = revision(store, sid)
            monkeypatch.setattr(OfferStore, "offer", original)
            replay = await call(session, "explore_next", request)
            assert replay["replayed"] is True
            assert revision(store, sid) == committed
            ids = replay["saved"]["ids"]

            # I3: a discovery declared on the table cannot cite the editor.
            wrong_surface = await call(
                session,
                "record_outcomes",
                {
                    "session_id": sid,
                    "outcomes": [
                        {
                            "discovery": {
                                "component": "data_table",
                                "operation": "filter",
                                "title": "Contador difere",
                                "expected": "Contador coerente",
                                "expected_source": "Rótulo",
                                "observation_ids": [ids["editor"]],
                            },
                            "outcome": "inconclusive",
                            "summary": "Uma vez",
                            "variations": ["Rascunho"],
                        }
                    ],
                },
                error=True,
            )
            assert wrong_surface["error"] == "invalid_discovery_evidence"
            assert wrong_surface["state_changed"] is False
            assert revision(store, sid) == committed

            # M1: a passing retry of the same candidate leaves the suspicion open.
            shortlist = await call(session, "explore_next", {"session_id": sid})
            candidate = shortlist["candidates"][0]["id"]
            suspected = {
                "candidate": candidate,
                "outcome": "suspected_defect",
                "summary": "Resultado inesperado uma vez",
                "confidence": "low",
                "finding": {
                    "title": "Resultado inesperado",
                    "steps": ["Repita o procedimento"],
                    "confidence_rationale": "Uma ocorrência",
                },
            }
            await call(
                session,
                "record_outcomes",
                {"session_id": sid, "outcomes": [suspected]},
            )
            retried = await call(
                session,
                "record_outcomes",
                {
                    "session_id": sid,
                    "outcomes": [
                        {
                            "candidate": candidate,
                            "outcome": "passed",
                            "summary": "Não reproduziu",
                        }
                    ],
                },
            )
            assert retried["recorded"][0]["attempt"] == 2
            finished = await call(session, "finish_exploration", {"session_id": sid})
            assert len(finished["gaps"]["suspected_unverified"]) == 1
            assert len(finished["findings"]) == 1

    asyncio.run(exercise())


def test_finish_failure_after_commit_reports_partial_response(
    tmp_path: Path, monkeypatch
) -> None:
    from bugatlas import routine_workflow

    store = tmp_path / "sessions.sqlite3"

    async def exercise() -> None:
        server = create_server(
            ServerConfig(
                root=REPO / "knowledge",
                index=tmp_path / "mcp.db",
                session_store=store,
                tool_profile="routine",
            )
        )
        async with create_connected_server_and_client_session(server) as session:
            started = await call(
                session, "start_exploration", {"objective": "Faturas", "scope": SCOPE}
            )
            sid = started["session_id"]
            original = routine_workflow.finish_report

            def broken(*args, **kwargs):
                raise sqlite3.OperationalError("database is locked")

            monkeypatch.setattr(routine_workflow, "finish_report", broken)
            partial = await call(
                session, "finish_exploration", {"session_id": sid}, error=True
            )
            assert (partial["error"], partial["state_changed"]) == (
                "partial_response",
                True,
            )
            committed = revision(store, sid)
            monkeypatch.setattr(routine_workflow, "finish_report", original)
            replay = await call(session, "finish_exploration", {"session_id": sid})
            assert "gaps" in replay
            assert revision(store, sid) == committed

    asyncio.run(exercise())


def test_capacity_at_last_slot_across_profiles(tmp_path: Path) -> None:
    from bugatlas.sessions.models import InvestigationSpec, RegisterInvestigation
    from bugatlas.sessions.service import SessionService

    store = tmp_path / "sessions.db"

    async def exercise() -> None:
        config = ServerConfig(
            root=REPO / "knowledge",
            index=tmp_path / "index.db",
            session_store=store,
            tool_profile="routine",
        )
        async with create_connected_server_and_client_session(
            create_server(config)
        ) as client:
            started = await call(
                client, "start_exploration", {"objective": "Faturas", "scope": SCOPE}
            )
            sid = started["session_id"]
            args = {"session_id": sid}
            explored = await call(
                client, "explore_next", {**args, "observations": OBSERVATIONS}
            )
            service = SessionService(store, "a" * 64)
            opportunity = service.coverage(sid).opportunities[0].id
            current = explored["revision"]
            for i in range(99):
                receipt = service.manage_investigation(
                    sid,
                    RegisterInvestigation(
                        action="register",
                        expected_revision=current,
                        request_id=f"register-{i}",
                        investigation=InvestigationSpec(
                            opportunity_id=opportunity, hypothesis=f"Invoice check {i}"
                        ),
                    ),
                )
                current = receipt.revision
            before = service.snapshot(sid)
            # Exercise legacy automatic registration at the same boundary.
            copy = tmp_path / "legacy.db"
            with sqlite3.connect(store) as source, sqlite3.connect(copy) as target:
                source.backup(target)
            legacy_copy = create_server(
                ServerConfig(
                    root=REPO / "knowledge",
                    index=tmp_path / "index.db",
                    session_store=copy,
                )
            )
            async with create_connected_server_and_client_session(legacy_copy) as other:
                registered = await call(other, "explore_next", {"request": args})
                assert len(registered["candidates"]) == 1
                assert (
                    len(SessionService(copy, "a" * 64).snapshot(sid).investigations)
                    == 100
                )
            offers = (await call(client, "explore_next", args))["candidates"]
            outcomes = [
                {
                    "candidate": offers[0]["id"],
                    "outcome": "suspected_defect",
                    "summary": "Unexpected value",
                    "confidence": "low",
                },
                {
                    "discovery": {
                        "component": "form",
                        "operation": "update",
                        "title": "Wrong total",
                        "expected": "Consistent total",
                        "expected_source": "Lab label",
                        "observation_ids": [explored["saved"]["ids"]["editor"]],
                    },
                    "outcome": "inconclusive",
                    "summary": "Changed once",
                    "variations": ["Draft"],
                },
            ]
            failure = await call(
                client, "record_outcomes", {**args, "outcomes": outcomes}, error=True
            )
            assert failure["error"] == "budget_exhausted"
            assert service.snapshot(sid) == before
            result = await call(
                client, "record_outcomes", {**args, "outcomes": outcomes[:1]}
            )
            assert len(service.snapshot(sid).investigations) == 100
            full = await call(client, "explore_next", args)
            assert not full["candidates"] and full["stop"]
            assert not result["recorded"][0].get("follow_up")
            legacy = create_server(
                ServerConfig(
                    root=REPO / "knowledge",
                    index=tmp_path / "index.db",
                    session_store=store,
                )
            )
            async with create_connected_server_and_client_session(legacy) as other:
                for register in (True, False):
                    response = await call(
                        other,
                        "explore_next",
                        {"request": {**args, "register_candidates": register}},
                    )
                    assert not response["candidates"]
                for tool, field in (
                    ("get_session_checkpoint", "recommendations"),
                    ("suggest_next_investigation", "result"),
                ):
                    response = await other.call_tool(tool, args)
                    assert not response.isError, response.content
                    assert all(
                        item["kind"]
                        not in {
                            "hypothesis",
                            "investigate",
                            "underexplored",
                            "reproduce",
                        }
                        for item in response.structuredContent[field]
                    )

    asyncio.run(exercise())
