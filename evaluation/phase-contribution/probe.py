"""Retrieval probe: what does explore_next offer for Pilot-06-like facts?

Synthetic fixtures A-G (fictional products; no pilot data, no browser). Each fixture
saves the same observations in a fresh, isolated session and then asks explore_next
with limit 0, 1, 3 and omitted. Besides the agent-visible answer the probe reads the
planner directly (read-only) to count generated, actionable, anchored and offered
candidates, so a "zero offers" answer can be told apart from "never asked".

Run ``uv run --locked python evaluation/phase-contribution/probe.py [--json]``.
"""

from __future__ import annotations

import asyncio
import json
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas import recommendation
from bugatlas.heuristic_engine import HeuristicEngine
from bugatlas.hypothesis_planner import HypothesisPlanner
from bugatlas.mcp_server import ServerConfig, create_server
from bugatlas.retrieval import Retrieval
from bugatlas.retrieval_index import fingerprint
from bugatlas.sessions.service import SessionService

ROOT = Path(__file__).resolve().parents[2]
COMMERCE = re.compile(
    r"\b(price|pricing|order|orders|checkout|refund|cart|discount|invoice|payment|tax|coupon)s?\b",
    re.IGNORECASE,
)
LIMITS: tuple[int | None, ...] = (0, 1, 3, None)


def obs(text: str, target: str, component: str, operation: str, **extra: Any) -> dict:
    item = {
        "text": text,
        "target": target,
        "component": component,
        "operation": operation,
        "evidence": [extra.pop("label", re.sub(r"\W+", "-", text.lower())[:40])],
    }
    item.update(extra)
    return item


