"""Ownership-checked edits of the BugAtlas entry in Codex ``config.toml``.

Every change is verified by parsing the result: all keys except
``mcp_servers.bugatlas`` must be unchanged and that entry must equal the
intended value. Anything that cannot be proven this way is reported as
ambiguous and left untouched.
"""

from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path, PurePath, PureWindowsPath
from typing import Any

BEGIN = "# BEGIN BugAtlas installer"
END = "# END BugAtlas installer"
SERVER = "bugatlas"
MODULE_ARGS = ["-I", "-m", "bugatlas", "mcp", "serve"]
_HEADER = re.compile(r"^[ \t]*\[\[?[ \t]*([^\]]*?)[ \t]*\]\]?[ \t]*(#.*)?$")
_OWN_HEADER = re.compile(
    r'^(mcp_servers)[ \t]*\.[ \t]*("bugatlas"|bugatlas)([ \t]*\..*)?$'
)


class AmbiguousConfig(ValueError):
    """The configuration cannot be changed safely without a human decision."""


@dataclass(frozen=True)
class Launch:
    """A recognized BugAtlas MCP launch command."""

    origin: str
    server_args: list[str]
    checkout: str | None = None


@dataclass
class Assessment:
    state: str  # absent | managed | unmanaged | foreign
    entry: dict[str, Any] | None
    launch: Launch | None
    other_entries: list[str] = field(default_factory=list)
    detail: str = ""


def _base(command: str) -> str:
    name = PureWindowsPath(command).name if "\\" in command else PurePath(command).name
    name = name.lower()
    for suffix in (".exe", ".cmd", ".bat"):
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return name


def _after_serve(args: list[str], start: int) -> list[str] | None:
    if args[start : start + 2] != ["mcp", "serve"]:
        return None
    return args[start + 2 :]


def recognize(entry: object) -> Launch | None:
    """Return how an MCP entry launches BugAtlas, or ``None``."""
    if not isinstance(entry, dict):
        return None
    command = entry.get("command")
    args = entry.get("args", [])
    if not isinstance(command, str) or not isinstance(args, list):
        return None
    if not all(isinstance(item, str) for item in args):
        return None
    base = _base(command)
    normalized = command.replace("\\", "/").lower()
    if base == "bugatlas":
        tail = _after_serve(args, 0)
        if tail is None:
            return None
        origin = "uv-tool" if "/uv/tools/bugatlas/" in normalized else "executable"
        if re.search(r"/venv-[^/]+/(bin|scripts)/bugatlas(\.exe)?$", normalized):
            origin = "managed-09.7"
        return Launch(origin, tail)
    if base == "uvx":
        for index, item in enumerate(args):
            if item == "bugatlas" or item.startswith("bugatlas"):
                tail = _after_serve(args, index + 1)
                if tail is not None:
                    return Launch("uvx", tail)
        return None
    if base == "uv":
        if "run" not in args:
            return None
        for index, item in enumerate(args):
            if item == "bugatlas":
                tail = _after_serve(args, index + 1)
                if tail is None:
                    continue
                checkout = None
                for flag in ("--directory", "--project"):
                    if flag in args[:index]:
                        position = args.index(flag)
                        if position + 1 < len(args):
                            checkout = args[position + 1]
                cwd = entry.get("cwd")
                if checkout is None and isinstance(cwd, str):
                    checkout = cwd
                return Launch("source-checkout", tail, checkout)
        return None
    if base.startswith(("python", "py")):
        position = 0
        while position < len(args) and args[position] in {"-I", "-E", "-s", "-u"}:
            position += 1
        if args[position : position + 2] == ["-m", "bugatlas"]:
            tail = _after_serve(args, position + 2)
            if tail is not None:
                origin = "managed" if "/slots/" in normalized else "python-module"
                return Launch(origin, tail)
    return None


