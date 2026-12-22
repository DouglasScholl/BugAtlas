"""Agent autonomy: offers are optional and the agent's own tests are first-class.

Fictional data, temporary stores, the in-process MCP SDK client (STDIO flows live in
``test_autonomy_flows_stdio.py``). These tests check what the contract *allows*; they
do not and cannot show that a real agent becomes more creative.
"""

from __future__ import annotations

import asyncio
import json
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from markdown_it import MarkdownIt
from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.mcp_server import PLANNING_INSTRUCTIONS, ServerConfig, create_server

ROOT = Path(__file__).resolve().parents[2]
SID = "SES-" + "0" * 32
OWN_TESTS = ROOT / "skills/bugatlas-routine/references/own-tests.md"
EXCLUDE = {"operations": ["delete", "system_update"]}
PLAN = [
    {"target": "Projects", "component": "form", "operations": ["update"]},
    {"target": "Projects", "component": "data_table", "operations": ["read"]},
]
START = {
    "objective": "Check tag editing in a fictional tracker",
    "environment": "Lab",
    "plan": PLAN,
    "exclude": EXCLUDE,
}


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
    def __init__(self, client: Any, tools: dict[str, Any]) -> None:
        self.client = client
        self.tools = tools
        self.calls: list[str] = []
        self.sizes: dict[str, int] = {}

    async def __call__(self, name: str, args: dict[str, Any], *, error=False) -> Any:
        Draft202012Validator(self.tools[name].inputSchema).validate(args)
        self.calls.append(name)
        result = await self.client.call_tool(name, args)
        assert bool(result.isError) == error, result.content
        text = "".join(p.text for p in result.content if p.type == "text")
        self.sizes[name] = max(self.sizes.get(name, 0), len(text.encode()))
        return json.loads(text) if error else result.structuredContent


def run(data: Path, body, profile: str = "routine-3", **extra: Any) -> Any:
    async def main():
        async with create_connected_server_and_client_session(
            create_server(config(data, profile, **extra))
        ) as client:
            tools = {t.name: t for t in (await client.list_tools()).tools}
            return await body(Agent(client, tools))

    return asyncio.run(main())


def step(text, component, operation, *, key=None, entity="tag-1", label=None):
    item = {
        "text": text,
        "target": "Projects",
        "component": component,
        "operation": operation,
        "entity": entity,
        "evidence": [label or f"{key or operation}.png"],
    }
    if key:
        item["key"] = key
    return item


def own(
    ids,
    title="Rename persists in list",
    outcome="passed",
    *,
    on=("form", "update"),
    variations=("one rename",),
    **extra,
):
    return {
        "discovery": {
            "component": on[0],
            "operation": on[1],
            "title": title,
            "expected": "The list shows the saved name",
            "expected_source": "Same record in editor and list",
            "observation_ids": list(ids),
        },
        "outcome": outcome,
        "summary": title,
        "variations": list(variations),
        "evidence": [{"ref": "list.png", "shows": "List after reload"}],
        **extra,
    }


async def opened(agent: Agent, **start: Any) -> str:
    return (await agent("start_exploration", {**START, **start}))["session_id"]


async def steps(agent: Agent, sid: str, limit: int = 0, suffix: str = ""):
    saved = await agent(
        "explore_next",
        {
            "session_id": sid,
            "limit": limit,
            "observations": [
                step(
                    f"Renamed tag Alpha to Beta{suffix}",
                    "form",
                    "update",
                    key="edit",
                    label=f"edit{suffix}.png",
                ),
                step(
                    f"Reloaded list shows Beta{suffix}",
                    "data_table",
                    "read",
                    key="list",
                    label=f"list{suffix}.png",
                ),
            ],
        },
    )
    return saved, [saved["saved"]["ids"]["edit"], saved["saved"]["ids"]["list"]]


