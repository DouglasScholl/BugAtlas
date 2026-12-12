"""Command-line diagnostics for the source knowledge catalog."""

import argparse
import sys
from collections import Counter
from pathlib import Path

from pydantic import ValidationError

from .context import SearchInputError
from .doctor import run_doctor
from .hypothesis_cli import (
    add_hypothesis_commands,
    add_rule_commands,
    run_hypothesis_command,
    run_rule_command,
)
from .installation.cli import add_lifecycle_commands, run_lifecycle, run_version
from .knowledge import Catalog, CatalogValidationError, load_catalog
from .knowledge.parsing import ParseError
from .knowledge.rules import validate_combination_rules
from .mcp_server import add_mcp_commands, run_server
from .paths import knowledge_dir
from .retrieval import EntryNotFoundError
from .retrieval_cli import add_index_commands, add_search_commands, run_retrieval
from .retrieval_index import IndexError
from .session_cli import add_session_commands, run_sessions
from .skills_cli import add_skill_commands, run_skills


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
    _configure_console_streams()
    parser = argparse.ArgumentParser(prog="bugatlas")
    modules = parser.add_subparsers(dest="module", required=True)
    doctor = modules.add_parser("doctor", help="Check the local BugAtlas installation")
    doctor.add_argument("--format", choices=("text", "json"), default="text")
    doctor.add_argument(
        "--scope",
        choices=("all", "package"),
        default="all",
        help="package: skip installation and client checks",
    )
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
            "--root", type=Path, default=knowledge_dir(), help="knowledge directory"
        )
    add_search_commands(commands)
    add_rule_commands(commands)
    add_hypothesis_commands(modules)
    add_index_commands(modules)
    add_mcp_commands(modules)
    add_skill_commands(modules)
    add_session_commands(modules)
    add_lifecycle_commands(modules)
    args = parser.parse_args(argv)

    if args.module in {"install", "update", "repair", "uninstall", "profile"}:
        return run_lifecycle(args)
    if args.module == "version":
        return run_version(args)

    if args.module == "sessions":
        return run_sessions(args)
    if args.module == "doctor":
        return run_doctor(args.format, args.scope)
    if args.module == "skills":
        return run_skills(args)
    if args.module == "mcp":
        return run_server(args)
    try:
        if args.module == "hypotheses":
            return run_hypothesis_command(args)
        if args.action == "rules":
            return run_rule_command(args)
        if args.module == "index" or args.action in {"search", "get", "related"}:
            return run_retrieval(args)
        catalog = load_catalog(args.root)
        if args.action == "validate" and (
            (args.root / "rules").exists() or (args.root / "rules").is_symlink()
        ):
            validate_combination_rules(args.root, catalog)
    except CatalogValidationError as error:
        for issue in error.issues:
            location = f"{issue.file}:{issue.field}" if issue.field else issue.file
            print(f"{location}: [{issue.code}] {issue.message}", file=sys.stderr)
        print(f"Validation: failed ({len(error.issues)} issues)", file=sys.stderr)
        return 1
    except (
        SearchInputError,
        ValidationError,
        ParseError,
        EntryNotFoundError,
        IndexError,
        OSError,
    ) as error:
        operation = (
            "Hypothesis planning"
            if args.module == "hypotheses" or args.action == "rules"
            else "Retrieval"
        )
        print(f"{operation} failed: {error}", file=sys.stderr)
        return 1

    if args.action == "stats":
        print_stats(catalog)
    else:
        print(
            f"Validation: passed ({len(catalog.patterns)} patterns, {len(catalog.heuristics)} heuristics)"
        )
    return 0


def _configure_console_streams() -> None:
    """Keep CLI diagnostics printable when the active Windows code page is limited."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            # Preserve the host-selected encoding, but render unsupported characters
            # as escaped text instead of aborting the command.
            reconfigure(errors="backslashreplace")
