"""One recommendation path: routine explore_next and checkpoints agree (R4)."""

import asyncio
from pathlib import Path

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas import recommendation
from bugatlas.heuristic_engine import HeuristicEngine
from bugatlas.mcp_server import ServerConfig, create_server
from bugatlas.retrieval import Retrieval
from bugatlas.retrieval_index import fingerprint
from bugatlas.sessions.service import SessionService
from tests.integration.test_routine_review import OBSERVATIONS, REPO, SCOPE, call

RELATED = [
    *OBSERVATIONS,
    {
        "text": "Total exibido na lista igual ao do editor",
        "component": "data_table",
        "operation": "read",
        "key": "lista",
        "evidence": ["total.png"],
    },
]
RELATIONS = [
    {"kind": "shared_data", "between": ["editor", "lista"], "source": "observed"}
]


@pytest.mark.parametrize("model", ["v1", "v2"])
def test_checkpoint_and_routine_shortlist_share_one_order(
    tmp_path: Path, monkeypatch, model: str
) -> None:
    monkeypatch.setenv(recommendation.RANKING_ENV, model)
    config = ServerConfig(
        root=REPO / "knowledge",
        index=tmp_path / "mcp.db",
        session_store=tmp_path / "sessions.sqlite3",
        tool_profile="routine",
    )

    async def exercise() -> tuple[list[str], str]:
        async with create_connected_server_and_client_session(
            create_server(config)
        ) as session:
            started = await call(
                session, "start_exploration", {"objective": "Faturas", "scope": SCOPE}
            )
            sid = started["session_id"]
            await call(
                session,
                "explore_next",
                {"session_id": sid, "observations": RELATED, "relations": RELATIONS},
            )
            shown = await call(session, "explore_next", {"session_id": sid, "limit": 5})
            return [item["id"] for item in shown["candidates"]], sid

    routine_ids, session_id = asyncio.run(exercise())
    retrieval = Retrieval(config.root, config.index)
    service = SessionService(
        config.session_store,
        fingerprint(retrieval.catalog),
        retrieval=retrieval,
        planner=HeuristicEngine(config.root, retrieval),
    )
    checkpoint_ids = [
        item.hypothesis_id
        for item in service.recommendations(session_id, 20)
        if item.hypothesis_id
    ]
    assert routine_ids
    if model == "v2":
        assert checkpoint_ids[: len(routine_ids)] == routine_ids
        kinds = {item.kind for item in service.recommendations(session_id, 20)}
        assert "hypothesis" not in kinds


def _session_with_observations(tmp_path: Path) -> tuple[ServerConfig, str]:
    config = ServerConfig(
        root=REPO / "knowledge",
        index=tmp_path / "mcp.db",
        session_store=tmp_path / "sessions.sqlite3",
        tool_profile="routine",
    )

    async def exercise() -> str:
        async with create_connected_server_and_client_session(
            create_server(config)
        ) as session:
            started = await call(
                session, "start_exploration", {"objective": "Faturas", "scope": SCOPE}
            )
            sid = started["session_id"]
            await call(
                session,
                "explore_next",
                {"session_id": sid, "observations": RELATED, "relations": RELATIONS},
            )
            return str(sid)

    return config, asyncio.run(exercise())


def _service(config: ServerConfig) -> SessionService:
    retrieval = Retrieval(config.root, config.index)
    return SessionService(
        config.session_store,
        fingerprint(retrieval.catalog),
        retrieval=retrieval,
        planner=HeuristicEngine(config.root, retrieval),
    )


def test_checkpoint_survives_an_unreadable_knowledge_index(tmp_path: Path) -> None:
    config, session_id = _session_with_observations(tmp_path)
    service = _service(config)
    assert service.checkpoint(session_id).recommendations
    config.index.write_bytes(b"not a database")
    recommendations = service.checkpoint(session_id).recommendations
    assert recommendations
    assert service.report(session_id)


def test_empty_authoritative_shortlist_suppresses_the_opportunity_fallback(
    tmp_path: Path, monkeypatch
) -> None:
    config, session_id = _session_with_observations(tmp_path)
    service = _service(config)
    monkeypatch.setattr(service, "_ranked", lambda *args: ())
    kinds = {item.kind for item in service.recommendations(session_id, 20)}
    assert not kinds & {"investigate", "underexplored", "hypothesis"}