async def both_pairs(agent: Agent, sid: str, ids: list[str], **extra: Any) -> Any:
    """Own tests on every authorized pair, so only real gaps can remain."""
    return await agent(
        "record_outcomes",
        {
            "session_id": sid,
            "outcomes": [
                own(ids, **extra),
                own(ids[1:], "List shows saved name", on=("data_table", "read")),
            ],
        },
    )


def investigations(data: Path, sid: str) -> list[dict[str, Any]]:
    with sqlite3.connect(data / "s.db") as db:
        return [
            json.loads(row[0])
            for row in db.execute(
                "SELECT document FROM investigations WHERE session_id=?", (sid,)
            )
        ]


# ------------------------------------------------------------------ A · autonomy


def test_a01_a02_a05_a06_own_hypothesis_over_every_offer(tmp_path):
    """Offers arrive; none is recorded. The agent's own work stands on its own."""

    async def body(agent):
        sid = await opened(agent)
        offered, ids = await steps(agent, sid, limit=3)
        assert offered["candidates"], "offers are produced but stay optional"
        recorded = await both_pairs(agent, sid, ids)
        assert all("candidate" not in item for item in recorded["recorded"])
        return sid, offered, await agent("finish_exploration", {"session_id": sid})

    sid, offered, done = run(tmp_path, body)
    assert done["status"] == "completed"
    assert done["executed"] == 2
    assert done["explored"]["offers_investigated"] == 0
    assert done["explored"]["independent_discoveries"] == 2
    assert done["gaps"]["offered_not_executed"] == len(offered["candidates"])
    assert all(
        i["spec"]["spontaneous_discovery"] for i in investigations(tmp_path, sid)
    )


def test_a03_a07_independent_line_needs_no_offer_between_steps(tmp_path):
    """limit 0 saves observations and offers nothing; a surprise is deepened directly."""

    async def body(agent):
        sid = await opened(agent)
        first, ids = await steps(agent, sid)
        assert (
            first["candidates"] == []
            and "deferred" not in first
            or not first["deferred"]
        )
        await agent(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    own(
                        ids,
                        "Rename keeps old name",
                        "suspected_defect",
                        confidence="low",
                    )
                ],
            },
        )
        _, more = await steps(agent, sid, suffix="2")
        confirmed = own(
            more,
            "Rename keeps old name twice",
            "confirmed_defect",
            confidence="high",
            variations=("second rename", "reload twice"),
            finding={
                "title": "List keeps the first name",
                "steps": ["Rename twice", "Reload the list"],
                "reproducibility": "2 of 2",
                "confidence_rationale": "Same result twice",
            },
        )
        recorded = await agent(
            "record_outcomes", {"session_id": sid, "outcomes": [confirmed]}
        )
        assert recorded["recorded"][0]["finding"]
        return await agent("finish_exploration", {"session_id": sid}), agent.calls

    done, calls = run(tmp_path, body)
    assert done["explored"]["offered"] == 0  # nothing was ever offered
    assert done["explored"]["independent_discoveries"] == 2
    assert len(done["findings"]) == 1
    assert calls.count("explore_next") == 2  # only to save the executed steps


def test_a04_follow_up_after_unexpected_behavior_is_recorded_as_own_variation(tmp_path):
    async def body(agent):
        sid = await opened(agent)
        _, ids = await steps(agent, sid)
        await agent(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    own(
                        ids,
                        "Rename variants",
                        variations=("ASCII name", "name with accent"),
                    )
                ],
            },
        )
        return sid

    sid = run(tmp_path, body)
    (item,) = investigations(tmp_path, sid)
    assert item["executed_variations"] == ["ASCII name", "name with accent"]


# ------------------------------------------------------------------ B · survey

AREAS = {
    "objective": "Choose where to look first",
    "areas": [
        {
            "id": "reports",
            "name": "Reports",
            "allowed": ["read", "export"],
            "facts": [
                "Reports total values from several lists",
                "A summary and a detail view show the same totals",
            ],
        },
        {
            "id": "tags",
            "name": "Projects",
            "allowed": ["read", "update"],
            "facts": ["Tags can be renamed"],
        },
    ],
}


