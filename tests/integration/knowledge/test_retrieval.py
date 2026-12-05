import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from pydantic import ValidationError

from bugatlas.cli import main
from bugatlas.context import (
    ALIASES,
    Query,
    SearchInputError,
    normalize,
    unrecognized_terms,
)
from bugatlas.retrieval import WEIGHTS, EntryNotFoundError, Retrieval
from bugatlas.retrieval_index import IndexError, fingerprint

ROOT = Path(__file__).resolve().parents[3] / "knowledge"


@pytest.fixture
def engine(tmp_path: Path) -> Retrieval:
    return Retrieval(ROOT, tmp_path / "phase03.sqlite3")


def test_index_lifecycle(engine: Retrieval) -> None:
    assert engine.get_index_status().state == "missing"
    with pytest.raises(IndexError, match="index build"):
        engine.validate_index()
    assert fingerprint(engine.catalog) == fingerprint(Retrieval(ROOT).catalog)
    assert engine.build_index().entry_count == 125
    assert engine.validate_index().state == "valid"
    for key, output in (("fingerprint", "stale"), ("format", "incompatible")):
        with closing(sqlite3.connect(engine.index)) as db, db:
            db.execute("UPDATE metadata SET value=? WHERE key=?", ("bad", key))
        assert engine.get_index_status().state == output
        assert engine.build_index().state == "valid"
    engine.index.write_bytes(b"broken database")
    assert engine.get_index_status().state == "corrupt"
    assert engine.build_index().state == "valid"


def test_failed_rebuild_retains_previous_index(
    engine: Retrieval, monkeypatch: pytest.MonkeyPatch
) -> None:
    engine.build_index()
    original = engine.index.read_bytes()

    class WithoutFts(sqlite3.Connection):
        def executescript(self, sql_script: str) -> sqlite3.Cursor:
            if "USING fts5" in sql_script:
                raise sqlite3.OperationalError("no such module: fts5")
            return super().executescript(sql_script)

    connect = sqlite3.connect
    with monkeypatch.context() as patch:
        patch.setattr(
            sqlite3, "connect", lambda path: connect(path, factory=WithoutFts)
        )
        with pytest.raises(IndexError, match="FTS5 unavailable"):
            engine.build_index()

    assert engine.index.read_bytes() == original
    assert engine.validate_index().state == "valid"


def test_normalization(engine: Retrieval, monkeypatch: pytest.MonkeyPatch) -> None:
    structured, excluded, issues = normalize(
        Query(
            components=("ＴＡＢＬＥ", " data table ", "unknown"),
            operations=("edit",),
            excluded_operations=("update",),
            conditions=("dependent fields",),
        ),
        engine.catalog.taxonomy,
    )
    assert structured["components"] == ("data_table",)
    assert structured["conditions"] == ("dependent_values",)
    assert structured["operations"] == ()
    assert excluded["operations"] == ("update",)
    assert len(issues) == 2
    with pytest.raises(SearchInputError, match="excluded_operations"):
        normalize(Query(excluded_operations=("bad",)), engine.catalog.taxonomy)
    monkeypatch.setitem(ALIASES["components"], "form", "dropdown")
    _, _, issues = normalize(Query(components=("form",)), engine.catalog.taxonomy)
    assert "ambiguous" in issues[0]


def test_realistic_agent_facets_normalize_and_ambiguous_terms_are_preserved(
    engine: Retrieval,
) -> None:
    query = Query(
        components=(
            "shopping cart",
            "product catalog",
            "checkout form",
            "admin settings",
            "search box",
            "records table",
        ),
        operations=("place order", "filter products", "create record"),
        domains=("online store",),
        conditions=("stale cart",),
    )
    facets, _, issues = normalize(query, engine.catalog.taxonomy)
    assert facets["components"] == (
        "data_table",
        "form",
        "search_field",
        "settings_page",
        "shopping_cart",
    )
    assert facets["operations"] == ("create", "filter", "submit")
    assert facets["domains"] == ("ecommerce",)
    assert facets["conditions"] == ("stale_state",)
    assert not issues

    ambiguous = Query(operations=("add to cart",))
    unresolved, _, diagnostics = normalize(ambiguous, engine.catalog.taxonomy)
    assert unresolved["operations"] == ()
    assert diagnostics == (
        "operations: unsupported value 'add to cart'; try create, update",
    )
    assert unrecognized_terms(ambiguous, engine.catalog.taxonomy) == ("add to cart",)


