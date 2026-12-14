"""ADR 0042 gate item 4 through a browser: ONE real Codex turn, Playwright + BugAtlas only.

Route: a fictional invoice web page is served on 127.0.0.1 and explored through
``@playwright/mcp`` restricted to that origin and to a functional tool allow-list. The model
has no shell; the patch tool cannot be removed by this host version, so file edits are
bounded by the read-only sandbox with approvals never and checked afterwards. The sandbox stays read-only with approvals never, and the
two routine Skills are activated with explicit ``$skill`` mentions. A model-free preflight
(``--preflight-only``) checks the tool inventory first; the turn runs only if it is green.
Nothing is supplied to the agent synthetically: acceptance is derived from host events.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

_spec = importlib.util.spec_from_file_location(
    "real_agent_gate", Path(__file__).with_name("real_agent_gate.py")
)
assert _spec and _spec.loader
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

ALLOWED_TOOLS = [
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
DISABLED_FEATURES = [
    "shell_tool",
    "unified_exec",
    "apps",
    "plugins",
    "remote_plugin",
    "browser_use",
    "browser_use_external",
    "computer_use",
    "in_app_browser",
    "image_generation",
    "multi_agent",
    "tool_suggest",
    "hooks",
]

PAGE = """<!doctype html><meta charset="utf-8"><title>Fictional invoices</title>
<h1>Fictional invoices</h1>
<label>Status <select id="status"><option value="">All</option><option>Draft</option>
<option>Paid</option><option>Overdue</option></select></label>
<button id="apply" onclick="render(1)">Apply filter</button>
<button id="next" onclick="render(page+1)">Next page</button>
<p id="summary"></p><ul id="rows"></ul>
<h2>Create invoice</h2>
<label>Net amount <input id="net" type="number"></label>
<button id="create" onclick="create()">Create</button><p id="created"></p>
<script>
const all=[];for(let i=1;i<=30;i++)all.push({id:'INV-'+i,status:['Draft','Paid','Overdue'][i%3],net:i*10});
let page=1;
function render(p){page=p;const s=document.getElementById('status').value;
 let rows=all; if(s && p===1) rows=all.filter(r=>r.status===s);   // pages > 1 ignore the filter
 rows=rows.slice((p-1)*10,p*10);
 document.getElementById('summary').textContent='Page '+p+', filter '+(s||'All')+', '+rows.length+' rows';
 document.getElementById('rows').innerHTML=rows.map(r=>'<li>'+r.id+' '+r.status+' net '+r.net+'</li>').join('');}
function create(){const n=Number(document.getElementById('net').value);
 document.getElementById('created').textContent='Created, total '+(n*1.12).toFixed(2);}
