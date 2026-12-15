"""R2 section 7 context budgets, measured on the MCP Python SDK (fictional data only).

Every figure is UTF-8 bytes. Tokens are not observed and none is reported. Response
dimensions are always kept in three separate columns and never compared across them:

* ``domain``: compact JSON (no spaces) of ``structuredContent``, the domain payload.
* ``delivered``: the text content block actually handed to the agent (the fallback text).
* ``content_array``: compact JSON of ``result.content`` (the list of content blocks,
  including each block's ``type``/``annotations`` keys and the JSON escaping of the text).
* ``content_array_wire``: the same array as it goes on the wire (aliases, no null members).
* ``envelope``: compact JSON of the whole SDK ``CallToolResult``. It repeats the payload
  in both representations plus SDK fields; it is framing, not a budget dimension and not
  tokens.

Schema figures use R3/R4 accounting (compact JSON of each ``inputSchema`` plus the raw
UTF-8 description). The whole ``tools/list`` JSON is a separate figure. A budget is
checked against the strictest projection an agent can receive, which is ``delivered``
for responses.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import tempfile
from pathlib import Path
from typing import Any

from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.mcp_server import ServerConfig, create_server
from bugatlas.scope_view import rebuild

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / "skills"

LIMITS: dict[str, int] = {
    "inputs_and_descriptions_total": 9000,
    "tool_inputs_and_description_each": 2800,
    "get_catalog_info_inputs_and_description": 300,
    "output_schemas_total": 6000,
    "server_instructions": 600,
    "qa_exploration_skill_md": 6000,
    "bugatlas_routine_skill_md": 3000,
    "skills_combined": 9000,
    "reference_each": 8000,
    "shortlist_response": 2500,
    "candidate": 450,
    "detail_response": 3500,
    "scope_page": 3500,
    "start_response": 1500,
    "start_response_with_shortlist": 3500,
    "record_base_response": 700,
    "record_extra_item_response": 250,
    "finish_response": 4000,
    "finish_list_items": 10,
    "checkpoint_response": 8000,
    "error_response": 1200,
    "fixed_calls": 3,
    "fixed_bytes": 8000,
    "variable_calls_per_investigation": 1.5,
    "variable_bytes_per_investigation": 3500,
    "default_shortlist": 3,
    "max_shortlist": 5,
}

ROUTINE_TOOLS = (
    "get_catalog_info",
    "start_exploration",
    "explore_next",
    "record_outcomes",
    "finish_exploration",
)


def size(value: object) -> int:
    return len(json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode())


def config(data: Path, profile: str = "routine") -> ServerConfig:
    return ServerConfig(
        root=ROOT / "knowledge",
        index=data / "k.db",
        session_store=data / "s.db",
        offer_store=data / "o.db",
        tool_profile=profile,  # type: ignore[arg-type]
    )


class Recorder:
    """Wrap an SDK client session and record every call's three response columns."""

    def __init__(self, client: Any) -> None:
        self.client = client
        self.calls: list[dict[str, Any]] = []

    async def call(self, tool: str, args: dict[str, Any], label: str = "") -> Any:
        result = await self.client.call_tool(tool, args)
        text = "".join(
            part.text for part in result.content if getattr(part, "type", "") == "text"
        )
        data = result.structuredContent
        self.calls.append(
            {
                "label": label or tool,
                "tool": tool,
                "error": bool(result.isError),
                "request": size(args),
                "domain": size(data) if data is not None else None,
                "delivered": len(text.encode("utf-8")),
                "content_array": size(
                    [block.model_dump(mode="json") for block in result.content]
                ),
                "content_array_wire": size(
                    [
                        block.model_dump(mode="json", by_alias=True, exclude_none=True)
                        for block in result.content
                    ]
                ),
                "envelope": size(result.model_dump(mode="json")),
            }
        )
        if result.isError:
            try:
                return json.loads(text)
            except ValueError:
                return {"error": "non_json", "text": text[:300]}
        return data


def static_measurements() -> dict[str, Any]:
    async def run() -> dict[str, Any]:
        data = Path(tempfile.mkdtemp())
        app = create_server(config(data))
        async with create_connected_server_and_client_session(app) as client:
            tools = (await client.list_tools()).tools
        per_tool = {
            t.name: size(t.inputSchema) + len((t.description or "").encode("utf-8"))
            for t in tools
        }
        listing = [t.model_dump(mode="json", exclude_none=True) for t in tools]
        return {
            "tools": len(tools),
            "inputs_and_descriptions_per_tool": per_tool,
            "inputs_and_descriptions_total": sum(per_tool.values()),
            "output_schemas_per_tool": {
                t.name: size(t.outputSchema or {}) for t in tools
            },
            "output_schemas_total": sum(size(t.outputSchema or {}) for t in tools),
            "server_instructions": len((app.instructions or "").encode("utf-8")),
            "tools_list_json_bytes": size(listing),
            "tools_list_sha256": hashlib.sha256(
                json.dumps(
                    listing, sort_keys=True, separators=(",", ":"), ensure_ascii=False
                ).encode("utf-8")
            ).hexdigest(),
        }

    return asyncio.run(run())