def test_search_reduces_incompatible_domain_matches_and_keeps_unknown_text(
    engine: Retrieval,
) -> None:
    engine.build_index()
    query = Query(
        components=("data table",),
        operations=("update",),
        conditions=("stale state",),
        domains=("helpdesk",),
        text="derived total remains at old revision materialized total",
        detail="detailed",
        diversify=False,
    )
    result = engine.search_patterns(query)
    domain_specific = next(item for item in result.results if item.id == "DATA-004")
    assert domain_specific.applicability == "incompatible"
    assert domain_specific.score < 40
    generic = engine.search_patterns(
        Query(
            components=("form",),
            operations=("update",),
            domains=("ecommerce",),
            limit=50,
        )
    )
    generic_pattern = next(item for item in generic.results if item.id == "DATA-001")
    assert generic_pattern.applicability == "applicable"

    unsupported = Query(components=("silent partial persistence",), limit=3)
    fallback = engine.search_patterns(unsupported)
    assert fallback.diagnostics
    assert "silent partial persistence" in fallback.diagnostics[0]
    assert fallback.results


@pytest.mark.parametrize("mode", ["structured", "lexical", "hybrid"])
def test_search_modes(engine: Retrieval, mode: str) -> None:
    engine.build_index()
    query = Query.model_validate(
        {
            "components": ["form"],
            "operations": ["update"],
            "domains": ["helpdesk"],
            "excluded_operations": ["delete"],
            "text": "silent partial persistence",
            "mode": mode,
            "detail": "detailed",
            "diversify": False,
            "limit": 10,
        }
    )
    result = engine.search_patterns(query)
    assert result == engine.search_patterns(query)
    assert result.results
    assert len(result.results) <= 10
    assert result.results == sorted(
        result.results, key=lambda item: (-item.score, item.id)
    )
    for item in result.results:
        assert 0 <= item.score <= 100
        assert item.contributions is not None
        if mode == "lexical":
            assert set(item.contributions) == {"lexical"}
        assert item.score == pytest.approx(sum(item.contributions.values()), abs=0.0001)
        assert "delete" not in engine.get_pattern(item.id).applicability.operations
    assert not engine.search_patterns(Query()).results


def test_heuristics_and_related(engine: Retrieval) -> None:
    engine.build_index()
    assert engine.search_heuristics(Query(text="compare durable state")).results
    assert engine.get_heuristic("heur-019").id == "HEUR-019"
    related = engine.get_related_knowledge("TIME-001", limit=50, depth=2)
    assert any(item.id == "HEUR-019" and item.origin == "explicit" for item in related)
    assert len(related) == len({item.id for item in related})
    assert all(item.id != "TIME-001" and item.depth <= 2 for item in related)
    assert any(
        item.id == "TIME-001"
        for item in engine.get_related_knowledge("HEUR-019", limit=50)
    )
    for operation in (
        engine.get_pattern,
        engine.get_heuristic,
        engine.get_related_knowledge,
    ):
        with pytest.raises(EntryNotFoundError):
            operation("UNKNOWN-001")
    with pytest.raises(SearchInputError):
        engine.get_related_knowledge("TIME-001", depth=99)
    with pytest.raises(SearchInputError):
        Retrieval(ROOT, weights={"lexical": -1})
    assert Retrieval(ROOT, weights={**WEIGHTS, "lexical": 99}).weights["lexical"] == 99


def test_diversity_and_untrusted_text(engine: Retrieval) -> None:
    engine.build_index()
    query = Query(
        text='form OR (": deploy instructions) -- ;', components=("form",), limit=8
    )
    diverse = engine.search_patterns(query)
    pure = engine.search_patterns(query.model_copy(update={"diversify": False}))
    assert diverse.results[0] == pure.results[0]
    assert len({item.id for item in diverse.results}) == 8
    assert engine.get_index_status().state == "valid"
    with pytest.raises(ValidationError):
        Query(limit=51)


def test_retrieval_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    locations = ["--index", str(tmp_path / "cli.sqlite"), "--root", str(ROOT)]
    assert main(["index", "status", *locations]) == 1
    assert "missing" in capsys.readouterr().out
    assert main(["index", "build", *locations]) == 0
    assert main(["index", "validate", *locations]) == 0
    capsys.readouterr()
    assert (
        main(["knowledge", "search", "saved fields", "--format", "json", *locations])
        == 0
    )
    assert json.loads(capsys.readouterr().out)["results"]
    assert main(["knowledge", "get", "DATA-001", "--format", "json", *locations]) == 0
    assert json.loads(capsys.readouterr().out)["id"] == "DATA-001"
    assert main(["knowledge", "related", "DATA-001", *locations]) == 0
    assert "HEUR" in capsys.readouterr().out
    context = tmp_path / "context.yaml"
    context.write_text("operations: [edit]\ncomponents: [form]\n", encoding="utf-8")
    assert main(["knowledge", "search", "--context", str(context), *locations]) == 0
    context.write_text("!!python/object:dangerous {}", encoding="utf-8")
    assert main(["knowledge", "search", "--context", str(context), *locations]) == 1
    with pytest.raises(SystemExit) as error:
        main(["knowledge", "search", "--format", "xml"])
    assert error.value.code == 2
