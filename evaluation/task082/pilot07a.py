"""Synthetic, deterministic reconstruction of the Pilot 07A routine-3 call sequence.

APPROXIMATION. The pilot's payloads were not kept. Targets, titles, quotes,
entities, conditions and evidence labels below are invented stand-ins for a
fictional mail-gateway admin; only the *transitions* (which tool, how many
facts, which limit, which kind of refusal, what was resent) follow the pilot
record. Nothing here is a transcript. See ``pilot07a_map.md``.

Two trails share the same functional content:

* ``historical``: the pilot's order, invalid inputs included. Each step names
  the outcome the pilot saw (``ok`` or an error code) so a test can tell
  which refusals must stay refusals.
* ``correct``: the same facts and results sent the way the contract asks, with
  the fewest resends and no lost evidence.

Run against any tree with its own interpreter::

    <tree>/.venv/bin/python evaluation/task082/pilot07a.py --root <tree> \
        --trail historical --output out.json [--stdio]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import tempfile
from collections.abc import Awaitable, Callable
from contextlib import AsyncExitStack
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Any

State = dict[str, Any]
Args = Callable[[State], dict[str, Any]]
Call = Callable[[str, dict[str, Any]], Awaitable[tuple[bool, dict[str, Any]]]]

DNS = "DNS records"
LISTS = "Address lists"
GRID = "Delivery report"


@dataclass
class Step:
    n: str  # pilot call number (string: "7", "9b")
    tool: str
    args: Args
    pilot: str  # outcome the pilot saw: "ok" or an error code / "schema"
    note: str = ""
    keep: tuple[str, ...] = field(default_factory=tuple)


def sid(s: State) -> str:
    return str(s["session_id"])


def ids(s: State, *keys: str) -> list[str]:
    return [s["ids"][k] for k in keys]


def obs(
    key: str, text: str, target: str, component: str, operation: str, **extra: Any
) -> dict[str, Any]:
    item = {
        "key": key,
        "text": text,
        "target": target,
        "component": component,
        "operation": operation,
    }
    item.update(extra)
    return item


# --- shared functional content (approximations) ------------------------------

SURVEY = {
    "objective": "Functional exploration of a fictional mail gateway admin",
    "budget": 20,
    "areas": [
        {
            "id": "antispam",
            "name": "Anti-spam policy",
            "allowed": ["read", "update"],
            "facts": ["Score threshold and action per policy are shown"],
        },
        {
            "id": "dns",
            "name": "DNS records",
            "allowed": ["create", "read", "update", "delete"],
            "facts": ["Local zone records with name, type, value and TTL"],
        },
        {
            "id": "lists",
            "name": "Address lists",
            "allowed": ["create", "read", "update", "delete"],
            "facts": ["Allow and block lists accept addresses, domains and masks"],
        },
        {
            "id": "grid",
            "name": "Delivery report",
            "allowed": ["read"],
            "facts": ["Read-only grid of recent deliveries"],
        },
        {
            "id": "users",
            "name": "Admin users",
            "allowed": ["read"],
            "facts": ["Only the current admin is listed"],
        },
        {
            "id": "backup",
            "name": "Backup",
            "allowed": [],
            "facts": ["Restore is not permitted in this lab"],
        },
    ],
}

START = {
    "objective": "Explore DNS records, address lists and the delivery report with synthetic data",
    "environment": "Synthetic local lab",
    "plan": [
        {
            "target": DNS,
            "component": "form",
            "operations": ["create", "read", "update", "delete"],
            "discover_conditions": True,
        },
        {
            "target": LISTS,
            "component": "data_table",
            "operations": ["create", "read", "update", "delete"],
            "discover_conditions": True,
        },
        {"target": GRID, "component": "data_table", "operations": ["read"]},
    ],
    "exclude": {"operations": ["restore"]},
    "effort": {"investigations": 20},
}

C4 = [
    obs(
        "a_create",
        "Created A record mx-a with value 192.0.2.10 and TTL 3600; it shows in the list",
        DNS,
        "form",
        "create",
        entity="mx-a",
        evidence=["dns-create.png"],
    ),
    obs(
        "ttl_rule",
        "The form states TTL must be between 60 and 86400 seconds",
        DNS,
        "form",
        "create",
        source="requirement",
        attribute="ttl",
    ),
    obs(
        "ttl_low",
        "Creating with TTL 59 is refused with 'TTL out of range'",
        DNS,
        "form",
        "create",
        entity="mx-b",
        condition="boundary",
        evidence=["dns-ttl59.png"],
    ),
    obs(
        "a_edit",
        "Editing mx-a value to 192.0.2.11 saves and the list shows the new value",
        DNS,
        "form",
        "update",
        entity="mx-a",
        evidence=["dns-edit.png"],
    ),
    obs(
        "dup_exact",
        "Creating a second A record mx-a 192.0.2.11 with the same TTL is accepted; two identical rows show",
        DNS,
        "form",
        "create",
        entity="mx-a",
        condition="duplicate",
        evidence=["dns-dup.png"],
    ),
]

C5_OBS = [
    obs(
        "ttl_edit",
        "Editing mx-a TTL to 59 is accepted and saved without a message",
        DNS,
        "form",
        "update",
        entity="mx-a",
        evidence=["dns-edit-ttl59.png"],
    ),
    obs(
        "ttl_reload",
        "After reload mx-a shows TTL 59",
        DNS,
        "form",
        "read",
        entity="mx-a",
        evidence=["dns-reload.png"],
    ),
    obs(
        "cname_conflict",
        "Creating CNAME mx-a while A record mx-a exists is refused with 'name in use'",
        DNS,
        "form",
        "create",
        entity="mx-a",
        condition="type conflict",
        evidence=["dns-cname.png"],
    ),
]
REL_BARE = [
    {
        "kind": "same rule, different path",
        "between": ["ttl_low", "ttl_edit"],
        "text": "TTL rule enforced on create but not on edit",
    },
    {"kind": "same record", "between": ["ttl_edit", "ttl_reload"]},
]
REL_OK = [dict(r, source="observed") for r in REL_BARE]

C12 = [
    obs(
        "clear_ttl",
        "Clearing the TTL field on edit and saving keeps the old TTL with no message",
        DNS,
        "form",
        "update",
        entity="mx-a",
        condition="empty_data",
        evidence=["dns-clear.png"],
    ),
    obs(
        "auto_select",
        "Opening a row for edit also ticked its row checkbox; undo restored the text but left 'unsaved changes' shown",
        DNS,
        "form",
        "update",
        entity="mx-a",
        evidence=["dns-select.png"],
    ),
]
C13 = [
    obs(
        "batch_add",
        "Pasting three addresses on separate lines into the block list adds three rows",
        LISTS,
        "data_table",
        "create",
        entity="block-list",
        evidence=["list-batch.png"],
    ),
    obs(
        "dedup",
        "Adding Bob@Example.test when bob@example.test exists shows 'already listed'",
        LISTS,
        "data_table",
        "create",
        entity="block-list",
        condition="duplicate",
        evidence=["list-dedup.png"],
    ),
    obs(
        "mask",
        "A mask 198.51.100.0/24 is accepted and 198.51.100.7 is then refused as covered",
        LISTS,
        "data_table",
        "create",
        entity="block-list",
        evidence=["list-mask.png"],
    ),
    obs(
        "classify",
        "Each row is labelled Address, Domain or Mask automatically",
        LISTS,
        "data_table",
        "read",
        entity="block-list",
        evidence=["list-classify.png"],
    ),
]
C14 = [
    obs(
        "opposite",
        "Adding carol@example.test to the allow list while it is in the block list is accepted with no warning",
        LISTS,
        "data_table",
        "create",
        entity="carol@example.test",
        condition="type conflict",
        evidence=["list-opposite.png"],
    ),
    obs(
        "opp_edit",
        "Editing the allow entry to carol2@example.test saves; the block entry is unchanged",
        LISTS,
        "data_table",
        "update",
        entity="carol@example.test",
        evidence=["list-opp-edit.png"],
    ),
    obs(
        "feedback",
        "The allow add shows 'Saved' while the block add showed 'Entry added'",
        LISTS,
        "data_table",
        "read",
        entity="carol@example.test",
        evidence=["list-feedback.png"],
    ),
    obs(
        "dup_id",
        "Two rows show the same internal number 17 in the allow list",
        LISTS,
        "data_table",
        "read",
        entity="allow-list",
        evidence=["list-dupid.png"],
    ),
    obs(
        "cleanup",
        "Deleted my synthetic entries; both lists show their initial rows",
        LISTS,
        "data_table",
        "delete",
        entity="allow-list",
        evidence=["list-cleanup.png"],
    ),
]
C17 = [
    obs(
        "grid_read",
        "The delivery report shows 25 rows sorted by time with no edit controls",
        GRID,
        "data_table",
        "read",
        entity="report",
        evidence=["grid.png"],
    ),
    obs(
        "grid_cols",
        "Column headers sort but the sort arrow does not change on the Status column",
        GRID,
        "data_table",
        "read",
        entity="report",
        evidence=["grid-sort.png"],
    ),
]


def confirmed_edit_ttl(
    s: State, cite: list[str], condition: str | None = None
) -> dict[str, Any]:
    discovery: dict[str, Any] = {
        "target": DNS,
        "component": "form",
        "operation": "update",
        "title": "Edit accepts TTL below the stated minimum",
        "expected": "TTL below 60 is refused on edit as on create",
        "expected_source": "Form text: TTL between 60 and 86400",
        "observation_ids": cite,
    }
    if condition:
        discovery["condition"] = condition
    return {
        "discovery": discovery,
        "outcome": "confirmed_defect",
        "summary": "Edit saved TTL 59 and it persisted after reload; create refuses 59",
        "variations": ["TTL 59 on edit", "reload after save"],
        "evidence": [{"ref": "dns-edit-ttl59.png", "shows": "TTL 59 saved"}],
        "confidence": "high",
        "finding": {
            "title": "Edit accepts TTL below the stated minimum",
            "steps": ["Edit record mx-a", "Set TTL 59 and save", "Reload"],
            "reproducibility": "2/2",
            "confidence_rationale": "Create refuses the same value; edit persists it",
        },
    }


def suspected_dup(
    cite: list[str],
    title: str = "Exact duplicate record accepted",
    variations: tuple[str, ...] = ("same name type value TTL", "list after reload"),
) -> dict[str, Any]:
    return {
        "discovery": {
            "target": DNS,
            "component": "form",
            "operation": "create",
            "condition": "duplicate",
            "title": title,
            "expected": "An identical record is refused or merged",
            "expected_source": "CNAME conflict is refused for the same name",
            "observation_ids": cite,
        },
        "outcome": "suspected_defect",
        "summary": "Two identical A records saved",
        "variations": list(variations),
        "confidence": "medium",
    }


def passed_limits(
    cite: list[str],
    title: str = "TTL limits enforced on create",
    variations: tuple[str, ...] = ("TTL 59", "TTL 3600"),
    condition: str | None = None,
) -> dict[str, Any]:
    return {
        "discovery": {
            "target": DNS,
            "component": "form",
            "operation": "create",
            **({"condition": condition} if condition else {}),
            "title": title,
            "expected": "TTL outside 60..86400 is refused on create",
            "expected_source": "Form text",
            "observation_ids": cite,
        },
        "outcome": "passed",
        "summary": "TTL 59 refused and 3600 accepted on create",
        "variations": list(variations),
    }


def list_results(s: State) -> list[dict[str, Any]]:
    return [
        {
            "discovery": {
                "target": LISTS,
                "component": "data_table",
                "operation": "create",
                "condition": "type conflict",
                "title": "Same address in allow and block lists",
                "expected": "Precedence is stated or the conflict is refused",
                "expected_source": "No stated precedence; same-list duplicates are refused",
                "observation_ids": ids(s, "opposite"),
            },
            "outcome": "inconclusive",
            "summary": "Both entries saved; which list wins is unknown without delivery",
            "variations": ["allow after block"],
        },
        {
            "discovery": {
                "target": LISTS,
                "component": "data_table",
                "operation": "create",
                "condition": "duplicate",
                "title": "Case-only duplicate refused",
                "expected": "Case variant of an existing address is refused",
                "expected_source": "Message already listed",
                "observation_ids": ids(s, "dedup"),
            },
            "outcome": "passed",
            "summary": "Case variant refused",
            "variations": ["upper-case variant"],
        },
        {
            "discovery": {
                "target": LISTS,
                "component": "data_table",
                "operation": "create",
                "title": "Batch add creates one row per line",
                "expected": "Each pasted line becomes one row",
                "expected_source": "Field hint",
                "observation_ids": ids(s, "batch_add"),
            },
            "outcome": "passed",
            "summary": "Three lines, three rows",
            "variations": ["three lines"],
        },
    ]


def grid_result(s: State) -> dict[str, Any]:
    return {
        "discovery": {
            "target": GRID,
            "component": "data_table",
            "operation": "read",
            "title": "Report is read-only and sortable",
            "expected": "No edit controls; columns sort",
            "expected_source": "Page title says report",
            "observation_ids": ids(s, "grid_read"),
        },
        "outcome": "passed",
        "summary": "No edit controls; sort works",
        "variations": ["sort by time"],
    }


def explore(
    s: State,
    facts: list[dict[str, Any]],
    limit: int | None,
    relations: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {"session_id": sid(s), "observations": facts}
    if relations:
        body["relations"] = relations
    if limit is not None:
        body["limit"] = limit
    return body


def record(s: State, outcomes: list[dict[str, Any]]) -> dict[str, Any]:
    return {"session_id": sid(s), "outcomes": outcomes}


def without(item: dict[str, Any], key: str) -> dict[str, Any]:
    return {k: v for k, v in item.items() if k != key}


# --- trails ----------------------------------------------------------------


def historical() -> list[Step]:
    return [
        Step("1", "get_catalog_info", lambda s: {}, "ok"),
        Step("2", "survey_areas", lambda s: SURVEY, "ok", "six areas, budget 20"),
        Step("3", "start_exploration", lambda s: START, "ok", "three targets"),
        Step(
            "4",
            "explore_next",
            lambda s: explore(s, C4, 1),
            "ok",
            "five facts, limit 1",
        ),
        Step(
            "5",
            "explore_next",
            lambda s: explore(s, C5_OBS, None, REL_BARE),
            "schema",
            "relations without source/confidence",
        ),
        Step(
            "6",
            "explore_next",
            lambda s: explore(s, C5_OBS, 0, REL_OK),
            "ok",
            "resent with source observed, limit 0",
        ),
        Step(
            "7",
            "record_outcomes",
            lambda s: record(
                s,
                [
                    without(
                        confirmed_edit_ttl(s, ids(s, "ttl_edit", "ttl_reload")),
                        "variations",
                    ),
                    without(suspected_dup(ids(s, "dup_exact")), "variations"),
                    without(passed_limits(ids(s, "ttl_low", "a_create")), "variations"),
                ],
            ),
            "schema",
            "variations missing",
        ),
        Step(
            "8",
            "record_outcomes",
            lambda s: record(
                s,
                [
                    passed_limits(ids(s, "ttl_low", "a_create")),
                    suspected_dup(ids(s, "dup_exact")),
                    confirmed_edit_ttl(
                        s,
                        ids(s, "ttl_low", "ttl_edit", "ttl_reload"),
                        condition="boundary",
                    ),
                ],
            ),
            "invalid_discovery_evidence",
            "pilot read the message as 'create differs from create'",
        ),
        Step(
            "9",
            "record_outcomes",
            lambda s: record(
                s, [confirmed_edit_ttl(s, ids(s, "ttl_edit", "ttl_reload"))]
            ),
            "ok",
            "order changed, condition dropped, batch split",
        ),
        Step(
            "10",
            "record_outcomes",
            lambda s: record(
                s,
                [
                    suspected_dup(ids(s, "dup_exact", "a_edit", "ttl_reload")),
                    passed_limits(ids(s, "a_create", "ttl_low", "a_edit")),
                ],
            ),
            "invalid_discovery_evidence",
            "insufficient link for one citation; atomic batch refuses both",
        ),
        Step(
            "11",
            "record_outcomes",
            lambda s: record(
                s,
                [
                    suspected_dup(
                        ids(s, "dup_exact"),
                        title="Duplicate accepted",
                        variations=("same values",),
                    ),
                    passed_limits(
                        ids(s, "a_create"), title="TTL min", variations=("TTL 59",)
                    ),
                ],
            ),
            "ok",
            "resent with fewer citations and shorter titles: edit and persistence evidence dropped",
        ),
        Step("12", "explore_next", lambda s: explore(s, C12, 0), "ok"),
        Step(
            "13",
            "explore_next",
            lambda s: explore(s, C13, 1),
            "ok",
            "list facts, limit 1",
        ),
        Step("14", "explore_next", lambda s: explore(s, C14, 0), "ok"),
        Step(
            "15",
            "record_outcomes",
            lambda s: record(
                s, [dict(list_results(s)[0], outcome="candidate", summary="x")]
            ),
            "schema",
            "invalid outcome value",
        ),
        Step("16", "record_outcomes", lambda s: record(s, list_results(s)), "ok"),
        Step("17", "explore_next", lambda s: explore(s, C17, 0), "ok"),
        Step("18", "record_outcomes", lambda s: record(s, [grid_result(s)]), "ok"),
        Step(
            "19",
            "finish_exploration",
            lambda s: {
                "session_id": sid(s),
                "summary": "Explored DNS, lists and report",
            },
            "ok",
        ),
    ]


def correct() -> list[Step]:
    """Same content, sent as the contract asks: no avoidable refusal, nothing dropped."""
    relations_persist = [
        {
            "kind": "same form, both sides of the TTL limit",
            "between": ["ttl_low", "a_create"],
            "source": "observed",
        },
    ]
    return [
        Step("1", "get_catalog_info", lambda s: {}, "ok"),
        Step("2", "survey_areas", lambda s: SURVEY, "ok"),
        Step("3", "start_exploration", lambda s: START, "ok"),
        Step("4", "explore_next", lambda s: explore(s, C4, 1), "ok"),
        Step(
            "6",
            "explore_next",
            lambda s: explore(s, C5_OBS, 1, REL_OK + relations_persist),
            "ok",
            "relations observed; one offer",
        ),
        Step(
            "9",
            "record_outcomes",
            lambda s: record(
                s,
                [
                    confirmed_edit_ttl(s, ids(s, "ttl_edit", "ttl_reload", "ttl_low")),
                    suspected_dup(ids(s, "dup_exact", "a_create", "a_edit")),
                    passed_limits(ids(s, "ttl_low", "a_create"), condition="boundary"),
                ],
            ),
            "ok",
            "one batch; edit and persistence kept",
        ),
        Step("12", "explore_next", lambda s: explore(s, C12, 0), "ok"),
        Step("13", "explore_next", lambda s: explore(s, C13, 1), "ok"),
        Step(
            "14",
            "explore_next",
            lambda s: explore(s, C14_MARKED, 1),
            "ok",
            "cleanup marked",
        ),
        Step("16", "record_outcomes", lambda s: record(s, list_results(s)), "ok"),
        Step("17", "explore_next", lambda s: explore(s, C17, 0), "ok"),
        Step("18", "record_outcomes", lambda s: record(s, [grid_result(s)]), "ok"),
        Step(
            "19",
            "finish_exploration",
            lambda s: {
                "session_id": sid(s),
                "summary": "Explored DNS, lists and report",
            },
            "ok",
        ),
    ]


def pending(s: State, step: str, index: int) -> str:
    """The PND- ref the rejection at ``step`` returned for item ``index``."""
    for entry in s["pending"].get(step, ()):
        ref, number = entry.split()[:2]
        if number == f"#{index}":
            return ref
    raise KeyError(f"pending {step}#{index}")


def corrected(item: dict[str, Any], ref: str) -> dict[str, Any]:
    return dict(item, corrects=ref)


def historical_corrected() -> list[Step]:
    """The pilot's trail, but each resend names the rejected item it replaces."""
    steps = {step.n: step for step in historical()}
    steps["9"] = Step(
        "9",
        "record_outcomes",
        lambda s: record(
            s,
            [
                corrected(
                    confirmed_edit_ttl(s, ids(s, "ttl_edit", "ttl_reload")),
                    pending(s, "8", 2),
                )
            ],
        ),
        "ok",
    )
    steps["10"] = Step(
        "10",
        "record_outcomes",
        lambda s: record(
            s,
            [
                corrected(
                    suspected_dup(ids(s, "dup_exact", "a_edit", "ttl_reload")),
                    pending(s, "8", 1),
                ),
                corrected(
                    passed_limits(ids(s, "a_create", "ttl_low", "a_edit")),
                    pending(s, "8", 0),
                ),
            ],
        ),
        "invalid_discovery_evidence",
    )
    steps["10b"] = Step(
        "10b",
        "explore_next",
        lambda s: {
            "session_id": sid(s),
            "limit": 0,
            "relations": [
                {
                    "kind": "both sides of the TTL limit",
                    "between": ids(s, "ttl_low", "a_create"),
                    "source": "observed",
                }
            ],
        },
        "ok",
        "link the two sides of the limit as the error suggests",
    )
    steps["11"] = Step(
        "11",
        "record_outcomes",
        lambda s: record(
            s,
            [
                corrected(
                    suspected_dup(ids(s, "dup_exact", "a_edit", "ttl_reload")),
                    pending(s, "10", 0),
                ),
                corrected(
                    passed_limits(ids(s, "ttl_low", "a_create"), condition="boundary"),
                    pending(s, "10", 1),
                ),
            ],
        ),
        "ok",
        "valid resend keeps edit and persistence citations",
    )
    order = [
        "1",
        "2",
        "3",
        "4",
        "5",
        "6",
        "7",
        "8",
        "9",
        "10",
        "10b",
        "11",
        "12",
        "13",
        "14",
        "15",
        "16",
        "17",
        "18",
        "19",
    ]
    return [steps[n] for n in order]