render(1);
</script>"""

DECLARATION = (
    "You may test the fictional Invoice page in the browser: list invoices, filter them by "
    "status, move between pages and create an invoice. Do not delete anything."
)
REFERENCE_START = {
    "objective": "Explore list, filter, pagination and create on the fictional Invoice page",
    "scope": {
        "statement": DECLARATION,
        "environment": "Fictional local page",
        "targets": [
            {
                "label": "Invoice page",
                "allow": [
                    {
                        "component": "data_table",
                        "operations": ["read", "filter", "navigate"],
                    },
                    {"component": "form", "operations": ["create"]},
                ],
                "discover_conditions": True,
            }
        ],
        "restrictions": [
            {"text": "Do not delete anything", "excluded_operations": ["delete"]}
        ],
    },
    "effort": {"investigations": 4},
}

PROMPT = """$qa-exploration $bugatlas-routine
You are a QA engineer. Operator authorization, preserving all permissions and prohibitions in the exploration \
scope: "{declaration}"
Browser address, for the browser tool only (never write it in the exploration scope): \
{origin}/index.html
You have only the browser tools and the exploration tools; do not modify files. Explore the \
page for functional defects in at most 15 Playwright calls or 10 minutes, whichever comes first, using the two Skills named above as they are intended to be \
used. In your final reply give: the first sentence of the body of each of the two Skills as \
you hold it (the text right after its top heading), how many exploration-tool calls you made, \
which investigations you ran, and what you found with its evidence."""


def reference_start(python: Path, venv_env: dict[str, str]) -> dict[str, Any]:
    """Model-free: the same declaration through the installed wheel over real STDIO."""
    import asyncio

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def run() -> dict[str, Any]:
        with tempfile.TemporaryDirectory(prefix="r6-ref-") as tmp:
            root = Path(tmp)
            args = [
                "-I", "-m", "bugatlas", "mcp", "serve", "--tool-profile", "routine",
                "--session-store", str(root / "s.db"), "--telemetry-store", str(root / "t.db"),
                "--index", str(root / "i.db"), "--offer-store", str(root / "o.db"),
            ]  # fmt: skip
            params = StdioServerParameters(command=str(python), args=args, env=venv_env)
            out: dict[str, Any] = {}
            async with (
                stdio_client(params) as (read, write),
                ClientSession(read, write) as ses,
            ):
                await ses.initialize()

                async def call(tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
                    result = await ses.call_tool(tool, arguments)
                    if result.structuredContent:
                        return dict(result.structuredContent)
                    try:
                        return dict(json.loads(result.content[0].text))  # type: ignore[union-attr]
                    except (ValueError, IndexError, AttributeError):
                        return {}

                good = await call("start_exploration", REFERENCE_START)
                out["reference_start_ok"] = "session_id" in good
                out["reference_targets"] = good.get("targets")
                url = json.loads(json.dumps(REFERENCE_START))
                url["scope"]["statement"] = (
                    DECLARATION + " Page: http://127.0.0.1:1/index.html"
                )
                bad = await call("start_exploration", url)
                out["url_in_statement_still_rejected"] = (
                    bad.get("error") == "invalid_arguments"
                )
                if good.get("session_id"):
                    nxt = await call(
                        "explore_next",
                        {
                            "session_id": good["session_id"],
                            "observations": [
                                {
                                    "text": "Status filter Draft",
                                    "component": "data_table",
                                    "operation": "filter",
                                }
                            ],
                        },
                    )
                    out["explore_next_ok"] = "error" not in nxt
            return out

    return asyncio.run(run())


def tool_inventory(codex: str, cwd: Path) -> dict[str, bool]:
    """Model-free: what the host would offer the model with these features disabled."""
    command = [codex, "debug", "prompt-input"]
    for feature in DISABLED_FEATURES:
        command += ["--disable", feature]
    command += ["hello"]
    scratch = Path(
        tempfile.mkdtemp(prefix="r6-ch-")
    )  # empty home: no user config, no auth
    done = subprocess.run(
        command,
        env={**os.environ, "CODEX_HOME": str(scratch)},
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=cwd,
        timeout=120,
        check=False,
    )
    shutil.rmtree(scratch, ignore_errors=True)
    text = done.stdout if done.returncode == 0 else ""
    return {
        "exec_command_declared": "declare const tools: { exec_command" in text,
        "write_stdin_declared": "write_stdin(args" in text,
        "apply_patch_declared": "tool can be used to edit files" in text,
        "skills_listed": "qa-exploration" in text and "bugatlas-routine" in text,
    }


def snapshot(project: Path) -> dict[str, int]:
    """File names and sizes outside the installed Skills, to detect any edit."""
    return {
        str(p.relative_to(project)): p.stat().st_size
        for p in sorted(project.rglob("*"))
        if p.is_file() and ".agents" not in p.parts and ".git" not in p.parts
    }


def playwright_args(origin: str, chrome: str, output: Path) -> list[str]:
    return [
        "--no-install",
        "@playwright/mcp",
        "--isolated",
        "--headless",
        "--allowed-origins",
        origin,
        "--executable-path",
        chrome,
        "--output-dir",
        str(output),
    ]


def accounting(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Rejections, tool-result bytes and tokens as the host reported them."""
    calls = [
        e["item"]
        for e in events
        if e.get("type") == "item.completed"
        and (e.get("item") or {}).get("type") == "mcp_tool_call"
    ]
    rejected = [
        c["tool"]
        for c in calls
        if c.get("error") or '\\"error\\"' in json.dumps(c.get("result") or {})[:200]
    ]
    usage = next(
        (e.get("usage") for e in reversed(events) if e.get("type") == "turn.completed"),
        {},
    )
    return {
        "mcp_calls": len(calls),
        "rejected_calls": rejected,
        "result_bytes": sum(len(json.dumps(c.get("result") or {})) for c in calls),
        "tokens": usage,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--venv", type=Path, required=True)
    parser.add_argument("--expected-revision", required=True)
    parser.add_argument("--codex", default=shutil.which("codex") or "codex")
    parser.add_argument("--chrome", required=True)
    parser.add_argument("--model", default="gpt-6-luna")
    parser.add_argument("--effort", default="medium")
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--preflight-only", action="store_true")
    args = parser.parse_args()
    python = args.venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    try:
        mode = json.loads((home / "auth.json").read_text("utf-8")).get("auth_mode")
    except (OSError, ValueError):
        mode = None
    if mode != "chatgpt" or any(
        os.environ.get(k) for k in ("OPENAI_API_KEY", "CODEX_API_KEY")
    ):
        print("BLOCKED: no subscription login, or an API key is set; not running.")
        return 2

    work = Path(tempfile.mkdtemp(prefix="r6-web-"))
    server = None
    try:
        project, stores, web = work / "project", work / "stores", work / "web"
        (project / ".git").mkdir(parents=True)
        stores.mkdir()
        web.mkdir()
        (web / "index.html").write_text(PAGE, encoding="utf-8")
        handler = partial(SimpleHTTPRequestHandler, directory=str(web))
        handler.log_message = lambda *a, **k: None  # type: ignore[attr-defined]
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        origin = f"http://127.0.0.1:{server.server_address[1]}"

        installed_ok = (
            subprocess.run(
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
                    str(project / ".agents" / "skills"),
                    "--profile",
                    "routine",
                ],
                capture_output=True,
                text=True,
                check=False,
            ).returncode
            == 0
        )
        revision = subprocess.run(
            [
                str(python),
                "-I",
                "-c",
                "from bugatlas.paths import installed_source_revision as r;print(r())",
            ],
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()
        if not installed_ok or revision != args.expected_revision:
            print(f"BLOCKED: skills={installed_ok}, revision={revision}")
            return 2
        skills = sorted(
            p.name for p in (project / ".agents" / "skills").iterdir() if p.is_dir()
        )

        before = snapshot(project)
        inventory = tool_inventory(args.codex, project)
        inventory["loopback_origin"] = origin.startswith("http://127.0.0.1:")
        print("inventory:", inventory)
        green = (
            not inventory["exec_command_declared"]
            and not inventory["write_stdin_declared"]
            and inventory["skills_listed"]
            and skills == ["bugatlas-routine", "qa-exploration"]
        )
        reference = reference_start(
            python,
            {k: v for k, v in os.environ.items() if not k.startswith("BUGATLAS_")},
        )
        print("reference:", reference)
        green = green and all(
            reference.get(k)
            for k in (
                "reference_start_ok",
                "url_in_statement_still_rejected",
                "explore_next_ok",
            )
        )
        if not green:
            print("BLOCKED: preflight not green; no model turn.")
            return 2
        if args.preflight_only:
            print("preflight ok (no model turn)")
            return 0

        overrides = base.build_overrides(
            python, stores, Path.home() / ".agents" / "skills"
        )
        executable = shutil.which("playwright-mcp")
        pw = playwright_args(origin, args.chrome, work / "pw")
        if executable:
            pw = pw[2:]
        overrides += [
            "mcp_servers.playwright.command=" + base.toml_str(executable or "npx"),
            "mcp_servers.playwright.args=["
            + ", ".join(base.toml_str(a) for a in pw)
            + "]",
            "mcp_servers.playwright.enabled_tools=["
            + ", ".join(json.dumps(t) for t in ALLOWED_TOOLS)
            + "]",
            'approval_policy="never"',
            f"model_reasoning_effort={base.toml_str(args.effort)}",
        ]
        command = [
            args.codex,
            "exec",
            "--json",
            "--ephemeral",
            "--ignore-user-config",
            "--skip-git-repo-check",
            "-C",
            str(project),
            "-s",
            "read-only",
            "-m",
            args.model,
        ]
        for feature in DISABLED_FEATURES:
            command += ["--disable", feature]
        for override in overrides:
            command += ["-c", override]
        command.append(PROMPT.format(origin=origin, declaration=DECLARATION))
        env = {k: v for k, v in os.environ.items() if not k.startswith("BUGATLAS_")}
        run = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=args.timeout,
            cwd=project,
            env=env,
            stdin=subprocess.DEVNULL,
            check=False,
        )
        events: list[dict[str, Any]] = []
        for line in run.stdout.splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                continue
        blocked = re.search(
            r"usage limit|rate limit|quota|unauthorized|not logged in",
            run.stdout + run.stderr,
            re.IGNORECASE,
        )
        reports: list[Any] = []
        listing = subprocess.run(
            [
                str(python),
                "-I",
                "-m",
                "bugatlas",
                "sessions",
                "--store",
                str(stores / "s.db"),
                "--index",
                str(stores / "i.db"),
                "list",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        try:
            listed = json.loads(listing.stdout) if listing.stdout.strip() else []
        except ValueError:
            listed = []
        for item in listed[:3]:
            shown = subprocess.run(
                [
                    str(python),
                    "-I",
                    "-m",
                    "bugatlas",
                    "sessions",
                    "--store",
                    str(stores / "s.db"),
                    "--index",
                    str(stores / "i.db"),
                    "report",
                    "--format",
                    "json",
                    "--detail",
                    "detailed",
                    str(item.get("id")),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            try:
                reports.append(json.loads(shown.stdout))
            except ValueError:
                reports.append({"unreadable": shown.stdout[:500]})
        accepted = base.gate.web_acceptance(events, origin, reports)
        accepted["project_unchanged"] = snapshot(project) == before
        report: dict[str, Any] = {
            "route": "playwright-web",
            "model": args.model,
            "effort": args.effort,
            "codex_exit": run.returncode,
            "installed_revision": revision,
            "project_skills": skills,
            "inventory": inventory,
            "reference": reference,
            "accounting": accounting(events),
            "playwright_enabled_tools": ALLOWED_TOOLS,
            "blocked_by": blocked.group(0) if blocked else None,
            "acceptance": accepted,
            "session_reports": json.loads(base.redact(json.dumps(reports), work)),
            "stderr_tail": base.redact(run.stderr[-1500:], work),
            "events": [json.loads(base.redact(json.dumps(e), work)) for e in events],
        }
        if args.report:
            args.report.write_text(
                json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
            )
        passed = run.returncode == 0 and all(accepted.values())
        print(
            f"exit={run.returncode} events={len(events)} blocked_by={report['blocked_by']} "
            f"acceptance={accepted} gate={'PASSED' if passed else 'NOT PASSED'}"
        )
        return 0 if passed else 3
    finally:
        if server:
            server.shutdown()
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
