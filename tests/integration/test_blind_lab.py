"""Blind lab (TASK-080B): manifest separation, no answer key on the app port,
loopback binding, reset and the server-side halves of the six mechanisms.

Browser flows are in evaluation/local_lab/browser/blind-lab.cjs.
"""

from __future__ import annotations

import json
import re
import threading
import time
from collections.abc import Iterator
from http.client import HTTPConnection

import pytest

from evaluation.local_lab import blind_app
from evaluation.local_lab.blind_app import HOST, MECHANISMS, start

LEAKS = re.compile(
    r"\b(defect|faulty|variant|scenario|bugatlas|mechanism|manifest|expected|correct)\b",
    re.IGNORECASE,
)


def call(url: str, method: str, path: str, body: object = None) -> tuple[int, object]:
    host, port = url.removeprefix("http://").split(":")
    connection = HTTPConnection(host, int(port), timeout=10)
    raw = None if body is None else json.dumps(body)
    connection.request(
        method, path, body=raw, headers={"Content-Type": "application/json"}
    )
    response = connection.getresponse()
    data = response.read().decode("utf-8")
    connection.close()
    try:
        return response.status, json.loads(data) if data else None
    except json.JSONDecodeError:
        return response.status, data


def manifest(choice: str) -> dict[str, str]:
    return dict.fromkeys(MECHANISMS, choice)


@pytest.fixture(params=["correct", "faulty"])
def lab(request: pytest.FixtureRequest) -> Iterator[blind_app.Running]:
    running = start(manifest(request.param))
    try:
        yield running
    finally:
        running.close()


def test_binds_loopback_only(lab: blind_app.Running) -> None:
    assert lab.app.server_address[0] == HOST
    assert lab.control.server_address[0] == HOST
    assert lab.app.server_address[1] != lab.control.server_address[1]


def test_app_port_reveals_no_answer_key(lab: blind_app.Running) -> None:
    status, html = call(lab.app_url, "GET", "/")
    assert status == 200
    assert not LEAKS.search(str(html))
    for path in ("/api/contacts", "/api/quotes/Q-100", "/api/profile", "/api/items",
                 "/api/settings", "/api/suppliers", "/api/categories"):  # fmt: skip
        assert not LEAKS.search(json.dumps(call(lab.app_url, "GET", path)[1])), path
    for path in (
        "/reset",
        "/shutdown",
        "/health",
        "/api/reset",
        "/api/state",
        "/manifest",
    ):
        assert call(lab.app_url, "POST", path)[0] == 404, path
        assert call(lab.app_url, "GET", path)[0] == 404, path


def test_control_port_never_reports_configuration(lab: blind_app.Running) -> None:
    assert call(lab.control_url, "GET", "/health") == (200, {"ok": True})
    for path in ("/manifest", "/config", "/"):
        assert call(lab.control_url, "GET", path)[0] == 404


def test_responses_have_the_same_shape_in_both_configurations() -> None:
    pages = []
    for choice in ("correct", "faulty"):
        running = start(manifest(choice))
        try:
            pages.append(
                {
                    path: call(running.app_url, "GET", path)
                    for path in ("/api/contacts", "/api/profile", "/api/items")
                }
            )
        finally:
            running.close()
    assert pages[0] == pages[1]


def test_reset_restores_seed_and_isolates_runs(lab: blind_app.Running) -> None:
    call(lab.app_url, "PUT", "/api/contacts/ct-2", {"notes": "residue"})
    call(lab.app_url, "PUT", "/api/quotes/Q-100", {"lines": ["x"]})
    assert call(lab.control_url, "POST", "/reset") == (200, {"ok": True})
    contacts = call(lab.app_url, "GET", "/api/contacts")[1]
    assert contacts[1]["notes"] == ""  # type: ignore[index]
    assert call(lab.app_url, "GET", "/api/quotes/Q-100")[1]["lines"] == []  # type: ignore[index]


def test_false_success_fixture_fails_the_write(lab: blind_app.Running) -> None:
    status, body = call(
        lab.app_url, "PUT", "/api/items/it-3", {"name": "Legacy bracket", "quantity": 9}
    )
    assert (status, body) == (500, {"error": "write failed"})
    items = call(lab.app_url, "GET", "/api/items")[1]
    assert items[2]["quantity"] == 7  # type: ignore[index]
    assert (
        call(
            lab.app_url, "PUT", "/api/items/it-1", {"name": "Hex bolt", "quantity": 41}
        )[0]
        == 200
    )


def test_functional_error_arrives_with_http_200(lab: blind_app.Running) -> None:
    status, body = call(
        lab.app_url, "PUT", "/api/settings", {"support_email": "x@elsewhere.example"}
    )
    assert status == 200
    assert body == {"ok": False, "error": "Support email must use the company domain"}
    assert (
        call(lab.app_url, "GET", "/api/settings")[1]["support_email"]
        == "help@orchard.test"
    )  # type: ignore[index]


def overlapping_autosaves(url: str) -> dict[str, object]:
    first = {
        "display_name": "New name",
        "title": "Analyst",
        "phone": "555-0100",
        "revision": 1,
    }
    second = {**first, "title": "Lead analyst", "revision": 2}
    slow = threading.Thread(target=call, args=(url, "PUT", "/api/profile", first))
    slow.start()
    time.sleep(0.3)  # the first save is still inside its fixed 1.5 s processing
    call(url, "PUT", "/api/profile", second)
    slow.join(timeout=10)
    return call(url, "GET", "/api/profile")[1]  # type: ignore[return-value]


def test_autosave_keeps_newer_edit_only_when_correct() -> None:
    for choice, title in (("correct", "Lead analyst"), ("faulty", "Analyst")):
        running = start(manifest(choice))
        try:
            profile = overlapping_autosaves(running.app_url)
        finally:
            running.close()
        assert profile["display_name"] == "New name"
        assert profile["title"] == title, choice


def test_page_scripts_differ_only_in_implementation() -> None:
    correct = blind_app.page(manifest("correct")).decode()
    faulty = blind_app.page(manifest("faulty")).decode()
    assert correct != faulty
    assert "contact.notes || ''" in correct
    assert "if (contact.notes)" in faulty


def test_manifest_validation_and_seeded_assignment(tmp_path) -> None:  # type: ignore[no-untyped-def]
    assert (
        blind_app.load_manifest({"mechanisms": {"quotes": "faulty"}})["quotes"]
        == "faulty"
    )
    assert blind_app.load_manifest({})["contacts"] == "correct"
    with pytest.raises(ValueError):
        blind_app.load_manifest({"contacts": "broken"})
    assert blind_app.seeded_manifest(7) == blind_app.seeded_manifest(7)
    assert set(blind_app.seeded_manifest(7)) == set(MECHANISMS)


def test_shutdown_via_control(lab: blind_app.Running) -> None:
    assert call(lab.control_url, "POST", "/shutdown") == (200, {"ok": True})
    assert lab.stop.wait(timeout=5)
