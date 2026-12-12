"""Probe the REAL Codex host (``codex app-server``) against an installed BugAtlas.

No model turn runs and no account is used. The probe isolates everything it can:

* ``CODEX_HOME`` is a fresh temporary directory whose ``config.toml`` registers only the
  BugAtlas server under test (the user's real config is never read or written);
* BugAtlas data, session, telemetry, index and offer stores are temporary;
* Skills are installed into ``<temporary repo>/.agents/skills`` and discovered by the host
  as repo-scope Skills for that working directory.

Limit, reported in the output: the host also scans the real user-scope Skills directory
(``~/.agents/skills``), which cannot be redirected with environment variables on Windows.
Those entries are listed separately as ``user`` scope so mixed pairs are visible, and they
are never modified.

Usage::

    python host_probe_codex.py --venv <venv> --profile routine --skills routine \
        [--codex <codex executable>] [--report out.json]
"""

from __future__ import annotations

import argparse
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any


def _python(venv: Path) -> Path:
    return venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def probe(codex: str, venv: Path, profile: str, skills_profile: str) -> dict[str, Any]:
    root = Path(tempfile.mkdtemp(prefix="r6-host-"))
    try:
        home, codex_home = root / "home", root / "codexhome"
        home.mkdir()
        codex_home.mkdir()
        (root / ".git").mkdir()
        python = _python(venv)
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("BUGATLAS_", "CODEX_", "OPENAI_"))
        }
        env.update(
            HOME=str(home),
            USERPROFILE=str(home),
            CODEX_HOME=str(codex_home),
            BUGATLAS_DATA_DIR=str(root / "data"),
            BUGATLAS_CONFIG_DIR=str(root / "cfg"),
            BUGATLAS_CACHE_DIR=str(root / "cache"),
            BUGATLAS_LOGS_DIR=str(root / "logs"),
        )
        args = [
            "-I",
            "-m",
            "bugatlas",
            "mcp",
            "serve",
            "--tool-profile",
            profile,
            "--session-store",
            str(root / "s.db"),
            "--telemetry-store",
            str(root / "t.db"),
            "--index",
            str(root / "i.db"),
            "--offer-store",
            str(root / "o.db"),
        ]
        (codex_home / "config.toml").write_text(
            f"[mcp_servers.bugatlas]\ncommand = {json.dumps(str(python))}\n"
            f"args = {json.dumps(args)}\n",
            encoding="utf-8",
        )
        destination = root / ".agents" / "skills"
        install = subprocess.run(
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
                "--profile",
                skills_profile,
            ],
            env=env,
            capture_output=True,
            text=True,
            cwd=root,
            check=False,
        )
        process = subprocess.Popen(
            [codex, "app-server"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=env,
            cwd=root,
            text=True,
            encoding="utf-8",
        )
        lines: queue.Queue[str] = queue.Queue()

        def pump() -> None:
            assert process.stdout is not None
            for line in process.stdout:
                lines.put(line)

        threading.Thread(target=pump, daemon=True).start()

        def send(message: dict[str, Any]) -> None:
            assert process.stdin is not None
            process.stdin.write(json.dumps(message) + "\n")
            process.stdin.flush()

        def rpc(
            ident: int, method: str, params: dict[str, Any], wait: int = 90
        ) -> dict[str, Any]:
            send({"jsonrpc": "2.0", "id": ident, "method": method, "params": params})
            deadline = time.time() + wait
            while time.time() < deadline:
                try:
                    raw = lines.get(timeout=1)
                except queue.Empty:
                    continue
                try:
                    message = json.loads(raw)
                except ValueError:
                    continue
                if message.get("id") == ident:
                    return message  # type: ignore[no-any-return]
            return {"timeout": True}

        try:
            init = rpc(
                1, "initialize", {"clientInfo": {"name": "r6-probe", "version": "0"}}
            )
            send({"jsonrpc": "2.0", "method": "initialized"})
            listed = rpc(2, "skills/list", {"cwds": [str(root)], "forceReload": True})
            servers = rpc(3, "mcpServerStatus/list", {"detail": "toolsAndAuthOnly"})
            thread = rpc(4, "thread/start", {"cwd": str(root)})
            thread_id = ((thread.get("result") or {}).get("thread") or {}).get("id")
            catalog: dict[str, Any] = {}
            if thread_id:
                called = rpc(
                    5,
                    "mcpServer/tool/call",
                    {
                        "server": "bugatlas",
                        "threadId": thread_id,
                        "tool": "get_catalog_info",
                        "arguments": {},
                    },
                )
                structured = (called.get("result") or {}).get("structuredContent") or {}
                catalog = {
                    key: structured.get(key)
                    for key in ("source_revision", "tool_profile", "contract")
                }
        finally:
            process.terminate()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
        skills: dict[str, list[str]] = {}
        for entry in (listed.get("result") or {}).get("data", []):
            for skill in entry.get("skills", []):
                skills.setdefault(skill["scope"], []).append(skill["name"])
        tools = sorted(
            tool
            for server in (servers.get("result") or {}).get("data", [])
            if server.get("name") == "bugatlas"
            for tool in server.get("tools", {})
        )
        return {
            "host": (init.get("result") or {}).get("userAgent"),
            "server_profile_requested": profile,
            "skills_profile_installed": skills_profile,
            "skills_install_returncode": install.returncode,
            "skills_seen_by_host": {
                scope: sorted(names) for scope, names in skills.items()
            },
            "mcp_tools_seen_by_host": tools,
            "catalog_via_host": catalog,
        }
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--venv", type=Path, required=True)
    parser.add_argument(
        "--profile", choices=("legacy", "routine", "full"), required=True
    )
    parser.add_argument("--skills", choices=("legacy", "routine"), required=True)
    parser.add_argument("--codex", default=shutil.which("codex") or "codex")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    result = probe(args.codex, args.venv, args.profile, args.skills)
    text = json.dumps(result, indent=2, ensure_ascii=False)
    print(text)
    if args.report:
        args.report.write_text(text + "\n", encoding="utf-8")
    return 0 if result["catalog_via_host"].get("tool_profile") == args.profile else 1


if __name__ == "__main__":
    sys.exit(main())
