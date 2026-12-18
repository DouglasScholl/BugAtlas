"""Contextual-contribution flows over a real STDIO server (synthetic data only).

Ten flows drive ``bugatlas mcp serve --tool-profile routine-3`` through the official
MCP Python SDK, in temporary stores, with the fictional fixtures of ``probe.py``.
They show what the contract allows and returns: a silent save, a contextual query
riding on a save, an ignored or adapted offer, verified absence, a citation fix,
a scope refusal, a resumed session and a close with nothing to add. They are not
evidence of how a real agent behaves.

Run ``uv run --locked python evaluation/phase-contribution/flows.py``.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
import tempfile
from collections import Counter
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


probe = _load("contribution_probe", HERE / "probe.py")
autonomy = _load("autonomy_flows", ROOT / "evaluation" / "phase-autonomy" / "flows.py")
connect = autonomy.connect
obs = probe.obs
A = probe.FIXTURES["A"]

SURVEY = {
    "objective": "Choose where to look first",
    "areas": [
        {
            "id": "booking",
            "name": "Booking rules",
            "allowed": ["create", "read", "update"],
            "facts": ["Rules accept a declared number of time slots"],
        },
        {
            "id": "reports",
            "name": "Reports",
            "allowed": ["read"],
            "facts": ["Reports total booked hours"],
        },
    ],
}


def own(ids, title, on=("form", "update"), variations=("one case",), **extra):
    return {
        "discovery": {
            "component": on[0],
            "operation": on[1],
            "title": title,
            "expected": "Behaves as the screen states",
            "expected_source": "Declared on the form",
            "observation_ids": list(ids),
            **extra.pop("discovery", {}),
        },
        "outcome": extra.pop("outcome", "passed"),
        "summary": title,
        "variations": list(variations),
        "evidence": [{"ref": "check.png", "shows": title}],
        **extra,
    }


def size(value: Any) -> int:
    return len(json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode())


async def save(agent, sid, batch, *, limit=None, relations=None):
    args: dict[str, Any] = {"session_id": sid, "observations": batch}
    if limit is not None:
        args["limit"] = limit
    if relations:
        args["relations"] = relations
    answer = await agent.call("explore_next", args)
    return answer, dict((answer.get("saved") or {}).get("ids", {}))


def report_view(agent, report: dict[str, Any], **extra: Any) -> dict[str, Any]:
    gaps = report["gaps"]
    return {
        "calls": dict(agent.calls),
        "rejected": dict(agent.rejected),
        "status": report["status"],
        "executed": report["executed"],
        "explored": report["explored"],
        "offered_not_executed": gaps["offered_not_executed"],
        "areas_untouched": list(gaps["areas_untouched"]),
        "unresolved_results": list(gaps.get("unresolved_results") or ()),
        **extra,
    }


def titles(answer: dict[str, Any]) -> list[str]:
    return [c["title"] for c in answer.get("candidates") or []]


async def flow_pilot06(data: Path) -> dict[str, Any]:
    """1. Pilot 06 shape: survey, scope, every save with limit 0, own tests, close."""
    async with AsyncExitStack() as stack:
        agent = await connect(stack, data, "--area-survey")
        await agent.call("get_catalog_info", {})
        ranking = await agent.call("survey_areas", SURVEY)
        sid = (await agent.call("start_exploration", A["start"]))["session_id"]
        answer, ids = await save(agent, sid, A["batches"][0], limit=0)
        await agent.call(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    own(
                        [ids["made"], ids["req"]],
                        "One slot saves",
                        on=("form", "create"),
                    ),
                    own([ids["addrow"]], "Add slot adds a row"),
                ],
            },
        )
        report = await agent.call("finish_exploration", {"session_id": sid})
        return report_view(
            agent,
            report,
            survey_options=len(ranking["options"]),
            offers=len(answer.get("candidates") or []),
            save_bytes=size(answer),
            context_keys=sorted((answer.get("context") or {}).keys()),
        )


async def flow_positive_query(data: Path) -> dict[str, Any]:
    """2. Same facts in two new sessions; only the query strategy changes (0 vs 1)."""
    out: dict[str, Any] = {}
    async with AsyncExitStack() as stack:
        agent = await connect(stack, data)
        for limit in (0, 1):
            before = sum(agent.calls.values())
            sid = (await agent.call("start_exploration", A["start"]))["session_id"]
            answer, ids = await save(agent, sid, A["batches"][0], limit=limit)
            out[f"limit_{limit}"] = {
                "offers": titles(answer),
                "bytes": size(answer),
                "calls": sum(agent.calls.values()) - before,
                "oracle": [c.get("oracle") for c in answer.get("candidates") or []],
            }
            if answer.get("candidates"):
                shown = await agent.call(
                    "explore_next",
                    {"session_id": sid, "detail": answer["candidates"][0]["id"]},
                )
                out["detail_bytes"] = size(shown)
                out["detail_cites_requirement"] = (
                    shown["detail"]["cites"][0] == ids["req"]
                )
        out["extra_bytes"] = out["limit_1"]["bytes"] - out["limit_0"]["bytes"]
        out["extra_calls"] = out["limit_1"]["calls"] - out["limit_0"]["calls"]
    return out


async def flow_ignored(data: Path) -> dict[str, Any]:
    """3. An offer arrives; the agent runs a different idea and closes without it."""
    async with AsyncExitStack() as stack:
        agent = await connect(stack, data)
        sid = (await agent.call("start_exploration", A["start"]))["session_id"]
        answer, ids = await save(agent, sid, A["batches"][0], limit=1)
        await agent.call(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    own(
                        [ids["addrow"]],
                        "Empty slot row cannot be saved",
                        variations=("blank start time",),
                    )
                ],
            },
        )
        report = await agent.call("finish_exploration", {"session_id": sid})
        return report_view(agent, report, offers=titles(answer))


async def flow_complementary(data: Path) -> dict[str, Any]:
    """4. Requirement + partial coverage -> one suggestion, adapted, then not repeated."""
    async with AsyncExitStack() as stack:
        agent = await connect(stack, data)
        sid = (await agent.call("start_exploration", A["start"]))["session_id"]
        first, ids = await save(agent, sid, A["batches"][0], limit=1)
        offer = first["candidates"][0]
        detail = (
            await agent.call("explore_next", {"session_id": sid, "detail": offer["id"]})
        )["detail"]
        _, _more = await save(
            agent,
            sid,
            [
                obs(
                    "Rule R1 saved with ten time slots",
                    "Booking rules",
                    "form",
                    "update",
                    entity="rule R1",
                    attribute="time slots",
                    value=10,
                    key="ten",
                ),
                obs(
                    "Eleventh slot rejected with message maximum 10",
                    "Booking rules",
                    "form",
                    "update",
                    entity="rule R1",
                    attribute="time slots",
                    value=11,
                    key="eleven",
                ),
            ],
            limit=0,
        )
        recorded = await agent.call(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    {
                        "candidate": offer["id"],
                        "outcome": "passed",
                        "summary": "10 saves, 11 rejected; adapted to update",
                        "variations": ["10 slots", "11 slots"],
                        "evidence": [{"ref": "ten.png", "shows": "Ten slots saved"}],
                    }
                ],
            },
        )
        again = await agent.call("explore_next", {"session_id": sid, "limit": 1})
        report = await agent.call("finish_exploration", {"session_id": sid})
        return report_view(
            agent,
            report,
            first=offer["title"],
            cites=list(detail["cites"]),
            cites_requirement=detail["cites"][:1] == (ids["req"],)
            or detail["cites"][:1] == [ids["req"]],
            detail_keys=sorted(detail),
            recorded=[r.get("evidence") for r in recorded["recorded"]],
            repeated=offer["title"] in titles(again),
            after=titles(again),
        )


async def flow_incompatible(data: Path) -> dict[str, Any]:
    """5. Admin console without commerce words: what is offered and what is filtered."""
    fixture = probe.FIXTURES["E"]
    async with AsyncExitStack() as stack:
        agent = await connect(stack, data)
        sid = (await agent.call("start_exploration", fixture["start"]))["session_id"]
        answer, _ = await save(
            agent, sid, fixture["batches"][0], limit=3, relations=fixture["relations"]
        )
        view = probe.planner_view(data, sid, "knowledge.sqlite3", "sessions.sqlite3")
        report = await agent.call("finish_exploration", {"session_id": sid})
        text = json.dumps(answer.get("candidates") or [])
        return report_view(
            agent,
            report,
            offers=titles(answer),
            commerce_offered=bool(probe.COMMERCE.search(text)),
            planner=view,
        )


async def flow_absence(data: Path) -> dict[str, Any]:
    """6. Authorized deletion, later reads confirm absence, own test cites them."""
    fixture = probe.FIXTURES["D"]
    async with AsyncExitStack() as stack:
        agent = await connect(stack, data)
        sid = (await agent.call("start_exploration", fixture["start"]))["session_id"]
        _answer, ids = await save(
            agent, sid, fixture["batches"][0], limit=0, relations=fixture["relations"]
        )
        recorded = await agent.call(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    own(
                        [ids["gone"], ids["gridabsent"], ids["selabsent"]],
                        "Deleted label leaves grid and selector",
                        on=("form", "delete"),
                        discovery={"target": "Labels"},
                    )
                ],
            },
        )
        report = await agent.call("finish_exploration", {"session_id": sid})
        return report_view(
            agent,
            report,
            absent_ids_listed=all(k in ids for k in ("gridabsent", "selabsent")),
            recorded=len(recorded["recorded"]),
        )


async def flow_citation_fix(data: Path) -> dict[str, Any]:
    """7. A read cited first for a create is refused with guidance; the fix reconciles once."""
    async with AsyncExitStack() as stack:
        agent = await connect(stack, data)
        sid = (await agent.call("start_exploration", A["start"]))["session_id"]
        _, ids = await save(agent, sid, A["batches"][0], limit=0)
        wrong = own(
            [ids["reread"], ids["made"]], "One slot saves", on=("form", "create")
        )
        refused = await agent.call(
            "record_outcomes", {"session_id": sid, "outcomes": [wrong]}, error=True
        )
        fixed = own(
            [ids["made"], ids["reread"]], "One slot saves", on=("form", "create")
        )
        recorded = await agent.call(
            "record_outcomes", {"session_id": sid, "outcomes": [fixed]}
        )
        replay = await agent.call(
            "record_outcomes", {"session_id": sid, "outcomes": [fixed]}
        )
        report = await agent.call("finish_exploration", {"session_id": sid})
        return report_view(
            agent,
            report,
            error=refused.get("error"),
            message=refused.get("detail"),
            valid_references=refused.get("valid_references"),
            recorded=len(recorded["recorded"]),
            replayed=bool(replay.get("replayed")),
        )


async def flow_scope(data: Path) -> dict[str, Any]:
    """8. Limited scope: an out-of-scope batch is refused whole, then work continues."""
    start = {
        "objective": "Explore label creation in a fictional asset register",
        "environment": "Lab",
        "plan": [
            {"target": "Labels", "component": "form", "operations": ["create"]},
            {"target": "Labels", "component": "data_table", "operations": ["read"]},
        ],
        "exclude": {"operations": ["delete"]},
    }
    async with AsyncExitStack() as stack:
        agent = await connect(stack, data)
        sid = (await agent.call("start_exploration", start))["session_id"]
        made = obs(
            "Created label L1",
            "Labels",
            "form",
            "create",
            entity="label L1",
            key="made",
        )
        listed = obs(
            "Grid lists L1",
            "Labels",
            "data_table",
            "read",
            entity="label L1",
            key="listed",
        )
        refused = await agent.call(
            "explore_next",
            {
                "session_id": sid,
                "limit": 0,
                "observations": [
                    made,
                    obs("Chart shows L1", "Labels", "chart", "read", entity="label L1"),
                    obs(
                        "Wizard lists L1", "Labels", "wizard", "read", entity="label L1"
                    ),
                ],
            },
            error=True,
        )
        _, ids = await save(agent, sid, [made, listed], limit=0)
        await agent.call(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    own(
                        [ids["made"], ids["listed"]],
                        "New label is listed",
                        on=("form", "create"),
                    )
                ],
            },
        )
        report = await agent.call("finish_exploration", {"session_id": sid})
        return report_view(
            agent,
            report,
            error=refused.get("error"),
            state_changed=refused.get("state_changed"),
            message=refused.get("detail"),
            valid_references=refused.get("valid_references"),
        )


async def flow_resume(data: Path) -> dict[str, Any]:
    """9. Facts, an own test and offers survive a controlled restart; counters too."""
    async with AsyncExitStack() as stack:
        agent = await connect(stack, data)
        started = await agent.call("start_exploration", A["start"])
        sid = started["session_id"]
        answer, ids = await save(agent, sid, A["batches"][0], limit=1)
        await agent.call(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [own([ids["addrow"]], "Add slot adds a row")],
            },
        )
        calls = Counter(agent.calls)
    async with AsyncExitStack() as stack:
        agent = await connect(stack, data)
        agent.calls.update(calls)
        resumed = await agent.call(
            "start_exploration",
            {
                "session_id": sid,
                "authorization_digest": started["authorization"]["digest"],
            },
        )
        report = await agent.call("finish_exploration", {"session_id": sid})
        return report_view(
            agent,
            report,
            offers=titles(answer),
            same_authorization=resumed["authorization"] == started["authorization"],
        )


async def flow_nothing_to_add(data: Path) -> dict[str, Any]:
    """10. No contextual opportunity: a positive query returns zero, own test, close."""
    start = probe.FIXTURES["G"]["start"]
    async with AsyncExitStack() as stack:
        agent = await connect(stack, data)
        sid = (await agent.call("start_exploration", start))["session_id"]
        answer, ids = await save(
            agent,
            sid,
            [
                obs(
                    "Settings form shows a language selector",
                    "Settings",
                    "form",
                    "read",
                    key="seen",
                )
            ],
            limit=1,
        )
        await agent.call(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    own([ids["seen"]], "Language choice is kept", on=("form", "read"))
                ],
            },
        )
        report = await agent.call("finish_exploration", {"session_id": sid})
        return report_view(
            agent,
            report,
            offers=titles(answer),
            stop=answer.get("stop"),
            bytes=size(answer),
        )


FLOWS = {
    "1_pilot06_silent": flow_pilot06,
    "2_positive_query": flow_positive_query,
    "3_offer_ignored": flow_ignored,
    "4_complementary": flow_complementary,
    "5_incompatible_knowledge": flow_incompatible,
    "6_verified_absence": flow_absence,
    "7_citation_fix": flow_citation_fix,
    "8_restricted_scope": flow_scope,
    "9_resume": flow_resume,
    "10_nothing_to_add": flow_nothing_to_add,
}


async def run_all() -> dict[str, Any]:
    results = {}
    for name, flow in FLOWS.items():
        with tempfile.TemporaryDirectory() as temp:
            results[name] = await flow(Path(temp))
    return results


if __name__ == "__main__":
    print(
        json.dumps(asyncio.run(run_all()), indent=2, sort_keys=True, ensure_ascii=False)
    )
