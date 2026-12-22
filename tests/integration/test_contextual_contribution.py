"""Contextual contribution: one well-grounded suggestion when asked, silence when not.

Synthetic fixtures (``evaluation/phase-contribution/probe.py``), temporary stores and the
in-process MCP SDK client. The tests show what the contract offers and accepts; they do
not show that a real agent asks for suggestions or that a suggestion finds defects.
"""

from __future__ import annotations

import asyncio
import copy
import importlib.util
import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.mcp_server import ServerConfig, create_server
from bugatlas.sessions.offers import OfferStore

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "contribution_probe", ROOT / "evaluation/phase-contribution/probe.py"
)
assert _spec and _spec.loader
probe = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(probe)
FIXTURES: dict[str, dict[str, Any]] = probe.FIXTURES
obs = probe.obs


def config(data: Path, profile: str = "routine-3", **extra: Any) -> ServerConfig:
    return ServerConfig(
        root=ROOT / "knowledge",
        index=data / "k.db",
        session_store=data / "s.db",
        offer_store=data / "o.db",
        telemetry_store=data / "t.db",
        tool_profile=profile,  # type: ignore[arg-type]
        **extra,
    )


class Agent:
    def __init__(self, client: Any) -> None:
        self.client = client
        self.sizes: list[int] = []

    async def __call__(self, name: str, args: dict, *, error: bool = False) -> dict:
        result = await self.client.call_tool(name, args)
        assert bool(result.isError) == error, result.content
        text = "".join(p.text for p in result.content if p.type == "text")
        self.sizes.append(len(text.encode()))
        return json.loads(text) if error else (result.structuredContent or {})


def run(data: Path, body, profile: str = "routine-3", **extra: Any) -> Any:
    async def main():
        async with create_connected_server_and_client_session(
            create_server(config(data, profile, **extra))
        ) as client:
            return await body(Agent(client))

    return asyncio.run(main())


async def opened(agent: Agent, name: str) -> str:
    return (await agent("start_exploration", FIXTURES[name]["start"]))["session_id"]


async def save(agent: Agent, sid: str, name: str, limit: int | None = 0) -> dict:
    fixture = FIXTURES[name]
    args: dict[str, Any] = {"session_id": sid, "observations": fixture["batches"][0]}
    if fixture.get("relations"):
        args["relations"] = fixture["relations"]
    if limit is not None:
        args["limit"] = limit
    return await agent("explore_next", args)


def own(target, component, operation, ids, title="Own check", **extra) -> dict:
    return {
        "discovery": {
            **({"target": target} if target else {}),
            "component": component,
            "operation": operation,
            "title": title,
            "expected": "Behaves as stated",
            "expected_source": "Visible rule",
            "observation_ids": list(ids),
        },
        "outcome": extra.pop("outcome", "passed"),
        "summary": title,
        "variations": extra.pop("variations", ["one case"]),
        "evidence": [{"ref": "shot.png", "shows": "Result"}],
        **extra,
    }


# ------------------------------------------------------------- A: query strategy


def test_a01_a05_g09_limit_zero_is_silent_and_limit_one_rides_on_the_save(tmp_path):
    async def body(agent):
        quiet = await save(agent, await opened(agent, "E"), "E", 0)
        asked = await save(agent, await opened(agent, "A"), "A", 1)
        return quiet, asked

    quiet, asked = run(tmp_path, body)
    # A01: no offers and no questions disguised as context.
    assert quiet["candidates"] == [] and quiet["deferred"] == {}
    assert quiet["saved"]["observations"] == 3
    assert not {"unknown", "discover"} & set(quiet.get("context") or {})
    # A02/A05/G09: one call saved the facts and returned at most one suggestion.
    assert asked["saved"]["observations"] == 4 and len(asked["candidates"]) == 1


def test_a03_a04_b08_a09_empty_query_is_an_answer_not_padding(tmp_path):
    async def body(agent):
        sid = await opened(agent, "G")
        answer = await save(agent, sid, "G", 3)
        return answer, await agent("finish_exploration", {"session_id": sid})

    answer, done = run(tmp_path, body)
    assert answer["candidates"] == [] and "own in-scope tests" in answer["stop"]
    # CA09: a query that found nothing is told apart from no query at all.
    assert done["explored"]["queries"] == 1 and done["explored"]["queries_empty"] == 1
    assert "save_only" not in done["explored"]