def assess(source: str) -> Assessment:
    """Classify the BugAtlas entry of a Codex configuration document."""
    parsed = _parse(source)
    servers = parsed.get("mcp_servers", {})
    if not isinstance(servers, dict):
        raise AmbiguousConfig(
            "`mcp_servers` in the Codex configuration is not a table."
        )
    others = sorted(
        name
        for name, entry in servers.items()
        if name != SERVER and recognize(entry) is not None
    )
    entry = servers.get(SERVER)
    marked = _marked_span(source) is not None
    if entry is None:
        if marked:
            raise AmbiguousConfig(
                "The Codex configuration contains BugAtlas installer markers without an entry."
            )
        return Assessment("absent", None, None, others)
    if not isinstance(entry, dict):
        raise AmbiguousConfig("`mcp_servers.bugatlas` is not a table.")
    launch = recognize(entry)
    if launch is None:
        command = entry.get("command")
        return Assessment(
            "foreign",
            entry,
            None,
            others,
            f"The Codex entry `mcp_servers.bugatlas` runs {command!r}, which is not a "
            "recognized BugAtlas launch. It was left unchanged.",
        )
    return Assessment("managed" if marked else "unmanaged", entry, launch, others)


def strip_tool_profile(args: list[str]) -> list[str]:
    """Remove every ``--tool-profile`` setting from server arguments."""
    kept: list[str] = []
    skip = False
    for item in args:
        if skip:
            skip = False
        elif item == "--tool-profile":
            skip = True
        elif not item.startswith("--tool-profile="):
            kept.append(item)
    return kept


def tool_profile_of(args: list[str]) -> str | None:
    """The ``--tool-profile`` value in server arguments, if any."""
    for index, item in enumerate(args):
        if item == "--tool-profile" and index + 1 < len(args):
            return args[index + 1]
        if item.startswith("--tool-profile="):
            return item.split("=", 1)[1]
    return None


def desired_entry(
    python: Path,
    current: dict[str, Any] | None,
    launch: Launch | None,
    tool_profile: str | None = None,
) -> dict[str, Any]:
    """Build the managed entry, preserving settings and explicit overrides.

    ``tool_profile`` is ``None`` to keep whatever the server arguments already say.
    ``"routine"`` writes ``--tool-profile routine``; ``"legacy"`` removes the setting
    (``legacy`` is the server default), which is also how the change is undone.
    """
    preserved: dict[str, Any] = {}
    if current is not None:
        for key, value in current.items():
            if key in {"command", "args"}:
                continue
            if (
                key == "cwd"
                and launch is not None
                and launch.origin == "source-checkout"
            ):
                continue
            preserved[key] = value
    extra = list(launch.server_args) if launch is not None else []
    if tool_profile is not None:
        extra = strip_tool_profile(extra)
        if tool_profile != "legacy":
            extra += ["--tool-profile", tool_profile]
    return {
        "command": python.as_posix(),
        "args": [*MODULE_ARGS, *extra],
        **preserved,
    }


def apply(source: str, new_entry: dict[str, Any] | None) -> str:
    """Return ``source`` with the BugAtlas entry replaced (or removed when ``None``).

    The result is verified; ``AmbiguousConfig`` is raised when the edit cannot be
    proven to change only the BugAtlas entry.
    """
    original = _parse(source)
    newline = "\r\n" if "\r\n" in source else "\n"
    text = _remove_entry(source)
    if new_entry is not None:
        block = render(new_entry).replace("\n", newline)
        if text and not text.endswith(("\n", "\r")):
            text += newline
        if text and not text.endswith(newline * 2):
            text += newline
        text += block
    _verify(original, text, new_entry)
    return text


