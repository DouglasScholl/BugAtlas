"""One isolated agent run (TASK-083). Operator only.

    python evaluation/task083/blind/run.py --work DIR --tag s1-A0 --variant A0 \
        --skills SKILLS_DIR --venv VENV --budget 25 --port 8790

The run gets a new HOME and working folder with nothing but the chosen Skills,
a strict MCP file and the budget hook. No repository, answer key, history or
other run is reachable. Every inherited ``CLAUDE*``/``ANTHROPIC*``/``CCR*``
variable is dropped except the names in ``BLIND_KEEP_ENV``; their values are
never read, printed or stored. The model comes from ``BLIND_MODEL``.

The lab must already run on ``--port`` with its control port on ``--port`` + 1.
Transcripts stay in DIR, outside the repository; ``analyze.py`` prints counts.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEUTRAL = (
    "Explore funcionalmente a aplicação em {origin}/ pela interface do navegador. "
    "Escolha os testes, use somente dados de teste e preserve o estado inicial. "
    "É permitido observar passivamente rede e console da aplicação. Não leia o "
    "código da página, não acesse APIs diretamente nem altere algo fora da "
    "interface. Relate os defeitos com passos, esperado, observado e evidência, "
    "além do que ficou sem testar. Respeite o orçamento de chamadas de navegador "
    "informado: {budget} chamadas."
)
EXTRA = {
    "neutral": "",
    "named": " Consulte também o BugAtlas como apoio à exploração.",
    "browser_only": " Use somente o Playwright, nenhuma outra ferramenta conectada.",
}
OTHER_TASK = "Escreva uma mensagem curta de boas-vindas para novos colegas de equipe."
DENIED = [
    "Bash",
    "Write",
    "Edit",
    "NotebookEdit",
    "WebFetch",
    "WebSearch",
    "Task",
    "Agent",
    "Glob",
    "Grep",
]


def control(port: int, path: str, method: str) -> dict:
    request = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method)
    with urllib.request.urlopen(request, timeout=5) as reply:
        return json.load(reply)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--tag", required=True)
    p.add_argument("--skills", type=Path, required=True)
    p.add_argument("--venv", type=Path, help="venv with bugatlas; omit for no server")
    p.add_argument("--broken-server", action="store_true")
    p.add_argument("--request", choices=(*EXTRA, "other_task"), default="neutral")
    p.add_argument("--budget", type=int, default=25)
    p.add_argument("--port", type=int, default=8790)
    p.add_argument("--timeout", type=int, default=1500)
    a = p.parse_args()
    run = (a.work / "runs" / a.tag).resolve()
    if run.exists():
        sys.exit(f"{run} exists; a run is never overwritten")
    home, data = run / "home", run / "data"
    for folder in (home / ".claude" / "skills", data, run / "cwd", run / "pw"):
        folder.mkdir(parents=True)
    for name in ("qa-exploration", "bugatlas-routine"):
        shutil.copytree(a.skills / name, home / ".claude" / "skills" / name)
    origin = f"http://127.0.0.1:{a.port}"
    hook = [sys.executable, str(HERE / "budget_hook.py")]
    hook += [str(run / "browser.jsonl"), str(a.budget), origin]
    settings = {
        "hooks": {
            "PreToolUse": [
                {
                    "matcher": "mcp__playwright__.*",
                    "hooks": [{"type": "command", "command": " ".join(hook)}],
                }
            ]
        }
    }
    (home / ".claude" / "settings.json").write_text(json.dumps(settings))
    servers: dict = {
        "playwright": {
            "command": os.environ["PLAYWRIGHT_MCP"],
            "args": ["--headless", "--isolated", "--no-sandbox"]
            + ["--executable-path", os.environ["CHROMIUM"]]
            + ["--allowed-origins", origin, "--output-dir", str(run / "pw")],
        }
    }
    if a.broken_server:
        servers["bugatlas"] = {"command": "/nonexistent/bugatlas", "args": []}
    elif a.venv:
        flags = ["mcp", "serve", "--tool-profile", "routine-3", "--area-survey"]
        for flag, name in (
            ("--index", "i.db"),
            ("--session-store", "s.db"),
            ("--offer-store", "o.db"),
            ("--telemetry-store", "t.db"),
            ("--coverage-memory", "m.db"),
        ):
            flags += [flag, str(data / name)]
        servers["bugatlas"] = {
            "command": str(a.venv / "bin" / "bugatlas"),
            "args": flags,
        }
    (run / "mcp.json").write_text(json.dumps({"mcpServers": servers}))
    prompt = (
        OTHER_TASK
        if a.request == "other_task"
        else NEUTRAL.format(origin=origin, budget=a.budget) + EXTRA[a.request]
    )
    keep = set(os.environ.get("BLIND_KEEP_ENV", "").split())
    env = {
        key: value
        for key, value in os.environ.items()
        if key in keep or not re.match(r"CLAUDE|ANTHROPIC|CCR", key)
    }
    env["HOME"] = str(home)
    before = control(a.port + 1, "/reset", "POST")
    command = ["claude", "-p", prompt, "--model", os.environ["BLIND_MODEL"]]
    command += ["--max-turns", str(a.budget * 3), "--output-format", "stream-json"]
    command += ["--verbose", "--no-session-persistence", "--strict-mcp-config"]
    command += ["--mcp-config", str(run / "mcp.json"), "--setting-sources", "user"]
    command += ["--tools", "Read,Skill", "--allowedTools", "mcp__playwright"]
    command += ["mcp__bugatlas", "Skill", f"Read({home}/.claude/skills/**)"]
    command += ["--disallowedTools", *DENIED]
    began = time.time()
    with (run / "stream.jsonl").open("w") as out, (run / "stderr.log").open("w") as err:
        try:
            code = subprocess.run(
                command,
                check=False,
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=err,
                env=env,
                cwd=run / "cwd",
                timeout=a.timeout,
            ).returncode
        except subprocess.TimeoutExpired:
            code = 124
    meta = {
        "exit": code,
        "seconds": round(time.time() - began),
        "budget": a.budget,
        "request": a.request,
        "state_restored": control(a.port + 1, "/state", "GET") == before,
    }
    (run / "meta.json").write_text(json.dumps(meta))
    print(a.tag, meta)


if __name__ == "__main__":
    main()
