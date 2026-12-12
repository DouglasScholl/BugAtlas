"""R2 section 7 context budgets and the delivered-text projection (SDK, fictional data)."""

import asyncio
import json
import sys
import tempfile
from pathlib import Path

from mcp.shared.memory import create_connected_server_and_client_session

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "evaluation" / "phase-r5"))
import budgets as b

from bugatlas.mcp_server import create_server

# Still violated, by design of the response (not hidden, not weakened). The start response
# echoes the complete grants and the label-to-ID map of every accepted target. With the
# contract maximum of 8 targets it exceeds 1,500 B even when all grants are identical, and
# the long-label case cannot fit by arithmetic (the labels alone). Shortening it would hide
# grants or labels, or need a new retrieval tool in the routine profile: a contract decision
# recorded in docs/CONTEXT_BUDGETS.md. The test fails if one stops being violated.
KNOWN_VIOLATIONS = {
    f"start (8 targets, {kind}) [{surface}]"
    for kind in ("identical", "exact_pairs", "long")
    for surface in ("delivered text", "content array")
}


def test_every_context_budget_holds_except_the_documented_start_with_eight_targets() -> (
    None
):
    static = b.static_measurements()
    skills = b.skill_measurements()
    flows = b.run_scenarios()
    rows = b.evaluate(static, skills, flows)
    violated = {row["check"] for row in rows if not row["ok"]}
    assert violated == KNOWN_VIOLATIONS
    # The structured payload (domain) of the worst single-outcome response also fits 700 B.
    single = next(
        c
        for c in flows["extreme"]["calls"]
        if c["label"] == "record_one_with_finding_and_follow_up"
    )
    assert single["domain"] <= 700, single
    # The measured sessions really exercised the extremes.
    assert flows["extreme"]["info"]["limit5_candidates"] == 5  # the contract maximum
    assert flows["extreme"]["info"]["default_candidates"] == 3
    assert flows["suspects"]["info"]["list_lengths"]["suspected_unverified"] == 10
    assert "12 suspected" in flows["suspects"]["info"]["report"]
    # Exact-pair sessions are read by the full-profile checkpoint (R3 defect fixed in R5).
    assert flows["pairs_probe"]["is_error"] is False
    assert flows["pairs_probe"]["authorization_manifest"]


def _client(data: Path, profile: str):
    return create_connected_server_and_client_session(
        create_server(b.config(data, profile))
    )


def _strip(value, parent=None, key=None):
    """What the delivered text may omit from the structured payload, per its contract."""
    if isinstance(value, list):
        return [_strip(item) for item in value]
    if not isinstance(value, dict):
        return value
    own = value.get("candidate") if isinstance(value.get("candidate"), str) else parent
    out = {}
    for name, item in value.items():
        if item is None or (name in {"replayed", "over_budget"} and item is False):
            continue
        if name == "note" and "recorded" in value:
            continue
        if name == "follows" and key == "follow_up" and item == own:
            continue
        out[name] = _strip(item, own, name)
    return out