def test_b01_b02_b04_lower_ranked_area_is_chosen_and_works(tmp_path):
    async def body(agent):
        ranking = await agent("survey_areas", AREAS)
        order = [o["area"] for o in ranking["options"]] + [
            d["area"] for d in ranking["deferred"]
        ]
        assert order[0] == "reports" and "tags" in order  # tags ranks lower here
        assert (
            "Advisory" in ranking["grants"]
            and "no permission was granted" in ranking["grants"]
        )
        sid = await opened(agent)
        _, ids = await steps(agent, sid)
        await both_pairs(agent, sid, ids)
        return await agent("finish_exploration", {"session_id": sid})

    done = run(tmp_path, body, area_survey=True)
    assert done["status"] == "completed"


def test_b03_ranking_grants_nothing(tmp_path):
    async def body(agent):
        ranking = await agent("survey_areas", AREAS)
        assert ranking["options"][0]["area"] == "reports"
        sid = await opened(agent)  # the plan, not the rank, authorizes
        _, ids = await steps(agent, sid)
        export = own(ids, "Export totals")
        export["discovery"]["operation"] = "export"
        return await agent(
            "record_outcomes", {"session_id": sid, "outcomes": [export]}, error=True
        )

    refused = run(tmp_path, body, area_survey=True)
    assert refused["class"] == "authorization" and refused["state_changed"] is False


def test_b05_operator_focus_is_kept(tmp_path):
    async def body(agent):
        return await agent("survey_areas", {**AREAS, "focus": "tags"})

    ranking = run(tmp_path, body, area_survey=True)
    assert {o["area"] for o in ranking["options"]} == {"tags"}


def test_b06_f08_survey_stays_opt_in(tmp_path):
    async def body(agent):
        info = await agent("get_catalog_info", {})
        sid = await opened(agent)
        _, ids = await steps(agent, sid)
        await both_pairs(agent, sid, ids)
        return (
            set(agent.tools),
            info,
            await agent("finish_exploration", {"session_id": sid}),
        )

    tools, info, done = run(tmp_path, body)
    assert "survey_areas" not in tools and "capabilities" not in info
    assert done["status"] == "completed"
    defaults = ServerConfig()
    assert defaults.tool_profile == "legacy" and defaults.area_survey is False
    assert defaults.coverage_memory is None


# ------------------------------------------------------------------ C · own records


def test_c01_c02_c03_c04_own_outcomes_of_every_kind(tmp_path):
    async def body(agent):
        sid = await opened(agent)
        _, ids = await steps(agent, sid)
        batch = [
            own(ids, "Passed own check"),
            own(ids, "Odd but unexplained", "inconclusive", variations=("reload",)),
            own(ids, "Looks stale", "suspected_defect", confidence="low"),
            own(
                ids,
                "Stale name confirmed",
                "confirmed_defect",
                confidence="high",
                finding={
                    "title": "Stale name",
                    "steps": ["Rename", "Reload"],
                    "reproducibility": "3 of 3",
                    "confidence_rationale": "Repeated",
                },
            ),
        ]
        recorded = await agent(
            "record_outcomes", {"session_id": sid, "outcomes": batch}
        )
        return recorded, await agent("finish_exploration", {"session_id": sid})

    recorded, done = run(tmp_path, body)
    assert [r["outcome"] for r in recorded["recorded"]] == [
        "passed",
        "inconclusive",
        "suspected_defect",
        "confirmed_defect",
    ]
    assert all(r["evidence"] == "associated" for r in recorded["recorded"])
    assert (
        done["explored"]["independent_discoveries"] == 4 and len(done["findings"]) == 1
    )


