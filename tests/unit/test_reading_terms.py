"""Bilingual reading terms, clause-scoped negation and evidence anchoring (TASK-081B)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from bugatlas import reading_terms
from bugatlas.applicability import capability_supported, locale_cue
from bugatlas.catalog_discovery import retrieval_recipe
from bugatlas.context import Query
from bugatlas.hypothesis_planner import (
    OBSERVED_TEXT_LIMIT,
    observed_text,
    reading_support,
    text_capabilities,
)
from bugatlas.retrieval import Retrieval
from bugatlas.sessions.observations import Observation

ROOT = Path(__file__).resolve().parents[2]


def reading(
    text: str,
    number: int = 1,
    *,
    target: str = "Users",
    component: str = "search_field",
    operation: str = "filter",
    provenance: str = "observed",
    status: str | None = None,
) -> Observation:
    item: dict[str, Any] = {
        "kind": "state",
        "subject": text,
        "target": target,
        "component": component,
        "operation": operation,
        "provenance": provenance,
    }
    if status:
        item["capability_status"] = status
    return Observation.model_validate(
        {
            "id": f"OBS-{number:024d}",
            "session_revision": number,
            "created_revision": number,
            "updated_revision": number,
            "fingerprint": f"{number:064d}",
            "observation": item,
        }
    )


@pytest.mark.parametrize(
    ("text", "named"),
    [
        ("A tabela mostra contagem por faceta", True),
        ("A tabela apresenta contadores por faceta, mas não permite edição", True),
        ("Não há filtros salvos, porém mostra contagem por faceta no painel", True),
        ("Não há contagem por faceta", False),
        ("O painel não mostra contagem por faceta", False),
        ("Sem contagem por faceta no filtro", False),
        ("Talvez exista contagem por faceta", False),
        ("Possivelmente mostra contagem por faceta", False),
        ("Facet counts aren't shown, but the list is sorted", False),
        ("The list is sorted, but facet counts are shown", True),
        ("Maybe the panel shows facet counts", False),
        ("Facet counts are unavailable", False),
        ("No facet counts in the panel", False),
        ("Não mostra contagem por faceta no painel", False),
    ],
)
def test_capability_needs_an_affirmative_clause(text: str, named: bool) -> None:
    assert reading_terms.names_capability("facet_counts", text) is named


def test_negative_capabilities_are_never_inferred() -> None:
    for capability in ("non_persistent_draft", "no_autosave", "unlimited_rows"):
        assert not reading_terms.names_capability(
            capability, "Draft is non persistent, no autosave, unlimited rows"
        )


def test_text_capabilities_reject_portuguese_negation_and_other_targets() -> None:
    assert text_capabilities(
        ("facet_counts",), (reading("Filtro mostra contagem por faceta"),), "Users"
    )
    assert not text_capabilities(
        ("facet_counts",), (reading("Filtro não mostra contagem por faceta"),), "Users"
    )
    assert not text_capabilities(
        ("facet_counts",),
        (reading("Filtro mostra contagem por faceta", target="Orders"),),
        "Users",
    )


def test_portuguese_and_english_readings_meet_on_catalog_concepts() -> None:
    portuguese = reading_terms.stems(
        "Categoria tem versões em português e inglês que compartilham as mesmas tags"
    )
    english = reading_terms.stems(
        "Category has Portuguese and English versions that share the same tags"
    )
    assert {"langu", "local", "shar"} <= portuguese & english
    assert "second" in reading_terms.expand("abre um segundo diálogo")


def test_listed_portuguese_words_have_no_false_friend_stem() -> None:
    # "lateral" would stem to "later", a word of the catalog's own text.
    assert "later" not in reading_terms.stems("painel lateral")
    assert "row" in reading_terms.stems("várias linhas")


def test_english_catalog_words_keep_their_own_stem() -> None:
    """A Portuguese key never swallows an English word into another concept."""
    seen: set[str] = set()
    for path in (ROOT / "knowledge" / "patterns").rglob("*.yaml"):
        entry = yaml.safe_load(path.read_text(encoding="utf-8"))
        text = " ".join(
            str(entry.get(key, ""))
            for key in ("name", "description", "failure_mechanism", "signals")
        )
        seen.update(reading_terms.words(text))
    wrong = sorted(
        word
        for word in seen
        if (found := reading_terms.concepts(word))
        and reading_terms.stem(word) not in {reading_terms.stem(item) for item in found}
        and word != "modal"
    )
    assert wrong == []


def test_locale_cue_reads_portuguese_and_language_names() -> None:
    assert locale_cue("Categoria tem versões em português e inglês")
    assert locale_cue("Category has Portuguese and English versions")
    assert locale_cue("Verificar traduções")
    assert not locale_cue("Categoria tem duas tags")


def test_presumed_capability_is_seen_after_a_long_objective() -> None:
    objective = " ".join(f"palavra{index}" for index in range(40))
    query = Query.model_validate(
        {
            "text": objective,
            "observations": ["Cada épico tem tarefas filhas com status próprio"],
        }
    )
    assert capability_supported(query, "hierarchical_relationships")


# Evidence anchoring ---------------------------------------------------------


@pytest.fixture(scope="module")
def data020(tmp_path_factory: pytest.TempPathFactory) -> Any:
    retrieval = Retrieval(
        ROOT / "knowledge", tmp_path_factory.mktemp("idx") / "index.db"
    )
    return retrieval.get_pattern("DATA-020")


def form(text: str, number: int, **extra: Any) -> Observation:
    return reading(
        text,
        number,
        component="form",
        operation=extra.pop("operation", "delete"),
        **extra,
    )


IGNORED = frozenset({"form", "delet"})


def test_recent_unrelated_reading_does_not_become_the_anchor(data020: Any) -> None:
    """A (supports the pattern), B (newer, unrelated), C (other target)."""
    observations = (
        form("After removing a middle row the remaining values shifted up", 1),
        form("The page footer shows the company logo", 2),
        form(
            "After removing a middle row the remaining values shifted up",
            3,
            target="Orders",
        ),
    )
    support = reading_support(data020, observations, "Users", IGNORED)
    assert set(support) == {observations[0].id}
    recipe, anchor = retrieval_recipe(data020, observations, "Users", support) or (
        None,
        None,
    )
    assert anchor is not None and anchor.id == observations[0].id
    assert recipe is not None and recipe.component == "form"


def test_no_supporting_reading_on_the_target_means_no_anchor(data020: Any) -> None:
    observations = (
        form("The page footer shows the company logo", 1),
        form(
            "After removing a middle row the remaining values shifted up",
            2,
            target="Orders",
        ),
    )
    support = reading_support(data020, observations, "Users", IGNORED)
    assert support == {}
    assert retrieval_recipe(data020, observations, "Users", support) is None


def test_denied_clause_does_not_support_a_pattern(data020: Any) -> None:
    observations = (form("Não há linhas para remover e nenhum valor restante", 1),)
    assert reading_support(data020, observations, "Users", IGNORED) == {}


def test_observed_text_keeps_the_newest_readings() -> None:
    old = reading("x" * 90, 1).model_copy(
        update={
            "observation": reading("x" * 90, 1).observation.model_copy(
                update={"detail": "y " * 2000}
            )
        }
    )
    newest = reading("Removing a middle row shifted the remaining values", 2)
    text = observed_text((old, newest), "Users")
    assert "middle row" in text
    assert len(text) <= OBSERVED_TEXT_LIMIT
    many = tuple(reading(f"reading number {index}", index) for index in range(1, 20))
    assert "reading number 19" in observed_text(many, "Users")
    assert "reading number 1 " not in observed_text(many, "Users") + " "


# TASK-081C: names of records and absence of a precondition.


@pytest.mark.parametrize(
    ("text", "kept", "dropped"),
    [
        (
            "A template is named 'Refund request'; it holds text.",
            "holds text",
            "Refund",
        ),
        ("I saved the 'Refund request' template.", "template", "Refund"),
        ("O modelo 'Solicitação de reembolso' foi salvo.", "salvo", "reembolso"),
        (
            "O registro chamado Cancelamento de pedido permite editar.",
            "permite",
            "pedido",
        ),
        ("A list item called Refund request with a note.", "note", "Refund"),
        ("Clicking the 'Refund' button reverses the payment.", "'Refund' button", ""),
        ("There is a button named 'Refund' that reverses it.", "'Refund'", ""),
        ("The message 'Invalid date' appears.", "'Invalid date'", ""),
        ("The 'Invalid date' message appears.", "'Invalid date'", ""),
        ("I saved the 'Refund request' response.", "response", "Refund"),
    ],
)
def test_names_of_records_are_left_out(text: str, kept: str, dropped: str) -> None:
    result = reading_terms.unnamed(text)
    assert kept in result
    if dropped:
        assert dropped not in result


@pytest.mark.parametrize(
    ("text", "absent"),
    [
        ("Não existe rascunho separado: a edição grava direto.", {"draft"}),
        ("There are no separate drafts.", {"draft"}),
        ("The editor does not keep drafts.", {"draft"}),
        ("It doesn't keep drafts.", {"draft"}),
        ("Sem rascunhos nesta tela.", {"draft"}),
        ("Não permite alterar o horário.", set()),
        ("The user cannot change the time.", set()),
        ("Saved without changing the schedule.", set()),
        ("Salva sem alterar o horário.", set()),
        ("O botão no painel mostra rascunhos.", set()),
    ],
)
def test_absence_is_told_apart_from_a_denied_action(
    text: str, absent: set[str]
) -> None:
    found = set().union(*reading_terms.absent_stems(text))
    assert absent <= found
    if not absent:
        assert not found


def test_doubt_is_neither_presence_nor_absence() -> None:
    text = "Talvez exista rascunho do aviso."
    assert "draft" not in reading_terms.affirmed_stems(text)
    assert not reading_terms.absent_stems(text)
    assert any("draft" in item for item in reading_terms.doubted_stems(text))


@pytest.mark.parametrize(
    ("said", "verdict"),
    [
        ([], None),
        ([(1, 2, "affirm")], "affirm"),
        ([(1, 1, "deny")], "deny"),
        ([(1, 1, "deny"), (2, 2, "affirm")], "affirm"),
        ([(1, 2, "affirm"), (2, 1, "deny")], None),
        ([(1, 1, "affirm"), (2, 1, "deny")], "deny"),
        ([(3, 1, "deny"), (3, 2, "affirm")], "affirm"),
        ([(3, 2, "deny"), (3, 2, "affirm")], None),
    ],
)
def test_contradictions_weigh_recency_and_provenance(
    said: list[tuple[int, int, str]], verdict: str | None
) -> None:
    from bugatlas.hypothesis_planner import _resolve

    assert _resolve(said) == verdict


@pytest.mark.parametrize(
    ("text", "said", "unsaid"),
    [
        ("There are no prices, orders or payment fields here.", set(), {"payme"}),
        ("Não há valores, pedidos ou pagamentos nesta área.", set(), {"payme"}),
        ("No error appears, data saved.", {"sav"}, set()),
    ],
)
def test_a_listed_denial_covers_the_whole_list(
    text: str, said: set[str], unsaid: set[str]
) -> None:
    stems = reading_terms.affirmed_stems(text)
    assert said <= stems
    assert not unsaid & stems
