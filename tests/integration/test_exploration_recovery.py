"""Recovery regression tests using only a fictional lab."""

import asyncio
from contextlib import AsyncExitStack

from bugatlas.domain_intelligence import DomainMatch
from bugatlas.hypothesis_planner import _relation_candidates
from bugatlas.routine_workflow import offer_document, spec_from_offer
from bugatlas.sessions.models import Surface
from tests.integration.test_relation_review_fixes import DOMAINS, obs
from tests.integration.test_routine_stdio import connect
from tests.integration.test_routine_three_relational import START, _observation


def test_all_catalog_relations_round_trip_including_old_offers():
    universal = next(d for d in DOMAINS if d.id == "universal")
    tested = set()
    for domain in DOMAINS:
        labels = {e.id: e.label for e in domain.entities}
        for link in domain.relations:
            matches = (
                DomainMatch(universal, "universal", ()),
                DomainMatch(
                    domain.model_copy(update={"relations": [link]}), "declared", ()
                ),
            )
            readings = tuple(
                obs(
                    i,
                    labels[k] + " linked reference quantity 3",
                    target="sample",
                    component="form",
                    operation="update",
                    value=3,
                    state="changed",
                )
                for i, k in enumerate((link.a, link.b), 1)
            )
            (candidate,) = _relation_candidates(matches, readings, "sample")
            doc = offer_document(
                candidate,
                Surface(target="sample", component="form", operation="update"),
            )
            doc["candidate"].pop("requirement_ids", None)
            source = spec_from_offer(doc, "a" * 64, None).source
            key = f"relation:{domain.id}:{link.pattern}:{link.a}:{link.b}"
            assert source.knowledge_ids == (key,)
            tested.add(key)
    assert len(tested) == sum(len(d.relations) for d in DOMAINS) >= 68


def test_observed_link_supports_discovery_across_two_targets(tmp_path):
    async def run():
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path, "routine-3")
            sid = (await client.call("start_exploration", START))["session_id"]
            saved = await client.call(
                "explore_next",
                {
                    "session_id": sid,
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
                },
            )
            ids = saved["saved"]["ids"]
            outcome = {
                "discovery": {
                    "target": "Invoices",
                    "component": "data_table",
                    "operation": "filter",
                    "title": "Shared labels",
                    "expected": "Same status",
                    "expected_source": "Lab contract",
                    "observation_ids": [ids["inv"], ids["ord"]],
                },
                "outcome": "passed",
                "summary": "Draft labels agree",
                "variations": ["Compared drafts on both views"],
                "evidence": [{"ref": "ord.png", "shows": "Order status"}],
            }
            recorded = await client.call(
                "record_outcomes", {"session_id": sid, "outcomes": [outcome]}
            )
            assert recorded["recorded"][0]["evidence"] == "associated"
            report = await client.call("finish_exploration", {"session_id": sid})
            assert report["executed"] == 1 and report["evidence"]["associated"] == 1

    asyncio.run(run())


def test_mixed_batch_with_relation_survives_restart_and_replay(tmp_path):
    async def run():
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path, "routine-3")
            start = await client.call(
                "start_exploration",
                {
                    "objective": "Network firewall gateway subnet",
                    "environment": "Lab",
                    "domains": ["network"],
                    "plan": [
                        {
                            "target": "Rules",
                            "component": "data_table",
                            "operations": ["read"],
                        }
                    ],
                },
            )
            sid = start["session_id"]
            rows = [
                {
                    "target": "Rules",
                    "component": "data_table",
                    "operation": "read",
                    "text": text,
                    "source": source,
                    "entity": entity,
                    "attribute": attr,
                    "evidence": [f"view{i}.png"],
                }
                for i, (text, source, entity, attr) in enumerate(
                    [
                        (
                            "Risco da regra de firewall não calculado sem parâmetros",
                            "requirement",
                            "rule",
                            "risk",
                        ),
                        (
                            "Firewall rule references schedule with NAT gateway IP address",
                            "observed",
                            "rule",
                            "schedule",
                        ),
                        ("Schedule list shows period P", "observed", "period", "name"),
                        ("Risco médio no formulário vazio", "observed", "rule", "risk"),
                    ]
                )
            ]
            result = await client.call(
                "explore_next", {"session_id": sid, "observations": rows, "limit": 5}
            )
            relation = next(
                c for c in result["candidates"] if "Orphan reference" in c["title"]
            )
            assert "risco" not in relation["check"].lower()
            detail = await client.call(
                "explore_next", {"session_id": sid, "detail": relation["id"]}
            )
            assert "risco" not in detail["detail"]["oracle"].lower()
            other = next(c for c in result["candidates"] if c["id"] != relation["id"])
            payload = {
                "session_id": sid,
                "outcomes": [
                    {
                        "candidate": relation["id"],
                        "outcome": "suspected_defect",
                        "summary": "Unresolved reference",
                        "confidence": "medium",
                        "evidence": [{"ref": "view1.png", "shows": "Reference label"}],
                        "finding": {
                            "title": "Missing linked record",
                            "steps": ["Compare references"],
                            "confidence_rationale": "One occurrence",
                        },
                    },
                    {
                        "candidate": other["id"],
                        "outcome": "inconclusive",
                        "summary": "Need another reading",
                    },
                ],
            }
        async with AsyncExitStack() as stack:
            client = await connect(stack, tmp_path, "routine-3")
            result = await client.call("record_outcomes", payload)
            assert len(result["recorded"]) == 2
            assert (await client.call("record_outcomes", payload))["replayed"]
            report = await client.call("finish_exploration", {"session_id": sid})
            assert report["executed"] == 2 and len(report["findings"]) == 1

    asyncio.run(run())
