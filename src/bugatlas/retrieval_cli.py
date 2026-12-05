"""CLI adapter for the retrieval service."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from .context import Query, SearchInputError
from .knowledge.parsing import parse_yaml
from .paths import knowledge_dir
from .retrieval import Retrieval


def add_index_commands(
    modules: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    index = modules.add_parser("index", help="Manage the derived SQLite index")
    actions = index.add_subparsers(dest="action", required=True)
    for action in ("build", "status", "validate"):
        parser = actions.add_parser(action)
        _locations(parser)


def add_search_commands(
    actions: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    search = actions.add_parser("search", help="Find contextual knowledge")
    _locations(search)
    search.add_argument("phrase", nargs="?")
    search.add_argument("--query", dest="text")
    search.add_argument("--context", type=Path)
    search.add_argument("--type", choices=("pattern", "heuristic"), default="pattern")
    search.add_argument("--mode", choices=("structured", "lexical", "hybrid"))
    search.add_argument("--detail", choices=("compact", "detailed"))
    search.add_argument("--risk", choices=("low", "medium", "high", "critical"))
    search.add_argument("--limit", type=int)
    search.add_argument(
        "--diversify", action=argparse.BooleanOptionalAction, default=None
    )
    for singular, plural in (
        ("component", "components"),
        ("operation", "operations"),
        ("condition", "conditions"),
        ("domain", "domains"),
        ("category", "categories"),
        ("tag", "tags"),
        ("exclude-component", "excluded_components"),
        ("exclude-operation", "excluded_operations"),
        ("investigated", "investigated"),
    ):
        search.add_argument(f"--{singular}", dest=plural, action="append")
    for action in ("get", "related"):
        parser = actions.add_parser(action)
        _locations(parser)
        parser.add_argument("id")
        if action == "related":
            parser.add_argument("--limit", type=int, default=10)
            parser.add_argument("--depth", type=int, default=1)


def _locations(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--root", type=Path, default=knowledge_dir())
    parser.add_argument("--index", type=Path)
    parser.add_argument("--format", choices=("text", "json"), default="text")


def run_retrieval(args: argparse.Namespace) -> int:
    service = Retrieval(args.root, args.index)
    if args.module == "index":
        if args.action == "build":
            status = service.build_index()
        elif args.action == "validate":
            status = service.validate_index()
        else:
            status = service.get_index_status()
        _output(
            args, asdict(status), f"{status.state}: {status.reason} ({status.path})"
        )
        return 0 if status.state == "valid" else 1
    if args.action == "get":
        record = (
            service.get_heuristic(args.id)
            if args.id.upper().startswith("HEUR-")
            else service.get_pattern(args.id)
        )
        _output(args, record.model_dump(mode="json"), record.model_dump_json(indent=2))
        return 0
    if args.action == "related":
        relations = service.get_related_knowledge(
            args.id, limit=args.limit, depth=args.depth
        )
        _output(
            args,
            [relation.model_dump(mode="json") for relation in relations],
            "\n".join(
                f"{item.id} {item.name} [{item.origin}, depth {item.depth}]"
                for item in relations
            ),
        )
        return 0
    raw = parse_yaml(args.context) if args.context else {}
    if not isinstance(raw, dict):
        raise SearchInputError("Context must be a YAML mapping.")
    if args.phrase is not None and args.text is not None:
        raise SearchInputError("Supply either a positional search or --query.")
    for name in Query.model_fields:
        override = getattr(args, name, None)
        if override is not None:
            raw[name] = override
    if args.phrase is not None:
        raw["text"] = args.phrase
    query = Query.model_validate(raw)
    results = (
        service.search_heuristics(query)
        if args.type == "heuristic"
        else service.search_patterns(query)
    )
    lines = [
        f"{item.id} {item.name} [{item.category}] {item.score:g} ({item.applicability})\n"
        f"  {item.description}\n  {item.rationale}"
        for item in results.results
    ]
    if query.detail == "detailed":
        lines = [
            item.model_dump_json(indent=2, exclude_none=True)
            for item in results.results
        ]
    lines.extend(results.diagnostics)
    _output(args, results.model_dump(mode="json", exclude_none=True), "\n".join(lines))
    return 0


def _output(args: argparse.Namespace, payload: object, readable: str) -> None:
    print(
        json.dumps(payload, ensure_ascii=True, default=str)
        if args.format == "json"
        else readable
    )