def test_text_is_a_documented_projection_of_structured_content() -> None:
    async def run() -> None:
        data = Path(tempfile.mkdtemp())
        async with _client(data, "routine") as client:
            rec = b.Recorder(client)
            sid = (await rec.call("start_exploration", b.FACTURAS))["session_id"]
            seen = []
            observed = await client.call_tool(
                "explore_next",
                {
                    "session_id": sid,
                    "observations": [
                        {
                            "text": "Status filter",
                            "component": "data_table",
                            "operation": "filter",
                            "key": "f",
                            "evidence": ["f.png"],
                        }
                    ],
                },
            )
            cid = observed.structuredContent["candidates"][0]["id"]
            recorded = await client.call_tool(
                "record_outcomes",
                {
                    "session_id": sid,
                    "outcomes": [
                        {
                            "candidate": cid,
                            "outcome": "suspected_defect",
                            "summary": "Row from another status",
                            "confidence": "medium",
                            "evidence": [{"ref": "f.png", "shows": "extra row"}],
                            "finding": {
                                "title": "Filter leak",
                                "steps": ["Filter"],
                                "confidence_rationale": "once",
                            },
                        }
                    ],
                },
            )
            finished = await client.call_tool("finish_exploration", {"session_id": sid})
            for result in (observed, recorded, finished):
                text = json.loads(result.content[0].text)
                assert text == _strip(result.structuredContent)
                seen.append(text)
            # Nothing a decision needs is dropped: evidence status, IDs and counts stay.
            item = seen[1]["recorded"][0]
            assert item["evidence"] == "associated" and item["finding"].startswith(
                "FND-"
            )
            assert item["follow_up"]["id"].startswith("HYP-")
            assert "follows" not in item["follow_up"]
            assert (
                recorded.structuredContent["recorded"][0]["follow_up"]["follows"] == cid
            )
            assert (
                "note" not in seen[1]
                and "did not open or inspect" in recorded.structuredContent["note"]
            )
            assert (
                seen[2]["gaps"]["suspected_unverified"]
                and "Totals:" in seen[2]["report"]
            )

    asyncio.run(run())


def test_replay_and_state_flags_are_not_lost_in_text() -> None:
    async def run() -> None:
        data = Path(tempfile.mkdtemp())
        async with _client(data, "routine") as client:
            first = await client.call_tool("start_exploration", b.FACTURAS)
            replay = await client.call_tool("start_exploration", b.FACTURAS)
            assert "replayed" not in json.loads(first.content[0].text)
            assert json.loads(replay.content[0].text)["replayed"] is True
            sid = first.structuredContent["session_id"]
            payload = {
                "session_id": sid,
                "outcomes": [
                    {
                        "discovery": {
                            "component": "data_table",
                            "operation": "filter",
                            "title": "Counter differs",
                            "expected": "Counter reflects rows",
                            "expected_source": "Counter label",
                            "observation_ids": [
                                (
                                    await client.call_tool(
                                        "explore_next",
                                        {
                                            "session_id": sid,
                                            "observations": [
                                                {
                                                    "text": "Filter",
                                                    "component": "data_table",
                                                    "operation": "filter",
                                                    "key": "f",
                                                    "evidence": ["f.png"],
                                                }
                                            ],
                                        },
                                    )
                                ).structuredContent["saved"]["ids"]["f"]
                            ],
                        },
                        "outcome": "passed",
                        "summary": "Matched",
                        "variations": ["Draft"],
                    }
                ],
            }
            one = await client.call_tool("record_outcomes", payload)
            again = await client.call_tool("record_outcomes", payload)
            assert not one.isError and not again.isError
            assert json.loads(again.content[0].text)["replayed"] is True
            assert (
                json.loads(one.content[0].text)["recorded"][0]["investigation"]
                == json.loads(again.content[0].text)["recorded"][0]["investigation"]
            )

    asyncio.run(run())


def test_authorization_and_validation_errors_stay_actionable_and_counted() -> None:
    async def run() -> None:
        data = Path(tempfile.mkdtemp())
        async with _client(data, "routine") as client:
            sid = (
                await client.call_tool("start_exploration", b.FACTURAS)
            ).structuredContent["session_id"]
            denied = await client.call_tool(
                "explore_next",
                {
                    "session_id": sid,
                    "observations": [
                        {"text": "x", "component": "form", "operation": "delete"}
                    ],
                },
            )
            body = json.loads(denied.content[0].text)
            assert denied.isError and body["class"] == "authorization"
            assert body["state_changed"] is False and body["fix"]
            many = await client.call_tool(
                "record_outcomes",
                {
                    "session_id": sid,
                    "outcomes": [
                        {"outcome": "bogus", "summary": "x"} for _ in range(10)
                    ],
                },
            )
            body = json.loads(many.content[0].text)
            assert many.isError and body["details"][0]["field"] == "outcomes.0.outcome"
            assert body["details_truncated"] is True
            assert len(body["details"]) + body["details_omitted"] == 10
            assert body["state_changed"] is False

    asyncio.run(run())


