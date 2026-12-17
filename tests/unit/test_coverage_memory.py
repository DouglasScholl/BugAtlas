"""Cross-pilot coverage memory (TASK-074): isolation, replay, expiry, no content."""

import sqlite3
import stat
from datetime import UTC, datetime, timedelta

import pytest

from bugatlas.coverage_memory import CoverageMemory, Entry, Identity
from bugatlas.sessions.store import SessionError

LAB = Identity("Demo", "Fictional suite", "Lab", "1.0")
NOW = datetime(2026, 1, 10, tzinfo=UTC)
ENTRIES = (
    Entry("Billing", "derived", "passed", "INV-1"),
    Entry("Orders", "transition", "blocked"),
    Entry("Returns", "composition", "offered"),
)


def test_remember_recall_replay_and_restart(tmp_path):
    path = tmp_path / "memory.sqlite3"
    assert CoverageMemory(path).remember(LAB, "session-a", ENTRIES, NOW) == 3
    # Replaying the same session (or a retried finish) adds nothing.
    assert CoverageMemory(path).remember(LAB, "session-a", ENTRIES, NOW) == 0
    priors, note = CoverageMemory(path).recall(LAB, NOW)
    assert {(p.area, p.kind, p.result, p.version) for p in priors} == {
        ("Billing", "derived", "passed", "same"),
        ("Orders", "transition", "blocked", "same"),
        ("Returns", "composition", "offered", "same"),
    }
    assert "1 earlier session" in note
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


@pytest.mark.parametrize(
    "other",
    [
        Identity("Demo", "Fictional suite", "Staging", "1.0"),
        Identity("Other", "Fictional suite", "Lab", "1.0"),
        Identity("Demo", "Another product", "Lab", "1.0"),
    ],
)
def test_other_project_product_or_environment_sees_nothing(tmp_path, other):
    memory = CoverageMemory(tmp_path / "m.sqlite3")
    memory.remember(LAB, "s", ENTRIES, NOW)
    priors, note = memory.recall(other, NOW)
    assert priors == () and "no earlier coverage" in note


def test_another_version_is_marked_and_case_folding_matches(tmp_path):
    memory = CoverageMemory(tmp_path / "m.sqlite3")
    memory.remember(LAB, "s", ENTRIES, NOW)
    priors, note = memory.recall(Identity("demo", "FICTIONAL SUITE", "lab", "2.0"), NOW)
    assert priors and all(p.version == "other" for p in priors)
    assert "3 from another version" in note


def test_expired_entries_are_purged(tmp_path):
    memory = CoverageMemory(tmp_path / "m.sqlite3")
    memory.remember(LAB, "old", ENTRIES, NOW - timedelta(days=200))
    memory.remember(LAB, "new", ENTRIES[:1], NOW)
    priors, note = memory.recall(LAB, NOW)
    assert len(priors) == 1 and "3 expired entries purged" in note


def test_forget_and_incomplete_identity(tmp_path):
    memory = CoverageMemory(tmp_path / "m.sqlite3")
    memory.remember(LAB, "s", ENTRIES, NOW)
    assert memory.forget(LAB) == 3
    with pytest.raises(SessionError) as error:
        memory.recall(Identity("Demo", "", "Lab", "1.0"), NOW)
    assert error.value.code == "memory_identity_incomplete"
    with pytest.raises(SessionError):
        memory.remember(Identity("Demo", "Suite", "Lab", " "), "s", ENTRIES, NOW)


def test_only_labels_and_statuses_are_stored(tmp_path):
    path = tmp_path / "m.sqlite3"
    CoverageMemory(path).remember(LAB, "session-secret-id", ENTRIES, NOW)
    with sqlite3.connect(path) as db:
        dump = "\n".join(db.iterdump())
    assert "session-secret-id" not in dump
    assert "Demo" not in dump and "Lab" not in dump  # identity is hashed


def test_foreign_database_is_refused(tmp_path):
    path = tmp_path / "foreign.sqlite3"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE other (x)")
    with pytest.raises(SessionError) as error:
        CoverageMemory(path)
    assert error.value.code == "invalid_store"