def skill_measurements() -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name in ("qa-exploration", "bugatlas-routine"):
        files = {
            p.relative_to(SKILLS / name).as_posix(): len(p.read_bytes())
            for p in sorted((SKILLS / name).rglob("*"))
            if p.is_file()
        }
        out[name] = {
            "skill_md": files["SKILL.md"],
            "references": {k: v for k, v in files.items() if k != "SKILL.md"},
        }
    out["combined_skill_md"] = (
        out["qa-exploration"]["skill_md"] + out["bugatlas-routine"]["skill_md"]
    )
    return out


# --- Scenarios -------------------------------------------------------------

FACTURAS = {
    "objective": "Explore invoice filtering and totals",
    "scope": {
        "statement": "You may test Invoices in staging: list, filter, create and edit drafts. Do not delete invoices.",
        "environment": "Fictional staging",
        "targets": [
            {
                "label": "Invoices",
                "allow": [
                    {"component": "data_table", "operations": ["read", "filter"]},
                    {"component": "form", "operations": ["create", "update"]},
                ],
                "discover_conditions": True,
            }
        ],
        "restrictions": [
            {"text": "Do not delete invoices", "excluded_operations": ["delete"]}
        ],
    },
    "effort": {"investigations": 4},
}

OPS = ["read", "filter", "sort", "search", "create", "update"]
THREE_TARGETS = {
    "objective": "Explore invoices, orders and customers",
    "scope": {
        "statement": "You may test Invoices, Orders and Customers in staging: list, search, filter, sort, create and edit drafts. Do not delete anything.",
        "environment": "Fictional staging",
        "targets": [
            {
                "label": label,
                # The same operations on both components keep the scope Cartesian, so
                # the full-profile checkpoint and report can read the session.
                "allow": [
                    {"component": component, "operations": OPS}
                    for component in ("data_table", "form")
                ],
                "discover_conditions": True,
            }
            for label in ("Invoices", "Orders", "Customers")
        ],
        "restrictions": [
            {"text": "Do not delete anything", "excluded_operations": ["delete"]}
        ],
    },
    "effort": {"investigations": 10},
}


TRICKY = ' Número "total" \\ ação—é 50%\t'


def many_observations(tricky: bool = False) -> list[dict[str, Any]]:
    out = []
    for label in ("Invoices", "Orders", "Customers"):
        for component, operation, text in (
            ("data_table", "filter", "Status filter"),
            ("data_table", "search", "Free text search"),
            ("data_table", "sort", "Sort by amount, nulls last"),
            ("form", "create", "Create form with required fields"),
            ("form", "update", "Edit saves and shows a banner"),
        ):
            key = f"{label[:3].lower()}_{operation}"
            out.append(
                {
                    "text": f"{label}: {text}" + (TRICKY if tricky else ""),
                    "target": label,
                    "component": component,
                    "operation": operation,
                    "key": key,
                    "evidence": [f"{key}.png"],
                }
            )
    return out


def _discovery(i: int, ids: list[str], tricky: bool = False) -> dict[str, Any]:
    return {
        "discovery": {
            "target": ("Invoices", "Orders", "Customers")[i % 3],
            "component": "data_table" if i % 2 == 0 else "form",
            "operation": "filter" if i % 2 == 0 else "update",
            "title": f"Counter differs from rows case {i}" + (TRICKY if tricky else ""),
            "expected": "Counter reflects the visible rows",
            "expected_source": "Counter label in the list header",
            "observation_ids": [ids[i % 3 * 5 + (0 if i % 2 == 0 else 4)]],
        },
        "outcome": "passed" if i % 2 else "inconclusive",
        "summary": f"Case {i} behaved as described" + (TRICKY if tricky else ""),
        "variations": [f"case {i}"],
    }