def test_c05_c06_c07_references_are_checked_and_errors_say_what_to_fix(tmp_path):
    async def body(agent):
        sid = await opened(agent)
        _, ids = await steps(agent, sid)
        ghost = await agent(
            "record_outcomes",
            {"session_id": sid, "outcomes": [own(["OBS-" + "f" * 24, ids[1]])]},
            error=True,
        )
        # A step on another entity, linked by nothing: not evidence for this discovery.
        other = await agent(
            "explore_next",
            {
                "session_id": sid,
                "limit": 0,
                "observations": [
                    step(
                        "Another tag listed",
                        "data_table",
                        "read",
                        key="other",
                        entity="tag-9",
                        label="other.png",
                    )
                ],
            },
        )
        unlinked = await agent(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [own([ids[0], other["saved"]["ids"]["other"]])],
            },
            error=True,
        )
        bad_relation = await agent(
            "explore_next",
            {
                "session_id": sid,
                "limit": 0,
                "relations": [
                    {"kind": "same", "between": ["nope", "never"], "source": "observed"}
                ],
            },
            error=True,
        )
        fixed = await agent(
            "record_outcomes", {"session_id": sid, "outcomes": [own(ids)]}
        )
        return ghost, unlinked, bad_relation, fixed

    ghost, unlinked, bad_relation, fixed = run(tmp_path, body)
    assert ghost["error"] == "observation_not_found" and ghost["state_changed"] is False
    assert "observation_ids.0" in ghost["field"]
    assert unlinked["error"] == "invalid_discovery_evidence" and unlinked["fix"]
    assert bad_relation["error"] == "invalid_relationship_reference"
    assert fixed["recorded"][0]["outcome"] == "passed"


def test_the_stated_record_fields_are_the_ones_the_server_requires(tmp_path):
    """TASK-083: in four blind runs a missing one refused the whole batch."""

    async def body(agent):
        sid = await opened(agent)
        _, refs = await steps(agent, sid)
        good = own(refs)
        finding = {
            "title": "Name is cut in the list",
            "steps": ["Rename the tag", "Read the list"],
            "confidence_rationale": "Seen twice",
            "severity": "low",
        }

        def suspected(**extra):
            return own(
                refs, "Name is cut", "suspected_defect", finding=finding, **extra
            )

        guide = OWN_TESTS.read_text(encoding="utf-8")
        for field, item in (
            ("variations", own(refs, "No variation", variations=())),
            ("severity_rationale", suspected(confidence="medium")),
            (
                "confidence",
                suspected() | {"finding": {**finding, "severity_rationale": "Minor"}},
            ),
        ):
            assert f"needs `{field}`" in guide
            refused = await agent(
                "record_outcomes",
                {"session_id": sid, "outcomes": [good, item]},
                error=True,
            )
            assert field in json.dumps(refused), refused
        # Nothing of a refused batch was kept, and the corrected one is accepted.
        assert investigations(tmp_path, sid) == []
        finding["severity_rationale"] = "Cosmetic; the full name is in the editor"
        fixed = suspected(confidence="medium")
        await agent("record_outcomes", {"session_id": sid, "outcomes": [good, fixed]})
        return sid

    sid = run(tmp_path, body)
    assert len(investigations(tmp_path, sid)) == 2


def test_c08_unkeyed_executed_steps_return_their_ids_notes_do_not(tmp_path):
    async def body(agent):
        sid = await opened(agent)
        saved = await agent(
            "explore_next",
            {
                "session_id": sid,
                "limit": 0,
                "observations": [
                    "A plain note",
                    step("Renamed tag", "form", "update"),
                    step("List reloaded", "data_table", "read", key="list"),
                ],
            },
        )
        again = await agent(
            "explore_next",
            {
                "session_id": sid,
                "limit": 0,
                "observations": [
                    "A plain note",
                    step("Renamed tag", "form", "update"),
                    step("List reloaded", "data_table", "read", key="list"),
                ],
            },
        )
        ids = saved["saved"]["ids"]
        recorded = await agent(
            "record_outcomes",
            {"session_id": sid, "outcomes": [own([ids["1"], ids["list"]])]},
        )
        return saved, again, recorded

    saved, again, recorded = run(tmp_path, body)
    ids = saved["saved"]["ids"]
    assert list(ids) == ["list", "1"]  # keys first, then executed steps by position
    assert "0" not in ids  # a plain note cannot anchor a discovery
    assert again["saved"]["ids"] == ids and again["saved"]["unchanged"] == 3
    assert recorded["recorded"][0]["outcome"] == "passed"


