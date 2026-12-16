"""Rules whose declared conditions do not hold are not ready (TASK-069 review)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from bugatlas.domain_intelligence import judge
from bugatlas.evidence_quality import assess
from bugatlas.knowledge.catalog import load_catalog

ROOT = Path(__file__).resolve().parents[2]


def rule(rule_id: str):
    for domain in load_catalog(ROOT / "knowledge").domains:
        for capability in domain.capabilities:
            for item in capability.rules:
                if item.id == rule_id:
                    return item
    raise AssertionError(rule_id)


def record(subject: str, detail: str, value: str, operation: str) -> SimpleNamespace:
    item = SimpleNamespace(
        subject=subject,
        detail=detail,
        value=value,
        state=None,
        basis=None,
        entity_id="automation-set",
        attribute="order",
        target="Automations",
        component="list",
        operation=operation,
        condition=None,
        dimensions=(),
        capability_status=None,
        provenance="observed",
    )
    return SimpleNamespace(
        id="OBS-1", observation=item, created_revision=1, updated_revision=1
    )


def verdict(rule_id: str, item: SimpleNamespace):
    texts = {
        item.id: f"{item.observation.subject} {item.observation.detail}".casefold()
    }
    return judge(rule(rule_id), (item,), texts, assess((item,)))


def test_precedence_rule_needs_visible_ordering_and_several_records() -> None:
    single = record(
        "Automation ordering",
        "One automation is shown; no priority is visible",
        "1",
        "read",
    )
    status, needs, _ = verdict("WFA-002", single)
    assert status == "needs" and needs


def test_movement_rule_needs_its_operation() -> None:
    item = record("Sprint total", "Sprint 14 shows 12 items", "12", "delete")
    status, needs, _ = verdict("PM-004", item)
    assert status == "needs"
    assert any("update" in text for text in needs)


def test_movement_rule_gives_no_moving_steps_when_only_delete_is_cited() -> None:
    from bugatlas.hypothesis_planner import _domain_candidates

    item = record(
        "Sprint total",
        "Sprint 14 sprint backlog on the board shows 12 items",
        "12",
        "delete",
    )
    from bugatlas.domain_intelligence import classify, groundings

    matches, _ = classify(
        ["Project tool"],
        ("project management",),
        load_catalog(ROOT / "knowledge").domains,
    )
    found = [g for g in groundings(matches, (item,)) if g.rule.id == "PM-004"]
    assert found and found[0].status == "needs"
    candidates = _domain_candidates(matches, (item,), "Automations")
    pm = [c for c in candidates if "PM-004" in c.pattern_ids]
    assert pm
    for candidate in pm:
        assert candidate.state != "ready"
        assert not any("move it" in step.casefold() for step in candidate.procedure)
        assert not any(
            "move" in (case.comparison or "").casefold()
            for case in candidate.variations.cases
        )
