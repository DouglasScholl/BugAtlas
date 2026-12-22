"""Compare what two trees recommend, answer by answer (TASK-083).

    python evaluation/task083/compare.py --base <main tree> --head <PR tree> \
        --output evaluation/task083/results/equivalence.json

Both trees run under the same interpreter, each with its own source, catalog and
index, in memory over the MCP server (profile routine-3). Every context gets a new
session per limit. The whole ``explore_next`` answer, the detail of each offer and
the retrieval trace (what was matched, ranked and cut) must be equal. Only the
session ID and timings are left out.

``--repeat`` runs the base twice instead, to show that the comparison itself is
deterministic.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parents[1]
SETS = (
    "task081b/contexts_c080b",
    "task081b/contexts_c080b_pairs",
    "task081b/contexts_dev",
    "task081b/contexts_holdout",
    "task081c/contexts_independent",
    "task082/contexts_validation",
    "task083/contexts_dev",
    "task083/contexts_unseen",
    "task083/contexts_train",
    "task083/contexts_check",
    "task083/contexts_check2",
)
LIMITS = ("0", "1", "3", "5", "omitted")
VOLATILE = {"session_id", "ms", "duration_ms", "elapsed_ms"}
WORKERS = 4


def stable(value: Any, sid: str) -> Any:
    if isinstance(value, dict):
        return {k: stable(v, sid) for k, v in value.items() if k not in VOLATILE}
    if isinstance(value, (list, tuple)):
        return [stable(item, sid) for item in value]
    if isinstance(value, str):
        return value.replace(sid, "SESSION")
    return value


def complete(context: dict[str, Any]) -> dict[str, Any]:
    """The training sets name no target, and the server would refuse them all.

    Equal refusals prove nothing, so they get one target and, per fact, the
    component of the plan and an operation it authorizes.
    """
    if all("target" in scope for scope in context["plan"]):
        return context
    first = context["plan"][0]
    operations = first["operations"]
    filled = {
        "target": "Records",
        "component": first["component"],
        "operation": "read" if "read" in operations else operations[0],
    }
    return {
        **context,
        "plan": [{"target": "Records", **scope} for scope in context["plan"]],
        "facts": [{**filled, **fact} for fact in context["facts"]],
    }


def jobs(names: list[str], limits: list[str]) -> list[tuple[str, dict[str, Any], str]]:
    return [
        (name, complete(context), limit)
        for name in names
        for context in json.loads((HERE / f"{name}.json").read_text("utf-8"))[
            "contexts"
        ]
        for limit in limits
    ]


async def capture(root: Path, index: Path, work: list[Any], out: Path) -> None:
    """One worker, inside the tree under test."""
    from mcp.shared.memory import create_connected_server_and_client_session

    from bugatlas import context as readings
    from bugatlas import retrieval, retrieval_trace
    from bugatlas.mcp_server import ServerConfig, create_server

    source = Path(sys.modules["bugatlas"].__file__ or "").resolve()
    assert source.is_relative_to(root), f"wrong tree under test: {source}"
    if "--plain" not in sys.argv:
        # Splitting the same catalog text again is most of the time; the result
        # depends on the text alone. ``--plain`` runs without it, as a control.
        plain_tokens = readings.tokens
        remembered = lru_cache(maxsize=None)(plain_tokens)
        for module in (readings, retrieval):
            assert vars(module)["tokens"] is plain_tokens
            vars(module)["tokens"] = remembered
    with tempfile.TemporaryDirectory(prefix="bugatlas-083-") as folder:
        data = Path(folder)
        app = create_server(
            ServerConfig(
                root=root / "knowledge",
                index=index,
                session_store=data / "sessions.db",
                offer_store=data / "offers.db",
                telemetry_store=data / "telemetry.db",
                tool_profile="routine-3",
            )
        )
        with out.open("w", encoding="utf-8") as stream:
            async with create_connected_server_and_client_session(app) as client:
                for name, context, limit in work:
                    start = {
                        "objective": context.get("objective") or "Explore the page",
                        "environment": "Synthetic local lab",
                        "plan": context["plan"],
                    }
                    for key in ("domains", "exclude"):
                        if context.get(key):
                            start[key] = context[key]
                    opened = await client.call_tool("start_exploration", start)
                    sid = (opened.structuredContent or {}).get("session_id", "")
                    ask: dict[str, Any] = {
                        "session_id": sid,
                        "observations": context["facts"],
                    }
                    if limit != "omitted":
                        ask["limit"] = int(limit)
                    retrieval_trace.SINK = []
                    listed = await client.call_tool("explore_next", ask)
                    trace, retrieval_trace.SINK = retrieval_trace.SINK, None
                    body = listed.structuredContent or {
                        "error": str(listed.content)[:500]
                    }
                    details = [
                        (
                            await client.call_tool(
                                "explore_next",
                                {"session_id": sid, "detail": offer["id"]},
                            )
                        ).structuredContent
                        for offer in body.get("candidates") or []
                    ]
                    row = {"answer": body, "details": details, "trace": trace}
                    record = {
                        "key": f"{name}|{context['id']}|{limit}",
                        "error": listed.isError or opened.isError,
                        **stable(row, sid),
                    }
                    stream.write(json.dumps(record, sort_keys=True) + "\n")


def run(
    root: Path, names: list[str], limits: list[str], plain: bool = False
) -> dict[str, Any]:
    env = {**os.environ, "PYTHONPATH": str(root / "src"), "PYTHONHASHSEED": "random"}
    work = jobs(names, limits)
    with tempfile.TemporaryDirectory(prefix="bugatlas-083-") as folder:
        data = Path(folder)
        subprocess.run(
            [sys.executable, "-m", "bugatlas", "index", "build"]
            + ["--root", str(root / "knowledge"), "--index", str(data / "index.db")],
            check=True,
            capture_output=True,
            env=env,
            cwd=data,
        )
        running = []
        for number in range(WORKERS):
            index = data / f"index-{number}.db"
            index.write_bytes((data / "index.db").read_bytes())
            todo, out = data / f"in-{number}.json", data / f"out-{number}.jsonl"
            todo.write_text(json.dumps(work[number::WORKERS]), encoding="utf-8")
            arguments = [str(root), str(index), str(todo), str(out)]
            command = [sys.executable, __file__, "--worker", *arguments]
            if plain:
                command.append("--plain")
            running.append((subprocess.Popen(command, env=env, cwd=data), out))
        for process, _ in running:
            if process.wait():
                raise SystemExit(f"a worker failed for {root}")
        rows = [
            json.loads(line)
            for _, out in running
            for line in out.read_text(encoding="utf-8").splitlines()
        ]
    return {row.pop("key"): row for row in rows}


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def commit(root: Path) -> str:
    done = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    )
    return done.stdout.strip()


def main() -> None:
    if sys.argv[1:2] == ["--worker"]:
        root, index, todo, out = map(Path, sys.argv[2:6])
        asyncio.run(capture(root, index, json.loads(todo.read_text("utf-8")), out))
        return
    p = argparse.ArgumentParser()
    p.add_argument("--base", required=True, type=Path)
    p.add_argument("--head", type=Path)
    p.add_argument("--repeat", action="store_true")
    p.add_argument("--sets", nargs="*", default=list(SETS))
    p.add_argument("--limits", nargs="*", default=list(LIMITS))
    p.add_argument("--plain", action="store_true", help="base without the memo")
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    if bool(a.head) == a.repeat:
        p.error("give --head or --repeat")
    base_root = a.base.resolve()
    head_root = base_root if a.repeat else a.head.resolve()
    base = run(base_root, a.sets, a.limits, a.plain)
    head = run(head_root, a.sets, a.limits)
    total: Counter[str] = Counter()
    same: Counter[str] = Counter()
    offers: Counter[str] = Counter()
    different = []
    for key, row in base.items():
        name, _, limit = key.split("|")
        cell = f"{name} limit {limit}"
        total[cell] += 1
        offers[cell] += len(row["answer"].get("candidates") or [])
        if row == head[key]:
            same[cell] += 1
        else:
            parts = [part for part in row if row[part] != head[key][part]]
            different.append({"key": key, "parts": parts})
    report = {
        "base": commit(base_root),
        "head": commit(head_root),
        "answers": len(base),
        "equal": sum(same.values()),
        "refused": sorted(key for key, row in base.items() if row["error"]),
        "base_sha256": digest(base),
        "head_sha256": digest(head),
        "cells": {
            cell: {"equal": f"{same[cell]}/{total[cell]}", "offers": offers[cell]}
            for cell in total
        },
        "different": different,
    }
    print(json.dumps({**report, "different": different[:20]}, indent=1))
    if a.output:
        a.output.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    raise SystemExit(bool(different))


if __name__ == "__main__":
    main()