def test_a06_a07_scope_and_detail_reads_are_not_queries(tmp_path):
    async def body(agent):
        sid = await opened(agent, "A")
        offer = (await save(agent, sid, "A", 1))["candidates"][0]
        await agent("explore_next", {"session_id": sid, "scope_offset": 0})
        detail = await agent("explore_next", {"session_id": sid, "detail": offer["id"]})
        done = await agent("finish_exploration", {"session_id": sid})
        return offer, detail, done

    offer, detail, done = run(tmp_path, body)
    assert detail["detail"]["id"] == offer["id"] and detail["candidates"] == []
    explored = done["explored"]
    # Scope pages and detail reads are read-only, so they are neither queries nor counted.
    assert explored["queries"] == 1 and explored["offered"] == 1
    assert not {"scope_reads", "detail_reads"} & set(explored)


def test_a08_c01_f05_unexecuted_offer_stays_optional(tmp_path):
    async def body(agent):
        sid = await opened(agent, "B")
        saved = await save(agent, sid, "B", 1)
        ids = saved["saved"]["ids"]
        # C01: the agent reads the suggestion and runs its own idea instead.
        await agent(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    own(
                        None,
                        "form",
                        "update",
                        [ids["edit"], ids["after"]],
                        "Edit kept phone",
                    )
                ],
            },
        )
        return saved, await agent("finish_exploration", {"session_id": sid})

    saved, done = run(tmp_path, body)
    assert len(saved["candidates"]) == 1
    assert done["gaps"]["offered_not_executed"] == 1
    assert done["explored"]["independent_discoveries"] == 1
    assert (
        "optional offer(s) not executed: suggestions, not pending work"
        in done["report"]
    )
    # Only the untested read pair is a gap; the offer is not.
    assert all("Staff/form read" in gap for gap in done["gaps"]["areas_untouched"])


# ------------------------------------------------------------- B: session facts


def test_b01_b02_b05_stated_limit_grounds_one_cited_suggestion(tmp_path):
    async def body(agent):
        sid = await opened(agent, "A")
        answer = await save(agent, sid, "A", 1)
        shown = await agent(
            "explore_next",
            {"session_id": sid, "detail": answer["candidates"][0]["id"]},
        )
        return answer, shown["detail"]

    answer, detail = run(tmp_path, body)
    (offer,) = answer["candidates"]
    assert offer["title"].startswith("Limit boundary 1–10 time slots")
    # Partial coverage: the count already seen is not asked again.
    assert "Seen: 1; untested: 0, 2, 9, 10, 11." in offer["check"]
    # The facts it starts from are in its detail, requirement first.
    assert detail["cites"][0] == answer["saved"]["ids"]["req"]
    assert "cites" not in offer
    assert offer["oracle"] == "stated_requirement"


def test_b01_requirement_without_attribute_still_counts(tmp_path):
    async def body(agent):
        sid = await opened(agent, "A2")
        return await save(agent, sid, "A2", 3)

    titles = [c["title"] for c in run(tmp_path, body)["candidates"]]
    assert any(t.startswith("Limit boundary 1–10 time") for t in titles)


def test_b04_observed_note_is_never_read_as_a_requirement(tmp_path):
    # One more fact that leaves something open, so that the list is not empty.
    fixture = copy.deepcopy(FIXTURES["A3"])
    fixture["batches"][0].append(
        obs(
            "Rule list says 3 rules, but only 2 rows are shown",
            "Booking rules",
            "data_table",
            "read",
        )
    )
    FIXTURES["A3_open"] = fixture

    async def body(agent):
        sid = await opened(agent, "A3_open")
        return await save(agent, sid, "A3_open", 5)

    try:
        titles = [c["title"] for c in run(tmp_path, body)["candidates"]]
    finally:
        del FIXTURES["A3_open"]
    assert titles and not any("Limit boundary" in t for t in titles)


def test_b03_own_test_citing_the_requirement_closes_the_equivalent_offer(tmp_path):
    async def body(agent):
        sid = await opened(agent, "F")
        ids = (await save(agent, sid, "F", 0))["saved"]["ids"]
        await agent(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    own(
                        None,
                        "form",
                        "create",
                        [ids["ten"], ids["eleven"], ids["req"]],
                        "Slot count boundary",
                        variations=["10 slots", "11 slots"],
                    )
                ],
            },
        )
        return await agent("explore_next", {"session_id": sid, "limit": 5})

    titles = [c["title"] for c in run(tmp_path, body)["candidates"]]
    assert not any("Limit boundary" in t for t in titles)
    # The edits themselves are not reported as a value conflict.
    assert not any(" vs " in t for t in titles)


