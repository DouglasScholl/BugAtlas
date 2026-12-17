"""Equivalent checks within one session, over a real STDIO server (TASK-074).

Fictional schedule data. A finished cross-view check covers its rewordings for
the same entity, before and after a server restart; a later reading with the
same count but another set (or a lost repeated member) reopens it; a count
check and an independent consumer are never absorbed.
"""

import asyncio
from contextlib import AsyncExitStack
from pathlib import Path

from tests.integration.test_routine_stdio import connect

PLAN = [
    {"target": "Periods", "component": "form", "operations": ["read"]},
    {"target": "Rules", "component": "form", "operations": ["read"]},
]


def reading(target, members, evidence, entity="Comercial", key=None):
    item = {
        "text": (
            f"Period {entity} has {len(members)} intervals: "
            if target == "Periods"
            else f"Rule 4 uses period {entity}; preview counter {len(members)}, grid lists: "
        )
        + ", ".join(members),
        "target": target,
        "component": "form",
        "operation": "read",
        "entity": entity,
        "value": len(members),
        "values": members,
        "evidence": [evidence],
    }
    return item | ({"key": key} if key else {})


def titles(result):
    return [item["title"] for item in result["candidates"]]


async def offered(client, session_id, observations=None):
    args = {"session_id": session_id, "limit": 5}
    if observations:
        args["observations"] = observations
    return await client.call("explore_next", args)


async def journey(data: Path, later, same=("mon 08-12", "mon 13-18")):
    """Record the cross-view check, then report what is offered after ``later``."""
    async with AsyncExitStack() as stack:
        client = await connect(stack, data, "routine-3")
        start = await client.call(
            "start_exploration",
            {
                "objective": "Schedule periods reused by rules",
                "environment": "Fictional lab",
                "domains": ["firewall"],
                "plan": PLAN,
            },
        )
        session_id = start["session_id"]
        same = list(same)
        first = await offered(
            client,
            session_id,
            [reading("Periods", same, "p.png"), reading("Rules", same, "q.png")],
        )
        cross = next(
            item for item in first["candidates"] if "(shared data)" in item["title"]
        )
        assert any("interval" in title for title in titles(first))
        assert any("counter" in title for title in titles(first))
        recorded = await client.call(
            "record_outcomes",
            {
                "session_id": session_id,
                "outcomes": [
                    {
                        "candidate": cross["id"],
                        "outcome": "passed",
                        "summary": "Both views list the same two intervals",
                        "evidence": [{"ref": "q.png", "shows": "same intervals"}],
                    }
                ],
            },
        )
        assert recorded["recorded"][0]["outcome"] == "passed"
        quiet = titles(await offered(client, session_id))
        after = titles(await offered(client, session_id, later)) if later else quiet
    async with AsyncExitStack() as stack:
        client = await connect(stack, data, "routine-3")
        restarted = titles(await offered(client, session_id))
    return quiet, after, restarted


def test_reworded_check_is_suppressed_before_and_after_restart(tmp_path):
    quiet, _, restarted = asyncio.run(journey(tmp_path, None))
    for listed in (quiet, restarted):
        # The interval check on the same entity asks what the cross-view check read.
        assert not any("interval preservation" in title for title in listed)
        assert not any(title.endswith("(shared data)") for title in listed)
        # A count check is a different question: equal counts can hide other sets.
        assert any("counter" in title for title in listed)
    assert quiet == restarted


def test_equal_counts_with_another_set_reopen(tmp_path):
    later = [reading("Rules", ["mon 08-12", "mon 14-18"], "q2.png")]
    _, after, restarted = asyncio.run(journey(tmp_path, later))
    for listed in (after, restarted):
        assert any("interval preservation" in title for title in listed)
        assert any(
            title.startswith("Re-check after a later reading") for title in listed
        )


def test_lost_repeated_interval_reopens(tmp_path):
    # Composition with a repeated interval: the consumer later drops one repetition.
    later = [reading("Rules", ["mon 08-12"], "q3.png")]
    _, after, _ = asyncio.run(journey(tmp_path, later, ("mon 08-12", "mon 08-12")))
    assert any(title.startswith("Re-check after a later reading") for title in after)


def test_reworded_reading_does_not_reopen(tmp_path):
    later = [reading("Rules", ["mon 13-18", "mon 08-12"], "q4.png")]
    _, after, _ = asyncio.run(journey(tmp_path, later))
    assert not any("interval preservation" in title for title in after)
    assert not any(title.startswith("Re-check") for title in after)


def test_other_entity_and_independent_consumer_stay_open(tmp_path):
    later = [
        reading("Periods", ["sat 09-13"], "p5.png", entity="Plantao"),
        reading("Rules", ["sat 09-13"], "q5.png", entity="Plantao"),
    ]
    _, after, _ = asyncio.run(journey(tmp_path, later))
    assert any("Plantao" in title for title in after)
