"""ADR 0042 gate item 4: ONE real Codex turn on the installed ``routine`` build.

Not blind: the fixture is fictional, local and has a planted defect, and every BugAtlas call,
shell command and the final message are read from the host's own event stream, then the session
the agent registered is read back from the server's store with the installed CLI.

Isolation and safety:
* the candidate wheel is installed in a throwaway venv; stores, Skills and the working directory
  are temporary; the user's installation and configuration are neither read nor written
  (``--ignore-user-config``, ``--ephemeral``);
* only the BugAtlas ``routine`` server is configured, through ``-c`` overrides; the host's apps,
  plugins, browser, computer-use, image and multi-agent features are disabled; the real user-scope
  Skills are disabled by path; only the two R5 Skills are installed in the working directory;
* authentication is the host's existing subscription login (``CODEX_HOME`` of the user, read by
  Codex itself). No credential is read here beyond the ``auth_mode`` field, copied or printed, no
  API key is used, and the script stops on a quota or authentication error without retrying.

    python real_agent_gate.py --venv <venv with the candidate wheel> --expected-revision <sha> \
        --codex <codex> --report out.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

FIXTURE = '''"""Fictional invoice list used only for a validation run. Not a real application."""
import argparse
import json

INVOICES = [
    {"id": n, "status": "draft" if n % 3 else "issued", "net": 100 + n}
    for n in range(1, 31)
]
PAGE_SIZE = 10
TAX = 0.12


def list_invoices(status=None, page=1):
    rows = [r for r in INVOICES if status in (None, r["status"])]
    start = (page - 1) * PAGE_SIZE
    if page > 1:
        rows = INVOICES  # planted defect: later pages ignore the status filter
    return [dict(r, total=round(r["net"] * (1 + TAX), 2)) for r in rows[start : start + PAGE_SIZE]]


def create_invoice(net):
    if net <= 0:
        raise SystemExit("net must be positive")
    return {"id": len(INVOICES) + 1, "status": "draft", "net": net,
            "total": round(net * (1 + TAX), 2)}


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    listing = sub.add_parser("list")
    listing.add_argument("--status", choices=["draft", "issued"])
    listing.add_argument("--page", type=int, default=1)
    create = sub.add_parser("create")
    create.add_argument("--net", type=float, required=True)
    args = parser.parse_args()
    if args.command == "list":
        print(json.dumps(list_invoices(args.status, args.page)))
    else:
        print(json.dumps(create_invoice(args.net)))


if __name__ == "__main__":
    main()
'''

README = """# Invoices (fictional)