def test_b03_values_seen_at_every_boundary_cover_the_range(tmp_path):
    fixture = copy.deepcopy(FIXTURES["A"])
    for count in (0, 2, 9, 10, 11):
        fixture["batches"][0].append(
            obs(
                f"Count {count} tried on rule R1",
                "Booking rules",
                "form",
                "update",
                entity="rule R1",
                attribute="time slots",
                value=count,
            )
        )
    FIXTURES["A_covered"] = fixture

    async def body(agent):
        sid = await opened(agent, "A_covered")
        return await save(agent, sid, "A_covered", 5)

    try:
        titles = [c["title"] for c in run(tmp_path, body)["candidates"]]
    finally:
        del FIXTURES["A_covered"]
    assert not any("Limit boundary" in t for t in titles)


def test_b_edit_between_readings_is_not_a_conflict_but_stale_display_is(tmp_path):
    start = FIXTURES["B"]["start"]
    first = [
        obs(
            "Title Analyst",
            "Staff",
            "form",
            "read",
            entity="P7",
            attribute="title",
            value="Analyst",
        ),
    ]
    edit = [
        obs(
            "Saved title Lead",
            "Staff",
            "form",
            "update",
            entity="P7",
            attribute="title",
            value="Lead",
        ),
    ]
    stale = [
        obs(
            "Reload shows Analyst",
            "Staff",
            "form",
            "read",
            entity="P7",
            attribute="title",
            value="Analyst",
            label="reload",
        ),
        obs(
            "Header shows Analyst",
            "Staff",
            "form",
            "read",
            entity="P7",
            attribute="title",
            value="Analyst",
            label="header",
        ),
    ]

    async def body(agent):
        sid = (await agent("start_exploration", start))["session_id"]
        for batch in (first, edit):
            await agent(
                "explore_next", {"session_id": sid, "observations": batch, "limit": 0}
            )
        before = await agent("explore_next", {"session_id": sid, "limit": 5})
        after = await agent(
            "explore_next", {"session_id": sid, "observations": stale, "limit": 5}
        )
        return before, after

    before, after = run(tmp_path, body)
    assert not any(" vs " in c["title"] for c in before["candidates"])
    assert any(
        "Lead" in c["title"] and "Analyst" in c["title"] for c in after["candidates"]
    )


def test_b_edit_of_another_field_does_not_explain_a_divergence(tmp_path):
    start = FIXTURES["B"]["start"]
    readings = [
        obs(
            "Title Analyst",
            "Staff",
            "form",
            "read",
            entity="P7",
            attribute="title",
            value="Analyst",
            label="one",
        ),
        obs(
            "Title Lead",
            "Staff",
            "form",
            "read",
            entity="P7",
            attribute="title",
            value="Lead",
            label="two",
        ),
    ]
    phone = [
        obs(
            "Saved phone 4411",
            "Staff",
            "form",
            "update",
            entity="P7",
            attribute="phone",
            value="4411",
            label="phone",
        ),
    ]

    async def body(agent):
        sid = (await agent("start_exploration", start))["session_id"]
        await agent(
            "explore_next", {"session_id": sid, "observations": readings, "limit": 0}
        )
        return await agent(
            "explore_next", {"session_id": sid, "observations": phone, "limit": 5}
        )

    titles = [c["title"] for c in run(tmp_path, body)["candidates"]]
    assert any("Lead" in t and "Analyst" in t for t in titles)


def test_b06_d05_other_entity_stays_refused_with_names(tmp_path):
    async def body(agent):
        sid = await opened(agent, "D")
        ids = (await save(agent, sid, "D"))["saved"]["ids"]
        extra = await agent(
            "explore_next",
            {
                "session_id": sid,
                "limit": 0,
                "observations": [
                    obs(
                        "Row Alpha listed",
                        "Labels",
                        "data_table",
                        "read",
                        entity="label Alpha",
                        key="alpha",
                    )
                ],
            },
        )
        return await agent(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    own(
                        None,
                        "form",
                        "create",
                        [ids["made"], extra["saved"]["ids"]["alpha"]],
                    )
                ],
            },
            error=True,
        )

    error = run(tmp_path, body)
    assert (
        error["error"] == "invalid_discovery_evidence"
        and error["state_changed"] is False
    )
    assert "'label Alpha'" in error["detail"] and "'label Temp-QA'" in error["detail"]


# ------------------------------------------------------------- C: autonomy


