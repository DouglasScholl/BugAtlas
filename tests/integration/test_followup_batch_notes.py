"""P2 review fix: two follow-ups of one parent in one outcome batch keep both notes.

Service level, because the routine tools reject the same candidate twice in a batch;
the shared-parent case is reachable through the session service. Fictional data only.
"""

import json
import sqlite3
from pathlib import Path

import pytest

from bugatlas.sessions.analysis import opportunity_id
from bugatlas.sessions.models import (
    FindingReport,
    HypothesisSource,
    InvestigationOutcome,
    InvestigationSpec,
    RecordOutcomes,
    RegisterInvestigation,
)
from bugatlas.sessions.service import SessionService
from tests.integration.test_sessions import (
    DIGEST,
    EDIT,
    Clock,
    active,
    error_code,
    progress,
)

PARENT = "HYP-" + "a" * 24
TITLE = "Ticket title reverts after save"


def report(
    title: str = TITLE, behavior: str = "The old title is visible."
) -> FindingReport:
    return FindingReport.model_validate(
        {
            "title": title,
            "classification": "suspected_defect",
            "actual_behavior": behavior,
            "confidence": "medium",
            "confidence_rationale": "Seen on a disposable ticket.",
        }
    )


def outcome(investigation_id: str, behavior: str, title: str = TITLE):
    return InvestigationOutcome(
        investigation_id=investigation_id,
        outcome="suspected_defect",
        observations=(behavior,),
        confidence="medium",
        finding=report(title, behavior),
    )


def register(service, receipt, *, parent, source=None, repeat=None):

    return service.manage_investigation(
        receipt.session_id,
        RegisterInvestigation(
            action="register",
            expected_revision=receipt.revision,
            request_id=f"reg-{receipt.revision}",
            investigation=InvestigationSpec(
                opportunity_id=opportunity_id(EDIT),
                hypothesis="An updated title may revert when reopened.",
                source=source or HypothesisSource(),
                oracle="The title persists after successful save.",
                oracle_source="Fictional charter save contract",
                repeat_rationale=repeat,
                parent_candidate_id=parent,
            ),
        ),
    )


@pytest.fixture
def lab(tmp_path: Path):
    service = SessionService(tmp_path / "sessions.db", DIGEST, clock=Clock())
    running = active(service)
    root = register(
        service,
        running,
        parent=None,
        source=HypothesisSource(
            kind="generated", hypothesis_id=PARENT, catalog_fingerprint=DIGEST
        ),
    )
    started = progress(service, root)
    closed = service.record_outcomes(
        running.session_id,
        RecordOutcomes(
            expected_revision=started.revision,
            request_id="parent",
            outcomes=(outcome(root.entity_id, "The old title is visible."),),
        ),
    )
    children = []
    current = closed
    for number in (1, 2):
        made = register(
            service, current, parent=PARENT, repeat=f"Reproduction {number}."
        )
        current = progress(service, made)
        children.append(made.entity_id)
    return service, running.session_id, children, current, tmp_path / "sessions.db"


def notes(path: Path, session_id: str) -> tuple[list[str], int]:
    with sqlite3.connect(path) as db:
        rows = db.execute(
            "SELECT document FROM findings WHERE session_id=? ORDER BY rowid",
            (session_id,),
        ).fetchall()
    return json.loads(rows[0][0])["report"]["limitations"], len(rows)


@pytest.mark.parametrize("order", [(0, 1), (1, 0)])
def test_both_notes_survive_in_batch_order(lab, order):
    service, sid, children, state, path = lab
    texts = ("Seen first.", "Seen second.")
    service.record_outcomes(
        sid,
        RecordOutcomes(
            expected_revision=state.revision,
            request_id=f"batch-{order[0]}{order[1]}",
            outcomes=tuple(outcome(children[i], texts[i]) for i in order),
        ),
    )
    found, count = notes(path, sid)
    assert count == 1 and len(found) == 2
    expected = [texts[i] for i in order]
    assert all(text in note for text, note in zip(expected, found, strict=True))
    service.validate(sid)


def test_rejected_batch_changes_no_note_and_no_revision(lab):
    service, sid, children, state, path = lab
    before = notes(path, sid)
    bad = InvestigationOutcome(
        investigation_id="INV-" + "0" * 32,
        outcome="passed",
        observations=("Unknown investigation.",),
    )
    with error_code("investigation_not_found"):
        service.record_outcomes(
            sid,
            RecordOutcomes(
                expected_revision=state.revision,
                request_id="bad-batch",
                outcomes=(
                    outcome(children[0], "Seen first."),
                    outcome(children[1], "Seen second."),
                    bad,
                ),
            ),
        )
    assert notes(path, sid) == before and before[0] == []
    assert service.show(sid).revision == state.revision


def test_another_title_in_the_same_batch_still_gets_its_own_finding(lab):
    service, sid, children, state, path = lab
    service.record_outcomes(
        sid,
        RecordOutcomes(
            expected_revision=state.revision,
            request_id="mixed",
            outcomes=(
                outcome(children[0], "Seen first."),
                outcome(children[1], "Another symptom.", "Ticket status reverts"),
            ),
        ),
    )
    found, count = notes(path, sid)
    assert count == 2 and len(found) == 1
