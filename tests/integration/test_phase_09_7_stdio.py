"""Fictional Phase 09.7 acceptance and paired STDIO evidence."""

import asyncio
import hashlib
import json
import sys
from collections import Counter
from datetime import timedelta
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from jsonschema import Draft202012Validator
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "evaluation/phase-09-7/fixtures.json"
BOOT = "import sys; from bugatlas.cli import main; sys.exit(main())"


def server(root, data):
    return StdioServerParameters(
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


class Calls:
    def __init__(self, session, schemas):
        self.session = session
        self.schemas = schemas
        self.trace = []

    async def call(self, name, request, *, error=False, envelope=True):
        args = {"request": request} if envelope else request
        schema = self.schemas[name]
        if not error:
            Draft202012Validator(schema.inputSchema).validate(args)
        start = perf_counter()
        response = await self.session.call_tool(name, args)
        ms = (perf_counter() - start) * 1000
        payload = response.model_dump(mode="json", exclude_none=True)
        self.trace.append(
            {"tool": name, "arguments": args, "result": payload, "ms": round(ms, 3)}
        )
        assert response.isError == error, response.content
        if error:
            return json.loads(response.content[0].text)
        content = response.structuredContent
        assert content is not None, response
        Draft202012Validator(schema.outputSchema).validate(content)
        return content


def fixture_scope(case):
    targets = [
        {
            "label": "Fictional atlas",
            "components": case["components"],
            "operations": case["operations"],
        }
    ]
    if case.get("second_target"):
        targets.append(
            {
                "label": "Independent list",
                "components": ["table"],
                "operations": ["read"],
            }
        )
    return {
        "environment": "Fictional fixtures",
        "statement": "Use authorized synthetic fixtures.",
        "targets": targets,
    }


async def exercise(root, data, *, baseline=False, comparison=False):
    metrics = Counter()
    latencies = []
    retrieval_latencies = []
    async with (
        stdio_client(server(root, data)) as (read, write),
        ClientSession(
            read, write, read_timeout_seconds=timedelta(seconds=25)
        ) as client,
    ):
        await client.initialize()
        schemas = {item.name: item for item in (await client.list_tools()).tools}
        calls = Calls(client, schemas)
        atlas = "Fictional atlas"
        for case in json.loads(FIXTURES.read_text(encoding="utf-8")):
            label = case["case"]
            observations = [
                {"target": atlas, "kind": "operation", **item}
                for item in case["observations"]
            ]
            if not observations:
                observations = []
            start = await calls.call(
                "start_exploration",
                {
                    "objective": f"Explore fictional {label} behavior",
                    "request_id": f"fixture-{label}",
                    "scope": fixture_scope(case),
                },
            )
            request = {
                "session_id": start["session_id"],
                "register_candidates": False,
                "response_profile": "compact",
                "remaining_budget": 5,
            }
            if case.get("incremental"):
                earlier = await calls.call("explore_next", request)
                assert not earlier["candidates"], earlier
            if observations:
                request.update(
                    observations={"observations": observations},
                    expected_revision=start["revision"],
                    request_id=f"fixture-observations-{label}",
                )
            answer = await calls.call("explore_next", request)
            latencies.append(calls.trace[-1]["ms"])
            if comparison:
                await calls.call(
                    "search_bug_patterns",
                    {
                        "query": {
                            "components": case["components"],
                            "operations": case["operations"],
                            "limit": 3,
                        }
                    },
                    envelope=False,
                )
                retrieval_latencies.append(calls.trace[-1]["ms"])
            candidates = answer["candidates"]
            direct = [
                item
                for item in candidates
                if item.get("pattern_ids") and not item.get("rule_id")
            ]
            sources = {pattern for item in direct for pattern in item["pattern_ids"]}
            metrics["fixtures"] += 1
            metrics["candidates"] += len(candidates)
            metrics["direct_recommendations"] += len(direct)
            metrics["relevant_direct_recommendations"] += len(
                sources.intersection(case["expected"])
            )
            metrics["empty"] += not candidates
            metrics["explained_empty"] += bool(
                not candidates and answer.get("planning_diagnostics")
            )
            metrics["unexpected_direct_patterns"] += len(
                sources - set(case["expected"])
            )
            metrics["exact_duplicate_ids"] += len(candidates) - len(
                {item["id"] for item in candidates}
            )
            if case.get("relationship"):
                relationship_sources = [
                    item
                    for item in candidates
                    if item.get("origin") in {"relationship", "invariant"}
                ]
                metrics["overlapping_parent_child_suggestions"] += max(
                    0, len(relationship_sources) - 1
                )
            metrics["incompatible_shortlists"] += bool(case.get("empty") and candidates)
            if baseline:
                continue
            assert set(case["expected"]) <= sources, (label, answer)
            if case.get("empty"):
                assert not candidates, answer
                assert case["empty"] in answer["planning_diagnostics"], answer
            if case.get("relationship"):
                assert any(
                    item["origin"] in {"relationship", "invariant"}
                    for item in candidates
                )
            if case.get("second_target") and not comparison:
                detail = await calls.call(
                    "explore_next",
                    {
                        "session_id": start["session_id"],
                        "detail_candidate_id": direct[0]["id"],
                    },
                )
                target = (
                    "target_"
                    + hashlib.sha256(
                        atlas.casefold().replace(" ", "_").encode()
                    ).hexdigest()[:12]
                )
                assert detail["detail"]["target_id"] == target
        restricted = {
            "objective": "Check fictional lens ordering",
            "request_id": "restricted-run",
            "scope": {
                **fixture_scope({"components": ["table"], "operations": ["sort"]}),
                "statement": "Read-only functional testing.",
            },
        }
        await calls.call("start_exploration", restricted, error=baseline)
        metrics["restricted_initialization_failures"] += baseline
        workflow_start = len(calls.trace)
        workflow_metrics, finished_session = await outcome_workflow(
            calls, baseline=baseline, comparison=comparison
        )
        metrics.update(workflow_metrics)
        workflow_trace = calls.trace[workflow_start:]
        trace = calls.trace
    if not baseline or comparison:
        async with (
            stdio_client(server(root, data)) as (read, write),
            ClientSession(
                read, write, read_timeout_seconds=timedelta(seconds=25)
            ) as client,
        ):
            await client.initialize()
            calls = Calls(
                client,
                {item.name: item for item in (await client.list_tools()).tools},
            )
            resumed = await calls.call(
                "start_exploration",
                {"mode": "resume", "resume_session_id": finished_session},
            )
            assert resumed["resumed"] and resumed["status"] == "completed"
            workflow_trace.extend(calls.trace)
            trace.extend(calls.trace)

    size = lambda value: len(
        json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()
    )
    return {
        "metrics": {
            **metrics,
            "calls": len(trace),
            "request_argument_bytes": sum(size(item["arguments"]) for item in trace),
            "sdk_result_bytes": sum(size(item["result"]) for item in trace),
            "median_observation_and_planning_round_trip_ms": median(latencies),
            "median_retrieval_round_trip_ms": median(retrieval_latencies)
            if retrieval_latencies
            else None,
            "matched_workflow_calls": len(workflow_trace),
            "matched_workflow_request_bytes": sum(
                size(item["arguments"]) for item in workflow_trace
            ),
            "matched_workflow_result_bytes": sum(
                size(item["result"]) for item in workflow_trace
            ),
        },
        "trace": trace,
    }


async def outcome_workflow(calls, *, baseline, comparison):
    case = {"components": ["table"], "operations": ["sort"]}
    start = await calls.call(
        "start_exploration",
        {
            "objective": "Explore fictional lens ordering",
            "request_id": "workflow",
            "scope": fixture_scope(case),
        },
    )
    session_id = start["session_id"]
    if not comparison:
        inventory = await calls.call(
            "get_exploration_coverage", {"session_id": session_id}, envelope=False
        )
        assert inventory["dimensions"]["identified_feature"]["numerator"] == 1
        assert inventory["dimensions"]["observed_feature"]["numerator"] == 0
        bad_observation = await calls.call(
            "explore_next",
            {
                "session_id": session_id,
                "expected_revision": start["revision"],
                "request_id": "bad-observation-field",
                "observations": {
                    "observations": [
                        {
                            "subject": "Fictional capability",
                            "kind": "feature",
                            "capability_status": ["observed"],
                        }
                    ]
                },
            },
            error=True,
        )
        assert any(
            item["field"] == "request.observations.observations.0.capability_status"
            for item in bad_observation["details"]
        )
    plan = await calls.call(
        "explore_next",
        {
            "session_id": session_id,
            "expected_revision": start["revision"],
            "request_id": "workflow-observation",
            "register_candidates": not comparison,
            "response_profile": "compact",
            "observations": {
                "observations": [
                    {
                        "kind": "operation",
                        "target": "Fictional atlas",
                        "component": "table",
                        "operation": "sort",
                        "subject": "Compared ascending and descending synthetic lenses",
                        "evidence": ["lens-sequence"],
                    }
                ]
            },
        },
    )
    observation_id = plan["observation_references"][0]["id"]
    discovery = {
        "observation_ids": [observation_id],
        "observed_inconsistency": "Equal ratings reverse their visible secondary order.",
        "expected_behavior": "Documented stable sort retains the secondary order for equal ratings.",
        "expected_source": "Fictional lens sorting policy",
        "actual_behavior": "Equal ratings appeared in reversed secondary order.",
        "evidence": ["lens-sequence"],
        "confidence": "low",
        "uncertainty": "The underlying source order was unavailable.",
        "reproduction": "Toggle the rating header twice and compare equal rows.",
    }
    revision = plan["revision"]
    administrative_calls = 0
    if baseline:
        registered = await calls.call(
            "explore_next",
            {
                "session_id": session_id,
                "expected_revision": revision,
                "request_id": "workflow-register",
                "discovery": {
                    **discovery,
                    "target": "Fictional atlas",
                    "component": "table",
                    "operation": "sort",
                },
            },
        )
        revision = registered["revision"]
        identity = {"investigation_id": registered["discovery_investigation_id"]}
        administrative_calls += 1
    else:
        if not comparison:
            assert any(item["outcome_eligible"] for item in plan["candidates"])
        identity = {"completed_discovery": discovery}
    report = {
        **identity,
        "outcome": "inconclusive",
        "observations": ["Reported order differed, but the source order is unknown."],
        "executed_variations": ["Toggle rating twice"],
        "interactions": 2,
    }
    request = {
        "session_id": session_id,
        "expected_revision": revision,
        "request_id": "workflow-outcomes",
    }
    if not baseline and not comparison:
        bad = await calls.call(
            "record_outcomes",
            {
                **request,
                "outcomes": [
                    report,
                    {
                        **report,
                        "completed_discovery": None,
                        "investigation_id": "INV-" + "0" * 32,
                    },
                ],
            },
            error=True,
        )
        assert bad["details"][0]["field"] == "request.outcomes.1.investigation_id"
        coverage = await calls.call(
            "get_exploration_coverage", {"session_id": session_id}, envelope=False
        )
        assert revision == coverage["session_revision"]
        assert coverage["dimensions"]["observed_feature"]["numerator"] == 1
        for item in plan["candidates"]:
            if item["outcome_eligible"]:
                request["outcomes"] = [
                    {
                        "investigation_id": item["investigation_id"],
                        "outcome": "passed",
                        "observations": [
                            "Both directions respected the documented null policy."
                        ],
                    },
                    report,
                ]
                break
    request.setdefault("outcomes", [report])
    receipt = await calls.call("record_outcomes", request)
    administrative_calls += 1
    if not baseline and not comparison:
        assert receipt == await calls.call("record_outcomes", request)
        assert receipt["recorded"] == 2 and len(receipt["investigation_ids"]) == 2
    final = await calls.call(
        "finish_exploration",
        {
            "session_id": session_id,
            "expected_revision": receipt["revision"],
            "request_id": "workflow-finish",
            "rationale": "Fictional sorting observation recorded.",
            "acknowledge_unresolved": True,
        },
    )
    assert final["status"] == "completed", final
    return {"manual_registration_and_outcome_calls": administrative_calls}, session_id


def test_phase_09_7_workflows(tmp_path):
    asyncio.run(exercise(ROOT, tmp_path))


if __name__ == "__main__":
    baseline_root, result_path = map(Path, sys.argv[1:])
    with (
        TemporaryDirectory(prefix="bugatlas-097-baseline-") as old,
        TemporaryDirectory(prefix="bugatlas-097-corrected-") as new,
    ):
        results = {
            "baseline": asyncio.run(
                exercise(baseline_root, Path(old), baseline=True, comparison=True)
            ),
            "corrected": asyncio.run(exercise(ROOT, Path(new), comparison=True)),
        }
        for result in results.values():
            for item in result["trace"]:
                if item["result"].get("structuredContent") is not None:
                    item["result"].pop("content", None)
        result_path.write_text(
            json.dumps(results, ensure_ascii=False, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )
