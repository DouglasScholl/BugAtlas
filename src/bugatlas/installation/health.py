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
    _client_checks(record, state)


def _client_checks(record: Record, state: dict[str, object] | None) -> None:
    """Does each configured client pair the server with Skills that speak its contract?"""
    recorded = state or {}
    here, home = Path.cwd(), Path.home()
    clients = (
        (
            "codex",
            Path(str(recorded.get("codex_config") or system.codex_config_path())),
            Path(str(recorded.get("skills_dir") or system.default_skills_dir())),
        ),
        ("claude-code", here / ".mcp.json", here / ".claude" / "skills"),
        ("cursor", here / ".cursor" / "mcp.json", here / ".cursor" / "skills"),
        ("cursor-user", home / ".cursor" / "mcp.json", home / ".cursor" / "skills"),
    )
    found = False
    seen: set[Path] = set()
    for client, config, skills in clients:
        if config in seen:
            continue
        seen.add(config)
        name = f"client:{client}"
        try:
            server = _server_profile(config)
        except (OSError, ValueError, codex_config.AmbiguousConfig):
            # Codex problems are already explained by ``codex_config``.
            if client != "codex":
                record(name, "error", f"{config} could not be read as configuration")
            found = True
            continue
        installed = {
            skill
            for members in PROFILES.values()
            for skill in members
            if (skills / skill / "SKILL.md").is_file()
        }
        if server is None and not installed:
            continue
        found = True
        if server is None:
            record(name, "optional", f"Skills in {skills}, but no server in {config}")
        elif not installed:
            record(
                name,
                "optional",
                f"server runs {server}, but no BugAtlas Skills in {skills}",
            )
        elif server != "full" and server not in PROFILES:
            record(name, "error", f"unknown --tool-profile {server!r} in {config}")
        elif server != "full" and not installed.intersection(PROFILES[server]):
            other = " or ".join(
                sorted(
                    key
                    for key, members in PROFILES.items()
                    if installed.intersection(members)
                )
            )
            record(
                name,
                "error",
                f"the server runs {server}, but the Skills in {skills} are for {other}; "
                "calls will be refused. Install the Skills with `bugatlas skills install "
                f"--profile {server}` or change --tool-profile in {config}",
            )
        else:
            record(name, "ok", f"server runs {server} and its Skills are in {skills}")
    if not found:
        record(
            "client_setup",
            "optional",
            "package ok, client not configured: no BugAtlas server entry or Skills for "
            "Codex, or for Claude Code and Cursor in this directory; see docs/agents",
        )


def _server_profile(config: Path) -> str | None:
    """The tool profile the client starts, or ``None`` without a BugAtlas entry."""
    if not config.is_file():
        return None
    text = config.read_text(encoding="utf-8")
    if config.suffix == ".toml":
        servers = {codex_config.SERVER: codex_config.assess(text).entry}
    else:
        parsed = json.loads(text)
        servers = parsed.get("mcpServers", {}) if isinstance(parsed, dict) else {}
        if not isinstance(servers, dict):
            raise ValueError("mcpServers is not an object")
    for entry in servers.values():
        launch = codex_config.recognize(entry)
        if launch is None:
            continue
        env = entry.get("env") if isinstance(entry, dict) else None
        inherited = env.get("BUGATLAS_TOOL_PROFILE") if isinstance(env, dict) else None
        return (
            codex_config.tool_profile_of(launch.server_args)
            or (str(inherited) if inherited else None)
            or DEFAULT_PROFILE
        )
    return None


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