# ------------------------------------------------------------------ D · closing


@pytest.mark.parametrize(
    "reason", ["Budget spent", "Low remaining value", "Operator asked to stop"]
)
def test_d01_d02_d04_d05_closing_with_unexecuted_offers_is_complete(tmp_path, reason):
    async def body(agent):
        sid = await opened(agent)
        offered, ids = await steps(agent, sid, limit=5)
        await both_pairs(agent, sid, ids)
        return offered, await agent(
            "finish_exploration", {"session_id": sid, "summary": reason}
        )

    offered, done = run(tmp_path, body)
    count = len(offered["candidates"])
    assert count and done["gaps"]["offered_not_executed"] == count
    assert done["status"] == "completed"
    assert (
        f"{count} optional offer(s) not executed: suggestions, not pending work"
        in done["report"]
    )
    assert done["executed"] == 2  # ignored offers are never counted as tests


def test_d06_real_coverage_gaps_stay_visible(tmp_path):
    async def body(agent):
        sid = await opened(agent)
        _, ids = await steps(agent, sid, limit=3)
        await agent("record_outcomes", {"session_id": sid, "outcomes": [own(ids)]})
        return await agent("finish_exploration", {"session_id": sid})

    done = run(tmp_path, body)
    assert done["status"] == "completed_with_gaps"
    assert any("unexplored" in gap for gap in done["gaps"]["areas_untouched"])


def test_d08_counts_separate_offers_own_work_and_executed(tmp_path):
    async def body(agent):
        sid = await opened(agent)
        offered, ids = await steps(agent, sid, limit=5)
        picked = offered["candidates"][0]["id"]
        await agent(
            "record_outcomes",
            {
                "session_id": sid,
                "outcomes": [
                    {
                        "candidate": picked,
                        "outcome": "passed",
                        "summary": "Offered check ran",
                        "variations": ["as offered"],
                    },
                    own(ids),
                    own(ids[1:], "List shows saved name", on=("data_table", "read")),
                ],
            },
        )
        return offered, await agent("finish_exploration", {"session_id": sid})

    offered, done = run(tmp_path, body)
    n = len(offered["candidates"])
    assert done["executed"] == 3
    assert done["explored"]["offered"] == n
    assert done["explored"]["offers_investigated"] == 1
    assert done["explored"]["independent_discoveries"] == 2
    assert done["gaps"]["offered_not_executed"] == n - 1


