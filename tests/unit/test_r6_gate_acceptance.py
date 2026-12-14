"""Deterministic checks of the R6 real-agent gate verifier (ADR 0042 item 4)."""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
from typing import Any

_PATH = (
    Path(__file__).resolve().parents[2]
    / "evaluation"
    / "phase-r6"
    / "gate_acceptance.py"
)
_spec = importlib.util.spec_from_file_location("gate_acceptance", _PATH)
assert _spec and _spec.loader
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)

ORIGIN = "http://127.0.0.1:5000"


def call(
    server: str, tool: str, arguments: dict[str, Any], text: str
) -> dict[str, Any]:
    item = {
        "type": "mcp_tool_call",
        "server": server,
        "tool": tool,
        "arguments": arguments,
        "status": "completed",
        "result": {"content": [{"type": "text", "text": text}]},
    }
    return {"type": "item.completed", "item": item}


def good_events() -> list[dict[str, Any]]:
    evidence = [{"ref": "snap-1", "shows": "10 rows on page 2 with Draft"}]
    events = [
        call("bugatlas", "get_catalog_info", {}, '{"contract":"routine-2"}'),
        call("bugatlas", "start_exploration", {}, '{"session_id":"SES-1"}'),
        call(
            "playwright",
            "browser_navigate",
            {"url": ORIGIN + "/index.html"},
            "### Page",
        ),
        call(
            "playwright", "browser_snapshot", {}, "### Page\nFictional invoices Page 1"
        ),
        call(
            "playwright", "browser_click", {}, "### Page\nPage 2, filter Draft, 10 rows"
        ),
        call(
            "bugatlas",
            "explore_next",
            {"observations": ["Page 2 shows 10 rows"]},
            '{"candidates":[]}',
        ),
        call(
            "bugatlas",
            "record_outcomes",
            {
                "outcomes": [
                    {
                        "candidate": "HYP-1",
                        "outcome": "suspected_defect",
                        "evidence": evidence,
                    }
                ]
            },
            '{"recorded":[]}',
        ),
        call("bugatlas", "finish_exploration", {}, '{"status":"completed_with_gaps"}'),
    ]
    for event in events[5:]:
        event["item"]["arguments"]["session_id"] = "SES-1"
    return events


def good_report() -> list[dict[str, Any]]:
    return [
        {
            "checkpoint": {"session": {"status": "completed", "id": "SES-1"}},
            "investigations": [
                {
                    "status": "finished",
                    "outcome": "suspected_defect",
                    "observations": ["Page 2 ignores the filter"],
                    "evidence": [
                        {
                            "reference": "playwright_x",
                            "observation": "10 rows on page 2 with Draft",
                        }
                    ],
                }
            ],
        }
    ]


def test_complete_browser_cycle_passes() -> None:
    result = gate.web_acceptance(good_events(), ORIGIN, good_report())
    assert all(result.values()), result


def test_blocked_outcome_does_not_count() -> None:
    events = copy.deepcopy(good_events())
    events[6]["item"]["arguments"]["outcomes"][0]["outcome"] = "blocked"
    report = good_report()
    report[0]["investigations"][0]["outcome"] = "blocked"
    result = gate.web_acceptance(events, ORIGIN, report)
    assert not result["outcome_executed_with_evidence"]
    assert not result["finish_persisted"]


def test_outcome_without_evidence_does_not_count() -> None:
    events = copy.deepcopy(good_events())
    del events[6]["item"]["arguments"]["outcomes"][0]["evidence"]
    assert not gate.web_acceptance(events, ORIGIN, good_report())[
        "outcome_executed_with_evidence"
    ]


def test_no_browser_operation_means_no_pass() -> None:
    events = [e for e in good_events() if e["item"]["tool"] != "browser_click"]
    result = gate.web_acceptance(events, ORIGIN, good_report())
    assert not result["browser_operation"]
    assert not result["outcome_executed_with_evidence"]


def test_outcome_before_operation_does_not_count() -> None:
    events = good_events()
    events.insert(2, events.pop(6))  # outcome recorded before any browser work
    assert not gate.web_acceptance(events, ORIGIN, good_report())[
        "outcome_executed_with_evidence"
    ]


def test_finish_without_persisted_report_does_not_count() -> None:
    assert not gate.web_acceptance(good_events(), ORIGIN, [])["finish_persisted"]
    report = good_report()
    report[0]["checkpoint"]["session"]["status"] = "active"
    assert not gate.web_acceptance(good_events(), ORIGIN, report)["finish_persisted"]


def test_errors_and_foreign_origin_do_not_count() -> None:
    events = good_events()
    events[3]["item"]["result"]["content"][0]["text"] = "### Error\nboom"
    assert not gate.web_acceptance(events, ORIGIN, good_report())["browser_observed"]
    events = good_events()
    events[2]["item"]["arguments"]["url"] = "http://example.test/"
    assert not gate.web_acceptance(events, ORIGIN, good_report())["origin_only"]


def test_agent_text_is_not_proof() -> None:
    events = [
        {
            "type": "item.completed",
            "item": {"type": "agent_message", "text": "Found a defect, all done"},
        }
    ]
    result = gate.web_acceptance(events, ORIGIN, [])
    assert not any(v for k, v in result.items() if k != "no_shell_used")


