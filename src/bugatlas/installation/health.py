"""Installation, client configuration and MCP connectivity checks for ``doctor``."""

from __future__ import annotations

import json
import os
import shutil
import sys
from collections.abc import Callable
from pathlib import Path

from ..skills import DEFAULT_PROFILE, PROFILES
from . import codex_config, lifecycle, system
from .verify import VerificationError, mcp_probe

Record = Callable[[str, str, str], None]


def installation_checks(record: Record) -> None:
    root = system.default_root()
    try:
        state = lifecycle.read_state(root)
    except lifecycle.LifecycleError as error:
        record("installation", "error", f"{error}")
        state = None
    running = Path(sys.prefix).resolve()
    if state is None:
        where = "this Python environment"
        if (Path.cwd() / "pyproject.toml").is_file():
            where = "a source checkout"
        record(
            "installation",
            "optional",
            f"not managed by the BugAtlas installer (running from {where}); "
            "`bugatlas update` and `bugatlas repair` need the installer",
        )
    else:
        active = lifecycle.slot_dir(root, state["slot"])
        inside = running.is_relative_to(active.resolve()) if active.exists() else False
        record(
            "installation",
            "ok" if active.is_dir() else "error",
            f"{state['version']} at {state['source_commit']}; {root}"
            + ("" if inside else " (this command runs from a different copy)")
            + (
                ""
                if active.is_dir()
                else "; active version is missing - run `bugatlas repair`"
            ),
        )
        launcher = system.launcher_path(root)
        found = shutil.which("bugatlas")
        record(
            "command",
            "ok" if launcher.is_file() else "error",
            f"{launcher}"
            + (f"; `bugatlas` on PATH runs {found}" if found else "; not on PATH yet"),
        )
        _skills_check(record, Path(state["skills_dir"]), state.get("tool_profile"))
    _codex_check(record, state, root)


def _skills_check(record: Record, destination: Path, profile: object = None) -> None:
    """Check the Skills of the recorded profile; other profiles' Skills are retired."""
    chosen = DEFAULT_PROFILE if profile is None else profile
    if not isinstance(chosen, str) or chosen not in PROFILES:
        record(
            "agent_skills",
            "error",
            f"unknown tool profile {chosen!r} recorded; expected one of "
            f"{sorted(PROFILES)} - switch with `bugatlas profile set <profile>`",
        )
        return
    names = sorted(PROFILES[chosen])
    missing, foreign = [], []
    for name in names:
        marker = destination / name / ".bugatlas-managed.json"
        try:
            data = json.loads(marker.read_text(encoding="utf-8"))
            if data.get("managed_by") != "bugatlas":
                foreign.append(name)
        except (OSError, ValueError, AttributeError):
            missing.append(name)
    if missing or foreign:
        record(
            "agent_skills",
            "error",
            f"{len(names) - len(missing) - len(foreign)}/{len(names)} managed in {destination}; "
            "run `bugatlas repair`",
        )
    else:
        record(
            "agent_skills",
            "ok",
            f"{len(names)} BugAtlas Skills ({chosen} profile) managed in {destination}",
        )


def _codex_check(record: Record, state: dict[str, object] | None, root: Path) -> None:
    path = system.codex_config_path()
    if state and isinstance(state.get("codex_config"), str):
        path = Path(str(state["codex_config"]))
    if not path.exists():
        record("codex_config", "optional", f"no Codex configuration at {path}")
        return
    try:
        assessment = codex_config.assess(path.read_text(encoding="utf-8"))
    except (OSError, codex_config.AmbiguousConfig) as error:
        record("codex_config", "error", f"{path}: {error}")
        return
    if assessment.state == "absent":
        record("codex_config", "optional", f"no BugAtlas entry in {path}")
        return
    if assessment.state == "foreign":
        record("codex_config", "error", assessment.detail)
        return
    assert assessment.entry is not None and assessment.launch is not None
    command = str(assessment.entry.get("command"))
    detail = f"{assessment.state} entry ({assessment.launch.origin}) in {path}"
    status = "ok"
    if state is not None:
        expected = system.slot_python(lifecycle.slot_dir(root, str(state["slot"])))
        if not system.same_path(command, expected):
            status, detail = (
                "error",
                detail
                + "; it does not start the active version - run `bugatlas repair`",
            )
    elif (
        assessment.launch.origin in {"executable", "uvx"}
        and shutil.which(command) is None
    ):
        status, detail = "error", detail + f"; command {command!r} is not found"
    record("codex_config", status, detail)
    _probe(record, assessment.entry)


def _probe(record: Record, entry: dict[str, object]) -> None:
    command = str(entry.get("command"))
    executable = Path(command) if Path(command).is_absolute() else shutil.which(command)
    args = entry.get("args")
    if (
        executable is None
        or not Path(executable).exists()
        or not isinstance(args, list)
        or args[:3] != ["-I", "-m", "bugatlas"]
    ):
        record(
            "mcp_stdio",
            "optional",
            "skipped: the configured command is not a managed BugAtlas runtime",
        )
        return
    env = dict(os.environ)
    overrides = entry.get("env")
    if isinstance(overrides, dict):
        env.update({str(k): str(v) for k, v in overrides.items()})
    try:
        tools = mcp_probe(Path(executable), env)
        record(
            "mcp_stdio",
            "ok",
            f"configured server started over STDIO and listed {tools} tools",
        )
    except (VerificationError, OSError) as error:
        record("mcp_stdio", "error", f"{error}")
