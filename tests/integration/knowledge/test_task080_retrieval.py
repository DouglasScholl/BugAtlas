"""TASK-080 retrieval gates: unknown domains, abstention and first-result quality."""

from pathlib import Path

from bugatlas.context import Application, Query
from bugatlas.heuristic_engine import HeuristicEngine
from bugatlas.hypothesis_models import HypothesisQuery
from bugatlas.hypothesis_planner import HypothesisPlanner
from bugatlas.recommendation import session_query
from bugatlas.retrieval import Retrieval
from bugatlas.sessions.models import SessionScope
from bugatlas.sessions.observations import ObservationSnapshot

ROOT = Path(__file__).resolve().parents[3] / "knowledge"
COMMERCE = {"RULE-003", "RULE-006", "RULE-009"}


def engine(tmp_path: Path) -> Retrieval:
    retrieval = Retrieval(ROOT, tmp_path / "task080.sqlite3")
    retrieval.build_index()
    return retrieval


def top_ids(retrieval: Retrieval, query: Query, limit: int = 5) -> list[str]:
    return [item.id for item in retrieval.search_patterns(query).results[:limit]]


def test_unknown_domain_does_not_unlock_commerce_reversal(tmp_path: Path) -> None:
    retrieval = engine(tmp_path)
    query = Query(
        domains=("cybersecurity",),
        components=("form", "workflow"),
        operations=("cancel", "read"),
        text="cancel a pending firewall policy change",
        limit=8,
    )
    result = retrieval.search_patterns(query)
    assert any(
        "unrecognized" in item or "unsupported" in item for item in result.diagnostics
    )
    assert "RULE-009" not in [item.id for item in result.results[:5]]
    assert all(
        item.applicability == "incompatible" or item.id != "RULE-009"
        for item in result.results
    )


def test_absent_domain_admin_cancel_excludes_commerce(tmp_path: Path) -> None:
    retrieval = engine(tmp_path)
    ids = top_ids(
        retrieval,
        Query(
            components=("form", "workflow"),
            operations=("cancel", "read"),
            text="cancel a pending configuration change",
            limit=8,
        ),
    )
    assert "RULE-009" not in ids
    assert ids


def test_ecommerce_cancel_still_returns_reversal(tmp_path: Path) -> None:
    retrieval = engine(tmp_path)
    ids = top_ids(
        retrieval,
        Query(
            domains=("ecommerce",),
            components=("workflow", "data_table"),
            operations=("cancel", "read"),
            text="cancel an order and reverse the charge",
            limit=5,
        ),
    )
    assert ids[0] == "RULE-009"


def test_reversal_facts_without_domain_can_recover_specialized_pattern(
    tmp_path: Path,
) -> None:
    retrieval = engine(tmp_path)
    result = retrieval.search_patterns(
        Query(
            components=("workflow", "data_table"),
            operations=("cancel", "read"),
            text="reverse the original settlement tax and discount",
            limit=8,
            diversify=False,
        )
    )
    match = next(item for item in result.results if item.id == "RULE-009")
    assert match.applicability != "incompatible"


def test_generic_web_keeps_transversal_cancel_knowledge(tmp_path: Path) -> None:
    retrieval = engine(tmp_path)
    ids = top_ids(
        retrieval,
        Query(
            domains=("generic_web",),
            components=("form", "workflow"),
            operations=("cancel", "read"),
            text="cancel pending settings",
            limit=5,
        ),
    )
    assert "DATA-014" in ids
    assert "RULE-009" not in ids


def test_insufficient_text_abstains(tmp_path: Path) -> None:
    retrieval = engine(tmp_path)
    result = retrieval.search_patterns(Query(text="explore the application", limit=5))
    assert result.results == []
    assert "Insufficient context for a recommendation." in result.diagnostics


def test_distinctive_text_search_still_returns_results(tmp_path: Path) -> None:
    retrieval = engine(tmp_path)
    assert retrieval.search_patterns(Query(text="saved fields", limit=5)).results


def test_equivalent_queries_are_deterministic(tmp_path: Path) -> None:
    retrieval = engine(tmp_path)
    query = Query(
        domains=("helpdesk",),
        components=("workflow", "form"),
        operations=("restore", "read"),
        text="reopen a closed ticket",
        limit=5,
    )
    first = retrieval.search_patterns(query)
    second = retrieval.search_patterns(query)
    assert first == second
    assert first.results