# Each fixture: start arguments, observation batches (each one explore_next save),
# and optional outcomes recorded between batches (list of (after_batch, record args)).
FIXTURES: dict[str, dict[str, Any]] = {
    "A": {
        "context": "Declared limit 1 to 10 time slots; one slot created and reopened; upper limit untested",
        "start": {
            "objective": "Explore booking rules in a fictional facilities console",
            "environment": "Lab",
            "plan": [
                {
                    "target": "Booking rules",
                    "component": "form",
                    "operations": ["create", "read", "update"],
                },
                {
                    "target": "Booking rules",
                    "component": "data_table",
                    "operations": ["read"],
                },
            ],
        },
        "batches": [
            [
                obs(
                    "Rule form states: each rule accepts 1 to 10 time slots",
                    "Booking rules",
                    "form",
                    "create",
                    source="requirement",
                    entity="rule R1",
                    attribute="time slots",
                    key="req",
                ),
                obs(
                    "Created rule R1 with one time slot 08:00-09:00",
                    "Booking rules",
                    "form",
                    "create",
                    entity="rule R1",
                    attribute="time slots",
                    value=1,
                    key="made",
                ),
                obs(
                    "Reopened rule R1 shows one time slot 08:00-09:00",
                    "Booking rules",
                    "form",
                    "read",
                    entity="rule R1",
                    attribute="time slots",
                    value=1,
                    key="reread",
                ),
                obs(
                    "Add slot button adds a second empty row",
                    "Booking rules",
                    "form",
                    "update",
                    entity="rule R1",
                    key="addrow",
                ),
            ]
        ],
    },
    "B": {
        "context": "Two independent fields; one edited, the other expected unchanged",
        "start": {
            "objective": "Explore profile editing in a fictional staff directory",
            "environment": "Lab",
            "plan": [
                {
                    "target": "Staff",
                    "component": "form",
                    "operations": ["read", "update"],
                }
            ],
        },
        "batches": [
            [
                obs(
                    "Before edit: title Analyst, phone extension 4410",
                    "Staff",
                    "form",
                    "read",
                    entity="person P7",
                    attribute="title",
                    value="Analyst",
                    key="before",
                ),
                obs(
                    "Changed only title to Lead and saved",
                    "Staff",
                    "form",
                    "update",
                    entity="person P7",
                    attribute="title",
                    value="Lead",
                    key="edit",
                ),
                obs(
                    "After reload: title Lead, phone extension 4410",
                    "Staff",
                    "form",
                    "read",
                    entity="person P7",
                    attribute="title",
                    value="Lead",
                    key="after",
                ),
            ]
        ],
        "relations": [
            {
                "kind": "sequence",
                "between": ["before", "edit", "after"],
                "source": "observed",
            }
        ],
    },
    "C": {
        "context": "Same device shown in a list and a detail screen with equal values",
        "start": {
            "objective": "Explore device records in a fictional monitoring console",
            "environment": "Lab",
            "plan": [
                {
                    "target": "Devices",
                    "component": "data_table",
                    "operations": ["read"],
                },
                {
                    "target": "Device detail",
                    "component": "form",
                    "operations": ["read", "update"],
                },
            ],
        },
        "batches": [
            [
                obs(
                    "List shows device D3 with label Lobby sensor and status Online",
                    "Devices",
                    "data_table",
                    "read",
                    entity="device D3",
                    attribute="label",
                    value="Lobby sensor",
                    key="list",
                ),
                obs(
                    "Detail of device D3 shows label Lobby sensor and status Online",
                    "Device detail",
                    "form",
                    "read",
                    entity="device D3",
                    attribute="label",
                    value="Lobby sensor",
                    key="detail",
                ),
            ]
        ],
        "relations": [
            {"kind": "shared_data", "between": ["list", "detail"], "source": "observed"}
        ],
    },
    "D": {
        "context": "Disposable record deleted; checked absent in grid and in another screen's selector",
        "start": {
            "objective": "Explore label lifecycle in a fictional asset register",
            "environment": "Lab",
            "plan": [
                {
                    "target": "Labels",
                    "component": "form",
                    "operations": ["create", "delete"],
                },
                {
                    "target": "Labels",
                    "component": "data_table",
                    "operations": ["read"],
                },
                {
                    "target": "Assets",
                    "component": "selector",
                    "operations": ["read"],
                },
            ],
        },
        "batches": [
            [
                obs(
                    "Created label Temp-QA",
                    "Labels",
                    "form",
                    "create",
                    entity="label Temp-QA",
                    key="made",
                ),
                obs(
                    "Grid lists label Temp-QA",
                    "Labels",
                    "data_table",
                    "read",
                    entity="label Temp-QA",
                    key="listed",
                ),
                obs(
                    "Asset label selector offers Temp-QA",
                    "Assets",
                    "selector",
                    "read",
                    entity="label Temp-QA",
                    key="offered",
                ),
                obs(
                    "Deleted label Temp-QA after confirmation",
                    "Labels",
                    "form",
                    "delete",
                    entity="label Temp-QA",
                    key="gone",
                ),
                obs(
                    "Reloaded grid no longer lists Temp-QA",
                    "Labels",
                    "data_table",
                    "read",
                    entity="label Temp-QA",
                    absent=True,
                    key="gridabsent",
                ),
                obs(
                    "Asset label selector no longer offers Temp-QA",
                    "Assets",
                    "selector",
                    "read",
                    entity="label Temp-QA",
                    absent=True,
                    key="selabsent",
                ),
            ]
        ],
        "relations": [
            {
                "kind": "shared_data",
                "between": ["listed", "offered"],
                "source": "observed",
            },
            {
                "kind": "sequence",
                "between": ["gone", "gridabsent", "selabsent"],
                "source": "observed",
            },
        ],
    },
    "E": {
        "context": "Generic admin console (users, audit log, network rules); no commerce words",
        "start": {
            "objective": "Explore administration screens in a fictional gateway console",
            "environment": "Lab",
            "plan": [
                {
                    "target": "Access rules",
                    "component": "form",
                    "operations": ["create", "read", "update"],
                },
                {
                    "target": "Audit log",
                    "component": "data_table",
                    "operations": ["read"],
                },
            ],
        },
        "batches": [
            [
                obs(
                    "Access rule form has name, source network, port and action allow or deny",
                    "Access rules",
                    "form",
                    "create",
                    entity="rule AR-1",
                    key="form",
                ),
                obs(
                    "Saved rule AR-1 allowing port 8443 from network 10.0.0.0/24",
                    "Access rules",
                    "form",
                    "create",
                    entity="rule AR-1",
                    attribute="port",
                    value="8443",
                    key="made",
                ),
                obs(
                    "Audit log shows an entry for rule AR-1 created by admin",
                    "Audit log",
                    "data_table",
                    "read",
                    entity="rule AR-1",
                    key="audit",
                ),
            ]
        ],
        "relations": [
            {"kind": "shared_data", "between": ["made", "audit"], "source": "observed"}
        ],
    },
    "G": {
        "context": "Single vague note, no component or operation",
        "start": {
            "objective": "Explore settings in a fictional console",
            "environment": "Lab",
            "plan": [
                {
                    "target": "Settings",
                    "component": "form",
                    "operations": ["read", "update"],
                }
            ],
        },
        "batches": [["Settings page has several tabs"]],
    },
}
# A2: the same stated limit saved without an attribute; A3: saved as a plain
# observed note (not a requirement), which is never read as a limit.
FIXTURES["A2"] = {
    **FIXTURES["A"],
    "context": "As A, requirement saved without attribute",
    "batches": [
        [
            {
                k: v
                for k, v in FIXTURES["A"]["batches"][0][0].items()
                if k != "attribute"
            },
            *FIXTURES["A"]["batches"][0][1:],
        ]
    ],
}
FIXTURES["A3"] = {
    **FIXTURES["A"],
    "context": "As A, the limit saved as an observed note (no source requirement)",
    "batches": [
        [
            {
                k: v
                for k, v in FIXTURES["A"]["batches"][0][0].items()
                if k not in {"attribute", "source"}
            },
            *FIXTURES["A"]["batches"][0][1:],
        ]
    ],
}
# F: A plus own tests that exercised the declared range at both ends.
FIXTURES["F"] = {
    **FIXTURES["A"],
    "context": "A plus a recorded own test that exercised 10 and 11 slots",
    "batches": [
        FIXTURES["A"]["batches"][0]
        + [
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
                "Eleventh slot rejected: maximum 10 time slots",
                "Booking rules",
                "form",
                "update",
                entity="rule R1",
                attribute="time slots",
                value=11,
                key="eleven",
            ),
        ]
    ],
    "own_test": {
        "on": ("form", "update"),
        "keys": ("ten", "eleven", "req"),
        "variations": ["10 slots", "11 slots", "1 slot"],
    },
}


