"""End-to-end routine-3 journey of a multi-surface hypothesis (I1 validation).

Fictional two-target lab. The relation spans Invoices and Orders, so it has two
surfaces; it must be recommended, readable in detail, recordable, durable across
a restart, and its follow-up must stay compact while detail keeps the oracle.
"""

import asyncio
import sqlite3
from contextlib import AsyncExitStack

import pytest

from bugatlas.response_budget import surface_bytes
from tests.integration.test_routine_stdio import connect

START = {
    "objective": "Check invoices against orders in the fictional lab",
    "environment": "Lab",
    "plan": [
        {"target": "Invoices", "component": "data_table", "operations": ["filter"]},
        {"target": "Orders", "component": "data_table", "operations": ["filter"]},
    ],
    "request_id": "relational-open",
}
LIMIT = 700
LABEL = "Same as parent; see detail."


def _observation(target: str, key: str) -> dict:
    return {
        "text": f"{target} status filter",
        "target": target,
        "component": "data_table",
        "operation": "filter",
        "key": key,
        "evidence": [f"{key}.png"],
    }


def _related(procedure) -> list[str]:
    """Surfaces named by the procedure's coverage step (``target/component/operation``)."""
    step = next(item for item in procedure if item.startswith("Cover every related"))
    return step.split(": ", 1)[1].rstrip(".").split("; ")


def _stored(data, sid: str) -> tuple[int, int, int]:
    with sqlite3.connect(data / "sessions.sqlite3") as db:
        return tuple(
            db.execute(
                f"SELECT COUNT(*) FROM {table} WHERE session_id=?", (sid,)
            ).fetchone()[0]
            for table in ("observations", "relationships", "investigations")
        )  # type: ignore[return-value]


@pytest.mark.parametrize("label", ["inv", "ord"])  # primary or secondary surface
def test_multi_surface_hypothesis_journey_and_followup_compaction(tmp_path, label):
    async def exercise():
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path, "routine-3")
            created = await client.call("start_exploration", START)
            sid, digest = created["session_id"], created["authorization"]["digest"]
            listed = await client.call(
                "explore_next",
                {
                    "session_id": sid,
                    "revision": created["revision"],
                    "observations": [
                        _observation("Invoices", "inv"),
                        _observation("Orders", "ord"),
                    ],
                    "relations": [
                        {
                            "kind": "shared_data",
                            "between": ["inv", "ord"],
                            "source": "observed",
                        }
                    ],
                    "limit": 5,
                },
            )
            relational = [
                item
                for item in listed["candidates"]
                if "Invoices" in item["title"] and "Orders" in item["title"]
            ]
            # Recommended, not left aside as unanchored.
            assert len(relational) == 1 and relational[0]["ready"]
            assert relational[0]["area"].endswith(":data_table/filter")
            candidate = relational[0]["id"]

            detail = (
                await client.call(
                    "explore_next", {"session_id": sid, "detail": candidate}
                )
            )["detail"]
            # One investigation keeps every related surface visible.
            related = _related(detail["procedure"])
            assert len(related) == 2 and len({r.split("/")[0] for r in related}) == 2
            full_oracle = detail["oracle"]
            assert len(full_oracle) > len(LABEL)

            recorded = await client.call(
                "record_outcomes",
                {
                    "session_id": sid,
                    "revision": listed["revision"],
                    "outcomes": [
                        {
                            "candidate": candidate,
                            "outcome": "suspected_defect",
                            "summary": "Orders total differs from invoices",
                            "confidence": "medium",
                            "evidence": [
                                {"ref": f"{label}.png", "shows": "Cited rows"}
                            ],
                            "finding": {
                                "title": "Totals diverge across targets",
                                "steps": ["Filter both lists by Draft"],
                                "confidence_rationale": "One occurrence",
                            },
                        }
                    ],
                },
            )
            item = recorded["recorded"][0]
            follow = item["follow_up"]
            assert item["evidence"] == "associated" and item["finding"]
            # Compact label; identity, basis and readiness stay.
            assert follow["check"] == LABEL
            assert follow["follows"] == candidate
            assert follow["oracle"] == "observed_relationship" and follow["ready"]
            assert surface_bytes(recorded) <= LIMIT
            # The full oracle is recoverable on demand.
            again = (
                await client.call(
                    "explore_next", {"session_id": sid, "detail": follow["id"]}
                )
            )["detail"]
            assert again["oracle"] == full_oracle
            # The follow-up keeps the hypothesis (and so its anchoring); its
            # reproduction procedure is the generic focused one by design.
            assert again["title"].startswith("Reproduce and validate")
            revision = recorded["revision"]

        assert _stored(tmp_path, sid) == (2, 1, 1)
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path, "routine-3")
            resumed = await client.call(
                "start_exploration", {"session_id": sid, "authorization_digest": digest}
            )
            assert resumed["revision"] == revision
            # The persisted follow-up is still offered, with both surfaces.
            restored = (
                await client.call(
                    "explore_next", {"session_id": sid, "detail": follow["id"]}
                )
            )["detail"]
            assert restored["oracle"] == full_oracle
            closed = await client.call(
                "record_outcomes",
                {
                    "session_id": sid,
                    "revision": revision,
                    "outcomes": [
                        {
                            "candidate": follow["id"],
                            "outcome": "passed",
                            "summary": "Not reproduced",
                        }
                    ],
                },
            )
            assert closed["recorded"][0]["outcome"] == "passed"
            done = await client.call("finish_exploration", {"session_id": sid})
            assert done["status"].startswith("completed")
        assert _stored(tmp_path, sid) == (2, 1, 2)

    asyncio.run(exercise())