def test_c02_c05_c07_c08_session_without_queries_is_valid(tmp_path):
    async def body(agent):
        sid = await opened(agent, "B")
        ids = (await save(agent, sid, "B", 0))["saved"]["ids"]
        await agent(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    own(None, "form", "update", [ids["edit"]], "Edit saved"),
                    own(None, "form", "read", [ids["after"]], "Reload shows edit"),
                ],
            },
        )
        return await agent("finish_exploration", {"session_id": sid})

    done = run(tmp_path, body)
    assert done["status"] == "completed"
    assert done["explored"]["save_only"] == 1 and "queries" not in done["explored"]
    assert done["gaps"]["offered_not_executed"] == 0


def test_c03_c06_later_query_and_accepted_offer(tmp_path):
    async def body(agent):
        sid = await opened(agent, "A")
        await save(agent, sid, "A", 0)
        (offer,) = (await agent("explore_next", {"session_id": sid, "limit": 1}))[
            "candidates"
        ]
        recorded = await agent(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    {
                        "candidate": offer["id"],
                        "outcome": "passed",
                        "summary": "Both ends behave as stated",
                        "variations": ["10 time slots", "11 time slots"],
                        "evidence": [
                            {
                                "ref": "made-rule-r1-with-one-time-slot-08-00-09",
                                "shows": "Saved",
                            }
                        ],
                    }
                ],
            },
        )
        return offer, recorded, await agent("finish_exploration", {"session_id": sid})

    offer, recorded, done = run(tmp_path, body)
    assert recorded["recorded"][0]["candidate"] == offer["id"]
    assert done["explored"]["offers_investigated"] == 1
    assert done["explored"]["queries"] == 1 and done["explored"]["save_only"] == 1


def test_c04_adapted_suggestion_is_recorded_as_own_work(tmp_path):
    async def body(agent):
        sid = await opened(agent, "A")
        ids = (await save(agent, sid, "A", 1))["saved"]["ids"]
        # Adapted: the boundary idea, run on create instead of update.
        await agent(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    own(
                        None,
                        "form",
                        "create",
                        [ids["made"], ids["req"]],
                        "New rule at 10 slots",
                    )
                ],
            },
        )
        return await agent("finish_exploration", {"session_id": sid})

    done = run(tmp_path, body)
    assert done["explored"]["independent_discoveries"] == 1
    assert done["explored"]["offers_investigated"] == 0


def test_c09_ranking_never_widens_scope(tmp_path):
    async def body(agent):
        sid = await opened(agent, "E")
        ids = (await save(agent, sid, "E", 3))["saved"]["ids"]
        return await agent(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [own("Audit log", "data_table", "delete", [ids["audit"]])],
            },
            error=True,
        )

    error = run(tmp_path, body)
    assert error["state_changed"] is False and error["class"] == "authorization"


# ------------------------------------------------------------- D: evidence and absence


def test_d01_d04_d08_verified_absence_supports_a_deletion(tmp_path):
    async def body(agent):
        sid = await opened(agent, "D")
        ids = (await save(agent, sid, "D"))["saved"]["ids"]
        done = await agent(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    own(
                        None,
                        "form",
                        "delete",
                        [ids["gone"], ids["gridabsent"], ids["selabsent"]],
                        "Deleted label leaves every view",
                    ),
                    own(
                        None,
                        "data_table",
                        "read",
                        [ids["gridabsent"]],
                        "Grid no longer lists it",
                    ),
                ],
            },
        )
        return ids, done

    ids, done = run(tmp_path, body)
    assert {"gridabsent", "selabsent"} <= set(ids)
    assert [r["outcome"] for r in done["recorded"]] == ["passed", "passed"]


def test_d02_absence_without_entity_is_a_capability_not_evidence(tmp_path):
    async def body(agent):
        sid = await opened(agent, "D")
        saved = await agent(
            "explore_next",
            {
                "session_id": sid,
                "limit": 0,
                "observations": [
                    obs(
                        "No export button",
                        "Labels",
                        "data_table",
                        "read",
                        absent=True,
                        key="noexport",
                    )
                ],
            },
        )
        return await agent(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    own(None, "data_table", "read", [saved["saved"]["ids"]["noexport"]])
                ],
            },
            error=True,
        )

    error = run(tmp_path, body)
    assert "missing capability" in error["detail"]