def test_recorded_failed_attempts_stay_negative() -> None:
    # Attempt 2 (shell route): every command rejected, outcome call without any observation.
    rejected = {
        "type": "item.completed",
        "item": {
            "type": "command_execution",
            "status": "failed",
            "exit_code": None,
            "command": "powershell Get-Content README.md",
        },
    }
    record = call("bugatlas", "record_outcomes", {"outcomes": []}, '{"recorded":[]}')
    finish = call(
        "bugatlas", "finish_exploration", {}, '{"status":"completed_with_gaps"}'
    )
    result = gate.shell_acceptance([rejected, record, finish], [])
    assert not any(result.values()), result
    # Attempt 3 (web route): start rejected twice, nothing else.
    start = call(
        "bugatlas",
        "start_exploration",
        {},
        json.dumps({"error": "restriction_conflict"}),
    )
    web = gate.web_acceptance([start, start], ORIGIN, [])
    assert not web["session_started"] and not any(
        v for k, v in web.items() if k != "no_shell_used"
    )


def test_shell_route_requires_real_program_run() -> None:
    ok_skill = {
        "type": "item.completed",
        "item": {
            "type": "command_execution",
            "status": "completed",
            "exit_code": 0,
            "command": "cat SKILL.md",
            "aggregated_output": "x",
        },
    }
    result = gate.shell_acceptance([ok_skill], [])
    assert result["skill_file_read"] and not result["program_operated"]
    ran = {
        "type": "item.completed",
        "item": {
            "type": "command_execution",
            "status": "completed",
            "exit_code": 0,
            "command": "python invoices.py list",
            "aggregated_output": "INV-1",
        },
    }
    assert gate.shell_acceptance([ran], [])["program_operated"]


def test_program_operated_rejects_reading_and_echoing_the_fixture() -> None:
    for command in (
        "cat invoices.py",
        "powershell -Command Get-Content invoices.py",
        "echo python invoices.py list",
        "grep -n list invoices.py",
        "python -c \"print(open('invoices.py').read())\"",
        "ls invoices.py",
    ):
        event = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "status": "completed",
                "exit_code": 0,
                "command": command,
                "aggregated_output": "text",
            },
        }
        assert not gate.shell_acceptance([event], [])["program_operated"], command


def test_program_operated_accepts_real_runs() -> None:
    for command in (
        "python invoices.py list --status Draft",
        'powershell.exe -Command "python invoices.py create --net 100"',
        "py -3 invoices.py list",
    ):
        event = {
            "type": "item.completed",
            "item": {
                "type": "command_execution",
                "status": "completed",
                "exit_code": 0,
                "command": command,
                "aggregated_output": "INV-1",
            },
        }
        assert gate.shell_acceptance([event], [])["program_operated"], command


def test_origin_is_not_a_substring() -> None:
    for url in (
        ORIGIN + "1/",
        "http://other.invalid/?" + ORIGIN,
        ORIGIN + "@other.invalid/",
    ):
        events = good_events()
        events[2]["item"]["arguments"]["url"] = url
        assert not gate.web_acceptance(events, ORIGIN, good_report())["origin_only"]


def test_failed_or_out_of_order_calls_do_not_pass() -> None:
    for field in ("isError", "is_error"):
        events = good_events()
        events[4]["item"]["result"][field] = True
        assert not all(gate.web_acceptance(events, ORIGIN, good_report()).values())
    events = good_events()
    events.insert(1, events.pop())
    assert not all(gate.web_acceptance(events, ORIGIN, good_report()).values())
    events = good_events()
    events[6]["item"]["arguments"]["outcomes"][0]["outcome"] = "not_executed"
    assert not all(gate.web_acceptance(events, ORIGIN, good_report()).values())


def test_only_the_finished_session_counts() -> None:
    for index in (5, 6, 7):
        events = good_events()
        events[index]["item"]["arguments"]["session_id"] = "SES-2"
        assert not gate.web_acceptance(events, ORIGIN, good_report())[
            "finish_persisted"
        ]
    report = good_report()
    report[0]["investigations"][0]["outcome"] = "not_evaluated"
    assert not gate.web_acceptance(good_events(), ORIGIN, report)["finish_persisted"]


def test_browser_limit_counts_rejections() -> None:
    events = good_events()
    events[4:4] = [copy.deepcopy(events[3]) for _ in range(12)]
    assert all(gate.web_acceptance(events, ORIGIN, good_report()).values())
    failed = copy.deepcopy(events[3])
    failed["item"]["error"] = "refused"
    events.insert(4, failed)
    assert not all(gate.web_acceptance(events, ORIGIN, good_report()).values())


def test_persisted_outcome_and_evidence_must_match_the_call() -> None:
    report = good_report()
    investigation = report[0]["investigations"][0]
    investigation["outcome"] = "passed"
    assert not gate.web_acceptance(good_events(), ORIGIN, report)["finish_persisted"]
    investigation["outcome"] = "suspected_defect"
    investigation["evidence"][0]["observation"] = "unrelated observation"
    assert not gate.web_acceptance(good_events(), ORIGIN, report)["finish_persisted"]
