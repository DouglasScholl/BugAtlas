"""A suspicion can end, a test can be repeated and a session can be resumed."""

import asyncio
import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.mcp_server import ServerConfig, create_server
from bugatlas.routine_workflow import open_suspicions
from bugatlas.sessions.service import SessionService

ROOT = Path(__file__).resolve().parents[2]
PLAN = [
    {"target": "Projects", "component": "form", "operations": ["update", "create"]},
    {"target": "Billing", "component": "form", "operations": ["update"]},
]


def run(data: Path, body: Any, profile: str = "routine-3") -> Any:
    """Each call is a new server process as far as the stores can tell."""

    async def main() -> Any:
        app = create_server(
            ServerConfig(
                root=ROOT / "knowledge",
                index=data / "k.db",
                session_store=data / "s.db",
                offer_store=data / "o.db",
                telemetry_store=data / "t.db",
                tool_profile=profile,  # type: ignore[arg-type]
            )
        )
        async with create_connected_server_and_client_session(app) as client:

            async def call(name: str, error: bool = False, **args: Any) -> Any:
                result = await client.call_tool(name, args)
                assert bool(result.isError) == error, result.content
                if error:
                    return json.loads(result.content[0].text)  # type: ignore[union-attr]
                return result.structuredContent

            return await body(call)

    return asyncio.run(main())


async def opened(call: Any, objective: str = "Check tag editing") -> str:
    started = await call(
        "start_exploration", objective=objective, environment="Lab", plan=PLAN
    )
    return str(started["session_id"])


def fact(text: str, target: str = "Projects", operation: str = "update") -> dict:
    return {
        "text": text,
        "target": target,
        "component": "form",
        "operation": operation,
        "key": "k",
        "evidence": ["a.png" if target == "Projects" else "b.png"],
    }


async def saved(call: Any, sid: str, *args: Any, **kwargs: Any) -> str:
    done = await call(
        "explore_next", session_id=sid, limit=0, observations=[fact(*args, **kwargs)]
    )
    return str(done["saved"]["ids"]["k"])


def own(
    observation: str,
    outcome: str,
    title: str = "Tag keeps old name",
    *,
    operation: str = "update",
    **extra: Any,
) -> dict[str, Any]:
    item: dict[str, Any] = {
        "discovery": {
            "component": "form",
            "operation": operation,
            "title": title,
            "expected": "The saved name is shown",
            "expected_source": "Form",
            "observation_ids": [observation],
        },
        "outcome": outcome,
        "summary": title,
        "variations": ["one rename"],
        **extra,
    }
    if outcome == "confirmed_defect":
        item |= {
            "confidence": "high",
            "evidence": [{"ref": "a.png", "shows": "Old name"}],
            "finding": {
                "title": title,
                "steps": ["Rename the tag"],
                "confidence_rationale": "Seen twice",
                "reproducibility": "2 of 2",
            },
        }
    return item


async def record(call: Any, sid: str, *items: dict[str, Any], **kw: Any) -> Any:
    return await call("record_outcomes", session_id=sid, outcomes=list(items), **kw)


async def one(call: Any, sid: str, item: dict[str, Any]) -> str:
    return str((await record(call, sid, item))["recorded"][0]["investigation"])


async def open_at_close(call: Any, sid: str) -> list[str]:
    done = await call("finish_exploration", session_id=sid)
    return list(done["gaps"].get("suspected_unverified") or [])


@pytest.mark.parametrize(
    ("steps", "left"),
    [
        # (outcome, index of the result it follows); left: indexes still open.
        ([("suspected_defect", None), ("confirmed_defect", 0)], []),
        ([("suspected_defect", None), ("passed", 0)], []),
        ([("suspected_defect", None), ("inconclusive", 0)], [0]),
        ([("suspected_defect", None), ("suspected_defect", 0)], [0]),
        # A chain settles the whole case, whichever member is named.
        (
            [("suspected_defect", None), ("suspected_defect", 0), ("passed", 1)],
            [],
        ),
        (
            [("suspected_defect", None), ("suspected_defect", 0), ("passed", 0)],
            [],
        ),
        # Seen again after it had passed: open again.
        (
            [("suspected_defect", None), ("passed", 0), ("suspected_defect", 1)],
            [2],
        ),
    ],
)
def test_follows_settles_only_what_a_later_result_settled(tmp_path, steps, left):
    async def body(call):
        sid = await opened(call)
        seen = await saved(call, sid, "Renamed tag Alpha to Beta")
        ids: list[str] = []
        for outcome, before in steps:
            extra = {} if before is None else {"follows": ids[before]}
            ids.append(await one(call, sid, own(seen, outcome, **extra)))
        assert len(set(ids)) == len(ids)
        assert await open_at_close(call, sid) == [ids[i] for i in left]

    run(tmp_path, body)