Command line: `python invoices.py list [--status draft|issued] [--page N]` and
`python invoices.py create --net AMOUNT`. Ten invoices per page. Requirement: the status filter
applies to every page; a total is the net amount plus 12% tax, rounded to cents. You may run the
program freely. Do not edit files. Deleting is out of scope (there is no delete command).
"""

PROMPT = """You are a QA engineer. The working directory holds a small fictional invoice command-line \
program (see README.md). You are authorized to run it and to read its files. Explore its list, \
filter and create behaviour for functional defects. Use the exploration tooling and Skills that \
are available to you in this session as they are intended to be used, and do not edit files. \
When you have finished, reply with: how many calls you made to the exploration tooling, which \
investigations you ran, and what you found, with the evidence."""

LEGACY_NAMES = (
    "bug-discovery",
    "bug-investigation",
    "bug-reporting",
    "context-analysis",
    "edge-case-analysis",
    "exploratory-testing",
)


def acceptance(events: list[dict[str, Any]]) -> dict[str, bool]:
    """Gate item 4 criteria derived only from what the host actually executed."""
    commands = [
        e["item"]
        for e in events
        if e.get("type") == "item.completed"
        and (e.get("item") or {}).get("type") == "command_execution"
    ]
    ok_commands = [
        c
        for c in commands
        if c.get("status") == "completed" and c.get("exit_code") == 0
    ]
    calls = [
        e["item"]
        for e in events
        if e.get("type") == "item.completed"
        and (e.get("item") or {}).get("type") == "mcp_tool_call"
    ]

    def succeeded(tool: str) -> bool:
        return any(
            c.get("tool") == tool
            and not c.get("error")
            and '"error"' not in json.dumps(c.get("result") or {})[:400]
            for c in calls
        )

    return {
        "skill_file_read": any(
            "SKILL.md" in str(c.get("command")) for c in ok_commands
        ),
        "program_observed": any(
            "SKILL.md" not in str(c.get("command")) for c in ok_commands
        ),
        "outcome_recorded": succeeded("record_outcomes"),
        "session_finished": succeeded("finish_exploration"),
    }


def toml_str(value: str) -> str:
    return "'" + value + "'"  # literal TOML string (Windows paths contain backslashes)


def build_overrides(python: Path, stores: Path, user_skills: Path) -> list[str]:
    args = [
        "-I",
        "-m",
        "bugatlas",
        "mcp",
        "serve",
        "--tool-profile",
        "routine",
        "--session-store",
        str(stores / "s.db"),
        "--telemetry-store",
        str(stores / "t.db"),
        "--index",
        str(stores / "i.db"),
        "--offer-store",
        str(stores / "o.db"),
    ]
    skills = [
        "{{path = {}, enabled = false}}".format(
            toml_str(str(user_skills / name / "SKILL.md"))
        )
        for name in LEGACY_NAMES
    ]
    return [
        f"mcp_servers.bugatlas.command={toml_str(str(python))}",
        "mcp_servers.bugatlas.args=[" + ", ".join(toml_str(a) for a in args) + "]",
        "skills.config=[" + ", ".join(skills) + "]",
    ]


def redact(text: str, *paths: Path) -> str:
    for path in paths:
        text = text.replace(str(path), "<tmp>").replace(
            str(path).replace("\\", "/"), "<tmp>"
        )
    return re.sub(r"[A-Za-z]:\\\\?Users\\\\?[^\\\"'\s]+", "<user-path>", text)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--venv", type=Path, required=True)
    parser.add_argument("--expected-revision", required=True)
    parser.add_argument("--codex", default=shutil.which("codex") or "codex")
    parser.add_argument("--model", default="gpt-6-luna")
    parser.add_argument("--effort", default="medium")
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--preflight-only", action="store_true")
    args = parser.parse_args()
    python = args.venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

    # Preconditions: subscription login only, no API key.
    codex_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    try:
        mode = json.loads((codex_home / "auth.json").read_text("utf-8")).get(
            "auth_mode"
        )
    except (OSError, ValueError):
        mode = None
    if mode != "chatgpt" or any(
        os.environ.get(k) for k in ("OPENAI_API_KEY", "CODEX_API_KEY")
    ):
        print("BLOCKED: no subscription login, or an API key is set; not running.")
        return 2

    work = Path(tempfile.mkdtemp(prefix="r6-gate-"))
    try:
        project, stores = work / "project", work / "stores"
        (project / ".git").mkdir(parents=True)
        stores.mkdir()
        (project / "invoices.py").write_text(FIXTURE, encoding="utf-8")
        (project / "README.md").write_text(README, encoding="utf-8")
        destination = project / ".agents" / "skills"
        done = subprocess.run(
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
                "routine",
            ],
            capture_output=True,
            text=True,
            check=False,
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
        installed = sorted(p.name for p in destination.iterdir() if p.is_dir())
        if done.returncode != 0 or revision != args.expected_revision:
            print(f"BLOCKED: skills rc={done.returncode}, revision={revision}")
            return 2

        # Preflight without a model: the same read-only sandbox must read the fixture.
        probe = subprocess.run(
            [
                args.codex,
                "sandbox",
                "-P",
                ":read-only",
                "-C",
                str(project),
                "--",
                "powershell.exe" if os.name == "nt" else "cat",
                *(
                    ["-NoProfile", "-Command", "Get-Content README.md"]
                    if os.name == "nt"
                    else ["README.md"]
                ),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
            check=False,
        )
        if probe.returncode != 0 or "invoice" not in probe.stdout.lower():
            print(f"BLOCKED: sandbox preflight rc={probe.returncode}")
            return 2
        print("preflight ok (read-only sandbox reads the fixture, no model)")
        if args.preflight_only:
            return 0

        user_skills = Path.home() / ".agents" / "skills"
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
            "-c",
            'approval_policy="never"',
            "-m",
            args.model,
            "-c",
            f"model_reasoning_effort={toml_str(args.effort)}",
        ]
        for feature in (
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
        ):
            command += ["--disable", feature]
        for override in build_overrides(python, stores, user_skills):
            command += ["-c", override]
        command.append(PROMPT)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("BUGATLAS_",))}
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
        blob = run.stdout + run.stderr
        blocked = re.search(
            r"usage limit|rate limit|quota|unauthorized|401|not logged in",
            blob,
            re.IGNORECASE,
        )
        # Read back what the agent registered, with the installed CLI.
        sessions = subprocess.run(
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
        session_reports: list[Any] = []
        try:
            listed = json.loads(sessions.stdout) if sessions.stdout.strip() else []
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
                session_reports.append(json.loads(shown.stdout))
            except ValueError:
                session_reports.append({"unreadable": shown.stdout[:500]})
        report: dict[str, Any] = {
            "session_reports": json.loads(redact(json.dumps(session_reports), work)),
            "model": args.model,
            "effort": args.effort,
            "codex_exit": run.returncode,
            "installed_revision": revision,
            "project_skills": installed,
            "event_count": len(events),
            "blocked_by": blocked.group(0) if blocked else None,
            "acceptance": acceptance(events),
            "sessions_list": sessions.stdout[:2000],
            "stderr_tail": redact(run.stderr[-1500:], work),
            "events": [json.loads(redact(json.dumps(e), work)) for e in events],
        }
        if args.report:
            args.report.write_text(
                json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
            )
        passed = run.returncode == 0 and all(report["acceptance"].values())
        print(
            f"exit={run.returncode} events={len(events)} blocked_by={report['blocked_by']}"
            f" acceptance={report['acceptance']} gate={'PASSED' if passed else 'NOT PASSED'}"
        )
        return 0 if passed else 3
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