async def _active(data: Path) -> tuple[dict, dict]:
    """routine-2 plus a full-profile writer: work started elsewhere stays pending."""
    sys.path.insert(0, str(ROOT))
    from bugatlas.sessions.analysis import opportunity_id
    from bugatlas.sessions.models import Surface
    from tests.integration.test_routine_stdio import OBSERVATIONS, SCOPE

    async with (
        create_connected_server_and_client_session(
            create_server(config(data, "routine"))
        ) as r,
        create_connected_server_and_client_session(
            create_server(config(data, "full"))
        ) as f,
    ):
        routine = Agent(r, {t.name: t for t in (await r.list_tools()).tools})
        full = Agent(f, {t.name: t for t in (await f.list_tools()).tools})
        sid = (
            await routine(
                "start_exploration", {"objective": "Active work", "scope": SCOPE}
            )
        )["session_id"]
        offered = await routine(
            "explore_next",
            {"session_id": sid, "observations": [OBSERVATIONS[1]], "limit": 5},
        )
        table = next(
            c for c in offered["candidates"] if c["area"].startswith("data_table")
        )
        with sqlite3.connect(data / "o.db") as db:
            surface = json.loads(
                db.execute(
                    "SELECT document FROM offers WHERE candidate_id=?", (table["id"],)
                ).fetchone()[0]
            )["surface"]
        with sqlite3.connect(data / "s.db") as db:
            (revision,) = db.execute(
                "SELECT revision FROM sessions WHERE id=?", (sid,)
            ).fetchone()
        registered = await full(
            "manage_investigation",
            {
                "session_id": sid,
                "change": {
                    "action": "register",
                    "expected_revision": revision,
                    "request_id": "reg",
                    "investigation": {
                        "opportunity_id": opportunity_id(
                            Surface.model_validate(surface)
                        ),
                        "hypothesis": "Started elsewhere",
                    },
                },
            },
        )
        await full(
            "manage_investigation",
            {
                "session_id": sid,
                "change": {
                    "action": "progress",
                    "expected_revision": registered["revision"],
                    "request_id": "go",
                    "investigation_id": registered["entity_id"],
                    "status": "in_progress",
                    "rationale": "Started",
                },
            },
        )
        pending = await routine("finish_exploration", {"session_id": sid})
        closed = await routine(
            "finish_exploration", {"session_id": sid, "acknowledge_active": True}
        )
        return pending, closed


def test_d03_d07_started_work_differs_from_ignored_offers(tmp_path):
    pending, closed = asyncio.run(_active(tmp_path))
    assert pending["status"] == "active_work_pending"
    assert len(pending["gaps"]["active"]) == 1
    assert (
        pending["gaps"]["offered_not_executed"] >= 1
    )  # counted apart from the active item
    assert closed["status"] == "completed_with_gaps" and closed["gaps"]["active"]


# ------------------------------------------------------------------ E · authorization


@pytest.mark.parametrize("operation", ["delete", "remove", "system_update", "export"])
def test_e01_e02_own_hypothesis_cannot_leave_or_bypass_the_limits(tmp_path, operation):
    async def body(agent):
        sid = await opened(agent)
        _, ids = await steps(agent, sid)
        bad = own(ids, f"Own idea: {operation}")
        bad["discovery"]["operation"] = operation
        refused = await agent(
            "record_outcomes", {"session_id": sid, "outcomes": [bad]}, error=True
        )
        return refused, await agent("finish_exploration", {"session_id": sid})

    refused, done = run(tmp_path, body)
    assert refused["class"] == "authorization" and refused["state_changed"] is False
    assert done["executed"] == 0


def test_e03_offers_stay_inside_the_plan(tmp_path):
    async def body(agent):
        sid = await opened(agent)
        await steps(agent, sid, limit=5)
        return sid

    sid = run(tmp_path, body)
    with sqlite3.connect(tmp_path / "o.db") as db:
        surfaces = [
            json.loads(row[0])["surface"]
            for row in db.execute(
                "SELECT document FROM offers WHERE session_id=?", (sid,)
            )
        ]
    assert surfaces
    assert {(s["component"], s["operation"]) for s in surfaces} <= {
        ("form", "update"),
        ("data_table", "read"),
    }


def test_e04_e05_f07_resume_and_resurvey_keep_the_original_limits(tmp_path):
    async def first(agent):
        sid = await opened(agent)
        await steps(agent, sid)
        await agent("survey_areas", {**AREAS, "session_id": sid})  # re-focus: read-only
        return sid, (await agent("start_exploration", {"session_id": sid}))[
            "authorization"
        ]

    sid, authorization = run(tmp_path, first, area_survey=True)

    async def second(agent):
        resumed = await agent(
            "start_exploration",
            {"session_id": sid, "authorization_digest": authorization["digest"]},
        )
        _, ids = await steps(agent, sid, suffix="b")
        bad = own(ids, "Delete after resume")
        bad["discovery"]["operation"] = "delete"
        refused = await agent(
            "record_outcomes", {"session_id": sid, "outcomes": [bad]}, error=True
        )
        return resumed, refused

    resumed, refused = run(tmp_path, second)  # a fresh server on the same stores
    assert resumed["authorization"] == authorization
    assert set(EXCLUDE["operations"]) <= set(
        resumed["authorization"]["excluded_operations"]
    )
    assert refused["class"] == "authorization"


