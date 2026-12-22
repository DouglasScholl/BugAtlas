"""Reading what a tester's facts say happened, in Portuguese and English (TASK-083)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest
import yaml

from bugatlas import fact_signs
from bugatlas.knowledge import load_catalog
from bugatlas.knowledge.catalog import CatalogValidationError
from bugatlas.retrieval_index import fingerprint, inspect_index, make_index
from bugatlas.sessions.observations import Observation

ROOT = Path(__file__).resolve().parents[2]
CATALOG = load_catalog(ROOT / "knowledge")
assert CATALOG.signs is not None
LEX = fact_signs.lexicon(CATALOG.signs)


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


def read(*texts: str) -> list[fact_signs.Facts]:
    return fact_signs.groups(LEX, [fact(t, i + 1) for i, t in enumerate(texts)])


def surprises(*texts: str) -> set[str]:
    return {
        name
        for group in read(*texts)
        for name in group.surprising(LEX, group.texts) - fact_signs.ABSENCES
    }


def closed(*texts: str) -> bool:
    return all(group.closed(LEX) for group in read(*texts))


def signs(text: str) -> set[str]:
    return {hit.sign for hit in LEX.read(text) if not hit.denied}


def test_a_help_text_or_a_denial_is_not_a_surprise():
    help_text = "The help says that duplicated orders are rejected with an error"
    assert surprises(help_text) == set()
    assert surprises("Não apareceu nenhum erro e nada ficou duplicado") == set()


def test_a_list_name_is_not_a_refusal():
    assert "view_fails" not in signs("The block list shows two rows")
    assert "view_fails" not in signs("A lista de bloqueio mostra duas linhas")
    assert "view_fails" in signs("The address was blocked")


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
    assert ("networks_overlap" in fact_signs.computed_signs(texts)) is present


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


def test_signs_live_outside_the_search_index(tmp_path):
    """An index built before the signs existed keeps working, and so does an
    older version after a rollback: nothing here is stored in it."""
    index = tmp_path / "index.db"
    root = _copy(tmp_path)
    shutil.rmtree(root / "signs")
    older = load_catalog(root)
    assert older.signs is None
    make_index(index, older)
    assert fingerprint(older) == fingerprint(CATALOG)
    assert inspect_index(index, CATALOG).state == "valid"


def test_a_domain_rule_with_an_unknown_sign_is_refused(tmp_path):
    root = _copy(tmp_path)
    path = root / "domains" / "network.yaml"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("networks_overlap", "no_such_sign"), encoding="utf-8")
    with pytest.raises(CatalogValidationError) as refused:
        load_catalog(root)
    assert "unknown_sign" in {issue.code for issue in refused.value.issues}


@pytest.mark.parametrize(
    "texts",
    [
        ("A lista carregou",),
        ("The page opened and shows the menu",),
        ("Criei o registro e ele apareceu na lista",),
        ("Cliquei duas vezes em Enviar e só um pedido foi criado",),
        ("I cancelled the edit and the old name was still there, as expected",),
    ],
)
def test_a_plain_or_right_result_is_no_surprise(texts):
    assert surprises(*texts) == set()


@pytest.mark.parametrize(
    "text",
    [
        "Cliquei duas vezes em Enviar e apareceram dois pedidos duplicados",
        "I clicked Submit twice and got duplicated orders",
        "Cliquei em Salvar e nada apareceu na tela; a requisição respondeu 500",
        "I saved it, but the old value is back",
    ],
)
def test_a_surprise_is_read_in_both_languages(text):
    assert surprises(text)


def test_what_stayed_decides_whether_the_end_is_good():
    assert closed("Cancelei a edição e o valor antigo continua lá")
    assert closed("A edição foi salva e o valor novo continua lá")
    assert not closed("Cancelei a edição e o valor novo continua lá")
    assert not closed(
        "A tela mostrou 'Salvo' e a requisição respondeu 200",
        "Reabri o pedido e o valor antigo continua lá",
    )
