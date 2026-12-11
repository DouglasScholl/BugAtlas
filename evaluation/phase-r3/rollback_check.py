"""R3.8 rollback check: a pre-R3 binary against a store written by the routine profile.

Usage: uv run python evaluation/phase-r3/rollback_check.py OLD_SOURCE_TREE OUTPUT.json

OLD_SOURCE_TREE is a checkout of the last pre-R3 commit (for example a git
worktree of 5e5a0f3). Fictional fixtures only. The script records exit codes
and error codes; it never rewrites schema metadata.
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import AsyncExitStack
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
BOOT = "import sys; from bugatlas.cli import main; sys.exit(main())"
SHORT = "Pode testar Faturas: listar e filtrar. Não exclua faturas."
TARGET = {
    "label": "Faturas",
    "allow": [{"component": "data_table", "operations": ["read", "filter"]}],
}
PAIRS = {
    "label": "Faturas",
    "allow": [
        {"component": "data_table", "operations": ["read", "filter"]},
        {"component": "form", "operations": ["update"]},
    ],
}
RESTRICTION = [{"text": "Não exclua faturas", "excluded_operations": ["delete"]}]


def params(source: Path, data: Path, profile: str | None) -> StdioServerParameters:
    args = [
        "-c",
        BOOT,
        "mcp",
        "serve",
        "--root",
        str(ROOT / "knowledge"),
        "--index",
        str(data / "knowledge.sqlite3"),
        "--session-store",
        str(data / "sessions.sqlite3"),
        "--telemetry-store",
        str(data / "telemetry.sqlite3"),
    ]
    if profile:
        args += ["--tool-profile", profile]
    return StdioServerParameters(
        command=sys.executable,
        cwd=str(source),
        env={"PYTHONPATH": str(source / "src")},
        args=args,
    )


async def client(stack: AsyncExitStack, source: Path, data: Path, profile: str | None):
    read, write = await stack.enter_async_context(
        stdio_client(params(source, data, profile))
    )
    session = await stack.enter_async_context(
        ClientSession(read, write, read_timeout_seconds=timedelta(seconds=120))
    )
    await session.initialize()
    return session


async def call(session, name, arguments):
    result = await session.call_tool(name, arguments)
    text = result.content[0].text if result.content else ""
    return (not result.isError), (
        result.structuredContent or json.loads(text) if text.startswith("{") else text
    )


async def write_routine_sessions(data: Path) -> dict[str, str]:
    sessions = {}
    async with AsyncExitStack() as stack:
        new = await client(stack, ROOT, data, "routine")
        for name, statement, target in (
            ("cartesian", SHORT, TARGET),
            ("exact_pairs", SHORT, PAIRS),
            ("long_statement", SHORT + " Contexto: " + "detalhe " * 70, TARGET),
        ):
            ok, body = await call(
                new,
                "start_exploration",
                {
                    "objective": f"Rollback {name}",
                    "scope": {
                        "statement": statement,
                        "environment": "Fixture",
                        "targets": [target],
                        "restrictions": RESTRICTION,
                    },
                },
            )
            assert ok, body
            sessions[name] = body["session_id"]
        sid = sessions["cartesian"]
        ok, explored = await call(
            new,
            "explore_next",
            {
                "session_id": sid,
                "observations": [
                    {
                        "text": "Filtro por status",
                        "component": "data_table",
                        "operation": "filter",
                        "evidence": ["filtro.png"],
                        "key": "f",
                    }
                ],
                "limit": 5,
            },
        )
        assert ok, explored
        candidate = explored["candidates"][0]["id"]
        ok, recorded = await call(
            new,
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    {
                        "candidate": candidate,
                        "outcome": "suspected_defect",
                        "summary": "Uma fatura de outro status apareceu",
                        "evidence": [{"ref": "filtro.png", "shows": "lista"}],
                        "confidence": "low",
                        "finding": {
                            "title": "Filtro inclui outro status",
                            "steps": ["Filtrar por Rascunho"],
                            "confidence_rationale": "Uma ocorrência",
                        },
                    },
                    {
                        "discovery": {
                            "component": "data_table",
                            "operation": "filter",
                            "title": "Contador difere",
                            "expected": "Contador igual às linhas",
                            "expected_source": "Rótulo",
                            "observation_ids": [explored["saved"]["ids"]["f"]],
                        },
                        "outcome": "inconclusive",
                        "summary": "Uma vez",
                        "variations": ["Rascunho"],
                    },
                ],
            },
        )
        assert ok, recorded
    return sessions


def old_cli(source: Path, store: Path, *args: str) -> dict[str, object]:
    process = subprocess.run(
        [sys.executable, "-c", BOOT, "sessions", "--store", str(store), *args],
        cwd=source,
        env={"PYTHONPATH": str(source / "src"), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    output = (process.stdout or process.stderr).strip()
    code = None
    try:
        code = json.loads(output).get("error") or json.loads(output).get("code")
    except (ValueError, AttributeError):
        code = output.splitlines()[-1][:160] if output else None
    return {
        "exit": process.returncode,
        "result": None if process.returncode == 0 else code,
    }


async def old_mcp(
    source: Path, data: Path, sessions: dict[str, str]
) -> dict[str, object]:
    results: dict[str, object] = {}
    async with AsyncExitStack() as stack:
        old = await client(stack, source, data, None)
        tools = {tool.name for tool in (await old.list_tools()).tools}
        results["old_tools"] = len(tools)
        for name, sid in sessions.items():
            ok, body = await call(old, "get_test_session", {"session_id": sid})
            results[f"get_test_session.{name}"] = "ok" if ok else str(body)[:200]
        sid = sessions["cartesian"]
        ok, summary = await call(old, "get_test_session", {"session_id": sid})
        ok, finished = await call(
            old,
            "finish_exploration",
            {
                "request": {
                    "session_id": sid,
                    "expected_revision": summary["revision"],
                    "request_id": "old-finish",
                    "complete": True,
                    "acknowledge_unresolved": True,
                    "rationale": "Rollback check completes a routine session with the old binary.",
                }
            },
        )
        results["finish_exploration.cartesian"] = (
            finished["status"] if ok else str(finished)[:300]
        )
    return results


async def main(source: Path, output: Path) -> None:
    data = Path(tempfile.mkdtemp(prefix="bugatlas-r3-rollback-"))
    sessions = await write_routine_sessions(data)
    store = data / "sessions.sqlite3"
    with sqlite3.connect(store) as db:
        user_version = db.execute("PRAGMA user_version").fetchone()[0]
    report: dict[str, object] = {
        "old_source": str(source.name),
        "session_store_user_version": user_version,
        "offer_cache_separate_file": (data / "offers.sqlite3").exists(),
        "cli": {},
    }
    for name, sid in sessions.items():
        for action in ("show", "checkpoint", "report"):
            report["cli"][f"{action}.{name}"] = old_cli(source, store, action, sid)
        report["cli"][f"export.{name}"] = old_cli(
            source, store, "export", sid, "--file", str(data / f"export-{name}.json")
        )
    report["mcp"] = await old_mcp(source, data, sessions)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1]).resolve(), Path(sys.argv[2])))