async def call(client: Any, name: str, args: dict) -> tuple[dict, int, bool]:
    result = await client.call_tool(name, args)
    text = "".join(p.text for p in result.content if p.type == "text")
    body = json.loads(text) if result.isError else (result.structuredContent or {})
    return body, len(text.encode()), bool(result.isError)


def planner_view(
    data: Path, sid: str, index: str = "k.db", store: str = "s.db"
) -> dict[str, Any]:
    """Read-only: candidates generated before and after anchoring/ranking."""
    engine = Retrieval(ROOT / "knowledge", data / index)
    rules = HeuristicEngine(ROOT / "knowledge", engine)
    sessions = SessionService(
        data / store,
        fingerprint(engine.catalog),
        retrieval=engine,
        planner=rules,
        routine3=True,
    )
    planner = HypothesisPlanner(rules)
    planned = recommendation.candidate_plan(planner, sessions, sid)
    generated = planned.plan.candidates
    actionable = [c for c in generated if c.state in recommendation.ACTIONABLE]
    pairs, unanchored, _ = recommendation.shortlist(planner, sessions, sid)
    return {
        "generated": len(generated),
        "by_source": dict(Counter(c.source for c in generated)),
        "actionable": len(actionable),
        "anchored": len(pairs),
        "unanchored": unanchored,
        "top": [c.objective[:70] for c, _ in pairs[:5]],
        "commerce_in_generated": sorted(
            {
                c.objective[:60]
                for c in generated
                if COMMERCE.search(" ".join((c.objective, c.oracle, *c.procedure)))
            }
        )[:5],
    }


