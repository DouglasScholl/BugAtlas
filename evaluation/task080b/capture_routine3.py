"""Capture what a routine-3 agent actually receives (TASK-080B).

Starts the real CLI server over stdio, exactly as an installed client does:

    bugatlas mcp serve --transport stdio --tool-profile routine-3 --area-survey

with temporary stores, then runs each synthetic context through
start_exploration -> explore_next(limit=1) -> explore_next(detail=offer) ->
record_outcomes -> finish_exploration. Every request and full response is
written to the output JSON with its UTF-8 size. Nothing is paraphrased.

Usage:
    uv run --locked python evaluation/task080b/capture_routine3.py \
        --output evaluation/task080b/routine3-capture.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import tempfile
from datetime import timedelta
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Each context: plan rows, optional domains, facts saved with limit 1.
# "expect" names the pattern the review asked to inspect, when there is one;
# it is not used to steer the server.
CONTEXTS: list[dict[str, Any]] = [
    {
        "id": "C01",
        "expect": "RULE-009",
        "lang": "en",
        "objective": "Check order cancellation and refunds",
        "domains": ["ecommerce"],
        "plan": [
            {
                "target": "Orders",
                "component": "workflow",
                "operations": ["cancel", "read"],
            }
        ],
        "facts": [
            {
                "text": "Order ORD-1 paid with a 10% discount code; cancel button shown",
                "target": "Orders",
                "component": "workflow",
                "operation": "read",
                "entity": "ord-1",
            },
            {
                "text": "Refunds are issued at the original paid price",
                "target": "Orders",
                "component": "workflow",
                "source": "requirement",
                "attribute": "refund_amount",
            },
        ],
    },
    {
        "id": "C02",
        "expect": "STATE-014",
        "lang": "en",
        "objective": "Check parent and child task closing",
        "plan": [
            {
                "target": "Projects",
                "component": "workflow",
                "operations": ["update", "restore", "read"],
            }
        ],
        "facts": [
            {
                "text": "Project P-1 has child tasks T-1 and T-2, each with its own status",
                "target": "Projects",
                "component": "workflow",
                "operation": "read",
                "entity": "p-1",
            },
            {
                "text": "A closed project can be reopened from its detail page",
                "target": "Projects",
                "component": "workflow",
                "operation": "restore",
                "entity": "p-1",
            },
        ],
    },
    {
        "id": "C03",
        "expect": "DATA-020",
        "lang": "en",
        "objective": "Check editable line items",
        "plan": [
            {
                "target": "Quotes",
                "component": "form",
                "operations": ["update", "delete", "read"],
            }
        ],
        "facts": [
            {
                "text": "Quote form has an editable list of line items with add and remove buttons",
                "target": "Quotes",
                "component": "form",
                "operation": "read",
                "entity": "quote-1",
            },
        ],
    },
    {
        "id": "C04",
        "expect": "UI-009",
        "lang": "en",
        "objective": "Check contact editing from the list",
        "plan": [
            {
                "target": "Contacts",
                "component": "form",
                "operations": ["update", "read"],
            }
        ],
        "facts": [
            {
                "text": "Clicking a row opens the same side form for each contact without reloading",
                "target": "Contacts",
                "component": "form",
                "operation": "read",
                "entity": "contact-a",
            },
        ],
    },
    {
        "id": "C05",
        "expect": "SEARCH-007",
        "lang": "en",
        "objective": "Check user list filters",
        "plan": [
            {
                "target": "Users",
                "component": "data_table",
                "operations": ["filter", "read"],
            }
        ],
        "facts": [
            {
                "text": "Filter panel shows counts next to each role facet",
                "target": "Users",
                "component": "data_table",
                "operation": "filter",
                "entity": "users",
            },
        ],
    },
    {
        "id": "C06",
        "expect": "STATE-007",
        "lang": "en",
        "objective": "Check reopening approved change requests",
        "domains": ["helpdesk"],
        "plan": [
            {
                "target": "Changes",
                "component": "workflow",
                "operations": ["restore", "approve", "read"],
            }
        ],
        "facts": [
            {
                "text": "Change CR-1 is approved by a manager and then closed",
                "target": "Changes",
                "component": "workflow",
                "operation": "read",
                "entity": "cr-1",
            },
            {
                "text": "A reopened change needs a new manager approval if its content changes",
                "target": "Changes",
                "component": "workflow",
                "source": "requirement",
                "attribute": "approval",
            },
        ],
    },
    {
        "id": "C07",
        "expect": "none (no approval shown)",
        "lang": "en",
        "objective": "Check reopening closed tickets",
        "domains": ["helpdesk"],
        "plan": [
            {
                "target": "Tickets",
                "component": "workflow",
                "operations": ["restore", "read"],
            }
        ],
        "facts": [
            {
                "text": "Closed ticket TK-1 shows a Reopen button",
                "target": "Tickets",
                "component": "workflow",
                "operation": "read",
                "entity": "tk-1",
            },
        ],
    },
    {
        "id": "C08",
        "expect": "TIME-001",
        "lang": "en",
        "objective": "Check the agenda day filter",
        "domains": ["scheduling"],
        "plan": [
            {
                "target": "Agenda",
                "component": "date_picker",
                "operations": ["filter", "read"],
            }
        ],
        "facts": [
            {
                "text": "Agenda has a Today filter; account time zone is UTC-3",
                "target": "Agenda",
                "component": "date_picker",
                "operation": "filter",
                "entity": "agenda",
            },
        ],
    },
    {
        "id": "C09",
        "expect": "RACE-007",
        "lang": "en",
        "objective": "Check the profile form autosave",
        "plan": [
            {
                "target": "Profile",
                "component": "form",
                "operations": ["update", "read"],
                "conditions": ["slow_response"],
            }
        ],
        "facts": [
            {
                "text": "Profile form shows Saving... then Saved after each field change",
                "target": "Profile",
                "component": "form",
                "operation": "update",
                "entity": "profile-1",
            },
        ],
    },
    {
        "id": "C10",
        "expect": "INPUT-002",
        "lang": "en",
        "objective": "Check country and state selection",
        "plan": [
            {
                "target": "Addresses",
                "component": "dropdown",
                "operations": ["update", "submit"],
            }
        ],
        "facts": [
            {
                "text": "State dropdown options depend on the selected country",
                "target": "Addresses",
                "component": "dropdown",
                "operation": "update",
                "entity": "addr-1",
            },
        ],
    },
    {
        "id": "C11",
        "expect": "UI-011",
        "lang": "pt",
        "objective": "Verificar diálogos do cadastro de fornecedores",
        "plan": [
            {
                "target": "Fornecedores",
                "component": "modal",
                "operations": ["update", "discard_draft"],
            }
        ],
        "facts": [
            {
                "text": "Formulário em diálogo abre um segundo diálogo para escolher a categoria",
                "target": "Fornecedores",
                "component": "modal",
                "operation": "update",
                "entity": "forn-1",
            },
        ],
    },
    {
        "id": "C12",
        "expect": "none (administrative, no commerce)",
        "lang": "en",
        "objective": "Check notification settings",
        "plan": [
            {
                "target": "Settings",
                "component": "settings_page",
                "operations": ["update", "cancel", "read"],
            }
        ],
        "facts": [
            {
                "text": "Notification settings page has Save and Cancel buttons",
                "target": "Settings",
                "component": "settings_page",
                "operation": "read",
                "entity": "settings",
            },
        ],
    },
    {
        "id": "C13",
        "expect": "none (unknown domain)",
        "lang": "en",
        "objective": "Check firewall rule changes",
        "domains": ["cybersecurity"],
        "plan": [
            {
                "target": "Rules",
                "component": "form",
                "operations": ["update", "cancel", "read"],
            }
        ],
        "facts": [
            {
                "text": "Pending firewall policy change can be cancelled before apply",
                "target": "Rules",
                "component": "form",
                "operation": "read",
                "entity": "fw-1",
            },
        ],
    },
    {
        "id": "C14",
        "expect": "none (minimal text, structured only)",
        "lang": "en",
        "objective": "Explore records",
        "plan": [
            {"target": "Records", "component": "data_table", "operations": ["read"]}
        ],
        "facts": [
            {
                "text": "List loaded",
                "target": "Records",
                "component": "data_table",
                "operation": "read",
            },
        ],
    },
    {
        "id": "C15",
        "expect": "RULE-003",
        "lang": "pt",
        "objective": "Verificar preços por faixa de quantidade",
        "domains": ["ecommerce"],
        "plan": [
            {
                "target": "Carrinho",
                "component": "form",
                "operations": ["update", "read"],
            }
        ],
        "facts": [
            {
                "text": "Preço unitário cai a partir de 10 unidades no carrinho",
                "target": "Carrinho",
                "component": "form",
                "source": "requirement",
                "attribute": "unit_price",
            },
        ],
    },
    {
        "id": "C16",
        "expect": "DATA-021",
        "lang": "pt",
        "objective": "Verificar traduções de categorias",
        "plan": [
            {
                "target": "Categorias",
                "component": "form",
                "operations": ["update", "read"],
                "conditions": ["locale_variation"],
            }
        ],
        "facts": [
            {
                "text": "Categoria tem versões em português e inglês que compartilham as mesmas tags",
                "target": "Categorias",
                "component": "form",
                "operation": "read",
                "entity": "cat-1",
            },
        ],
    },
    {
        "id": "C17",
        "expect": "SEARCH-007 (direct recipe: search_field)",
        "lang": "en",
        "objective": "Check user list filters",
        "plan": [
            {
                "target": "Users",
                "component": "search_field",
                "operations": ["filter", "read"],
            }
        ],
        "facts": [
            {
                "text": "Filter panel shows counts next to each role facet",
                "target": "Users",
                "component": "search_field",
                "operation": "filter",
                "entity": "users",
            },
        ],
    },
    {
        "id": "C18",
        "expect": "STATE-004 (direct recipe: form draft)",
        "lang": "en",
        "objective": "Check draft cancel in the article editor",
        "plan": [
            {
                "target": "Articles",
                "component": "form",
                "operations": ["edit_draft", "discard_draft", "read"],
            }
        ],
        "facts": [
            {
                "text": "Article editor keeps an unpublished draft with a Cancel button",
                "target": "Articles",
                "component": "form",
                "operation": "edit_draft",
                "entity": "art-1",
            },
        ],
    },
    {
        "id": "C19",
        "expect": "DATA-020 (mechanism named by an observed symptom)",
        "lang": "en",
        "objective": "Check editable line items",
        "plan": [
            {
                "target": "Quotes",
                "component": "form",
                "operations": ["update", "delete", "read"],
            }
        ],
        "facts": [
            {
                "text": "After removing a middle row the remaining values shifted to the wrong line items",
                "target": "Quotes",
                "component": "form",
                "operation": "delete",
                "entity": "quote-1",
            },
        ],
    },
]


LIMIT = int(os.environ.get("CAPTURE_LIMIT", "1"))


def size(value: object) -> int:
    return len(
        json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    )


async def call(
    session: ClientSession, log: list[dict[str, Any]], name: str, args: dict[str, Any]
) -> dict[str, Any]:
    result = await session.call_tool(name, args)
    body: Any = result.structuredContent
    if body is None:
        body = [item.model_dump(mode="json") for item in result.content]
    log.append(
        {
            "tool": name,
            "arguments": args,
            "is_error": bool(result.isError),
            "response": body,
            "response_bytes": size(body),
        }
    )
    return body if isinstance(body, dict) else {}


def offers(body: dict[str, Any]) -> list[dict[str, Any]]:
    found = body.get("candidates") or []
    return [item for item in found if isinstance(item, dict)]


async def run(executable: list[str], output: Path) -> dict[str, Any]:
    data = Path(tempfile.mkdtemp(prefix="bugatlas-080b-"))
    params = StdioServerParameters(
        command=executable[0],
        # Keep PYTHONPATH so another checkout can be measured (the SDK
        # otherwise passes only a small allowlist of variables).
        env=dict(os.environ),
        args=[
            *executable[1:],
            "mcp",
            "serve",
            "--transport",
            "stdio",
            "--tool-profile",
            "routine-3",
            "--area-survey",
            "--index",
            str(data / "index.db"),
            "--session-store",
            str(data / "sessions.db"),
            "--offer-store",
            str(data / "offers.db"),
            "--telemetry-store",
            str(data / "telemetry.db"),
        ],
    )
    report: dict[str, Any] = {
        "command": "bugatlas mcp serve --transport stdio --tool-profile routine-3 --area-survey",
        "contexts": [],
    }
    async with (
        stdio_client(params) as (read, write),
        ClientSession(
            read, write, read_timeout_seconds=timedelta(seconds=120)
        ) as session,
    ):
        await session.initialize()
        tools = sorted(tool.name for tool in (await session.list_tools()).tools)
        report["tools"] = tools
        setup: list[dict[str, Any]] = []
        await call(session, setup, "get_catalog_info", {})
        await call(
            session,
            setup,
            "survey_areas",
            {
                "objective": "Choose where to explore first in a synthetic shop admin",
                "areas": [
                    {
                        "id": "orders",
                        "name": "Order cancellation and refunds",
                        "facts": ["Orders can be cancelled after payment"],
                    },
                    {
                        "id": "settings",
                        "name": "Notification settings",
                        "facts": ["Settings page has Save and Cancel"],
                    },
                ],
            },
        )
        report["setup"] = setup
        for context in CONTEXTS:
            log: list[dict[str, Any]] = []
            start = {
                "objective": context["objective"],
                "environment": "Synthetic local lab",
                "plan": context["plan"],
            }
            if context.get("domains"):
                start["domains"] = context["domains"]
            opened = await call(session, log, "start_exploration", start)
            session_id = opened.get("session_id")
            entry: dict[str, Any] = {
                key: context[key] for key in ("id", "expect", "lang")
            }
            entry["calls"] = log
            if not session_id:
                report["contexts"].append(entry)
                continue
            listed = await call(
                session,
                log,
                "explore_next",
                {
                    "session_id": session_id,
                    "limit": LIMIT,
                    "observations": context["facts"],
                },
            )
            first = offers(listed)
            if first:
                offer_id = first[0].get("id") or first[0].get("candidate")
                if offer_id:
                    await call(
                        session,
                        log,
                        "explore_next",
                        {"session_id": session_id, "detail": offer_id},
                    )
                    # A synthetic executed step, then the outcome citing it.
                    fact = context["facts"][0]
                    step = {
                        key: fact[key]
                        for key in ("target", "component", "operation", "entity")
                        if key in fact
                    }
                    await call(
                        session,
                        log,
                        "explore_next",
                        {
                            "session_id": session_id,
                            "limit": 0,
                            "observations": [
                                {
                                    **step,
                                    "text": "Ran the offered check on a synthetic record",
                                    "evidence": ["synthetic.png"],
                                }
                            ],
                        },
                    )
                    await call(
                        session,
                        log,
                        "record_outcomes",
                        {
                            "session_id": session_id,
                            "outcomes": [
                                {
                                    "candidate": offer_id,
                                    "outcome": "passed",
                                    "summary": "Synthetic capture run",
                                    "evidence": [
                                        {
                                            "ref": "synthetic.png",
                                            "shows": "Synthetic result",
                                        }
                                    ],
                                }
                            ],
                        },
                    )
            await call(
                session,
                log,
                "finish_exploration",
                {
                    "session_id": session_id,
                    "summary": "Capture only; no test executed",
                },
            )
            entry["offered"] = [
                item.get("patterns") or item.get("pattern_ids") or item.get("source")
                for item in first
            ]
            report["contexts"].append(entry)
    output.write_text(
        json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output", type=Path, default=Path("evaluation/task080b/routine3-capture.json")
    )
    parser.add_argument(
        "--executable", nargs="+", default=[sys.executable, "-m", "bugatlas"]
    )
    parser.add_argument(
        "--contexts",
        type=Path,
        help="Optional contexts file (TASK-081B format) to capture instead of C01-C19.",
    )
    args = parser.parse_args()
    if args.contexts:
        loaded = json.loads(args.contexts.read_text(encoding="utf-8"))["contexts"]
        CONTEXTS[:] = [
            {**item, "expect": ",".join(item.get("expected_patterns", []))}
            for item in loaded
        ]
    asyncio.run(run(args.executable, args.output))


if __name__ == "__main__":
    main()
