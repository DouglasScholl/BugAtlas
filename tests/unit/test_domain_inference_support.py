"""Vocabulary before ranking (TASK-074): an inferred domain needs independent support.

One ambiguous phrase ("grade", "nota", "página", "espaço") must not add a second
domain to a declared product. Genuine school, document and hybrid inventories
keep their inference. No domain is blocked by product name.
"""

import pytest

from bugatlas.domain_classification import classify_evidence
from tests.unit.test_domain_classification import DOMAINS, labels, rec

FIREWALL = (("Firewall",), ("utm", "firewall"))


def classify(texts, declared=FIREWALL):
    return labels(
        classify_evidence(
            *declared, DOMAINS, [rec(str(i), t) for i, t in enumerate(texts, 1)]
        )
    )


@pytest.mark.parametrize(
    ("text", "domain"),
    [
        ("Grade de horários com nota sobre o limite de faixas", "education"),
        ("Página do cadastro com espaço no nome", "content_documents"),
    ],
)
def test_single_ambiguous_phrase_does_not_add_a_domain(text, domain):
    assert classify([text]) == {"cybersecurity": "declared"}
    assert domain not in classify([text, "Regra 4 usa o objeto de rede LAN"])


@pytest.mark.parametrize(
    ("texts", "domain"),
    [
        (
            [
                "Turma 3A com alunos matriculados e notas no boletim",
                "Média final do aluno calculada a partir das notas bimestrais",
            ],
            "education",
        ),
        (
            [
                "Boletim do aluno mostra notas bimestrais, média final e situação de aprovação da turma"
            ],
            "education",
        ),
        (
            [
                "Documento contrato.pdf na pasta Jurídico com versão 3",
                "Pasta Jurídico lista documentos e versões anteriores",
            ],
            "content_documents",
        ),
        (
            ["Documento anexado na pasta mostra versão, autor e histórico de revisões"],
            "content_documents",
        ),
    ],
)
def test_genuine_evidence_keeps_the_inference(texts, domain):
    assert classify(texts).get(domain) == "inferred"
    assert classify(texts, ((), ())).get(domain) == "inferred"


def test_hybrid_inventory_keeps_both_domains():
    found = classify(
        [
            "Pedido de venda gera fatura e pagamento",
            "Fatura mostra imposto e desconto do pedido",
            "Turma de treinamento com alunos matriculados e notas no boletim",
        ],
        ((), ()),
    )
    assert "education" in found and "financial" in found