def test_legacy_profile_text_is_unchanged() -> None:
    async def run() -> None:
        data = Path(tempfile.mkdtemp())
        async with _client(data, "legacy") as client:
            result = await client.call_tool("get_catalog_info", {})
            assert result.content[0].text.startswith('{\n  "')
            assert json.loads(result.content[0].text) == result.structuredContent
        async with _client(Path(tempfile.mkdtemp()), "full") as client:
            result = await client.call_tool("get_catalog_info", {})
            assert result.content[0].text.startswith('{"')

    asyncio.run(run())


def test_advanced_report_has_a_real_paginated_path() -> None:
    async def run() -> None:
        data = Path(tempfile.mkdtemp())
        async with _client(data, "routine") as client:
            info = await b.extreme_flow(b.Recorder(client))
        async with _client(data, "full") as client:
            pages = []
            for offset in (0, 5, 10):
                result = await client.call_tool(
                    "generate_session_report",
                    {
                        "session_id": info["session_id"],
                        "detail": "detailed",
                        "limit": 5,
                        "offset": offset,
                    },
                )
                assert not result.isError
                pages.append(result.structuredContent)
            ids = [[i["id"] for i in page["investigations"]] for page in pages]
            assert all(len(page) <= 5 for page in ids)
            assert len({x for page in ids for x in page}) == sum(len(p) for p in ids)
            assert pages[0]["has_more"] is True and pages[-1]["offset"] == 10

    asyncio.run(run())


def test_full_profile_checkpoint_reads_exact_pair_sessions() -> None:
    async def run() -> None:
        data = Path(tempfile.mkdtemp())
        async with _client(data, "routine") as client:
            started = (
                await client.call_tool("start_exploration", b.FACTURAS)
            ).structuredContent
        async with _client(data, "full") as client:
            result = await client.call_tool(
                "get_session_checkpoint", {"session_id": started["session_id"]}
            )
            assert not result.isError
            checkpoint = result.structuredContent
            assert checkpoint["authorization_manifest"]["digest"]
            # The canonical representation of the grant is scope.targets[].allowed_pairs:
            # exactly the four granted pairs, with no cross product (no form/read,
            # data_table/create, ...).
            (target,) = checkpoint["scope"]["targets"]
            assert target["allowed_pairs"] == [
                ["data_table", "read"],
                ["data_table", "filter"],
                ["form", "create"],
                ["form", "update"],
            ]
            assert target["discover_components"] is False
            assert checkpoint["scope"]["excluded_operations"] == ["delete"]
            # The delivered text carries the same pairs, and none outside the grant.
            text = result.content[0].text
            assert (
                '"allowed_pairs":[["data_table","read"],["data_table","filter"],'
                in text
            )
            assert (
                '["form","read"]' not in text and '["data_table","create"]' not in text
            )
        async with _client(data, "full") as client:
            assert checkpoint["truncated"] is False
            # An unknown session is still rejected: authorization is not relaxed.
            denied = await client.call_tool(
                "get_session_checkpoint", {"session_id": "SES-" + "0" * 32}
            )
            assert denied.isError

    asyncio.run(run())


def test_checkpoint_is_bounded_on_every_surface_with_escapable_text() -> None:
    async def run() -> None:
        data = Path(tempfile.mkdtemp())
        sid = await b.wide_session(data, tricky=True)
        async with _client(data, "full") as client:
            result = await client.call_tool(
                "get_session_checkpoint", {"session_id": sid}
            )
            assert not result.isError
            payload = result.structuredContent
            text = result.content[0].text
            array = json.dumps(
                [c.model_dump(mode="json") for c in result.content],
                separators=(",", ":"),
                ensure_ascii=False,
            )
            assert len(text.encode()) <= 8000
            assert len(array.encode()) <= 8000
            assert len(json.dumps(payload, separators=(",", ":")).encode()) <= 8000
            assert payload["truncated"] is True and payload["more"]
            for name, entry in payload["omitted"].items():
                assert entry["count"] > 0 and len(entry["ids"]) <= 12
                assert name in payload
            assert payload["authorization_manifest"] and payload["scope"]
            # The text fallback carries the same declaration of omission.
            assert '"truncated":true' in text and '"omitted"' in text
            # The accented/escapable text really went through the measured surfaces.
            assert "Número" in array or "N\\u00famero" in array

    asyncio.run(run())


