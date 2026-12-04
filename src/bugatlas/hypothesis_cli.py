"""Command-line adapter for declarative QA rules and hypothesis generation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .context import Query, SearchInputError
from .heuristic_engine import HeuristicEngine
from .hypothesis_models import HypothesisQuery
from .knowledge.parsing import parse_yaml
from .paths import knowledge_dir
from .retrieval import Retrieval
from .retrieval_cli import _locations, _output


def add_rule_commands(
    actions: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    rules = actions.add_parser("rules", help="Validate or inspect combination rules")
    commands = rules.add_subparsers(dest="rule_action", required=True)
    for action in ("validate", "list", "get"):
        parser = commands.add_parser(action)
        parser.add_argument("--root", type=Path, default=knowledge_dir())
        parser.add_argument("--format", choices=("text", "json"), default="text")
        if action == "list":
            parser.add_argument("--category")
            parser.add_argument("--include-deprecated", action="store_true")
        if action == "get":
            parser.add_argument("rule_id")


def add_hypothesis_commands(
    modules: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    module = modules.add_parser(
        "hypotheses", help="Generate contextual functional QA hypotheses"
    )
    actions = module.add_subparsers(dest="action", required=True)
    parser = actions.add_parser("generate")
    _locations(parser)
    parser.add_argument("--context", type=Path)
    parser.add_argument("--objective")
    for option in ("limit", "max-generated", "max-candidates"):
        parser.add_argument(f"--{option}", type=int)
    parser.add_argument("--detail", choices=("compact", "detailed"))
    parser.add_argument(
        "--preferred-cost", choices=("low", "medium", "high", "unknown")
    )
    parser.add_argument(
        "--diversify", action=argparse.BooleanOptionalAction, default=None
    )
    parser.add_argument("--allow-condition", action="append", dest="allowed_conditions")
    parser.add_argument(
        "--exclude-condition", action="append", dest="excluded_conditions"
    )
    parser.add_argument("--investigated", action="append")


def run_rule_command(args: argparse.Namespace) -> int:
    service = HeuristicEngine(args.root)
    if args.rule_action == "validate":
        count = len(service.rules)
        _output(
            args,
            {"valid": True, "rules": count},
            f"Rule validation: passed ({count} rules)",
        )
    elif args.rule_action == "get":
        rule = service.get_combination_rule(args.rule_id)
        _output(args, rule.model_dump(mode="json"), rule.model_dump_json(indent=2))
    else:
        rules = service.list_combination_rules(
            category=args.category, active_only=not args.include_deprecated
        )
        _output(
            args,
            [item.model_dump(mode="json") for item in rules],
            "\n".join(f"{item.id} {item.name} [{item.category}]" for item in rules),
        )
    return 0


def run_hypothesis_command(args: argparse.Namespace) -> int:
    raw = parse_yaml(args.context) if args.context else {}
    if not isinstance(raw, dict):
        raise SearchInputError("Context must be a YAML mapping.")
    payload: dict[str, object] = raw
    if not raw.keys() & (
        HypothesisQuery.model_fields.keys() - Query.model_fields.keys()
    ):
        payload = {"context": raw}
    for name in HypothesisQuery.model_fields.keys() - {"context"}:
        override = getattr(args, name, None)
        if override is not None:
            payload[name] = override
    payload.setdefault("objective", "Plan functional tests for the supplied context.")
    query = HypothesisQuery.model_validate(payload)
    retrieval = Retrieval(args.root, args.index)
    engine = HeuristicEngine(args.root, retrieval)
    if retrieval.get_index_status().state != "valid":
        retrieval.build_index()
    result = engine.generate_hypotheses(query)
    if args.format == "json":
        print(result.model_dump_json(exclude_none=True))
        return 0
    for item in result.results:
        print(
            f"{item.id} {item.title} [{item.applicability}, {item.cost}] {item.relevance:g}"
        )
        print(f"  {item.statement}")
        if item.details:
            print(json.dumps(item.details.model_dump(mode="json"), indent=2))
    stats = result.metadata
    print(
        f"Returned {stats.returned} of {stats.generated} generated from {stats.examined} examined candidates ({stats.rejected} rejected, {stats.duplicates} duplicates)."
    )
    if stats.truncated:
        print("Results were limited by the configured budget.")
    if result.missing_context:
        print("Missing context: " + ", ".join(result.missing_context))
    for rejection in result.rejections:
        print(
            f"{rejection.rule_id} [{rejection.status}] " + " ".join(rejection.reasons)
        )
    for diagnostic in result.diagnostics:
        print(diagnostic)
    return 0
