"""A refused batch lists every gap and leaves one pending ref per result."""

import asyncio
import json
import re
from pathlib import Path
from typing import Any

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.diagnostics import routine_diagnostic
from bugatlas.mcp_server import ServerConfig, create_server
from bugatlas.sessions.store import SessionError

ROOT = Path(__file__).resolve().parents[2]


def result(
    obs: str, title: str, *, full: bool = False, **changes: Any
) -> dict[str, Any]:
    item: dict[str, Any] = {
        "outcome": "confirmed_defect",
        "summary": f"Total 2 {title}",
        "discovery": {
            "target": "Pedido",
            "component": "form",
            "operation": "create",
            "title": title,
            "expected": "3",
            "expected_source": "regra",
            "observation_ids": [obs],
        },
        "finding": {"title": title},
    }
    if full:
        item |= {
            "variations": [f"3 itens {title}"],
            "confidence": "high",
            "evidence": [{"ref": "shot1", "shows": "total 2"}],
            "finding": {
                "title": title,
                "steps": ["criar"],
                "confidence_rationale": "repetido",
                "reproducibility": "2/2",
            },
        }
    return item | changes


def run(tmp_path, scenario) -> None:
    async def main() -> None:
        app = create_server(
            ServerConfig(
                root=ROOT / "knowledge",
                index=tmp_path / "i.db",
                session_store=tmp_path / "s.db",
                offer_store=tmp_path / "o.db",
                telemetry_store=tmp_path / "t.db",
                tool_profile="routine-3",
            )
        )
        async with create_connected_server_and_client_session(app) as client:

            async def call(name: str, **arguments: Any) -> dict[str, Any]:
                reply = await client.call_tool(name, arguments)
                if reply.isError:
                    text = reply.content[0].text
                    return json.loads(text[text.index("{") :])
                return reply.structuredContent

            opened = await call(
                "start_exploration",
                objective="Pedidos",
                environment="Lab",
                plan=[
                    {
                        "target": "Pedido",
                        "component": "form",
                        "operations": ["create", "read"],
                    }
                ],
            )
            sid = opened["session_id"]
            saved = await call(
                "explore_next",
                session_id=sid,
                limit=3,
                observations=[
                    {
                        "text": "Total must equal the sum of items; it showed 2 for 3 items",
                        "target": "Pedido",
                        "component": "form",
                        "operation": "create",
                        "evidence": ["shot1"],
                    }
                ],
            )
            obs = re.search(r"OBS-[0-9a-f]+", json.dumps(saved)).group(0)

            async def record(*items: dict[str, Any]) -> dict[str, Any]:
                return await call(
                    "record_outcomes", session_id=sid, outcomes=list(items)
                )

            async def pending() -> list[str]:
                done = await call(
                    "finish_exploration", session_id=sid, acknowledge_active=True
                )
                return done["gaps"].get("unresolved_results", [])

            await scenario(obs, saved, record, pending)

    asyncio.run(main())


@pytest.mark.parametrize("named", [False, True])
def test_a_corrected_batch_clears_every_pending_result(tmp_path, named):
    async def scenario(obs, saved, record, pending):
        refused = await record(*(result(obs, t) for t in "ABC"))
        assert refused["error"] == "incomplete_outcomes"
        assert refused["missing"]["evidence"] == [0, 1, 2]
        assert len(set(refused["pending"])) == 3
        extra = [{"corrects": ref} if named else {} for ref in refused["pending"]]
        accepted = await record(
            *(result(obs, t, full=True, **e) for t, e in zip("ABC", extra, strict=True))
        )
        assert "error" not in accepted, accepted
        assert await pending() == []

    run(tmp_path, scenario)


def test_unsent_corrections_stay_visible(tmp_path):
    async def scenario(obs, saved, record, pending):
        await record(*(result(obs, t) for t in "ABC"))
        assert await pending() == ["A (incomplete)", "B (incomplete)", "C (incomplete)"]

    run(tmp_path, scenario)


def test_results_that_share_a_title_are_counted_apart(tmp_path):
    async def scenario(obs, saved, record, pending):
        await record(result(obs, "Same"), result(obs, "Same", summary="Other"))
        await record(result(obs, "Same", full=True))
        assert await pending() == ["Same (incomplete)"]

    run(tmp_path, scenario)


def test_a_correction_that_is_still_incomplete_replaces_its_ref(tmp_path):
    async def scenario(obs, saved, record, pending):
        first = await record(result(obs, "Old"))
        await record(result(obs, "New", corrects=first["pending"][0]))
        assert await pending() == ["New (incomplete)"]

    run(tmp_path, scenario)


