"""Post-diagnosis fixes over real MCP STDIO (fictional "Surveys" lab, no real data).

1. A follow-up that sees the same suspicion again attaches to one finding.
2. A discovery whose cited observations carry no label accepts the outcome's label.
3. Authorization and integrity rejections are unchanged and leave state untouched.
"""

import asyncio
import json
import sqlite3
from contextlib import AsyncExitStack

from tests.integration.test_routine_stdio import connect

START = {
    "objective": "Check the fictional Surveys list",
    "environment": "Lab",
    "plan": [
        {
            "target": "Surveys",
            "component": "data_table",
            "operations": ["read", "filter"],
        },
        {"target": "Periods", "component": "form", "operations": ["create"]},
    ],
}


def obs(key, text, *, target="Surveys", component="data_table", operation="filter"):
    return {
        "text": text,
        "target": target,
        "component": component,
        "operation": operation,
        "key": key,
    }


def suspected(candidate, title, ref, note="once"):
    return {
        "candidate": candidate,
        "outcome": "suspected_defect",
        "summary": "Empty filter claims no survey exists",
        "confidence": "medium",
        "evidence": [{"ref": ref, "shows": "The empty filter message"}],
        "finding": {
            "title": title,
            "steps": ["Filter by an empty value"],
            "confidence_rationale": note,
        },
    }


def counts(data, sid):
    with sqlite3.connect(data / "sessions.sqlite3") as db:
        return tuple(
            db.execute(
                f"SELECT COUNT(*) FROM {table} WHERE session_id=?", (sid,)
            ).fetchone()[0]
            for table in ("findings", "investigations")
        )


async def followed(client, data, second_title):
    started = await client.call("start_exploration", START)
    sid = started["session_id"]
    listed = await client.call(
        "explore_next",
        {
            "session_id": sid,
            "revision": started["revision"],
            "limit": 5,
            "observations": [
                obs("a", "Empty filter says no survey exists"),
                obs("b", "Filter with a name shows the list"),
            ],
            "relations": [
                {
                    "kind": "derived_calculation",
                    "between": ["a", "b"],
                    "source": "observed",
                }
            ],
        },
    )
    first = await client.call(
        "record_outcomes",
        {
            "session_id": sid,
            "revision": listed["revision"],
            "outcomes": [
                suspected(listed["candidates"][0]["id"], "Empty filter lies", "empty")
            ],
        },
    )
    follow = first["recorded"][0]["follow_up"]["id"]
    second = await client.call(
        "record_outcomes",
        {
            "session_id": sid,
            "revision": first["revision"],
            "outcomes": [suspected(follow, second_title, "empty-repeat", "twice")],
        },
    )
    done = await client.call("finish_exploration", {"session_id": sid})
    return sid, first, second, done


def test_followup_repeating_a_finding_keeps_one_finding_and_one_gap(tmp_path):
    async def exercise():
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path, "routine-3")
            sid, first, second, done = await followed(
                client, tmp_path, "  empty FILTER lies "
            )
            assert counts(tmp_path, sid) == (1, 2)  # one finding, both attempts kept
            assert first["recorded"][0]["finding"]
            assert "finding" not in second["recorded"][0]
            assert second["recorded"][0]["outcome"] == "suspected_defect"
            assert len(done["findings"]) == 1
            assert len(done["gaps"]["suspected_unverified"]) == 1
            assert done["status"] == "completed_with_gaps"
            with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
                (document,) = db.execute(
                    "SELECT document FROM findings WHERE session_id=?", (sid,)
                ).fetchone()
            notes = json.loads(document)["report"]["limitations"]
            assert len(notes) == 1 and notes[0].startswith("Seen again in INV-")

    asyncio.run(exercise())


def test_followup_with_another_title_keeps_its_own_finding(tmp_path):
    async def exercise():
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path, "routine-3")
            sid, _, _, done = await followed(
                client, tmp_path, "Empty filter hides the create button"
            )
            assert counts(tmp_path, sid) == (2, 2)
            assert len(done["gaps"]["suspected_unverified"]) == 2

    asyncio.run(exercise())