def test_bound_checkpoint_counts_its_own_metadata_and_never_touches_authorization() -> (
    None
):
    from bugatlas.checkpoint_budget import bound_checkpoint, effective_bytes

    def item(i: int) -> dict:
        return {"id": f"HYP-{i:024d}", "title": 'Número "total" \\ é ' * 6}

    payload = {
        "session": {"id": "SES-" + "0" * 32},
        "scope": {"targets": ["a"]},
        "authorization_manifest": {"pairs": [["x", "y"]]},
        "recommendations": [item(i) for i in range(40)],
        "completed": [item(i) for i in range(40)],
        "gaps": [item(i) for i in range(40)],
        "findings": [],
        "active": [],
        "limit": 1,
        "empty": None,
    }
    bounded = bound_checkpoint(payload)
    assert effective_bytes(bounded) <= 8000
    for name in ("session", "scope", "authorization_manifest"):
        assert bounded[name] == payload[name]
    for name, entry in bounded["omitted"].items():
        assert entry["count"] + len(bounded[name]) == 40
    assert bound_checkpoint({**payload, "recommendations": []}) is not None

    # Required data alone above the ceiling: nothing authorization-related is dropped;
    # the lists are emptied and the result is reported as over the ceiling, not hidden.
    huge = {**payload, "scope": {"targets": ["T" * 9000]}}
    result = bound_checkpoint(huge)
    assert result["scope"] == huge["scope"]
    assert result["truncated"] is True
    assert effective_bytes(result) > 8000
    assert result["recommendations"] == [] and result["gaps"] == []
    assert result["omitted"]["gaps"]["count"] == 40


def test_legacy_checkpoint_is_never_bounded() -> None:
    async def run() -> None:
        data = Path(tempfile.mkdtemp())
        sid = await b.wide_session(data, tricky=True)
        async with _client(data, "legacy") as client:
            result = await client.call_tool(
                "get_session_checkpoint", {"session_id": sid}
            )
            assert not result.isError
            assert "omitted" not in result.structuredContent
            assert "omitted" not in result.structuredContent

    asyncio.run(run())


def test_error_examples_are_synthetic_and_valid_against_the_live_schemas() -> None:
    from bugatlas.diagnostics import ROUTINE_ERROR_EXAMPLES

    async def run() -> None:
        data = Path(tempfile.mkdtemp())
        async with _client(data, "routine") as client:
            tools = {t.name: t for t in (await client.list_tools()).tools}
            import jsonschema

            for name, example in ROUTINE_ERROR_EXAMPLES.items():
                assert name in tools
                jsonschema.validate(example, tools[name].inputSchema)
            started = await client.call_tool("start_exploration", b.FACTURAS)
            sid = started.structuredContent["session_id"]
            secret = "SECRET-TOKEN-1234"
            bad = await client.call_tool(
                "record_outcomes",
                {
                    "session_id": sid,
                    "outcomes": [{"outcome": "bogus", "summary": secret}],
                },
            )
            assert bad.isError
            text = bad.content[0].text
            assert secret not in text
            assert '"example"' in text
            assert len(text.encode()) <= 1200

    asyncio.run(run())