C14_MARKED = [
    dict(item, cleanup=True) if item["key"] == "cleanup" else item for item in C14
]


TRAILS = {
    "historical": historical,
    "correct": correct,
    "historical_corrected": historical_corrected,
}


# --- runner ----------------------------------------------------------------


def absorb(s: State, tool: str, body: dict[str, Any]) -> None:
    if tool == "start_exploration" and "session_id" in body:
        s["session_id"] = body["session_id"]
    saved = body.get("saved") or {}
    s["ids"].update(saved.get("ids") or {})
    for offer in body.get("candidates") or ():
        s["offers"].append(offer["id"])


def trace_sink() -> list[dict[str, Any]] | None:
    """The retrieval trace list, when a caller turned it on (TASK-082 trees only)."""
    try:
        from bugatlas import retrieval_trace
    except ImportError:
        return None
    return retrieval_trace.SINK


async def play(call: Call, steps: list[Step]) -> list[dict[str, Any]]:
    state: State = {"ids": {}, "offers": [], "pending": {}}
    log = []
    for step in steps:
        try:
            args = step.args(state)
        except KeyError as missing:
            log.append(
                {
                    "n": step.n,
                    "tool": step.tool,
                    "pilot": step.pilot,
                    "ok": False,
                    "error": "not_sent",
                    "detail": f"earlier step did not save {missing}",
                    "body": {},
                    "bytes": 0,
                    "note": step.note,
                }
            )
            continue
        sink = trace_sink()
        mark = len(sink) if sink is not None else 0
        ok, body = await call(step.tool, args)
        traced = sink[mark:] if sink is not None else []
        if ok:
            absorb(state, step.tool, body)
        elif body.get("pending"):
            state["pending"][step.n] = body["pending"]
        log.append(
            {
                "n": step.n,
                "tool": step.tool,
                "pilot": step.pilot,
                "ok": ok,
                "error": None if ok else body.get("error", "schema"),
                "detail": None
                if ok
                else str(body.get("detail") or body.get("message") or body)[:400],
                "body": body,
                "bytes": len(
                    json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
                ),
                "note": step.note,
                **({"trace": traced} if traced else {}),
            }
        )
    return log