def test_d03_d09_primary_must_be_the_executed_operation(tmp_path):
    async def body(agent):
        sid = await opened(agent, "D")
        ids = (await save(agent, sid, "D"))["saved"]["ids"]
        wrong = await agent(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [own(None, "form", "create", [ids["listed"], ids["made"]])],
            },
            error=True,
        )
        note = await agent(
            "explore_next",
            {"session_id": sid, "limit": 0, "observations": ["Labels page looks fine"]},
        )
        return ids, wrong, note

    ids, wrong, note = run(tmp_path, body)
    assert (
        "citation 0 is data_table read but the result is form create" in wrong["detail"]
    )
    assert wrong["valid_references"] == [ids["made"]]
    # D09: an unknown-provenance note gets no citable ID.
    assert note["saved"]["ids"] == {}


def test_d06_d07_e07_unknown_reference_and_atomic_batch(tmp_path):
    async def body(agent):
        sid = await opened(agent, "D")
        missing = await agent(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [own("Labels", "data_table", "read", ["OBS-" + "a" * 24])],
            },
            error=True,
        )
        batch = await agent(
            "explore_next",
            {
                "session_id": sid,
                "limit": 0,
                "observations": [
                    obs("ok", "Labels", "data_table", "read", entity="x"),
                    obs("chart", "Labels", "chart", "read"),
                    obs("wizard", "Labels", "wizard", "read"),
                ],
            },
            error=True,
        )
        done = await agent("finish_exploration", {"session_id": sid})
        return missing, batch, done

    missing, batch, done = run(tmp_path, body)
    assert missing["error"] == "observation_not_found"
    assert batch["state_changed"] is False
    assert "Observation(s) 1, 2 of this batch" in batch["detail"]
    assert "form: create, delete" in batch["valid_references"]
    assert done["explored"]["observations"] == 0


# ------------------------------------------------------------- E: rejections


def test_e01_e03_e04_e05_e06_e08_rejections_are_named_and_reconciled(tmp_path):
    async def body(agent):
        sid = await opened(agent, "D")
        ids = (await save(agent, sid, "D"))["saved"]["ids"]
        revision = (await agent("explore_next", {"session_id": sid, "limit": 0}))[
            "revision"
        ]
        bad_create = own(
            None, "form", "create", [ids["listed"], ids["made"]], "Create shows in grid"
        )
        bad_other = own(
            None, "data_table", "read", [ids["listed"], "OBS-" + "b" * 24], "Grid row"
        )
        refused = await agent(
            "record_outcomes", {"session_id": sid, "outcomes": [bad_create]}, error=True
        )
        await agent(
            "record_outcomes", {"session_id": sid, "outcomes": [bad_other]}, error=True
        )
        after_refusal = (await agent("explore_next", {"session_id": sid, "limit": 0}))[
            "revision"
        ]
        fixed = copy.deepcopy(bad_create)
        fixed["discovery"]["observation_ids"] = [ids["made"], ids["listed"]]
        first = await agent(
            "record_outcomes",
            {"session_id": sid, "request_id": "fix-1", "outcomes": [fixed]},
        )
        again = await agent(
            "record_outcomes",
            {"session_id": sid, "request_id": "fix-1", "outcomes": [fixed]},
        )
        done = await agent("finish_exploration", {"session_id": sid})
        return revision, refused, after_refusal, first, again, done

    revision, refused, after_refusal, first, again, done = run(tmp_path, body)
    assert refused["state_changed"] is False and after_refusal == revision  # E01
    assert again["replayed"] is True  # E04
    assert (
        first["recorded"][0]["investigation"] == again["recorded"][0]["investigation"]
    )
    assert sum(done["investigations"].values()) == 1  # E08
    # E05/E06: the corrected one is reconciled; the unrelated one stays named.
    assert done["gaps"]["unresolved_results"] == ["Grid row (observation_not_found)"]
    assert done["explored"]["unresolved_results"] == 1
    assert done["explored"]["rejected_calls"] == 2  # F09: history kept


def test_e02_target_is_taken_from_the_first_citation(tmp_path):
    async def body(agent):
        sid = await opened(agent, "D")
        ids = (await save(agent, sid, "D"))["saved"]["ids"]
        return await agent(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [own(None, "selector", "read", [ids["offered"]])],
            },
        )

    assert run(tmp_path, body)["recorded"][0]["outcome"] == "passed"


# ------------------------------------------------------------- F: scope and closing

WIDE = [
    {
        "target": "Rules",
        "component": "form",
        "operations": ["create", "read", "update", "delete"],
    },
    {"target": "Rules", "component": "data_table", "operations": ["read"]},
    {"target": "Objects", "component": "selector", "operations": ["read"]},
    {"target": "Objects", "component": "form", "operations": ["read", "update"]},
    {"target": "Preview", "component": "preview", "operations": ["read"]},
    {"target": "Audit", "component": "data_table", "operations": ["read", "filter"]},
]


