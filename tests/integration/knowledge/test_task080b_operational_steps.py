"""TASK-080B: first exploration steps of new or changed patterns must be
reachable through an ordinary interface. Control the agent may not have
(holding a response, a fixture barrier) is allowed only as a conditional step."""

import re
from pathlib import Path

from bugatlas.knowledge.catalog import load_catalog

ROOT = Path(__file__).resolve().parents[3] / "knowledge"
# Patterns added or reworded in TASK-080/080B (docs/KNOWLEDGE_TASK_080.md).
REVIEWED = [
    "STATE-014",
    "STATE-015",
    "TIME-009",
    "TIME-010",
    "TIME-011",
    "DATA-017",
    "DATA-018",
    "DATA-019",
    "DATA-020",
    "DATA-021",
    "RULE-013",
    "SEARCH-009",
    "RECOV-013",
    "UI-009",
    "UI-010",
    "UI-011",
    "RACE-001",
    "RACE-007",
    "INPUT-002",
    "RECOV-009",
    "STATE-007",
]
CONTROL = re.compile(
    r"\b(delay|hold|barrier|fixture|intercept|throttl)\w*", re.IGNORECASE
)
CONDITIONAL = re.compile(r"^(where|only where|if|when available)\b", re.IGNORECASE)


def test_unconditional_steps_need_no_special_control() -> None:
    patterns = {entry.id: entry for entry in load_catalog(ROOT).patterns}
    offending = [
        (pattern_id, step)
        for pattern_id in REVIEWED
        for step in patterns[pattern_id].exploration
        if CONTROL.search(step) and not CONDITIONAL.search(step.strip())
    ]
    assert offending == []


def test_timing_patterns_say_when_a_check_was_not_exercised() -> None:
    patterns = {entry.id: entry for entry in load_catalog(ROOT).patterns}
    for pattern_id in ("RACE-001", "RACE-007"):
        assert any(
            "not exercised" in step for step in patterns[pattern_id].exploration
        ), pattern_id
