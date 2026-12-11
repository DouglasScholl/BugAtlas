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
