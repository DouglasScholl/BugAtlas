"""Pilot 07A, reconstructed with synthetic data over the public routine-3 MCP tools.

The trails live in ``evaluation/task082/pilot07a.py`` (approximations, see
``evaluation/task082/pilot07a_map.md``). Invalid historical inputs must stay
refused; the contract must let a corrected resend keep all of its evidence and
leave no false pending result.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.mcp_server import ServerConfig, create_server
from evaluation.task082 import pilot07a

ROOT = Path(__file__).resolve().parents[2]


def play(tmp_path: Path, trail: str, *, stdio: bool = False) -> list[dict[str, Any]]:
    runner = pilot07a.run_stdio if stdio else pilot07a.run_memory
    return asyncio.run(runner(ROOT, tmp_path, pilot07a.TRAILS[trail]()))


def by_step(log: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {row["n"]: row for row in log}


def test_historical_invalid_inputs_stay_refused(tmp_path):
    log = by_step(play(tmp_path, "historical"))
    refused = {n for n, row in log.items() if not row["ok"]}
    # The pilot's five refusals: missing relation confidence, missing variations,
    # a citation on another condition, an unlinked citation, an invalid outcome.
    assert refused == {"5", "7", "8", "10", "15"}
    assert log["5"]["error"] == "invalid_arguments"
    assert log["7"]["error"] == "incomplete_outcomes"
    assert log["15"]["error"] == "invalid_arguments"
    assert log["8"]["error"] == log["10"]["error"] == "invalid_discovery_evidence"
    finish = log["19"]["body"]
    # The real suspicion stays open: no green closing is bought by hiding it.
    assert finish["status"] == "completed_with_gaps"
    assert finish["gaps"]["suspected_unverified"]
    assert finish["investigations"] == {
        "confirmed_defect": 1,
        "suspected_defect": 1,
        "passed": 4,
        "inconclusive": 1,
    }
    # Schema refusals never become results or pending items.
    assert finish["explored"]["independent_discoveries"] == 7


def test_condition_mismatch_names_the_differing_field(tmp_path):
    body = by_step(play(tmp_path, "historical"))["8"]["body"]
    detail = body["detail"]
    # Before TASK-082 the detail read "form create but the result is form create".
    assert "condition differs" in detail
    assert "citation boundary, result none" in detail
    assert body["field"] == "outcomes.0.discovery.observation_ids.0"
    assert body["retryable"] is True and body["state_changed"] is False
    assert len(json.dumps(body).encode()) <= 950


def test_rejected_batch_names_each_item_and_its_state(tmp_path):
    log = by_step(play(tmp_path, "historical"))
    first = log["8"]["body"]["pending"]
    assert [entry.split()[1:] for entry in first] == [
        ["#0", "invalid"],
        ["#1", "not", "checked"],
        ["#2", "not", "checked"],
    ]
    second = log["10"]["body"]["pending"]
    # Item 0 passed its checks but the atomic batch saved nothing.
    assert [entry.split(" ", 2)[1:] for entry in second] == [
        ["#0", "valid, not saved"],
        ["#1", "invalid"],
    ]
    assert all(entry.startswith("PND-") for entry in first + second)


def test_corrected_resends_keep_evidence_and_leave_no_false_pending(tmp_path):
    log = by_step(play(tmp_path, "historical_corrected"))
    assert log["11"]["ok"], log["11"]["detail"]
    finish = log["19"]["body"]
    assert finish["gaps"]["unresolved_results"] == []
    assert "unresolved_results" not in finish["explored"]
    assert finish["investigations"] == {
        "confirmed_defect": 1,
        "suspected_defect": 1,
        "passed": 4,
        "inconclusive": 1,
    }
    # Invalid attempts stay counted as history, apart from current pending work.
    assert finish["explored"]["rejected_calls"] == 3
    assert finish["status"] == "completed_with_gaps"  # the real suspicion


def test_correct_trail_has_no_refusal_and_no_pending(tmp_path):
    log = play(tmp_path, "correct")
    assert all(row["ok"] for row in log), [r for r in log if not r["ok"]]
    finish = log[-1]["body"]
    assert finish["gaps"]["unresolved_results"] == []


def test_uncorrected_resend_with_new_content_stays_pending(tmp_path):
    # The pilot's own #11: fewer citations, shorter title, other variations.
    # Nothing ties it to the rejected items, so they stay pending (legitimately).
    finish = by_step(play(tmp_path, "historical"))["19"]["body"]
    assert finish["gaps"]["unresolved_results"]
    # Closing lines keep the historical label shape (title and error code).
    assert all("(" in line for line in finish["gaps"]["unresolved_results"])


def test_stdio_replay_matches_memory(tmp_path):
    memory = play(tmp_path / "m", "historical")
    stdio = play(tmp_path / "s", "historical", stdio=True)
    assert [(r["n"], r["ok"], r["error"]) for r in memory] == [
        (r["n"], r["ok"], r["error"]) for r in stdio
    ]


# --- corrects validation -----------------------------------------------------


def server(tmp_path: Path) -> Any:
    return create_server(
        ServerConfig(
            root=ROOT / "knowledge",
            index=tmp_path / "index.db",
            session_store=tmp_path / "session.db",
            offer_store=tmp_path / "offers.db",
            telemetry_store=tmp_path / "telemetry.db",
            tool_profile="routine-3",
        )
    )


async def call(client: Any, tool: str, args: dict[str, Any]) -> tuple[bool, dict]:
    return pilot07a.parse(await client.call_tool(tool, args))


async def opened(
    client: Any, objective: str | None = None
) -> tuple[str, dict[str, str]]:
    start_args = dict(
        pilot07a.START, objective=objective or pilot07a.START["objective"]
    )
    ok, start = await call(client, "start_exploration", start_args)
    assert ok, start
    sid = start["session_id"]
    ok, saved = await call(
        client,
        "explore_next",
        {"session_id": sid, "limit": 0, "observations": pilot07a.C4},
    )
    assert ok, saved
    return sid, saved["saved"]["ids"]


def unlinked(ids: dict[str, str]) -> dict[str, Any]:
    # a_create (mx-a) then ttl_low (mx-b, boundary): no shared entity, no relation.
    return pilot07a.passed_limits([ids["a_create"], ids["ttl_low"]])


@pytest.mark.parametrize(
    "case",
    ["unknown", "other_operation", "twice", "other_session", "resolved"],
)
def test_corrects_is_checked_before_anything_is_written(tmp_path, case):
    async def run() -> dict[str, Any]:
        async with create_connected_server_and_client_session(
            server(tmp_path)
        ) as client:
            sid, ids = await opened(client)
            ok, refused = await call(
                client,
                "record_outcomes",
                {"session_id": sid, "outcomes": [unlinked(ids)]},
            )
            assert not ok
            ref = refused["pending"][0].split()[0]
            good = pilot07a.passed_limits([ids["a_create"]])
            if case == "unknown":
                items = [dict(good, corrects="PND-000000000000")]
            elif case == "other_operation":
                edit = {
                    "discovery": {
                        "target": pilot07a.DNS,
                        "component": "form",
                        "operation": "update",
                        "title": "Edit saves",
                        "expected": "Edit saves",
                        "expected_source": "Form",
                        "observation_ids": [ids["a_edit"]],
                    },
                    "outcome": "passed",
                    "summary": "Saved",
                    "variations": ["value change"],
                }
                items = [dict(edit, corrects=ref)]
            elif case == "twice":
                items = [dict(good, corrects=ref), dict(good, corrects=ref)]
            elif case == "other_session":
                other, other_ids = await opened(client, "A second, separate session")
                assert other != sid
                items = [
                    dict(pilot07a.passed_limits([other_ids["a_create"]]), corrects=ref)
                ]
                sid = other
            else:  # resolved: a first valid correction consumes the ref
                ok, _ = await call(
                    client,
                    "record_outcomes",
                    {"session_id": sid, "outcomes": [dict(good, corrects=ref)]},
                )
                assert ok
                items = [dict(good, summary="again", corrects=ref)]
            ok, body = await call(
                client, "record_outcomes", {"session_id": sid, "outcomes": items}
            )
            ok_finish, finish = await call(
                client, "finish_exploration", {"session_id": sid}
            )
            assert ok_finish
            return {"ok": ok, "body": body, "finish": finish, "ref": ref}

    result = asyncio.run(run())
    assert not result["ok"]
    assert result["body"]["error"] == "invalid_correction"
    assert result["body"]["state_changed"] is False
    assert "pending" not in result["body"]  # an input error, not a rejected result
    finish = result["finish"]
    if case in {"unknown", "other_operation", "twice"}:
        # The original rejection is still pending in its session.
        assert finish["explored"]["unresolved_results"] == 1
        assert len(finish["gaps"]["unresolved_results"]) == 1


def test_title_similarity_never_reconciles(tmp_path):
    async def run() -> dict[str, Any]:
        async with create_connected_server_and_client_session(
            server(tmp_path)
        ) as client:
            sid, ids = await opened(client)
            ok, _ = await call(
                client,
                "record_outcomes",
                {"session_id": sid, "outcomes": [unlinked(ids)]},
            )
            assert not ok
            # Same title, other surface condition and citation: a different result.
            other = pilot07a.passed_limits(
                [ids["ttl_low"]], condition="boundary", variations=("TTL 59 only",)
            )
            ok, _ = await call(
                client, "record_outcomes", {"session_id": sid, "outcomes": [other]}
            )
            assert ok
            ok, finish = await call(client, "finish_exploration", {"session_id": sid})
            assert ok
            return finish

    finish = asyncio.run(run())
    assert len(finish["gaps"]["unresolved_results"]) == 1


def test_lost_response_retry_is_not_a_second_result(tmp_path):
    async def run() -> tuple[dict, dict, dict]:
        async with create_connected_server_and_client_session(
            server(tmp_path)
        ) as client:
            sid, ids = await opened(client)
            body = {
                "session_id": sid,
                "outcomes": [pilot07a.passed_limits([ids["a_create"]])],
            }
            ok1, first = await call(client, "record_outcomes", body)
            ok2, second = await call(client, "record_outcomes", body)
            assert ok1 and ok2
            ok, finish = await call(client, "finish_exploration", {"session_id": sid})
            assert ok
            return first, second, finish

    _, second, finish = asyncio.run(run())
    assert second["replayed"] is True
    assert finish["investigations"] == {"passed": 1}


def test_lost_response_of_a_correction_is_replayed(tmp_path):
    # Codex review on PR #96: the ref is consumed by the first call, so the
    # identical retry must be answered by its receipt, not refused.
    async def run() -> tuple[bool, dict, dict]:
        async with create_connected_server_and_client_session(
            server(tmp_path)
        ) as client:
            sid, ids = await opened(client)
            ok, refused = await call(
                client,
                "record_outcomes",
                {"session_id": sid, "outcomes": [unlinked(ids)]},
            )
            assert not ok
            ref = refused["pending"][0].split()[0]
            body = {
                "session_id": sid,
                "outcomes": [
                    dict(pilot07a.passed_limits([ids["a_create"]]), corrects=ref)
                ],
            }
            ok1, _ = await call(client, "record_outcomes", body)
            assert ok1
            ok2, second = await call(client, "record_outcomes", body)
            ok, finish = await call(client, "finish_exploration", {"session_id": sid})
            assert ok
            return ok2, second, finish

    ok2, second, finish = asyncio.run(run())
    assert ok2, second
    assert second["replayed"] is True
    assert finish["investigations"] == {"passed": 1}
    assert finish["gaps"]["unresolved_results"] == []


def test_a_correction_consumes_only_its_own_ref(tmp_path):
    # Codex review on PR #96: corrected content that equals another pending
    # result must not also clear that other result.
    async def run() -> dict:
        async with create_connected_server_and_client_session(
            server(tmp_path)
        ) as client:
            sid, ids = await opened(client)
            first = unlinked(ids)
            other = pilot07a.passed_limits(
                [ids["a_create"], ids["ttl_low"]],
                title="TTL edge kept on create",
                variations=("TTL 58", "TTL 86400"),
            )
            refs = []
            for item in (first, other):
                ok, refused = await call(
                    client,
                    "record_outcomes",
                    {"session_id": sid, "outcomes": [item]},
                )
                assert not ok
                refs.append(refused["pending"][0].split()[0])
            ok, _ = await call(
                client,
                "explore_next",
                {
                    "session_id": sid,
                    "limit": 0,
                    "relations": [
                        {
                            "kind": "both sides of the TTL limit",
                            "between": [ids["ttl_low"], ids["a_create"]],
                            "source": "observed",
                        }
                    ],
                },
            )
            assert ok
            # The second result's exact content, sent as the first one's correction.
            ok, body = await call(
                client,
                "record_outcomes",
                {"session_id": sid, "outcomes": [dict(other, corrects=refs[0])]},
            )
            assert ok, body
            ok, finish = await call(client, "finish_exploration", {"session_id": sid})
            assert ok
            return finish

    finish = asyncio.run(run())
    assert finish["explored"]["unresolved_results"] == 1
    assert finish["gaps"]["unresolved_results"] == [
        "TTL edge kept on create (invalid_discovery_evidence)"
    ]


def test_pending_ref_survives_a_restart(tmp_path):
    async def reject() -> tuple[str, str]:
        async with create_connected_server_and_client_session(
            server(tmp_path)
        ) as client:
            sid, ids = await opened(client)
            ok, body = await call(
                client,
                "record_outcomes",
                {"session_id": sid, "outcomes": [unlinked(ids)]},
            )
            assert not ok
            return sid, body["pending"][0].split()[0]

    async def resume(sid: str, ref: str) -> dict[str, Any]:
        async with create_connected_server_and_client_session(
            server(tmp_path)
        ) as client:
            ok, snap = await call(client, "start_exploration", {"session_id": sid})
            assert ok, snap
            # Re-save the same facts: identical observations keep their IDs.
            ok, saved = await call(
                client,
                "explore_next",
                {"session_id": sid, "limit": 0, "observations": pilot07a.C4},
            )
            assert ok
            ids = saved["saved"]["ids"]
            ok, _ = await call(
                client,
                "record_outcomes",
                {
                    "session_id": sid,
                    "outcomes": [
                        dict(pilot07a.passed_limits([ids["a_create"]]), corrects=ref)
                    ],
                },
            )
            assert ok
            ok, finish = await call(client, "finish_exploration", {"session_id": sid})
            return finish

    sid, ref = asyncio.run(reject())
    finish = asyncio.run(resume(sid, ref))
    assert finish["gaps"]["unresolved_results"] == []


# --- closing -----------------------------------------------------------------


def test_closing_names_why_each_area_is_open(tmp_path):
    finish = play(tmp_path, "correct")[-1]["body"]
    lines = finish["gaps"]["areas_untouched"]
    # A supporting citation does not cover another surface; it is named as such.
    assert any("only support for INV-" in line for line in lines)
    # A tested surface with an open suspicion stays a gap with its result.
    assert any("tested (suspected_defect)" in line for line in lines)
    # Explicit cleanup is not a gap; it is counted and named apart.
    assert finish["explored"]["cleanup_only"] >= 1
    restored = finish["report"].split("only restored your changes (not gaps): ")[1]
    assert "delete" in restored.split(". ", 1)[0]
    assert not any("delete" in line for line in lines)


def test_delete_is_not_inferred_as_cleanup(tmp_path):
    # Same session content, but the agent did not mark its deletion.
    finish = by_step(play(tmp_path, "historical"))["19"]["body"]
    assert "cleanup_only" not in finish["explored"]
    assert "restored your changes" not in finish["report"]
    assert any("delete" in line for line in finish["gaps"]["areas_untouched"])


def test_ignored_offer_alone_keeps_completed(tmp_path):
    async def run() -> dict[str, Any]:
        async with create_connected_server_and_client_session(
            server(tmp_path)
        ) as client:
            ok, start = await call(
                client,
                "start_exploration",
                {
                    "objective": "Check one form",
                    "environment": "Synthetic lab",
                    "plan": [
                        {
                            "target": "Notes",
                            "component": "form",
                            "operations": ["create"],
                        }
                    ],
                },
            )
            assert ok
            sid = start["session_id"]
            ok, listed = await call(
                client,
                "explore_next",
                {
                    "session_id": sid,
                    "limit": 1,
                    "observations": [
                        {
                            "key": "c",
                            "text": "Created note N-1 with a long title; it shows in the list",
                            "target": "Notes",
                            "component": "form",
                            "operation": "create",
                            "entity": "n-1",
                            "evidence": ["n1.png"],
                        }
                    ],
                },
            )
            assert ok
            ok, _ = await call(
                client,
                "record_outcomes",
                {
                    "session_id": sid,
                    "outcomes": [
                        {
                            "discovery": {
                                "component": "form",
                                "operation": "create",
                                "title": "Create shows the note",
                                "expected": "The note is listed",
                                "expected_source": "Form",
                                "observation_ids": [listed["saved"]["ids"]["c"]],
                            },
                            "outcome": "passed",
                            "summary": "Listed",
                            "variations": ["long title"],
                        }
                    ],
                },
            )
            assert ok
            ok, finish = await call(client, "finish_exploration", {"session_id": sid})
            assert ok
            return {"listed": listed, "finish": finish}

    result = asyncio.run(run())
    finish = result["finish"]
    assert finish["status"] == "completed", finish
    if result["listed"].get("candidates"):
        assert finish["gaps"]["offered_not_executed"] >= 1


# --- area survey ----------------------------------------------------------------


def test_survey_separates_fact_premise_and_question(tmp_path):
    survey = play(tmp_path, "historical")[1]["body"]
    option = survey["options"][0]
    fact = option["basis"][0].split(": ", 1)[1]
    # The area's own name ("... policy") is not a stated rule ...
    assert "stated rule" not in option["why"].lower()
    # ... and the fact never comes back as the expected result.
    assert fact not in option["expected"]
    assert fact not in option["hypothesis"]
    deferred = {item["area"]: item["why"] for item in survey["deferred"]}
    assert "no rule, relation" in deferred["lists"]


# Codex review on PR #96: cleanup is filtered against every gap, not the
# lifecycle summary's first eight, so a restored surface never hides an open one.
_SURFACES = (
    [
        (pilot07a.DNS, "form", op, cond)
        for op in ("create", "read", "update", "delete")
        for cond in (None, "boundary")
    ]
    + [
        (pilot07a.LISTS, "data_table", op, None)
        for op in ("create", "read", "update", "delete")
    ]
    + [(pilot07a.GRID, "data_table", "read", None)]
)


@pytest.mark.parametrize("keep", range(len(_SURFACES)))
def test_many_cleanup_surfaces_never_hide_an_open_one(tmp_path, keep):
    def step(index: int) -> dict[str, Any]:
        target, component, operation, condition = _SURFACES[index]
        item: dict[str, Any] = {
            "text": f"Step {index} on {component} {operation}",
            "target": target,
            "component": component,
            "operation": operation,
            "entity": f"e{index}",
            "evidence": [f"s{index}.png"],
        }
        if condition:
            item["condition"] = condition
        if index != keep:
            item["cleanup"] = True
        return item

    async def run() -> dict[str, Any]:
        async with create_connected_server_and_client_session(
            server(tmp_path)
        ) as client:
            ok, start = await call(client, "start_exploration", pilot07a.START)
            assert ok, start
            sid = start["session_id"]
            ok, saved = await call(
                client,
                "explore_next",
                {
                    "session_id": sid,
                    "limit": 0,
                    "observations": [step(i) for i in range(len(_SURFACES))],
                },
            )
            assert ok, saved
            ok, finish = await call(client, "finish_exploration", {"session_id": sid})
            assert ok
            return finish

    finish = asyncio.run(run())
    assert finish["status"] == "completed_with_gaps"
    assert len(finish["gaps"]["areas_untouched"]) == 1
    assert finish["explored"]["cleanup_only"] > 8
