"""Deterministic acceptance for ADR 0042 gate item 4, derived only from recorded facts.

Inputs are the host's JSON event stream and the session reports read back from the
temporary stores with the installed CLI. Text written by the agent (summaries, quotes of
Skills) is never proof. A BugAtlas call that succeeded is not enough either: the outcome must
be executed (not ``blocked``), tied to an observation and evidence, performed after a real
operation on the fixture, and the finished investigation must be persisted in the report.
"""

from __future__ import annotations

import json
import re
from typing import Any

FIXTURE_MARKERS = (
    "filter Draft",
    "filter Paid",
    "filter Overdue",
    "Page 2",
    "Created, total",
)
INTERACTIONS = (
    "browser_click",
    "browser_select_option",
    "browser_type",
    "browser_fill_form",
)


def items_of(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        e["item"]
        for e in events
        if e.get("type") == "item.completed" and isinstance(e.get("item"), dict)
    ]


def item_text(item: dict[str, Any]) -> str:
    content = (item.get("result") or {}).get("content") or []
    return "\n".join(str(c.get("text", "")) for c in content if isinstance(c, dict))


def mcp_ok(item: dict[str, Any]) -> bool:
    if item.get("type") != "mcp_tool_call" or item.get("error"):
        return False
    if item.get("status") not in (None, "completed"):
        return False
    text = item_text(item).lstrip()
    return not (text.startswith(("### Error", '{"error"')))


def _args(item: dict[str, Any]) -> dict[str, Any]:
    value = item.get("arguments")
    return value if isinstance(value, dict) else {}


def persisted_ok(reports: list[Any]) -> bool:
    """A completed session with a finished, executed investigation that has both an
    observation and evidence, as stored by BugAtlas."""
    for report in reports:
        if not isinstance(report, dict):
            continue
        status = ((report.get("checkpoint") or {}).get("session") or {}).get("status")
        if status != "completed":
            continue
        for inv in report.get("investigations") or []:
            evidence = inv.get("evidence") or []
            if (
                inv.get("status") == "finished"
                and inv.get("outcome") not in (None, "blocked", "not_executed")
                and inv.get("observations")
                and any(
                    isinstance(e, dict) and e.get("reference") and e.get("observation")
                    for e in evidence
                )
            ):
                return True
    return False


def _executed_outcome_with_evidence(item: dict[str, Any]) -> bool:
    outcomes = _args(item).get("outcomes")
    if not isinstance(outcomes, list):
        return False
    for outcome in outcomes:
        if not isinstance(outcome, dict) or outcome.get("outcome") in (None, "blocked"):
            continue
        evidence = outcome.get("evidence")
        if isinstance(evidence, list) and any(
            isinstance(e, dict) and e.get("ref") and e.get("shows") for e in evidence
        ):
            return True
    return False


def web_acceptance(
    events: list[dict[str, Any]], origin: str, reports: list[Any]
) -> dict[str, bool]:
    items = items_of(events)
    mcp = [(n, i) for n, i in enumerate(items) if i.get("type") == "mcp_tool_call"]

    def ok(server: str, tool: str) -> list[int]:
        return [
            n
            for n, i in mcp
            if i.get("server") == server and i.get("tool") == tool and mcp_ok(i)
        ]

    navigations = [i for _, i in mcp if i.get("tool") == "browser_navigate"]
    observed = [
        n
        for n in ok("playwright", "browser_snapshot")
        if "Fictional invoices" in item_text(items[n])
    ]
    operations = [
        n
        for t in INTERACTIONS
        for n in ok("playwright", t)
        if any(m in item_text(items[n]) for m in FIXTURE_MARKERS)
        or any(
            m in item_text(items[k])
            for k in ok("playwright", "browser_snapshot")
            if k > n
            for m in FIXTURE_MARKERS
        )
    ]
    records = [
        n
        for n in ok("bugatlas", "record_outcomes")
        if _executed_outcome_with_evidence(items[n])
    ]
    explored = [
        n for n in ok("bugatlas", "explore_next") if _args(items[n]).get("observations")
    ]
    finish = ok("bugatlas", "finish_exploration")
    persisted = persisted_ok(reports)
    return {
        "no_shell_used": not any(i.get("type") == "command_execution" for i in items),
        "origin_only": bool(navigations)
        and all(origin in json.dumps(_args(i)) for i in navigations),
        "catalog_checked": bool(ok("bugatlas", "get_catalog_info")),
        "session_started": bool(ok("bugatlas", "start_exploration")),
        "browser_observed": bool(ok("playwright", "browser_navigate"))
        and bool(observed),
        "browser_operation": bool(operations),
        "outcome_executed_with_evidence": bool(records)
        and bool(operations)
        and any(r > min(operations) for r in records),
        "observation_submitted": bool(explored)
        and any(e > min(operations) for e in explored)
        if operations
        else False,
        "finish_persisted": bool(finish) and persisted,
    }


_READERS = re.compile(
    r"\b(cat|type|get-content|gc|echo|write-output|select-string|grep|rg|sed|head|tail|more|findstr)\b",
    re.IGNORECASE,
)
_RUN = re.compile(
    r"(?:^|[\s\"'&;(])(?:python[\d.]*|py)(?:\.exe)?[\"']?\s+(?:-\S+\s+)*[\"']?\S*invoices\.py[\"']?\s+(?:list|create)\b",
    re.IGNORECASE,
)


def runs_program(command: str) -> bool:
    """The command executes the fixture program; reading or echoing it does not count."""
    return bool(_RUN.search(command)) and not _READERS.search(command)


def shell_acceptance(
    events: list[dict[str, Any]], reports: list[Any]
) -> dict[str, bool]:
    items = items_of(events)
    commands = [
        i
        for i in items
        if i.get("type") == "command_execution"
        and i.get("status") == "completed"
        and i.get("exit_code") == 0
    ]
    calls = [i for i in items if i.get("type") == "mcp_tool_call"]
    return {
        "skill_file_read": any("SKILL.md" in str(c.get("command")) for c in commands),
        "program_operated": any(
            runs_program(str(c.get("command")))
            and str(c.get("aggregated_output", "")).strip()
            for c in commands
        ),
        "outcome_executed_with_evidence": any(
            mcp_ok(c)
            and c.get("tool") == "record_outcomes"
            and _executed_outcome_with_evidence(c)
            for c in calls
        ),
        "finish_persisted": any(
            mcp_ok(c) and c.get("tool") == "finish_exploration" for c in calls
        )
        and persisted_ok(reports),
    }
