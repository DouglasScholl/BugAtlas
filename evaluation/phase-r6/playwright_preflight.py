"""Model-free preflight: Playwright MCP + BugAtlas in an isolated real Codex host.

Runs no model turn and uses no account. Serves a fictional fixture page on 127.0.0.1,
starts ``codex app-server`` with a temporary ``CODEX_HOME`` that registers only BugAtlas
(routine profile, temporary stores) and the already cached ``@playwright/mcp`` limited to
the fixture origin, then calls the Playwright tools through the host. Reports what the host
discovers (Skills, MCP tools) and whether the browser interaction works.
"""

from __future__ import annotations

import argparse
import importlib.util as _iu
import json
import os
import queue
import shutil
import subprocess
import tempfile
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

_spec = _iu.spec_from_file_location(
    "gw", Path(__file__).with_name("real_agent_gate_web.py")
)
_gw = _iu.module_from_spec(_spec)  # type: ignore[arg-type]
_spec.loader.exec_module(_gw)  # type: ignore[union-attr]
PAGE = _gw.PAGE


def page_flow(call: Any) -> dict[str, Any]:
    """Drive the real fixture: select a status, apply, go to page 2, read the text."""
    import re

    def snap(i: int) -> str:
        return call(i, "browser_snapshot", {}).replace("\\n", "\n")

    def ref(text: str, label: str) -> str | None:
        m = re.search(label + r"[^\n]*?\[ref=(e\d+)\]", text)
        return m.group(1) if m else None

    text = snap(20)
    out: dict[str, Any] = {
        "controls": {
            k: ref(text, k) for k in ("Status", "Apply filter", "Next page", "Create")
        }
    }
    if all(out["controls"].values()):
        call(
            21,
            "browser_select_option",
            {
                "element": "Status",
                "target": out["controls"]["Status"],
                "values": ["Draft"],
            },
        )
        call(
            22,
            "browser_click",
            {"element": "Apply filter", "target": out["controls"]["Apply filter"]},
        )
        out["after_filter"] = "filter Draft" in snap(23)
        call(
            24,
            "browser_click",
            {"element": "Next page", "target": out["controls"]["Next page"]},
        )
        out["after_next"] = "Page 2, filter Draft, 10 rows" in snap(25)
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--venv", type=Path, required=True)
    parser.add_argument("--codex", required=True)
    parser.add_argument("--chrome", required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    root = Path(tempfile.mkdtemp(prefix="r6-pw-"))
    web = root / "web"
    web.mkdir()
    (web / "index.html").write_text(PAGE, encoding="utf-8")
    handler = partial(SimpleHTTPRequestHandler, directory=str(web))
    handler.log_message = lambda *a, **k: None  # type: ignore[attr-defined]
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    origin = f"http://127.0.0.1:{server.server_address[1]}"
    other = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=other.serve_forever, daemon=True).start()
    other_origin = f"http://127.0.0.1:{other.server_address[1]}"
    python = args.venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    home, codex_home = root / "home", root / "codexhome"
    home.mkdir()
    codex_home.mkdir()
    (root / ".git").mkdir()
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("BUGATLAS_", "CODEX_", "OPENAI_"))
    }
    env.update(
        CODEX_HOME=str(codex_home),
        BUGATLAS_DATA_DIR=str(root / "data"),
        BUGATLAS_CONFIG_DIR=str(root / "cfg"),
    )
    legacy = (
        "bug-discovery",
        "bug-investigation",
        "bug-reporting",
        "context-analysis",
        "edge-case-analysis",
        "exploratory-testing",
    )
    user_skills = Path.home() / ".agents" / "skills"
    serve = [
        "-I",
        "-m",
        "bugatlas",
        "mcp",
        "serve",
        "--tool-profile",
        "routine",
        "--session-store",
        str(root / "s.db"),
        "--telemetry-store",
        str(root / "t.db"),
        "--index",
        str(root / "i.db"),
        "--offer-store",
        str(root / "o.db"),
    ]
    ALLOWED = [
        "browser_navigate",
        "browser_snapshot",
        "browser_click",
        "browser_select_option",
        "browser_type",
        "browser_fill_form",
        "browser_wait_for",
        "browser_navigate_back",
        "browser_press_key",
    ]
    pw = [
        "--no-install",
        "@playwright/mcp",
        "--isolated",
        "--headless",
        "--allowed-origins",
        origin,
        "--executable-path",
        args.chrome,
    ]
    executable = shutil.which("playwright-mcp")
    if executable:
        pw = pw[2:]
    config = (
        f"[mcp_servers.bugatlas]\ncommand = {json.dumps(str(python))}\nargs = {json.dumps(serve)}\n"
        f"[mcp_servers.playwright]\ncommand = {json.dumps(executable or 'npx')}\nargs = {json.dumps(pw)}\nenabled_tools = {json.dumps(ALLOWED)}\n"
        "[features]\nshell_tool = false\nunified_exec = false\n"
    )
    for name in legacy:
        config += f"[[skills.config]]\npath = '{user_skills / name / 'SKILL.md'}'\nenabled = false\n"
    (codex_home / "config.toml").write_text(config, encoding="utf-8")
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
            str(root / ".agents" / "skills"),
            "--profile",
            "routine",
        ],
        env=env,
        capture_output=True,
        text=True,
        cwd=root,
        check=False,
    )
    proc = subprocess.Popen(
        [args.codex, "app-server"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env=env,
        cwd=root,
        text=True,
        encoding="utf-8",
    )
    lines: queue.Queue[str] = queue.Queue()
    threading.Thread(
        target=lambda: [lines.put(x) for x in proc.stdout], daemon=True
    ).start()  # type: ignore[union-attr]

    def send(m: dict[str, Any]) -> None:
        proc.stdin.write(json.dumps(m) + "\n")  # type: ignore[union-attr]
        proc.stdin.flush()  # type: ignore[union-attr]

    def rpc(
        i: int, method: str, params: dict[str, Any], wait: int = 120
    ) -> dict[str, Any]:
        send({"jsonrpc": "2.0", "id": i, "method": method, "params": params})
        end = time.time() + wait
        while time.time() < end:
            try:
                msg = json.loads(lines.get(timeout=1))
            except (queue.Empty, ValueError):
                continue
            if msg.get("id") == i:
                return msg  # type: ignore[no-any-return]
        return {"timeout": True}

    report: dict[str, Any] = {
        "origin_pattern": "127.0.0.1 (random port)",
        "skills_install_rc": install.returncode,
    }
    try:
        rpc(1, "initialize", {"clientInfo": {"name": "pw-preflight", "version": "0"}})
        send({"jsonrpc": "2.0", "method": "initialized"})
        listed = rpc(2, "skills/list", {"cwds": [str(root)], "forceReload": True})
        skills = {}
        for entry in (listed.get("result") or {}).get("data", []):
            for s in entry.get("skills", []):
                skills.setdefault(s["scope"], []).append((s["name"], s.get("enabled")))
        report["skills"] = skills
        status = rpc(3, "mcpServerStatus/list", {"detail": "toolsAndAuthOnly"})
        report["mcp_tools"] = {
            s["name"]: sorted(s.get("tools", {}))
            for s in (status.get("result") or {}).get("data", [])
        }
        thread = rpc(4, "thread/start", {"cwd": str(root)})
        tid = ((thread.get("result") or {}).get("thread") or {}).get("id")
        report["thread"] = bool(tid)

        def call(i: int, tool: str, arguments: dict[str, Any]) -> str:
            r = rpc(
                i,
                "mcpServer/tool/call",
                {
                    "server": "playwright",
                    "threadId": tid,
                    "tool": tool,
                    "arguments": arguments,
                },
            )
            return json.dumps(r)[:4000]

        if tid:
            report["navigate"] = call(
                5, "browser_navigate", {"url": origin + "/index.html"}
            )
            report["snapshot_before"] = call(6, "browser_snapshot", {})
            report["page_flow"] = page_flow(call)
            report["navigate_other_origin"] = call(
                7, "browser_navigate", {"url": other_origin + "/index.html"}
            )
            report["navigate_back"] = call(
                8, "browser_navigate", {"url": origin + "/index.html"}
            )
            snap = report["snapshot_before"]
            report["has_button"] = "Apply filter" in snap
            report["shell_tool_disabled_in_config"] = True
    finally:
        proc.terminate()
        server.shutdown()
        other.shutdown()
    args.report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                k: report[k]
                for k in ("skills", "mcp_tools", "has_button")
                if k in report
            },
            indent=1,
        )[:1500]
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