async def representative_flow(rec: Recorder) -> dict[str, Any]:
    """Documented cycle on one target: observe, record a batch, follow up, finish."""
    started = await rec.call("start_exploration", FACTURAS, "start")
    sid = started["session_id"]
    observed = await rec.call(
        "explore_next",
        {
            "session_id": sid,
            "observations": [
                "The list shows 20 invoices per page",
                {
                    "text": "Status filter Draft",
                    "component": "data_table",
                    "operation": "filter",
                    "key": "filter",
                    "evidence": ["list-filter.png"],
                },
                {
                    "text": "Tax is 12% of the discounted amount",
                    "component": "form",
                    "operation": "update",
                    "source": "requirement",
                    "key": "rule",
                },
            ],
            "relations": [
                {
                    "kind": "derived_calculation",
                    "between": ["filter", "rule"],
                    "source": "requirement",
                }
            ],
        },
        "explore_observe",
    )
    cid = observed["candidates"][0]["id"]
    await rec.call("explore_next", {"session_id": sid, "detail": cid}, "explore_detail")
    ids = list(observed["saved"]["ids"].values())
    recorded = await rec.call(
        "record_outcomes",
        {
            "session_id": sid,
            "outcomes": [
                {
                    "candidate": cid,
                    "outcome": "suspected_defect",
                    "summary": "Filter Draft showed an Issued invoice on page 2",
                    "variations": ["page 2"],
                    "confidence": "medium",
                    "evidence": [
                        {
                            "ref": "list-filter.png",
                            "shows": "Issued invoice in filtered list",
                        }
                    ],
                    "finding": {
                        "title": "Filter includes another status",
                        "steps": ["Filter by Draft", "Open page 2"],
                        "confidence_rationale": "One occurrence",
                    },
                },
                {
                    "discovery": {
                        "component": "data_table",
                        "operation": "filter",
                        "title": "Counter differs from rows",
                        "expected": "Counter reflects rows",
                        "expected_source": "Counter label",
                        "observation_ids": [ids[0]],
                    },
                    "outcome": "inconclusive",
                    "summary": "Once in three tries",
                    "variations": ["Draft"],
                },
            ],
        },
        "record_two_with_follow_up",
    )
    follow = recorded["recorded"][0]["follow_up"]["id"]
    await rec.call(
        "record_outcomes",
        {
            "session_id": sid,
            "outcomes": [
                {"candidate": follow, "outcome": "passed", "summary": "Not reproduced"}
            ],
        },
        "record_one",
    )
    await rec.call("finish_exploration", {"session_id": sid}, "finish")
    return {"session_id": sid, "executed_investigations": 3}


async def extreme_flow(rec: Recorder) -> dict[str, Any]:
    """Three targets, 12 observations, shortlist 5, batches of 1/3/5/10, finish with gaps."""
    started = await rec.call("start_exploration", THREE_TARGETS, "start_three_targets")
    sid = started["session_id"]
    observed = await rec.call(
        "explore_next",
        {
            "session_id": sid,
            "observations": many_observations(),
            "relations": [
                {
                    "kind": "shared_data",
                    "between": ["inv_filter", "ord_filter"],
                    "source": "observed",
                },
                {
                    "kind": "derived_calculation",
                    "between": ["inv_create", "cus_create"],
                    "source": "requirement",
                },
            ],
            # The shortlist of five is requested separately below (explore_limit5), so
            # the 15-observation acknowledgement is not mixed into the shortlist limit.
            "limit": 1,
        },
        "explore_observe_12_limit5",
    )
    ids = list(observed["saved"]["ids"].values())
    default = await rec.call("explore_next", {"session_id": sid}, "explore_default")
    five = await rec.call(
        "explore_next", {"session_id": sid, "limit": 5}, "explore_limit5"
    )
    candidates = five["candidates"]
    await rec.call(
        "explore_next",
        {"session_id": sid, "detail": candidates[0]["id"]},
        "explore_detail",
    )
    n = 0
    for batch in (1, 3, 5, 10):
        outcomes = [_discovery(n + i, ids) for i in range(batch)]
        n += batch
        await rec.call(
            "record_outcomes",
            {"session_id": sid, "outcomes": outcomes},
            f"record_batch_{batch}",
        )
    # Worst-case response: a candidate outcome with a finding and a follow-up candidate.
    # The follow-up repeats its parent's brief, so use the largest eligible shortlist brief.
    worst = max(candidates, key=lambda item: (size(item), item["id"]))
    await rec.call(
        "record_outcomes",
        {
            "session_id": sid,
            "outcomes": [
                {
                    "candidate": worst["id"],
                    "outcome": "suspected_defect",
                    "summary": "Filter showed a row from another status",
                    "confidence": "medium",
                    "finding": {
                        "title": "Filter includes another status",
                        "steps": ["Filter by Draft"],
                        "confidence_rationale": "One occurrence",
                    },
                }
            ],
        },
        "record_one_with_finding_and_follow_up",
    )
    await rec.call("finish_exploration", {"session_id": sid}, "finish_with_gaps")
    return {
        "session_id": sid,
        "default_candidates": len(default["candidates"]),
        "limit5_candidates": len(candidates),
        "candidate_bytes": [size(c) for c in candidates],
        "executed_investigations": n + 1,
    }