def test_wide_scope_checkpoint_is_projected_explicitly_and_full_scope_is_reachable() -> (
    None
):
    wide = b.run_scenarios_wide()
    target_ids = [t["id"] for t in wide["long_report_scope"]["targets"]]
    assert len(target_ids) == 8  # the complete scope, through the SDK, is not bounded
    checkpoint = wide["long_checkpoint"]
    projection = checkpoint["scope_projection"]
    assert projection["complete"] is False and checkpoint["truncated"] is True
    shown = [t["id"] for t in checkpoint["scope"]["targets"]]
    omitted = [t["id"] for t in projection["omitted_targets"]]
    # Nothing is invented or lost: shown and omitted partition the real targets, and a
    # shown target is identical to the one in the complete scope.
    assert shown + omitted == target_ids
    assert projection["targets_total"] == 8 and projection["targets_shown"] == len(
        shown
    )
    assert 0 < len(shown) < 8
    for item in checkpoint["scope"]["targets"]:
        full = next(
            t for t in wide["long_report_scope"]["targets"] if t["id"] == item["id"]
        )
        assert item == full
    for key in ("exclusions", "excluded_operations", "excluded_targets", "environment"):
        assert checkpoint["scope"][key] == wide["long_report_scope"][key]
    # The digest is the real one; omitted targets are not described as allowed or denied.
    assert checkpoint["authorization_manifest"]["digest"] == wide["long_report_digest"]
    assert "neither allowed nor denied" in projection["note"]
    for call in wide["checkpoint_calls"]:
        if call["tool"] == "get_session_checkpoint":
            assert call["delivered"] <= 8000 and call["content_array"] <= 8000


def test_unknown_candidate_and_ambiguous_target_errors_say_how_to_get_the_value() -> (
    None
):
    async def run() -> None:
        data = Path(tempfile.mkdtemp())
        async with _client(data, "routine") as client:
            sid = (
                await client.call_tool(
                    "start_exploration", b.wide_scope("identical", 2)
                )
            ).structuredContent["session_id"]
            unknown = await client.call_tool(
                "record_outcomes",
                {
                    "session_id": sid,
                    "outcomes": [
                        {
                            "candidate": "HYP-" + "0" * 24,
                            "outcome": "passed",
                            "summary": "SECRET-TOKEN-1234",
                        }
                    ],
                },
            )
            error = json.loads(unknown.content[0].text)
            assert error["error"] == "candidate_unknown"
            assert len(unknown.content[0].text.encode()) <= 1200
            assert "SECRET-TOKEN-1234" not in unknown.content[0].text
            assert (
                "HYP-" + "0" * 24 not in unknown.content[0].text
            )  # no placeholder to copy
            example = error["example"]
            assert example["set"] == "outcomes.0.candidate"
            assert example["obtained_by"] == {
                "tool": "explore_next",
                "arguments": {"session_id": sid},
            }
            # Following the instruction yields a usable value.
            observed = await client.call_tool(
                "explore_next",
                {
                    "session_id": sid,
                    "observations": [
                        {
                            "text": "Filter",
                            "target": "Target number 0",
                            "component": "data_table",
                            "operation": "filter",
                        }
                    ],
                },
            )
            candidate = observed.structuredContent["candidates"][0]["id"]
            recorded = await client.call_tool(
                "record_outcomes",
                {
                    "session_id": sid,
                    "outcomes": [
                        {"candidate": candidate, "outcome": "passed", "summary": "ok"}
                    ],
                },
            )
            assert not recorded.isError
            # A malformed session ID is never echoed.
            ambiguous = await client.call_tool(
                "explore_next",
                {
                    "session_id": sid,
                    "observations": [
                        {
                            "text": "Filter",
                            "component": "data_table",
                            "operation": "filter",
                        }
                    ],
                },
            )
            error = json.loads(ambiguous.content[0].text)
            assert error["error"] == "authorization_ambiguous_target"
            assert len(ambiguous.content[0].text.encode()) <= 1200
            assert error["example"]["set"] == "observations.0.target"
            assert error["valid_references"] == ["Target number 0", "Target number 1"]
            label = error["valid_references"][
                1
            ]  # the caller chooses; BugAtlas does not
            fixed = await client.call_tool(
                "explore_next",
                {
                    "session_id": sid,
                    "observations": [
                        {
                            "text": "Filter",
                            "target": label,
                            "component": "data_table",
                            "operation": "filter",
                        }
                    ],
                },
            )
            assert not fixed.isError

    asyncio.run(run())
