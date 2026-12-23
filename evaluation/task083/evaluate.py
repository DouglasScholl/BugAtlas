"""TASK-083 retrieval evaluation over real MCP stdio, base vs branch.

Run with the interpreter of the tree under test. The script itself may live in
another tree, so the base and the branch are judged by the same code:

    <tree>/.venv/bin/python evaluation/task083/evaluate.py --root <tree> \
        --contexts evaluation/task083/contexts_dev.json --limit 3 --output out.json

``--sealed`` prints aggregates only. It is how the unseen set is run before the
configuration is frozen: no context, ID or offer text reaches the terminal, and
``--output`` is refused.

Each worker starts its own server process and each context its own session.
The catalog index is built once per run and copied to every worker.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

USEFUL = {"CATALOG_EXPECTED", "CONDITIONAL_EXPECTED"}
SILENT = {"ABSTAIN_EXPECTED"}
QUESTION = {"QUESTION_BETTER"}
WORKERS = 4


def titles(root: Path) -> list[tuple[str, str]]:
    found = []
    for path in sorted((root / "knowledge" / "patterns").rglob("*.y*ml")):
        text = path.read_text(encoding="utf-8")
        pid = re.search(r"^id:\s*(\S+)", text, re.MULTILINE)
        name = re.search(r"^name:\s*(.+)$", text, re.MULTILINE)
        if pid and name:
            clean = name.group(1).strip().strip("'\"").rstrip(".").lower()
            found.append((clean, pid.group(1)))
    # Longest first, so a title contained in another never wins.
    return sorted(found, key=lambda item: -len(item[0]))


def knowledge_of(
    offer: dict[str, Any], names: list[tuple[str, str]]
) -> tuple[str, str | None]:
    """(origin, knowledge ID). ``basis`` states both since TASK-082."""
    basis = str(offer.get("basis") or "")
    head = basis.split(";")[0]
    match = re.search(r"\b([A-Z]{2,6}-\d{3})\b", head)
    if head.startswith("catalog"):
        origin = "catalog"
    elif head.startswith("domain"):
        origin = "domain"
    else:
        origin = "dynamic"
    if match:
        return origin, match.group(1)
    title = str(offer.get("title", "")).lower()
    for name, pid in names:
        if name in title:
            return "catalog", pid
    return origin, None


def size(value: Any) -> int:
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


def server(root: Path, data: Path, trace: Path | None) -> StdioServerParameters:
    env = {
        key: value
        for key, value in os.environ.items()
        if key in {"PATH", "LANG", "LC_ALL", "SYSTEMROOT"}
    }
    env["HOME"] = str(data)
    if trace is not None:
        env["BUGATLAS_RETRIEVAL_TRACE"] = str(trace)
    args = ["-m", "bugatlas", "mcp", "serve", "--tool-profile", "routine-3"]
    for flag, name in (
        ("--root", None),
        ("--index", "index.db"),
        ("--session-store", "sessions.db"),
        ("--offer-store", "offers.db"),
        ("--telemetry-store", "telemetry.db"),
    ):
        args += [flag, str(root / "knowledge" if name is None else data / name)]
    return StdioServerParameters(
        command=sys.executable, args=args, env=env, cwd=str(data)
    )


async def one(
    client: ClientSession,
    context: dict[str, Any],
    limit: int | None,
    names: list[tuple[str, str]],
) -> dict[str, Any]:
    start: dict[str, Any] = {
        "objective": context["objective"],
        "environment": "Synthetic local lab",
        "plan": context["plan"],
    }
    if context.get("domains"):
        start["domains"] = context["domains"]
    if context.get("exclude"):
        start["exclude"] = context["exclude"]
    opened = await client.call_tool("start_exploration", start)
    if opened.isError:
        return {"error": "start: " + str(opened.content)[:300]}
    sid = (opened.structuredContent or {})["session_id"]
    ask: dict[str, Any] = {"session_id": sid, "observations": context["facts"]}
    if limit is not None:
        ask["limit"] = limit
    clock = asyncio.get_running_loop().time
    began = clock()
    listed = await client.call_tool("explore_next", ask)
    elapsed = clock() - began
    if listed.isError:
        return {"error": "explore: " + str(listed.content)[:300]}
    body = listed.structuredContent or {}
    offers = []
    for offer in body.get("candidates") or []:
        shown = await client.call_tool(
            "explore_next", {"session_id": sid, "detail": offer["id"]}
        )
        detail = (shown.structuredContent or {}).get("detail", {})
        origin, knowledge = knowledge_of(offer, names)
        offers.append(
            {
                "origin": origin,
                "knowledge": knowledge,
                **{
                    key: offer.get(key)
                    for key in ("title", "check", "needs", "basis", "ready", "area")
                },
                "procedure": detail.get("procedure", []),
                "bytes": size(offer),
                "detail_bytes": size(detail),
            }
        )
    return {
        "session": sid,
        "offers": offers,
        "response_bytes": size(body),
        "text_bytes": sum(len(getattr(c, "text", "").encode()) for c in listed.content),
        "ms": round(elapsed * 1000),
    }


async def worker(
    root: Path,
    contexts: list[dict[str, Any]],
    limit: int | None,
    index: Path,
    names: list[tuple[str, str]],
) -> list[dict[str, Any]]:
    with tempfile.TemporaryDirectory(prefix="bugatlas-083-") as folder:
        data = Path(folder)
        shutil.copy(index, data / "index.db")
        with (data / "stderr.log").open("w") as errors:
            async with (
                stdio_client(server(root, data, None), errlog=errors) as streams,
                ClientSession(*streams) as client,
            ):
                await client.initialize()
                return [await one(client, c, limit, names) for c in contexts]


def judge(c: dict[str, Any], r: dict[str, Any]) -> dict[str, Any]:
    offers = r.get("offers", [])
    expected, acceptable, forbidden = (
        set(c.get(key) or [])
        for key in ("expected_patterns", "acceptable_patterns", "forbidden_patterns")
    )
    ids = [o["knowledge"] for o in offers]
    good = expected | acceptable
    origins = [o["origin"] for o in offers]
    return {
        "hit1": bool(ids and ids[0] in expected),
        "hit3": bool(expected & set(ids[:3])),
        # Functional equivalents declared before the run count here, never above.
        "good1": bool(ids and ids[0] in good),
        "good3": bool(good & set(ids[:3])),
        "forbidden": sorted(forbidden & {i for i in ids if i}),
        "catalog": origins.count("catalog"),
        "domain": origins.count("domain"),
        "dynamic": origins.count("dynamic"),
        "n": len(offers),
        # A question row accepts silence or an offer that is openly conditional.
        "question_ok": not offers or (offers[0]["ready"] is False and ids[0] in good),
    }


def ratio(hit: int, total: int) -> str:
    return f"{hit}/{total}"


def summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    def family(row: dict[str, Any]) -> bool:
        return not row.get("translation_of")

    originals = [r for r in rows if family(r)]
    useful = [r for r in originals if r["expectation"] in USEFUL]
    silent = [r for r in originals if r["expectation"] in SILENT]
    asks = [r for r in originals if r["expectation"] in QUESTION]

    def hits(items: list[dict[str, Any]], key: str) -> str:
        return ratio(sum(r["j"][key] for r in items), len(items))

    offers = sum(r["j"]["n"] for r in originals)
    undue = sum(r["j"]["n"] for r in silent) + sum(
        len(r["j"]["forbidden"]) for r in originals if r["expectation"] not in SILENT
    )
    sizes = sorted(o["bytes"] for r in rows for o in r.get("offers", []))
    replies = sorted(r["response_bytes"] for r in rows if "response_bytes" in r)
    times = sorted(r["ms"] for r in rows if "ms" in r)
    langs = sorted({r["lang"] for r in useful})
    pairs = [
        (r, next((o for o in rows if o["id"] == r["translation_of"]), None))
        for r in rows
        if r.get("translation_of")
    ]
    return {
        "families": len(originals),
        "hit@1": hits(useful, "hit1"),
        "hit@3": hits(useful, "hit3"),
        "useful@1 (declared equivalents)": hits(useful, "good1"),
        "useful@3 (declared equivalents)": hits(useful, "good3"),
        "hit@1 by language": {
            k: hits([r for r in useful if r["lang"] == k], "hit1") for k in langs
        },
        "hit@3 by language": {
            k: hits([r for r in useful if r["lang"] == k], "hit3") for k in langs
        },
        "useful rows with no offer": ratio(
            sum(r["j"]["n"] == 0 for r in useful), len(useful)
        ),
        "silent: no offer of any origin": ratio(
            sum(r["j"]["n"] == 0 for r in silent), len(silent)
        ),
        "silent: no catalog offer": ratio(
            sum(r["j"]["catalog"] == 0 for r in silent), len(silent)
        ),
        "silent: no domain offer": ratio(
            sum(r["j"]["domain"] == 0 for r in silent), len(silent)
        ),
        "silent: no dynamic offer": ratio(
            sum(r["j"]["dynamic"] == 0 for r in silent), len(silent)
        ),
        "question rows handled": hits(asks, "question_ok"),
        "forbidden (rows)": ratio(
            sum(bool(r["j"]["forbidden"]) for r in originals), len(originals)
        ),
        "undue offers / offers": ratio(undue, offers),
        "translation pairs with the same hit@3": ratio(
            sum(a["j"]["hit3"] == b["j"]["hit3"] for a, b in pairs if b),
            len(pairs),
        ),
        "first offer origin": dict(
            Counter(r["offers"][0]["origin"] for r in originals if r.get("offers"))
        ),
        "offer bytes max/median": [
            max(sizes, default=0),
            int(statistics.median(sizes)) if sizes else 0,
        ],
        "response bytes max/median": [
            max(replies, default=0),
            int(statistics.median(replies)) if replies else 0,
        ],
        "query ms max/median": [
            max(times, default=0),
            int(statistics.median(times)) if times else 0,
        ],
        "errors": sum("error" in r for r in rows),
    }


def build_index(root: Path, index: Path) -> None:
    subprocess.run(
        [sys.executable, "-m", "bugatlas", "index", "build"]
        + ["--root", str(root / "knowledge"), "--index", str(index)],
        check=True,
        capture_output=True,
    )


async def evaluate(
    root: Path, contexts: list[dict[str, Any]], limit: int | None
) -> list[dict[str, Any]]:
    names = titles(root)
    with tempfile.TemporaryDirectory(prefix="bugatlas-083-index-") as folder:
        index = Path(folder) / "index.db"
        await asyncio.to_thread(build_index, root, index)
        parts = [contexts[i::WORKERS] for i in range(WORKERS)]
        done = await asyncio.gather(
            *(worker(root, part, limit, index, names) for part in parts if part)
        )
    by_id = {
        c["id"]: r
        for part, results in zip([p for p in parts if p], done, strict=True)
        for c, r in zip(part, results, strict=True)
    }
    rows = []
    for c in contexts:
        row = {k: c.get(k) for k in ("id", "lang", "expectation", "translation_of")}
        row.update(by_id[c["id"]])
        row.pop("session", None)
        row["j"] = judge(c, row)
        rows.append(row)
    return rows


def load(path: str) -> list[dict[str, Any]]:
    contexts: list[dict[str, Any]] = json.loads(Path(path).read_text(encoding="utf-8"))[
        "contexts"
    ]
    return contexts


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True)
    p.add_argument("--contexts", required=True)
    p.add_argument("--limit", default="3", help="0-5, or 'omitted'")
    p.add_argument("--output")
    p.add_argument("--sealed", action="store_true")
    a = p.parse_args()
    if a.sealed and a.output:
        p.error("--sealed never writes rows")
    limit = None if a.limit == "omitted" else int(a.limit)
    rows = asyncio.run(evaluate(Path(a.root).resolve(), load(a.contexts), limit))
    report = {"limit": a.limit, "metrics": summary(rows), "rows": rows}
    print(json.dumps(report["metrics"], indent=1, ensure_ascii=False))
    if a.output:
        Path(a.output).write_text(
            json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    if a.sealed:
        return
    for r in rows:
        shown = [f"{o['origin'][:3]}:{o['knowledge']}" for o in r.get("offers", [])]
        mark = "+" if r["j"]["hit3"] else " "
        print(mark, r["id"], r["lang"], r["expectation"], shown, r.get("error", ""))


if __name__ == "__main__":
    main()