async def suspects_flow(rec: Recorder) -> dict[str, Any]:
    """Twelve suspected defects: finish lists stay within 10 and totals stay visible."""
    started = await rec.call("start_exploration", THREE_TARGETS, "start_suspects")
    sid = started["session_id"]
    observed = await rec.call(
        "explore_next",
        {"session_id": sid, "observations": many_observations()},
        "explore_suspects",
    )
    ids = list(observed["saved"]["ids"].values())
    for batch in range(2):
        outcomes = []
        for i in range(6):
            n = batch * 6 + i
            item = _discovery(n, ids)
            item.update(
                outcome="suspected_defect",
                confidence="low",
                finding={
                    "title": f"Finding {n}",
                    "steps": ["Repeat the case"],
                    "confidence_rationale": "One occurrence",
                },
            )
            outcomes.append(item)
        await rec.call(
            "record_outcomes",
            {"session_id": sid, "outcomes": outcomes},
            f"record_six_suspected_{batch}",
        )
    finished = await rec.call(
        "finish_exploration", {"session_id": sid}, "finish_12_suspected"
    )
    return {
        "session_id": sid,
        "executed_investigations": 12,
        "list_lengths": {
            k: len(v) for k, v in finished["gaps"].items() if isinstance(v, list)
        },
        "findings_listed": len(finished["findings"]),
        "report": finished["report"],
        "investigations": finished["investigations"],
    }


CARTESIAN_ONE = {
    "objective": "Explore invoice filtering",
    "scope": {
        "statement": "You may test Invoices in staging: list, filter, create and edit drafts. Do not delete invoices.",
        "environment": "Fictional staging",
        "targets": [
            {
                "label": "Invoices",
                "allow": [
                    {
                        "component": c,
                        "operations": ["read", "filter", "create", "update"],
                    }
                    for c in ("data_table", "form")
                ],
                "discover_conditions": True,
            }
        ],
        "restrictions": [
            {"text": "Do not delete invoices", "excluded_operations": ["delete"]}
        ],
    },
    "effort": {"investigations": 4},
}


async def checkpoint_sample(data: Path) -> dict[str, Any]:
    """A successful full-profile checkpoint and report on a small Cartesian session."""
    async with create_connected_server_and_client_session(
        create_server(config(data))
    ) as client:
        rec = Recorder(client)
        started = await rec.call("start_exploration", CARTESIAN_ONE, "start_cartesian")
        sid = started["session_id"]
        observed = await rec.call(
            "explore_next",
            {
                "session_id": sid,
                "observations": [
                    {
                        "text": "Status filter Draft",
                        "component": "data_table",
                        "operation": "filter",
                        "key": "filter",
                    },
                    {
                        "text": "Edit saves and shows a banner",
                        "component": "form",
                        "operation": "update",
                        "key": "edit",
                    },
                ],
            },
            "observe_cartesian",
        )
        await rec.call(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    {
                        "candidate": observed["candidates"][0]["id"],
                        "outcome": "passed",
                        "summary": "Filter matched the rows",
                    }
                ],
            },
            "record_cartesian",
        )
    async with create_connected_server_and_client_session(
        create_server(config(data, "full"))
    ) as client:
        rec2 = Recorder(client)
        await rec2.call(
            "get_session_checkpoint", {"session_id": sid}, "checkpoint_small"
        )
        await rec2.call(
            "generate_session_report",
            {"session_id": sid, "detail": "compact", "limit": 5, "offset": 0},
            "report_small",
        )
        return {"calls": rec2.calls}


async def wide_session(data: Path, tricky: bool = True) -> str:
    """Three targets, 15 observations and 20 recorded investigations, accented text."""
    async with create_connected_server_and_client_session(
        create_server(config(data))
    ) as client:
        rec = Recorder(client)
        started = await rec.call("start_exploration", THREE_TARGETS, "wide_start")
        sid = started["session_id"]
        observed = await rec.call(
            "explore_next",
            {"session_id": sid, "observations": many_observations(tricky), "limit": 1},
            "wide_observe",
        )
        ids = list(observed["saved"]["ids"].values())
        for start in (0, 10):
            outcomes = [_discovery(start + i, ids, tricky) for i in range(10)]
            await rec.call(
                "record_outcomes",
                {"session_id": sid, "outcomes": outcomes},
                f"wide_record_{start}",
            )
        return str(sid)


_OPS = ["read", "filter", "sort", "search", "create", "update", "export", "print"]
_COMPONENTS = [
    "data_table",
    "form",
    "dialog",
    "menu",
    "tabs",
    "chart",
    "wizard",
    "upload",
]


