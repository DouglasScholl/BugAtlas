"""TASK-080B: reopening is not evidence of an approval workflow.

STATE-007 (re-approval after reopen) used to be the first result for
"reopen a closed ticket" although nothing showed decisions, versions or
re-approval. Entries that investigate a decision now need evidence of one;
parent/child entries need evidence of a hierarchy.
"""

from pathlib import Path

import pytest

from bugatlas.applicability import (
    capability_supported,
    presumed_capabilities,
    presumption_blocks,
)
from bugatlas.context import CapabilityEvidence, Query
from bugatlas.knowledge.catalog import load_catalog
from bugatlas.retrieval import Retrieval

ROOT = Path(__file__).resolve().parents[3] / "knowledge"
APPROVAL = {"STATE-001", "STATE-005", "STATE-007", "RACE-006", "ROLE-003"}


@pytest.fixture(scope="module")
def retrieval(tmp_path_factory: pytest.TempPathFactory) -> Retrieval:
    engine = Retrieval(ROOT, tmp_path_factory.mktemp("reopen") / "index.sqlite3")
    engine.build_index()
    return engine


def offered(retrieval: Retrieval, **fields: object) -> list[str]:
    result = retrieval.search_patterns(Query(limit=5, diversify=False, **fields))  # type: ignore[arg-type]
    return [item.id for item in result.results if item.applicability != "incompatible"]


TICKET = {
    "domains": ("helpdesk",),
    "components": ("workflow", "form"),
    "operations": ("restore", "read"),
}


@pytest.mark.parametrize(
    "text", ["reopen a closed ticket", "reabrir um chamado encerrado"]
)
def test_simple_ticket_reopen_offers_no_approval_pattern(
    retrieval: Retrieval, text: str
) -> None:
    ids = offered(retrieval, text=text, **TICKET)
    assert not APPROVAL.intersection(ids)
    # No parent/child was described either.
    assert "STATE-014" not in ids


def test_ticket_with_documented_approval_keeps_reapproval(retrieval: Retrieval) -> None:
    ids = offered(
        retrieval,
        text="reopen a closed ticket whose change request needs manager approval",
        domains=("helpdesk",),
        components=("workflow", "form"),
        operations=("restore", "approve", "read"),
    )
    assert ids[0] == "STATE-007"


def test_portuguese_approval_fact_keeps_reapproval(retrieval: Retrieval) -> None:
    ids = offered(
        retrieval,
        text="reabrir um chamado encerrado que exige nova aprovação",
        **TICKET,
    )
    assert ids[0] == "STATE-007"


def test_approve_operation_alone_is_evidence(retrieval: Retrieval) -> None:
    ids = offered(
        retrieval,
        text="reopen a closed ticket",
        domains=("helpdesk",),
        components=("workflow", "form"),
        operations=("restore", "approve", "read"),
    )
    assert "STATE-007" in ids


def test_approved_document_requiring_reapproval_reaches_state_007(
    retrieval: Retrieval,
) -> None:
    ids = offered(
        retrieval,
        text="edit an approved document after reopening; policy requires reapproval of the new revision",
        domains=("document_management",),
        components=("workflow", "form"),
        operations=("update", "restore", "read"),
    )
    assert "STATE-007" in ids


def test_versioned_document_without_approval_offers_no_approval_pattern(
    retrieval: Retrieval,
) -> None:
    ids = offered(
        retrieval,
        text="restore an earlier version of a document",
        domains=("document_management",),
        components=("workflow", "form"),
        operations=("update", "restore", "read"),
    )
    assert ids
    assert not APPROVAL.intersection(ids)


def test_record_reopen_without_versioning_offers_no_approval_pattern(
    retrieval: Retrieval,
) -> None:
    ids = offered(
        retrieval,
        text="reopen a closed record",
        components=("form",),
        operations=("restore", "read"),
    )
    assert not APPROVAL.intersection(ids)


def test_parent_child_independent_states_keep_state_014(retrieval: Retrieval) -> None:
    ids = offered(
        retrieval,
        text="reopen a parent ticket after one child task was closed independently",
        domains=("helpdesk",),
        components=("workflow", "data_table"),
        operations=("update", "restore", "read"),
    )
    assert ids[0] == "STATE-014"


def test_bare_reopen_offers_nothing(retrieval: Retrieval) -> None:
    assert offered(retrieval, text="reopen") == []


def test_decision_and_hierarchy_presumptions_are_derived_from_facets() -> None:
    catalog = {entry.id: entry for entry in load_catalog(ROOT).patterns}
    for pattern_id in APPROVAL:
        assert "decision_workflow" in presumed_capabilities(catalog[pattern_id])
    # Approval mixed with a substantive operation is not decision-centric.
    assert "decision_workflow" not in presumed_capabilities(catalog["RULE-002"])
    assert "decision_workflow" not in presumed_capabilities(catalog["TIME-010"])
    assert presumed_capabilities(catalog["STATE-014"]) == (
        "hierarchical_relationships",
    )
    assert presumed_capabilities(catalog["UI-009"]) == ()


def test_capability_evidence_record_satisfies_presumption() -> None:
    entry = {e.id: e for e in load_catalog(ROOT).patterns}["STATE-007"]
    bare = Query(text="reopen a closed ticket", target="lab")
    assert presumption_blocks(bare, entry)
    documented = bare.model_copy(
        update={
            "capability_evidence": (
                CapabilityEvidence(
                    capability="decision_workflow",
                    status="documented",
                    target="lab",
                    provenance="synthetic spec",
                ),
            )
        }
    )
    assert capability_supported(documented, "decision_workflow")
    assert not presumption_blocks(documented, entry)
    absent = bare.model_copy(
        update={
            "capability_evidence": (
                CapabilityEvidence(
                    capability="decision_workflow",
                    status="absent",
                    target="lab",
                    provenance="synthetic spec",
                ),
            )
        }
    )
    assert presumption_blocks(absent, entry)
