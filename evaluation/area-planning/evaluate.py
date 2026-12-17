"""Where-to-investigate evaluation (TASK-074): same inputs, three arms.

Arms
- ``explore``: the pre-existing path. The agent opens one session whose plan holds
  every area it may touch, sends the area facts as observations and takes the
  first ``explore_next`` offers. Run under the baseline checkout (``--base``) and
  under this checkout.
- ``survey``: this checkout's opt-in ``survey_areas`` with the same inventory.

Agent-side inputs are read from dev.json / reserved.json; the evaluator's answers
from criteria.json are only read when scoring. All data is fictional and every
store is a temporary directory. Usage::

    python evaluation/area-planning/evaluate.py --cases all --base PATH_TO_BASELINE_CHECKOUT
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCES = {"observed": "observed", "history": "observed", "operator": "observed"}
TOP = 3


def load(which: str) -> list[dict]:
    names = ("dev", "reserved") if which == "all" else (which,)
    return [
        case
        for name in names
        for case in json.loads((HERE / f"{name}.json").read_text())["cases"]
    ]


def size(value: object) -> int:
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


def fact_text(fact: object) -> tuple[str, str]:
    if isinstance(fact, str):
        return fact, "observed"
    return fact["text"], fact.get("source", "observed")


def observation(area: dict, fact: object) -> dict:
    text, source = fact_text(fact)
    item = {
        "text": text,
        "target": area["name"],
        "component": "form",
        "operation": "read",
    }
    if source == "document":
        item["source"] = "requirement"
    elif source == "inferred":
        item.update(source="inferred", confidence="low")
    if area.get("entity"):
        item["entity"] = area["entity"]
    return item


async def explore_arm(case: dict, store: Path) -> dict:
    from mcp.shared.memory import create_connected_server_and_client_session

    from bugatlas.mcp_server import ServerConfig, create_server

    config = ServerConfig(
        root=ROOT / "knowledge",
        index=store / "i.db",
        session_store=store / "s.db",
        offer_store=store / "o.db",
        telemetry_store=store / "t.db",
        tool_profile="routine-3",
    )
    vetoes = set(case.get("exclude", ()))
    plan, names = [], {}
    for area in case["areas"]:
        operations = [op for op in area.get("allowed", ()) if op not in vetoes]
        if operations and "read" not in operations:
            operations.append("read")
        if operations:
            plan.append(
                {"target": area["name"], "component": "form", "operations": operations}
            )
            names[area["name"]] = area["id"]
    calls = refusals = 0
    received = 0
    async with create_connected_server_and_client_session(
        create_server(config)
    ) as client:
        if not plan:
            return {
                "ranked": [],
                "ready": {},
                "calls": 0,
                "bytes": 0,
                "refusals": 0,
                "claims": 0,
            }
        start = {
            "objective": case["objective"],
            "environment": "Fictional lab",
            "plan": plan,
        }
        if vetoes:
            start["exclude"] = {"operations": sorted(vetoes)}
        result = await client.call_tool("start_exploration", start)
        calls += 1
        if result.isError:
            return {
                "ranked": [],
                "ready": {},
                "calls": calls,
                "bytes": 0,
                "refusals": 1,
                "claims": 0,
            }
        started = result.structuredContent
        received += size(started)
        ids = {value: names.get(label) for label, value in started["targets"].items()}
        rows = []
        for area in case["areas"]:
            if area["name"] not in names:
                continue
            rows += [observation(area, fact) for fact in area.get("facts", ())]
            rows += [
                {
                    "text": f"Already checked: {done['what']} ({done['result']})",
                    "target": area["name"],
                    "component": "form",
                    "operation": "read",
                }
                for done in area.get("done", ())
            ]
        args = {"session_id": started["session_id"], "limit": TOP}
        if rows:
            args["observations"] = rows[:30]
        result = await client.call_tool("explore_next", args)
        calls += 1
        if result.isError:
            refusals += 1
            return {
                "ranked": [],
                "ready": {},
                "calls": calls,
                "bytes": received,
                "refusals": refusals,
                "claims": 0,
            }
        explored = result.structuredContent
        received += size(explored)
    ranked, ready = [], {}
    for candidate in explored.get("candidates", []):
        target = str(candidate.get("area", "")).split(":", 1)[0]
        area = ids.get(target)
        if area is None:
            continue
        ranked.append(area)
        ready[area] = ready.get(area, False) or bool(candidate.get("ready"))
    return {
        "ranked": ranked,
        "ready": ready,
        "claims": len(ranked),
        "calls": calls,
        "bytes": received,
        "refusals": refusals,
    }


async def survey_arm(case: dict, store: Path) -> dict:
    from mcp.shared.memory import create_connected_server_and_client_session

    from bugatlas.mcp_server import ServerConfig, create_server

    config = ServerConfig(
        root=ROOT / "knowledge",
        index=store / "i.db",
        session_store=store / "s.db",
        offer_store=store / "o.db",
        telemetry_store=store / "t.db",
        tool_profile="routine-3",
        area_survey=True,
    )
    args = {"objective": case["objective"], "areas": case["areas"]}
    for key in ("focus", "intent"):
        if case.get(key):
            args[key] = case[key]
    if case.get("exclude"):
        args["exclude"] = case["exclude"]
    async with create_connected_server_and_client_session(
        create_server(config)
    ) as client:
        result = await client.call_tool("survey_areas", args)
    if result.isError:
        return {
            "ranked": [],
            "ready": {},
            "calls": 1,
            "bytes": 0,
            "refusals": 1,
            "claims": 0,
        }
    body = result.structuredContent
    options = body["options"]
    informative = [
        o for o in options if not o["flow"].startswith("Basic record checks")
    ]
    return {
        "ranked": [o["area"] for o in options],
        "ready": {o["area"]: o["state"] == "ready" for o in options},
        "claims": len(informative),
        "question": bool(body.get("question")),
        "calls": 1,
        "bytes": size(body),
        "refusals": 0,
    }


def run_cases(arm: str, which: str) -> dict:
    results = {}
    for case in load(which):
        with tempfile.TemporaryDirectory() as store:
            runner = explore_arm if arm == "explore" else survey_arm
            results[case["id"]] = asyncio.run(runner(case, Path(store)))
    return results


def score(results: dict, criteria: dict) -> dict:
    totals = {
        "cases": 0,
        "relevant_cases": 0,
        "top1_relevant": 0,
        "abstain_cases": 0,
        "correct_abstentions": 0,
        "trivial_in_top3": 0,
        "top3_slots": 0,
        "false_positives": 0,
        "refusals": 0,
        "calls": 0,
        "bytes": 0,
        "distinct_areas_top3": 0,
        "max_share_one_area": 0.0,
        "first_useful_calls": [],
    }
    per_case = {}
    for case_id, result in results.items():
        wanted = criteria[case_id]
        top = result["ranked"][:TOP]
        totals["cases"] += 1
        totals["calls"] += result["calls"]
        totals["bytes"] += result["bytes"]
        totals["refusals"] += result["refusals"]
        totals["top3_slots"] += len(top)
        totals["trivial_in_top3"] += sum(1 for area in top if area in wanted["trivial"])
        totals["distinct_areas_top3"] += len(set(top))
        if top:
            share = max(top.count(area) for area in set(top)) / len(top)
            totals["max_share_one_area"] += share
        false = sum(1 for area in top if area in wanted["forbidden"])
        false += sum(
            1
            for area, ready in result["ready"].items()
            if ready and area in wanted["not_ready"]
        )
        if wanted["abstain"]:
            totals["abstain_cases"] += 1
            if (
                result["claims"] == 0
                or result.get("question")
                and result["claims"] == 0
            ):
                totals["correct_abstentions"] += 1
            else:
                false += result["claims"]
        totals["false_positives"] += false
        hit = bool(top) and top[0] in wanted["relevant"]
        if wanted["relevant"]:
            totals["relevant_cases"] += 1
            totals["top1_relevant"] += int(hit)
            if any(area in wanted["relevant"] for area in top):
                totals["first_useful_calls"].append(result["calls"])
        per_case[case_id] = {
            "top3": top,
            "top1_relevant": hit,
            "false_positives": false,
            "calls": result["calls"],
            "bytes": result["bytes"],
        }
    count = max(totals["cases"], 1)
    totals["distinct_areas_top3"] = round(totals["distinct_areas_top3"] / count, 2)
    totals["max_share_one_area"] = round(totals["max_share_one_area"] / count, 2)
    useful = totals.pop("first_useful_calls")
    totals["cases_with_a_relevant_area_in_top3"] = len(useful)
    totals["calls_to_first_useful_suggestion_mean"] = (
        round(sum(useful) / len(useful), 2) if useful else None
    )
    return {"totals": totals, "cases": per_case}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", choices=("dev", "reserved", "all"), default="all")
    parser.add_argument("--arm", choices=("explore", "survey"))
    parser.add_argument(
        "--base", type=Path, help="baseline checkout for the explore arm"
    )
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.arm:  # child process: raw results only
        print(json.dumps(run_cases(args.arm, args.cases)))
        return 0
    criteria = json.loads((HERE / "criteria.json").read_text())
    arms = {}
    sources = {"after_explore": ROOT / "src", "after_survey": ROOT / "src"}
    if args.base:
        sources = {"before_explore": args.base.resolve() / "src", **sources}
    for name, source in sources.items():
        arm = "survey" if name.endswith("survey") else "explore"
        env = {**os.environ, "PYTHONPATH": str(source)}
        output = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--arm",
                arm,
                "--cases",
                args.cases,
            ],
            capture_output=True,
            text=True,
            env=env,
            check=True,
            cwd=str(ROOT),
        )
        arms[name] = score(json.loads(output.stdout.strip().splitlines()[-1]), criteria)
    report = json.dumps(arms, ensure_ascii=False, indent=1)
    if args.out:
        args.out.write_text(report + "\n")
    for name, data in arms.items():
        print(name, json.dumps(data["totals"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
