"""Reading a tester's facts as symptoms, in Portuguese and English (TASK-083)."""

from __future__ import annotations

import shutil
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml

from bugatlas import symptoms
from bugatlas.context import CapabilityEvidence, Query
from bugatlas.hypothesis_models import HypothesisQuery
from bugatlas.hypothesis_planner import _symptom_candidates
from bugatlas.knowledge import load_catalog
from bugatlas.knowledge.catalog import CatalogValidationError
from bugatlas.retrieval_index import fingerprint, inspect_index, make_index
from bugatlas.sessions.observations import Observation

ROOT = Path(__file__).resolve().parents[2]
CATALOG = load_catalog(ROOT / "knowledge")
assert CATALOG.symptoms is not None
LEX = symptoms.lexicon(CATALOG.symptoms)


def fact(text: str, number: int = 1, provenance: str = "observed") -> Observation:
    return Observation.model_validate(
        {
            "id": f"OBS-{number:024d}",
            "session_revision": 1,
            "created_revision": 1,
            "updated_revision": 1,
            "fingerprint": f"{number:064d}",
            "observation": {
                "kind": "state",
                "subject": text,
                "target": "Records",
                "component": "form",
                "operation": "read",
                "provenance": provenance,
            },
        }
    )


def read(*texts: str) -> list[symptoms.Facts]:
    return symptoms.groups(LEX, [fact(t, i + 1) for i, t in enumerate(texts)])


def patterns(*texts: str) -> list[str]:
    return [
        item.pattern_id
        for group in read(*texts)
        for item in symptoms.recognize(LEX, group)
    ]


def signs(text: str) -> set[str]:
    return {hit.sign for hit in LEX.read(text) if not hit.denied}


def test_every_pattern_can_be_recognized_and_only_compares():
    known = {pattern.id for pattern in CATALOG.patterns}
    assert set(CATALOG.symptoms.recipes) == known
    assert set(CATALOG.symptoms.examples) == known
    for pattern_id, recipe in CATALOG.symptoms.recipes.items():
        assert recipe.compare.startswith("Compare "), pattern_id


@pytest.mark.parametrize(
    ("portuguese", "english", "expected"),
    [
        (
            "Cancelei a edição, mas ao reabrir o cadastro o nome novo ficou salvo",
            "I cancelled the edit, but on reopening the record the new name was kept",
            "STATE-004",
        ),
        (
            "Dividi R$ 100,00 em 3 parcelas de R$ 33,33",
            "I split 100.00 into 3 installments of 33.33",
            "RULE-004",
        ),
        (
            "Cliquei duas vezes em Enviar e apareceram dois pedidos iguais",
            "I double-clicked Submit and two identical orders appeared",
            "RACE-002",
        ),
    ],
)
def test_the_same_symptom_is_read_in_both_languages(portuguese, english, expected):
    assert expected in patterns(portuguese)
    assert expected in patterns(english)


@pytest.mark.parametrize(
    "texts",
    [
        ("A lista carregou",),
        ("The page opened and shows the menu",),
        ("Criei o registro e ele apareceu na lista",),
        ("Dividi R$ 90,00 em 3 parcelas de R$ 30,00",),
        ("Cliquei duas vezes em Enviar e só um pedido foi criado",),
        ("I cancelled the edit and the old name was still there, as expected",),
    ],
)
def test_a_plain_or_right_result_suggests_nothing(texts):
    assert patterns(*texts) == []


def test_a_help_text_or_a_denial_is_not_a_surprise():
    help_text = "The help says that duplicated orders are rejected with an error"
    assert patterns(help_text) == []
    denied = read("Não apareceu nenhum erro e nada ficou duplicado")
    assert not any(
        group.surprising(LEX, group.texts) - symptoms.ABSENCES for group in denied
    )


def test_a_doubtful_fact_asks_first():
    sure = read("Cancelei a edição, mas o nome novo ficou salvo")[0]
    unsure = read("Cancelei a edição, mas talvez o nome novo ficou salvo")[0]
    assert not symptoms.recognize(LEX, sure)[0].doubtful
    assert all(item.doubtful for item in symptoms.recognize(LEX, unsure))


def test_near_words_with_other_meanings_stay_apart():
    # validade (expiry) is not validação; retorno (coming back) is not devolução;
    # the Cancelar button is not a refund.
    assert "expired" not in signs("A validação do campo mostrou a mensagem")
    assert "reversal" not in signs("O retorno da busca trouxe três linhas")
    assert "reversal" not in signs("A janela tem os botões Salvar e Cancelar")
    assert "reversal" in signs("Pedi o estorno da compra")


def test_a_list_name_is_not_a_refusal():
    assert "refused" not in signs("The block list shows two rows")
    assert "refused" not in signs("A lista de bloqueio mostra duas linhas")
    assert "refused" in signs("The address was blocked")


def test_the_fact_that_shows_the_values_is_the_one_cited():
    group = read(
        "Pasting three addresses on separate lines adds three rows",
        "Adding Bob@Example.test when bob@example.test exists shows 'already listed'",
    )[0]
    found = {item.pattern_id: item for item in symptoms.recognize(LEX, group)}
    assert found["INPUT-009"].records[0] == f"OBS-{2:024d}"


