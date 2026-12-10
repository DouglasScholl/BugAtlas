"""Public request and result contracts for stateless functional QA planning."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from .context import CapabilityEvidence, Detail, Query
from .knowledge.models import Cost, Fact, Oracle, Risk, RuleID

Origin = Literal[
    "observed", "specified", "inferred", "unknown", "unsupported", "prohibited"
]
Applicability = Literal[
    "compatible", "conditional", "insufficient_context", "incompatible", "out_of_scope"
]
BoundedTerms = Annotated[
    tuple[Annotated[str, StringConstraints(max_length=100)], ...], Field(max_length=40)
]
HypothesisID = Annotated[str, StringConstraints(pattern=r"^HYP-[0-9a-f]{24}$")]
ReturnLimit = Annotated[int, Field(ge=1, le=50, strict=True)]


class HypothesisQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    objective: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=400)
    ]
    context: Query = Field(default_factory=Query)
    facts: dict[Fact, Origin] = Field(
        default_factory=dict,
        description="Enumerated canonical taxonomy fact keys and origin values. Free-form observations belong in context, entity, or text; arbitrary fact keys are not accepted.",
    )
    entity: Annotated[str, StringConstraints(strip_whitespace=True, max_length=150)] = (
        ""
    )
    target_id: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=150)
    ] = ""
    allowed_components: BoundedTerms | None = None
    allowed_operations: BoundedTerms | None = None
    allowed_conditions: BoundedTerms | None = None
    excluded_conditions: BoundedTerms = ()
    investigated: Annotated[tuple[HypothesisID, ...], Field(max_length=50)] = ()
    max_candidates: Annotated[int, Field(ge=1, le=200, strict=True)] = 60
    max_generated: Annotated[int, Field(ge=1, le=100, strict=True)] = 30
    limit: ReturnLimit = 5
    preferred_cost: Cost | None = None
    diversify: bool = True
    detail: Detail = "compact"


class Signal(BaseModel):
    dimension: str
    value: str
    origin: Origin | Literal["proposed"]


class Compatibility(BaseModel):
    status: Applicability
    reasons: tuple[str, ...] = ()
    missing: tuple[str, ...] = ()
    signals: tuple[Signal, ...] = ()
    capability_evidence: tuple[CapabilityEvidence, ...] = ()


class Dimensions(BaseModel):
    components: tuple[str, ...]
    operations: tuple[str, ...]
    condition: str


class KnowledgeSources(BaseModel):
    rule_id: RuleID
    rule_version: str
    patterns: tuple[str, ...]
    heuristics: tuple[str, ...]


class Ranking(BaseModel):
    relevance: float
    contributions: dict[str, float]
    priority: float
    penalties: dict[str, int]


class HypothesisDetails(BaseModel):
    failure_mechanism: str
    reasoning_principle: str
    compatibility: Compatibility
    prerequisites: tuple[str, ...]
    investigation: str
    oracle: Oracle
    evidence: tuple[str, ...]
    impact: str
    risk: Risk
    alternatives: tuple[str, ...]
    safety: tuple[str, ...]
    ranking: Ranking


class Hypothesis(BaseModel):
    id: HypothesisID
    schema_version: Literal["1.0"] = "1.0"
    title: str
    statement: str
    relevance: float
    priority: float
    applicability: Applicability
    cost: Cost
    rationale: str
    category: str
    dimensions: Dimensions
    sources: KnowledgeSources
    details: HypothesisDetails | None = None


class Rejection(BaseModel):
    rule_id: RuleID
    condition: str
    status: Applicability
    reasons: tuple[str, ...]


class GenerationStats(BaseModel):
    rules_scanned: int
    eligible_rules: int
    possible_candidates: int
    examined: int
    accepted: int
    rejected: int
    duplicates: int
    composed: int
    generated: int
    returned: int
    candidate_limit_hit: bool
    generation_limit_hit: bool
    result_limit_hit: bool
    output_limit_hit: bool
    truncated: bool


class Scope(BaseModel):
    allowed: dict[str, tuple[str, ...]]
    excluded: dict[str, tuple[str, ...]]


class HypothesisResult(BaseModel):
    results: tuple[Hypothesis, ...]
    metadata: GenerationStats
    missing_context: tuple[str, ...]
    constraints: Scope
    diagnostics: tuple[str, ...]
    rejections: tuple[Rejection, ...]
