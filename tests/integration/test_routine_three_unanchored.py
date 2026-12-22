"""I2: a candidate with no authorized surface is readable, never executable."""

import asyncio
import sqlite3
import sys
from contextlib import AsyncExitStack
from pathlib import Path

from tests.integration.test_routine_stdio import connect

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evaluation" / "phase-r5"))
import budgets as lab

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evaluation" / "phase-s3"))
from fixtures_s3 import pair, wide


def _revision(data, sid: str) -> tuple[int, int]:
    with sqlite3.connect(data / "sessions.sqlite3") as db:
        return (
            db.execute("SELECT revision FROM sessions WHERE id=?", (sid,)).fetchone()[
                0
            ],
            db.execute(
                "SELECT COUNT(*) FROM investigations WHERE session_id=?", (sid,)
            ).fetchone()[0],
        )


def test_unanchored_candidate_is_listed_by_id_and_readable_but_not_executable(
    tmp_path,
):
    async def exercise():
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path, "routine-3")
            created = await client.call("start_exploration", pair(lab.THREE_TARGETS)[1])
            sid = created["session_id"]
            listed = await client.call(
                "explore_next",
                {
                    "session_id": sid,
                    "revision": created["revision"],
                    "observations": lab.many_observations(),
                    "relations": [
                        {
                            "kind": "shared_data",
                            "between": ["inv_filter", "ord_filter"],
                            "source": "observed",
                        }
                    ],
                    "limit": 5,
                },
            )
            assert listed["deferred"]["unanchored"] >= 1
            assert listed["deferred"]["unanchored"] >= 1
            # The shortlist is unchanged: blocked work never enters it.
            assert all(item["area"] != "unanchored" for item in listed["candidates"])
            before = _revision(tmp_path, sid)
            first = (
                await client.call(
                    "explore_next", {"session_id": sid, "detail": "blocked"}
                )
            )["detail"]
            hidden = [first["id"]]
            second = await client.call(
                "explore_next",
                {"session_id": sid, "detail": "blocked", "exclude": hidden},
            )
            assert second["detail"]["id"] != first["id"]  # exclude skips the read one

            before = _revision(tmp_path, sid)
            detail = (
                await client.call(
                    "explore_next", {"session_id": sid, "detail": hidden[0]}
                )
            )["detail"]
            assert detail["id"] == hidden[0]
            assert detail["area"] == "unanchored"
            assert detail["title"] and detail["procedure"]
            assert detail["blocked"]["rationale"]
            assert detail["oracle"] and detail["oracle_basis"]
            # The specific reason names the observation and what it lacks.
            assert "several surfaces" in detail["blocked"]["reason"]
            # Read-only: nothing changed and nothing became executable.
            assert _revision(tmp_path, sid) == before
            refused = await client.call(
                "record_outcomes",
                {
                    "session_id": sid,
                    "outcomes": [
                        {
                            "candidate": hidden[0],
                            "outcome": "passed",
                            "summary": "Not run",
                        }
                    ],
                },
                error=True,
            )
            assert refused["error"] == "candidate_unknown"
            assert _revision(tmp_path, sid) == before
            # An unknown ID stays unknown.
            await client.call(
                "explore_next",
                {"session_id": sid, "detail": "HYP-" + "0" * 24},
                error=True,
            )

    asyncio.run(exercise())


def _crowded() -> tuple[dict, list[dict], list[dict]]:
    """Fictional wide lab: seven targets observed on four operations each."""
    start = pair(wide())[1]
    labels = [row["target"] for row in start["plan"]]
    labels = list(dict.fromkeys(labels))[:7]
    observations = [
        {
            "text": f"{label[:8]} {operation} export shows an old status but the "
            "dashboard counts 9",
            "target": label,
            "component": "data_table",
            "operation": operation,
            "key": f"t{index}_{operation}",
        }
        for index, label in enumerate(labels)
        for operation in ("filter", "sort", "read", "search")
    ]
    relations = [
        {
            "kind": "shared_data",
            "between": [f"t{index}_filter", f"t{index}_sort"],
            "source": "observed",
        }
        for index in range(len(labels))
    ]
    return start, observations, relations


def test_blocked_reads_do_not_depend_on_shortlist_slots(tmp_path):
    async def exercise():
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path, "routine-3")
            start, observations, relations = _crowded()
            created = await client.call("start_exploration", start)
            sid = created["session_id"]
            listed = await client.call(
                "explore_next",
                {
                    "session_id": sid,
                    "revision": created["revision"],
                    "observations": observations,
                    "relations": relations,
                    "limit": 5,
                },
            )
            # At least 20 executable candidates compete for the capped shortlist.
            assert listed["deferred"]["more"] >= 15
            before = _revision(tmp_path, sid)
            first = (
                await client.call(
                    "explore_next", {"session_id": sid, "detail": "blocked"}
                )
            )["detail"]
            assert first["area"] == "unanchored" and first["blocked"]["reason"]
            by_id = (
                await client.call(
                    "explore_next", {"session_id": sid, "detail": first["id"]}
                )
            )["detail"]
            assert by_id == first
            # Enumeration advances with exclude until none remains; it stays read-only.
            seen = [first["id"]]
            while True:
                result = await client.session.call_tool(
                    "explore_next",
                    {"session_id": sid, "detail": "blocked", "exclude": seen[-30:]},
                )
                if result.isError:
                    assert "candidate_unknown" in result.content[0].text
                    break
                nxt = result.structuredContent["detail"]
                assert nxt["id"] not in seen and nxt["area"] == "unanchored"
                seen.append(nxt["id"])
                assert len(seen) <= 30
            assert _revision(tmp_path, sid) == before

    asyncio.run(exercise())
