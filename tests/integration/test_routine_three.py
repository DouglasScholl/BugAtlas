"""S3 contract boundaries with fictional data and independent SQLite stores."""

import asyncio
import json
import sqlite3
import sys
from contextlib import AsyncExitStack
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from mcp.shared.memory import create_connected_server_and_client_session

from bugatlas.mcp_server import ServerConfig, create_server
from bugatlas.sessions.models import SessionScope, Surface, authorization_digest
from bugatlas.sessions.offers import OfferStore
from bugatlas.sessions.service import SessionService
from bugatlas.sessions.store import SessionError, SessionStore, is_session_database

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evaluation" / "phase-s3"))
from fixtures_s3 import cases, observation, outcome, pair, wide
from negative_s3 import invalid_starts

from tests.integration.test_routine_stdio import ROUTINE, connect

ROOT = Path(__file__).resolve().parents[2]
MINIMAL = next(cases())[1]


def own_terms(request):
    """Frozen S3 negatives that ADR 0045 now accepts, with the term kept."""
    plan = request.get("plan") or []
    if len(plan) == 1 and set(plan[0]) <= {
        "target",
        "component",
        "operations",
        "conditions",
    }:
        row = plan[0]
        if row["component"] == "catalog":
            return ["catalog"]
        if row["operations"] in (["add_to_cart"], ["read!"]):
            return [row["operations"][0].rstrip("!")]
        if row.get("conditions") == ["invented"]:
            return ["data_table"]  # condition grants are listed by the scope page
    if request.get("exclude") == {"conditions": ["unknown"]}:
        return ["unknown"]
    if len(plan) == 2 and plan[1]["target"] == plan[0]["target"]:
        # TASK-084, BUG-084-008: rows of one target may differ in conditions.
        if {"conditions", "discover_conditions", "discover_components"} & set(plan[1]):
            return ["form"]  # conditions are listed by the scope page
    return []


def config(data: Path, profile="routine-3"):
    return ServerConfig(
        root=ROOT / "knowledge",
        index=data / "index.db",
        session_store=data / "session.db",
        offer_store=data / "offers.db",
        telemetry_store=data / "telemetry.db",
        tool_profile=profile,
    )


def state(path):
    with sqlite3.connect(path) as db:
        return tuple(db.iterdump())


async def invoke(client, name, **args):
    result = await client.call_tool(name, args)
    assert not result.isError, result.content
    return result.structuredContent


