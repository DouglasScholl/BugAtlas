"""CLI commands for skill structure and offline evaluation records."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path, PurePosixPath

from pydantic import ValidationError

from .paths import skills_dir, skills_evaluation_fixtures
from .skill_evaluation import ReviewBatch, evaluation_report, load_evaluation
from .skills import validate_skills


def add_skill_commands(
    modules: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    skills = modules.add_parser(
        "skills", help="Validate Agent Skills and evaluation fixtures"
    )
    actions = skills.add_subparsers(dest="action", required=True)
    actions.add_parser("list", help="List bundled Agent Skills")
    for action, help_text in (
        ("install", "Install BugAtlas-managed skills into an explicit directory"),
        ("uninstall", "Remove BugAtlas-managed skills from an explicit directory"),
    ):
        command = actions.add_parser(action, help=help_text)
        command.add_argument(
            "--client",
            required=True,
            choices=("codex", "claude-code", "cursor", "generic"),
        )
        command.add_argument("--destination", type=Path, required=True)
        command.add_argument("--dry-run", action="store_true")
    validate = actions.add_parser(
        "validate", help="Validate skill metadata and local files"
    )
    selection = validate.add_mutually_exclusive_group()
    selection.add_argument(
        "--root", type=Path, default=skills_dir(), help="BugAtlas suite directory"
    )
    selection.add_argument("--skill", type=Path, help="One portable skill directory")

    for name, help_text in (
        ("validate-evaluation", "Validate the behavioral scenarios and rubric"),
        (
            "evaluation-report",
            "Generate an offline report of reviewed and pending scenarios",
        ),
    ):
        command_parser = actions.add_parser(name, help=help_text)
        command_parser.add_argument(
            "--fixtures", type=Path, default=skills_evaluation_fixtures()
        )
        if name == "evaluation-report":
            command_parser.add_argument(
                "--reviews",
                type=Path,
                help="Optional externally scored JSON review batch",
            )


def run_skills(args: argparse.Namespace) -> int:
    try:
        if args.action == "list":
            root = skills_dir()
            names = sorted(path.name for path in root.iterdir() if path.is_dir())
            print(
                json.dumps({"version": _package_version(), "skills": names}, indent=2)
            )
            return 0
        if args.action in {"install", "uninstall"}:
            return _manage_skills(args)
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
    except (OSError, TypeError, ValidationError, ValueError) as error:
        print(f"Skills command failed: {error}", file=sys.stderr)
        return 1
    return 0


def _package_version() -> str:
    try:
        return version("bugatlas")
    except PackageNotFoundError:
        return "0.1.0.dev0"


def _manage_skills(args: argparse.Namespace) -> int:
    source = skills_dir()
    destination = args.destination.expanduser().resolve()
    names = sorted(path.name for path in source.iterdir() if path.is_dir())
    version_text = _package_version()
    operations: list[tuple[str, Path]] = []
    for name in names:
        target = destination / name
        if target.is_symlink():
            raise ValueError(
                f"Refusing to install through a skill-directory symlink: {target}"
            )
        marker = target / ".bugatlas-managed.json"
        managed = False
        installed_version = None
        if marker.is_file():
            try:
                metadata = json.loads(marker.read_text(encoding="utf-8"))
                managed = (
                    metadata.get("managed_by") == "bugatlas"
                    and metadata.get("skill") == name
                )
                installed_version = metadata.get("version")
            except (OSError, ValueError):
                managed = False
        if args.action == "install":
            if target.exists() and not managed:
                raise ValueError(
                    f"Refusing to overwrite unrelated skill directory: {target}"
                )
            if (
                managed
                and installed_version == version_text
                and _same_skill(source / name, marker)
            ):
                operations.append(("current", target))
            else:
                operations.append(("update" if managed else "install", target))
        elif managed:
            operations.append(("remove", target))
    for action, target in operations:
        print(f"{action}: {target}")
    if args.dry_run:
        return 0
    if args.action == "uninstall":
        for action, target in operations:
            if action == "remove":
                _remove_managed(target)
        return 0
    destination.mkdir(parents=True, exist_ok=True)
    for action, target in operations:
        if action in {"current"}:
            continue
        source_skill = source / target.name
        target.mkdir(parents=True, exist_ok=True)
        marker = target / ".bugatlas-managed.json"
        prior: dict[str, str] = {}
        if marker.is_file():
            try:
                saved = json.loads(marker.read_text(encoding="utf-8"))
                if (
                    saved.get("managed_by") == "bugatlas"
                    and saved.get("skill") == target.name
                ):
                    prior = saved.get("files", {})
            except (OSError, ValueError):
                pass
        owned = dict(prior)
        incoming: set[str] = set()
        for source_file in sorted(
            path for path in source_skill.rglob("*") if path.is_file()
        ):
            relative = source_file.relative_to(source_skill).as_posix()
            incoming.add(relative)
            output = target / relative
            if output.is_symlink():
                raise ValueError(
                    f"Refusing to write through a skill-file symlink: {output}"
                )
            if any(
                parent.is_symlink()
                for parent in output.parents
                if parent != destination
            ):
                raise ValueError(
                    f"Refusing to write through a symlinked skill path: {output}"
                )
            current_hash = _file_hash(output) if output.is_file() else None
            if output.exists() and relative not in prior and action == "install":
                raise ValueError(f"Refusing to overwrite unrelated file: {output}")
            if (
                current_hash is not None
                and relative in prior
                and current_hash != prior[relative]
            ):
                print(f"preserved local change: {output}", file=sys.stderr)
                continue
            if current_hash is not None and relative not in prior:
                print(f"preserved unrelated file: {output}", file=sys.stderr)
                continue
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(source_file.read_bytes())
            owned[relative] = _file_hash(output) or ""
        for relative, previous_hash in prior.items():
            if relative not in incoming:
                obsolete = target / relative
                if obsolete.is_file() and _file_hash(obsolete) == previous_hash:
                    obsolete.unlink()
                    owned.pop(relative, None)
        marker.write_text(
            json.dumps(
                {
                    "managed_by": "bugatlas",
                    "client": args.client,
                    "skill": target.name,
                    "version": version_text,
                    "files": owned,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    return 0


def _file_hash(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _same_skill(source: Path, marker: Path) -> bool:
    try:
        metadata = json.loads(marker.read_text(encoding="utf-8"))
        managed = metadata.get("files", {})
        if not isinstance(managed, dict):
            return False
        current = {
            path.relative_to(source).as_posix(): _file_hash(path)
            for path in source.rglob("*")
            if path.is_file()
        }
        return bool(managed == current)
    except (OSError, TypeError, ValueError):
        return False


def _remove_managed(skill: Path) -> None:
    marker = skill / ".bugatlas-managed.json"
    metadata = json.loads(marker.read_text(encoding="utf-8"))
    if metadata.get("managed_by") != "bugatlas" or metadata.get("skill") != skill.name:
        raise ValueError(f"Refusing to remove files not owned by BugAtlas: {skill}")
    files = metadata.get("files", {})
    if not isinstance(files, dict):
        raise TypeError(f"Invalid BugAtlas ownership manifest: {marker}")
    for relative, expected_hash in files.items():
        if not isinstance(relative, str) or not isinstance(expected_hash, str):
            raise TypeError(f"Invalid BugAtlas ownership manifest: {marker}")
        normalized = PurePosixPath(relative)
        if normalized.is_absolute() or ".." in normalized.parts or "\\" in relative:
            raise ValueError(f"Invalid BugAtlas managed file path: {relative!r}")
        path = skill.joinpath(*normalized.parts)
        if path.is_symlink():
            continue
        if any(
            parent.is_symlink() for parent in path.parents if parent != skill.parent
        ):
            continue
        if path.is_file() and _file_hash(path) == expected_hash:
            path.unlink()
    marker.unlink()
    for path in sorted(skill.rglob("*"), reverse=True):
        if path.is_dir():
            try:
                path.rmdir()
            except OSError:
                pass
    try:
        skill.rmdir()
    except OSError:
        pass