def render(entry: dict[str, Any]) -> str:
    """Render the managed TOML block for one entry."""
    scalars: list[str] = []
    tables: list[tuple[str, dict[str, Any]]] = []
    ordered = [
        "command",
        "args",
        *sorted(k for k in entry if k not in {"command", "args"}),
    ]
    for key in ordered:
        value = entry[key]
        if isinstance(value, dict):
            tables.append((key, value))
        else:
            scalars.append(f"{_key(key)} = {_value(value)}")
    lines = [BEGIN, f"[mcp_servers.{SERVER}]", *scalars]
    for name, table in tables:
        lines.append("")
        lines.append(f"[mcp_servers.{SERVER}.{_key(name)}]")
        for key in sorted(table):
            if isinstance(table[key], dict):
                raise AmbiguousConfig(
                    f"The BugAtlas entry has a nested table `{name}.{key}` that cannot be migrated safely."
                )
            lines.append(f"{_key(key)} = {_value(table[key])}")
    lines.append(END)
    return "\n".join(lines) + "\n"


def _key(key: str) -> str:
    return key if re.fullmatch(r"[A-Za-z0-9_-]+", key) else json.dumps(key)


def _value(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | float):
        return repr(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list) and all(
        isinstance(item, str | int | float | bool) for item in value
    ):
        return "[" + ", ".join(_value(item) for item in value) + "]"
    raise AmbiguousConfig(
        f"The BugAtlas entry contains a value of type {type(value).__name__} that cannot be migrated safely."
    )


def _parse(source: str) -> dict[str, Any]:
    try:
        return tomllib.loads(source)
    except tomllib.TOMLDecodeError as error:
        raise AmbiguousConfig(
            f"The Codex configuration is not valid TOML: {error}"
        ) from None


def _marked_span(source: str) -> tuple[int, int] | None:
    lines = source.splitlines(keepends=True)
    begins = [i for i, line in enumerate(lines) if line.strip() == BEGIN]
    ends = [i for i, line in enumerate(lines) if line.strip() == END]
    if not begins and not ends:
        return None
    if len(begins) != 1 or len(ends) != 1 or begins[0] > ends[0]:
        raise AmbiguousConfig(
            "The Codex configuration has incomplete or repeated BugAtlas installer markers."
        )
    return begins[0], ends[0]


def _remove_entry(source: str) -> str:
    lines = source.splitlines(keepends=True)
    span = _marked_span(source)
    if span is not None:
        start, end = span
        del lines[start : end + 1]
        return _tidy("".join(lines))
    keep: list[str] = []
    inside = False
    for line in lines:
        match = _HEADER.match(line.rstrip("\r\n"))
        if match:
            inside = bool(_OWN_HEADER.match(match.group(1)))
        if not inside:
            keep.append(line)
    return _tidy("".join(keep))


def _tidy(text: str) -> str:
    return (
        re.sub(r"(\r?\n){3,}$", lambda m: m.group(1) * 2, text) if text.strip() else ""
    )


def _without(parsed: dict[str, Any]) -> dict[str, Any]:
    copy = dict(parsed)
    servers = copy.get("mcp_servers")
    if isinstance(servers, dict):
        servers = {k: v for k, v in servers.items() if k != SERVER}
        if servers:
            copy["mcp_servers"] = servers
        else:
            copy.pop("mcp_servers")
    return copy


def _verify(original: dict[str, Any], text: str, entry: dict[str, Any] | None) -> None:
    try:
        updated = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        raise AmbiguousConfig(
            "The BugAtlas entry is defined in a form (inline or dotted keys) that cannot be "
            "edited safely. Move it to its own [mcp_servers.bugatlas] table or remove it."
        ) from None
    if _without(updated) != _without(original):
        raise AmbiguousConfig(
            "Editing the BugAtlas entry would also change other settings, so nothing was "
            "changed. Move the entry to its own [mcp_servers.bugatlas] table and retry."
        )
    servers = updated.get("mcp_servers", {})
    actual = servers.get(SERVER) if isinstance(servers, dict) else None
    if actual != entry:
        raise AmbiguousConfig(
            "The updated BugAtlas entry did not match the intended value; nothing was changed."
        )