async def rejected(client, name="start_exploration", **args):
    result = await client.call_tool(name, args)
    assert result.isError, result.content
    text = result.content[0].text
    assert (
        len(
            json.dumps(
                [t.model_dump(mode="json") for t in result.content],
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode()
        )
        <= 950
    )
    assert "untrusted_key" not in text
    error = json.loads(text)
    assert error["state_changed"] is False
    return error


def test_paired_scopes_and_rejections(tmp_path):
    async def exercise():
        old, new = config(tmp_path / "old", "routine"), config(tmp_path / "new")
        async with AsyncExitStack() as stack:
            v2, v3 = [
                await stack.enter_async_context(
                    create_connected_server_and_client_session(create_server(c))
                )
                for c in (old, new)
            ]
            assert len(list(cases())) == len(list(invalid_starts())) == 30
            for original, flat in cases():
                snapshots = []
                for client, request, database in (
                    (v2, original, old.session_store),
                    (v3, flat, new.session_store),
                ):
                    started = await invoke(client, "start_exploration", **request)
                    with sqlite3.connect(database) as db:
                        header = json.loads(
                            db.execute(
                                "SELECT document FROM sessions WHERE id=?",
                                (started["session_id"],),
                            ).fetchone()[0]
                        )
                    scope = SessionScope.model_validate(header["scope"])
                    assert started["authorization"]["digest"] == authorization_digest(
                        header["charter"], scope, header.get("planning_contract")
                    )
                    snapshots.append(
                        scope.model_dump(exclude={"narrative_resolution", "exclusions"})
                    )
                assert snapshots[0] == snapshots[1]
            before = state(new.session_store)
            offers_before = state(new.offer_store)
            prior = SessionService(old.session_store, "a" * 64)
            current = SessionService(new.session_store, "a" * 64, routine3=True)
            old_id = (await invoke(v2, "start_exploration", **original))["session_id"]
            with pytest.raises(SessionError):
                current.import_bundle(prior.export(old_id))
            wrong = await rejected(v3, session_id=old_id)
            assert "routine-2" in wrong["fix"]
            await rejected(v2, session_id=started["session_id"])
            assert state(new.offer_store) == offers_before
            for invalid in invalid_starts():
                accepted = own_terms(invalid)
                if accepted:
                    # Product recovery (ADR 0045): the agent's own terms are kept as
                    # exact grants or verbatim vetoes instead of being rejected.
                    started = await invoke(v3, "start_exploration", **invalid)
                    saved = json.dumps(started["authorization"])
                    assert all(term in saved for term in accepted), saved
                    before = state(new.session_store)
                    continue
                diagnostic = await rejected(v3, **invalid)
                assert "scope.statement" not in json.dumps(diagnostic)
                assert "restrictions" not in diagnostic.get("example", {})
            for typo in ("read-", "read_"):
                # Punctuation-only variants resolve unambiguously to the catalog key.
                started = await invoke(
                    v3,
                    "start_exploration",
                    **{
                        **MINIMAL,
                        "plan": [{**MINIMAL["plan"][0], "operations": [typo]}],
                    },
                )
                assert "read" in json.dumps(started["authorization"]["allowed"])
            before = state(new.session_store)
            await rejected(v3, **original)
            await rejected(v2, **flat)
            assert before == state(new.session_store)
            assert offers_before == state(new.offer_store)

    asyncio.run(exercise())


def test_three_stdio_restart_and_outcomes(tmp_path):
    async def exercise():
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path, "routine-3")
            assert set(client.tools) == ROUTINE
            assert (await client.call("get_catalog_info", {}))[
                "contract"
            ] == "routine-3"
            start = {**MINIMAL, "request_id": "lab-open"}
            created = await client.call("start_exploration", start)
            sid = created["session_id"]
            digest = created["authorization"]["digest"]
            assert (await client.call("start_exploration", start))["replayed"]
            await client.call(
                "start_exploration", {**start, "objective": "Different"}, error=True
            )
            observed = {
                "session_id": sid,
                "revision": created["revision"],
                "observations": [observation("Invoices")],
            }
            listed = await client.call("explore_next", observed)
            assert (await client.call("explore_next", observed))["replayed"]
            candidate = listed["candidates"][0]["id"]
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path, "routine-3")
            resume = {"session_id": sid, "authorization_digest": digest}
            await client.call(
                "start_exploration",
                {**resume, "authorization_digest": "b" * 64},
                error=True,
            )
            assert (await client.call("start_exploration", resume))[
                "revision"
            ] == listed["revision"]
            write = {
                "session_id": sid,
                "revision": listed["revision"],
                "outcomes": [outcome(candidate)],
            }
            await client.call(
                "record_outcomes",
                {**write, "revision": created["revision"]},
                error=True,
            )
            await client.call(
                "record_outcomes",
                {**write, "outcomes": [outcome(candidate), outcome("HYP-" + "0" * 24)]},
                error=True,
            )
            saved = await client.call("record_outcomes", write)
            assert saved["recorded"][0]["evidence"] == "associated"
            assert (await client.call("record_outcomes", write))["replayed"]
            done = await client.call("finish_exploration", {"session_id": sid})
            assert done["status"].startswith("completed")
            assert f"sessions --store V3_DB report {sid}" in done["report"]
        with sqlite3.connect(tmp_path / "sessions.sqlite3") as db:
            assert db.execute("SELECT COUNT(*) FROM investigations").fetchone()[0] == 1

    asyncio.run(exercise())