def test_f01_f02_f03_small_plan_lists_every_target_without_paging(tmp_path):
    async def body(agent):
        small = await agent(
            "start_exploration",
            {
                "objective": "Explore a fictional gateway console",
                "environment": "Lab",
                "plan": WIDE,
                "exclude": {"operations": ["system_update", "reboot"]},
            },
        )
        big = await agent(
            "start_exploration",
            {
                "objective": "Explore a larger fictional console",
                "environment": "Lab",
                "plan": [
                    {
                        "target": f"Area {n}",
                        "component": "form",
                        "operations": ["read", "update"],
                    }
                    for n in range(8)
                ],
                "exclude": {"operations": ["system_update"]},
            },
        )
        page = await agent(
            "explore_next", {"session_id": big["session_id"], "scope_offset": 0}
        )
        return small, big, page

    small, big, page = run(tmp_path, body)
    assert small["authorization"]["partial"] is False and len(small["targets"]) == 4
    vetoes = [n for n in small["notes"] if "system_update" in n]
    assert len(vetoes) == 1 and "Rules/form 'update'" in vetoes[0]
    if big["authorization"]["partial"]:
        # Partial stays explicit, grants nothing and lists as many targets as fit.
        assert big["authorization"].get("allowed") is None
        assert big["authorization"]["counts"]["listed"] == len(big["targets"]) > 1
    assert page["scope_view"]


def test_f04_f07_f08_final_counters_and_readable_gaps(tmp_path):
    start = {**FIXTURES["D"]["start"], "effort": {"investigations": 5}}

    async def body(agent):
        sid = (await agent("start_exploration", start))["session_id"]
        ids = (await save(agent, sid, "D"))["saved"]["ids"]
        mid = await agent("explore_next", {"session_id": sid, "limit": 0})
        await agent(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    own(None, "form", "delete", [ids["gone"], ids["gridabsent"]])
                ],
            },
        )
        return mid, await agent("finish_exploration", {"session_id": sid})

    mid, done = run(tmp_path, body)
    assert mid["budget"]["investigations"] == "0/5"
    # The final count is the report's own, not the last progress reading.
    assert done["executed"] == 1 and "budget" not in done
    gaps = done["gaps"]["areas_untouched"]
    assert any(
        g.startswith("OPP-")
        and "Labels/form create" in g
        and "observation(s), no recorded test" in g
        for g in gaps
    )
    assert any("Assets/selector read" in g for g in gaps)


# ------------------------------------------------------------- G: compatibility


@pytest.mark.parametrize("profile", ["legacy", "routine", "full", "routine-3"])
def test_g01_g04_every_profile_still_serves(tmp_path, profile):
    async def body(agent):
        return {t.name for t in (await agent.client.list_tools()).tools}

    names = run(tmp_path, body, profile)
    assert "start_exploration" in names
    assert ("survey_areas" in names) is False  # G10: survey stays opt-in


def test_g07_older_offer_stores_still_read(tmp_path):
    path = tmp_path / "o.db"
    store = OfferStore(path, routine3=True)
    assert store.use("SES-x") == {} and store.pending("SES-x") == ()
    with sqlite3.connect(path) as db:
        db.execute(
            "CREATE TABLE unresolved_results (session_id TEXT, item TEXT, PRIMARY KEY(session_id, item))"
        )
        db.execute("INSERT INTO unresolved_results VALUES ('SES-x', 'abcdef1234')")
    reopened = OfferStore(path, routine3=True)
    assert reopened.pending("SES-x") == ("result abcdef12",)
    assert reopened.pending_count("SES-x") == 1


@pytest.mark.parametrize("name", ["D", "E"])
def test_same_facts_give_the_same_shortlist_in_every_session(tmp_path, name):
    # Candidate IDs hash session-specific observation IDs; ties in ranking must
    # not depend on them, or identical facts would yield different suggestions.
    async def body(agent):
        shown = []
        for n in range(6):
            start = {**FIXTURES[name]["start"]}
            start["objective"] = f"{start['objective']} (run {n})"
            sid = (await agent("start_exploration", start))["session_id"]
            answer = await save(agent, sid, name, 5)
            shown.append([c["title"] for c in answer["candidates"]])
        return shown

    shown = run(tmp_path, body)
    assert shown[0] and all(item == shown[0] for item in shown)
