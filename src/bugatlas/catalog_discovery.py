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


def evidence_steps(pattern: DefectPattern) -> list[str]:
    """Evidence-only steps that still say what to look for.

    The pattern's expected behavior is quoted as the comparison basis; it is a
    description of the product, never an instruction, and the steps act only
    on the cited readings.
    """
    expected = " ".join(pattern.expected_behavior.split())
    if len(expected) > 150:
        expected = expected[:149].rstrip() + "…"
    return [
        EVIDENCE_ONLY[0],
        f"Compare the cited reading with the documented expectation: {expected}",
        EVIDENCE_ONLY[1],
    ]


def retrieval_recipe(
    pattern: DefectPattern,
    observations: tuple[Observation, ...],
    target: str | None,
    support: dict[str, frozenset[str]] | None = None,
) -> tuple[DirectExploration, Observation] | None:
    """Anchor a strongly retrieved pattern to the observed reading that supports it.

    The caller decides which patterns are strong enough and, in ``support``,
    which readings share the pattern's distinctive words. Among the readings of
    a surface the pattern covers, the one with the most support wins (newest
    first on ties), so a recent unrelated reading never becomes the anchor.
    Without any supporting reading on this target there is no anchor. The
    action scope is the anchor's own component and operation, and the
    procedure is evidence-only, never the pattern's authored exploration.
    """
    support = support or {}
    if not support:
        return None
    best: Observation | None = None
    for record in _anchors(pattern, observations, target):
        item = record.observation
        if not item.component or not item.operation:
            continue
        if best is None or len(support.get(record.id, ())) > len(
            support.get(best.id, ())
        ):
            best = record
    if best is None:
        return None
    item = best.observation
    assert item.component and item.operation
    return DirectExploration(
        component=item.component,
        operations=[item.operation],
        procedure=evidence_steps(pattern),
    ), best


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
            procedure=evidence_steps(pattern),
        ), record
    return None