def test_contract_shape_and_cost(tmp_path):
    def size(node):
        return len(json.dumps(node, separators=(",", ":"), ensure_ascii=False).encode())

    async def exercise():
        app = create_server(config(tmp_path))
        async with create_connected_server_and_client_session(app) as client:
            tools = (await client.list_tools()).tools
            assert len(tools) == 5
            cost = {
                t.name: size(t.inputSchema) + len(t.description.encode()) for t in tools
            }
            assert cost["start_exploration"] <= 2000
            # TASK-084 PC-04: +100 B for ``follows``, so a suspicion can be settled.
            assert sum(cost.values()) <= 8300
            assert all(value <= 3000 for value in cost.values())
            assert sum(size(t.outputSchema) for t in tools) <= 6400
            assert len(app.instructions.encode()) <= 600
            schema = next(t.inputSchema for t in tools if t.name == "start_exploration")
            assert "$ref" not in json.dumps(schema)
            assert "scope" not in schema["properties"]
            assert set(MINIMAL) == {"objective", "environment", "plan"}
            assert set(MINIMAL["plan"][0]) == {"target", "component", "operations"}
            Draft202012Validator(schema).validate(MINIMAL)
            for key in MINIMAL:
                await rejected(client, **{k: v for k, v in MINIMAL.items() if k != key})
            for key in MINIMAL["plan"][0]:
                await rejected(
                    client,
                    **{
                        **MINIMAL,
                        "plan": [
                            {k: v for k, v in MINIMAL["plan"][0].items() if k != key}
                        ],
                    },
                )
            opened = await invoke(client, "start_exploration", **MINIMAL)
            assert (await invoke(client, "start_exploration", **MINIMAL))[
                "session_id"
            ] == opened["session_id"]
            wide_start = pair(wide())[1]
            opened = await invoke(client, "start_exploration", **wide_start)
            assert opened["authorization"]["partial"]
            assert size(opened) <= 1500

    asyncio.run(exercise())


def test_vetoes_and_discovery_do_not_widen_pairs(tmp_path):
    async def exercise():
        c = config(tmp_path)
        row = {
            **MINIMAL["plan"][0],
            "component": "table",
            "discover_components": True,
            "discover_conditions": True,
        }
        request = {
            **MINIMAL,
            "plan": [row, {**row, "component": "form", "operations": ["edit"]}],
            "exclude": {
                "conditions": ["empty_catalog"],
                "targets": ["Archive"],
                "operations": ["delete"],
            },
        }
        async with create_connected_server_and_client_session(
            create_server(c)
        ) as client:
            opened = await invoke(client, "start_exploration", **request)
            sid = opened["session_id"]
            target = opened["targets"]["Invoices"]
            service = SessionService(c.session_store, "a" * 64, routine3=True)
            scope = service.snapshot(sid).session.scope

            def allowed(component, operation, condition=None):
                return scope.permits(
                    Surface(
                        target=target,
                        component=component,
                        operation=operation,
                        condition=condition,
                    )
                )

            assert allowed("data_table", "filter", "stale_state")
            assert allowed("form", "update")
            assert not allowed("form", "filter")
            assert not allowed("data_table", "update")
            assert not allowed("form", "update", "empty_data")
            assert not allowed("dropdown", "update")
            assert not allowed("form", "delete")
            before = state(c.session_store)
            for deny in (
                {"operations": ["update"]},
                {"targets": [target]},
                {"targets": ["Invoices"]},
            ):
                await rejected(client, **{**request, "exclude": deny})
            await rejected(
                client,
                "explore_next",
                session_id=sid,
                observations=[{**observation("Invoices"), "operation": "delete"}],
            )
            assert before == state(c.session_store)

    asyncio.run(exercise())


def test_store_identity_and_manifest(tmp_path):
    c = config(tmp_path)

    async def exercise():
        async with create_connected_server_and_client_session(
            create_server(c)
        ) as client:
            return await invoke(client, "start_exploration", **MINIMAL)

    created = asyncio.run(exercise())
    sid = created["session_id"]
    assert is_session_database(c.session_store)
    for cls, path in ((SessionStore, c.session_store), (OfferStore, c.offer_store)):
        with pytest.raises(SessionError, match="unsupported"):
            cls(path)
        old = tmp_path / ("v2-" + path.name)
        cls(old)
        with pytest.raises(SessionError, match="unsupported"):
            cls(old, routine3=True)
    svc = SessionService(c.session_store, "a" * 64, routine3=True)
    original = svc.export(sid)
    restored = SessionService(tmp_path / "restore.db", "a" * 64, routine3=True)
    restored.import_bundle(original)
    assert restored.export(sid) == original
    old = SessionService(tmp_path / "v2.db", "a" * 64)
    with pytest.raises(SessionError):
        old.import_bundle(original)
    stripped = json.loads(original)
    del stripped["session"]["planning_contract"]
    with pytest.raises(SessionError):
        old.import_bundle(json.dumps(stripped).encode())
    assert (
        svc.report(sid).checkpoint.authorization_manifest.digest
        == created["authorization"]["digest"]
    )
    with sqlite3.connect(c.session_store) as db:
        doc = json.loads(db.execute("SELECT document FROM sessions").fetchone()[0])
        doc["scope"]["targets"][0]["operations"].append("delete")
        db.execute("UPDATE sessions SET document=?", (json.dumps(doc),))
    with pytest.raises(SessionError):
        svc.snapshot(sid)
    with sqlite3.connect(c.session_store) as db:
        doc["authorization_manifest"] = None
        db.execute("UPDATE sessions SET document=?", (json.dumps(doc),))
    with pytest.raises(SessionError):
        svc.snapshot(sid)


