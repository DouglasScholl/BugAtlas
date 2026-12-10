"""Bounded, explainable rule composition for functional QA planning."""

import hashlib
import json
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from itertools import islice
from pathlib import Path
from time import perf_counter
from typing import Literal, cast

from .context import (
    ALIASES,
    Facets,
    SearchInputError,
    assess_capabilities,
    clean,
    normalize,
    slug,
    tokens,
)
from .hypothesis_models import (
    Applicability,
    Compatibility,
    Dimensions,
    GenerationStats,
    Hypothesis,
    HypothesisDetails,
    HypothesisQuery,
    HypothesisResult,
    KnowledgeSources,
    Origin,
    Ranking,
    Rejection,
    Scope,
    Signal,
)
from .knowledge.models import CombinationRule, Fact, Taxonomy
from .knowledge.rules import (
    CLAUSE_FIELDS,
    PLACEHOLDER,
    RULE_DIMENSIONS,
    validate_combination_rules,
)
from .retrieval import EntryNotFoundError, Results, Retrieval

STATUS_POINTS: dict[Applicability, int] = {
    "compatible": 20,
    "conditional": 12,
    "insufficient_context": 4,
}
COST_DISTANCE = {"low": 0, "medium": 1, "high": 2}
REJECTION_LIMIT = 12
MAX_RESULT_BYTES = 192 * 1024
UNIVERSAL_DOMAINS = {"generic_web"}


def _terms(
    values: tuple[str, ...], dimension: str, taxonomy: Taxonomy
) -> tuple[str, ...]:
    aliases = ALIASES.get(dimension, {})
    canonical = {aliases.get(slug(term), slug(term)) for term in values}
    if canonical.difference(getattr(taxonomy, dimension)):
        raise SearchInputError(f"Unknown scope value in {dimension}.")
    return tuple(sorted(canonical))


def _capability_gate(
    hypothesis: Hypothesis, query: HypothesisQuery, retrieval: Retrieval
) -> Hypothesis:
    """Apply structured pattern prerequisites after relevance ranking."""
    target = query.target_id or query.entity
    explicit_coordinates = {
        *hypothesis.dimensions.components,
        *hypothesis.dimensions.operations,
    }.intersection(
        item.capability
        for item in query.context.capability_evidence
        if item.target == target
    )
    requirements = tuple(
        dict.fromkeys(
            (
                *(
                    capability
                    for pattern_id in hypothesis.sources.patterns
                    for capability in retrieval.get_pattern(
                        pattern_id
                    ).applicability.required_capabilities
                ),
                *sorted(explicit_coordinates),
            )
        )
    )
    if not requirements:
        return hypothesis

    gate_status, reasons, missing = assess_capabilities(
        requirements,
        query.context.capability_evidence,
        query.target_id or query.entity,
    )
    if gate_status in {"satisfied", "not_defined"}:
        return hypothesis
    if gate_status == "incompatible":
        final_status: Applicability = "incompatible"
    elif gate_status == "out_of_scope":
        final_status = "out_of_scope"
    elif any(
        "not established" in reason or "Conflicting evidence" in reason
        for reason in reasons
    ):
        final_status = "insufficient_context"
    else:
        final_status = "conditional"

    details = hypothesis.details
    if details is not None:
        details = details.model_copy(
            update={
                "compatibility": details.compatibility.model_copy(
                    update={
                        "status": final_status,
                        "reasons": tuple(
                            dict.fromkeys((*details.compatibility.reasons, *reasons))
                        ),
                        "missing": tuple(
                            dict.fromkeys((*details.compatibility.missing, *missing))
                        ),
                        "capability_evidence": tuple(
                            item
                            for item in query.context.capability_evidence
                            if item.capability in requirements
                            and item.target == (query.target_id or query.entity)
                        ),
                    }
                ),
                "prerequisites": tuple(
                    dict.fromkeys((*details.prerequisites, *reasons))
                ),
            }
        )
    return hypothesis.model_copy(
        update={"applicability": final_status, "details": details}
    )