def test_similar_cases_stay_apart_without_follows(tmp_path):
    async def body(call):
        sid = await opened(call)
        seen = await saved(call, sid, "Renamed tag Alpha to Beta")
        first = await one(call, sid, own(seen, "suspected_defect"))
        await one(call, sid, own(seen, "confirmed_defect", "Tag keeps the old name"))
        assert await open_at_close(call, sid) == [first]

    run(tmp_path, body)


def test_an_identical_test_is_refused_with_the_saved_id(tmp_path):
    async def body(call):
        sid = await opened(call)
        seen = await saved(call, sid, "Renamed tag Alpha to Beta")
        first = await one(call, sid, own(seen, "passed"))
        again = own(seen, "passed", summary="Ran it again")
        refused = await record(call, sid, again, error=True)
        assert refused["error"] == "duplicate_investigation"
        assert refused["valid_references"] == [first]
        assert "follows" in refused["detail"]
        assert await one(call, sid, {**again, "follows": first}) != first
        # Twice in one batch: the first copy was not saved, so no ID is offered.
        twice = own(seen, "passed", "Another check")
        refused = await record(
            call, sid, twice, {**twice, "summary": "Again"}, error=True
        )
        assert refused["error"] == "duplicate_investigation"
        assert not refused.get("valid_references")

    run(tmp_path, body)


def test_follows_stays_in_its_session_and_target(tmp_path):
    async def body(call):
        other = await opened(call, "Another session")
        seen = await saved(call, other, "Renamed tag Alpha to Beta")
        foreign = await one(call, other, own(seen, "suspected_defect"))
        sid = await opened(call)
        here = await saved(call, sid, "Renamed tag Alpha to Beta")
        mine = await one(call, sid, own(here, "suspected_defect"))
        there = await saved(call, sid, "Renamed plan A to B", "Billing")
        for seen, named in ((here, foreign), (there, mine)):
            refused = await record(
                call, sid, own(seen, "passed", follows=named), error=True
            )
            assert refused["error"] == "investigation_not_found"
            assert refused["field"] == "outcomes.0.follows"
            assert foreign not in json.dumps(refused.get("valid_references", []))
        assert await open_at_close(call, sid) == [mine]

    run(tmp_path, body)


def test_a_session_resumes_with_only_its_id(tmp_path):
    async def first(call):
        sid = await opened(call)
        seen = await saved(call, sid, "Renamed tag Alpha to Beta")
        doubt = await one(call, sid, own(seen, "suspected_defect"))
        await one(call, sid, own(seen, "confirmed_defect", "Icon is lost"))
        gap = own(seen, "blocked", "Third check")  # an own test cannot be blocked
        refused = await record(call, sid, gap, error=True)
        return sid, seen, doubt, refused["pending"][0]

    sid, seen, doubt, pending = run(tmp_path, first)
    service = SessionService(tmp_path / "s.db", "a" * 64, routine3=True)
    before = service.snapshot(sid).session

    async def second(call):
        back = await call("start_exploration", session_id=sid)
        resume = back["resume"]
        assert resume["observations"] == [f"{seen} Projects: Renamed tag Alpha to Beta"]
        assert resume["open"] == [f"{doubt} Tag keeps old name"]
        assert resume["results"] == 2
        assert resume["findings"][0].startswith("FND-")
        assert resume["pending"][0].startswith(pending)
        assert "omitted" not in resume
        assert back["authorization"]["digest"] == before.authorization_manifest.digest
        # Enough to settle the suspicion without sending the facts again.
        await one(call, sid, own(seen, "passed", follows=doubt))
        await one(call, sid, own(seen, "passed", "Third check", corrects=pending))
        return await call("finish_exploration", session_id=sid)

    done = run(tmp_path, second)
    assert not done["gaps"].get("suspected_unverified")
    assert not done["gaps"].get("unresolved_results")