def test_planner_admin_cancel_does_not_offer_commerce(tmp_path: Path) -> None:
    retrieval = engine(tmp_path)
    planner = HypothesisPlanner(HeuristicEngine(ROOT, retrieval))
    plan = planner.generate(
        HypothesisQuery(
            objective="Cancel a pending configuration change",
            context=Query(
                application=Application(description="Administrative settings console"),
                components=("form", "workflow"),
                operations=("cancel", "read", "update"),
                text="cancel a pending configuration change",
                limit=50,
            ),
            allowed_components=("form", "workflow"),
            allowed_operations=("cancel", "read", "update"),
            limit=20,
            max_candidates=50,
            max_generated=40,
        )
    )
    offered = {
        pattern_id for item in plan.candidates for pattern_id in item.pattern_ids
    }
    assert offered.isdisjoint(COMMERCE)


def test_policy_word_does_not_unlock_historical_repricing(tmp_path: Path) -> None:
    retrieval = engine(tmp_path)
    ids = top_ids(
        retrieval,
        Query(
            domains=("cybersecurity",),
            components=("form", "workflow"),
            operations=("cancel", "read"),
            text="cancel a pending firewall policy change",
            limit=8,
        ),
    )
    assert "RULE-006" not in ids
    assert "RULE-009" not in ids


def test_lexical_refund_still_recovers_commerce_knowledge(tmp_path: Path) -> None:
    retrieval = engine(tmp_path)
    result = retrieval.search_patterns(Query(text="order refund checkout", limit=8))
    offered = {
        item.id for item in result.results if item.applicability != "incompatible"
    }
    assert offered & COMMERCE


def test_new_parent_reopen_pattern_is_retrievable(tmp_path: Path) -> None:
    retrieval = engine(tmp_path)
    ids = top_ids(
        retrieval,
        Query(
            components=("workflow", "data_table"),
            operations=("update", "restore", "read"),
            text="reopen a parent after closing one child independently",
            limit=5,
        ),
    )
    assert ids[0] == "STATE-014"


def test_generic_facet_query_recovers_generalized_counts(tmp_path: Path) -> None:
    retrieval = engine(tmp_path)
    ids = top_ids(
        retrieval,
        Query(
            domains=("generic_web",),
            components=("search_field", "data_table"),
            operations=("filter", "read"),
            text="filter the configuration list and read the counts",
            limit=5,
        ),
    )
    assert "SEARCH-007" in ids


def test_admin_cancel_does_not_offer_locale_relation_pattern(tmp_path: Path) -> None:
    retrieval = engine(tmp_path)
    ids = top_ids(
        retrieval,
        Query(
            components=("form", "workflow"),
            operations=("cancel", "read"),
            text="cancel a pending configuration change",
            limit=5,
        ),
    )
    assert "DATA-021" not in ids
    assert ids[0] == "STATE-010"


def test_language_facts_recover_shared_relation_pattern(tmp_path: Path) -> None:
    retrieval = engine(tmp_path)
    ids = top_ids(
        retrieval,
        Query(
            components=("form",),
            operations=("update", "read"),
            conditions=("locale_variation",),
            text="save the second language of a multilingual record",
            limit=5,
        ),
    )
    assert ids[0] == "DATA-021"


def test_scheduling_today_filter_keeps_local_day_pattern(tmp_path: Path) -> None:
    retrieval = engine(tmp_path)
    lexical = top_ids(
        retrieval,
        Query(domains=("scheduling",), text="show records for today", limit=5),
    )
    assert "TIME-001" in lexical
    assert lexical[0] != "TIME-011"
    structured = top_ids(
        retrieval,
        Query(
            domains=("scheduling",),
            components=("date_picker", "search_field"),
            operations=("filter", "read"),
            text="show records for today",
            limit=5,
        ),
    )
    assert structured[0] == "TIME-001"


def test_reused_form_query_ranks_residual_state_first(tmp_path: Path) -> None:
    retrieval = engine(tmp_path)
    ids = top_ids(
        retrieval,
        Query(
            components=("form",),
            operations=("update", "read"),
            conditions=("stale_state", "identity_change"),
            text="reused form previous record residue",
            limit=5,
        ),
    )
    assert ids[0] == "UI-009"


def test_session_query_carries_declared_domains() -> None:
    snapshot = ObservationSnapshot(
        session_revision=1,
        charter="Explore settings",
        context_summary="Administrative console. Declared domains: cybersecurity.",
        scope=SessionScope(environment="Lab", targets=()),
        observations=(),
        relationships=(),
    )
    query = session_query(snapshot, "cancel a pending change")
    assert query.context.domains == ("cybersecurity",)