def discovery_batch(sid, revision, ids, ref):
    return {
        "session_id": sid,
        "revision": revision,
        "outcomes": [
            {
                "discovery": {
                    "target": "Surveys",
                    "component": "data_table",
                    "operation": "filter",
                    "title": "Filter keeps a stale page",
                    "expected": "A new filter returns to page one",
                    "expected_source": "Observed behavior of the other list",
                    "observation_ids": ids,
                },
                "outcome": "passed",
                "summary": "The list returned to page one",
                "variations": ["Filtered from page two"],
                "evidence": [{"ref": ref, "shows": "Page one after filtering"}]
                if ref
                else [],
            }
        ],
    }


async def saved_ids(client, sid, revision, texts, *, evidence=()):
    items = [
        {**obs(f"k{i}", text), **({"evidence": list(evidence)} if evidence else {})}
        for i, text in enumerate(texts)
    ]
    listed = await client.call(
        "explore_next",
        {"session_id": sid, "revision": revision, "observations": items, "limit": 1},
    )
    return listed


def stored_ids(data, sid):
    with sqlite3.connect(data / "sessions.sqlite3") as db:
        return [
            row[0]
            for row in db.execute(
                "SELECT id FROM observations WHERE session_id=? ORDER BY rowid",
                (sid,),
            )
        ]


def test_discovery_uses_the_outcome_label_when_observations_have_none(tmp_path):
    async def exercise():
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path, "routine-3")
            started = await client.call("start_exploration", START)
            sid = started["session_id"]
            listed = await saved_ids(
                client, sid, started["revision"], ["Page two stays after a filter"]
            )
            ids = stored_ids(tmp_path, sid)
            before = counts(tmp_path, sid)
            # No label anywhere: still rejected, and the rejection names the field.
            bare = await client.call(
                "record_outcomes",
                discovery_batch(sid, listed["revision"], ids, None),
                error=True,
            )
            assert bare["error"] == "invalid_discovery_evidence"
            assert bare["field"].endswith("discovery.evidence")
            assert "outcome" in bare["detail"]
            assert counts(tmp_path, sid) == before
            # The outcome's label grounds the discovery without rewriting the observation.
            recorded = await client.call(
                "record_outcomes",
                discovery_batch(sid, listed["revision"], ids, "stale-page"),
            )
            assert recorded["recorded"][0]["outcome"] == "passed"
            with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
                (document,) = db.execute(
                    "SELECT document FROM observations WHERE session_id=? AND id=?",
                    (sid, ids[0]),
                ).fetchone()
            assert json.loads(document)["observation"]["evidence"] == []

    asyncio.run(exercise())


def test_label_bound_to_another_component_is_still_rejected(tmp_path):
    async def exercise():
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path, "routine-3")
            started = await client.call("start_exploration", START)
            sid = started["session_id"]
            await client.call(
                "explore_next",
                {
                    "session_id": sid,
                    "revision": started["revision"],
                    "observations": [
                        {
                            **obs(
                                "p",
                                "Period days are required",
                                target="Periods",
                                component="form",
                                operation="create",
                            ),
                            "evidence": ["period-days"],
                        },
                        obs("s", "Page two stays after a filter"),
                    ],
                },
            )
            ids = stored_ids(tmp_path, sid)
            revision = (
                await client.call(
                    "explore_next", {"session_id": sid, "scope_offset": 0}
                )
            )["revision"]
            before = counts(tmp_path, sid)
            rejected = await client.call(
                "record_outcomes",
                discovery_batch(sid, revision, [ids[1]], "period-days"),
                error=True,
            )
            assert rejected["error"] == "evidence_surface_mismatch"
            assert counts(tmp_path, sid) == before

    asyncio.run(exercise())
