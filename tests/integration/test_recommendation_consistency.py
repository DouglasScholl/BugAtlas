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
