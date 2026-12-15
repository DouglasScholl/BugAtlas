"""Transactional install, update, rollback, repair and uninstall.

Layout of the installation root::

    installation.json   state (version, revision, active and previous slot, ...)
    active              name of the active slot, read by the launchers
    slots/<slot>/       self-contained Python runtime with BugAtlas installed
    bin/                command-line launcher
    backups/            Codex configuration backups
    logs/               lifecycle logs

A new slot is staged and verified before anything that clients use changes.
The previous slot stays available for rollback. Session data is never moved,
copied, restored or deleted.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Self

from ..skills import DEFAULT_PROFILE, PROFILES
from . import artifacts, codex_config, system
from .verify import VerificationError, identity, verify_runtime

STATE = "installation.json"
SCHEMA = 2
LEGACY_ROOT = Path.home() / ".bugatlas" / "installation"


class LifecycleError(RuntimeError):
    """An operation stopped; the message says what to do next."""


class Declined(RuntimeError):
    """The user did not approve the plan."""


# ---------------------------------------------------------------------------
# Output


class Reporter:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def say(self, text: str = "", *, error: bool = False) -> None:
        self.lines.append(text)
        print(text, file=sys.stderr if error else sys.stdout, flush=True)

    def save(self, root: Path) -> Path | None:
        try:
            logs = root / "logs"
            logs.mkdir(parents=True, exist_ok=True)
            path = logs / "lifecycle.log"
            stamp = datetime.now(UTC).isoformat(timespec="seconds")
            with path.open("a", encoding="utf-8") as stream:
                stream.write(f"--- {stamp}\n" + "\n".join(self.lines) + "\n")
            return path
        except OSError:
            return None


@dataclass
class Options:
    root: Path
    yes: bool = False
    codex: str = "auto"  # auto | yes | no
    skills_dir: Path | None = None
    keep_previous: bool = False
    tool_profile: str | None = None  # None: keep the recorded profile (default legacy)
    out: Reporter = field(default_factory=Reporter)


def confirm(options: Options, question: str) -> None:
    if options.yes:
        options.out.say(f"{question} yes (--yes)")
        return
    if not sys.stdin or not sys.stdin.isatty():
        raise Declined(
            "Approval is required. Run this command in a terminal, or add --yes to "
            "approve the plan shown above."
        )
    answer = input(f"{question} [y/N] ").strip().lower()
    options.out.lines.append(f"{question} {answer}")
    if answer not in {"y", "yes", "s", "sim"}:
        raise Declined("No changes were made.")


# ---------------------------------------------------------------------------
# State


def _read_exact(path: Path) -> str:
    """Read a configuration file without translating line endings (byte-faithful restore)."""
    with path.open(encoding="utf-8", newline="") as stream:
        return stream.read()


def profile_choice(options: Options, state: dict[str, Any] | None) -> str | None:
    """The profile to enforce, or ``None`` to leave server arguments and Skills as they are.

    An installation that never chose a profile behaves exactly as before (legacy Skills,
    server arguments untouched). Once a profile is chosen it is recorded and kept.
    """
    chosen = options.tool_profile or (state or {}).get("tool_profile")
    if chosen is None:
        return None
    if chosen not in PROFILES:
        raise LifecycleError(
            f"Unknown profile {chosen!r}; choose one of {sorted(PROFILES)}."
        )
    return str(chosen)


def runtime_supports_profiles(python: Path) -> bool:
    """Whether the runtime at ``python`` knows ``--tool-profile`` and ``skills --profile``."""
    for args, needle in (
        (["skills", "install", "--help"], "--profile"),
        (["mcp", "serve", "--help"], "routine"),
    ):
        result = subprocess.run(
            [str(python), "-I", "-m", "bugatlas", *args],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        if result.returncode != 0 or needle not in result.stdout:
            return False
    return True


def read_state(root: Path) -> dict[str, Any] | None:
    path = root / STATE
    if not path.exists():
        return None
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise LifecycleError(
            f"The installation record {path} is unreadable. Run `bugatlas repair` "
            "or the installer again."
        ) from error
    if not isinstance(state, dict) or state.get("schema") != SCHEMA:
        raise LifecycleError(f"{path} is not a BugAtlas installation record.")
    for key in ("slot", "previous_slot"):
        value = state.get(key)
        if value is not None and (
            not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9._-]+", value)
        ):
            raise LifecycleError(f"{path} names an invalid slot.")
    return state


def write_state(root: Path, state: dict[str, Any] | None) -> None:
    if state is None:
        (root / STATE).unlink(missing_ok=True)
        (root / "active").unlink(missing_ok=True)
        return
    system.write_atomic(
        root / STATE, (json.dumps(state, indent=2, sort_keys=True) + "\n").encode()
    )
    system.write_atomic(root / "active", state["slot"].encode())


def slot_dir(root: Path, name: str) -> Path:
    return root / "slots" / name


# ---------------------------------------------------------------------------
# Lock and leftovers of interrupted runs


class Lock:
    def __init__(self, root: Path, out: Reporter) -> None:
        self.path = root / ".lock"
        self.out = out

    def __enter__(self) -> Self:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        for _ in range(2):
            try:
                handle = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                try:
                    owner = json.loads(self.path.read_text(encoding="utf-8"))
                    pid = int(owner.get("pid", 0))
                except (OSError, ValueError, AttributeError):
                    pid = 0
                if pid and system.pid_alive(pid):
                    raise LifecycleError(
                        f"Another BugAtlas installer is running (process {pid}). "
                        "Wait for it to finish, then retry."
                    ) from None
                self.out.say("Recovered from an interrupted earlier run (stale lock).")
                self.path.unlink(missing_ok=True)
                continue
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                json.dump({"pid": os.getpid(), "started": time.time()}, stream)
            return self
        raise LifecycleError(f"Could not lock {self.path}.")

    def __exit__(self, *_: object) -> None:
        self.path.unlink(missing_ok=True)


def clean_leftovers(root: Path, out: Reporter) -> list[str]:
    cleaned = []
    for leftover in sorted(root.glob(".staging-*")) + sorted(root.glob(".download-*")):
        if leftover.resolve() in artifacts.IN_USE:
            continue
        shutil.rmtree(leftover, ignore_errors=True)
        if not leftover.exists():
            cleaned.append(leftover.name)
    if cleaned:
        out.say(
            f"Removed incomplete files from an interrupted run: {', '.join(cleaned)}"
        )
    return cleaned


# ---------------------------------------------------------------------------
# Detection of other installations and clients


@dataclass
class Previous:
    kind: str
    description: str
    path: Path | None = None
    remove_after: bool = False


def uv_tool_dir() -> Path | None:
    uv = shutil.which("uv")
    if uv:
        try:
            result = subprocess.run(
                [uv, "tool", "dir"],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            if result.returncode == 0 and result.stdout.strip():
                candidate = Path(result.stdout.strip()) / "bugatlas"
                return candidate if candidate.is_dir() else None
        except (OSError, subprocess.SubprocessError):
            pass
    bases = [os.environ.get("UV_TOOL_DIR")]
    if system.WINDOWS:
        bases.append(str(Path(os.environ.get("APPDATA", "")) / "uv" / "tools"))
        bases.append(str(Path(os.environ.get("APPDATA", "")) / "uv" / "data" / "tools"))
    else:
        data = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
        bases.append(str(Path(data) / "uv" / "tools"))
    for base in bases:
        if base and (Path(base) / "bugatlas").is_dir():
            return Path(base) / "bugatlas"
    return None


def detect_previous(
    root: Path, entry: codex_config.Assessment | None
) -> list[Previous]:
    found: list[Previous] = []
    tool = uv_tool_dir()
    if tool is not None:
        found.append(Previous("uv-tool", f"uv tool installation at {tool}", tool))
    pipx = Path.home() / ".local" / "share" / "pipx" / "venvs" / "bugatlas"
    if pipx.is_dir():
        found.append(
            Previous("pipx", f"pipx installation at {pipx} (left unchanged)", pipx)
        )
    legacy = LEGACY_ROOT / "installation.json"
    if not system.same_path(LEGACY_ROOT, root) and legacy.is_file():
        found.append(
            Previous(
                "managed-09.7",
                f"previous guided installation at {LEGACY_ROOT}",
                LEGACY_ROOT,
            )
        )
    if entry is not None and entry.launch and entry.launch.origin == "source-checkout":
        checkout = entry.launch.checkout or "unknown directory"
        found.append(
            Previous(
                "source-checkout",
                f"source checkout at {checkout} (left unchanged)",
                Path(checkout) if entry.launch.checkout else None,
            )
        )
    return found


def other_clients() -> list[str]:
    """Report BugAtlas entries in other MCP clients; they are not edited."""
    found = []
    for client, path in (
        ("Claude Code", Path.home() / ".claude.json"),
        ("Cursor", Path.home() / ".cursor" / "mcp.json"),
    ):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        tables = [data.get("mcpServers", {})] if isinstance(data, dict) else []
        if isinstance(data, dict) and isinstance(data.get("projects"), dict):
            tables += [
                project.get("mcpServers", {})
                for project in data["projects"].values()
                if isinstance(project, dict)
            ]
        for table in tables:
            if isinstance(table, dict):
                for name, entry in table.items():
                    if codex_config.recognize(entry):
                        found.append(f"{client} entry '{name}' in {path}")
    return found


# ---------------------------------------------------------------------------
# Plans


@dataclass
class Plan:
    title: str
    lines: list[str] = field(default_factory=list)
    codex_path: Path | None = None
    codex_before: str | None = None
    codex_after: str | None = None
    skills_python: Path | None = None
    skills_actions: list[str] = field(default_factory=list)
    previous: list[Previous] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def codex_changes(self) -> bool:
        return self.codex_after is not None and self.codex_after != (
            self.codex_before or ""
        )

    def show(self, out: Reporter) -> None:
        out.say(self.title)
        for line in self.lines:
            out.say(f"  - {line}")
        for note in self.notes:
            out.say(f"  Note: {note}")


def codex_wanted(options: Options, state: dict[str, Any] | None) -> bool:
    if state and state.get("codex_config"):
        return True
    if options.codex == "auto":
        return system.codex_detected()
    return options.codex == "yes"


def _check_profile_overrides(
    assessment: codex_config.Assessment,
    current: str | None,
    profile: str | None,
) -> None:
    """Managed switches must not inherit a different contract or reuse its stores."""
    args = assessment.launch.server_args if assessment.launch else []
    flags = [arg.partition("=")[0] for arg in args if arg.startswith("--")]
    settings = assessment.entry or {}
    env, passed = settings.get("env", {}), settings.get("env_vars", [])
    if (
        not isinstance(env, dict)
        or not isinstance(passed, list)
        or not all(isinstance(k, str) for k in passed)
    ):
        raise LifecycleError(
            "Check the Codex environment settings before switching profiles."
        )
    existing = codex_config.tool_profile_of(args)
    if any(
        flag != "--tool-profile" and "--tool-profile".startswith(flag) for flag in flags
    ):
        raise LifecycleError("Spell out --tool-profile before switching profiles.")
    if profile is None and (
        existing in {"routine", "routine-3"} or flags.count("--tool-profile") > 1
    ):
        raise LifecycleError(
            "Select --tool-profile explicitly to pair the existing server and Skills."
        )
    overrides = set(os.environ) | set(env) | set(passed)
    if profile in (None, "legacy") and "BUGATLAS_TOOL_PROFILE" in overrides:
        raise LifecycleError(
            "Resolve the inherited profile before switching to legacy."
        )
    if "routine-3" not in (current, existing, profile):
        return
    if any(
        "--session-store".startswith(flag) or "--offer-store".startswith(flag)
        for flag in flags
    ) or overrides & {
        "BUGATLAS_SESSION_STORE",
        "BUGATLAS_OFFER_STORE",
        "BUGATLAS_TOOL_PROFILE",
    }:
        raise LifecycleError(
            "Explicit profile or store overrides require a manual paired switch. No paths were changed."
        )


def plan_codex(
    plan: Plan,
    options: Options,
    state: dict[str, Any] | None,
    python: Path,
    profile: str | None = None,
) -> codex_config.Assessment | None:
    if profile in {"routine", "routine-3"} and not codex_wanted(options, state):
        raise LifecycleError(
            "The routine server and Skills must stay paired. Configure a managed Codex entry or keep legacy."
        )
    path = (
        Path(state["codex_config"])
        if state and state.get("codex_config")
        else (system.codex_config_path())
    )
    try:
        source = _read_exact(path) if path.exists() else ""
    except (OSError, UnicodeDecodeError) as error:
        raise LifecycleError(
            f"Cannot read the Codex configuration {path}: {error}"
        ) from None
    try:
        assessment = codex_config.assess(source)
    except codex_config.AmbiguousConfig as error:
        if not codex_wanted(options, state):
            plan.notes.append(f"Codex configuration not checked: {error}")
            return None
        raise LifecycleError(
            f"{error}\nNothing was changed. Fix {path}, or run again with --codex no "
            "to install without configuring Codex."
        ) from None
    if not codex_wanted(options, state):
        plan.lines.append("Codex: not configured (Codex not detected or --codex no)")
        return assessment
    if assessment.state == "foreign":
        raise LifecycleError(
            f"{assessment.detail}\nBugAtlas cannot tell whether that entry belongs to "
            f"it. Rename or remove the entry in {path}, or run again with --codex no."
        )
    _check_profile_overrides(assessment, (state or {}).get("tool_profile"), profile)
    try:
        entry = codex_config.desired_entry(
            python, assessment.entry, assessment.launch, profile
        )
        after = codex_config.apply(source, entry)
    except codex_config.AmbiguousConfig as error:
        raise LifecycleError(
            f"{error}\nNothing was changed. Fix {path}, or run again with --codex no."
        ) from None
    plan.codex_path, plan.codex_before, plan.codex_after = path, source, after
    if assessment.state == "absent":
        plan.lines.append(
            f"Codex: add the BugAtlas MCP server to {path} (backup first)"
        )
    elif assessment.state == "managed":
        plan.lines.append(f"Codex: point the BugAtlas entry in {path} to this version")
    else:
        assert assessment.launch is not None and assessment.entry is not None
        kept = sorted(
            k for k in assessment.entry if k not in {"command", "args", "cwd"}
        )
        plan.lines.append(
            f"Codex: migrate the existing BugAtlas entry ({assessment.launch.origin}: "
            f"{assessment.entry.get('command')}) in {path} to the managed installation "
            "(backup first; other servers and settings unchanged"
            + (f"; keeps {', '.join(kept)}" if kept else "")
            + ")"
        )
    for name in assessment.other_entries:
        plan.notes.append(
            f"Codex entry '{name}' also starts BugAtlas; it is left unchanged."
            + (
                " It keeps its own profile, so its tools may not match the Skills."
                if profile
                else ""
            )
        )
    return assessment


def plan_skills(
    plan: Plan,
    options: Options,
    python: Path,
    destination: Path,
    profile: str | None = None,
) -> None:
    result = subprocess.run(
        [
            str(python),
            "-I",
            "-m",
            "bugatlas",
            "skills",
            "install",
            "--client",
            "codex",
            "--destination",
            str(destination),
            "--migrate-legacy",
            "--dry-run",
            *(["--profile", profile] if profile else []),
        ],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise LifecycleError(f"Agent Skills cannot be installed safely: {detail}")
    actions = [
        line.split(":", 1)[0]
        for line in result.stdout.splitlines()
        if re.match(r"^(install|update|current|preserve|migrate|retire): ", line)
    ]
    plan.skills_python, plan.skills_actions = python, actions
    counts = {name: actions.count(name) for name in dict.fromkeys(actions)}
    summary = ", ".join(f"{count} {name}" for name, count in counts.items())
    plan.lines.append(f"Agent Skills in {destination}: {summary or 'none'}")
    if "retire" in counts:
        plan.lines.append(
            "Skills of the other profile are retired only when unmodified BugAtlas copies; "
            "each is backed up first, and edited ones are kept"
        )
    if "migrate" in counts:
        plan.lines.append(
            "Older unmanaged BugAtlas Skills are backed up before replacement; "
            "unrelated Skills are not touched"
        )


def session_store(
    python: Path, entry: dict[str, Any] | None, profile: str | None = None
) -> str:
    """The session database the configured server opens (flag, then env, then default)."""
    args = entry.get("args") if entry else None
    if isinstance(args, list):
        for index, item in enumerate(args):
            if item == "--session-store" and index + 1 < len(args):
                return str(Path(str(args[index + 1])).expanduser())
            if isinstance(item, str) and item.startswith("--session-store="):
                return str(Path(item.split("=", 1)[1]).expanduser())
    if profile is None and isinstance(args, list):
        profile = codex_config.tool_profile_of(args)
    env = dict(os.environ)
    if entry and isinstance(entry.get("env"), dict):
        env.update({k: str(v) for k, v in entry["env"].items()})
    try:
        result = subprocess.run(
            [
                str(python),
                "-I",
                "-c",
                "from bugatlas.paths import writable_dir; print(writable_dir('data') / 'routine-3' / 'sessions.sqlite3')"
                if profile == "routine-3"
                else "from bugatlas.sessions.store import default_store; print(default_store())",
            ],
            capture_output=True,
            text=True,
            env=env,
            timeout=60,
            check=False,
        )
        return result.stdout.strip() or "default location"
    except (OSError, subprocess.SubprocessError):
        return "default location"


# ---------------------------------------------------------------------------
# Activation transaction


@dataclass
class Target:
    """A verified slot that is about to become active."""

    name: str
    path: Path
    version: str
    source_commit: str
    repository: str
    staged: bool  # created by this operation (remove it on failure)


def _skills(
    python: Path, action: str, destination: Path, profile: str | None = None
) -> None:
    command = [
        str(python),
        "-I",
        "-m",
        "bugatlas",
        "skills",
        action,
        "--client",
        "codex",
        "--destination",
        str(destination),
    ]
    if action == "install":
        command.append("--migrate-legacy")
        if profile:
            command += ["--profile", profile]
    result = subprocess.run(
        command, capture_output=True, text=True, timeout=300, check=False
    )
    if result.returncode != 0:
        raise LifecycleError(
            f"Agent Skills {action} failed: {(result.stderr or result.stdout).strip()}"
        )


def _bundled_skill_names(python: Path) -> list[str]:
    """Names of the Agent Skill directories the runtime at ``python`` installs."""
    result = subprocess.run(
        [
            str(python),
            "-I",
            "-c",
            "from bugatlas.paths import skills_dir; print(skills_dir())",
        ],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    source = Path(result.stdout.strip())
    if result.returncode != 0 or not source.is_dir():
        raise LifecycleError("The new version does not report its Agent Skills.")
    return sorted(path.name for path in source.iterdir() if path.is_dir())


def _snapshot_skills(root: Path, python: Path, destination: Path) -> Callable[[], None]:
    """Copy the BugAtlas Skill directories so a failed activation restores them exactly."""
    # Every Skill of every profile, so a profile change restores what it retired.
    names = sorted(
        set(_bundled_skill_names(python))
        | {name for members in PROFILES.values() for name in members}
    )
    backup = Path(tempfile.mkdtemp(prefix=".skills-backup-", dir=root))
    existed = []
    for name in names:
        if (destination / name).exists():
            shutil.copytree(destination / name, backup / name, symlinks=True)
            existed.append(name)

    def restore() -> None:
        for name in names:
            target = destination / name
            if target.is_symlink() or target.is_file():
                target.unlink()
            elif target.exists():
                shutil.rmtree(target)
            if name in existed:
                shutil.copytree(backup / name, target, symlinks=True)
        shutil.rmtree(backup, ignore_errors=True)

    restore.backup = backup  # type: ignore[attr-defined]
    return restore


def _backup(root: Path, path: Path, data: str) -> Path:
    backups = root / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    target = backups / f"codex-config-{stamp}-{os.getpid()}.toml"
    target.write_bytes(data.encode("utf-8"))
    return target


_SERVER_PROBE = """
import sys, tempfile
from pathlib import Path
from bugatlas.mcp_server import ServerConfig, create_server
profile = sys.argv[1]
with tempfile.TemporaryDirectory() as raw:
    base = Path(raw)
    stores = dict(index=base / "k.db", session_store=base / "s.db",
                  telemetry_store=base / "t.db")
    # Pre-R3 has only the implicit legacy profile and forbids extra fields.
    if "tool_profile" in ServerConfig.model_fields:
        stores.update(tool_profile=profile, offer_store=base / "o.db")
    elif profile != "legacy":
        sys.exit("This runtime supports only legacy")
    app = create_server(ServerConfig(**stores))
    if profile in {"routine", "routine-3"}:
        tools = {t.name:t for t in app._tool_manager.list_tools()}
        if set(tools) != {"get_catalog_info","start_exploration","explore_next","record_outcomes","finish_exploration"}:
            sys.exit("wrong routine tools")
        info = tools["get_catalog_info"].fn()
        contract = "routine-2" if profile == "routine" else profile
        fields = tools["start_exploration"].parameters["properties"]
        if (info.tool_profile, info.contract) != (profile, contract):
            sys.exit("routine handshake failed")
        expected = {"objective", "plan", "environment", "also_targets"} if profile == "routine-3" else {"objective", "scope"}
        if not expected.issubset(fields) or ("scope" in fields) == ("plan" in fields):
            sys.exit("incompatible start schema")
    print(" ".join(sorted(tool.name for tool in app._tool_manager.list_tools())))
