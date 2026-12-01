"""Discover and load an all-or-nothing catalog snapshot."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .models import CombinationRule, DefectPattern, Heuristic, Taxonomy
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


def collect[Entry: (DefectPattern, Heuristic, CombinationRule)](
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
    if issues:
        raise CatalogValidationError(issues)
    assert taxonomy is not None
    return Catalog(
        taxonomy,
        tuple(record for _, record in patterns),
        tuple(record for _, record in heuristics),
    )
