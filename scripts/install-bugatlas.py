"""Guided user-level BugAtlas installer for Linux and Windows (Python 3.12+)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import venv
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

BEGIN = "# BEGIN BugAtlas installer\n"
END = "# END BugAtlas installer\n"
PROBE = """
import asyncio, os, sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def probe():
    args = ["mcp", "serve"]
    env = {key: value for key, value in os.environ.items()
           if key.startswith(("BUGATLAS_", "XDG_"))}
    if len(sys.argv) == 3:
        root = Path(sys.argv[2])
        args += ["--index", str(root / "knowledge.sqlite3"),
                 "--session-store", str(root / "sessions.sqlite3"),
                 "--telemetry-store", str(root / "telemetry.sqlite3")]
    params = StdioServerParameters(command=sys.argv[1], args=args, env=env)
    async with stdio_client(params) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            names = {item.name for item in (await session.list_tools()).tools}
            assert {"start_exploration", "explore_next", "record_outcomes", "finish_exploration"} <= names

try:
    asyncio.run(probe())
except Exception:
    sys.exit("BugAtlas MCP STDIO handshake failed. Check server startup messages and paths above.")
"""


def checked_artifact(wheel: Path, checksum: str) -> dict[str, str]:
    if not wheel.name.startswith("bugatlas-") or wheel.suffix != ".whl":
        raise ValueError("Supply the approved BugAtlas wheel.")
    with wheel.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != checksum.lower():
            raise ValueError("Wheel checksum differs from the approved SHA-256.")
    with zipfile.ZipFile(wheel) as archive:
        metadata = json.loads(archive.read("bugatlas/_build.json"))
    if (
        not isinstance(metadata, dict)
        or not isinstance(metadata.get("version"), str)
        or not isinstance(metadata.get("source_commit"), str)
        or not re.fullmatch(r"[0-9a-f]{40}", metadata["source_commit"])
        or wheel.name.split("-")[1] != metadata["version"]
    ):
        raise ValueError("Wheel has invalid version or source-commit metadata.")
    return {"version": metadata["version"], "source_commit": metadata["source_commit"]}


def write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
    try:
        temporary.write_bytes(data)
        if path.exists():
            shutil.copymode(path, temporary)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def preflight(path: Path) -> None:
    if path.is_symlink():
        raise ValueError(f"Use a real managed path instead of a symlink: {path}")
    parent = path
    while not parent.exists():
        parent = parent.parent
    if not os.access(parent, os.W_OK):
        raise PermissionError(f"Current installer process cannot write to {parent}")


def tools_in(slot: Path) -> tuple[Path, Path]:
    if os.name == "nt":
        return slot / "Scripts/python.exe", slot / "Scripts/bugatlas.exe"
    return slot / "bin/python", slot / "bin/bugatlas"


def read_state(root: Path) -> dict[str, Any]:
    path = root / "installation.json"
    if not path.exists():
        return {}
    state = json.loads(path.read_text(encoding="utf-8"))
    slot = state.get("slot")
    if not isinstance(slot, str) or not re.fullmatch(r"venv-[a-zA-Z0-9_\-]+", slot):
        raise ValueError(
            "Managed installation manifest has an invalid environment name."
        )
    if (root / slot).is_symlink():
        raise ValueError("Managed package environment is a symlink.")
    return state


def config_change(source: bytes, old: Path | None, new: Path | None) -> bytes:
    original = source.decode("utf-8")
    parsed = tomllib.loads(original)
    servers = parsed.get("mcp_servers", {})
    expected_old = (
        {"command": old.as_posix(), "args": ["mcp", "serve"]} if old else None
    )
    managed = servers.get("bugatlas") if isinstance(servers, dict) else None
    if managed is not None and (old is None or managed != expected_old):
        raise ValueError(
            "Existing Codex BugAtlas entry is unmanaged or edited. Resolve ownership in config.toml before retrying."
        )
    newline = "\r\n" if "\r\n" in original else "\n"
    start, end = BEGIN.replace("\n", newline), END.replace("\n", newline)
    if managed is not None:
        expected = block(old).replace("\n", newline) if old else ""
        if original.count(expected) != 1:
            raise ValueError("Managed Codex entry has moved or was modified.")
        original = original.replace(expected, "", 1)
    elif start in original or end in original:
        raise ValueError("Codex config contains an incomplete BugAtlas section.")
    if new is None:
        return original.encode("utf-8")
    if original and not original.endswith(("\r", "\n")):
        original += newline
    changed = original + block(new).replace("\n", newline)
    updated = tomllib.loads(changed)
    if updated["mcp_servers"]["bugatlas"] != {
        "command": new.as_posix(),
        "args": ["mcp", "serve"],
    }:
        raise ValueError("Could not validate the merged Codex MCP configuration.")
    return changed.encode("utf-8")


def block(executable: Path) -> str:
    return (
        BEGIN
        + "[mcp_servers.bugatlas]\n"
        + f"command = {json.dumps(executable.as_posix(), ensure_ascii=False)}\n"
        + 'args = ["mcp", "serve"]\n'
        + END
    )


def run(*arguments: str | Path, timeout: int = 240) -> None:
    try:
        subprocess.run(
            [str(argument) for argument in arguments], check=True, timeout=timeout
        )
    except subprocess.CalledProcessError as error:
        raise RuntimeError(
            f"{Path(arguments[0]).name} returned exit status {error.returncode}."
        ) from None


def skills(executable: Path, action: str, destination: Path, *flags: str) -> None:
    run(
        executable,
        "skills",
        action,
        "--client",
        "codex",
        "--destination",
        destination,
        *flags,
    )


def diagnose(root: Path, state: dict[str, Any], config: Path) -> int:
    print(f"Installer process: {sys.executable} ({sys.platform})")
    print(
        "Detection (configuration directories, executable or prior install): "
        + ", ".join(
            name
            for name, present in (
                ("Codex", config.parent.is_dir() or bool(shutil.which("codex"))),
                (
                    "Claude Code",
                    (Path.home() / ".claude").is_dir() or bool(shutil.which("claude")),
                ),
                (
                    "Cursor",
                    (Path.home() / ".cursor").is_dir() or bool(shutil.which("cursor")),
                ),
            )
            if present
        )
    )
    if not state:
        print("Managed package: missing. Install an approved, verified wheel.")
        return 1
    print(f"Managed package claim: {state['version']} at {state['source_commit']}")
    python, executable = tools_in(root / state["slot"])
    cli = subprocess.run(
        [str(executable), "doctor", "--format", "json"], check=False, timeout=30
    )
    if state.get("config"):
        try:
            current = config.read_bytes()
            config_change(current, executable, None)
            if BEGIN.encode() not in current.replace(b"\r\n", b"\n"):
                raise ValueError("managed MCP entry is missing")
            print("Codex MCP configuration: managed entry found.")
        except (OSError, ValueError):
            print(
                "Codex MCP configuration: missing or changed. Review it before repairing."
            )
    print("STDIO probe launches a separate process with the installer environment.")
    mcp = subprocess.run(
        [str(python), "-c", PROBE, str(executable)], check=False, timeout=30
    )
    print(
        f"Local MCP protocol and tool discovery: {'passed' if mcp.returncode == 0 else 'failed'}"
    )
    print(
        "Actual client discovery and persistence: unverified. From the client, reload configuration, list BugAtlas tools, and start/resume an approved fictional session."
    )
    return int(bool(cli.returncode or mcp.returncode))


def backup_config(path: Path, source: bytes, root: Path) -> None:
    if not path.exists():
        return
    backups = root / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        prefix="codex-config-", suffix=".toml", dir=backups, delete=False
    ) as stream:
        stream.write(source)
        print(f"Codex config backup: {stream.name}", flush=True)


def execute(args: argparse.Namespace) -> int:
    if sys.platform not in {"linux", "win32"} or sys.version_info < (3, 12):
        raise ValueError(
            "The guided installer requires Linux or Windows and Python 3.12 or newer."
        )
    root = args.root.expanduser().absolute()
    if root == Path.home() or root == Path(root.anchor) or root.is_symlink():
        raise ValueError(
            "Choose a dedicated, real directory for managed BugAtlas files."
        )
    state = read_state(root)
    codex_home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
    config = (
        Path(state.get("config") or args.codex_config or codex_home / "config.toml")
        .expanduser()
        .absolute()
    )
    if args.action == "diagnose":
        return diagnose(root, state, config)
    destination = (
        Path(state.get("skills") or args.skills or Path.home() / ".agents/skills")
        .expanduser()
        .absolute()
    )
    if not state and args.action in {"update", "repair", "uninstall"}:
        if args.action == "uninstall":
            print("No managed installation to remove.")
            return 0
        raise ValueError("Run install first with an approved wheel.")
    old_slot = root / state["slot"] if state else None
    old_executable = tools_in(old_slot)[1] if old_slot else None
    configure = args.configure_codex or bool(state.get("config"))
    original_config = b""
    if configure:
        preflight(config)
        original_config = config.read_bytes() if config.exists() else b""
        config_change(
            original_config, old_executable if state.get("config") else None, None
        )
    preflight(root)
    preflight(destination)
    metadata = None
    if args.action != "uninstall":
        if not args.wheel or not args.sha256:
            raise ValueError(
                "Supply --wheel and --sha256 from the approved private distribution channel."
            )
        metadata = checked_artifact(args.wheel, args.sha256)
        if state and args.action == "install":
            if state.get("sha256") == args.sha256.lower() and configure == bool(
                state.get("config")
            ):
                print(
                    "The approved wheel is already installed. Use diagnose or repair to check its health."
                )
                return 0
            raise ValueError(
                "A managed installation already exists. Use update or repair."
            )
        if args.action == "repair" and state.get("sha256") != args.sha256.lower():
            raise ValueError(
                "Repair requires the installed artifact. Use update for a different wheel."
            )
    print(f"{args.action.title()} BugAtlas in {root}")
    if metadata:
        print(
            f"Package: {metadata['version']} at source commit {metadata['source_commit']}"
        )
    print(f"Managed Skills: {destination}")
    print(
        f"Codex MCP config: {config}" if configure else "Codex MCP config: manual setup"
    )
    if args.dry_run:
        return 0
    if not args.yes and (
        not sys.stdin.isatty()
        or input("Apply these changes? [y/N] ").strip().lower() != "y"
    ):
        print("No changes applied.")
        return 1

    root.mkdir(parents=True, exist_ok=True)
    lock = root / ".installing"
    try:
        lock.mkdir()
    except FileExistsError as error:
        raise ValueError(
            f"Installer lock exists at {lock}. Check for an active installer or interrupted setup before removing the empty lock directory."
        ) from error
    slot: Path | None = None
    config_applied = False
    skills_applied = False
    new_config = original_config
    try:
        if (
            configure
            and (config.read_bytes() if config.exists() else b"") != original_config
        ):
            raise ValueError(
                "Codex configuration changed after preview. Review the current file and retry."
            )
        if args.action == "uninstall":
            assert old_executable is not None and old_slot is not None
            skills(old_executable, "uninstall", destination, "--dry-run")
            if configure:
                new_config = config_change(original_config, old_executable, None)
        else:
            assert args.wheel and metadata and args.sha256
            slot = Path(tempfile.mkdtemp(prefix="venv-", dir=root))
            python, executable = tools_in(slot)
            # Recheck the exact wheel copy pip will consume.
            with tempfile.TemporaryDirectory(
                prefix="bugatlas-wheel-", dir=root
            ) as directory:
                staged = Path(directory) / args.wheel.name
                shutil.copyfile(args.wheel, staged)
                checked_artifact(staged, args.sha256)
                venv.EnvBuilder(with_pip=True).create(slot)
                pip = [python, "-m", "pip", "--disable-pip-version-check", "install"]
                if args.wheelhouse:
                    pip += ["--no-index", "--find-links", args.wheelhouse.resolve()]
                run(*pip, staged)
            run(python, "-m", "pip", "check")
            with tempfile.TemporaryDirectory(
                prefix="bugatlas-probe-", dir=root
            ) as probe:
                run(python, "-c", PROBE, executable, probe, timeout=30)
            skills(executable, "install", destination, "--dry-run")
            if configure:
                new_config = config_change(
                    original_config,
                    old_executable if state.get("config") else None,
                    executable,
                )
        if configure and new_config != original_config:
            if (config.read_bytes() if config.exists() else b"") != original_config:
                raise ValueError("Codex configuration changed while setup was running.")
            backup_config(config, original_config, root)
            write_atomic(config, new_config)
            config_applied = True
        if args.action == "uninstall":
            assert old_executable is not None
            skills(old_executable, "uninstall", destination)
            skills_applied = True
            (root / "installation.json").unlink()
        else:
            skills(executable, "install", destination)
            skills_applied = True
            state = {
                **metadata,
                "sha256": args.sha256.lower(),
                "slot": slot.name,
                "skills": str(destination),
                "config": str(config) if configure else None,
                "installed_at": datetime.now(UTC).isoformat(),
            }
            write_atomic(
                root / "installation.json",
                (json.dumps(state, indent=2) + "\n").encode(),
            )
    except Exception:
        safe_to_remove = not config_applied
        if skills_applied:
            try:
                if args.action == "uninstall" or old_executable is not None:
                    assert old_executable is not None
                    skills(old_executable, "install", destination)
                else:
                    assert slot is not None
                    skills(executable, "uninstall", destination)
            except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
                safe_to_remove = False
                print(
                    "Could not restore managed Skills automatically; preserve the package environment and inspect the managed Skill directories.",
                    file=sys.stderr,
                )
        if config_applied:
            try:
                if config.read_bytes() == new_config:
                    write_atomic(config, original_config)
                    safe_to_remove = True
            except OSError:
                print(
                    "Could not restore Codex config automatically; preserve the backup and inspect the active entry.",
                    file=sys.stderr,
                )
        if slot is not None and safe_to_remove:
            shutil.rmtree(slot, ignore_errors=True)
        print(
            "Setup did not complete. Inspect the reported operation, managed Skills and any backup, then rerun install or repair with the approved artifact.",
            file=sys.stderr,
        )
        raise
    finally:
        lock.rmdir()
    if old_slot is not None:
        try:
            shutil.rmtree(old_slot)
        except OSError:
            print(
                f"Prior package environment remains at {old_slot}; close clients using it before removing it."
            )
    if args.action != "uninstall":
        print(f'Codex STDIO command: "{executable}" mcp serve')
        print(
            "Restart Codex and verify live tool discovery and session persistence from the client."
        )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=("install", "update", "repair", "diagnose", "uninstall")
    )
    parser.add_argument(
        "--root", type=Path, default=Path.home() / ".bugatlas" / "installation"
    )
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--sha256")
    parser.add_argument(
        "--wheelhouse",
        type=Path,
        help="Approved offline runtime dependency wheel directory",
    )
    parser.add_argument(
        "--skills",
        type=Path,
        help="Override the Codex skill directory on first install",
    )
    parser.add_argument(
        "--codex-config",
        type=Path,
        help="Override the Codex configuration path on first install",
    )
    parser.add_argument("--configure-codex", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Explicitly authorize the displayed changes for scripting",
    )
    try:
        return execute(parser.parse_args())
    except (
        OSError,
        ValueError,
        KeyError,
        RuntimeError,
        subprocess.SubprocessError,
        zipfile.BadZipFile,
    ) as error:
        print(f"BugAtlas setup: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
