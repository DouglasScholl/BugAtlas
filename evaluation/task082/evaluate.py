"""TASK-082 retrieval evaluation: base vs branch on the same contexts.

Runs with the interpreter of the tree under test so the base and the branch are
compared with their own code and catalog:

    <tree>/.venv/bin/python evaluation/task082/evaluate.py --root <tree> \
        --contexts evaluation/task082/contexts_validation.json --limit 3 --output out.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import statistics
import tempfile
from pathlib import Path
from typing import Any

from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas import hypothesis_planner
from bugatlas.mcp_server import ServerConfig, create_server

CATALOG = {"CATALOG_EXPECTED", "CONDITIONAL_EXPECTED"}


def titles(root: Path) -> dict[str, str]:
    found: dict[str, str] = {}
    for path in sorted((root / "knowledge" / "patterns").rglob("*.y*ml")):
        text = path.read_text(encoding="utf-8")
        pid = re.search(r"^id:\s*(\S+)", text, re.MULTILINE)
        name = re.search(r"^name:\s*(.+)$", text, re.MULTILINE)
        if pid and name:
            clean = name.group(1).strip().strip("'\"").rstrip(".").lower()
            found[clean] = pid.group(1)
    return found


def pattern_of(offer: dict[str, Any], names: dict[str, str]) -> str | None:
    # An explicit source field wins when the tree under test exposes one.
    source = str(offer.get("source") or "")
    match = re.search(r"\b([A-Z]{2,6}-\d{3})\b", source)
    if match:
        return match.group(1)
    title = str(offer.get("title", "")).lower()
    for name, pid in names.items():
        if name in title:
            return pid
    return None


def size(value: Any) -> int:
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


async def run(
    context: dict[str, Any], root: Path, data: Path, limit: int, names: dict[str, str]
) -> dict[str, Any]:
    app = create_server(
        ServerConfig(
            root=root / "knowledge",
            index=data / "index.db",
            session_store=data / "sessions.db",
            offer_store=data / "offers.db",
            telemetry_store=data / "telemetry.db",
            tool_profile="routine-3",
        )
    )
    trace: list[dict[str, Any]] = []
    async with create_connected_server_and_client_session(app) as client:
        start: dict[str, Any] = {
            "objective": context["objective"],
            "environment": "Synthetic local lab",
            "plan": context["plan"],
        }
        if context.get("domains"):
            start["domains"] = context["domains"]
        opened = await client.call_tool("start_exploration", start)
        if opened.isError:
            return {"error": str(opened.content)[:300]}
        sid = opened.structuredContent["session_id"]
        if hasattr(hypothesis_planner, "PLANNER_TRACE"):
            hypothesis_planner.PLANNER_TRACE = trace
        try:
            listed = await client.call_tool(
                "explore_next",
                {"session_id": sid, "limit": limit, "observations": context["facts"]},
            )
        finally:
            if hasattr(hypothesis_planner, "PLANNER_TRACE"):
                hypothesis_planner.PLANNER_TRACE = None
        if listed.isError:
            return {"error": str(listed.content)[:300]}
        body = listed.structuredContent or {}
        offers = body.get("candidates") or []
        details = []
        for offer in offers:
            shown = await client.call_tool(
                "explore_next", {"session_id": sid, "detail": offer["id"]}
            )
            details.append((shown.structuredContent or {}).get("detail", {}))
    strong = next(
        (e.get("patterns", []) for e in trace if e.get("event") == "strong"), []
    )
    return {
        "offers": [
            {
                "pattern": pattern_of(o, names) or pattern_of(d, names),
                "title": o.get("title"),
                "oracle": o.get("oracle"),
                "source": o.get("source"),
                "check": o.get("check"),
                "bytes": size(o),
                "detail_bytes": size(d),
            }
            for o, d in zip(offers, details, strict=True)
        ],
        "response_bytes": size(body),
        "strong": strong,
    }


def judge(c: dict[str, Any], r: dict[str, Any]) -> dict[str, Any]:
    offers = r.get("offers", [])
    cat = [o["pattern"] for o in offers if o["pattern"]]
    exp, acc, forb = (
        set(c.get(k, []))
        for k in ("expected_patterns", "acceptable_patterns", "forbidden_patterns")
    )
    first = offers[0] if offers else None
    origin = (
        "none"
        if not first
        else ("catalog" if first["pattern"] else (first.get("oracle") or "dynamic"))
    )
    keys = [o["pattern"] or o["title"] for o in offers]
    return {
        "n": len(offers),
        "catalog": cat,
        "hit1": bool(first and first["pattern"] in exp),
        "hit3": bool(exp & set(cat[:3])),
        "relevant": [p for p in cat if p in exp | acc],
        "incompatible": sorted(forb & set(cat)),
        "repeated": len(keys) != len(set(keys)),
        "origin": origin,
        "out_of_cut": sorted((exp & set(r.get("strong", []))) - set(cat)),
    }


def ratio(a: int, b: int) -> str:
    return f"{a}/{b}" + (f" ({a / b:.0%})" if b else "")


def summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    cat = [r for r in rows if r["expectation"] in CATALOG]
    ab = [r for r in rows if r["expectation"] == "ABSTAIN_EXPECTED"]
    with_cat = [r for r in rows if r["j"]["catalog"]]
    sizes = sorted(o["bytes"] for r in rows for o in r.get("offers", []))
    resp = sorted(r.get("response_bytes", 0) for r in rows)
    origins: dict[str, int] = {}
    for r in rows:
        origins[r["j"]["origin"]] = origins.get(r["j"]["origin"], 0) + 1

    def p95(xs: list[int]) -> int | None:
        return xs[int(0.95 * (len(xs) - 1))] if len(xs) >= 20 else None

    return {
        "hit@1": ratio(sum(r["j"]["hit1"] for r in cat), len(cat)),
        "hit@3": ratio(sum(r["j"]["hit3"] for r in cat), len(cat)),
        "relevance (rows with catalog offer)": ratio(
            sum(
                bool(r["j"]["relevant"]) and not r["j"]["incompatible"]
                for r in with_cat
            ),
            len(with_cat),
        ),
        "correct abstentions (no catalog offer)": ratio(
            sum(not r["j"]["catalog"] for r in ab), len(ab)
        ),
        "abstention rows with any offer": ratio(
            sum(r["j"]["n"] > 0 for r in ab), len(ab)
        ),
        "undue abstention (catalog-expected, no offer)": ratio(
            sum(r["j"]["n"] == 0 for r in cat), len(cat)
        ),
        "incompatible (rows)": ratio(
            sum(bool(r["j"]["incompatible"]) for r in rows), len(rows)
        ),
        "repetitions (rows)": ratio(sum(r["j"]["repeated"] for r in rows), len(rows)),
        "expected but outside the cut (rows)": ratio(
            sum(bool(r["j"]["out_of_cut"]) for r in cat), len(cat)
        ),
        "first-offer origin": origins,
        "offer bytes max/median/p95": [
            max(sizes, default=0),
            int(statistics.median(sizes)) if sizes else 0,
            p95(sizes),
        ],
        "response bytes max/median/p95": [
            max(resp, default=0),
            int(statistics.median(resp)) if resp else 0,
            p95(resp),
        ],
        "errors": sum(1 for r in rows if r.get("error")),
    }


async def main_async(a: argparse.Namespace) -> dict[str, Any]:
    root = Path(a.root).resolve()
    names = titles(root)
    contexts = json.loads(Path(a.contexts).read_text(encoding="utf-8"))["contexts"]
    rows = []
    for c in contexts:
        with tempfile.TemporaryDirectory(prefix="bugatlas-082-") as data:
            r = await run(c, root, Path(data), a.limit, names)
        row = {k: c.get(k) for k in ("id", "lang", "pair", "expectation")}
        row.update(r)
        row["j"] = judge(c, r) if not r.get("error") else judge(c, {"offers": []})
        rows.append(row)
    return {"root": str(root), "limit": a.limit, "metrics": summary(rows), "rows": rows}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True)
    p.add_argument("--contexts", required=True)
    p.add_argument("--limit", type=int, default=3)
    p.add_argument("--output")
    a = p.parse_args()
    report = asyncio.run(main_async(a))
    if a.output:
        Path(a.output).write_text(
            json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    print(json.dumps(report["metrics"], indent=1, ensure_ascii=False))
    for r in report["rows"]:
        print(
            r["id"],
            r["expectation"],
            "->",
            [o["pattern"] or "dyn" for o in r.get("offers", [])],
            r.get("error", ""),
        )


if __name__ == "__main__":
    main()
