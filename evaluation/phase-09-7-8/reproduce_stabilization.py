"""Before/after SDK reproduction of the Phase 09.7.8 stabilization cases.

Usage: python reproduce_stabilization.py <checkout-root> [output.json]

Runs fictional sessions over an MCP SDK STDIO client against the checkout's
``src`` tree and prints a JSON summary. Every value is fictional. The script
records, per request, whether it was accepted, its safe error code and the
serialized request/response sizes. Byte sizes are not token counts.
"""

import asyncio
import json
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

BOOT = "import sys; from bugatlas.cli import main; sys.exit(main())"
SCOPE = {
    "environment": "Fictional parcel fixture",
    "statement": "Functional exploration of the fictional parcel console. Do not delete records.",
    "restriction_resolution": "represented_by_structured_scope",
    "excluded_operations": ["delete"],
    "targets": [
        {
            "label": "Parcel list",
            "components": ["data_table"],
            "operations": ["search", "filter", "sort"],
            "conditions": ["empty_data"],
        },
        {
            "label": "Parcel detail",
            "components": ["detail_view"],
            "operations": ["read"],
        },
    ],
}


def size(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


class Recorder:
    def __init__(self, session):
        self.session = session
        self.log = []

    async def call(self, case, name, arguments):
        result = await self.session.call_tool(name, arguments)
        if result.isError:
            text = result.content[0].text
            try:
                body = json.loads(text)
            except ValueError:
                body = {"code": "unparsed", "text": text[:300]}
        else:
            body = result.structuredContent
        entry = {
            "case": case,
            "tool": name,
            "accepted": not result.isError,
            "request_bytes": size(arguments),
            "response_bytes": size(body),
        }
        if result.isError:
            entry["code"] = body.get("code") or body.get("error")
            entry["details"] = [
                {
                    key: item.get(key)
                    for key in ("code", "field", "expected", "suggestion")
                    if item.get(key) is not None
                }
                for item in body.get("details", [])
            ][:4]
        self.log.append(entry)
        return (not result.isError), body


def observation(subject, **extra):
    return {
        "kind": "feature",
        "capability_status": "observed",
        "subject": subject,
        **extra,
    }


async def run(root: Path) -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="bugatlas-0978-") as directory:
        data = Path(directory)
        params = StdioServerParameters(
            command=sys.executable,
            cwd=str(root),
            env={"PYTHONPATH": str(root / "src")},
            args=[
                "-c",
                BOOT,
                "mcp",
                "serve",
                "--root",
                str(root / "knowledge"),
                "--index",
                str(data / "knowledge.sqlite3"),
                "--session-store",
                str(data / "sessions.sqlite3"),
                "--telemetry-store",
                str(data / "telemetry.sqlite3"),
            ],
        )
        async with (
            stdio_client(params) as (read, write),
            ClientSession(
                read, write, read_timeout_seconds=timedelta(seconds=90)
            ) as mcp,
        ):
            await mcp.initialize()
            tools = (await mcp.list_tools()).tools
            schema = {}
            for tool in tools:
                text = json.dumps(tool.inputSchema)
                request = tool.inputSchema.get("properties", {}).get("request", {})
                schema[tool.name] = {
                    "input_schema_bytes": len(text.encode()),
                    "refs": text.count('"$ref"'),
                    "request_property_has_type": "type" in request if request else None,
                }
            rec = Recorder(mcp)
            ok, start = await rec.call(
                "workflow_start",
                "start_exploration",
                {
                    "request": {
                        "objective": "Explore the fictional parcel console",
                        "request_id": "parcel-start",
                        "scope": SCOPE,
                    }
                },
            )
            assert ok, start
            sid = start["session_id"]
            targets = {item["label"]: item["id"] for item in start["targets"]}
            list_id, detail_id = targets["Parcel list"], targets["Parcel detail"]
            revision = start["revision"]

            async def state():
                _, body = await rec.call(
                    "read_state", "get_test_session", {"session_id": sid}
                )
                return body["revision"]

            async def observe(case, observations, request_id, **extra):
                nonlocal revision
                ok, body = await rec.call(
                    case,
                    "explore_next",
                    {
                        "request": {
                            "session_id": sid,
                            "expected_revision": revision,
                            "request_id": request_id,
                            "response_profile": "compact",
                            "observations": observations,
                            **extra,
                        }
                    },
                )
                if ok:
                    revision = body["revision"]
                    eligible.extend(
                        (case, item["investigation_id"])
                        for item in body.get("candidates", [])
                        if item.get("outcome_eligible")
                    )
                return ok, body

            eligible = []

            # R02-R07: malformed routine observations; none may write.
            base = {"target": list_id, "component": "data_table", "operation": "filter"}
            for case, item in (
                (
                    "R02_summary_field",
                    {"kind": "feature", "summary": "Filter narrows rows", **base},
                ),
                (
                    "R03_text_field",
                    {"kind": "feature", "text": "Filter narrows rows", **base},
                ),
                (
                    "R04_observation_field",
                    {"kind": "feature", "observation": "Filter narrows rows", **base},
                ),
                ("R05_probe", {"kind": "feature", "probe": "testing", **base}),
                (
                    "R06_long_subject",
                    observation(
                        "Filter " + "narrows the visible parcel rows " * 5, **base
                    ),
                ),
                (
                    "R07_evidence_object",
                    observation(
                        "Filter narrows rows",
                        evidence=[
                            {"handle": "list-shot-1", "description": "filtered list"}
                        ],
                        **base,
                    ),
                ),
            ):
                await observe(case, [item], case.lower().replace("_", "-"))
            unchanged_after_rejections = (await state()) == revision

            # Duplicate persistence: without target, then with target, then with evidence.
            subject = "Status filter narrows the visible parcels"
            plain = {"component": "data_table", "operation": "filter"}
            await observe("D1_without_target", [observation(subject, **plain)], "dup-1")
            await observe(
                "D2_with_target",
                [observation(subject, target=list_id, **plain)],
                "dup-2",
            )
            ok, enriched = await observe(
                "D3_with_evidence",
                [
                    observation(
                        subject, target=list_id, evidence=["list-shot-1"], **plain
                    )
                ],
                "dup-3",
            )
            _, checkpoint = await rec.call(
                "read_observations",
                "get_session_checkpoint",
                {"session_id": sid},
            )
            observation_count_after_dup = enriched.get("observation_count")

            # Detail observation with its own evidence handle.
            ok, detail = await observe(
                "workflow_detail_observation",
                [
                    observation(
                        "Detail view shows the selected parcel",
                        target=detail_id,
                        component="detail_view",
                        operation="read",
                        evidence=["detail-shot-1"],
                    )
                ],
                "detail-1",
            )
            refs = {item["subject"]: item for item in detail["observation_references"]}
            list_obs = refs[subject]["id"]
            detail_obs = refs["Detail view shows the selected parcel"]["id"]
            list_registered = [iid for case, iid in eligible if case.startswith("D")]
            if not list_registered:
                ok, planned = await rec.call(
                    "workflow_guidance",
                    "explore_next",
                    {"request": {"session_id": sid, "response_profile": "compact"}},
                )
                revision = planned["revision"]
                list_registered = [
                    item["investigation_id"]
                    for item in planned.get("candidates", [])
                    if item.get("outcome_eligible")
                ]
            investigation = list_registered[0]

            async def outcome(case, outcomes, request_id):
                nonlocal revision
                ok, body = await rec.call(
                    case,
                    "record_outcomes",
                    {
                        "request": {
                            "session_id": sid,
                            "expected_revision": revision,
                            "request_id": request_id,
                            "outcomes": outcomes,
                        }
                    },
                )
                if ok:
                    revision = body["revision"]
                return ok, body

            discovery = {
                "observed_inconsistency": "Filter keeps a parcel whose status differs",
                "expected_behavior": "Only parcels with the selected status remain",
                "expected_source": "Visible filter label",
                "actual_behavior": "One parcel with another status remains",
                "confidence": "medium",
                "uncertainty": "Single fictional run",
                "reproduction": "Apply the status filter and read the rows",
            }

            def discovery_outcome(observation_ids, evidence):
                body = {**discovery, "observation_ids": observation_ids}
                if evidence is not None:
                    body["evidence"] = evidence
                return {
                    "completed_discovery": body,
                    "outcome": "inconclusive",
                    "observations": ["Fictional discovery replay"],
                    "executed_variations": ["status filter"],
                }

            await outcome(
                "R08_cross_surface_observations",
                [discovery_outcome([list_obs, detail_obs], ["list-shot-1"])],
                "r08",
            )
            await outcome(
                "R09_unattached_handle",
                [discovery_outcome([list_obs], ["unattached-shot-9"])],
                "r09",
            )
            await outcome(
                "R10_empty_evidence", [discovery_outcome([list_obs], [])], "r10"
            )
            await outcome(
                "E1_cross_surface_outcome_evidence",
                [
                    {
                        "investigation_id": investigation,
                        "outcome": "passed",
                        "observations": ["Filter kept only matching parcels"],
                        "evidence": [
                            {"reference": "detail-shot-1", "observation": "Detail view"}
                        ],
                        "interactions": 2,
                    }
                ],
                "e1",
            )
            ok, _recorded = await outcome(
                "workflow_outcome",
                [
                    {
                        "investigation_id": investigation,
                        "outcome": "passed",
                        "observations": ["Filter kept only matching parcels"],
                        "evidence": [
                            {"reference": "list-shot-1", "observation": "Filtered list"}
                        ],
                        "interactions": 2,
                    }
                ],
                "outcome-1",
            )

            # R01: low-level context with a long summary and descriptive workflow/state.
            ok, _ = await rec.call(
                "R01_context_descriptive",
                "update_session_context",
                {
                    "session_id": sid,
                    "change": {
                        "expected_revision": revision,
                        "request_id": "r01",
                        "context": {
                            "summary": "Parcel console context. " * 30,
                            "surfaces": [
                                {
                                    "target": list_id,
                                    "component": "data_table",
                                    "operation": "filter",
                                    "workflow": "Search then filter the parcel list",
                                    "state": "Filtered list visible",
                                }
                            ],
                        },
                    },
                },
            )
            if ok:
                revision = await state()
            ok, finish = await rec.call(
                "workflow_finish",
                "finish_exploration",
                {
                    "request": {
                        "session_id": sid,
                        "expected_revision": revision,
                        "request_id": "finish-1",
                        "acknowledge_unresolved": True,
                    }
                },
            )
            _, final_checkpoint = await rec.call(
                "read_final", "get_session_checkpoint", {"session_id": sid}
            )
            workflow = [item for item in rec.log if item["case"].startswith("workflow")]
            return {
                "schemas": schema,
                "log": rec.log,
                "unchanged_after_rejected_observations": unchanged_after_rejections,
                "observation_count_after_duplicate_sequence": observation_count_after_dup,
                "checkpoint_observations": checkpoint.get("observation_count"),
                "finish_status": finish.get("status") if ok else finish,
                "telemetry_at_final_checkpoint": final_checkpoint.get("telemetry"),
                "totals": {
                    "calls": len(rec.log),
                    "rejected": sum(not item["accepted"] for item in rec.log),
                    "request_bytes": sum(item["request_bytes"] for item in rec.log),
                    "response_bytes": sum(item["response_bytes"] for item in rec.log),
                    "workflow_calls": len(workflow),
                    "workflow_request_bytes": sum(i["request_bytes"] for i in workflow),
                    "workflow_response_bytes": sum(
                        i["response_bytes"] for i in workflow
                    ),
                },
            }


if __name__ == "__main__":
    summary = asyncio.run(run(Path(sys.argv[1]).resolve()))
    text = json.dumps(summary, indent=2, sort_keys=True)
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(text + "\n")
    print(text)