"""


def verify_profile_pair(
    python: Path,
    profile: str,
    destination: Path,
    codex_path: Path | None,
    skills_python: Path,
) -> None:
    """Prove that the server, its Codex arguments and the Skills agree on ``profile``."""
    probe = subprocess.run(
        [str(python), "-I", "-c", _SERVER_PROBE, profile],
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    tools = set(probe.stdout.split())
    expected_tools = 5 if profile in {"routine", "routine-3"} else 26
    if probe.returncode != 0 or len(tools) != expected_tools:
        raise VerificationError(
            f"the server does not publish the {profile} tools "
            f"({len(tools)} found, {expected_tools} expected)"
        )
    if profile in {"routine", "routine-3"} and "explore_next" not in tools:
        raise VerificationError("the routine server lacks its exploration tools")
    check = subprocess.run(
        [
            str(skills_python),
            "-I",
            "-m",
            "bugatlas",
            "skills",
            "install",
            "--client",
            "codex",
            "--destination",
            str(destination),
            "--migrate-legacy",
            "--dry-run",
            "--profile",
            profile,
        ],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    pending = [
        line
        for line in check.stdout.splitlines()
        if re.match(r"^(install|update|migrate|retire|remove): ", line)
    ]
    kept = [line for line in check.stdout.splitlines() if line.startswith("kept: ")]
    if profile == "routine-3" and any(
        line.startswith("preserve: ")
        and Path(line.removeprefix("preserve: ")).name == "bugatlas-routine"
        for line in check.stdout.splitlines()
    ):
        raise VerificationError(
            "Edited routine adapter preserved. Reconcile it before enabling routine-3."
        )
    if check.returncode != 0 or pending:
        raise VerificationError(f"the Skills do not match the {profile} profile")
    own = set(PROFILES[profile])
    present = {path.name for path in destination.iterdir() if path.is_dir()}
    if not own <= present:
        raise VerificationError(f"the {profile} Skills are not all installed")
    other_leftovers = sorted(
        name
        for key, members in PROFILES.items()
        if key != profile
        for name in members
        if name in present and name not in own
    )
    if other_leftovers and not kept:
        raise VerificationError(
            f"Skills of another profile remain without being kept as edited: {other_leftovers}"
        )
    if codex_path is not None:
        assessment = codex_config.assess(_read_exact(codex_path))
        args = assessment.launch.server_args if assessment.launch else []
        configured = codex_config.tool_profile_of(args) or DEFAULT_PROFILE
        if configured != profile:
            raise VerificationError(
                f"the Codex entry starts the {configured} profile, not {profile}"
            )


def activate(
    options: Options,
    plan: Plan,
    target: Target,
    state: dict[str, Any] | None,
    profile: str | None = None,
    skills_python: Path | None = None,
) -> dict[str, Any]:
    """Make ``target`` active. Every step is undone if a later step fails.

    With ``profile`` the Skills, the Codex server arguments and the installation record
    change together and are verified as a pair; any failure restores all three.
    ``skills_python`` selects the runtime that manages the Skills (a rollback to a runtime
    that predates profiles uses the current one to retire the routine Skills).
    """
    root, out = options.root, options.out
    undo: list[tuple[str, Callable[[], None]]] = []
    destination = (
        Path(state["skills_dir"])
        if state
        else (options.skills_dir or system.default_skills_dir())
    )
    new_python = system.slot_python(target.path)
    now = datetime.now(UTC).isoformat(timespec="seconds")
    try:
        restore_skills = _snapshot_skills(root, new_python, destination)
        undo.append(("restore the previous Agent Skills", restore_skills))
        if profile is None:
            _skills(skills_python or new_python, "install", destination)
        else:
            _skills(skills_python or new_python, "install", destination, profile)
        out.say(f"Agent Skills updated in {destination}")

        previous_state = (
            (root / STATE).read_bytes() if (root / STATE).exists() else None
        )
        previous_active = (
            (root / "active").read_bytes() if (root / "active").exists() else None
        )
        new_state: dict[str, Any] = {
            "schema": SCHEMA,
            "version": target.version,
            "source_commit": target.source_commit,
            "repository": target.repository,
            "slot": target.name,
            "previous_slot": (
                state["slot"]
                if state and state["slot"] != target.name
                else (state or {}).get("previous_slot")
            ),
            "previous_version": (
                {"version": state["version"], "source_commit": state["source_commit"]}
                if state and state["slot"] != target.name
                else (state or {}).get("previous_version")
            ),
            "skills_dir": str(destination),
            "tool_profile": profile
            if profile is not None
            else (state or {}).get("tool_profile"),
            "codex_config": str(plan.codex_path)
            if plan.codex_after is not None
            else ((state or {}).get("codex_config")),
            "launcher_link": (state or {}).get("launcher_link"),
            "windows_path_added": (state or {}).get("windows_path_added", False),
            "installed_at": (state or {}).get("installed_at", now),
            "updated_at": now,
        }

        def restore_state() -> None:
            for name, data in ((STATE, previous_state), ("active", previous_active)):
                if data is None:
                    (root / name).unlink(missing_ok=True)
                else:
                    system.write_atomic(root / name, data)

        undo.append(("restore the installation record", restore_state))
        write_state(root, new_state)

        system.write_atomic(
            system.launcher_path(root), system.launcher_text(root).encode()
        )
        if not system.WINDOWS:
            system.launcher_path(root).chmod(0o755)

        if plan.codex_changes:
            assert plan.codex_path is not None and plan.codex_after is not None
            current = _read_exact(plan.codex_path) if plan.codex_path.exists() else ""
            if current != (plan.codex_before or ""):
                raise LifecycleError(
                    f"{plan.codex_path} changed while BugAtlas was installing. Retry."
                )
            backup = _backup(root, plan.codex_path, current) if current else None
            system.write_atomic(plan.codex_path, plan.codex_after.encode("utf-8"))
            before, path = plan.codex_before or "", plan.codex_path

            def restore_codex() -> None:
                if _read_exact(path) == plan.codex_after:
                    if before:
                        system.write_atomic(path, before.encode("utf-8"))
                    else:
                        path.unlink()

            undo.append(("restore the Codex configuration", restore_codex))
            if _read_exact(path) != plan.codex_after:
                raise LifecycleError("The Codex configuration did not save correctly.")
            out.say(
                f"Codex configuration updated: {path}"
                + (f" (backup: {backup})" if backup else "")
            )

        found = identity(new_python)
        if found.get("source_commit") != target.source_commit:
            raise VerificationError("the active runtime reports a different revision")
        if profile is not None:
            verify_profile_pair(
                new_python,
                profile,
                destination,
                plan.codex_path if plan.codex_after is not None else None,
                skills_python or new_python,
            )
            out.say(f"Profile verified: server and Skills are paired ({profile})")
        if _launcher_identity(root) != target.source_commit:
            raise VerificationError(
                "the command-line launcher does not start this version"
            )
        shutil.rmtree(restore_skills.backup, ignore_errors=True)  # type: ignore[attr-defined]
        return new_state
    except BaseException as error:
        out.say(f"Activation failed: {error}", error=True)
        failed = []
        for description, step in reversed(undo):
            try:
                step()
                out.say(f"Rolled back: {description}", error=True)
            except BaseException as undo_error:  # noqa: BLE001 - keep restoring
                failed.append(f"{description} ({undo_error})")
        if failed:
            out.say("Could not undo: " + "; ".join(failed), error=True)
            out.say("Run `bugatlas repair` to finish recovery.", error=True)
        elif target.staged:
            shutil.rmtree(target.path, ignore_errors=True)
        raise


def _launcher_identity(root: Path) -> str | None:
    launcher = system.launcher_path(root)
    command = (
        ["cmd.exe", "/d", "/c", str(launcher)] if system.WINDOWS else [str(launcher)]
    )
    try:
        result = subprocess.run(
            [*command, "version", "--format", "json"],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        value = json.loads(result.stdout).get("source_commit")
        return value if isinstance(value, str) else None
    except (OSError, ValueError, subprocess.SubprocessError, AttributeError):
        return None


def stage(options: Options, bundle: artifacts.Bundle) -> Target:
    root, out = options.root, options.out
    (root / "slots").mkdir(parents=True, exist_ok=True)
    base = re.sub(
        r"[^A-Za-z0-9._-]", "-", f"{bundle.version}-{bundle.source_commit[:12]}"
    )
    name, counter = base, 1
    while slot_dir(root, name).exists():
        counter += 1
        name = f"{base}-r{counter}"
    staging = Path(tempfile.mkdtemp(prefix=".staging-", dir=root))
    try:
        out.say("Preparing the new version...")
        shutil.copytree(bundle.runtime, staging, symlinks=True, dirs_exist_ok=True)
        out.say(
            "Verifying the new version (temporary storage; your sessions are not opened)..."
        )
        detail = verify_runtime(
            system.slot_python(staging), bundle.version, bundle.source_commit
        )
        out.say(f"Verified: {detail}")
        final = slot_dir(root, name)
        os.replace(staging, final)
    except (OSError, VerificationError) as error:
        shutil.rmtree(staging, ignore_errors=True)
        if isinstance(error, OSError):
            raise LifecycleError(
                f"Could not prepare the new version in {root}: "
                f"{error.strerror or error}. Check free disk space and permissions."
            ) from None
        raise LifecycleError(
            f"The new version failed verification and was not activated: {error}"
        ) from None
    return Target(
        name, final, bundle.version, bundle.source_commit, bundle.repository, True
    )


# ---------------------------------------------------------------------------
# Post-activation housekeeping (never fatal)


def link_launcher(options: Options, state: dict[str, Any]) -> None:
    root, out = options.root, options.out
    if system.WINDOWS:
        directory = str(root / "bin")
        try:
            entries = system.windows_user_path()
            if not any(system.same_path(item, directory) for item in entries):
                system.set_windows_user_path([*entries, directory])
                state["windows_path_added"] = True
                out.say(
                    f"Added {directory} to your user PATH (open a new terminal to use it)."
                )
        except OSError as error:
            out.say(
                f"Could not add {directory} to PATH ({error}); use {system.launcher_path(root)}."
            )
        return
    link = system.user_bin() / "bugatlas"
    if system.is_our_link(link, root):
        state["launcher_link"] = str(link)
        return
    if link.exists() or link.is_symlink():
        out.say(
            f"{link} belongs to another installation and was left unchanged. "
            f"Run BugAtlas with {system.launcher_path(root)}."
        )
        return
    try:
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(system.launcher_path(root))
        state["launcher_link"] = str(link)
    except OSError as error:
        out.say(f"Could not create {link} ({error}); use {system.launcher_path(root)}.")
        return
    if not any(
        system.same_path(item, link.parent)
        for item in os.environ.get("PATH", "").split(os.pathsep)
        if item
    ):
        out.say(
            f"{link.parent} is not on PATH yet; open a new terminal or log in again."
        )


def remove_previous(options: Options, plan: Plan) -> None:
    out = options.out
    for previous in plan.previous:
        if not previous.remove_after:
            continue
        if previous.kind == "uv-tool":
            uv = shutil.which("uv")
            if uv is None:
                out.say(
                    f"Previous uv tool installation kept ({previous.path}); uv was not found."
                )
                continue
            result = subprocess.run(
                [uv, "tool", "uninstall", "bugatlas"],
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
            out.say(
                "Removed the previous uv tool installation."
                if result.returncode == 0
                else f"Could not remove the previous uv tool installation: {result.stderr.strip()}"
            )
        elif previous.kind == "managed-09.7" and previous.path is not None:
            try:
                old = json.loads((previous.path / STATE).read_text(encoding="utf-8"))
                slot = old.get("slot")
                if isinstance(slot, str) and re.fullmatch(r"venv-[A-Za-z0-9_-]+", slot):
                    shutil.rmtree(previous.path / slot)
                (previous.path / STATE).unlink()
                out.say(
                    f"Removed the previous guided installation package from {previous.path} (backups kept)."
                )
            except (OSError, ValueError) as error:
                out.say(
                    f"Previous guided installation at {previous.path} kept: {error}"
                )


def prune(options: Options, state: dict[str, Any]) -> None:
    keep = {state["slot"], state.get("previous_slot")}
    slots = options.root / "slots"
    for path in sorted(slots.iterdir()) if slots.is_dir() else []:
        if path.name in keep:
            continue
        if system.slot_in_use(path):
            options.out.say(
                f"Older version {path.name} is still in use by a running AI client. "
                "Close the client; a later update or `bugatlas repair` removes it."
            )
            continue
        shutil.rmtree(path, ignore_errors=True)


# ---------------------------------------------------------------------------
# Commands


def _bundle_title(action: str, bundle: artifacts.Bundle) -> str:
    return (
        f"BugAtlas {bundle.version} (revision {bundle.source_commit[:12]}) - {action}"
    )


def deploy(
    options: Options, bundle: artifacts.Bundle, action: str, force: bool = False
) -> int:
    """Install or update from a verified bundle (the installers call this)."""
    root, out = options.root, options.out
    state = read_state(root)
    profile = profile_choice(options, state)
    if profile is not None and not runtime_supports_profiles(bundle.python_executable):
        raise LifecycleError(
            f"This release does not support the {profile} profile; nothing was changed."
        )
    profile_changed = bool(
        state
        and options.tool_profile
        and options.tool_profile != state.get("tool_profile", DEFAULT_PROFILE)
    )
    if (
        state
        and state["source_commit"] == bundle.source_commit
        and not force
        and not profile_changed
    ):
        active = slot_dir(root, state["slot"])
        try:
            verify_runtime(
                system.slot_python(active), state["version"], state["source_commit"]
            )
            out.say(
                f"BugAtlas {state['version']} (revision {state['source_commit'][:12]}) "
                "is already installed. Checking its health instead."
            )
            return repair(options)
        except VerificationError:
            out.say("The installed copy of this version is damaged; reinstalling it.")
    if state:
        order = artifacts.compare_versions(bundle.version, state["version"])
        if order is not None and order < 0:
            raise LifecycleError(
                f"The installed version {state['version']} is newer than {bundle.version}. "
                "Use `bugatlas update --rollback` to return to the previous version."
            )
    future = slot_dir(root, "pending")
    plan = Plan(_bundle_title("update" if state else action, bundle))
    if state:
        plan.lines.append(
            f"Replace {state['version']} (revision {state['source_commit'][:12]}); "
            "it stays available for `bugatlas update --rollback`"
        )
    plan.lines.append(f"Install location: {root}")
    assessment = plan_codex(plan, options, state, system.slot_python(future), profile)
    destination = (
        Path(state["skills_dir"])
        if state
        else (options.skills_dir or system.default_skills_dir())
    )
    plan_skills(plan, options, bundle.python_executable, destination, profile)
    if profile is not None:
        plan.lines.append(
            f"Profile: {profile} (server arguments and Skills change together)"
        )
    if not state:
        plan.previous = detect_previous(root, assessment)
        for previous in plan.previous:
            if (
                previous.kind in {"uv-tool", "managed-09.7"}
                and not options.keep_previous
            ):
                previous.remove_after = True
                plan.lines.append(
                    f"Remove the {previous.description} after the new version is verified"
                )
            else:
                plan.notes.append(f"Found {previous.description}.")
        for client in other_clients():
            plan.notes.append(
                f"{client} starts BugAtlas; it is not changed automatically. Point it to "
                f"`{system.launcher_path(root)} mcp serve` if you use it."
            )
        launcher = (
            system.launcher_path(root)
            if system.WINDOWS
            else system.user_bin() / "bugatlas"
        )
        plan.lines.append(f"Command: {launcher}")
    plan.lines.append(
        "Session history is preserved: "
        + session_store(
            bundle.python_executable, assessment.entry if assessment else None, profile
        )
    )
    plan.show(out)
    confirm(options, "Proceed?")
    started = time.monotonic()
    with Lock(root, out):
        clean_leftovers(root, out)
        target = stage(options, bundle)
        if plan.codex_after is not None:
            # The entry was planned against a placeholder path; bind the real slot.
            entry = codex_config.desired_entry(
                system.slot_python(target.path),
                assessment.entry if assessment else None,
                assessment.launch if assessment else None,
                profile,
            )
            plan.codex_after = codex_config.apply(plan.codex_before or "", entry)
        new_state = activate(options, plan, target, state, profile)
        remove_previous(options, plan)
        link_launcher(options, new_state)
        write_state(root, new_state)
        prune(options, new_state)
    out.say("")
    out.say(
        f"BugAtlas {target.version} is ready (revision {target.source_commit[:12]}, "
        f"{time.monotonic() - started:.0f} s)."
    )
    if plan.codex_after is not None:
        out.say(
            "Restart Codex (quit it completely and open it again) to load this version."
        )
    out.say("Check the installation at any time with: bugatlas doctor")
    return 0


def install_from(
    options: Options,
    bundle_path: Path,
    expected_sha256: str | None,
    force: bool = False,
) -> int:
    """Entry point for the platform installers and for offline updates."""
    out = options.out
    if bundle_path.is_dir():
        return deploy(options, artifacts.load_bundle(bundle_path), "install", force)
    if not bundle_path.is_file():
        raise LifecycleError(f"{bundle_path} does not exist.")
    manifest_path = bundle_path.with_name(artifacts.MANIFEST)
    if expected_sha256:
        artifacts.verify_digest(bundle_path, expected_sha256)
        out.say(f"Integrity verified: {bundle_path.name}")
    elif manifest_path.is_file():
        manifest = artifacts.read_manifest(manifest_path)
        item = artifacts.manifest_artifact(manifest, bundle_path.name)
        if item is None or not isinstance(item.get("sha256"), str):
            raise LifecycleError(
                f"{manifest_path.name} does not list {bundle_path.name}; it belongs to a "
                "different release."
            )
        artifacts.verify_digest(bundle_path, item["sha256"])
        out.say(f"Integrity verified against {manifest_path.name}: {bundle_path.name}")
    else:
        out.say(
            f"No {artifacts.MANIFEST} was found next to {bundle_path.name}, so its "
            "integrity cannot be checked against the release."
        )
        if options.yes:
            raise LifecycleError(
                f"Place {artifacts.MANIFEST} from the same release next to the file and retry."
            )
        confirm(
            options,
            "Continue only if you downloaded this file from the approved release.",
        )
    options.root.mkdir(parents=True, exist_ok=True)
    work = artifacts.working_directory(options.root)
    try:
        bundle = artifacts.load_bundle(artifacts.extract(bundle_path, work))
        return deploy(options, bundle, "install", force)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def update(options: Options, source: Path | None, check_only: bool) -> int:
    root, out = options.root, options.out
    state = read_state(root)
    if state is None:
        raise LifecycleError(
            "BugAtlas was not installed with the BugAtlas installer on this computer. "
            "Run BugAtlas-Setup.exe (Windows) or bugatlas-install.sh (Linux); it migrates "
            "existing installations."
        )
    if source is not None:
        return install_from(options, source, None)
    repository = state.get("repository") or artifacts.DEFAULT_REPOSITORY
    out.say(
        f"Installed: BugAtlas {state['version']} (revision {state['source_commit'][:12]})"
    )
    out.say(f"Checking the private release channel ({repository})...")
    release = artifacts.latest_release(repository)
    tag = str(release["tag_name"])
    root.mkdir(parents=True, exist_ok=True)
    work = artifacts.working_directory(root)
    try:
        manifest = artifacts.read_manifest(
            artifacts.download(repository, tag, artifacts.MANIFEST, work)
        )
        if manifest["source_commit"] == state["source_commit"]:
            out.say(f"BugAtlas is up to date ({manifest['version']}).")
            return 0
        order = artifacts.compare_versions(manifest["version"], state["version"])
        if order is not None and order < 0:
            out.say(
                f"The latest release ({manifest['version']}) is older than the installed "
                "version; nothing to do."
            )
            return 0
        out.say(
            f"Available: BugAtlas {manifest['version']} (revision "
            f"{manifest['source_commit'][:12]}, release {tag})"
        )
        if check_only:
            out.say("Run `bugatlas update` to install it.")
            return 0
        if artifacts.tag_commit(repository, tag) != manifest["source_commit"]:
            raise artifacts.ArtifactError(
                f"Release {tag} does not point to the revision its manifest declares; "
                "the release was not used."
            )
        name = artifacts.bundle_name(manifest["version"])
        item = artifacts.manifest_artifact(manifest, name)
        if item is None or not isinstance(item.get("sha256"), str):
            raise artifacts.ArtifactError(
                f"Release {tag} has no bundle for this computer ({name})."
            )
        out.say(f"Downloading {name}...")
        archive = artifacts.download(repository, tag, name, work)
        artifacts.verify_digest(archive, item["sha256"])
        out.say("Integrity and source revision verified.")
        bundle = artifacts.load_bundle(artifacts.extract(archive, work / "bundle"))
        if (bundle.version, bundle.source_commit) != (
            manifest["version"],
            manifest["source_commit"],
        ):
            raise artifacts.ArtifactError(
                "The bundle does not match its release manifest."
            )
        return deploy(options, bundle, "update")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _schema_of(python: Path) -> int | None:
    try:
        value = identity(python).get("session_schema")
        return value if isinstance(value, int) else None
    except VerificationError:
        return None


def _database_schema(path: str) -> int | None:
    if not Path(path).is_file():
        return None
    try:
        uri = Path(path).resolve().as_uri() + "?mode=ro"
        with sqlite3.connect(uri, uri=True) as db:
            value = db.execute("PRAGMA user_version").fetchone()[0]
        return int(value)
    except (sqlite3.DatabaseError, OSError, ValueError):
        return None


def set_profile(options: Options, profile: str) -> int:
    """Switch the installed server profile and Skills together, or leave both unchanged."""
    root, out = options.root, options.out
    state = read_state(root)
    if state is None:
        raise LifecycleError(
            "BugAtlas is not installed with the BugAtlas installer; there is nothing to switch."
        )
    if profile not in PROFILES:
        raise LifecycleError(
            f"Unknown profile {profile!r}; choose one of {sorted(PROFILES)}."
        )
    options.tool_profile = profile
    active = slot_dir(root, state["slot"])
    python = system.slot_python(active)
    if profile != DEFAULT_PROFILE and not runtime_supports_profiles(python):
        raise LifecycleError(
            f"The installed version does not support the {profile} profile. Update first."
        )
    try:
        found = identity(python)
        if found.get("source_commit") != state["source_commit"]:
            raise VerificationError("unexpected revision")
    except VerificationError as error:
        raise LifecycleError(
            f"The active version is damaged ({error}); run `bugatlas repair` first."
        ) from None
    current = state.get("tool_profile", DEFAULT_PROFILE)
    plan = Plan(f"Switch the BugAtlas profile {current} -> {profile}")
    plan_codex(plan, options, state, python, profile)
    plan_skills(plan, options, python, Path(state["skills_dir"]), profile)
    plan.lines.append(
        "Rollback: `bugatlas profile set legacy` restores the server arguments and the "
        "Skills together; a failed switch restores them automatically"
    )
    plan.show(out)
    confirm(options, "Switch profile?")
    with Lock(root, out):
        # The plan was made before waiting for the lock; an update or rollback that finished
        # meanwhile would make it describe a different installation. Never act on stale state.
        latest = read_state(root)
        if (
            latest is None
            or latest["slot"] != state["slot"]
            or latest["source_commit"] != state["source_commit"]
            or latest.get("tool_profile") != state.get("tool_profile")
        ):
            raise LifecycleError(
                "The installation changed while waiting for the lock; nothing was changed. "
                "Run the command again."
            )
        target = Target(
            state["slot"],
            active,
            str(found["version"]),
            str(found["source_commit"]),
            state.get("repository", ""),
            False,
        )
        new_state = activate(options, plan, target, state, profile)
        write_state(root, new_state)
    out.say(f"Profile is now {profile}. Restart Codex (quit it completely) to load it.")
    return 0


def rollback(options: Options) -> int:
    root, out = options.root, options.out
    state = read_state(root)
    if state is None or not state.get("previous_slot"):
        raise LifecycleError("No previous version is available to roll back to.")
    previous = slot_dir(root, state["previous_slot"])
    python = system.slot_python(previous)
    try:
        found = identity(python)
    except VerificationError as error:
        raise LifecycleError(
            f"The previous version can no longer start: {error}"
        ) from None
    plan = Plan(
        f"Roll back BugAtlas {state['version']} -> {found.get('version')} "
        f"(revision {str(found.get('source_commit'))[:12]})"
    )
    profile = profile_choice(options, state)
    skills_python: Path | None = None
    if profile is not None and not runtime_supports_profiles(python):
        if profile == "routine-3":
            raise LifecycleError(
                "Select a supported profile before rolling back this routine-3 installation."
            )
        # The previous release predates profiles. Return the server arguments and the
        # Skills to legacy together (using the current runtime for the Skills) so an
        # unsupported pair is never left behind.
        plan.notes.append(
            f"The previous version does not support the {profile} profile; the server "
            "and the Skills return to legacy together."
        )
        profile = "legacy"
        skills_python = system.slot_python(slot_dir(root, state["slot"]))
    assessment = plan_codex(plan, options, state, python, profile)
    plan_skills(
        plan, options, skills_python or python, Path(state["skills_dir"]), profile
    )
    store = session_store(python, assessment.entry if assessment else None, profile)
    database, supported = _database_schema(store), _schema_of(python)
    if database is not None and supported is not None and database > supported:
        raise LifecycleError(
            f"Your session database ({store}) already uses schema {database}, which "
            f"the previous version (schema {supported}) cannot open. Rollback was "
            "stopped so no sessions are lost. Install a newer release instead."
        )
    plan.lines.append(f"Session history is kept as is: {store}")
    plan.show(out)
    confirm(options, "Roll back?")
    with Lock(root, out):
        target = Target(
            state["previous_slot"],
            previous,
            str(found["version"]),
            str(found["source_commit"]),
            state.get("repository", ""),
            False,
        )
        new_state = activate(options, plan, target, state, profile, skills_python)
        write_state(root, new_state)
    out.say(f"Rolled back to BugAtlas {target.version}. Restart Codex to use it.")
    return 0


def repair(options: Options, source: Path | None = None) -> int:
    root, out = options.root, options.out
    if source is not None:
        # An explicit bundle always reinstalls, even for the installed revision.
        return install_from(options, source, None, force=True)
    repaired: list[str] = []
    manual: list[str] = []
    try:
        state = read_state(root)
    except LifecycleError as error:
        raise LifecycleError(
            f"{error} Run the BugAtlas installer again to rebuild the record."
        ) from None
    if state is None:
        previous = detect_previous(root, None)
        out.say("BugAtlas is not installed with the BugAtlas installer.")
        for item in previous:
            out.say(f"Found {item.description}. Run the installer to migrate it.")
        return 1
    with Lock(root, out):
        repaired += [f"removed leftover {name}" for name in clean_leftovers(root, out)]
        active = slot_dir(root, state["slot"])
        python = system.slot_python(active)
        try:
            found = identity(python)
            if found.get("source_commit") != state["source_commit"]:
                raise VerificationError("unexpected revision")
        except VerificationError as error:
            out.say(f"The active version is damaged: {error}")
            if state.get("previous_slot"):
                manual.append(
                    "Run `bugatlas update --rollback` to use the previous version, or "
                    "run the installer again to reinstall this version."
                )
            else:
                manual.append(
                    "Run the BugAtlas installer again to reinstall this version."
                )
            return _repair_report(out, repaired, manual)
        pointer = root / "active"
        current = (
            pointer.read_text(encoding="utf-8").strip() if pointer.exists() else ""
        )
        if current != state["slot"]:
            system.write_atomic(root / "active", state["slot"].encode())
            repaired.append("active version pointer")
        launcher = system.launcher_path(root)
        if not launcher.exists() or launcher.read_text(
            encoding="utf-8"
        ) != system.launcher_text(root):
            system.write_atomic(launcher, system.launcher_text(root).encode())
            if not system.WINDOWS:
                launcher.chmod(0o755)
            repaired.append("command-line launcher")
        before = dict(state)
        link_launcher(options, state)
        if state != before:
            repaired.append("launcher on PATH")
        plan = Plan("Repair")
        profile = profile_choice(options, state)
        try:
            plan_skills(plan, options, python, Path(state["skills_dir"]), profile)
            if any(
                action in {"install", "update", "migrate", "retire"}
                for action in plan.skills_actions
            ):
                if profile is None:
                    _skills(python, "install", Path(state["skills_dir"]))
                else:
                    _skills(python, "install", Path(state["skills_dir"]), profile)
                repaired.append("Agent Skills")
        except LifecycleError as error:
            manual.append(str(error))
        if state.get("codex_config"):
            try:
                plan_codex(plan, options, state, python, profile)
                if plan.codex_changes:
                    assert plan.codex_path and plan.codex_after is not None
                    plan.show(out)
                    confirm(
                        options,
                        "Restore the BugAtlas entry in the Codex configuration?",
                    )
                    current = (
                        _read_exact(plan.codex_path) if plan.codex_path.exists() else ""
                    )
                    if current:
                        _backup(root, plan.codex_path, current)
                    system.write_atomic(
                        plan.codex_path, plan.codex_after.encode("utf-8")
                    )
                    repaired.append("Codex configuration")
            except LifecycleError as error:
                manual.append(str(error))
        slots = root / "slots"
        before_prune = {p.name for p in slots.iterdir()} if slots.is_dir() else set()
        prune(options, state)
        removed = before_prune - (
            {p.name for p in slots.iterdir()} if slots.is_dir() else set()
        )
        if removed:
            repaired.append(f"removed {len(removed)} unused older version(s)")
        write_state(root, state)
    return _repair_report(out, repaired, manual)


def _repair_report(out: Reporter, repaired: list[str], manual: list[str]) -> int:
    if repaired:
        out.say("Repaired: " + "; ".join(repaired))
    for item in manual:
        out.say(f"Needs your action: {item}")
    if not repaired and not manual:
        out.say("No problems found. Use `bugatlas doctor` for a full report.")
    return 1 if manual else 0


def uninstall(options: Options, from_windows_uninstaller: bool = False) -> int:
    root, out = options.root, options.out
    state = read_state(root)
    uninstaller = root / "unins000.exe"
    if system.WINDOWS and not from_windows_uninstaller and uninstaller.is_file():
        out.say("Opening the Windows uninstaller for BugAtlas...")
        subprocess.Popen([str(uninstaller)], close_fds=True)
        return 0
    leftovers = [
        path
        for path in (root / "slots", root / "active", system.launcher_path(root))
        if path.exists()
    ]
    link = system.user_bin() / "bugatlas"
    if state is None and not leftovers and not system.is_our_link(link, root):
        out.say(
            "BugAtlas is not installed by the BugAtlas installer; nothing to remove."
        )
        for item in detect_previous(root, None):
            out.say(f"Found {item.description}; it was not changed.")
        return 0
    plan = Plan("Uninstall BugAtlas")
    python = system.slot_python(slot_dir(root, state["slot"])) if state else None
    if state and state.get("codex_config"):
        path = Path(state["codex_config"])
        source = _read_exact(path) if path.exists() else ""
        try:
            assessment = codex_config.assess(source)
            if assessment.state == "managed":
                plan.codex_path, plan.codex_before = path, source
                plan.codex_after = codex_config.apply(source, None)
                plan.lines.append(
                    f"Remove the BugAtlas entry from {path} (backup first)"
                )
            elif assessment.state != "absent":
                plan.notes.append(
                    f"The BugAtlas entry in {path} was edited by hand; it is left unchanged."
                )
        except codex_config.AmbiguousConfig as error:
            plan.notes.append(f"Codex configuration left unchanged: {error}")
    if state:
        plan.lines.append(
            f"Remove BugAtlas-managed Agent Skills from {state['skills_dir']} (edited files are kept)"
        )
    plan.lines.append(
        f"Remove the program files in {root / 'slots'} and the bugatlas command"
    )
    store = (
        session_store(python, None)
        if python and python.exists()
        else "default location"
    )
    plan.lines.append(f"Keep session history: {store}")
    plan.show(out)
    confirm(options, "Uninstall?")
    problems: list[str] = []
    with Lock(root, out):
        if plan.codex_changes:
            assert plan.codex_path and plan.codex_after is not None
            _backup(root, plan.codex_path, plan.codex_before or "")
            system.write_atomic(plan.codex_path, plan.codex_after.encode("utf-8"))
            out.say("Removed the BugAtlas entry from the Codex configuration.")
        if state:
            candidates = [python] + (
                [system.slot_python(slot_dir(root, state["previous_slot"]))]
                if state.get("previous_slot")
                else []
            )
            for candidate in candidates:
                if candidate and candidate.exists():
                    try:
                        _skills(candidate, "uninstall", Path(state["skills_dir"]))
                        out.say("Removed BugAtlas-managed Agent Skills.")
                        break
                    except LifecycleError as error:
                        problems.append(str(error))
            else:
                problems.append(
                    f"Remove the BugAtlas Skills in {state['skills_dir']} yourself."
                )
            if state.get("windows_path_added") and system.WINDOWS:
                directory = str(root / "bin")
                try:
                    system.set_windows_user_path(
                        [
                            e
                            for e in system.windows_user_path()
                            if not system.same_path(e, directory)
                        ]
                    )
                except OSError as error:
                    problems.append(f"Remove {directory} from PATH ({error}).")
        if system.is_our_link(link, root):
            link.unlink()
        write_state(root, None)
        system.launcher_path(root).unlink(missing_ok=True)
        own = Path(sys.prefix).resolve()
        for slot in (
            sorted((root / "slots").iterdir()) if (root / "slots").is_dir() else []
        ):
            if own.is_relative_to(slot.resolve()) and system.WINDOWS:
                problems.append(
                    f"{slot} is in use by this command; delete it after it exits."
                )
                continue
            shutil.rmtree(slot, ignore_errors=True)
            if slot.exists():
                problems.append(
                    f"{slot} is in use (close Codex and other AI clients), then run "
                    "`bugatlas uninstall` or the uninstaller again to finish."
                )
        for empty in (root / "slots", root / "bin"):
            try:
                empty.rmdir()
            except OSError:
                pass
    for problem in problems:
        out.say(f"Needs your action: {problem}")
    out.say(
        "BugAtlas was uninstalled. Session history and configuration backups were kept."
    )
    return 1 if problems else 0