@dataclass(frozen=True)
class RuleContext:
    """Normalized caller-supplied context. Scope is independent of observations."""

    request: HypothesisQuery
    facets: Facets
    scope: Scope
    markers: tuple[Signal, ...]
    diagnostics: tuple[str, ...]

    def origin(self, dimension: str, value: str) -> Origin:
        if dimension == "facts":
            return self.request.facts.get(cast(Fact, value), "unknown")
        if value not in self.facets.get(dimension, ()):
            return "unknown"
        return self.request.context.origins.get(dimension, "specified")


def normalize_rule_context(query: HypothesisQuery, taxonomy: Taxonomy) -> RuleContext:
    """Normalize existing retrieval facets and validated generation scope."""
    if len(query.model_dump_json(exclude_defaults=True).encode()) > 65_536:
        raise SearchInputError("Hypothesis request exceeds the 65536-byte limit.")
    facets, excluded, warnings = normalize(query.context, taxonomy)
    excluded["conditions"] = _terms(query.excluded_conditions, "conditions", taxonomy)
    allowed = {
        dimension: _terms(values, dimension, taxonomy)
        for dimension, values in (
            ("components", query.allowed_components),
            ("operations", query.allowed_operations),
            ("conditions", query.allowed_conditions),
        )
        if values is not None
    }
    markers: list[Signal] = []
    for dimension, terms in (
        ("state", (query.context.state,)),
        ("workflow", query.context.workflow),
    ):
        source = query.context.origins.get(dimension, "specified")
        if source != "unknown":
            markers.extend(
                Signal(dimension=dimension, value=value, origin=source)
                for value in sorted({slug(term) for term in terms})
                if re.fullmatch(r"[a-z][a-z0-9_]{0,63}", value)
            )
    diagnostics = list(warnings[:5])
    if len(warnings) > 5:
        diagnostics.append(
            f"{len(warnings) - 5} additional taxonomy facets were unsupported."
        )
    if any(set(excluded.get(key, ())) & set(values) for key, values in allowed.items()):
        diagnostics.append("Explicit exclusions take precedence over allowlists.")
    return RuleContext(
        query,
        facets,
        Scope(allowed=allowed, excluded=excluded),
        tuple(markers),
        tuple(diagnostics),
    )


def _rule_terms(rule: CombinationRule, condition: str) -> Facets:
    terms = {
        field: tuple(sorted(getattr(rule.requires, field))) for field in CLAUSE_FIELDS
    }
    terms["conditions"] = tuple(sorted({*terms["conditions"], condition}))
    return terms


def _outside_scope(terms: Facets, context: RuleContext) -> Iterator[str]:
    for dimension in RULE_DIMENSIONS:
        excluded = set(context.scope.excluded.get(dimension, ()))
        allowed = context.scope.allowed.get(dimension)
        for value in terms[dimension]:
            if value in excluded or (allowed is not None and value not in allowed):
                yield f"{dimension}.{value} is outside the supplied scope."
    for value in terms["facts"]:
        if context.origin("facts", value) == "prohibited":
            yield f"facts.{value} is prohibited by the supplied scope."


