"""Load declarative combination rules against an existing catalog snapshot."""

import re
from collections.abc import Iterator
from pathlib import Path

from .catalog import Catalog, CatalogValidationError, collect, load_catalog
from .models import CombinationRule, RuleClause
from .validation import CatalogIssue, check_values

MAX_RULES = 2048
RULE_DIMENSIONS = ("components", "operations", "conditions", "domains")
CLAUSE_FIELDS = (*RULE_DIMENSIONS, "facts")
PLACEHOLDER = re.compile(r"\{(components|operations|condition)\}")


def check_rule(
    path: str,
    rule: CombinationRule,
    catalog: Catalog,
    pattern_ids: set[str],
    heuristic_ids: set[str],
) -> Iterator[CatalogIssue]:
    taxonomy = catalog.taxonomy
    yield from check_values(path, "category", [rule.category], taxonomy.categories)
    yield from check_values(path, "conditions", rule.conditions, taxonomy.conditions)
    yield from check_values(
        path, "patterns", rule.patterns, pattern_ids, "missing_pattern"
    )
    yield from check_values(
        path, "heuristics", rule.heuristics, heuristic_ids, "missing_heuristic"
    )
    yield from check_values(path, "references", rule.references, taxonomy.references)
    for field, clause in (
        ("requires", rule.requires),
        ("optional_signals", rule.optional_signals),
        *((f"prohibits.{i}", item) for i, item in enumerate(rule.prohibits)),
    ):
        for dimension in CLAUSE_FIELDS:
            yield from check_values(
                path,
                f"{field}.{dimension}",
                getattr(clause, dimension),
                getattr(taxonomy, dimension, None),
            )
    if not (rule.requires.components and rule.requires.operations):
        yield CatalogIssue(
            path, "requires", "missing_anchor", "require components and operations"
        )
    template_remainder = PLACEHOLDER.sub("", rule.hypothesis)
    if "{" in template_remainder or "}" in template_remainder:
        yield CatalogIssue(
            path,
            "hypothesis",
            "invalid_template",
            "only {components}, {operations}, and {condition} are supported",
        )
    if not PLACEHOLDER.search(rule.hypothesis):
        yield CatalogIssue(
            path,
            "hypothesis",
            "missing_template_dimension",
            "include a supported testing dimension",
        )

    def required_blocker(clause: RuleClause, condition: str) -> bool:
        return all(
            set(getattr(clause, field))
            <= (
                {*rule.requires.conditions, condition}
                if field == "conditions"
                else set(getattr(rule.requires, field))
            )
            for field in CLAUSE_FIELDS
        )

    for index, clause in enumerate(rule.prohibits):
        if not any(getattr(clause, field) for field in CLAUSE_FIELDS):
            yield CatalogIssue(
                path,
                f"prohibits.{index}",
                "empty_blocker",
                "a prohibited conjunction must contain a signal",
            )
    if all(
        any(required_blocker(clause, value) for clause in rule.prohibits)
        for value in rule.conditions
    ):
        yield CatalogIssue(
            path,
            "prohibits",
            "contradictory_rule",
            "all variants necessarily satisfy a prohibited conjunction",
        )


def validate_combination_rules(
    root: Path, catalog: Catalog | None = None
) -> tuple[CombinationRule, ...]:
    """Return validated rules in ID order, or raise structured catalog diagnostics."""
    catalog = catalog if catalog is not None else load_catalog(root)
    issues: list[CatalogIssue] = []
    directory = root / "rules"
    if directory.is_symlink():
        raise CatalogValidationError(
            [
                CatalogIssue(
                    directory.as_posix(),
                    "",
                    "rule_path",
                    "expected a direct rules directory",
                )
            ]
        )
    records = collect(
        directory,
        CombinationRule,
        lambda record: Path(f"{record.id}.yaml"),
        issues,
        max_records=MAX_RULES,
    )
    pattern_ids = {entry.id for entry in catalog.patterns}
    heuristic_ids = {entry.id for entry in catalog.heuristics}
    for path, rule in records:
        issues.extend(check_rule(path, rule, catalog, pattern_ids, heuristic_ids))
    if issues:
        raise CatalogValidationError(issues)
    return tuple(rule for _, rule in records)