def wide_scope(kind: str, targets: int = 8) -> dict[str, Any]:
    """A scope the start tool accepts, with ``targets`` targets (8 is the contract maximum).

    identical: every target has the same grant (two components, two operations each).
    exact_pairs: every target has four components with different operation sets.
    long: one grant of 4x4 plus long labels and 16 conditions of 100 characters each.
    """
    out = []
    for i in range(targets):
        if kind == "identical":
            allow = [
                {"component": c, "operations": ["read", "filter"]}
                for c in _COMPONENTS[:2]
            ]
            target: dict[str, Any] = {"label": f"Target number {i}", "allow": allow}
        elif kind == "exact_pairs":
            allow = [
                {"component": _COMPONENTS[k], "operations": _OPS[k : k + 2]}
                for k in range(4)
            ]
            target = {"label": f"Target number {i}", "allow": allow}
        else:
            allow = [
                {"component": _COMPONENTS[k], "operations": _OPS[k : k + 4]}
                for k in range(4)
            ]
            target = {
                "label": f"Target {i} " + "L" * 88,
                "allow": allow,
                "conditions": [f"cond{j:02d} " + "c" * 90 for j in range(16)],
            }
        target["discover_conditions"] = True
        out.append(target)
    return {
        "objective": "Explore a wide scope",
        "scope": {
            "statement": "Test every listed target in staging. Do not delete.",
            "environment": "Fictional staging",
            "targets": out,
            "restrictions": [
                {"text": "Do not delete", "excluded_operations": ["delete"]}
            ],
        },
        "effort": {"investigations": 4},
    }


async def wide_flow(data: Path) -> dict[str, Any]:
    """Eight accepted targets: starts, optional scope reads, checkpoint and complete report."""
    sessions: dict[str, str] = {}
    partial: dict[str, bool] = {}
    parts: dict[str, list[dict[str, Any]]] = {}
    async with create_connected_server_and_client_session(
        create_server(config(data))
    ) as client:
        rec = Recorder(client)
        for kind in ("identical", "exact_pairs", "long"):
            started = await rec.call(
                "start_exploration", wide_scope(kind), f"start_8_{kind}"
            )
            sessions[kind] = started["session_id"]
            partial[kind] = bool(started["authorization"].get("partial"))
        for kind, sid in sessions.items():
            parts[kind] = []
            offset: int | None = 0
            index = 0
            while offset is not None:
                view = await rec.call(
                    "explore_next",
                    {"session_id": sid, "scope_offset": offset},
                    f"scope_{kind}_{index}",
                )
                parts[kind].extend(view["scope_view"]["items"])
                offset = view["scope_view"].get("next")
                index += 1
        # The same wide session then executes one investigation, so the optional pages are
        # also counted against a real denominator.
        sid = sessions["long"]
        observed = await rec.call(
            "explore_next",
            {
                "session_id": sid,
                "observations": [
                    {
                        "text": "Filter",
                        "target": wide_scope("long")["scope"]["targets"][0]["label"],
                        "component": "data_table",
                        "operation": "filter",
                    }
                ],
            },
            "observe_8_long",
        )
        await rec.call(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    {
                        "candidate": observed["candidates"][0]["id"],
                        "outcome": "passed",
                        "summary": "Filter matched",
                    }
                ],
            },
            "record_8_long",
        )
        await rec.call("finish_exploration", {"session_id": sid}, "finish_8_long")
        calls = rec.calls
    async with create_connected_server_and_client_session(
        create_server(config(data, "full"))
    ) as client:
        rec2 = Recorder(client)
        rebuilt: dict[str, bool] = {}
        for kind, sid in sessions.items():
            checkpoint = await rec2.call(
                "get_session_checkpoint", {"session_id": sid}, f"checkpoint_8_{kind}"
            )
            full = await rec2.call(
                "generate_session_report",
                {"session_id": sid, "detail": "compact", "limit": 1, "offset": 0},
                f"report_8_{kind}",
            )
            rebuilt[kind] = rebuild(parts[kind]) == {
                "charter": full["checkpoint"]["charter"],
                "scope": full["checkpoint"]["scope"],
            }
            if kind == "long":
                report = full
                long_checkpoint = checkpoint

    pages = [c for c in calls if c["label"].startswith("scope_long_")]

    def total(rows: list[dict[str, Any]], key: str) -> int:
        return sum(int(c[key] or 0) for c in rows)

    flow = [c for c in calls if c["label"].endswith("_8_long") or c in pages]
    # Fixed overhead is start and finish; everything else is variable overhead.
    variable = [c for c in flow if not c["label"].startswith(("start_", "finish_"))]
    investigations = 1
    overhead = {
        "optional_pages": {
            "calls": len(pages),
            "request": total(pages, "request"),
            "delivered_text": total(pages, "delivered"),
            "content_array": total(pages, "content_array"),
            "structured": total(pages, "domain"),
            "envelope": total(pages, "envelope"),
        },
        "isolated_reconstruction": {
            "investigations": 0,
            "per_investigation": None,
            "note": "Zero executed investigations: the totals above are the cost; no average.",
        },
        "with_one_investigation": {
            "investigations": investigations,
            "variable_calls": len(variable),
            "variable_request_plus_delivered": total(variable, "request")
            + total(variable, "delivered"),
            "variable_request_plus_content_array": total(variable, "request")
            + total(variable, "content_array"),
            "calls_per_investigation": len(variable) / investigations,
            "bytes_per_investigation_delivered": (
                total(variable, "request") + total(variable, "delivered")
            )
            / investigations,
            "bytes_per_investigation_content_array": (
                total(variable, "request") + total(variable, "content_array")
            )
            / investigations,
            "limit_calls": LIMITS["variable_calls_per_investigation"],
            "limit_bytes": LIMITS["variable_bytes_per_investigation"],
            "optional_pages_are_in_the_numerator": True,
        },
    }

    return {
        "calls": calls,
        "checkpoint_calls": rec2.calls,
        "partial": partial,
        "rebuilt": rebuilt,
        "pages": {
            k: len([c for c in calls if c["label"].startswith(f"scope_{k}_")])
            for k in sessions
        },
        "optional_query_overhead": overhead,
        "long_checkpoint": long_checkpoint,
        "long_report_scope": report["checkpoint"]["scope"],
        "long_report_digest": report["checkpoint"]["authorization_manifest"]["digest"],
    }