def test_e06_e07_replays_do_not_duplicate_and_stale_revisions_conflict(tmp_path):
    async def body(agent):
        sid = await opened(agent)
        _, ids = await steps(agent, sid)
        payload = {"session_id": sid, "outcomes": [own(ids)]}
        first = await agent("record_outcomes", payload)
        again = await agent("record_outcomes", payload)
        stale = await agent(
            "record_outcomes",
            {**payload, "outcomes": [own(ids, "Other")], "revision": 1},
            error=True,
        )
        return sid, first, again, stale

    sid, first, again, stale = run(tmp_path, body)
    assert again["replayed"] is True and again["recorded"] == first["recorded"]
    assert len(investigations(tmp_path, sid)) == 1
    assert stale["error"] == "revision_conflict" and stale["state_changed"] is False


# ------------------------------------------------------------------ F · compatibility


def test_f01_routine_two_supports_save_only_and_own_tests(tmp_path):
    sys.path.insert(0, str(ROOT))
    from tests.integration.test_routine_stdio import OBSERVATIONS, SCOPE

    async def body(agent):
        assert (await agent("get_catalog_info", {}))["contract"] == "routine-2"
        sid = (
            await agent(
                "start_exploration", {"objective": "Own tests on v2", "scope": SCOPE}
            )
        )["session_id"]
        saved = await agent(
            "explore_next",
            {"session_id": sid, "limit": 0, "observations": [OBSERVATIONS[1]]},
        )
        assert saved["candidates"] == []
        item = {
            "discovery": {
                "component": "data_table",
                "operation": "filter",
                "title": "Draft filter holds",
                "expected": "Only drafts",
                "expected_source": "Filter label",
                "observation_ids": [saved["saved"]["ids"]["filtro"]],
            },
            "outcome": "passed",
            "summary": "Only drafts listed",
            "variations": ["Draft"],
        }
        await agent("record_outcomes", {"session_id": sid, "outcomes": [item]})
        return await agent("finish_exploration", {"session_id": sid})

    done = run(tmp_path, body, profile="routine")
    assert done["explored"]["independent_discoveries"] == 1 and done["executed"] == 1


@pytest.mark.parametrize("profile", ["legacy", "full"])
def test_f03_f04_other_profiles_are_unaffected(tmp_path, profile):
    async def body(agent):
        return agent.tools

    tools = run(tmp_path, body, profile=profile)
    assert "manage_investigation" in tools
    text = " ".join(t.description or "" for t in tools.values())
    # Legacy v1 keeps its own descriptions; full carries the shared v2 wording.
    assert ("limit 0" in text) == (profile == "full")
    assert ("Unexecuted offers are optional" in text) == (profile == "full")


def test_f05_packaged_skills_match_canonical_sources():
    sys.path.insert(0, str(ROOT / "scripts"))
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "vpr", ROOT / "scripts/validate-package-resources.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.main() == 0


def test_f06_skill_install_ships_the_new_reference(tmp_path):
    from bugatlas.cli import main

    dest = tmp_path / "skills"
    assert (
        main(
            [
                "skills",
                "install",
                "--client",
                "generic",
                "--profile",
                "routine-3",
                "--destination",
                str(dest),
            ]
        )
        == 0
    )
    for relative in (
        "bugatlas-routine/references/own-tests.md",
        "bugatlas-routine/SKILL.md",
        "qa-exploration/SKILL.md",
        "qa-exploration/references/functional-observability.md",
    ):
        assert (dest / relative).read_bytes() == (
            ROOT / "skills" / relative
        ).read_bytes()


