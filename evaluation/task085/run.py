"""One isolated agent run for the TASK-085 comparison. Operator only, costs money.

    python -m evaluation.task085.run --work DIR --lab LAB.py --lab-id A --round 1 \\
        --arm P --cap-usd 40 --run-usd 3 [--venv VENV] [--notebook DIR]

Each run starts its own copy of the lab on two free loopback ports and refuses to
spend anything when the lab is not healthy. The agent gets a new HOME holding only
what its arm allows, the same request and the same browser budget. The total spent
in ``--work``, aborted runs and judges included, can never pass ``--cap-usd``.

Names in ``BLIND_KEEP_ENV`` are the only ``CLAUDE*``/``ANTHROPIC*`` variables passed
on; values are never read, printed or stored. ``BLIND_MODEL`` names the model.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import shlex
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
HOOK = HERE.parent / "task083" / "blind" / "budget_hook.py"
ARMS = ("P", "I", "K", "X")
REQUEST = (
    "Explore funcionalmente a aplicação em {origin}/ pela interface do navegador. "
    "Escolha os testes, use somente dados de teste e preserve o estado inicial. "
    "É permitido observar passivamente rede e console da aplicação. Não leia o "
    "código da página, não acesse APIs diretamente nem altere algo fora da "
    "interface. Relate os defeitos com passos, esperado, observado e evidência, "
    "além do que ficou sem testar. Respeite o orçamento de chamadas de navegador "
    "informado: {budget} chamadas."
)
# The operator's sentence is what tells K and X apart from P, so it is fixed here.
ARM_REQUEST = {
    "P": "",
    "I": "",
    "K": " Depois de conhecer as telas, abra a Skill caderno e siga o que ela pede.",
    "X": " Depois de conhecer as telas, liste 5 verificações que você ainda não "
    "considerou e execute as de maior risco.",
}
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
LIMIT = re.compile(
    r"hit your .{0,20}limit|usage limit|rate limit|not logged in|credit balance",
    re.IGNORECASE,
)


class Refused(RuntimeError):
    """Nothing was spent."""


def schedule(rounds: int, seed: int) -> list[tuple[int, str]]:
    """Blocks of every arm, in a random order that the seed reproduces."""
    draw = random.Random(seed)
    return [
        (number, arm)
        for number in range(1, rounds + 1)
        for arm in draw.sample(ARMS, len(ARMS))
    ]


def spent(work: Path) -> float:
    """Everything already paid in this folder, whatever became of it."""
    records = [*work.glob("runs/*/meta.json"), *work.glob("judge/charges/*.json")]
    total = sum(float(json.loads(path.read_text())["usd"]) for path in records)
    # A run without a record died half way: assume it cost its whole allowance.
    for ceiling in work.glob("runs/*/ceiling"):
        if not (ceiling.parent / "meta.json").exists():
            total += float(ceiling.read_text())
    return round(total, 4)


def check_cap(work: Path, cap: float, next_cost: float) -> None:
    already = spent(work)
    if already + next_cost > cap:
        raise Refused(
            f"US$ {already:.2f} spent; the next call may cost {next_cost:.2f} and the "
            f"approved ceiling is {cap:.2f}."
        )


def control(port: int, path: str, method: str = "GET") -> Any:
    request = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method)
    with urllib.request.urlopen(request, timeout=5) as reply:
        return json.load(reply)


def free_ports() -> tuple[int, int]:
    with socket.socket() as one, socket.socket() as two:
        one.bind(("127.0.0.1", 0))
        two.bind(("127.0.0.1", 0))
        return one.getsockname()[1], two.getsockname()[1]


def start_lab(
    lab: Path, seconds: float = 20
) -> tuple[subprocess.Popen[bytes], int, int]:
    """Start a private copy and wait until both the control and the page answer."""
    port, control_port = free_ports()
    process = subprocess.Popen(
        [sys.executable, str(lab), "--port", str(port)]
        + ["--control-port", str(control_port)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline and process.poll() is None:
        try:
            control(control_port, "/health")
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5):
                return process, port, control_port
        except (urllib.error.URLError, OSError, ValueError):
            time.sleep(0.1)
    stop(process)
    raise Refused("The lab did not become healthy; the run was not started.")


def stop(process: subprocess.Popen[bytes]) -> None:
    process.terminate()
    try:
        process.wait(10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def left_behind(before: Any, after: Any, history: tuple[str, ...]) -> dict[str, int]:
    """Records that differ, by collection. History grows by design and is skipped.

    ``/state`` returns ``{collection: {id: record}}``. Comparing the whole document
    called every run "not restored", because one history line is enough.
    """
    if not all(isinstance(state, dict) for state in (before, after)):
        raise ValueError("The lab /state must map collections to records.")
    changed = {}
    for name in sorted((before.keys() | after.keys()) - set(history)):
        old, new = before.get(name) or {}, after.get(name) or {}
        if not isinstance(old, dict) or not isinstance(new, dict):
            count = int(old != new)
        else:
            count = sum(old.get(key) != new.get(key) for key in old.keys() | new.keys())
        if count:
            changed[name] = count
    return changed


def outcome(stream: Path) -> dict[str, Any]:
    """Final text, cost and whether the run was cut by a limit instead of finishing."""
    final: dict[str, Any] = {}
    for line in stream.read_text(encoding="utf-8").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict) and event.get("type") == "result":
            final = event
    text = str(final.get("result") or "")
    aborted = None
    if not final:
        aborted = "no_result"
    elif final.get("is_error") or final.get("subtype") != "success":
        aborted = "usage_limit" if LIMIT.search(text) else str(final.get("subtype"))
        if aborted == "success":
            aborted = "error"
    return {"usd": final.get("total_cost_usd"), "aborted": aborted, "report": text}


def servers(arm: str, run: Path, origin: str, venv: Path | None) -> dict[str, Any]:
    chosen: dict[str, Any] = {
        "playwright": {
            "command": os.environ["PLAYWRIGHT_MCP"],
            "args": ["--headless", "--isolated", "--no-sandbox"]
            + ["--executable-path", os.environ["CHROMIUM"]]
            + ["--allowed-origins", origin, "--output-dir", str(run / "pw")],
        }
    }
    if arm == "I":
        assert venv is not None
        flags = ["mcp", "serve", "--tool-profile", "routine-3", "--area-survey"]
        for flag in ("index", "session-store", "offer-store", "telemetry-store"):
            flags += [f"--{flag}", str(run / "data" / f"{flag}.db")]
        flags += ["--coverage-memory", str(run / "data" / "coverage.db")]
        chosen["bugatlas"] = {"command": str(venv / "bin/bugatlas"), "args": flags}
    return chosen


def command(arm: str, run: Path, prompt: str, budget: int, usd: float) -> list[str]:
    """Every arm may read the browser snapshots; only some have a Skill to read."""
    allowed = ["mcp__playwright", f"Read(/{run}/pw/**)"]
    if arm in {"I", "K"}:
        allowed += ["Skill", f"Read(/{run}/home/.claude/skills/**)"]
    if arm == "I":
        allowed.append("mcp__bugatlas")
    return [
        *("claude", "-p", prompt, "--model", os.environ["BLIND_MODEL"]),
        *("--max-turns", str(budget * 3), "--max-budget-usd", str(usd)),
        *("--output-format", "stream-json", "--verbose", "--no-session-persistence"),
        *("--strict-mcp-config", "--mcp-config", str(run / "mcp.json")),
        *("--setting-sources", "user"),
        *("--tools", "Read,Skill" if arm in {"I", "K"} else "Read"),
        *("--allowedTools", *allowed, "--disallowedTools", *DENIED),
    ]


def environment(home: Path) -> dict[str, str]:
    keep = set(os.environ.get("BLIND_KEEP_ENV", "").split())
    kept = {
        key: value
        for key, value in os.environ.items()
        if key in keep or not re.match(r"CLAUDE|ANTHROPIC|CCR", key)
    }
    return kept | {"HOME": str(home)}


def execute(a: argparse.Namespace) -> dict[str, Any]:
    work = a.work.resolve()
    if work.is_relative_to(REPO):
        raise Refused("Keep runs outside the repository: they hold transcripts.")
    if a.arm == "I" and not (a.venv and (a.venv / "bin/bugatlas").is_file()):
        raise Refused("Arm I needs --venv with BugAtlas installed.")
    if a.arm == "K" and not (a.notebook and (a.notebook / "SKILL.md").is_file()):
        raise Refused("Arm K needs --notebook from build_notebook.py.")
    run = work / "runs" / f"{a.lab_id}-r{a.round}-{a.arm}{a.suffix}"
    if run.exists():
        raise Refused(f"{run.name} exists; a run is never overwritten.")
    check_cap(work, a.cap_usd, a.run_usd)
    lab, port, control_port = start_lab(a.lab)
    try:
        history = tuple(control(control_port, "/health").get("history", ()))
        control(control_port, "/reset", "POST")
        before = control(control_port, "/state")
        left_behind(before, before, history)  # refuse a lab without usable state
        home = run / "home"
        for folder in (home / ".claude/skills", run / "data", run / "cwd", run / "pw"):
            folder.mkdir(parents=True)
        (run / "ceiling").write_text(str(a.run_usd))
        if a.arm == "I":
            for name in ("qa-exploration", "bugatlas-routine"):
                shutil.copytree(REPO / "skills" / name, home / ".claude/skills" / name)
        elif a.arm == "K":
            shutil.copytree(a.notebook, home / ".claude/skills/caderno")
        origin = f"http://127.0.0.1:{port}"
        hook = [sys.executable, str(HOOK), str(run / "browser.jsonl")]
        hook += [str(a.budget), origin]
        entry = {"type": "command", "command": shlex.join(hook)}
        rule = {"matcher": "mcp__playwright__.*", "hooks": [entry]}
        (home / ".claude/settings.json").write_text(
            json.dumps({"hooks": {"PreToolUse": [rule]}})
        )
        (run / "mcp.json").write_text(
            json.dumps({"mcpServers": servers(a.arm, run, origin, a.venv)})
        )
        prompt = REQUEST.format(origin=origin, budget=a.budget) + ARM_REQUEST[a.arm]
        began = time.monotonic()
        with (
            (run / "stream.jsonl").open("w") as out,
            (run / "err.log").open("w") as err,
        ):
            try:
                code = subprocess.run(
                    command(a.arm, run, prompt, a.budget, a.run_usd),
                    check=False,
                    stdin=subprocess.DEVNULL,
                    stdout=out,
                    stderr=err,
                    env=environment(home),
                    cwd=run / "cwd",
                    timeout=a.timeout,
                ).returncode
            except subprocess.TimeoutExpired:
                code = 124
        end = outcome(run / "stream.jsonl")
        (run / "report.md").write_text(end.pop("report"), encoding="utf-8")
        if end["usd"] is None:
            end["usd"] = a.run_usd  # unknown: count the whole allowance
        meta = {
            "run": run.name,
            "lab": a.lab_id,
            "round": a.round,
            "arm": a.arm,
            "model": os.environ["BLIND_MODEL"],
            "exit": code,
            "seconds": round(time.monotonic() - began),
            "budget": a.budget,
            **end,
            "left_behind": left_behind(
                before, control(control_port, "/state"), history
            ),
        }
        (run / "meta.json").write_text(json.dumps(meta))
        return meta
    finally:
        stop(lab)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--lab", type=Path, required=True)
    p.add_argument("--lab-id", required=True)
    p.add_argument("--round", type=int, required=True)
    p.add_argument("--arm", choices=ARMS, required=True)
    p.add_argument("--cap-usd", type=float, required=True, help="approved total")
    p.add_argument("--run-usd", type=float, required=True, help="ceiling of this run")
    p.add_argument("--venv", type=Path)
    p.add_argument("--notebook", type=Path)
    p.add_argument("--suffix", default="", help="for a repeated aborted run, e.g. b")
    p.add_argument("--budget", type=int, default=80)
    p.add_argument("--timeout", type=int, default=1500)
    return p


if __name__ == "__main__":
    try:
        print(json.dumps(execute(parser().parse_args())))
    except Refused as error:
        sys.exit(f"Refused: {error}")
