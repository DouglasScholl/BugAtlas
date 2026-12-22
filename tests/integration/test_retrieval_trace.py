"""TASK-082: the off-by-default retrieval trace and the offer's short basis.

The trace explains why an offer was shown (or cut) without changing any
response; the basis tells the agent where an offer comes from and which saved
fact it starts from, inside the historical candidate and shortlist ceilings.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from bugatlas import retrieval_trace
from evaluation.task082 import pilot07a

ROOT = Path(__file__).resolve().parents[2]


def replay(tmp_path: Path) -> list[dict]:
    return asyncio.run(
        pilot07a.run_memory(ROOT, tmp_path, pilot07a.TRAILS["historical"]())
    )


def by_step(log: list[dict]) -> dict[str, dict]:
    return {row["n"]: row for row in log}


@pytest.fixture
def sink():
    retrieval_trace.SINK = []
    try:
        yield retrieval_trace.SINK
    finally:
        retrieval_trace.SINK = None


def test_trace_is_off_by_default_and_changes_no_response(tmp_path, monkeypatch, sink):
    traced = replay(tmp_path / "on")
    assert sink, "the trace recorded the queries"
    retrieval_trace.SINK = None
    monkeypatch.delenv(retrieval_trace.ENV, raising=False)
    assert not retrieval_trace.enabled()
    plain = replay(tmp_path / "off")
    # Same calls, same bytes: the trace adds nothing to any response.
    assert [row["bytes"] for row in traced] == [row["bytes"] for row in plain]
    assert all("trace" not in row for row in plain)


def test_trace_file_is_written_only_when_asked(tmp_path, monkeypatch):
    path = tmp_path / "trace.jsonl"
    monkeypatch.setenv(retrieval_trace.ENV, str(path))
    replay(tmp_path / "data")
    records = [json.loads(line) for line in path.read_text().splitlines()]
    assert records and {r["tool"] for r in records} == {"explore_next"}
    # IDs, sources, surfaces and reasons; observation text is never copied.
    text = path.read_text()
    assert "Pasting three addresses" not in text


def test_trace_explains_the_pasted_addresses_offer(tmp_path, sink):
    log = by_step(replay(tmp_path))
    shown = log["13"]["body"]["candidates"][0]
    record = log["13"]["trace"][0]
    stages = {event["event"]: event for event in record["events"]}
    ranked = stages["ranked"]["items"]
    first = ranked[0]
    # The pasted list is what the fact tells; that it holds addresses is no
    # reason to suggest an overlap check (TASK-083). The rest were cut by the
    # limit, none by bytes.
    assert first["id"] == shown["id"] and first["source"] == "catalog"
    assert first["knowledge"][0] == "INPUT-009"
    assert not any(k.startswith("NET-") for item in ranked for k in item["knowledge"])
    assert stages["shown"]["ids"] == [shown["id"]]
    assert stages["shown"]["cut_by_bytes"] == []
    assert len(stages["cut"]["limit"]) == len(ranked) - 1


def test_offer_names_origin_fact_and_readable_area(tmp_path):
    log = by_step(replay(tmp_path))
    offer = log["13"]["body"]["candidates"][0]
    # The fact quoted is the one that shows it, not the first one saved.
    assert offer["basis"].startswith('catalog INPUT-009; from: "Adding Bob@Example')
    assert offer["area"].startswith(pilot07a.LISTS + ":")
    assert "target_" not in json.dumps(offer)
    for row in log.values():
        for item in row["body"].get("candidates") or ():
            assert len(json.dumps(item, separators=(",", ":")).encode()) <= 450