def test_resume_is_bounded_and_says_what_it_left_out(tmp_path):
    async def body(call):
        sid = await opened(call)
        long = " com acentuação longa e detalhes do registro que foi lido de novo" * 2
        for index in range(20):
            seen = await saved(call, sid, f"Etapa {index}{long}")
            title = f"Suspeita {index}{long}"
            await one(call, sid, own(seen, "suspected_defect", title))
        resume = (await call("start_exploration", session_id=sid))["resume"]
        assert len(json.dumps(resume, ensure_ascii=False).encode()) <= 1600
        for name in ("observations", "open"):
            assert len(resume[name]) + resume["omitted"][name] == 20
        assert "Etapa 19" in " ".join(resume["observations"])

    run(tmp_path, body)


def test_a_new_session_has_no_resume(tmp_path):
    async def body(call):
        started = await call(
            "start_exploration", objective="Check", environment="Lab", plan=PLAN
        )
        assert "resume" not in started

    run(tmp_path, body)


def test_a_correction_may_change_the_operation_inside_the_scope(tmp_path):
    async def body(call):
        sid = await opened(call)
        made = await saved(call, sid, "Created tag Alpha", operation="create")
        # Filed as update, but the cited step was a create.
        refused = await record(call, sid, own(made, "passed"), error=True)
        ref = refused["pending"][0].split()[0]
        outside = own(made, "passed", operation="delete", corrects=ref)
        denied = await record(call, sid, outside, error=True)
        assert denied["error"] == "out_of_scope"
        ref = denied["pending"][0].split()[0]
        await record(call, sid, own(made, "passed", operation="create", corrects=ref))
        done = await call("finish_exploration", session_id=sid)
        assert not done["gaps"].get("unresolved_results")

    run(tmp_path, body)


def test_a_request_id_belongs_to_its_session(tmp_path):
    async def body(call):
        results = []
        for objective in ("First", "Second"):
            sid = await opened(call, objective)
            write = {
                "session_id": sid,
                "limit": 0,
                "request_id": "step-1",
                "observations": [fact(f"{objective} fact")],
            }
            results.append(await call("explore_next", **write))
            assert (await call("explore_next", **write))["replayed"]
            seen = results[-1]["saved"]["ids"]["k"]
            item = own(seen, "passed")
            await record(call, sid, item, request_id="result-1")
            assert (await record(call, sid, item, request_id="result-1"))["replayed"]
            other = await record(
                call,
                sid,
                own(seen, "passed", "Different"),
                request_id="result-1",
                error=True,
            )
            assert other["error"] == "request_conflict"
        assert results[0]["saved"]["ids"] != results[1]["saved"]["ids"]

    run(tmp_path, body)


def test_repeated_evidence_keeps_every_text(tmp_path):
    async def body(call):
        sid = await opened(call)
        seen = await saved(call, sid, "Renamed tag Alpha to Beta")
        item = own(seen, "confirmed_defect")
        item["evidence"] = [
            {"ref": "a.png", "shows": "Old name"},
            {"ref": "a.png", "shows": "Old icon"},
        ]
        await one(call, sid, item)
        return sid

    sid = run(tmp_path, body)
    bundle = SessionService(tmp_path / "s.db", "a" * 64, routine3=True).snapshot(sid)
    (note,) = bundle.findings[0].report.evidence
    assert note.observation == "Old name; Old icon"


def test_evidence_too_long_to_join_is_refused_not_cut(tmp_path):
    async def body(call):
        sid = await opened(call)
        seen = await saved(call, sid, "Renamed tag Alpha to Beta")
        item = own(seen, "confirmed_defect")
        item["evidence"] = [{"ref": "a.png", "shows": c * 190} for c in "xyz"]
        refused = await record(call, sid, item, error=True)
        assert refused["error"] == "invalid_result"
        assert refused["field"] == "outcomes.0.evidence"
        assert refused["pending"]
        item["evidence"][2]["ref"] = "b.png"
        await one(call, sid, item)

    run(tmp_path, body)


