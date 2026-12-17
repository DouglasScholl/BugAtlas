"""Evidence-only discovery for patterns without reviewed execution recipes."""

from __future__ import annotations

from .domain_intelligence import fold, hits, observation_text
from .knowledge.models import DefectPattern, DirectExploration
from .sessions.observations import Observation

# Recognition only. None of these terms become authorization coordinates.
_HINTS = {
    "INPUT-011": (
        ("erro 500", "server error", "http 500"),
        ("invalid", "invalido", "long", "longo", "grande"),
    ),
    "DATA-014": (
        ("dependente", "dependent", "filho", "child"),
        ("removido", "excluido", "removed", "cancelled", "cancelado"),
    ),
    "INPUT-004": (
        ("limite", "boundary", "maximum", "maximo"),
        ("inclusivo", "inclusive", "rejeitado", "rejected"),
    ),
    "INPUT-005": (("caracteres", "characters"), ("bytes", "length", "comprimento")),
    "DATA-011": (
        ("ordem", "order"),
        ("preservada", "preserved", "alterada", "changed"),
        ("reabrir", "reopened", "salvar", "save"),
    ),
}


def mechanism_match(pattern: DefectPattern, text: str) -> bool:
    """Require an explicit mechanism, not a category, component or isolated noun."""
    words = fold(text)
    if hits(words, (pattern.id, pattern.name)):
        return True
    groups = _HINTS.get(pattern.id)
    if groups and all(hits(words, group) for group in groups):
        return True
    # A distinctive contiguous fragment of the title or an authored symptom.
    for phrase in (pattern.name, *pattern.signals):
        tokens = fold(phrase).split()
        for i in range(len(tokens) - 3):
            fragment = tokens[i : i + 4]
            if (
                sum(len(word) > 4 for word in fragment) >= 3
                and f" {' '.join(fragment)} " in words
            ):
                return True
    return False


def discovery_recipe(
    pattern: DefectPattern, observations: tuple[Observation, ...], target: str | None
) -> tuple[DirectExploration, Observation] | None:
    """One actual pair only. Do not promote a catalog recipe or execute free text."""
    app = pattern.applicability
    for record in reversed(observations):
        item = record.observation
        if (
            item.provenance != "observed"
            or item.target != target
            or item.capability_status in {"out_of_scope", "absent", "inferred"}
            or not item.component
            or item.component not in app.components
            or not item.operation
            or item.operation not in app.operations
        ):
            continue
        if not mechanism_match(pattern, observation_text(record)):
            continue
        return DirectExploration(
            component=item.component,
            operations=[item.operation],
            procedure=[
                "Use the cited reading only. Check applicability and exceptions against the documented product behavior.",
                "Compare the recorded evidence with the expected behavior, including scope and timing. If a precondition is missing, record the gap before any further action.",
            ],
        ), record
    return None
