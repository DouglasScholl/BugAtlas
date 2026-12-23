"""A server and a client that speak different contracts are told so."""

import asyncio
import json
from importlib.metadata import version
from pathlib import Path
from typing import Any

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.installation.health import _client_checks
from bugatlas.mcp_server import ServerConfig, create_server
from bugatlas.skills import PROFILES

ROOT = Path(__file__).resolve().parents[2]
FLAT = {
    "objective": "Check",
    "environment": "Lab",
    "plan": [{"target": "P", "component": "form", "operations": ["update"]}],
}
SCOPED = {"objective": "Check", "scope": {"statement": "Read P", "environment": "Lab"}}
WRAPPED = {"request": {"objective": "Check", "charter": "Read P"}}
LATER = {"session_id": "SES-" + "0" * 32}


def call(tmp_path: Path, profile: str, *calls: tuple[str, dict[str, Any]]) -> Any:
    async def main() -> Any:
        app = create_server(
            ServerConfig(
                root=ROOT / "knowledge",
                index=tmp_path / "k.db",
                session_store=tmp_path / "s.db",
                offer_store=tmp_path / "o.db",
                telemetry_store=tmp_path / "t.db",
                tool_profile=profile,  # type: ignore[arg-type]
            )
        )
        async with create_connected_server_and_client_session(app) as client:
            shown = (await client.initialize()).serverInfo.version
            results = [await client.call_tool(name, args) for name, args in calls]
            return shown, [
                json.loads(item.content[0].text) if item.isError else {}  # type: ignore[union-attr]
                for item in results
            ]

    return asyncio.run(main())


@pytest.mark.parametrize(
    ("profile", "expected"),
    [
        ("legacy", ["routine-3", "routine", None, "routine or routine-3"]),
        ("routine", ["routine-3", None, "legacy", None]),
        ("full", ["routine-3", None, "legacy", None]),
        ("routine-3", [None, "routine", "legacy", None]),
    ],
)
def test_a_call_for_another_contract_names_both(tmp_path, profile, expected):
    shown, errors = call(
        tmp_path,
        profile,
        ("start_exploration", FLAT),
        ("start_exploration", SCOPED),
        ("start_exploration", WRAPPED),
        ("explore_next", LATER),
    )
    assert shown == version("bugatlas")
    for error, meant in zip(errors, expected, strict=True):
        detail = str(error.get("detail", ""))
        if meant is None:
            assert "looks like the" not in detail
        else:
            assert f"looks like the {meant} contract" in detail
            assert f"server runs {profile}, which takes: " in detail
            assert error["error"] == "invalid_arguments"
            assert error["state_changed"] is False


def test_an_ordinary_mistake_keeps_its_own_explanation(tmp_path):
    _, errors = call(
        tmp_path,
        "routine-3",
        ("start_exploration", {**FLAT, "nonsense": 1}),
        ("start_exploration", {"request": FLAT}),
    )
    assert all(error["details"] for error in errors)


def setup_client(root: Path, args: list[str] | None, skills: str | None) -> None:
    if args is not None:
        entry = {"command": "bugatlas", "args": ["mcp", "serve", *args]}
        (root / ".mcp.json").write_text(json.dumps({"mcpServers": {"bugatlas": entry}}))
    for name in PROFILES[skills] if skills else ():
        folder = root / ".claude" / "skills" / name
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text("x")


@pytest.mark.parametrize(
    ("args", "skills", "status", "words"),
    [
        (["--tool-profile", "routine-3"], "routine-3", "ok", "runs routine-3"),
        (["--tool-profile=full"], "legacy", "ok", "runs full"),
        ([], "legacy", "ok", "runs legacy"),
        ([], "routine-3", "error", "for routine or routine-3"),
        (["--tool-profile", "routine-3"], "legacy", "error", "are for legacy"),
        (["--tool-profile", "routine-4"], "legacy", "error", "unknown"),
        ([], None, "optional", "no BugAtlas Skills"),
        (None, "legacy", "optional", "no server"),
        (None, None, "optional", "package ok, client not configured"),
    ],
)
def test_doctor_compares_server_and_skills(
    tmp_path, monkeypatch, args, skills, status, words
):
    home, project = tmp_path / "home", tmp_path / "app"
    home.mkdir()
    project.mkdir()
    monkeypatch.setattr(Path, "home", lambda: home)
    monkeypatch.setenv("CODEX_HOME", str(home / ".codex"))
    monkeypatch.chdir(project)
    setup_client(project, args, skills)
    records: list[tuple[str, str, str]] = []
    _client_checks(lambda *item: records.append(item), None)
    [(name, found, detail)] = records
    assert name == ("client_setup" if not (args or skills or args == []) else name)
    assert found == status and words in detail


def test_doctor_reports_an_unreadable_file_without_its_content(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "home"))
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".mcp.json").write_text('{"token": "abc123", ')
    records: list[tuple[str, str, str]] = []
    _client_checks(lambda *item: records.append(item), None)
    [(name, status, detail)] = records
    assert (name, status) == ("client:claude-code", "error")
    assert "abc123" not in detail