def evaluate_compatibility(
    rule: CombinationRule, context: RuleContext, condition: str | None = None
) -> Compatibility:
    """Evaluate one authored variant. Unspecified inputs remain unknown."""
    condition = rule.conditions[0] if condition is None else condition
    if condition not in rule.conditions:
        return Compatibility(
            status="incompatible",
            reasons=("The condition is not authored for this rule.",),
        )
    terms = _rule_terms(rule, condition)
    outside = tuple(_outside_scope(terms, context))
    if outside:
        return Compatibility(status="out_of_scope", reasons=outside)
    rule_domains = set(terms["domains"])
    supplied_domains = set(context.facets.get("domains", ()))
    grounded_domains = {
        value
        for value in supplied_domains
        if context.origin("domains", value) in {"observed", "specified"}
    }
    if (
        rule_domains
        and not rule_domains.intersection(UNIVERSAL_DOMAINS)
        and grounded_domains
        and not rule_domains.intersection(grounded_domains)
    ):
        return Compatibility(
            status="incompatible",
            reasons=(
                "The rule is limited to a different explicitly supplied application domain.",
            ),
        )
    unsupported = tuple(
        value
        for value in terms["facts"]
        if context.origin("facts", value) == "unsupported"
    )
    if unsupported:
        return Compatibility(
            status="incompatible",
            reasons=tuple(
                f"facts.{value} is explicitly unsupported." for value in unsupported
            ),
        )

    for index, clause in enumerate(rule.prohibits, start=1):
        if all(
            (dimension == "conditions" and value == condition)
            or context.origin(dimension, value) in {"observed", "specified"}
            for dimension in CLAUSE_FIELDS
            for value in getattr(clause, dimension)
        ):
            return Compatibility(
                status="incompatible",
                reasons=(
                    f"Prohibited conjunction {index} matches the supplied context.",
                ),
            )

    signals = []
    missing: list[str] = []
    inferred: list[str] = []
    weak_blockers = []
    for field in CLAUSE_FIELDS:
        required = getattr(rule.requires, field)
        optional = getattr(rule.optional_signals, field)
        for value in sorted({*terms[field], *optional}):
            origin: Origin | Literal["proposed"] = context.origin(field, value)
            if origin == "unknown" and field == "conditions" and value == condition:
                origin = "proposed"
            if origin in {"unknown", "inferred", "proposed"} and value in required:
                (inferred if origin == "inferred" else missing).append(
                    f"{field}.{value}"
                )
            if value in required or origin != "unknown":
                signals.append(Signal(dimension=field, value=value, origin=origin))

    for index, clause in enumerate(rule.prohibits, start=1):
        origins = [
            context.origin(field, value)
            for field in CLAUSE_FIELDS
            for value in getattr(clause, field)
            if field != "conditions" or value != condition
        ]
        if "inferred" in origins and all(
            s in {"specified", "observed", "inferred"} for s in origins
        ):
            weak_blockers.append(
                f"Verify whether prohibited conjunction {index} applies."
            )

    status: Applicability
    if any(gap.startswith(("components.", "operations.")) for gap in missing):
        status = "insufficient_context"
    elif missing or inferred or weak_blockers:
        status = "conditional"
    else:
        status = "compatible"
    reasons = (
        "Required signals are supplied."
        if status == "compatible"
        else "Verify the prerequisites before selecting this investigation.",
        *(f"Inferred {name} needs verification." for name in inferred),
        *weak_blockers,
    )
    return Compatibility(
        status=status,
        signals=(*signals, *context.markers),
        missing=tuple(missing),
        reasons=reasons,
    )


def hypothesis_identifier(
    rule: CombinationRule, dimensions: Dimensions, context: RuleContext
) -> str:
    """Fingerprint mechanism, dimensions and scoped entity/state independently of input order."""
    data: list[object] = [
        rule.mechanism,
        dimensions.components,
        dimensions.operations,
        dimensions.condition,
        clean(context.request.entity),
        [(item.dimension, item.value) for item in context.markers],
    ]
    if context.request.target_id:
        data.append(clean(context.request.target_id))
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    return "HYP-" + hashlib.sha256(payload).hexdigest()[:24]


def _anchored(rule: CombinationRule, context: RuleContext) -> bool:
    for dimension in ("components", "operations"):
        supplied = set(context.facets.get(dimension, ())) | set(
            context.scope.excluded.get(dimension, ())
        )
        if supplied & set(getattr(rule.requires, dimension)):
            # An operation match alone must not pull in another known product surface.
            return dimension == "components" or not context.facets.get("components")
    return False


def _match_fraction(rule: CombinationRule, context: RuleContext) -> float:
    weights = {"observed": 1.0, "specified": 1.0, "inferred": 0.5}
    pairs = [
        (dimension, value)
        for dimension in ("components", "operations")
        for value in getattr(rule.requires, dimension)
    ]
    return sum(
        weights.get(context.origin(field, value), 0.0) for field, value in pairs
    ) / len(pairs)


def _source_score(ids: list[str], matches: Mapping[str, float]) -> float:
    return max((matches.get(key, 0.0) for key in ids), default=0.0) / 100