@pytest.mark.parametrize(
    ("texts", "present"),
    [
        (("lan1 uses 10.1.0.0/16", "lan2 saved with 10.1.4.0/24"), True),
        (("lan1 uses 10.1.0.0/24", "lan2 saved with 10.2.0.0/24"), False),
        (("The field accepted 192.168.0.20",), False),
        (("Masks 255.255.255.0 and 255.255.0.0 are listed",), False),
    ],
)
def test_overlap_is_computed_from_the_networks_not_from_the_word_ip(texts, present):
    assert ("networks_overlap" in symptoms.computed_signs(texts)) is present


def test_reading_is_deterministic_and_keeps_the_original_text():
    text = "Cancelei a edição, mas o nome novo ficou salvo"
    first, second = read(text), read(text)
    assert first[0].hits == second[0].hits
    assert next(iter(first[0].texts.values())) == text


def _copy(tmp_path: Path) -> Path:
    root = tmp_path / "knowledge"
    shutil.copytree(ROOT / "knowledge", root)
    return root


def _edit(path: Path, change: Any) -> None:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


def test_symptoms_live_outside_the_search_index(tmp_path):
    """An index built before the symptoms existed keeps working, and so does an
    older version after a rollback: nothing here is stored in it."""
    index = tmp_path / "index.db"
    root = _copy(tmp_path)
    shutil.rmtree(root / "symptoms")
    older = load_catalog(root)
    assert older.symptoms is None
    make_index(index, older)
    assert fingerprint(older) == fingerprint(CATALOG)
    assert inspect_index(index, CATALOG).state == "valid"


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["recipes"].update({"NOPE-001": d["recipes"]["RULE-001"]}),
        lambda d: d["recipes"]["RULE-001"]["when"].append(["no_such_sign"]),
    ],
)
def test_a_name_that_does_not_exist_is_refused(tmp_path, change):
    root = _copy(tmp_path)
    _edit(root / "symptoms" / "recipes.yaml", change)
    with pytest.raises(CatalogValidationError):
        load_catalog(root)


def test_a_domain_rule_with_an_unknown_sign_is_refused(tmp_path):
    root = _copy(tmp_path)
    path = root / "domains" / "network.yaml"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("networks_overlap", "no_such_sign"), encoding="utf-8")
    with pytest.raises(CatalogValidationError) as refused:
        load_catalog(root)
    assert "unknown_sign" in {issue.code for issue in refused.value.issues}


@pytest.mark.parametrize(
    ("texts", "expected"),
    [
        # Said saved, but a fresh read says otherwise.
        (
            (
                "A tela mostrou 'Salvo' e a requisição respondeu 200",
                "Reabri o pedido e o valor antigo continua lá",
            ),
            "DATA-001",
        ),
        # Failed without telling the user.
        (
            ("Cliquei em Salvar e nada apareceu na tela; a requisição respondeu 500",),
            "RECOV-010",
        ),
        # Accepted and still pending is not a failure; nor is an empty success.
        (("A exportação respondeu 202 e a tela mostra 'em processamento'",), None),
        (("Excluí o rascunho e a requisição respondeu 204",), None),
        # An expected refusal and unrelated noise.
        (("Salvar sem o e-mail respondeu 422 e o campo mostrou 'obrigatório'",), None),
        (("O console mostra um aviso de fonte não carregada",), None),
    ],
    ids=["false-success", "silent-failure", "202", "204", "422", "noise"],
)
def test_screen_response_and_fresh_read_are_told_apart(texts, expected):
    found = patterns(*texts)
    assert expected in found if expected else found == []


def test_what_stayed_decides_whether_the_end_is_good():
    assert patterns("Cancelei a edição e o valor antigo continua lá") == []
    assert patterns("A edição foi salva e o valor novo continua lá") == []
    assert patterns("Cancelei a edição e o valor novo continua lá") == ["STATE-004"]


@pytest.mark.parametrize(
    ("status", "target", "offered"),
    [
        ("absent", "Records", False),
        ("out_of_scope", "Records", False),
        ("observed", "Records", True),
        ("absent", "Another screen", True),
        (None, "", True),
    ],
)
def test_a_capability_the_target_lacks_silences_the_symptom(status, target, offered):
    retrieval = SimpleNamespace(
        catalog=CATALOG,
        get_pattern={pattern.id: pattern for pattern in CATALOG.patterns}.__getitem__,
    )
    evidence = (
        (
            CapabilityEvidence(
                capability="non_persistent_draft", status=status, target=target
            ),
        )
        if status
        else ()
    )
    found = _symptom_candidates(
        SimpleNamespace(retrieval=retrieval),
        HypothesisQuery(
            objective="Explore the record editor",
            context=Query(capability_evidence=evidence),
            target_id="Records",
        ),
        read("Cancelei a edição, mas ao reabrir o cadastro o nome novo ficou salvo"),
        LEX,
    )
    assert ("STATE-004" in {item.pattern_ids[0] for item in found}) is offered
