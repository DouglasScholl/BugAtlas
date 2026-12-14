"""CLI commands for skill structure and offline evaluation records."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import tempfile
import time
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path, PurePosixPath

from pydantic import ValidationError

from .paths import skills_dir, skills_evaluation_fixtures
from .skill_evaluation import ReviewBatch, evaluation_report, load_evaluation
from .skills import DEFAULT_PROFILE, PROFILES, validate_skills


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
        command.add_argument("--destination", type=Path)
        command.add_argument("--dry-run", action="store_true")
        if action == "install":
            command.add_argument(
                "--profile",
                choices=sorted(PROFILES),
                default=DEFAULT_PROFILE,
                help="Skill set to install: legacy (v1 tools, default) or routine "
                "(methodology plus routine-2 adapter). Owned, unmodified Skills of "
                "the other profile are backed up and retired.",
            )
            command.add_argument(
                "--migrate-legacy",
                action="store_true",
                help="Back up and replace recognized legacy BugAtlas skills",
            )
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
                json.dumps(
                    {
                        "version": _package_version(),
                        "skills": names,
                        "profiles": {k: list(v) for k, v in PROFILES.items()},
                        "default_profile": DEFAULT_PROFILE,
                    },
                    indent=2,
                )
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
        if args.action in {"install", "uninstall"}:
            print(_management_error(args.action, error), file=sys.stderr)
        else:
            print(f"Skills command failed: {error}", file=sys.stderr)
        return 1
    return 0


def _package_version() -> str:
    try:
        return version("bugatlas")
    except PackageNotFoundError:
        return "0.1.0.dev0"


def _management_error(action: str, error: Exception) -> str:
    operation = "Installation" if action == "install" else "Uninstallation"
    text = str(error)
    lowered = text.casefold()
    if (
        "no skill directories were changed" in lowered
        or "no changes were applied" in lowered
    ):
        return f"{operation} stopped before changing skill directories. {text}"
    if "were restored" in lowered:
        return f"{operation} failed; recovery completed. {text}"
    if isinstance(error, PermissionError) or getattr(error, "winerror", None) == 32:
        filename = getattr(error, "filename", None)
        affected = (
            Path(filename).name if isinstance(filename, str) else "the destination"
        )
        return (
            f"{operation} could not access {affected}; earlier operations may have applied. "
            "Close the agent host if it is using the skill files, check destination permissions, "
            f"then review `bugatlas skills {action} --client <client> --destination <directory> --dry-run` before retrying."
        )
    return (
        f"{operation} failed; earlier operations may have applied. Review the operation list, "
        "fix the path or filesystem issue, and validate the destination before retrying. "
        f"Details: {text}"
    )


def _manage_skills(args: argparse.Namespace) -> int:
    source = skills_dir()
    requested_destination = getattr(args, "destination", None)
    if requested_destination is None:
        if args.client != "codex":
            raise ValueError(
                f"No changes were applied. A destination is required for {args.client}; use --destination <skills-directory>."
            )
        requested_destination = Path.home() / ".agents" / "skills"
    destination = requested_destination.expanduser().resolve()
    available = {path.name for path in source.iterdir() if path.is_dir()}
    profile = getattr(args, "profile", DEFAULT_PROFILE)
    if args.action == "install":
        names = sorted(available & set(PROFILES[profile]))
        other = sorted(
            available & {n for k, v in PROFILES.items() if k != profile for n in v}
        )
    else:
        names = sorted(available)
        other = []
    version_text = _package_version()
    migrate_legacy = bool(getattr(args, "migrate_legacy", False))
    operations: list[tuple[str, Path]] = []
    for name in names:
        target = destination / name
        if target.is_symlink():
            raise ValueError(
                f"No changes were applied. Refusing to install through a skill-directory symlink: {target}"
            )
        marker = target / ".bugatlas-managed.json"
        if marker.is_symlink():
            raise ValueError(f"Refusing a symlinked ownership manifest: {marker}")
        managed = False
        installed_version = None
        managed_files: object = None
        if marker.is_file():
            try:
                metadata = json.loads(marker.read_text(encoding="utf-8"))
                if isinstance(metadata, dict):
                    managed = (
                        metadata.get("managed_by") == "bugatlas"
                        and metadata.get("skill") == name
                    )
                    installed_version = metadata.get("version")
                    managed_files = metadata.get("files")
            except (OSError, ValueError):
                managed = False
        if args.action == "install":
            if target.exists() and not managed:
                recognized_legacy = _is_recognized_legacy_skill(source / name, target)
                if migrate_legacy and recognized_legacy:
                    operations.append(("migrate", target))
                    continue
                if recognized_legacy:
                    raise ValueError(
                        f"No changes were applied. Legacy BugAtlas skill found at {target}. Review with `bugatlas skills install --client {args.client} --destination {destination} --migrate-legacy --dry-run`, then repeat without --dry-run to authorize a backed-up migration."
                    )
                raise ValueError(
                    f"No changes were applied. Refusing to overwrite unrelated or uncertain skill directory: {target}. Leave it in place or move it yourself, then retry."
                )
            action = "update" if managed else "install"
            if managed and installed_version == version_text:
                action = _installed_action(source / name, target, managed_files)
            operations.append((action, target))
        elif managed:
            operations.append(("remove", target))
    kept: list[str] = []
    for name in other:
        target = destination / name
        if not (target.exists() or target.is_symlink()):
            continue
        if target.is_symlink():
            kept.append(f"{target} (symlink)")
        elif _unmodified_managed(target, name) or (
            migrate_legacy and _is_recognized_legacy_skill(source / name, target)
        ):
            operations.append(("retire", target))
        else:
            kept.append(f"{target} (not an unmodified BugAtlas-owned copy)")
    migration_targets = [
        target for action, target in operations if action in {"migrate", "retire"}
    ]
    backup_root = destination.with_name(destination.name + ".bugatlas-backups")
    backup_run = backup_root / str(time.time_ns()) if migration_targets else None
    for action, target in operations:
        suffix = (
            f" (copy will be backed up to {backup_run / target.name})"
            if action in {"migrate", "retire"} and backup_run is not None
            else ""
        )
        print(f"{action}: {target}{suffix}")
    for path in kept:
        print(f"kept: {path}")
    print(f"Resolved skills destination: {destination}")
    if args.dry_run:
        return 0
    if args.action == "uninstall":
        for action, target in operations:
            if action == "remove":
                _remove_managed(target)
        return 0
    update_targets = [target for action, target in operations if action == "update"]
    for target in update_targets:
        if any(path.is_symlink() for path in target.rglob("*")):
            raise ValueError(
                f"No changes were applied. Refusing to update a managed skill containing a symlink: {target.name}. Remove or replace the symlink, then review the install dry run."
            )
    backups: dict[Path, Path] = {}
    if migration_targets:
        assert backup_run is not None
        try:
            backup_root.mkdir(parents=True, exist_ok=True)
            for target in migration_targets:
                backup = backup_run / target.name
                backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(target, backup)
                backups[target] = backup
        except OSError as error:
            try:
                if backup_run.exists():
                    shutil.rmtree(backup_run)
            except OSError:
                pass
            location = (
                Path(error.filename).name if error.filename else "backup directory"
            )
            raise OSError(
                f"Legacy skill backup failed before installation; no skill directories were changed. Check write access to {location}, then retry."
            ) from error
    try:
        destination.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise OSError(
            f"Could not create the skills destination; no skill directories were changed. Check the parent directory permissions and path ({type(error).__name__})."
        ) from error
    rollback_root: Path | None = None
    managed_backups: dict[Path, Path] = {}
    try:
        if update_targets:
            rollback_root = Path(
                tempfile.mkdtemp(
                    prefix=".bugatlas-install-recovery-", dir=destination.parent
                )
            )
            for target in update_targets:
                backup = rollback_root / target.name
                shutil.copytree(target, backup)
                managed_backups[target] = backup
    except OSError as error:
        if rollback_root is not None:
            shutil.rmtree(rollback_root, ignore_errors=True)
        raise OSError(
            f"Managed skill backup failed before installation; no skill directories were changed. Check write access to the destination's parent directory ({type(error).__name__})."
        ) from error

    new_targets = [target for action, target in operations if action == "install"]
    try:
        for action, target in operations:
            if action in {"migrate", "retire"}:
                shutil.rmtree(target)
        _install_skill_operations(
            source, destination, operations, version_text, args.client
        )
    except (OSError, ValueError, TypeError) as error:
        recovery_errors: list[str] = []
        for target in new_targets:
            try:
                if target.exists():
                    shutil.rmtree(target)
            except OSError:
                recovery_errors.append(target.name)
        for target, backup in managed_backups.items():
            try:
                if target.exists():
                    shutil.rmtree(target)
                shutil.copytree(backup, target)
            except OSError:
                recovery_errors.append(target.name)
        for target, backup in backups.items():
            try:
                if target.exists():
                    shutil.rmtree(target)
                shutil.copytree(backup, target)
            except OSError:
                recovery_errors.append(target.name)
        if recovery_errors:
            raise OSError(
                "Skill installation failed and automatic rollback was incomplete. Restore the listed skill directories from the .bugatlas-backups or temporary recovery copy before retrying: "
                + ", ".join(recovery_errors)
            ) from error
        if backups or managed_backups:
            if rollback_root is not None:
                shutil.rmtree(rollback_root, ignore_errors=True)
            raise OSError(
                f"Skill installation failed; existing skill directories were restored and incomplete new installs were removed. Legacy copies remain in .bugatlas-backups. Fix the reported issue and retry ({type(error).__name__})."
            ) from error
        if rollback_root is not None:
            shutil.rmtree(rollback_root, ignore_errors=True)
        if new_targets:
            raise OSError(
                f"Skill installation failed; incomplete new skill directories were removed, so no skill changes remain. Fix the reported issue and retry ({type(error).__name__})."
            ) from error
        raise
    if rollback_root is not None:
        shutil.rmtree(rollback_root, ignore_errors=True)
    for backup in backups.values():
        print(f"legacy backup: {backup}")
    return 0


def _install_skill_operations(
    source: Path,
    destination: Path,
    operations: list[tuple[str, Path]],
    version_text: str,
    client: str,
) -> None:
    for action, target in operations:
        if action in {"current", "retire", "preserve"}:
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
            if output.exists() and current_hash is None:
                raise ValueError(f"Cannot verify existing skill file: {output}")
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
            if current_hash is not None and current_hash == _file_hash(source_file):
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
                    "client": client,
                    "skill": target.name,
                    "version": version_text,
                    "files": owned,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )


def _legacy_skill_metadata_matches(skill: Path) -> bool:
    if not skill.is_dir() or skill.is_symlink():
        return False
    metadata = skill / "SKILL.md"
    if not metadata.is_file() or metadata.is_symlink():
        return False
    try:
        content = metadata.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return False
    match = re.search(r"(?m)^name:\s*([a-z0-9-]+)\s*$", content)
    return bool(match and match.group(1) == skill.name)


def _is_recognized_legacy_skill(source: Path, target: Path) -> bool:
    if not _legacy_skill_metadata_matches(target):
        return False
    source_files = {
        path.relative_to(source).as_posix(): path
        for path in source.rglob("*")
        if path.is_file()
    }
    matched_signature = False
    for path in target.rglob("*"):
        if path.is_symlink():
            return False
        if path.is_file():
            relative = path.relative_to(target).as_posix()
            source_file = source_files.get(relative)
            if source_file is None:
                return False
            if _file_hash(path) == _file_hash(source_file):
                matched_signature = True
    return matched_signature


def _unmodified_managed(skill: Path, name: str) -> bool:
    """True only for a BugAtlas-owned skill whose every file matches its manifest."""
    marker = skill / ".bugatlas-managed.json"
    try:
        if not skill.is_dir() or marker.is_symlink() or not marker.is_file():
            return False
        metadata = json.loads(marker.read_text(encoding="utf-8"))
        files = metadata.get("files") if isinstance(metadata, dict) else None
        if (
            metadata.get("managed_by") != "bugatlas"
            or metadata.get("skill") != name
            or not isinstance(files, dict)
            or not files
        ):
            return False
        present: dict[str, str | None] = {}
        for path in skill.rglob("*"):
            if path.is_symlink():
                return False
            if path.is_file() and path != marker:
                present[path.relative_to(skill).as_posix()] = _file_hash(path)
        return present == files
    except (OSError, TypeError, ValueError, AttributeError):
        return False


def _file_hash(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _installed_action(source: Path, target: Path, managed: object) -> str:
    """Compare the bundle, ownership hashes and actual installed files."""
    if not isinstance(managed, dict):
        return "update"
    bundled = {
        path.relative_to(source).as_posix(): _file_hash(path)
        for path in source.rglob("*")
        if path.is_file()
    }
    if managed != bundled:
        return "update"
    edited = False
    for relative, expected in bundled.items():
        path = target
        for part in Path(relative).parts:
            path = path / part
            if path.is_symlink():
                raise ValueError(f"Refusing a symlinked skill path: {path}")
        if not path.exists():
            return "update"
        if not path.is_file() or (actual := _file_hash(path)) is None:
            raise ValueError(f"Cannot verify managed skill file: {path}")
        if actual != expected:
            edited = True
    return "preserve" if edited else "current"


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
