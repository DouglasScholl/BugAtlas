"""Discover and load an all-or-nothing catalog snapshot."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .models import (
    CombinationRule,
    DefectPattern,
    Domain,
    Heuristic,
    Symptoms,
    Taxonomy,
)
from .validation import (
    CatalogIssue,
    check_heuristic,
    check_pattern,
    check_taxonomy,
    read_record,
)


class CatalogValidationError(ValueError):
    def __init__(self, issues: list[CatalogIssue]) -> None:
        self.issues = tuple(sorted(issues))
        super().__init__(f"{len(self.issues)} catalog validation issue(s)")


@dataclass(frozen=True)
class Catalog:
    taxonomy: Taxonomy
    patterns: tuple[DefectPattern, ...]
    heuristics: tuple[Heuristic, ...]
    domains: tuple[Domain, ...] = ()
    symptoms: Symptoms | None = None


def discover(directory: Path, issues: list[CatalogIssue]) -> list[Path]:
    def report(error: OSError) -> None:
        issues.append(
            CatalogIssue(
                error.filename or directory.as_posix(),
                "",
                "io",
                error.strerror or "cannot list directory",
            )
        )

    files: list[Path] = []
    if not directory.is_dir():
        issues.append(
            CatalogIssue(
                directory.as_posix(), "", "missing_directory", "expected a directory"
            )
        )
        return files
    for parent, _, names in directory.walk(on_error=report):
        files.extend(
            parent / name
            for name in names
            if Path(name).suffix.lower() in {".yaml", ".yml"}
        )
    if not files:
        issues.append(
            CatalogIssue(
                directory.as_posix(), "", "empty_collection", "no YAML entries found"
            )
        )
    return sorted(files)


def collect[Entry: (DefectPattern, Heuristic, CombinationRule, Domain)](
    directory: Path,
    model: type[Entry],
    expected_path: Callable[[Entry], Path],
    issues: list[CatalogIssue],
    *,
    max_records: int | None = None,
) -> list[tuple[str, Entry]]:
    entries: list[tuple[str, Entry]] = []
    seen: dict[str, str] = {}
    paths = discover(directory, issues)
    if max_records is not None and len(paths) > max_records:
        issues.append(
            CatalogIssue(
                directory.as_posix(), "", "rule_limit", f"maximum {max_records} rules"
            )
        )
        return []
    for path in paths:
        if max_records is not None and (path.is_symlink() or not path.is_file()):
            issues.append(
                CatalogIssue(
                    path.as_posix(), "", "rule_path", "expected a direct rule file"
                )
            )
            continue
        record = read_record(path, model, issues)
        if record is None:
            continue
        if record.id in seen:
            issues.append(
                CatalogIssue(
                    path.as_posix(),
                    "id",
                    "duplicate_id",
                    f"{record.id} first defined in {seen[record.id]}",
                )
            )
        else:
            seen[record.id] = path.as_posix()
        expected = expected_path(record)
        if path.relative_to(directory) != expected:
            issues.append(
                CatalogIssue(
                    path.as_posix(),
                    "id",
                    "entry_path",
                    f"expected {expected.as_posix()}",
                )
            )
        entries.append((path.as_posix(), record))
    return sorted(entries, key=lambda item: item[1].id)


def load_catalog(root: Path) -> Catalog:
    """Load from a knowledge directory. Raise with sorted file and field diagnostics."""
    issues: list[CatalogIssue] = []
    taxonomy_path = root / "taxonomy" / "vocabulary.yaml"
    taxonomy = read_record(taxonomy_path, Taxonomy, issues)
    patterns = collect(
        root / "patterns",
        DefectPattern,
        lambda entry: Path(entry.category, f"{entry.id}.yaml"),
        issues,
    )
    heuristics = collect(
        root / "heuristics", Heuristic, lambda entry: Path(f"{entry.id}.yaml"), issues
    )
    domains: list[tuple[str, Domain]] = []
    if (root / "domains").is_dir() and any((root / "domains").glob("*.yaml")):
        domains = collect(
            root / "domains", Domain, lambda entry: Path(f"{entry.id}.yaml"), issues
        )
    pattern_ids = {record.id for _, record in patterns}
    heuristic_ids = {record.id for _, record in heuristics}
    for path, pattern in patterns:
        issues.extend(
            check_pattern(path, pattern, taxonomy, pattern_ids, heuristic_ids)
        )
    if taxonomy:
        issues.extend(check_taxonomy(taxonomy_path.as_posix(), taxonomy))
        for path, heuristic in heuristics:
            issues.extend(check_heuristic(path, heuristic, taxonomy))
    issues.extend(check_domains(domains, pattern_ids))
    symptoms = load_symptoms(root / "symptoms", pattern_ids, issues)
    # Without the symptom files (an older or custom catalog) nothing reads the signs.
    known_signs = COMPUTED_SIGNS | set(symptoms.signs if symptoms else ())
    issues.extend(
        CatalogIssue(path, f"rules.{rule.id}.signs", "unknown_sign", name)
        for path, domain in domains
        for capability in domain.capabilities
        for rule in capability.rules
        for name in (*rule.signs, *rule.unless_signs)
        if symptoms and name not in known_signs
    )
    if issues:
        raise CatalogValidationError(issues)
    assert taxonomy is not None
    return Catalog(
        taxonomy,
        tuple(record for _, record in patterns),
        tuple(record for _, record in heuristics),
        tuple(record for _, record in domains),
        symptoms,
    )


# Signs the recognizer reads from the values themselves (``symptoms.COMPUTED``).
COMPUTED_SIGNS = frozenset(
    {
        "value_twin",
        "lost_zeros",
        "magnitude_jump",
        "uneven_split",
        "even_split",
        "same_counts",
        "different_counts",
        "networks_overlap",
        "networks_apart",
        "mojibake",
        "order_changed",
        "same_order",
        "off_by_cent",
        "count_label",
        "change_kept",
        "change_undone",
    }
)


def load_symptoms(
    directory: Path, pattern_ids: set[str], issues: list[CatalogIssue]
) -> Symptoms | None:
    """Merge the optional symptom files; every name they use must exist once."""
    if not directory.is_dir():
        return None
    merged: Symptoms | None = None
    paths = discover(directory, issues)
    for path in paths:
        record = read_record(path, Symptoms, issues)
        if record is None:
            continue
        if merged is None:
            merged = record
            continue
        for name in ("terms", "signs", "recipes", "examples"):
            known, added = getattr(merged, name), getattr(record, name)
            issues.extend(
                CatalogIssue(path.as_posix(), f"{name}.{key}", "duplicate_id", key)
                for key in added
                if key in known
            )
            known.update(added)
    if merged is None:
        return None
    where = directory.as_posix()
    signs = set(merged.signs) | COMPUTED_SIGNS
    phrases = [
        *((f"terms.{key}", text) for key, text in merged.terms.items()),
        *(
            (f"signs.{key}", phrase)
            for key, sign in merged.signs.items()
            for phrase in sign.phrases
        ),
    ]
    for field, text in phrases:
        for term in re.findall(r"<(\w+)>", text):
            if term != "n" and (term not in merged.terms or field.startswith("terms.")):
                issues.append(CatalogIssue(where, field, "unknown_term", term))
        if not text.isascii() or text != text.lower():
            issues.append(CatalogIssue(where, field, "phrase_form", text[:60]))
    for pattern_id, recipe in merged.recipes.items():
        if pattern_id not in pattern_ids:
            issues.append(CatalogIssue(where, "recipes", "unknown_pattern", pattern_id))
        used = {name for option in recipe.when for name in option} | set(recipe.unless)
        issues.extend(
            CatalogIssue(where, f"recipes.{pattern_id}", "unknown_sign", name)
            for name in sorted(used - signs)
        )
    issues.extend(
        CatalogIssue(where, "examples", "example_without_recipe", pattern_id)
        for pattern_id in sorted(set(merged.examples) - set(merged.recipes))
    )
    return merged


def _check_structure(
    path: str, domain: Domain, domains: list[tuple[str, Domain]]
) -> list[CatalogIssue]:
    """Entities are unique, relations name known entities and known patterns."""
    issues: list[CatalogIssue] = []
    own = [entity.id for entity in domain.entities]
    if len(set(own)) != len(own):
        issues.append(CatalogIssue(path, "entities", "duplicate_id", ", ".join(own)))
    reachable = set(own)
    by_id = {item.id: item for _, item in domains}
    for included in domain.includes:
        if included in by_id:
            reachable |= {entity.id for entity in by_id[included].entities}
    single_entity = {
        pattern.id: pattern.single_entity
        for _, item in domains
        for pattern in item.relation_patterns
    }
    patterns = set(single_entity)
    for index, relation in enumerate(domain.relations):
        where = f"relations.{index}"
        if relation.pattern not in patterns:
            issues.append(
                CatalogIssue(path, where, "unknown_relation_pattern", relation.pattern)
            )
        for end in (relation.a, relation.b):
            if end not in reachable:
                issues.append(CatalogIssue(path, where, "unknown_entity", end))
        single = single_entity.get(relation.pattern, False)
        if (relation.a == relation.b) != single:
            issues.append(
                CatalogIssue(
                    path,
                    where,
                    "single_entity_mismatch",
                    f"{relation.pattern}: {relation.a}/{relation.b}",
                )
            )
    return issues


def check_domains(
    domains: list[tuple[str, Domain]], pattern_ids: set[str]
) -> list[CatalogIssue]:
    """Rule IDs are unique across domains and never reuse a pattern ID."""
    issues: list[CatalogIssue] = []
    seen: dict[str, str] = {}
    known = {domain.id for _, domain in domains}
    for path, domain in domains:
        for related in domain.related:
            if related not in known:
                issues.append(CatalogIssue(path, "related", "unknown_domain", related))
        for included in domain.includes:
            if included not in known or included == domain.id:
                issues.append(
                    CatalogIssue(path, "includes", "unknown_domain", included)
                )
        issues.extend(_check_structure(path, domain, domains))
        for capability in domain.capabilities:
            for rule in capability.rules:
                if rule.id in seen or rule.id in pattern_ids:
                    issues.append(
                        CatalogIssue(
                            path,
                            f"capabilities.{capability.id}.rules",
                            "duplicate_id",
                            f"{rule.id} first defined in {seen.get(rule.id, 'patterns')}",
                        )
                    )
                seen.setdefault(rule.id, path)
                for ref in rule.refs:
                    if ref not in pattern_ids:
                        issues.append(
                            CatalogIssue(
                                path,
                                f"capabilities.{capability.id}.rules.{rule.id}.refs",
                                "unknown_pattern",
                                ref,
                            )
                        )
    return issues
