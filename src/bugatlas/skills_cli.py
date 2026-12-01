"""CLI commands for skill structure and offline evaluation records."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from .skill_evaluation import ReviewBatch, evaluation_report, load_evaluation
from .skills import validate_skills


def add_skill_commands(
    modules: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    skills = modules.add_parser(
        "skills", help="Validate Agent Skills and evaluation fixtures"
    )
    actions = skills.add_subparsers(dest="action", required=True)
    validate = actions.add_parser(
        "validate", help="Validate skill metadata and local files"
    )
    selection = validate.add_mutually_exclusive_group()
    selection.add_argument(
        "--root", type=Path, default=Path("skills"), help="BugAtlas suite directory"
    )
    selection.add_argument("--skill", type=Path, help="One portable skill directory")

    for name, help_text in (
        ("validate-evaluation", "Validate the behavioral scenarios and rubric"),
        (
            "evaluation-report",
            "Generate an offline report of reviewed and pending scenarios",
        ),
    ):
        action = actions.add_parser(name, help=help_text)
        action.add_argument(
            "--fixtures", type=Path, default=Path("evaluation/skills/scenarios.json")
        )
        if name == "evaluation-report":
            action.add_argument(
                "--reviews",
                type=Path,
                help="Optional externally scored JSON review batch",
            )


def run_skills(args: argparse.Namespace) -> int:
    try:
        if args.action == "validate":
            validation = validate_skills(
                args.skill or args.root, standalone=args.skill is not None
            )
            for issue in validation.issues:
                print(f"{issue.path}: [{issue.code}] {issue.message}", file=sys.stderr)
            if validation.issues:
                print(
                    f"Skill validation: failed ({len(validation.issues)} issues)",
                    file=sys.stderr,
                )
                return 1
            label = "skill" if validation.count == 1 else "skills"
            print(f"Skill validation: passed ({validation.count} {label})")
            return 0

        suite = load_evaluation(args.fixtures)
        if args.action == "validate-evaluation":
            print(
                f"Evaluation fixtures: passed ({len(suite.scenarios)} scenarios, {len(suite.rubric)} rubric dimensions)"
            )
            return 0

        reviews = (
            ReviewBatch.model_validate_json(args.reviews.read_bytes())
            if args.reviews
            else None
        )
        print(json.dumps(evaluation_report(suite, reviews), indent=2, sort_keys=True))
    except (OSError, ValidationError, ValueError) as error:
        print(f"Skills command failed: {error}", file=sys.stderr)
        return 1
    return 0
