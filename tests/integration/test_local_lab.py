"""Controlled local lab: correct controls, defect variants, and HTTP outcomes."""

from __future__ import annotations

import json
import threading
from http.client import HTTPConnection
from pathlib import Path
from urllib.request import urlopen

import pytest

from evaluation.local_lab.server import HOST, serve

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def lab() -> str:
    server = serve(0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    assert host == HOST
    try:
        yield f"http://{HOST}:{port}"
    finally:
        server.shutdown()
        thread.join(timeout=5)


def request(base: str, method: str, path: str) -> tuple[int, object]:
    parsed = base.removeprefix("http://")
    host, port = parsed.split(":")
    connection = HTTPConnection(host, int(port), timeout=5)
    connection.request(method, path)
    response = connection.getresponse()
    raw = response.read()
    connection.close()
    payload: object
    if not raw:
        payload = None
    else:
        try:
            payload = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            payload = raw.decode("utf-8")
    return response.status, payload


def test_lab_binds_loopback_and_resets(lab: str) -> None:
    status, page = request(lab, "GET", "/")
    assert status == 200
    assert "Synthetic loopback fixture" in str(page)
    request(lab, "POST", "/api/save?mode=http204")
    status, record = request(lab, "GET", "/api/records/r1")
    assert status == 200
    assert record["note"] == "saved"
    request(lab, "POST", "/api/reset")
    _, restored = request(lab, "GET", "/api/records/r1")
    assert restored["note"] == "one"


def test_form_reuse_control_and_defect(lab: str) -> None:
    _, correct = request(lab, "GET", "/api/records/r2?reuse=0")
    _, defect = request(lab, "GET", "/api/records/r2?reuse=1")
    assert correct["note"] == "two"
    assert defect["note"] == "one"


def test_dependent_field_control_and_defect(lab: str) -> None:
    request(lab, "POST", "/api/reset")
    _, correct = request(lab, "POST", "/api/depend?defect=0")
    request(lab, "POST", "/api/reset")
    _, defect = request(lab, "POST", "/api/depend?defect=1")
    assert correct["child"] == "c2"
    assert defect["child"] == "c1"


def test_reorder_and_middle_row(lab: str) -> None:
    _, correct = request(lab, "POST", "/api/reorder?defect=0")
    _, defect = request(lab, "POST", "/api/reorder?defect=1")
    assert correct["visible"] == correct["affected"]
    assert defect["visible"] != defect["affected"]
    request(lab, "POST", "/api/reset")
    _, kept = request(lab, "POST", "/api/rows/remove-middle?defect=0")
    request(lab, "POST", "/api/reset")
    _, shifted = request(lab, "POST", "/api/rows/remove-middle?defect=1")
    assert [row["value"] for row in kept["rows"]] == ["A1", "C3"]
    assert shifted["rows"][1]["value"] == "B2"


def test_autosave_optimistic_and_stale(lab: str) -> None:
    _, correct = request(lab, "POST", "/api/autosave?defect=0")
    request(lab, "POST", "/api/reset")
    _, defect = request(lab, "POST", "/api/autosave?defect=1")
    assert correct["saved_title"] == "Second"
    assert defect["saved_title"] == "First"
    _, shown = request(lab, "POST", "/api/toggle?defect=1")
    _, state = request(lab, "GET", "/api/state")
    assert shown["visible"] is True
    assert shown["saved"] is False
    assert state["toggle"] is False
    _, newer = request(lab, "POST", "/api/stale?defect=0")
    request(lab, "POST", "/api/reset")
    _, older = request(lab, "POST", "/api/stale?defect=1")
    assert newer["title"] == "Newer"
    assert older["title"] == "Older"


def test_http_outcomes_and_expected_validation(lab: str) -> None:
    status, body = request(lab, "POST", "/api/save?mode=http500")
    assert status == 500
    assert body["error"] == "write failed"
    status, body = request(lab, "POST", "/api/save?mode=http200err")
    assert status == 200
    assert body["ok"] is False
    status, _ = request(lab, "POST", "/api/save?mode=http204")
    assert status == 204
    _, record = request(lab, "GET", "/api/records/r1")
    assert record["note"] == "saved"
    status, body = request(lab, "POST", "/api/save?mode=validate")
    assert status == 422
    assert "required" in body["error"]
    status, job = request(lab, "POST", "/api/jobs")
    assert status == 202
    assert job["state"] == "pending"
    request(lab, "POST", "/api/jobs/complete")
    _, done = request(lab, "GET", "/api/jobs")
    assert done["state"] == "done"


def test_bulk_cascade_and_pages(lab: str) -> None:
    _, correct = request(lab, "POST", "/api/bulk?defect=0")
    request(lab, "POST", "/api/reset")
    _, defect = request(lab, "POST", "/api/bulk?defect=1")
    assert correct["failed"] == []
    assert defect["reported"] == "all saved"
    assert defect["failed"] == ["r2"]
    request(lab, "POST", "/api/reset")
    _, kept = request(lab, "POST", "/api/cascade?defect=0")
    request(lab, "POST", "/api/reset")
    _, reopened = request(lab, "POST", "/api/cascade?defect=1")
    assert kept["children"]["k1"]["state"] == "closed"
    assert reopened["children"]["k1"]["state"] == "open"
    html = (
        urlopen(lab + "/app?scenario=dialog&variant=defect", timeout=5).read().decode()
    )
    assert "parent-draft" in html
    assert "nested-dialog" in html
    kept = (
        urlopen(lab + "/app?scenario=dialog&variant=correct", timeout=5).read().decode()
    )
    assert "parent draft kept" in kept
    noise = (
        urlopen(lab + "/app?scenario=console-noise&variant=correct", timeout=5)
        .read()
        .decode()
    )
    assert "unrelated widget warning" in noise
    fail = (
        urlopen(lab + "/app?scenario=console-fail&variant=defect", timeout=5)
        .read()
        .decode()
    )
    assert "save handler failed" in fail


def test_catalog_does_not_name_the_lab() -> None:
    catalog = "\n".join(
        path.read_text(encoding="utf-8")
        for path in (ROOT / "knowledge").rglob("*.yaml")
    ).lower()
    for needle in (
        "local-lab",
        "evaluation/local-lab",
        "variant=defect",
        "127.0.0.1:8765",
    ):
        assert needle not in catalog
