"""Checks a BugAtlas runtime before and after it becomes active.

Staged checks use temporary storage so a candidate never migrates or writes
the user's session database before activation.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from .system import run_json

PROBE = """
import asyncio, os, sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

REQUIRED = {"start_exploration", "explore_next", "record_outcomes", "finish_exploration"}

async def probe():
    params = StdioServerParameters(
        command=sys.argv[1], args=sys.argv[2:], env=dict(os.environ)
    )
    async with stdio_client(params) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            names = {tool.name for tool in (await session.list_tools()).tools}
            missing = REQUIRED - names
            if missing:
                sys.exit("missing MCP tools: " + ", ".join(sorted(missing)))
            print(len(names))

asyncio.run(asyncio.wait_for(probe(), 60))
"""


class VerificationError(RuntimeError):
    """A runtime did not pass its health checks."""


def isolated_env(storage: Path) -> dict[str, str]:
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("BUGATLAS_", "PYTHON"))
    }
    for kind in ("data", "cache", "config", "logs"):
        directory = storage / kind
        directory.mkdir(parents=True, exist_ok=True)
        env[f"BUGATLAS_{kind.upper()}_DIR"] = str(directory)
    return env


def identity(python: Path, env: dict[str, str] | None = None) -> dict[str, Any]:
    try:
        data = run_json(
            [str(python), "-I", "-m", "bugatlas", "version", "--format", "json"],
            env=env,
        )
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        raise VerificationError(f"the runtime does not start ({error})") from None
    if not isinstance(data, dict):
        raise VerificationError("the runtime reported an invalid identity")
    return data


def mcp_probe(python: Path, env: dict[str, str]) -> int:
    """Start ``python -m bugatlas mcp serve`` over STDIO and list its tools."""
    result = subprocess.run(
        [
            str(python),
            "-I",
            "-c",
            PROBE,
            str(python),
            "-I",
            "-m",
            "bugatlas",
            "mcp",
            "serve",
        ],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
        check=False,
    )
    if result.returncode != 0:
        lines = (result.stderr or result.stdout).strip().splitlines()
        raise VerificationError(
            "MCP STDIO handshake failed" + (f": {lines[-1]}" if lines else "")
        )
    return int(result.stdout.strip().splitlines()[-1])


def verify_runtime(python: Path, version: str, commit: str) -> str:
    """Run identity, package doctor and MCP STDIO checks with temporary storage."""
    with tempfile.TemporaryDirectory(prefix="bugatlas-verify-") as directory:
        env = isolated_env(Path(directory))
        found = identity(python, env)
        if found.get("version") != version or found.get("source_commit") != commit:
            raise VerificationError(
                f"the runtime reports {found.get('version')} at "
                f"{found.get('source_commit')}, expected {version} at {commit}"
            )
        doctor = subprocess.run(
            [str(python), "-I", "-m", "bugatlas", "doctor", "--scope", "package"],
            capture_output=True,
            text=True,
            env=env,
            timeout=300,
            check=False,
        )
        if doctor.returncode != 0:
            failed = [
                line
                for line in doctor.stdout.splitlines()
                if line.startswith("[ERROR]")
            ]
            raise VerificationError(
                "package diagnostics failed: " + ("; ".join(failed) or "see doctor")
            )
        tools = mcp_probe(python, env)
    return f"{version} at {commit[:12]}; doctor passed; MCP STDIO listed {tools} tools"


def current_python() -> Path:
    return Path(sys.executable)
