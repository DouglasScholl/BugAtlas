"""Versioned contracts for the source knowledge catalog."""

from typing import Annotated, Literal

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, StringConstraints

SchemaVersion = Literal["1.0"]
Status = Literal["active", "deprecated"]
RiskLevel = Literal["low", "medium", "high", "critical"]
Slug = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$")]
Prefix = Annotated[str, StringConstraints(pattern=r"^[A-Z]{2,8}$")]
PatternID = Annotated[str, StringConstraints(pattern=r"^[A-Z]{2,8}-[0-9]{3,}$")]
HeuristicID = Annotated[str, StringConstraints(pattern=r"^HEUR-[0-9]{3,}$")]
KnowledgeVersion = Annotated[
    str,
    StringConstraints(pattern=r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$"),
]
Text = Annotated[str, StringConstraints(min_length=1, max_length=600)]
Name = Annotated[str, StringConstraints(min_length=1, max_length=100)]
Prompts = Annotated[list[Text], Field(min_length=1, max_length=8)]
Terms = Annotated[list[Slug], Field(min_length=1, max_length=12)]


class KnowledgeModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Category(KnowledgeModel):
    label: Name
    prefix: Prefix
    description: Text


class Reference(KnowledgeModel):
    title: Text
    url: AnyHttpUrl
    scope: Text


class Taxonomy(KnowledgeModel):
    schema_version: SchemaVersion
    knowledge_version: KnowledgeVersion
    categories: Annotated[dict[Slug, Category], Field(min_length=1)]
    components: Annotated[dict[Slug, Name], Field(min_length=1)]
    operations: Annotated[dict[Slug, Name], Field(min_length=1)]
    conditions: Annotated[dict[Slug, Name], Field(min_length=1)]
    domains: dict[Slug, Name]
    references: Annotated[dict[Slug, Reference], Field(min_length=1)]


class Risk(KnowledgeModel):
    default: RiskLevel
    rationale: Text


class Applicability(KnowledgeModel):
    applies_when: Prompts
    does_not_apply_when: Prompts
    components: Terms
    operations: Terms
    conditions: Terms
    domains: list[Slug] = Field(default_factory=list, max_length=12)


class Oracle(KnowledgeModel):
    basis: Literal[
        "documented_contract",
        "independent_calculation",
        "state_invariant",
        "equivalent_operation",
        "accessibility_standard",
    ]
    check: Text
    uncertainty: Text


class Entry(KnowledgeModel):
    name: Name
    schema_version: SchemaVersion
    knowledge_version: KnowledgeVersion
    status: Status
    references: Terms


class DefectPattern(Entry):
    id: PatternID
    category: Slug
    secondary_categories: list[Slug] = Field(default_factory=list, max_length=8)
    description: Text
    failure_mechanism: Text
    impact: Text
    risk: Risk
    applicability: Applicability
    signals: Prompts
    hypotheses: Prompts
    exploration: Prompts
    oracles: list[Oracle] = Field(min_length=1, max_length=4)
    expected_behavior: Text
    evidence: Prompts
    false_positives: Prompts
    safety: Prompts
    related_patterns: list[PatternID] = Field(default_factory=list, max_length=12)
    related_heuristics: list[HeuristicID] = Field(min_length=1, max_length=12)
    tags: Terms
    review_status: Literal["needs_human_review", "human_reviewed"]


class Heuristic(Entry):
    id: HeuristicID
    description: Text
    reasoning_principle: Text
    applicability: Prompts
    exploration_questions: Prompts
    compatible_categories: Terms
    components: Terms
    operations: Terms
    examples: Prompts
    limitations: Prompts
    review_status: Literal["needs_human_review", "human_reviewed"]
