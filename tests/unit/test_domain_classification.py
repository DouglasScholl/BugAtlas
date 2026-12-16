"""Evidence-based classification and relation planning (TASK-071, fictional data)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from bugatlas.domain_classification import changes, classify_evidence
from bugatlas.hypothesis_planner import _relation_candidates
from bugatlas.knowledge.catalog import load_catalog

ROOT = Path(__file__).resolve().parents[2]
DOMAINS = load_catalog(ROOT / "knowledge").domains


def rec(ident: str, subject: str, detail: str = "", **extra: object) -> SimpleNamespace:
    fields = {
        "subject": subject,
        "detail": detail,
        "value": None,
        "state": None,
        "basis": None,
        "entity_id": None,
        "attribute": None,
        "target": "App",
        "component": "list",
        "operation": "read",
        "condition": None,
        "dimensions": (),
        "capability_status": None,
        "provenance": "observed",
    } | extra
    return SimpleNamespace(
        id=ident,
        observation=SimpleNamespace(**fields),
        created_revision=1,
        updated_revision=1,
    )


def labels(result: Any) -> dict[str, str]:
    return {
        m.domain.id: m.origin
        for m in result.matches
        if m.origin in {"declared", "inferred"}
    }


def test_one_isolated_word_never_classifies() -> None:
    result = classify_evidence(
        [], (), DOMAINS, [rec("O1", "There is a user and a rule")]
    )
    assert result.insufficient and labels(result) == {}
    assert result.reason


def test_nothing_recorded_is_insufficient_not_a_guess() -> None:
    result = classify_evidence([], (), DOMAINS, [])
    assert result.insufficient and result.reason == "nothing recorded yet"


@pytest.mark.parametrize(
    ("expected", "notes"),
    [
        (
            "email_collaboration",
            [
                "Mailboxes belong to users",
                "Domain example.test shows DKIM selector configured",
                "Chat channels list",
            ],
        ),
        (
            "project_management",
            [
                "Projects board lists tasks with owners",
                "Sprint backlog moves tasks between statuses",
            ],
        ),
        (
            "crm_erp",
            [
                "Customers place sales orders",
                "Invoices and payments exist for each sales order",
                "Stock levels per warehouse",
            ],
        ),
    ],
)
def test_examples_are_classified_with_their_evidence(
    expected: str, notes: list[str]
) -> None:
    records = [rec(f"O{i}", text) for i, text in enumerate(notes)]
    result = classify_evidence([], (), DOMAINS, records)
    match = next(m for m in result.matches if m.domain.id == expected)
    assert match.origin == "inferred"
    assert match.evidence and all(e.records for e in match.evidence)
    assert match.confidence in {"moderate", "strong"}
    assert "inferred" in match.label() and expected in match.label()


def test_hybrid_keeps_several_labels() -> None:
    notes = [
        "Projects board lists tasks with owners",
        "Sprint backlog moves tasks between statuses",
        "Mailboxes belong to users",
        "Domain example.test shows DKIM selector configured",
    ]
    result = classify_evidence(
        [], (), DOMAINS, [rec(f"O{i}", t) for i, t in enumerate(notes)]
    )
    assert {"project_management", "email_collaboration"} <= set(labels(result))


def test_declared_is_kept_but_unconfirmed_without_evidence() -> None:
    result = classify_evidence(
        [],
        ("Education", "Spaceship control"),
        DOMAINS,
        [rec("O1", "Mailboxes belong to users")],
    )
    education = next(m for m in result.matches if m.domain.id == "education")
    assert education.origin == "declared" and education.confidence == "unconfirmed"
    assert result.unknown == ("Spaceship control",)


def test_charter_alone_is_tentative_never_observed() -> None:
    frame = ["Projects with tasks, sprint backlog and owners"]
    result = classify_evidence(frame, (), DOMAINS, [rec("O1", "Settings page")])
    match = next(m for m in result.matches if m.domain.id == "project_management")
    assert match.confidence == "tentative"
    assert all(not e.records for e in match.evidence)


def test_new_observation_reevaluates_the_label() -> None:
    first = [rec("O1", "Projects overview page")]
    before = classify_evidence([], (), DOMAINS, first)
    after = classify_evidence(
        [], (), DOMAINS, [*first, rec("O2", "Sprint backlog and task owners")]
    )
    moved = changes(before, after)
    assert "project_management" in moved
    assert moved["project_management"][0] == "none"


def test_absent_or_out_of_scope_observations_are_not_evidence() -> None:
    notes = ["Mailboxes belong to users", "Domain shows DKIM selector configured"]
    records = [
        rec(f"O{i}", text, capability_status="absent") for i, text in enumerate(notes)
    ]
    assert classify_evidence([], (), DOMAINS, records).insufficient


def test_same_capability_under_other_names() -> None:
    notes = [
        "Caixas postais pertencem a usuarios",
        "Dominio com registro DNS DKIM verificado",
    ]
    result = classify_evidence(
        [], (), DOMAINS, [rec(f"O{i}", t) for i, t in enumerate(notes)]
    )
    assert "email_collaboration" in labels(result)


def test_mixed_vocabulary_without_structure_is_not_a_domain() -> None:
    result = classify_evidence(
        [],
        (),
        DOMAINS,
        [rec("O1", "The page has a user menu, a rule banner and a list")],
    )
    assert labels(result) == {}


def planned(
    notes: list[SimpleNamespace],
    *,
    vetoed: frozenset[str] = frozenset(),
    allowed: frozenset[str] | None = None,
) -> list[Any]:
    result = classify_evidence([], (), DOMAINS, notes)
    return _relation_candidates(
        result.matches, cast(Any, tuple(notes)), None, (), vetoed, allowed
    )


def test_dangling_reference_is_offered_only_with_both_entities_observed() -> None:
    both = [
        rec("O1", "Mailbox list shows owner column"),
        rec("O2", "User list shows 12 users"),
        rec("O3", "Domain example.test shows DKIM selector configured"),
    ]
    titles = [c.objective for c in planned(both)]
    assert any("Mailbox" in t and "User" in t for t in titles)
    only_one = [r for r in both if r.id != "O2"]
    assert not any("Mailbox → User" in c.objective for c in planned(only_one))


def test_requirement_dependent_relation_is_a_hypothesis_until_documented() -> None:
    notes = [
        rec("O1", "Invoice 77 bills 10 units", value="10"),
        rec("O2", "Delivery 77 delivered 8 units", value="8"),
        rec("O3", "Customers place sales orders and stock levels"),
    ]
    found = [c for c in planned(notes) if "invoice" in c.deduplication_context]
    assert found and all(c.state == "conditional" for c in found)
    assert all(
        "Record the documented requirement" in " ".join(c.prerequisites) for c in found
    )
    documented = [
        *notes,
        rec(
            "O4",
            "Invoice quantity must equal delivered quantity",
            provenance="stated_requirement",
            value="1",
        ),
    ]
    ready = [c for c in planned(documented) if "invoice" in c.deduplication_context]
    assert ready and any(c.state == "ready" for c in ready)


def test_relation_candidates_respect_vetoes_and_read_only_surfaces() -> None:
    notes = [
        rec("O1", "Customers place sales orders"),
        rec("O2", "Sales order 5 cancelled; invoice 5 still open", operation="update"),
        rec("O3", "Stock levels per warehouse"),
    ]
    assert any("cascade" in c.deduplication_context for c in planned(notes))
    vetoed = planned(notes, vetoed=frozenset({"cancel", "delete", "update"}))
    assert not any("cascade" in c.deduplication_context for c in vetoed)
    assert len({(c.deduplication_context, c.observation_ids) for c in vetoed}) == len(
        vetoed
    )
    for candidate in vetoed:
        text = " ".join(candidate.procedure).casefold()
        assert "cancel the" not in text and "delete the" not in text
        assert (
            "Classification does not authorize any operation."
            in candidate.authorization_constraints
        )


def test_relation_candidates_are_bounded_and_unique() -> None:
    notes = [
        rec(f"O{i}", text)
        for i, text in enumerate(
            [
                "Customers place sales orders",
                "Invoices and payments for each sales order",
                "Stock levels per warehouse and deliveries",
                "Mailboxes belong to users",
                "Domain shows DKIM selector",
            ]
        )
    ]
    found = planned(notes)
    assert len(found) <= 3
    assert len({c.fact_key for c in found}) == len(found)
