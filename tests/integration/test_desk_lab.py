"""TASK-083: the server-rendered lab keeps its rules and variants on the server."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from evaluation.local_lab.desk_app import MECHANISMS, Desk, Pages, assign

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / "evaluation/task083/blind/budget_hook.py"


def pages(choice: str) -> tuple[Desk, Pages]:
    desk = Desk(dict.fromkeys(MECHANISMS, choice))
    return desk, Pages(desk)


def form(**values: str) -> dict[str, list[str]]:
    return {key: [value] for key, value in values.items()}


@pytest.mark.parametrize("choice", ["correct", "faulty"])
def test_no_page_carries_script_or_names_the_variant(choice):
    _, view = pages(choice)
    for path in (
        "/",
        "/visitantes",
        "/visitantes/101",
        "/emprestimos",
        "/salas",
        "/faturas",
        "/faturas/F2",
        "/exportacoes",
        "/avisos",
    ):
        status, body = view.get(path, {})
        assert status == 200
        lowered = body.lower()
        for word in ("<script", "<!--", "faulty", "correct", "bugatlas", "variant"):
            assert word not in lowered, (path, word)


def test_both_variants_look_the_same_until_a_sequence_is_performed():
    (_, good), (_, bad) = pages("correct"), pages("faulty")
    for path in ("/visitantes", "/emprestimos", "/salas", "/faturas"):
        assert good.get(path, {}) == bad.get(path, {})


def test_phone_is_confirmed_but_lost_only_when_the_department_changes():
    for choice, expected in (("correct", "555-9"), ("faulty", "555-0101")):
        desk, view = pages(choice)
        sent = form(name="Ana Prado", host="Oficina", phone="555-9")
        assert view.post("/visitantes/101", sent)[1].endswith("msg=salvo")
        assert desk.data["visitors"]["101"]["phone"] == expected
        same = form(name="Caio Nunes", host="Financeiro", phone="555-8")
        view.post("/visitantes/102", same)
        assert desk.data["visitors"]["102"]["phone"] == "555-8"


def test_hidden_selection_survives_the_filter_only_when_faulty():
    for choice, count in (("correct", 1), ("faulty", 3)):
        _, view = pages(choice)
        view.post("/emprestimos/selecionar", {"pick": ["E1", "E3"]})
        view.post("/emprestimos/filtrar", form(status="Atrasado"))
        sent = {"pick": ["E2"], "go": ["devolver"]}
        assert f"Marcar {count} " in view.post("/emprestimos/selecionar", sent)[1]


def test_surrounding_booking_and_removed_discount():
    for choice, status in (("correct", 422), ("faulty", 303)):
        _, view = pages(choice)
        around = form(room="Azul", start="9", end="13")
        assert view.post("/salas", around)[0] == status
        inside = form(room="Azul", start="10", end="11")
        assert view.post("/salas", inside)[0] == 422
        after = form(room="Azul", start="14", end="15")
        assert view.post("/salas", after)[0] == 303
    for choice, total in (("correct", 100), ("faulty", 90)):
        desk, view = pages(choice)
        view.post("/faturas/F2", form(discount="0"))
        assert desk.data["invoices"]["F2"]["total"] == total


def test_export_is_accepted_pending_and_validated():
    _, view = pages("faulty")
    assert view.post("/exportacoes", form(name=""))[0] == 422
    status, body = view.post("/exportacoes", form(name="Mensal"))
    assert status == 202 and "Em processamento" in body


def test_reset_restores_the_state_digest_and_assignments_are_mixed():
    desk, view = pages("correct")
    start = desk.digest()
    view.post("/faturas/F1", form(discount="5"))
    assert desk.digest() != start
    desk.reset()
    assert desk.digest() == start
    for seed in range(20):
        assert set(assign(seed).values()) == {"correct", "faulty"}


def hook(log: Path, tool: str, limit: int = 2, **value: str) -> dict:
    done = subprocess.run(
        [sys.executable, str(HOOK), str(log), str(limit), "http://127.0.0.1:1"],
        input=json.dumps({"tool_name": tool, "tool_input": value}),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(done.stdout)["hookSpecificOutput"] if done.stdout else {}


def test_budget_hook_counts_calls_and_denies_the_rest(tmp_path):
    log = tmp_path / "browser.jsonl"
    click = "mcp__playwright__browser_click"
    assert hook(log, "mcp__bugatlas__explore_next") == {}
    assert not log.exists() or log.read_text() == ""
    assert hook(log, click) == {}
    assert hook(log, click) == {}
    assert hook(log, click)["permissionDecision"] == "deny"
    assert [json.loads(x)["denied"] for x in log.read_text().splitlines()] == [
        False,
        False,
        True,
    ]


@pytest.mark.parametrize(
    ("tool", "value"),
    [
        ("browser_evaluate", {}),
        ("browser_run_code", {}),
        ("browser_navigate", {"url": "view-source:http://127.0.0.1:1/"}),
        ("browser_navigate", {"url": "http://127.0.0.1:12/state"}),
    ],
)
def test_budget_hook_keeps_the_explorer_on_the_interface(tmp_path, tool, value):
    denied = hook(tmp_path / "b.jsonl", "mcp__playwright__" + tool, **value)
    assert denied["permissionDecision"] == "deny"