async def probe(name: str, limit: int | None) -> dict[str, Any]:
    fixture = FIXTURES[name]
    with tempfile.TemporaryDirectory() as tmp:
        data = Path(tmp)
        config = ServerConfig(
            root=ROOT / "knowledge",
            index=data / "k.db",
            session_store=data / "s.db",
            offer_store=data / "o.db",
            telemetry_store=data / "t.db",
            tool_profile="routine-3",
        )
        async with create_connected_server_and_client_session(
            create_server(config)
        ) as client:
            start, _, err = await call(client, "start_exploration", fixture["start"])
            assert not err, start
            sid = start["session_id"]
            answer: dict = {}
            size = 0
            ids: dict[str, str] = {}
            own_test = None
            for index, batch in enumerate(fixture["batches"]):
                last = index == len(fixture["batches"]) - 1
                args: dict[str, Any] = {"session_id": sid, "observations": batch}
                if last and fixture.get("relations"):
                    args["relations"] = fixture["relations"]
                if not last or "own_test" in fixture:
                    args["limit"] = 0
                elif limit is not None:
                    args["limit"] = limit
                answer, size, err = await call(client, "explore_next", args)
                assert not err, answer
                ids.update((answer.get("saved") or {}).get("ids", {}))
            if "own_test" in fixture:
                spec = fixture["own_test"]
                record, _, err = await call(
                    client,
                    "record_outcomes",
                    {
                        "session_id": sid,
                        "outcomes": [
                            {
                                "discovery": {
                                    "component": spec["on"][0],
                                    "operation": spec["on"][1],
                                    "title": "Slot count boundary",
                                    "expected": "Ten slots save; the eleventh is rejected",
                                    "expected_source": "Declared range on the form",
                                    "observation_ids": [ids[k] for k in spec["keys"]],
                                },
                                "outcome": "passed",
                                "summary": "Both ends behave as declared",
                                "variations": spec["variations"],
                                "evidence": [{"ref": "ten.png", "shows": "Saved"}],
                            }
                        ],
                    },
                )
                own_test = record.get("error") if err else "recorded"
                ask: dict[str, Any] = {"session_id": sid}
                if limit is not None:
                    ask["limit"] = limit
                answer, size, err = await call(client, "explore_next", ask)
                assert not err, answer
            view = planner_view(data, sid)
            finish, _, _ = await call(client, "finish_exploration", {"session_id": sid})
    offered = answer.get("candidates") or []
    text = json.dumps(offered)
    return {
        "fixture": name,
        "limit": "omitted" if limit is None else limit,
        "offers": len(offered),
        "titles": [c["title"][:70] for c in offered],
        "deferred": answer.get("deferred") or {},
        "stop": (answer.get("stop") or "")[:90] or None,
        "context_keys": sorted((answer.get("context") or {}).keys()),
        "bytes": size,
        "commerce_offered": bool(COMMERCE.search(text)),
        "finish_offered": (finish.get("gaps") or {}).get("offered_not_executed"),
        "own_test": own_test,
        "planner": view,
    }


async def main() -> list[dict[str, Any]]:
    rows = []
    for name in sorted(FIXTURES):
        for limit in LIMITS:
            rows.append(await probe(name, limit))
    return rows


if __name__ == "__main__":
    rows = asyncio.run(main())
    if "--json" in sys.argv:
        print(json.dumps(rows, indent=1))
    else:
        for r in rows:
            p = r["planner"]
            print(
                f"{r['fixture']} limit={r['limit']!s:7} offers={r['offers']} gen={p['generated']} act={p['actionable']} anch={p['anchored']} unanch={p['unanchored']} bytes={r['bytes']} deferred={r['deferred']} commerce={r['commerce_offered']}"
            )
            for t in r["titles"]:
                print("    -", t)
