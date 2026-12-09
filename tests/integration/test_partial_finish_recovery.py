import asyncio
import json
from pathlib import Path

from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.exploration_workflow import register_exploration_tools
from bugatlas.mcp_server import BugAtlasMCP
from bugatlas.sessions.service import SessionService
from bugatlas.sessions.store import SessionError


def test_finish_report_failure_reports_already_committed_completion(
    tmp_path: Path, monkeypatch
) -> None:
    service = SessionService(tmp_path / "sessions.sqlite3", "a" * 64)
    app = BugAtlasMCP("diagnostic-recovery-test")
    register_exploration_tools(app, lambda: service, None)

    def fail_report(*args, **kwargs):
        raise SessionError("synthetic_report_failure", "FICTIONAL_PRIVATE_MARKER")

    monkeypatch.setattr(service, "report", fail_report)
    session_id: str | None = None

    async def exercise() -> None:
        nonlocal session_id
        async with create_connected_server_and_client_session(app) as client:
            started = await client.call_tool(
                "start_exploration",
                {
                    "request": {
                        "mode": "start",
                        "objective": "Inspect a fictional list panel.",
                        "request_id": "partial-finish-start",
                        "scope": {
                            "environment": "fictional list fixture",
                            "statement": "Read the synthetic list panel.",
                            "targets": [
                                {
                                    "label": "List panel",
                                    "components": ["row list"],
                                    "operations": ["read"],
                                }
                            ],
                        },
                    }
                },
            )
            assert not started.isError
            session_id = started.structuredContent["session_id"]
            expected_revision = started.structuredContent["revision"]

            failed_finish = await client.call_tool(
                "finish_exploration",
                {
                    "request": {
                        "session_id": session_id,
                        "expected_revision": expected_revision,
                        "request_id": "partial-finish-complete",
                        "complete": True,
                        "acknowledge_unresolved": True,
                    }
                },
            )
            assert failed_finish.isError
            diagnostic = json.loads(failed_finish.content[0].text)
            assert diagnostic["code"] == "partial_finish"
            assert diagnostic["state_changed"] is True
            assert diagnostic["committed_revision"] == expected_revision + 1
            assert diagnostic["current_revision"] == expected_revision + 1
            assert "original request_id" in diagnostic["details"][0]["suggestion"]
            assert "FICTIONAL_PRIVATE_MARKER" not in str(diagnostic)

    asyncio.run(exercise())
    assert session_id is not None
    assert service.show(session_id).status == "completed"
