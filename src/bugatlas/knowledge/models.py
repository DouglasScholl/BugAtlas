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


class DirectExploration(KnowledgeModel):
    """Reviewed procedure and its complete action scope for direct recommendations."""

    component: Slug
    operations: Terms
    procedure: Prompts
    effort: Literal["low", "medium", "high"] = "medium"


class Applicability(KnowledgeModel):
    applies_when: Prompts
    does_not_apply_when: Prompts
    components: Terms
    operations: Terms
    conditions: Terms
    domains: list[Slug] = Field(default_factory=list, max_length=12)
    required_capabilities: list[Slug] = Field(default_factory=list, max_length=12)
    direct: DirectExploration | None = None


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


RuleID = Annotated[str, StringConstraints(pattern=r"^COMB-[0-9]{3,8}$")]
Cost = Literal["low", "medium", "high", "unknown"]
Fact = Literal[
    "approved_second_session",
    "controlled_interruption",
    "documented_rule",
    "durable_read",
    "editable_record",
    "existing_record",
    "feature_dependency",
    "multiple_views",
    "supported_configuration",
    "synthetic_file",
]
FactList = Annotated[list[Fact], Field(max_length=10)]
TermsOrEmpty = Annotated[list[Slug], Field(max_length=12)]


class RuleClause(KnowledgeModel):
    components: TermsOrEmpty = Field(default_factory=list)
    operations: TermsOrEmpty = Field(default_factory=list)
    conditions: TermsOrEmpty = Field(default_factory=list)
    domains: TermsOrEmpty = Field(default_factory=list)
    facts: FactList = Field(default_factory=list)


class CombinationRule(Entry):
    id: RuleID
    category: Slug
    mechanism: Slug
    description: Text
    reasoning_principle: Text
    requires: RuleClause
    optional_signals: RuleClause = Field(default_factory=RuleClause)
    prohibits: list[RuleClause] = Field(default_factory=list, max_length=6)
    conditions: Annotated[list[Slug], Field(min_length=1, max_length=4)]
    patterns: Annotated[list[PatternID], Field(min_length=1, max_length=4)]
    heuristics: Annotated[list[HeuristicID], Field(min_length=1, max_length=4)]
    hypothesis: Text
    investigation: Text
    oracle: Oracle
    evidence: Prompts
    prerequisites: Prompts
    impact: Text
    risk: Risk
    alternatives: Prompts
    safety: Prompts
    cost: Cost
    review_status: Literal["needs_human_review", "human_reviewed"]


# ---------------------------------------------------------------- domains

Signal = Annotated[str, StringConstraints(min_length=2, max_length=60)]
Signals = Annotated[list[Signal], Field(min_length=1, max_length=40)]
Notes = Annotated[list[Text], Field(default_factory=list, max_length=8)]


Trait = Literal[
    "ordering",  # the surface decides precedence, priority or displayed order
    "summary_value",  # a count or total the surface presents
    "multiple_records",  # at least two existing records are shown
    "reference",  # the value refers to another object or catalog
    "state_values",  # a state or status is displayed
    "quantity",  # a number or amount is displayed
    "identity",  # the reading names the record it is about
    "settled",  # no cited reading is still in flight (pending, processing, syncing)
]
Blocker = Literal[
    "empty_collection",  # the collection shows no record
    "unsettled_read",  # the only reading was taken while loading
]


class DomainRule(KnowledgeModel):
    """Reusable functional knowledge: a hypothesis, never a product requirement."""

    id: PatternID
    kind: Literal["invariant", "business_rule", "dependency", "state", "risk"]
    title: Text
    mechanism: Text
    procedure: Prompts
    oracle: Text
    unknown: Text
    risk: RiskLevel
    affinity: Literal["change", "read", "any"] = "any"
    signals: list[Signal] = Field(default_factory=list, max_length=20)
    variations: Notes
    safety: Notes
    # Applicability and memory (all optional; absent keeps the rule's earlier behavior).
    signal_groups: list[Signals] = Field(default_factory=list, max_length=6)
    short: Name | None = None  # concise handle used in titles, e.g. "Summary vs items"
    fact: Slug | None = None  # what is verified; rules sharing it are one investigation
    entities: list[Name] = Field(default_factory=list, max_length=8)  # entity types
    requires: list[Trait] = Field(default_factory=list, max_length=6)
    unless: list[Blocker] = Field(default_factory=list, max_length=4)
    operations: list[Slug] = Field(default_factory=list, max_length=6)  # changes needed
    blocked_when: Notes  # situations in which the check cannot proceed
    # Symptom signs that must all be read in the facts (and those that rule it out)
    # where suggestions follow the facts; elsewhere the words above decide alone.
    signs: list[Slug] = Field(default_factory=list, max_length=4)
    unless_signs: list[Slug] = Field(default_factory=list, max_length=4)
    # Existing catalog patterns that describe the same mechanism: the rule reuses them
    # for retrieval and execution detail instead of restating them.
    refs: list[PatternID] = Field(default_factory=list, max_length=4)


