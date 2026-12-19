"""Funnel diagnosis and metrics for routine-3 catalog offers (TASK-081B).

Development instrumentation only. Runs the routine-3 server in process with
temporary stores, sets ``hypothesis_planner.PLANNER_TRACE`` to see why each
catalog pattern did or did not become a candidate (retrieved -> strong ->
anchored -> offered), and scores the first offers against the pre-registered
expectations of a contexts file. Nothing here changes a response; the trace is
off (None) in normal use and holds only pattern ids, scores and word stems.

Usage:
    uv run --locked python evaluation/task081b/funnel.py \
        evaluation/task081b/contexts_dev.json --output report.json [--trace]
    # threshold sensitivity (development set only):
    uv run --locked python evaluation/task081b/funnel.py \
        evaluation/task081b/contexts_dev.json --score 70 --shared 1 --top 5
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import tempfile
from pathlib import Path
from typing import Any

from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas import hypothesis_planner
from bugatlas.mcp_server import ServerConfig, create_server

ROOT = Path(__file__).resolve().parents[2]
CATALOG_CLASSES = {"CATALOG_EXPECTED", "CONDITIONAL_EXPECTED"}


def pattern_titles() -> dict[str, str]:
    """Offer title prefix -> pattern id, from the reviewed catalog files."""
    titles: dict[str, str] = {}
    for path in sorted((ROOT / "knowledge" / "patterns").rglob("*.y*ml")):
        text = path.read_text(encoding="utf-8")
        found_id = re.search(r"^id:\s*(\S+)", text, re.MULTILINE)
        name = re.search(r"^name:\s*(.+)$", text, re.MULTILINE)
        if found_id and name:
            clean = name.group(1).strip().strip("'\"").rstrip(".").lower()
            titles[f"check whether {clean}"] = found_id.group(1)
    return titles


TITLES = pattern_titles()


def pattern_of(offer: dict[str, Any]) -> str | None:
    title = str(offer.get("title", "")).lower()
    for prefix, pattern_id in TITLES.items():
        if title.startswith(prefix):
            return pattern_id
    return None


async def run_context(
    context: dict[str, Any], data: Path, limit: int
) -> dict[str, Any]:
    app = create_server(
        ServerConfig(
            root=ROOT / "knowledge",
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
            return {"error": "start", "trace": []}
        session_id = opened.structuredContent["session_id"]
        hypothesis_planner.PLANNER_TRACE = trace
        try:
            listed = await client.call_tool(
                "explore_next",
                {
                    "session_id": session_id,
                    "limit": limit,
                    "observations": context["facts"],
                },
            )
        finally:
            hypothesis_planner.PLANNER_TRACE = None
        body = listed.structuredContent or {}
        offers = body.get("candidates") or []
        details = []
        for offer in offers:
            shown = await client.call_tool(
                "explore_next", {"session_id": session_id, "detail": offer["id"]}
            )
            details.append((shown.structuredContent or {}).get("detail", {}))
    catalog = [pattern_of(offer) for offer in offers]
    return {
        "offers": [
            {
                "pattern": pattern,
                "title": offer.get("title"),
                "ready": offer.get("ready"),
                "bytes": len(
                    json.dumps(
                        offer, ensure_ascii=False, separators=(",", ":")
                    ).encode()
                ),
                "cites": detail.get("cites", []),
                "procedure": detail.get("procedure", []),
            }
            for pattern, offer, detail in zip(catalog, offers, details, strict=True)
        ],
        "response_bytes": len(
            json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
        ),
        "detail_bytes": [
            len(json.dumps(item, ensure_ascii=False, separators=(",", ":")).encode())
            for item in details
        ],
        "trace": trace,
    }


def judge(context: dict[str, Any], result: dict[str, Any], k: int) -> dict[str, Any]:
    offered = [item["pattern"] for item in result["offers"]][:k]
    catalog = [item for item in offered if item]
    expected = set(context.get("expected_patterns", []))
    forbidden = set(context.get("forbidden_patterns", []))
    return {
        "first_catalog": bool(offered and offered[0]),
        "hit1": bool(offered and offered[0] in expected),
        "hitk": bool(expected & set(catalog)),
        "incompatible": sorted(forbidden & set(catalog)),
        "catalog_offered": catalog,
        "abstained": not catalog,
        "strong": next(
            (e["patterns"] for e in result["trace"] if e["event"] == "strong"), []
        ),
    }


def metrics(rows: list[dict[str, Any]], k: int) -> dict[str, Any]:
    def ratio(hit: int, total: int) -> str:
        return f"{hit}/{total}" + (f" ({hit / total:.0%})" if total else "")

    cat = [r for r in rows if r["expectation"] in CATALOG_CLASSES]
    abstain = [r for r in rows if r["expectation"] == "ABSTAIN_EXPECTED"]
    judged = [r for r in rows if r["judge"]["catalog_offered"]]
    good = sum(
        1
        for r in judged
        if set(r["judge"]["catalog_offered"]) & set(r["expected"])
        and not r["judge"]["incompatible"]
    )
    pairs: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        if r.get("pair"):
            pairs.setdefault(r["pair"], []).append(r)
    parity = [
        p
        for p in pairs.values()
        if len(p) == 2 and p[0]["judge"]["hitk"] == p[1]["judge"]["hitk"]
    ]
    by_lang = {
        lang: ratio(
            sum(r["judge"]["hitk"] for r in cat if r["lang"] == lang),
            sum(1 for r in cat if r["lang"] == lang),
        )
        for lang in ("en", "pt", "mixed")
    }
    return {
        "k": k,
        "hit@1 (catalog-expected)": ratio(
            sum(r["judge"]["hit1"] for r in cat), len(cat)
        ),
        f"hit@{k} (catalog-expected)": ratio(
            sum(r["judge"]["hitk"] for r in cat), len(cat)
        ),
        "precision (contexts with a catalog offer)": ratio(good, len(judged)),
        "incompatible offers (contexts)": ratio(
            sum(bool(r["judge"]["incompatible"]) for r in rows), len(rows)
        ),
        "correct abstentions": ratio(
            sum(r["judge"]["abstained"] for r in abstain), len(abstain)
        ),
        "catalog first offer (all)": ratio(
            sum(r["judge"]["first_catalog"] for r in rows), len(rows)
        ),
        "pair parity (same hit@k)": ratio(len(parity), len(pairs)),
        f"hit@{k} by language": by_lang,
    }


async def main_async(args: argparse.Namespace) -> dict[str, Any]:
    hypothesis_planner.RETRIEVAL_ANCHOR_MIN_SCORE = args.score
    hypothesis_planner.RETRIEVAL_ANCHOR_MIN_SHARED = args.shared
    hypothesis_planner.RETRIEVAL_ANCHOR_TOP = args.top
    hypothesis_planner.OBSERVED_TEXT_LIMIT = args.text
    contexts = json.loads(Path(args.contexts).read_text(encoding="utf-8"))["contexts"]
    rows = []
    for context in contexts:
        with tempfile.TemporaryDirectory(prefix="bugatlas-081b-") as data:
            result = await run_context(context, Path(data), args.limit)
        row = {key: context.get(key) for key in ("id", "lang", "pair", "expectation")}
        row["expected"] = context.get("expected_patterns", [])
        row["judge"] = judge(context, result, args.limit)
        row["offers"] = result.get("offers", [])
        row["response_bytes"] = result.get("response_bytes")
        row["detail_bytes"] = result.get("detail_bytes", [])
        if args.trace:
            row["trace"] = result.get("trace", [])
        rows.append(row)
    return {
        "contexts": args.contexts,
        "thresholds": {
            "score": args.score,
            "shared": args.shared,
            "top": args.top,
            "text": args.text,
            "limit": args.limit,
        },
        "metrics": metrics(rows, args.limit),
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("contexts")
    parser.add_argument("--output")
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--score", type=float, default=75.0)
    parser.add_argument("--shared", type=int, default=2)
    parser.add_argument("--top", type=int, default=3)
    parser.add_argument("--text", type=int, default=1000)
    parser.add_argument("--trace", action="store_true")
    args = parser.parse_args()
    report = asyncio.run(main_async(args))
    text = json.dumps(report, indent=1, ensure_ascii=False) + "\n"
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    print(json.dumps(report["metrics"], indent=1, ensure_ascii=False))
    for row in report["rows"]:
        print(
            row["id"],
            row["lang"],
            row["expectation"],
            row["expected"],
            "->",
            [o["pattern"] or "dyn" for o in row["offers"]],
            "strong=",
            row["judge"]["strong"],
        )


if __name__ == "__main__":
    main()