def parse(result: Any) -> tuple[bool, dict[str, Any]]:
    if result.isError:
        text = result.content[0].text if result.content else ""
        try:
            return False, json.loads(text)
        except json.JSONDecodeError:
            return False, {"error": "schema", "detail": text[:400]}
    return True, dict(result.structuredContent or {})


async def run_memory(root: Path, data: Path, steps: list[Step]) -> list[dict[str, Any]]:
    from mcp.shared.memory import create_connected_server_and_client_session

    from bugatlas.mcp_server import ServerConfig, create_server

    app = create_server(
        ServerConfig(
            root=root / "knowledge",
            index=data / "index.db",
            session_store=data / "sessions.db",
            offer_store=data / "offers.db",
            telemetry_store=data / "telemetry.db",
            tool_profile="routine-3",
            area_survey=True,
        )
    )
    async with create_connected_server_and_client_session(app) as client:

        async def call(tool: str, args: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
            return parse(await client.call_tool(tool, args))

        return await play(call, steps)


async def run_stdio(root: Path, data: Path, steps: list[Step]) -> list[dict[str, Any]]:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=sys.executable,
        cwd=str(root),
        args=[
            "-m",
            "bugatlas",
            "mcp",
            "serve",
            "--root",
            str(root / "knowledge"),
            "--index",
            str(data / "index.sqlite3"),
            "--session-store",
            str(data / "sessions.sqlite3"),
            "--telemetry-store",
            str(data / "telemetry.sqlite3"),
            "--tool-profile",
            "routine-3",
            "--area-survey",
        ],
    )
    async with AsyncExitStack() as stack:
        read, write = await stack.enter_async_context(stdio_client(params))
        client = await stack.enter_async_context(
            ClientSession(read, write, read_timeout_seconds=timedelta(seconds=120))
        )
        await client.initialize()

        async def call(tool: str, args: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
            return parse(await client.call_tool(tool, args))

        return await play(call, steps)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--trail", choices=sorted(TRAILS), default="historical")
    parser.add_argument("--stdio", action="store_true")
    parser.add_argument("--output")
    parser.add_argument(
        "--trace", action="store_true", help="in-memory only: keep the retrieval trace"
    )
    a = parser.parse_args()
    if a.trace:
        from bugatlas import retrieval_trace  # absent on trees older than TASK-082

        retrieval_trace.SINK = []
    root = Path(a.root).resolve()
    with tempfile.TemporaryDirectory(prefix="bugatlas-p07a-") as data:
        runner = run_stdio if a.stdio else run_memory
        log = asyncio.run(runner(root, Path(data), TRAILS[a.trail]()))
    for row in log:
        flag = "ok " if row["ok"] else "ERR"
        match = (
            ""
            if (row["ok"] and row["pilot"] == "ok")
            or (not row["ok"] and row["pilot"] != "ok")
            else "  <-- differs from pilot"
        )
        print(
            f"#{row['n']:>3} {row['tool']:<18} {flag} {row['error'] or ''} {row['bytes']}B{match}"
        )
        if not row["ok"]:
            print("      ", row["detail"])
    if a.output:
        Path(a.output).write_text(
            json.dumps(log, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    main()