@pytest.mark.parametrize("routine3", [False, True])
def test_index_cannot_replace_offer_history(tmp_path, routine3):
    c = config(tmp_path)
    history = tmp_path / "history.sqlite3"
    OfferStore(history, routine3=routine3)
    before = history.read_bytes()
    with pytest.raises(RuntimeError, match="offer"):
        create_server(c.model_copy(update={"index": history}))
    assert history.read_bytes() == before


def test_explicit_cli_report_and_export_preserve_v3_store(tmp_path, capsys):
    from bugatlas.cli import main

    c = config(tmp_path)

    async def exercise():
        async with create_connected_server_and_client_session(
            create_server(c)
        ) as client:
            started = await invoke(client, "start_exploration", **MINIMAL)
            return started["session_id"]

    sid = asyncio.run(exercise())
    before = state(c.session_store)
    command = ["sessions", "--store", str(c.session_store), "--index", str(c.index)]
    assert main([*command, "report", sid, "--detail", "detailed"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["detail"] == "detailed"
    output = tmp_path / "export.json"
    assert main([*command, "export", sid, "--file", str(output)]) == 0
    assert (
        json.loads(output.read_bytes())["session"]["planning_contract"] == "routine-3"
    )
    assert main([*command, "import", "--file", str(output)]) == 1
    assert "invalid_store" in capsys.readouterr().err
    assert state(c.session_store) == before


def test_explicit_repetition_and_focused_read(tmp_path):
    from bugatlas.scope_view import rebuild

    async def exercise():
        c = config(tmp_path)
        async with create_connected_server_and_client_session(
            create_server(c)
        ) as client:
            info = await invoke(client, "get_catalog_info")
            assert info["contract"] == info["tool_profile"] == "routine-3"
            assert info["provenance"] in {"packaged", "editable", "modified", "unknown"}
            original = pair(wide())[1]
            labels = [r["target"] for r in original["plan"][::10]]
            compact = {
                **original,
                "plan": original["plan"][:10],
                "also_targets": labels[1:],
            }
            full = await invoke(client, "start_exploration", **original)
            small = await invoke(client, "start_exploration", **compact)
            assert (
                small["replayed"]
                and full["authorization"]["digest"] == small["authorization"]["digest"]
            )
            sid = small["session_id"]
            assert sid == full["session_id"]
            before = state(c.session_store), state(c.offer_store)
            args = {"session_id": sid, "scope_offset": 0, "focus": labels[-1]}
            parts = []
            while args["scope_offset"] is not None:
                result = await invoke(client, "explore_next", **args)
                view = result["scope_view"]
                assert view["full_digest"] == full["authorization"]["digest"]
                assert "digest" not in view
                parts.extend(view["items"])
                args["scope_offset"] = view.get("next")
            saved = (
                SessionService(c.session_store, "a" * 64, routine3=True)
                .snapshot(sid)
                .session.scope.model_dump(mode="json")
            )
            saved["targets"] = saved["targets"][-1:]
            assert rebuild(parts)["scope"] == saved
            assert saved["excluded_operations"] == ["delete"]
            for bad in (
                [],
                ["*"],
                [labels[0]],
                [labels[0].upper()],
                labels,
                ["X", "X"],
                '["Extra"]',
            ):
                await rejected(client, **{**compact, "also_targets": bad})
            await rejected(client, **{**original, "also_targets": ["Extra"]})
            await rejected(client, **{**compact, "exclude": {"targets": [labels[-1]]}})
            await rejected(client, session_id=sid, also_targets=["Extra"])
            await rejected(
                client, "explore_next", session_id=sid, scope_offset=0, focus="Missing"
            )
            await rejected(
                client,
                "explore_next",
                session_id=sid,
                scope_offset=0,
                focus=labels[0],
                observations=["Note"],
            )
            assert before == (state(c.session_store), state(c.offer_store))

    asyncio.run(exercise())


def test_skill_example_and_default_store_rollback(tmp_path, monkeypatch):
    """Restart each profile on its own data. A refused action remains blocked."""
    from markdown_it import MarkdownIt

    from bugatlas.sessions.models import canonical_evidence_handle

    monkeypatch.setenv("BUGATLAS_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("BUGATLAS_SESSION_STORE", raising=False)
    body = (ROOT / "skills/bugatlas-routine/SKILL.md").read_text()
    (example,) = [
        json.loads(t.content)
        for t in MarkdownIt().parse(body)
        if t.info == "json start_exploration"
    ]
    assert example == {
        **MINIMAL,
        "objective": "Check draft filtering",
        "exclude": {"operations": ["delete"]},
    }

    def server(profile):
        return create_connected_server_and_client_session(
            create_server(
                ServerConfig(
                    root=ROOT / "knowledge",
                    index=tmp_path / "index.db",
                    telemetry_store=tmp_path / "t.db",
                    tool_profile=profile,
                )
            )
        )

    async def exercise():
        async with server("routine") as v2:
            old = await invoke(v2, "start_exploration", **next(cases())[0])
        prior = state(tmp_path / "sessions.sqlite3")
        async with server("routine-3") as client:
            tools = {t.name: t for t in (await client.list_tools()).tools}
            Draft202012Validator(tools["start_exploration"].inputSchema).validate(
                example
            )
            start = await invoke(client, "start_exploration", **example)
            sid = start["session_id"]
            offered = await invoke(
                client,
                "explore_next",
                session_id=sid,
                observations=[observation("Invoices")],
            )
            candidate = offered["candidates"][0]["id"]
        assert prior == state(tmp_path / "sessions.sqlite3")
        v3 = tmp_path / "routine-3"
        saved = state(v3 / "sessions.sqlite3"), state(v3 / "offers-routine-3.sqlite3")
        async with server("routine") as v2:
            await rejected(v2, session_id=sid)
            assert (
                await invoke(v2, "start_exploration", session_id=old["session_id"])
            )["revision"] == old["revision"]
        assert saved == (
            state(v3 / "sessions.sqlite3"),
            state(v3 / "offers-routine-3.sqlite3"),
        )
        async with server("routine-3") as client:
            await invoke(
                client,
                "start_exploration",
                session_id=sid,
                authorization_digest=start["authorization"]["digest"],
            )
            blocked = {
                "candidate": candidate,
                "outcome": "blocked",
                "summary": "No action executed",
                "blocked_reason": "Fictional host refused interaction",
            }
            await invoke(client, "record_outcomes", session_id=sid, outcomes=[blocked])
            done = await invoke(client, "finish_exploration", session_id=sid)
            assert (
                done["blocked"] == 1
                and done["executed"] == 0
                and done["gaps"]["blocked"]
            )
        async with server("routine-3") as client:
            again = await invoke(client, "finish_exploration", session_id=sid)
            assert again["gaps"] == done["gaps"]
            assert again["evidence"] == done["evidence"]
            svc = SessionService(v3 / "sessions.sqlite3", "a" * 64, routine3=True)
            assert canonical_evidence_handle(sid, "draft.png").encode() in svc.export(
                sid
            )

    asyncio.run(exercise())


def test_opt_in_area_survey_cost_and_default_unchanged(tmp_path):
    """TASK-074: the survey is opt-in; its schemas have their own ceiling."""

    def size(node):
        return len(json.dumps(node, separators=(",", ":"), ensure_ascii=False).encode())

    async def measure(**flags):
        app = create_server(config(tmp_path).model_copy(update=flags))
        async with create_connected_server_and_client_session(app) as client:
            tools = (await client.list_tools()).tools
            cost = {
                t.name: size(t.inputSchema) + len(t.description.encode()) for t in tools
            }
            return cost, sum(size(t.outputSchema) for t in tools), app

    async def exercise():
        default, _, _ = await measure()
        assert "survey_areas" not in default and len(default) == 5
        cost, outputs, app = await measure(
            area_survey=True, coverage_memory=tmp_path / "memory.sqlite3"
        )
        assert set(cost) - set(default) == {"survey_areas"}
        assert all(value <= 3000 for value in cost.values())
        assert sum(cost.values()) <= 11700 and outputs <= 7000
        assert len(app.instructions.encode()) <= 600
        for name in ("start_exploration", "explore_next", "record_outcomes"):
            assert cost[name] == default[name]

    asyncio.run(exercise())