async def pairs_probe(data: Path) -> dict[str, Any]:
    """Exact-pair sessions cannot be read by the full-profile checkpoint (pre-existing R3)."""
    async with create_connected_server_and_client_session(
        create_server(config(data))
    ) as client:
        rec = Recorder(client)
        started = await rec.call("start_exploration", FACTURAS, "start_pairs")
    async with create_connected_server_and_client_session(
        create_server(config(data, "full"))
    ) as client:
        rec = Recorder(client)
        await rec.call(
            "get_session_checkpoint",
            {"session_id": started["session_id"]},
            "checkpoint_exact_pairs",
        )
        result = await client.call_tool(
            "get_session_checkpoint", {"session_id": started["session_id"]}
        )
        return {
            "is_error": bool(result.isError),
            "authorization_manifest": (result.structuredContent or {}).get(
                "authorization_manifest"
            ),
            "text": result.content[0].text[:200],  # type: ignore[union-attr]
        }


async def error_flow(rec: Recorder) -> dict[str, Any]:
    started = await rec.call("start_exploration", FACTURAS, "start_for_errors")
    sid = started["session_id"]
    bad = [{"outcome": "bogus", "summary": "x"} for _ in range(10)]
    await rec.call(
        "record_outcomes", {"session_id": sid, "outcomes": bad}, "error_10_invalid"
    )
    await rec.call(
        "explore_next",
        {
            "session_id": sid,
            "observations": [{"text": "x", "component": "form", "operation": "delete"}],
        },
        "error_authorization",
    )
    await rec.call(
        "record_outcomes",
        {
            "session_id": sid,
            "outcomes": [
                {"candidate": "HYP-" + "0" * 24, "outcome": "passed", "summary": "x"}
            ],
        },
        "error_unknown_candidate",
    )
    await rec.call("start_exploration", {"objective": "x"}, "error_start_incomplete")
    return {"session_id": sid}


async def advanced_flow(data: Path, session: str) -> list[dict[str, Any]]:
    """Full-profile checkpoint and paginated report over the extreme session."""
    async with create_connected_server_and_client_session(
        create_server(config(data, "full"))
    ) as client:
        rec = Recorder(client)
        await rec.call("get_session_checkpoint", {"session_id": session}, "checkpoint")
        for detail, limit, offset in (
            ("compact", 5, 0),
            ("detailed", 5, 0),
            ("detailed", 5, 5),
            ("handoff", 5, 0),
        ):
            await rec.call(
                "generate_session_report",
                {
                    "session_id": session,
                    "detail": detail,
                    "limit": limit,
                    "offset": offset,
                },
                f"report_{detail}_{limit}_{offset}",
            )
        return rec.calls


def run_scenarios_wide() -> dict[str, Any]:
    return asyncio.run(wide_flow(Path(tempfile.mkdtemp())))


def run_scenarios() -> dict[str, Any]:
    async def run() -> dict[str, Any]:
        out: dict[str, Any] = {}
        for name, flow in (
            ("representative", representative_flow),
            ("extreme", extreme_flow),
            ("errors", error_flow),
            ("suspects", suspects_flow),
        ):
            data = Path(tempfile.mkdtemp())
            async with create_connected_server_and_client_session(
                create_server(config(data))
            ) as client:
                rec = Recorder(client)
                if name == "representative":
                    # The optional catalog call counts toward the fixed overhead.
                    await rec.call("get_catalog_info", {}, "catalog")
                info = await flow(rec)
            out[name] = {"info": info, "calls": rec.calls}
            if name == "extreme":
                out["advanced_sample"] = await advanced_flow(data, info["session_id"])
                out["pairs_probe"] = await pairs_probe(data)
                out["checkpoint_sample"] = await checkpoint_sample(data)
        out["wide"] = await wide_flow(Path(tempfile.mkdtemp()))
        return out

    return asyncio.run(run())


