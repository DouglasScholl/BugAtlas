"""Exploratory value model (R2 section 5.2) for session ranking.

The model orders candidates the hypothesis planner already produced. It reads
only candidate fields and persisted session records; it never creates
candidates, relationships, capabilities or expected results. Values are
explainable ranking signals, not defect probabilities.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field

from .hypothesis_planner import InvestigationCandidate
from .sessions.models import Investigation, SessionExport, Surface

WEIGHTS = {
    "significance": 0.25,
    "information_gain": 0.20,
    "relational_grounding": 0.15,
    "oracle_strength": 0.15,
    "evidence": 0.10,
    "novelty": 0.15,
}
EFFORT_MULTIPLIER = {"low": 1.00, "medium": 0.95, "high": 0.88}
# Agent-reported interaction units used only for per-candidate feasibility.
EFFORT_UNITS = {"low": 1, "medium": 3, "high": 6}
SAME_FAMILY = 0.85
SAME_SOURCE = 0.90
# After this many consecutive executions of one family, that family is demoted
# while another family is available (R2 gate: no run longer than three).
REPETITION_LIMIT = 3
REPETITION_FACTOR = 0.5
BASIC_TOP_LIMIT = 1
FIT_LIMIT = 1.6
TOP = 3

CHANGE = frozenset(
    {
        "approve",
        "cancel",
        "create",
        "delete",
        "import",
        "reject",
        "restore",
        "retry",
        "submit",
        "update",
    }
)
PERSISTENCE = frozenset({"synchronize"})
READ = frozenset({"read", "search", "filter", "export", "refresh"})
PRESENT = frozenset({"sort", "navigate"})

# Relationship kinds and invariant families grouped by the R2 significance class.
_CALCULATION = frozenset({"derived_calculation", "derived_value"})
_STATE_CHANGE = frozenset(
    {
        "state_dependent_operation",
        "state_transition",
        "workflow_transfer",
        "business_constraint",
        "operation_sequence",
        "operation_order",
        "reversibility",
        "idempotency",
        "recovery",
    }
)
_PERSISTENCE = frozenset(
    {
        "cross_feature_persistence",
        "shared_data",
        "persistence",
        "view_consistency",
        "parent_child",
        "dependent_attribute",
        "configuration_dependent",
        "equivalent_operations",
    }
)
_VALIDATION = frozenset({"boundary"})
# Domain rules carry the functional risk their catalog entry states.
_RISK = {"critical": 1.0, "high": 0.9, "medium": 0.75, "low": 0.55}
_VALIDATION_CONDITIONS = frozenset({"boundary_values", "invalid_transition"})
_WORD = re.compile(r"[a-z0-9]+")


def operation_class(operation: str | None) -> str:
    if operation in CHANGE:
        return "change"
    if operation in PERSISTENCE:
        return "persistence"
    if operation in READ:
        return "read"
    if operation in PRESENT:
        return "present"
    return "other"


@dataclass(frozen=True)
class Area:
    """The functional area a candidate exercises, from records only."""

    target: str | None
    component: str | None
    operations: tuple[str, ...]
    condition: str | None

    @property
    def operation_class(self) -> str:
        classes = {operation_class(item) for item in self.operations}
        for name in ("change", "persistence", "read", "present"):
            if name in classes:
                return name
        return "other"


@dataclass(frozen=True)
class _Cited:
    target: str | None
    component: str | None
    operation: str | None
    condition: str | None
    revision: int


def _text(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _cited(session: SessionExport) -> dict[str, _Cited]:
    result: dict[str, _Cited] = {}
    for record in session.observations:
        raw = record.document.get("observation", {})
        if not isinstance(raw, dict):
            continue
        result[record.id] = _Cited(
            _text(raw.get("target")),
            _text(raw.get("component")),
            _text(raw.get("operation")),
            _text(raw.get("condition")),
            max(record.created_revision, record.updated_revision),
        )
    return result


def candidate_area(
    candidate: InvestigationCandidate,
    surface: Surface | None = None,
    cited: dict[str, _Cited] | None = None,
) -> Area:
    """Prefer the anchored surface; otherwise use candidate and cited records."""
    records = [
        cited[item]
        for item in sorted(candidate.observation_ids)
        if cited and item in cited
    ]
    if surface is not None:
        operations = tuple(candidate.operation_scope) or (surface.operation,)
        return Area(
            surface.target,
            surface.component,
            tuple(sorted({*operations, surface.operation})),
            surface.condition,
        )
    component = candidate.primary_component or next(
        (item.component for item in records if item.component), None
    )
    operations = tuple(candidate.operation_scope) or tuple(
        sorted({item.operation for item in records if item.operation})
    )
    target = candidate.target_id or next(
        (item.target for item in records if item.target), None
    )
    condition = next((item.condition for item in records if item.condition), None)
    return Area(target, component, operations, condition)


def area_family(
    candidate: InvestigationCandidate, surface: Surface | None = None
) -> tuple[str, str]:
    """Family = component x operation class (R2 section 5.2, novelty)."""
    area = candidate_area(candidate, surface)
    return area.component or "unanchored", area.operation_class


def _family(area: Area) -> tuple[str, str]:
    return area.component or "unanchored", area.operation_class


def is_basic(candidate: InvestigationCandidate, surface: Surface | None = None) -> bool:
    """A direct catalog recipe that only reads or presents data."""
    if candidate.source == "domain" and candidate.pattern_ids[:1] in {
        ("UNIV-003",),
        ("UNIV-004",),
    }:
        return True
    if candidate.source != "catalog" or candidate.rule_id:
        return False
    operations = tuple(candidate.operation_scope) or (
        (surface.operation,) if surface is not None else ()
    )
    return bool(operations) and all(
        operation_class(item) in {"read", "present"} for item in operations
    )


def _executed(item: Investigation) -> bool:
    return item.status in {"finished", "blocked"} or item.outcome != "not_evaluated"


def _words(*values: str | None) -> set[str]:
    return {
        word
        for value in values
        if value
        for word in _WORD.findall(value.casefold().replace("_", " "))
        if len(word) > 2
    }


@dataclass
class RankingContext:
    """Session-derived inputs shared by every candidate in one ranking call."""

    cited: dict[str, _Cited]
    relation_count: Counter[str]
    executed: tuple[Investigation, ...]
    executed_families: Counter[tuple[str, str]]
    family_revision: dict[tuple[str, str], int]
    covered: set[str]
    last_outcome_revision: int
    goal_words: set[str]
    streak: tuple[tuple[str, str] | None, int]
    surface_of: Callable[[InvestigationCandidate], Surface | None] | None = None
    areas: dict[str, Area] = field(default_factory=dict)

    @classmethod
    def build(
        cls,
        session: SessionExport,
        *,
        focus: str | None = None,
        surface_of: Callable[[InvestigationCandidate], Surface | None] | None = None,
    ) -> RankingContext:
        cited = _cited(session)
        relation_count: Counter[str] = Counter()
        for relationship in session.relationships:
            for target in {
                cited[item].target
                for item in relationship.observation_ids
                if item in cited and cited[item].target
            }:
                if target:
                    relation_count[target] += 1
        executed = tuple(item for item in session.investigations if _executed(item))
        families: Counter[tuple[str, str]] = Counter()
        family_revision: dict[tuple[str, str], int] = {}
        covered: set[str] = set()
        for item in executed:
            family = (item.surface.component, operation_class(item.surface.operation))
            families[family] += 1
            revision = item.outcome_revision or item.context_revision
            family_revision[family] = max(family_revision.get(family, 0), revision)
            covered.update(_dimensions_of_surface(item.surface))
            covered.update(f"rel:{rel}" for rel in item.spec.planned_relationship_ids)
        last = max(
            (item.outcome_revision or item.context_revision for item in executed),
            default=0,
        )
        ordered = [
            (item.surface.component, operation_class(item.surface.operation))
            for item in sorted(
                executed,
                key=lambda record: (
                    record.outcome_revision or record.context_revision,
                    record.updated_at,
                    record.id,
                ),
            )
        ]
        run = 0
        for family in reversed(ordered):
            if family != ordered[-1]:
                break
            run += 1
        return cls(
            cited=cited,
            relation_count=relation_count,
            executed=executed,
            executed_families=families,
            family_revision=family_revision,
            covered=covered,
            last_outcome_revision=last,
            goal_words=_words(focus, session.session.charter),
            streak=(ordered[-1] if ordered else None, run),
            surface_of=surface_of,
        )

    def area(self, candidate: InvestigationCandidate) -> Area:
        if candidate.id not in self.areas:
            surface = self.surface_of(candidate) if self.surface_of else None
            self.areas[candidate.id] = candidate_area(candidate, surface, self.cited)
        return self.areas[candidate.id]

    def family(self, candidate: InvestigationCandidate) -> tuple[str, str]:
        return _family(self.area(candidate))


def _dimensions_of_surface(surface: Surface) -> set[str]:
    values = {
        f"target:{surface.target}",
        f"component:{surface.target}/{surface.component}",
        f"operation:{surface.target}/{surface.component}/{surface.operation}",
    }
    if surface.condition:
        values.add(f"condition:{surface.target}/{surface.condition}")
    return values


def _dimensions(candidate: InvestigationCandidate, area: Area) -> set[str]:
    values: set[str] = set()
    if area.target:
        values.add(f"target:{area.target}")
        if area.component:
            values.add(f"component:{area.target}/{area.component}")
            values.update(
                f"operation:{area.target}/{area.component}/{item}"
                for item in area.operations
            )
        if area.condition:
            values.add(f"condition:{area.target}/{area.condition}")
    values.update(f"rel:{item}" for item in candidate.relationship_ids)
    return values


def _semantic(candidate: InvestigationCandidate) -> set[str]:
    return (
        {
            value
            for value in (candidate.invariant_family, candidate.deduplication_context)
            if value
        }
        if candidate.source != "catalog"
        else set()
    )


def significance(
    candidate: InvestigationCandidate, area: Area, context: RankingContext
) -> float:
    base = {
        "change": 0.9,
        "persistence": 0.8,
        "read": 0.4,
        "present": 0.3,
    }.get(area.operation_class, 0.3)
    semantic = _semantic(candidate)
    if candidate.risk and (
        candidate.source == "domain"
        or (candidate.source == "catalog" and candidate.fact_key)
    ):
        base = max(base, _RISK[candidate.risk])
    if semantic & (_CALCULATION | _STATE_CHANGE):
        base = max(base, 0.9)
    elif semantic & _PERSISTENCE:
        base = max(base, 0.8)
    elif semantic & _VALIDATION or area.condition in _VALIDATION_CONDITIONS:
        base = max(base, 0.6)
    if area.target and context.relation_count[area.target] >= 2:
        base += 0.1
    if context.goal_words & _words(area.target, area.component, *area.operations):
        base += 0.1
    return min(1.0, base)


def information_gain(
    candidate: InvestigationCandidate, area: Area, context: RankingContext
) -> float:
    if candidate.strategy == "verify_suspected_defect":
        return 1.0
    dimensions = _dimensions(candidate, area)
    gain = len(dimensions - context.covered) / len(dimensions) if dimensions else 0.5
    newer = any(
        context.cited[item].revision > context.last_outcome_revision
        for item in candidate.observation_ids
        if item in context.cited
    )
    if newer and context.executed:
        gain += 0.2
    return min(1.0, gain)


def relational_grounding(candidate: InvestigationCandidate) -> float:
    if candidate.source == "invariant":
        if candidate.relationship_ids:
            return 1.0 if candidate.state == "ready" else 0.8
        return 0.6
    if candidate.source == "relationship":
        return 0.8
    if candidate.source == "domain":
        if candidate.deduplication_context.startswith("relation:"):
            # A relation between two entities the session itself observed.
            return 0.9 if candidate.state == "ready" else 0.7
        # Grounded in the session's own observations of the capability.
        return 0.7 if candidate.state == "ready" else 0.5
    if candidate.source == "catalog" and candidate.fact_key:
        # A catalog pattern anchored to one of the session's own readings is
        # grounded the same way as domain knowledge about an observed capability.
        return 0.7 if candidate.state == "ready" else 0.5
    return 0.5 if candidate.rule_id else 0.3


def oracle_strength(candidate: InvestigationCandidate) -> float:
    if candidate.strategy == "verify_suspected_defect":
        return 1.0
    return {
        "stated_requirement": 1.0,
        "observed_relationship": 0.7,
        "catalog_rule": 0.6,
        "catalog_pattern": 0.6,
        "domain_knowledge": 0.55,
        "exploratory": 0.3,
    }[candidate.oracle_provenance]


def evidence(candidate: InvestigationCandidate) -> float:
    return {"ready": 1.0, "conditional": 0.5, "context_discovery": 0.2}.get(
        candidate.state, 0.0
    )


def novelty(area: Area, context: RankingContext) -> float:
    family = _family(area)
    count = context.executed_families[family]
    value = 0.5**count
    if count and any(
        record.revision > context.family_revision.get(family, 0)
        and (area.target is None or record.target == area.target)
        and (area.component is None or record.component == area.component)
        for record in context.cited.values()
    ):
        value += 0.25
    return min(1.0, value)


@dataclass(frozen=True)
class Valuation:
    priority: float
    factors: dict[str, float]
    family: tuple[str, str]
    basic: bool
    repeated: bool = False

    def signals(self, effort: str) -> tuple[str, ...]:
        names = {
            "significance": "S",
            "information_gain": "G",
            "relational_grounding": "R",
            "oracle_strength": "O",
            "evidence": "E",
            "novelty": "N",
        }
        parts = " ".join(f"{names[key]}={self.factors[key]:.2f}" for key in WEIGHTS)
        return (
            f"value model v2: {parts}; effort={effort} x{EFFORT_MULTIPLIER[effort]:.2f}",
            f"family={'/'.join(self.family)}",
            *(
                (
                    f"family executed {REPETITION_LIMIT} times in a row; demoted x{REPETITION_FACTOR} while other families are available",
                )
                if self.repeated
                else ()
            ),
        )


def valuate(candidate: InvestigationCandidate, context: RankingContext) -> Valuation:
    area = context.area(candidate)
    factors = {
        "significance": significance(candidate, area, context),
        "information_gain": information_gain(candidate, area, context),
        "relational_grounding": relational_grounding(candidate),
        "oracle_strength": oracle_strength(candidate),
        "evidence": evidence(candidate),
        "novelty": novelty(area, context),
    }
    value = sum(WEIGHTS[key] * factors[key] for key in WEIGHTS)
    priority = 100.0 * value * EFFORT_MULTIPLIER[candidate.effort]
    if candidate.source == "domain" and is_basic(candidate):
        priority *= 0.55
    if candidate.fit is not None:
        # Two ideas about the same facts: the one they describe more closely first.
        priority *= min(FIT_LIMIT, candidate.fit)
    surface = context.surface_of(candidate) if context.surface_of else None
    return Valuation(
        round(priority, 4),
        factors,
        _family(area),
        is_basic(candidate, surface),
    )


def gates(
    basic: InvestigationCandidate,
    conditional: InvestigationCandidate,
    context: RankingContext,
) -> bool:
    """A ready basic check that establishes a conditional candidate's prerequisite.

    The link is only taken from records: the conditional candidate must be on,
    or cite an observation on, the same target and component, and a stated
    prerequisite must name one of the basic check's operations. Generic
    prerequisite wording ("verify ...") is not a link.
    """
    if basic.state != "ready" or conditional.state != "conditional":
        return False
    area = context.area(basic)
    if not area.target or not area.component:
        return False
    cited = [
        context.cited[item]
        for item in conditional.observation_ids
        if item in context.cited
    ]
    same_place = any(
        record.target == area.target and record.component == area.component
        for record in cited
    ) or (
        conditional.target_id == area.target
        and conditional.primary_component == area.component
    )
    if not same_place:
        return False
    text = " ".join(conditional.prerequisites).casefold()
    names_operation = any(
        re.search(rf"\b{re.escape(item)}\b", text) for item in area.operations
    )
    return names_operation