def _ranking(
    rule: CombinationRule,
    context: RuleContext,
    check: Compatibility,
    identifier: str,
    patterns: Mapping[str, float],
    heuristics: Mapping[str, float],
) -> Ranking:
    supplied = [
        signal for signal in check.signals if signal.origin in {"observed", "specified"}
    ]
    relationship = [
        s
        for s in supplied
        if s.dimension == "facts"
        and s.value
        in {"feature_dependency", "multiple_views", "supported_configuration"}
    ]
    condition = any(s.dimension in {"conditions", "domains"} for s in supplied)
    evidence = any(
        s.dimension == "facts" and s.value in {"documented_rule", "durable_read"}
        for s in supplied
    )
    contributions = {
        "anchor": round(40 * _match_fraction(rule, context), 4),
        "compatibility": float(STATUS_POINTS[check.status]),
        "pattern": round(14 * _source_score(rule.patterns, patterns), 4),
        "heuristic": round(10 * _source_score(rule.heuristics, heuristics), 4),
        "relationship_or_condition": 6.0
        if relationship
        else (3.0 if condition else 0.0),
        "category_preference": 4.0
        if rule.category in context.facets.get("categories", ())
        else 0.0,
        "oracle_readiness": 6.0 if evidence else 0.0,
    }
    relevance = round(sum(contributions.values()), 4)
    penalties: dict[str, int] = {}
    preferred = context.request.preferred_cost
    if preferred is not None and preferred != rule.cost:
        rank = COST_DISTANCE.get(rule.cost)
        ideal = COST_DISTANCE.get(preferred)
        penalties["cost_preference"] = (
            4 if rank is None or ideal is None else 4 * abs(rank - ideal)
        )
    if identifier in context.request.investigated:
        penalties["previously_investigated"] = 18
    if check.missing:
        penalties["missing_prerequisites"] = min(24, 6 * len(check.missing))
    return Ranking(
        relevance=relevance,
        contributions=contributions,
        priority=round(max(0.0, relevance - sum(penalties.values())), 4),
        penalties=penalties,
    )


@dataclass(frozen=True)
class Candidate:
    rule: CombinationRule
    dimensions: Dimensions
    check: Compatibility
    id: str
    rank: Ranking

    def order(self) -> tuple[float, float, str, str]:
        return (-self.rank.priority, -self.rank.relevance, self.rule.id, self.id)


def _overlap(left: Candidate, right: Candidate) -> int:
    return (
        3 * (left.rule.category == right.rule.category)
        + 3 * (left.rule.mechanism == right.rule.mechanism)
        + 2 * (left.dimensions.condition == right.dimensions.condition)
        + bool(set(left.dimensions.components) & set(right.dimensions.components))
        + bool(set(left.dimensions.operations) & set(right.dimensions.operations))
        + bool(set(left.rule.heuristics) & set(right.rule.heuristics))
        + (left.rule.cost == right.rule.cost)
    )


def _diversify(candidates: list[Candidate], limit: int) -> list[Candidate]:
    selected: list[Candidate] = []
    remaining = candidates.copy()
    while remaining and len(selected) < limit:
        index = min(
            range(len(remaining)),
            key=lambda i: (
                -remaining[i].rank.priority
                + max((_overlap(remaining[i], other) for other in selected), default=0),
                remaining[i].order(),
            ),
        )
        selected.append(remaining.pop(index))
    return selected


def _compose(candidate: Candidate, *, detailed: bool) -> Hypothesis:
    rule, dimensions, check = candidate.rule, candidate.dimensions, candidate.check
    display = {
        "components": ", ".join(dimensions.components).replace("_", " "),
        "operations": ", ".join(dimensions.operations).replace("_", " "),
        "condition": dimensions.condition.replace("_", " "),
    }
    statement = PLACEHOLDER.sub(lambda match: display[match[1]], rule.hypothesis)
    details = None
    if detailed:
        details = HypothesisDetails(
            failure_mechanism=rule.mechanism,
            reasoning_principle=rule.reasoning_principle,
            compatibility=check,
            prerequisites=tuple(rule.prerequisites),
            investigation=rule.investigation,
            oracle=rule.oracle,
            evidence=tuple(rule.evidence),
            impact=rule.impact,
            risk=rule.risk,
            alternatives=tuple(rule.alternatives),
            safety=tuple(rule.safety),
            ranking=candidate.rank,
        )
    anchors = sum(
        signal.dimension in {"components", "operations"}
        and signal.origin in {"observed", "specified", "inferred"}
        for signal in check.signals
    )
    return Hypothesis(
        id=candidate.id,
        title=rule.name,
        statement=statement,
        relevance=candidate.rank.relevance,
        priority=candidate.rank.priority,
        applicability=check.status,
        cost=rule.cost,
        category=rule.category,
        dimensions=dimensions,
        rationale=(
            f"{anchors} contextual anchors. "
            + (
                "Context discovery is required first: "
                + ", ".join(check.missing[:3])
                + (
                    f", and {len(check.missing) - 3} more"
                    if len(check.missing) > 3
                    else "."
                )
                if check.status == "insufficient_context" and check.missing
                else check.reasons[0]
            )
        ),
        sources=KnowledgeSources(
            rule_id=rule.id,
            rule_version=rule.knowledge_version,
            patterns=tuple(rule.patterns),
            heuristics=tuple(rule.heuristics),
        ),
        details=details,
    )