# --- Evaluation ------------------------------------------------------------


def evaluate(
    static: dict[str, Any], skills: dict[str, Any], flows: dict[str, Any]
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    def check(name: str, observed: float, limit: float, projection: str) -> None:
        rows.append(
            {
                "check": name,
                "observed": observed,
                "limit": limit,
                "projection": projection,
                "ok": observed <= limit,
            }
        )

    per_tool = static["inputs_and_descriptions_per_tool"]
    check(
        "inputs+descriptions total",
        static["inputs_and_descriptions_total"],
        LIMITS["inputs_and_descriptions_total"],
        "R3/R4 accounting",
    )
    for name, value in per_tool.items():
        limit = (
            LIMITS["get_catalog_info_inputs_and_description"]
            if name == "get_catalog_info"
            else LIMITS["tool_inputs_and_description_each"]
        )
        check(f"inputs+description {name}", value, limit, "R3/R4 accounting")
    check(
        "output schemas total",
        static["output_schemas_total"],
        LIMITS["output_schemas_total"],
        "compact JSON",
    )
    check(
        "server instructions",
        static["server_instructions"],
        LIMITS["server_instructions"],
        "UTF-8",
    )
    check(
        "qa-exploration SKILL.md",
        skills["qa-exploration"]["skill_md"],
        LIMITS["qa_exploration_skill_md"],
        "repository bytes",
    )
    check(
        "bugatlas-routine SKILL.md",
        skills["bugatlas-routine"]["skill_md"],
        LIMITS["bugatlas_routine_skill_md"],
        "repository bytes",
    )
    check(
        "skills combined",
        skills["combined_skill_md"],
        LIMITS["skills_combined"],
        "repository bytes",
    )
    for skill in ("qa-exploration", "bugatlas-routine"):
        for ref, value in skills[skill]["references"].items():
            check(
                f"reference {skill}/{ref}",
                value,
                LIMITS["reference_each"],
                "repository bytes",
            )

    # A call that should succeed must not be an error response: errors are small, so
    # counting one as a measurement would hide a violation.
    for flow in ("representative", "extreme", "suspects"):
        for call in flows[flow]["calls"]:
            check(
                f"success {flow}/{call['label']}", int(call["error"]), 0, "error flag"
            )
    for call in flows["advanced_sample"]:
        check(f"success advanced/{call['label']}", int(call["error"]), 0, "error flag")

    ext = {c["label"]: c for c in flows["extreme"]["calls"]}
    rep = {c["label"]: c for c in flows["representative"]["calls"]}

    def response(name: str, call: dict[str, Any], limit: float) -> None:
        # Each surface is checked and reported separately. They are not equivalent.
        check(f"{name} [delivered text]", call["delivered"], limit, "delivered")
        check(f"{name} [content array]", call["content_array"], limit, "content_array")

    response(
        "shortlist default (3)", ext["explore_default"], LIMITS["shortlist_response"]
    )
    response("shortlist limit 5", ext["explore_limit5"], LIMITS["shortlist_response"])
    response(
        "explore with 12 observations saved",
        ext["explore_observe_12_limit5"],
        LIMITS["shortlist_response"],
    )
    check(
        "default shortlist size",
        flows["extreme"]["info"]["default_candidates"],
        LIMITS["default_shortlist"],
        "candidates",
    )
    check(
        "max shortlist size",
        flows["extreme"]["info"]["limit5_candidates"],
        LIMITS["max_shortlist"],
        "candidates",
    )
    for i, value in enumerate(flows["extreme"]["info"]["candidate_bytes"]):
        check(f"candidate {i}", value, LIMITS["candidate"], "domain")
    response("detail (extreme)", ext["explore_detail"], LIMITS["detail_response"])
    response(
        "detail (representative)", rep["explore_detail"], LIMITS["detail_response"]
    )
    response("start (1 target)", rep["start"], LIMITS["start_response"])
    response("start (3 targets)", ext["start_three_targets"], LIMITS["start_response"])
    wide = {c["label"]: c for c in flows["wide"]["calls"]}
    for kind in ("identical", "exact_pairs", "long"):
        response(
            f"start (8 targets, {kind})",
            wide[f"start_8_{kind}"],
            LIMITS["start_response"],
        )
    for call in flows["wide"]["calls"]:
        if call["label"].startswith("scope_"):
            response(f"scope page {call['label']}", call, LIMITS["scope_page"])
    for kind, ok in flows["wide"]["rebuilt"].items():
        check(f"scope rebuilt exactly ({kind})", int(not ok), 0, "reconstruction")
    for kind, flag in flows["wide"]["partial"].items():
        check(
            f"start 8 targets ({kind}) partial flag is explicit",
            int(not flag),
            0,
            "partial",
        )
    for call in flows["wide"]["checkpoint_calls"]:
        if call["tool"] == "get_session_checkpoint":
            response(f"advanced {call['label']}", call, LIMITS["checkpoint_response"])
    records = [
        (ext, label, items)
        for label, items in (
            ("record_batch_1", 1),
            ("record_batch_3", 3),
            ("record_batch_5", 5),
            ("record_batch_10", 10),
            ("record_one_with_finding_and_follow_up", 1),
        )
    ] + [(rep, "record_two_with_follow_up", 2), (rep, "record_one", 1)]
    for source, label, items in records:
        limit = LIMITS["record_base_response"] + LIMITS[
            "record_extra_item_response"
        ] * (items - 1)
        response(f"record {label}", source[label], limit)
    response("finish (representative)", rep["finish"], LIMITS["finish_response"])
    response(
        "finish with gaps (extreme)", ext["finish_with_gaps"], LIMITS["finish_response"]
    )
    suspects = {c["label"]: c for c in flows["suspects"]["calls"]}
    response(
        "finish 12 suspected",
        suspects["finish_12_suspected"],
        LIMITS["finish_response"],
    )
    for name, count in flows["suspects"]["info"]["list_lengths"].items():
        check(f"finish list {name}", count, LIMITS["finish_list_items"], "items")
    check(
        "finish findings listed",
        flows["suspects"]["info"]["findings_listed"],
        LIMITS["finish_list_items"],
        "items",
    )
    totals_visible = (
        "12 suspected" in flows["suspects"]["info"]["report"]
        and "12 findings" in flows["suspects"]["info"]["report"]
    )
    check(
        "finish totals preserved (12 suspected, 12 findings)",
        0 if totals_visible else 1,
        0,
        "report text",
    )
    for call in flows["errors"]["calls"]:
        if call["error"]:
            response(f"error {call['label']}", call, LIMITS["error_response"])
    small = {c["label"]: c for c in flows["checkpoint_sample"]["calls"]}
    response(
        "advanced checkpoint (small Cartesian session)",
        small["checkpoint_small"],
        LIMITS["checkpoint_response"],
    )
    adv = {c["label"]: c for c in flows["advanced_sample"]}
    response(
        "advanced checkpoint (extreme session)",
        adv["checkpoint"],
        LIMITS["checkpoint_response"],
    )

    fixed_labels = ("catalog", "start", "finish")
    fixed = [c for c in flows["representative"]["calls"] if c["label"] in fixed_labels]
    check("fixed overhead calls", len(fixed), LIMITS["fixed_calls"], "calls")
    check(
        "fixed overhead bytes [request+delivered]",
        sum(c["request"] + c["delivered"] for c in fixed),
        LIMITS["fixed_bytes"],
        "request+delivered",
    )
    check(
        "fixed overhead bytes [request+content array]",
        sum(c["request"] + c["content_array"] for c in fixed),
        LIMITS["fixed_bytes"],
        "request+content_array",
    )
    for name in ("representative", "extreme"):
        calls = flows[name]["calls"]
        variable = [
            c
            for c in calls
            if c["tool"] in {"explore_next", "record_outcomes"} and not c["error"]
        ]
        investigations = flows[name]["info"]["executed_investigations"]
        check(
            f"variable calls per investigation ({name})",
            len(variable) / investigations,
            LIMITS["variable_calls_per_investigation"],
            "calls",
        )
        check(
            f"variable bytes per investigation ({name}) [request+delivered]",
            sum(c["request"] + c["delivered"] for c in variable) / investigations,
            LIMITS["variable_bytes_per_investigation"],
            "request+delivered",
        )
        check(
            f"variable bytes per investigation ({name}) [request+content array]",
            sum(c["request"] + c["content_array"] for c in variable) / investigations,
            LIMITS["variable_bytes_per_investigation"],
            "request+content_array",
        )
    return rows


if __name__ == "__main__":
    import sys

    static = static_measurements()
    skills = skill_measurements()
    flows = run_scenarios()
    rows = evaluate(static, skills, flows)
    report = {
        "static": static,
        "skills": skills,
        "flows": flows,
        "checks": rows,
        "violations": [r for r in rows if not r["ok"]],
        "tokens": "not observed",
    }
    text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(text, encoding="utf-8")
    for row in rows:
        mark = "ok  " if row["ok"] else "FAIL"
        print(
            mark, row["check"], row["observed"], "<=", row["limit"], row["projection"]
        )
