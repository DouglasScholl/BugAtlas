"""TASK-080B: abstention judges normalized facets, not raw query fields.

Regression for the review finding on ``insufficient_query``: a tag-only query
and a domain alias were discarded before the index was searched. These cases
also pin the abstentions that must remain.
"""

from pathlib import Path

import pytest

from bugatlas.applicability import insufficient_query, unresolved_domains
from bugatlas.context import Query, normalize
from bugatlas.knowledge.catalog import load_catalog
from bugatlas.retrieval import Retrieval

ROOT = Path(__file__).resolve().parents[3] / "knowledge"
COMMERCE = {"RULE-003", "RULE-006", "RULE-009"}
INSUFFICIENT = "Insufficient context for a recommendation."


@pytest.fixture(scope="module")
def retrieval(tmp_path_factory: pytest.TempPathFactory) -> Retrieval:
    engine = Retrieval(ROOT, tmp_path_factory.mktemp("abstain") / "index.sqlite3")
    engine.build_index()
    return engine


def search(retrieval: Retrieval, **fields: object):  # type: ignore[no-untyped-def]
    return retrieval.search_patterns(Query(limit=5, diversify=False, **fields))  # type: ignore[arg-type]


def ids(result) -> list[str]:  # type: ignore[no-untyped-def]
    return [item.id for item in result.results]


# --- Facets that must reach the index -------------------------------------


def test_known_tag_alone_reaches_the_index(retrieval: Retrieval) -> None:
    result = search(retrieval, tags=("resource_lifecycle_cleanup",))
    assert INSUFFICIENT not in result.diagnostics
    assert "RECOV-011" in ids(result)


def test_domain_alias_alone_matches_canonical_domain(retrieval: Retrieval) -> None:
    alias = search(retrieval, domains=("online_store",))
    canonical = search(retrieval, domains=("ecommerce",))
    assert INSUFFICIENT not in alias.diagnostics
    assert ids(alias) == ids(canonical)
    assert ids(alias)
    assert not any("unrecognized" in item for item in alias.diagnostics)


def test_canonical_domain_alone_reaches_the_index(retrieval: Retrieval) -> None:
    assert ids(search(retrieval, domains=("ecommerce",)))


@pytest.mark.parametrize(
    "fields",
    [
        {"categories": ("state_workflow",)},
        {"components": ("data_table",)},
        {"operations": ("restore",)},
        {"conditions": ("stale_state",)},
        # Normalized through ALIASES: "table" -> data_table, "edit" -> update.
        {"components": ("table",)},
        {"operations": ("edit",)},
    ],
)
def test_single_valid_facet_is_sufficient(
    retrieval: Retrieval, fields: dict[str, tuple[str, ...]]
) -> None:
    result = search(retrieval, **fields)
    assert INSUFFICIENT not in result.diagnostics
    assert ids(result)


def test_known_and_unknown_domain_keeps_the_known_one(retrieval: Retrieval) -> None:
    result = search(
        retrieval,
        domains=("ecommerce", "spaceport"),
        components=("workflow", "data_table"),
        operations=("cancel", "read"),
        text="cancel an order and reverse the charge",
    )
    assert any("spaceport" in item for item in result.diagnostics)
    assert ids(result)[0] == "RULE-009"


# --- Abstentions that must remain ------------------------------------------


@pytest.mark.parametrize(
    "fields",
    [
        {"text": ""},
        {"text": "explore the application"},
        {"tags": ("not_a_tag",)},
        {"domains": ("spaceport",)},
        # A facet dropped by normalization with no distinctive words.
        {"components": ("zzz",)},
    ],
)
def test_insufficient_context_still_abstains(
    retrieval: Retrieval, fields: dict[str, object]
) -> None:
    result = search(retrieval, **fields)
    assert result.results == []
    assert INSUFFICIENT in result.diagnostics


def test_dropped_facet_with_distinctive_words_is_not_called_insufficient(
    retrieval: Retrieval,
) -> None:
    result = search(retrieval, components=("kanban_board",))
    assert INSUFFICIENT not in result.diagnostics


def test_distinctive_text_alone_is_sufficient(retrieval: Retrieval) -> None:
    result = search(retrieval, text="saved fields disappear after reopening")
    assert INSUFFICIENT not in result.diagnostics
    assert ids(result)


# --- Domain compatibility is still enforced after the fix ------------------


def test_unknown_domain_admin_context_offers_no_commerce(retrieval: Retrieval) -> None:
    result = search(
        retrieval,
        domains=("spaceport",),
        components=("form", "workflow"),
        operations=("cancel", "read"),
        text="cancel a pending configuration change",
    )
    assert not COMMERCE.intersection(ids(result)[:5])


def test_absent_domain_admin_context_offers_no_commerce(retrieval: Retrieval) -> None:
    result = search(
        retrieval,
        application={"description": "Administrative settings console"},
        components=("form", "workflow"),
        operations=("cancel", "read"),
        text="cancel a pending configuration change",
    )
    assert ids(result)
    assert not COMMERCE.intersection(ids(result))


def test_commerce_alias_with_facts_keeps_commerce_knowledge(
    retrieval: Retrieval,
) -> None:
    result = search(
        retrieval,
        domains=("online_store",),
        components=("workflow", "data_table"),
        operations=("cancel", "read"),
        text="cancel an order and reverse the charge",
    )
    assert ids(result)[0] == "RULE-009"


# --- Unit level -------------------------------------------------------------


def test_unresolved_domains_applies_supported_aliases() -> None:
    taxonomy = load_catalog(ROOT).taxonomy
    query = Query(domains=("online_store", "Customer Support", "spaceport"))
    assert unresolved_domains(query, taxonomy) == ("spaceport",)


def test_insufficient_query_uses_normalized_facets() -> None:
    taxonomy = load_catalog(ROOT).taxonomy
    for query, expected in (
        (Query(domains=("online_store",)), False),
        (Query(tags=("resource_lifecycle_cleanup",)), False),
        (Query(components=("zzz",)), True),
        (Query(domains=("spaceport",)), True),
        (Query(), True),
    ):
        facets, _, _ = normalize(query, taxonomy)
        assert (
            insufficient_query(query, facets, {"resource_lifecycle_cleanup"})
            is expected
        ), query


def test_tag_without_known_tags_counts_as_facet() -> None:
    """Callers without a catalog keep the normalized tag as a facet."""
    query = Query(tags=("anything",))
    assert insufficient_query(query, {"tags": ("anything",)}) is False