def test_an_offered_candidate_can_be_corrected(tmp_path):
    async def scenario(obs, saved, record, pending):
        assert saved["candidates"], "scenario needs one offer"
        base = {"candidate": saved["candidates"][0]["id"], "summary": "Total 2"}
        refused = await record(base | {"outcome": "blocked"})
        assert refused["missing"] == {"blocked_reason": [0]}
        accepted = await record(
            base
            | {
                "outcome": "blocked",
                "blocked_reason": "no access",
                "corrects": refused["pending"][0],
            }
        )
        assert "error" not in accepted, accepted
        assert await pending() == []

    run(tmp_path, scenario)


def test_ten_results_with_different_gaps_are_all_named(tmp_path):
    async def scenario(obs, saved, record, pending):
        full = result(obs, "x", full=True)
        items = []
        for index in range(10):
            item = result(obs, f"T{index}", full=True)
            item["finding"] = dict(full["finding"])
            if index + 1 & 1:
                del item["finding"]["steps"]
            for bit, name in enumerate(("evidence", "confidence"), 1):
                if (index + 1) >> bit & 1:
                    del item[name]
            if index + 1 >= 8:
                del item["finding"]["reproducibility"]
            if index % 2:
                item["finding"]["severity"] = "high"
            items.append(item)
        refused = await record(*items)
        assert refused["error"] == "incomplete_outcomes"
        named = {i for items in refused["missing"].values() for i in items}
        assert named == set(range(10))
        assert len(refused["pending"]) == 10

    run(tmp_path, scenario)


def test_a_complete_batch_leaves_nothing_pending(tmp_path):
    async def scenario(obs, saved, record, pending):
        assert "error" not in await record(result(obs, "Fine", full=True))
        assert await pending() == []

    run(tmp_path, scenario)


def test_own_tests_without_variations_are_saved(tmp_path):
    """In the TASK-085 triage this gap alone lost 14 of the 18 results sent."""

    async def scenario(obs, saved, record, pending):
        confirmed = result(obs, "Confirmed", full=True)
        suspected = result(obs, "Suspected", outcome="suspected_defect", full=True)
        passed = result(obs, "Passed", outcome="passed", full=True)
        del passed["finding"]
        batch = [confirmed, suspected, passed]
        for item in batch:
            del item["variations"]
        accepted = await record(*batch)
        assert len(accepted["recorded"]) == 3, accepted
        assert "without variations" in accepted["note"]
        assert await pending() == []
        assert b"Variations not reported" in (tmp_path / "s.db").read_bytes()

    run(tmp_path, scenario)


def test_a_secret_in_a_title_is_refused_and_never_kept(tmp_path):
    async def scenario(obs, saved, record, pending):
        await record(result(obs, "password: hunter2"))
        assert await pending() == []
        assert b"hunter2" not in (tmp_path / "o.db").read_bytes()

    run(tmp_path, scenario)


def test_a_result_refused_without_origin_can_be_corrected(tmp_path):
    async def scenario(obs, saved, record, pending):
        item = result(obs, "Found", full=True)
        origin = item.pop("discovery")
        refused = await record(item)
        assert refused["conflicts"] == {
            "give exactly one of candidate or discovery": [0]
        }
        fixed = item | {"discovery": origin, "corrects": refused["pending"][0]}
        accepted = await record(fixed)
        assert "error" not in accepted, accepted
        assert await pending() == []

    run(tmp_path, scenario)


def test_the_largest_possible_refusal_still_fits():
    """Every field and conflict, on all ten items: a bound, not a sample."""
    fields = (
        "blocked_reason",
        "evidence",
        "finding.title",
        "finding.steps",
        "finding.confidence_rationale",
        "finding.reproducibility",
        "finding.severity_rationale",
        "confidence",
    )
    conflicts = (
        "give exactly one of candidate or discovery",
        "blocked_reason only with blocked",
        "an own test cannot be blocked; use inconclusive",
        "finding only with a defect outcome",
    )
    everything = tuple(range(10))
    diagnostic = routine_diagnostic(
        SessionError(
            "incomplete_outcomes",
            "x",
            pending=tuple(f"PND-{n:012x}" for n in everything),
            missing=tuple((name, everything) for name in fields),
            conflicts=tuple((name, everything) for name in conflicts),
        ),
        tool="record_outcomes",
    )
    assert set(diagnostic["missing"]) == set(fields)
    assert set(diagnostic["conflicts"]) == set(conflicts)
    assert len(diagnostic["pending"]) == 10
    assert "fix" in diagnostic