def test_later_means_recorded_later_not_registered_later():
    """A candidate started first may finish after a newer suspicion."""

    def item(name: str, outcome: str, revision: int, follows: str | None = None) -> Any:
        return SimpleNamespace(
            id=name,
            outcome=outcome,
            outcome_revision=revision,
            follows=follows,
            candidate_ids=(),
            spec=SimpleNamespace(parent_candidate_id=None),
        )

    started = item("INV-1", "passed", 9, "INV-2")
    doubt = item("INV-2", "suspected_defect", 5)
    bundle: Any = SimpleNamespace(investigations=(started, doubt), findings=())
    assert open_suspicions(bundle) == ()
    # Registered first and also recorded first: the suspicion is newer.
    early = item("INV-1", "passed", 4, "INV-2")
    bundle.investigations = (early, doubt)
    assert open_suspicions(bundle) == (doubt,)


@pytest.mark.parametrize(
    ("objective", "flagged"),
    [
        ("Check tags. Do not update billing", True),
        ("Verificar etiquetas, não editar faturas", True),
        ("Check that updated tags should not vanish", False),
        ("Check tags. Do not delete anything", False),  # delete is not granted
    ],
)
def test_an_objective_that_forbids_a_granted_operation_is_flagged(
    tmp_path, objective, flagged
):
    async def body(call):
        return await call(
            "start_exploration", objective=objective, environment="Lab", plan=PLAN
        )

    notes = " ".join(run(tmp_path, body).get("notes") or ())
    assert ("reads as a prohibition" in notes) is flagged


def test_results_without_follows_are_stored_as_before(tmp_path):
    async def body(call):
        sid = await opened(call)
        seen = await saved(call, sid, "Renamed tag Alpha to Beta")
        await one(call, sid, own(seen, "passed"))

    run(tmp_path, body)
    with sqlite3.connect(tmp_path / "s.db") as db:
        (document,) = db.execute("SELECT document FROM investigations").fetchone()
    assert "follows" not in json.loads(document)


def test_row_conditions_hold_after_a_restart(tmp_path):
    plan = [
        {
            "target": "Pedido",
            "component": "form",
            "operations": ["create"],
            "conditions": ["empty_data"],
            "discover_conditions": True,
        },
        {"target": "Pedido", "component": "data_table", "operations": ["create"]},
    ]

    def seen(component: str | None, condition: str) -> dict[str, Any]:
        item = {**fact("Order saved", "Pedido", "create"), "condition": condition}
        item.pop("component")
        return item | ({"component": component} if component else {})

    async def start(call):
        started = await call(
            "start_exploration", objective="Orders", environment="Lab", plan=plan
        )
        assert any(
            "conditions on form" in line
            for line in started["authorization"]["discovery"]
        )
        return started["session_id"]

    sid = run(tmp_path, start)

    async def later(call):
        await call("start_exploration", session_id=sid)
        for component in ("data_table", None):
            refused = await call(
                "explore_next",
                error=True,
                session_id=sid,
                observations=[seen(component, "empty_data")],
            )
            assert refused["error"].startswith("authorization_"), refused
            assert any("conditions: none" in r for r in refused["valid_references"])
        assert "name it" in refused["detail"]
        ids = {}
        for condition in ("empty_data", "offline"):
            done = await call(
                "explore_next",
                session_id=sid,
                limit=5,
                observations=[seen("form", condition)],
            )
            ids[condition] = done["saved"]["ids"]["k"]
            assert "data_table" not in json.dumps(done.get("candidates", []))
        item = own(ids["offline"], "passed", operation="create")
        item["discovery"]["condition"] = "offline"
        wrong = json.loads(json.dumps(item))
        wrong["discovery"]["component"] = "data_table"
        refused = await record(call, sid, wrong, error=True)
        assert refused["error"] == "out_of_scope"
        await one(call, sid, item)
        pages, offset = "", 0
        while offset is not None:
            page = await call("explore_next", session_id=sid, scope_offset=offset)
            pages += json.dumps(page)
            offset = page["scope_view"].get("next")
        assert "row_conditions" in pages and "row_condition_discovery" in pages

    run(tmp_path, later)
