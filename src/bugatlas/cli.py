"""Command-line diagnostics for the source knowledge catalog."""

import argparse
import sys
from collections import Counter
from pathlib import Path

from .knowledge import Catalog, CatalogValidationError, load_catalog


def print_stats(catalog: Catalog) -> None:
    categories = Counter(pattern.category for pattern in catalog.patterns)
    entries = (*catalog.patterns, *catalog.heuristics)
    versions = Counter(record.schema_version for record in entries)
    print(f"Defect patterns: {len(catalog.patterns)}")
    print(f"Heuristics: {len(catalog.heuristics)}")
    print("Patterns per category:")
    for category in sorted(catalog.taxonomy.categories):
        print(f"  {category}: {categories[category]}")
    print("Lifecycle counts:")
    for label, records in (
        ("patterns", catalog.patterns),
        ("heuristics", catalog.heuristics),
    ):
        statuses = Counter(record.status for record in records)
        print(
            f"  {label}: {statuses['active']} active, {statuses['deprecated']} deprecated"
        )
    print(f"Taxonomy schema version: {catalog.taxonomy.schema_version}")
    print("Entry schema versions:")
    for version, count in sorted(versions.items()):
        print(f"  {version}: {count}")
    print("Validation: passed")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bugatlas")
    modules = parser.add_subparsers(dest="module", required=True)
    knowledge = modules.add_parser(
        "knowledge", help="Inspect the source knowledge catalog"
    )
    commands = knowledge.add_subparsers(dest="action", required=True)
    for action, help_text in (
        ("validate", "Validate schemas and cross-references"),
        ("stats", "Validate and summarize the catalog"),
    ):
        command = commands.add_parser(action, help=help_text)
        command.add_argument(
            "--root", type=Path, default=Path("knowledge"), help="knowledge directory"
        )
    args = parser.parse_args(argv)

    try:
        catalog = load_catalog(args.root)
    except CatalogValidationError as error:
        for issue in error.issues:
            location = f"{issue.file}:{issue.field}" if issue.field else issue.file
            print(f"{location}: [{issue.code}] {issue.message}", file=sys.stderr)
        print(f"Validation: failed ({len(error.issues)} issues)", file=sys.stderr)
        return 1

    if args.action == "stats":
        print_stats(catalog)
    else:
        print(
            f"Validation: passed ({len(catalog.patterns)} patterns, {len(catalog.heuristics)} heuristics)"
        )
    return 0