@dataclass
class GenerationTiming:
    """Optional local timing, kept outside deterministic response payloads."""

    ranking_ms: float = 0.0


class HeuristicEngine:
    """Combine validated rules with the existing local retrieval service."""

    def __init__(self, root: Path, retrieval: Retrieval | None = None) -> None:
        self.retrieval = retrieval if retrieval is not None else Retrieval(root)
        self.rules = validate_combination_rules(root, self.retrieval.catalog)
        self._rules = {rule.id: rule for rule in self.rules}

    def get_combination_rule(self, rule_id: str) -> CombinationRule:
        rule = self._rules.get(rule_id.strip().upper())
        if rule is None:
            raise EntryNotFoundError("Unknown combination rule ID.")
        return rule

    def list_combination_rules(
        self, *, category: str | None = None, active_only: bool = True
    ) -> tuple[CombinationRule, ...]:
        if (
            category is not None
            and category not in self.retrieval.catalog.taxonomy.categories
        ):
            raise SearchInputError("Unknown combination rule category.")
        return tuple(
            rule
            for rule in self.rules
            if (not active_only or rule.status == "active")
            and (category is None or rule.category == category)
        )

    def retrieve_context(self, query: HypothesisQuery) -> tuple[Results, Results]:
        """Use the same target context for direct recommendations and rule scoring."""
        retrieval_query = query.context.model_copy(
            update={
                "text": " ".join(filter(None, (query.context.text, query.objective)))[
                    :1000
                ],
                "limit": 50,
                "detail": "compact",
                "diversify": False,
            }
        )
        return (
            self.retrieval.search_patterns(retrieval_query),
            self.retrieval.search_heuristics(retrieval_query),
        )

    def _rule_matches(self, query: HypothesisQuery) -> tuple[Results, Results]:
        # The stateless composition API keeps free-form notes out of its rule ranking.
        context = query.context.model_copy(
            update={
                "text": " ".join(
                    sorted(
                        set(tokens(query.objective)) | set(tokens(query.context.text))
                    )
                )[:1000],
                "application": type(query.context.application)(),
                "observations": (),
                "constraints": (),
                "workflow": (),
                "state": "",
                "limit": 20,
                "detail": "compact",
                "diversify": False,
            }
        )
        return self.retrieval.search_patterns(
            context
        ), self.retrieval.search_heuristics(context)

    def generate_hypotheses(
        self,
        query: HypothesisQuery,
        *,
        timing: GenerationTiming | None = None,
        matches: tuple[Results, Results] | None = None,
    ) -> HypothesisResult:
        return self._generate(query, timing=timing, matches=matches)

    def explain_hypothesis(
        self, hypothesis_id: str, query: HypothesisQuery
    ) -> Hypothesis:
        """Reproduce an exact returned candidate using its original request and catalog."""
        result = self._generate(query, explain_id=hypothesis_id)
        for hypothesis in result.results:
            if hypothesis.id == hypothesis_id:
                return hypothesis
        raise EntryNotFoundError(
            "Hypothesis was not reproduced from the supplied request."
        )

    def _generate(
        self,
        query: HypothesisQuery,
        *,
        timing: GenerationTiming | None = None,
        explain_id: str | None = None,
        matches: tuple[Results, Results] | None = None,
    ) -> HypothesisResult:
        context = normalize_rule_context(query, self.retrieval.catalog.taxonomy)
        active = self.list_combination_rules()
        eligible = [rule for rule in active if _anchored(rule, context)]
        variants = [
            (
                rule,
                sorted(
                    rule.conditions,
                    key=lambda value: (
                        bool(tuple(_outside_scope(_rule_terms(rule, value), context))),
                        value not in context.facets.get("conditions", ()),
                        value,
                    ),
                ),
            )
            for rule in sorted(
                eligible,
                key=lambda item: (
                    not any(
                        not tuple(_outside_scope(_rule_terms(item, value), context))
                        for value in item.conditions
                    ),
                    -_match_fraction(item, context),
                    item.category not in context.facets.get("categories", ()),
                    item.id,
                ),
            )
        ]
        total = sum(len(conditions) for _, conditions in variants)
        examined = 0
        rejected = 0
        rejections: list[Rejection] = []
        compatible = []
        candidates = (
            (rule, conditions[index])
            for index in range(4)
            for rule, conditions in variants
            if index < len(conditions)
        )
        for rule, condition in islice(candidates, query.max_candidates):
            examined += 1
            check = evaluate_compatibility(rule, context, condition)
            if check.status in STATUS_POINTS:
                compatible.append((rule, condition, check))
            else:
                rejected += 1
                if len(rejections) < REJECTION_LIMIT:
                    rejections.append(
                        Rejection(
                            rule_id=rule.id,
                            condition=condition,
                            status=check.status,
                            reasons=check.reasons,
                        )
                    )

        patterns, heuristics = (
            tuple(
                {item.id: item.score for item in result.results}
                for result in (matches or self._rule_matches(query))
            )
            if compatible
            else ({}, {})
        )
        start = perf_counter()
        ranked = []
        for rule, condition, check in compatible:
            dimensions = Dimensions(
                components=tuple(sorted(rule.requires.components)),
                operations=tuple(sorted(rule.requires.operations)),
                condition=condition,
            )
            identifier = hypothesis_identifier(rule, dimensions, context)
            ranked.append(
                Candidate(
                    rule,
                    dimensions,
                    check,
                    identifier,
                    _ranking(rule, context, check, identifier, patterns, heuristics),
                )
            )
        unique: dict[str, Candidate] = {}
        for candidate in sorted(ranked, key=Candidate.order):
            unique.setdefault(candidate.id, candidate)
        generated = list(unique.values())[: query.max_generated]
        narrow = len(context.facets.get("categories", ())) == 1
        selected = (
            _diversify(generated, query.limit)
            if query.diversify and not narrow
            else generated[: query.limit]
        )
        if timing is not None:
            timing.ranking_ms = (perf_counter() - start) * 1000
        results: list[Hypothesis] = []
        remaining_bytes = MAX_RESULT_BYTES
        for candidate in selected:
            result = _compose(candidate, detailed=query.detail == "detailed")
            result = _capability_gate(result, query, self.retrieval)
            remaining_bytes -= len(result.model_dump_json().encode())
            if remaining_bytes < 0:
                break
            results.append(
                _compose(candidate, detailed=True)
                if candidate.id == explain_id and result.details is None
                else result
            )
        output_capped = len(results) < len(selected)
        missing = {
            gap
            for candidate in selected[: len(results)]
            for gap in candidate.check.missing
        }
        if not context.facets.get("components"):
            missing.add("components")
        if not context.facets.get("operations"):
            missing.add("operations")
        candidate_capped = examined < total
        generated_capped = len(generated) < len(unique)
        result_capped = len(selected) < len(generated)
        return HypothesisResult(
            results=tuple(results),
            constraints=context.scope,
            diagnostics=context.diagnostics,
            missing_context=tuple(sorted(missing)),
            rejections=tuple(rejections),
            metadata=GenerationStats(
                rules_scanned=len(active),
                eligible_rules=len(eligible),
                possible_candidates=total,
                examined=examined,
                accepted=len(compatible),
                rejected=rejected,
                duplicates=len(ranked) - len(unique),
                composed=len(results),
                generated=len(generated),
                returned=len(results),
                candidate_limit_hit=candidate_capped,
                generation_limit_hit=generated_capped,
                result_limit_hit=result_capped,
                output_limit_hit=output_capped,
                truncated=candidate_capped
                or generated_capped
                or result_capped
                or output_capped,
            ),
        )
