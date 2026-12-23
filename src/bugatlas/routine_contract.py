"""Flat routine (v2 and opt-in v3) MCP contracts and their compact JSON Schemas.

The routine profile publishes five tools whose arguments sit at the top level.
Every material validation rule stays visible in the published schema: lengths,
patterns, enums and required fields. Compaction removes only ``null`` branches
of optional fields, ``null`` defaults and titles, which carry no constraint.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    WrapValidator,
    model_validator,
)
from pydantic.json_schema import SkipJsonSchema

from .sessions.models import Charter, Text, sanitized

CONTRACT_VERSION = "routine-2"


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


type Term = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
    AfterValidator(sanitized),
]
# An optional Term that tolerates an explicit null yet publishes only the Term
# (no anyOf/null branch): the schema grows by tens of bytes, not hundreds.
type OptionalTerm = Annotated[
    Term,
    WrapValidator(lambda value, handler: None if value is None else handler(value)),
]
type Short = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=300),
    AfterValidator(sanitized),
]
type Line = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    AfterValidator(sanitized),
]


def _label(value: str) -> str:
    if ".." in value:
        raise ValueError("Evidence labels cannot contain '..'.")
    return sanitized(value)


# A session evidence label: a file base name or short tag, never a path or URL.
# The server derives the opaque handle; the label itself is not stored.
type EvidenceLabel = Annotated[
    str,
    StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$"),
    AfterValidator(_label),
]
type Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{0,39}$")]
type CandidateID = Annotated[str, StringConstraints(pattern=r"^HYP-[0-9a-f]{24}$")]
type PendingRef = Annotated[str, StringConstraints(pattern=r"^PND-[0-9a-f]{12}$")]
type DetailRef = Annotated[
    str, StringConstraints(pattern=r"^(HYP-[0-9a-f]{24}|blocked)$")
]
type SessionRef = Annotated[str, StringConstraints(pattern=r"^SES-[0-9a-f]{32}$")]
type InvestigationRef = Annotated[str, StringConstraints(pattern=r"^INV-[0-9a-f]{32}$")]
type ObservationRef = Annotated[
    str, StringConstraints(pattern=r"^OBS-[0-9a-f]{24,32}$")
]
type RequestKey = Annotated[
    str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$")
]
type Revision = Annotated[int, Field(strict=True, ge=1)]
type Confidence = Literal["low", "medium", "high"]
type Labels = Annotated[tuple[EvidenceLabel, ...], Field(max_length=8)]


class Observation(Contract):
    text: Short
    target: Term | None = None
    component: Term | None = None
    operation: Term | None = None
    condition: Term | None = None
    state: Term | None = None
    entity: OptionalTerm = None  # type: ignore[assignment]
    attribute: OptionalTerm = None  # type: ignore[assignment]
    basis: OptionalTerm = None  # type: ignore[assignment]
    value: Annotated[str, StringConstraints(max_length=200)] | float | bool | None = (
        None
    )
    values: Annotated[tuple[Term, ...], Field(max_length=12)] = ()
    source: Literal["observed", "requirement", "inferred"] = Field(
        default="observed",
        description="Default observed; requirement=stated; inferred needs confidence",
    )
    confidence: Confidence | None = None
    absent: bool = Field(default=False, description="Looked for and not found.")
    cleanup: bool = Field(default=False, description="Only undoes your own change.")
    evidence: Labels = ()
    key: Key | None = Field(default=None, description="Batch-local name for relations.")

    @model_validator(mode="after")
    def inferred_confidence(self) -> Self:
        if self.source == "inferred" and self.confidence is None:
            raise ValueError("Inferred observations require confidence.")
        return self


type ObservationItem = Short | Observation
type Observations = Annotated[tuple[ObservationItem, ...], Field(max_length=30)]


class Relation(Contract):
    kind: Term = Field(description="Any words.")
    between: Annotated[
        tuple[
            Annotated[
                str,
                StringConstraints(
                    pattern=r"^(OBS-[0-9a-f]{24,32}|[a-z][a-z0-9_-]{0,39})$"
                ),
            ],
            ...,
        ],
        Field(min_length=2, max_length=12),
    ] = Field(description="Keys or OBS- IDs.")
    text: Short | None = None
    source: Literal["observed", "requirement", "inferred"] = "inferred"
    confidence: Confidence | None = None

    @model_validator(mode="after")
    def inferred_confidence(self) -> Self:
        if self.source == "inferred" and self.confidence is None:
            raise ValueError("Inferred relations require confidence.")
        return self


class Allow(Contract):
    component: Term
    operations: Annotated[tuple[Term, ...], Field(min_length=1, max_length=16)]


# Check raw strings before the usual whitespace normalization.
type PlanTerm = Annotated[
    Term, BeforeValidator(lambda v: sanitized(v) if isinstance(v, str) else v)
]
type Terms = Annotated[tuple[PlanTerm, ...], Field(max_length=16)]


class PlanRow(Contract):
    target: PlanTerm
    component: PlanTerm
    operations: Annotated[Terms, Field(min_length=1)]
    conditions: Terms = ()
    discover_components: bool = Field(default=False, strict=True)
    discover_conditions: bool = Field(default=False, strict=True)


type Plan = Annotated[tuple[PlanRow, ...], Field(min_length=1, max_length=128)]


class Exclusions(Contract):
    targets: Annotated[tuple[PlanTerm, ...], Field(max_length=12)] = ()
    operations: Terms = ()
    conditions: Terms = ()


class RoutineTarget(Contract):
    label: Term
    allow: Annotated[tuple[Allow, ...], Field(min_length=1, max_length=16)] = Field(
        description="Exact component/operation pairs; nothing else is allowed."
    )
    conditions: Annotated[tuple[Term, ...], Field(max_length=16)] = ()
    discover_components: bool = Field(
        default=False,
        description="New components may be observed; they gain no operations.",
    )
    discover_conditions: bool = False


class Restriction(Contract):
    text: Text = Field(
        description="Same clause as scope.statement. Not a paraphrase or a permission."
    )
    excluded_operations: Annotated[tuple[Term, ...], Field(max_length=16)] = ()
    excluded_targets: Annotated[tuple[Term, ...], Field(max_length=12)] = ()
    excluded_conditions: Annotated[tuple[Term, ...], Field(max_length=16)] = ()


class Scope(Contract):
    statement: Charter = Field(
        description=(
            "One line inside scope, max 2000. No URL or control character. "
            "Keep every permission and prohibition."
        )
    )
    environment: Term = Field(description="Label, max 100 characters. No URL.")
    targets: Annotated[tuple[RoutineTarget, ...], Field(min_length=1, max_length=8)]
    restrictions: Annotated[tuple[Restriction, ...], Field(max_length=8)] = Field(
        description="Same clauses as the statement, with exclusions. [] if none."
    )


class Effort(Contract):
    investigations: Annotated[int, Field(strict=True, ge=1, le=100)] | None = None
    minutes: Annotated[int, Field(strict=True, ge=1, le=480)] | None = None


class EvidenceNote(Contract):
    ref: EvidenceLabel
    shows: Line


class Finding(Contract):
    # Optional here so one check can list every gap; the published schema still
    # says what a finding needs.
    model_config = ConfigDict(
        json_schema_extra={"required": ["title", "steps", "confidence_rationale"]}
    )
    title: Line | None = None
    steps: Annotated[tuple[Line, ...], Field(max_length=12)] = ()
    expected: Text | None = None
    reproducibility: Line | None = None
    impact: Line | None = None
    severity: Literal["low", "medium", "high", "critical"] | None = None
    severity_rationale: Line | None = None
    confidence_rationale: Line | None = None


class Discovery(Contract):
    target: Term | None = None
    component: Term
    operation: Term
    condition: Term | None = None
    title: Line
    expected: Short
    expected_source: Line
    # The tool description says the first ID is the executed step.
    observation_ids: Annotated[
        tuple[ObservationRef, ...], Field(min_length=1, max_length=12)
    ]


class Outcome(Contract):
    candidate: CandidateID | None = None
    discovery: Discovery | None = None
    outcome: Literal[
        "passed", "suspected_defect", "confirmed_defect", "blocked", "inconclusive"
    ]
    summary: Text
    # The tool description says what goes here.
    variations: Annotated[tuple[Line, ...], Field(max_length=12)] = ()
    evidence: Annotated[tuple[EvidenceNote, ...], Field(max_length=8)] = ()
    oracle_source: Line | None = None
    confidence: Confidence | None = None
    blocked_reason: Short | None = None
    finding: Finding | None = None
    corrects: PendingRef | None = None
    # The saved investigation this result continues or repeats.
    follows: InvestigationRef | None = None


# Stored when an own test does not say what varied: it was run, so it is saved, and the
# gap stays visible instead of costing the whole batch (TASK-085 triage).
NOT_REPORTED = "Variations not reported"


def outcome_problems(item: Outcome) -> tuple[list[str], list[str]]:
    """Every cross-field gap of one result, never only the first."""
    missing: list[str] = []
    conflicts: list[str] = []
    if (item.candidate is None) == (item.discovery is None):
        conflicts.append("give exactly one of candidate or discovery")
    if item.outcome == "blocked" and not item.blocked_reason:
        missing.append("blocked_reason")
    if item.outcome != "blocked" and item.blocked_reason:
        conflicts.append("blocked_reason only with blocked")
    if item.discovery and item.outcome == "blocked":
        conflicts.append("an own test cannot be blocked; use inconclusive")
    confirmed = item.outcome == "confirmed_defect"
    if confirmed and not item.evidence:
        missing.append("evidence")
    if confirmed and item.finding is None:
        missing += [
            "finding.title",
            "finding.steps",
            "finding.confidence_rationale",
            "finding.reproducibility",
        ]
    if item.finding:
        if item.outcome not in {"suspected_defect", "confirmed_defect"}:
            conflicts.append("finding only with a defect outcome")
        for name in ("title", "steps", "confidence_rationale"):
            if not getattr(item.finding, name):
                missing.append(f"finding.{name}")
        if confirmed and not item.finding.reproducibility:
            missing.append("finding.reproducibility")
        if item.finding.severity and not item.finding.severity_rationale:
            missing.append("finding.severity_rationale")
    if (confirmed or item.finding) and item.confidence is None:
        missing.append("confidence")
    return missing, conflicts


def group_problems(found: list[list[str]]) -> tuple[tuple[str, tuple[int, ...]], ...]:
    """Item indexes by problem: ``("evidence", (0, 2))``.

    Keyed by problem because those are few and fixed, so ten items with ten
    different combinations still have a bounded size.
    """
    groups: dict[str, list[int]] = {}
    for index, problems in enumerate(found):
        for problem in problems:
            groups.setdefault(problem, []).append(index)
    return tuple((problem, tuple(items)) for problem, items in groups.items())


type Outcomes = Annotated[tuple[Outcome, ...], Field(min_length=1, max_length=10)]


# ------------------------------------------------- area survey (opt-in, TASK-074)

type AreaKey = Annotated[
    str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9_.-]{1,40}$")
]
type CoverageResult = Literal[
    "passed", "confirmed", "suspected", "inconclusive", "blocked", "partial", "offered"
]


class SurveyFact(Contract):
    text: Short
    source: Literal["observed", "document", "operator", "history", "inferred"] = (
        "observed"
    )


class SurveyCoverage(Contract):
    what: Short
    result: CoverageResult
    version: Literal["same", "other", "unknown"] = "unknown"


class SurveyArea(Contract):
    id: AreaKey
    name: Term
    facts: Annotated[tuple[Short | SurveyFact, ...], Field(max_length=8)] = ()
    allowed: Annotated[tuple[Term, ...], Field(max_length=16)] = Field(
        default=(), description="Operations the operator allowed here; [] if unknown"
    )
    entity: OptionalTerm = None  # type: ignore[assignment]
    done: Annotated[tuple[SurveyCoverage, ...], Field(max_length=8)] = ()


class SurveyLink(Contract):
    between: Annotated[tuple[AreaKey, AreaKey], Field()]
    kind: Term = Field(description="Any words: same record, feeds, depends on")


class MemoryKey(Contract):
    project: Term
    product: Term
    environment: Term
    version: Term


class AreaOption(Contract):
    area: str
    name: str
    flow: str
    state: Literal["ready", "conditional", "gap"]
    why: str
    consequence: str
    basis: tuple[str, ...]
    hypothesis: str
    expected: str
    first_look: str
    would_change: str
    needs: str | None = None
    in_plan: bool | None = None
    prior: bool = False
    signals: str


class AreaDeferral(Contract):
    area: str
    why: str
    revisit: str


class SurveyResult(Contract):
    options: tuple[AreaOption, ...]
    deferred: tuple[AreaDeferral, ...] = ()
    question: str | None = None
    notes: tuple[str, ...] = ()
    grants: str


# ---------------------------------------------------------------- responses


class Brief(Contract):
    id: str
    title: str
    area: str
    ready: bool
    effort: str
    oracle: str
    check: str
    # Short origin (source and knowledge ID) and the saved fact it starts from.
    basis: str | SkipJsonSchema[None] = None
    # Nulls are never sent (without_nulls), so the schema names only the string.
    needs: str | SkipJsonSchema[None] = None
    follows: str | SkipJsonSchema[None] = None


class Detail(Contract):
    id: str
    title: str
    area: str
    procedure: tuple[str, ...]
    prerequisites: tuple[str, ...]
    variations: tuple[str, ...]
    oracle: str
    oracle_basis: str
    oracle_source: str | None = None
    expected_evidence: tuple[str, ...]
    authorization_constraints: tuple[str, ...]
    uncertainty: str
    blocked: dict[str, str] | None = None
    cites: tuple[str, ...] = ()


class Saved(Contract):
    observations: int
    unchanged: int
    relations: int = 0
    ids: dict[str, str] = Field(default_factory=dict)
    skipped: tuple[str, ...] = ()


class Budget(Contract):
    investigations: str | None = None
    minutes: str | None = None
    advisory: bool = True


class Restrictions(Contract):
    declared: int
    detected: tuple[str, ...]


class Authorization(Contract):
    """The saved authorization. ``partial`` marks a summary: what is not listed is neither
    permitted nor denied by it; ``explore_next`` with ``scope_offset`` pages the exact scope."""

    digest: str
    allowed: dict[str, tuple[str, ...]] | None = None
    excluded_operations: tuple[str, ...] | None = ()
    excluded_targets: tuple[str, ...] | None = ()
    excluded_conditions: tuple[str, ...] | None = ()
    discovery: tuple[str, ...] | None = ()
    restrictions: Restrictions | None = None
    partial: bool = False
    counts: dict[str, int] | None = None
    read: str | None = None


class StartResult(Contract):
    session_id: str
    revision: int
    status: str
    replayed: bool = False
    targets: dict[str, str]
    authorization: Authorization
    saved: Saved | None = None
    candidates: tuple[Brief, ...] = ()
    notes: tuple[str, ...] = ()
    resume: dict[str, Any] | None = None
    next: str


class ExploreResult(Contract):
    revision: int
    replayed: bool = False
    saved: Saved | None = None
    candidates: tuple[Brief, ...] = ()
    detail: Detail | None = None
    deferred: dict[str, int] = Field(default_factory=dict)
    budget: Budget | None = None
    stop: str | None = None
    scope_view: dict[str, Any] | None = None
    context: dict[str, Any] | None = None


class Recorded(Contract):
    candidate: str | None = None
    investigation: str
    attempt: int = 1
    outcome: str
    evidence: Literal["associated", "unverified", "missing"]
    finding: str | None = None
    follow_up: Brief | None = None


class RecordResult(Contract):
    revision: int
    replayed: bool = False
    current_revision: int | None = None
    recorded: tuple[Recorded, ...]
    saved: Saved | None = None
    over_budget: bool = False
    note: str


class Gaps(Contract):
    active: tuple[str, ...] = ()
    blocked: tuple[str, ...] = ()
    suspected_unverified: tuple[str, ...] = ()
    offered_not_executed: int = 0
    areas_untouched: tuple[str, ...] = ()
    unresolved_results: tuple[str, ...] = ()


class FindingLine(Contract):
    id: str
    title: str
    classification: str
    severity: str | None = None
    evidence: int


class FinishResult(Contract):
    status: Literal["completed", "completed_with_gaps", "active_work_pending"]
    revision: int
    investigations: dict[str, int]
    executed: int
    blocked: int
    findings: tuple[FindingLine, ...]
    gaps: Gaps
    evidence: dict[str, int]
    explored: dict[str, int] = Field(default_factory=dict)
    authorization_digest: str | None = None
    report: str


# ---------------------------------------------------------------- compaction

_DROP = {"title", "discriminator", "$defs", "default"}


def compact_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Drop null branches, null defaults and titles from an inlined schema.

    Optional fields stay out of ``required``; every type, length, pattern,
    enum and bound stays in place, so no validation rule is hidden.
    """

    def walk(node: Any) -> Any:
        if isinstance(node, list):
            return [walk(item) for item in node]
        if not isinstance(node, dict):
            return node
        options = node.get("anyOf")
        if isinstance(options, list):
            kept = [item for item in options if item != {"type": "null"}]
            if len(kept) == 1 and len(kept) != len(options):
                merged = {
                    **{k: v for k, v in node.items() if k != "anyOf"},
                    **kept[0],
                }
                return walk(merged)
            if len(kept) != len(options):
                node = {**node, "anyOf": kept}
        result: dict[str, Any] = {}
        for key, value in node.items():
            if key in _DROP:
                continue
            if key == "properties" and isinstance(value, dict):
                result[key] = {name: walk(item) for name, item in value.items()}
            else:
                result[key] = walk(value)
        return result

    compacted: dict[str, Any] = walk(schema)
    return compacted


class FinishWithMemory(FinishResult):
    """finish_exploration result when the area survey capability is enabled."""

    memory: str | None = None