# ------------------------------------------------------------------ G · budget and text


def test_g01_g03_minimal_own_flow_is_small(tmp_path):
    async def body(agent):
        sid = await opened(agent)
        _, ids = await steps(agent, sid)
        await both_pairs(agent, sid, ids)
        return await agent("finish_exploration", {"session_id": sid}), agent

    done, agent = run(tmp_path, body)
    assert agent.calls == [
        "start_exploration",
        "explore_next",
        "record_outcomes",
        "finish_exploration",
    ]
    assert done["status"] == "completed" and done["explored"]["offered"] == 0
    assert agent.sizes["explore_next"] <= 700  # save-only acknowledgement
    assert agent.sizes["finish_exploration"] <= 4000


def test_g02_g05_guidance_is_persistent_short_and_never_an_order(tmp_path):
    async def body(agent):
        sid = await opened(agent)
        offered, _ = await steps(agent, sid, limit=3)
        return offered

    offered = run(tmp_path, body)
    assert (
        "optional" in PLANNING_INSTRUCTIONS
        and len(PLANNING_INSTRUCTIONS.encode()) <= 600
    )
    # Per-call payloads carry data, not repeated advice.
    assert "optional" not in json.dumps(offered).lower()

    async def listing(agent):
        return agent.tools

    tools = run(tmp_path, listing, area_survey=True)
    text = " ".join((t.description or "") for t in tools.values()).lower()
    assert "optional" in tools["explore_next"].description.lower()
    assert "advisory" in tools["survey_areas"].description.lower()
    assert "optional" in tools["finish_exploration"].description.lower()
    assert not re.search(
        r"\b(must|always) (run|execute|test|investigate|record)\b", text
    )
    assert (
        "call survey_areas first"
        not in (ROOT / "skills/bugatlas-routine/SKILL.md").read_text()
    )


def _examples() -> list[tuple[str, dict]]:
    tokens = MarkdownIt("commonmark").parse(OWN_TESTS.read_text())
    return [
        (t.info.split()[1], json.loads(t.content))
        for t in tokens
        if t.type == "fence" and t.info.startswith("json ")
    ]


def test_g04_g06_own_test_examples_validate_and_run(tmp_path):
    examples = _examples()
    assert [name for name, _ in examples] == [
        "explore_next",
        "record_outcomes",
        "finish_exploration",
    ]

    async def body(agent):
        for name, payload in examples:
            Draft202012Validator(agent.tools[name].inputSchema).validate(payload)
        sid = await opened(agent)
        swap = lambda v: json.loads(json.dumps(v).replace(SID, sid))
        saved = await agent("explore_next", swap(examples[0][1]))
        assert saved["candidates"] == []
        ids = saved["saved"]["ids"]
        record = swap(examples[1][1])
        record["outcomes"][0]["discovery"]["observation_ids"] = [
            ids["rename"],
            ids["list"],
        ]
        recorded = await agent("record_outcomes", record)
        assert recorded["recorded"][0]["outcome"] == "suspected_defect"
        return await agent("finish_exploration", swap(examples[2][1]))

    done = run(tmp_path, body)
    assert done["explored"]["independent_discoveries"] == 1


def test_skill_texts_teach_autonomy_and_keep_the_limits():
    method = (ROOT / "skills/qa-exploration/SKILL.md").read_text().lower()
    adapter = (ROOT / "skills/bugatlas-routine/SKILL.md").read_text().lower()
    for idea in (
        "your own hypotheses",
        "optional input",
        "not unfinished work",
        "never what is permitted",
    ):
        assert idea in method, idea
    for idea in (
        "you lead",
        "suggestions, not tasks",
        "limit: 0",
        "record only attempts",
        "not gaps",
        "never widen",
    ):
        assert idea in adapter, idea
