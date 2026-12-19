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


def _anchors(
    pattern: DefectPattern, observations: tuple[Observation, ...], target: str | None
) -> list[Observation]:
    """Observed readings, newest first, on a surface the pattern covers."""
    app = pattern.applicability
    return [
        record
        for record in reversed(observations)
        if record.observation.provenance == "observed"
        and record.observation.target == target
        and record.observation.capability_status
        not in {"out_of_scope", "absent", "inferred"}
        and record.observation.component in app.components
        and record.observation.operation in app.operations
    ]


# Evidence-only steps. A catalog procedure can need operations the session did
# not authorize (create, configure), so an anchored pattern never carries it.
EVIDENCE_ONLY = (
    "Use the cited reading only. Check applicability and exceptions against the documented product behavior.",
    "Compare the recorded evidence with the expected behavior, including scope and timing. If a precondition is missing, record the gap before any further action.",
)


def retrieval_recipe(
    pattern: DefectPattern, observations: tuple[Observation, ...], target: str | None
) -> tuple[DirectExploration, Observation] | None:
    """Anchor a strongly retrieved pattern to one observed reading it covers.

    The caller decides which patterns are strong enough; this only finds the
    pair. The action scope is the reading's own component and operation, and
    the procedure is evidence-only, never the pattern's authored exploration.
    """
    for record in _anchors(pattern, observations, target):
        item = record.observation
        if not item.component or not item.operation:
            continue
        return DirectExploration(
            component=item.component,
            operations=[item.operation],
            procedure=list(EVIDENCE_ONLY),
        ), record
    return None


def discovery_recipe(
    pattern: DefectPattern, observations: tuple[Observation, ...], target: str | None
) -> tuple[DirectExploration, Observation] | None:
    """One actual pair only. Do not promote a catalog recipe or execute free text."""
    for record in _anchors(pattern, observations, target):
        item = record.observation
        if not item.component or not item.operation:
            continue
        if not mechanism_match(pattern, observation_text(record)):
            continue
        return DirectExploration(
            component=item.component,
            operations=[item.operation],
            procedure=list(EVIDENCE_ONLY),
        ), record
    return None