class DomainCapability(KnowledgeModel):
    id: Slug
    label: Name
    value: Text
    signals: Signals
    states: list[Name] = Field(default_factory=list, max_length=12)
    discover: Notes
    rules: Annotated[list[DomainRule], Field(min_length=1, max_length=12)]


class DomainEntity(KnowledgeModel):
    """A kind of record the domain manages (mailbox, task, invoice), by its own words."""

    id: Slug
    label: Name
    aliases: list[Signal] = Field(default_factory=list, max_length=12)


class RelationPattern(KnowledgeModel):
    """A transversal check between two entity types, written once and reused.

    ``{a}`` and ``{b}`` in the text stand for the labels of the two entities a
    domain relation names. A pattern that needs a documented requirement is
    offered as a hypothesis, never as an observed defect.
    """

    id: Slug
    kind: Literal["invariant", "business_rule", "dependency", "state", "risk"]
    title: Text
    mechanism: Text
    procedure: Prompts
    oracle: Text
    unknown: Text
    risk: RiskLevel
    short: Name
    needs_requirement: bool = False
    single_entity: bool = False  # the two ends are one entity seen in two views
    requires: list[Trait] = Field(default_factory=list, max_length=4)
    cues: list[Signal] = Field(default_factory=list, max_length=12)
    operations: list[Slug] = Field(default_factory=list, max_length=4)


class DomainRelation(KnowledgeModel):
    """An instance of a relation pattern between two entity types of the domain."""

    pattern: Slug
    a: Slug
    b: Slug
    via: list[Signal] = Field(default_factory=list, max_length=8)


class Domain(KnowledgeModel):
    id: Slug
    label: Name
    schema_version: SchemaVersion
    knowledge_version: KnowledgeVersion
    status: Status
    review_status: Literal["needs_human_review", "human_reviewed"]
    purpose: Text
    signals: Signals
    aliases: list[Slug] = Field(default_factory=list, max_length=12)
    related: list[Slug] = Field(default_factory=list, max_length=8)
    includes: list[Slug] = Field(default_factory=list, max_length=6)  # composed domains
    capabilities: Annotated[list[DomainCapability], Field(min_length=1, max_length=16)]
    # Optional structure that separates what the domain manages (entities) from
    # how its records relate; both absent keeps a domain's earlier behavior.
    entities: list[DomainEntity] = Field(default_factory=list, max_length=24)
    relations: list[DomainRelation] = Field(default_factory=list, max_length=20)
    relation_patterns: list[RelationPattern] = Field(
        default_factory=list, max_length=10
    )


class Sign(KnowledgeModel):
    """A concept testers name in many ways, in English or Portuguese."""

    phrases: Annotated[list[Text], Field(min_length=1, max_length=60)]
    tension: bool = False  # by itself a surprise or an open rule
    calm: bool = False  # the fact was checked and is right


class Recipe(KnowledgeModel):
    """When saved facts make one pattern worth a comparison."""

    when: Annotated[
        list[Annotated[list[Slug], Field(min_length=2, max_length=5)]],
        Field(min_length=1, max_length=8),
    ]
    unless: list[Slug] = Field(default_factory=list, max_length=6)
    compare: Annotated[str, StringConstraints(min_length=20, max_length=165)]


class Symptoms(KnowledgeModel):
    """How the catalog's patterns look from the screen (``knowledge/symptoms``)."""

    schema_version: SchemaVersion
    knowledge_version: KnowledgeVersion
    review_status: Literal["needs_human_review", "human_reviewed"]
    terms: dict[Slug, Text] = Field(default_factory=dict)
    signs: dict[Slug, Sign] = Field(default_factory=dict)
    recipes: dict[PatternID, Recipe] = Field(default_factory=dict)
    # Notes a tester would save when the pattern is worth a comparison.
    examples: dict[
        PatternID, Annotated[list[Text], Field(min_length=1, max_length=4)]
    ] = Field(default_factory=dict)
