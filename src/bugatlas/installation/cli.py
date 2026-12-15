"""``bugatlas install | update | repair | uninstall`` commands."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..skills import PROFILES
from . import artifacts, codex_config, lifecycle, system


def add_lifecycle_commands(
    modules: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    def common(command: argparse.ArgumentParser) -> None:
        command.add_argument("--root", type=Path, default=None, help=argparse.SUPPRESS)
        command.add_argument(
            "--yes",
            action="store_true",
            help="Approve the displayed plan (for scripts)",
        )

    install = modules.add_parser(
        "install",
        help="Install BugAtlas from an approved bundle (used by the installers)",
    )
    common(install)
    install.add_argument("--bundle", type=Path, required=True)
    install.add_argument("--bundle-sha256", help=argparse.SUPPRESS)
    install.add_argument(
        "--codex",
        choices=("auto", "yes", "no"),
        default="auto",
        help="Configure Codex (default: when Codex is detected)",
    )
    install.add_argument("--skills-dir", type=Path, help="Agent Skills directory")
    install.add_argument(
        "--tool-profile",
        choices=tuple(PROFILES),
        help="Server tool profile and matching Skills, applied together (default: legacy)",
    )
    install.add_argument(
        "--keep-previous",
        action="store_true",
        help="Keep a previous uv tool or guided installation",
    )
    install.add_argument("--pause", action="store_true", help=argparse.SUPPRESS)

    update = modules.add_parser(
        "update", help="Update BugAtlas from the private release"
    )
    common(update)
    update.add_argument(
        "--from",
        dest="source",
        type=Path,
        help="Use an approved bundle file you already downloaded",
    )
    update.add_argument(
        "--check",
        action="store_true",
        help="Only report whether an update is available",
    )
    update.add_argument(
        "--rollback", action="store_true", help="Return to the previous version"
    )

    repair = modules.add_parser(
        "repair", help="Detect and repair installation problems"
    )
    common(repair)
    repair.add_argument(
        "--from",
        dest="source",
        type=Path,
        help="Reinstall from an approved bundle file",
    )

    profile = modules.add_parser(
        "profile", help="Show or switch the server profile and Skills together"
    )
    common(profile)
    profile.add_argument("action", choices=("show", "set"))
    profile.add_argument("name", nargs="?", choices=tuple(PROFILES))

    uninstall = modules.add_parser(
        "uninstall", help="Remove BugAtlas (keeps session history)"
    )
    common(uninstall)
    uninstall.add_argument(
        "--windows-uninstaller", action="store_true", help=argparse.SUPPRESS
    )

    version = modules.add_parser(
        "version", help="Show the installed version and revision"
    )
    version.add_argument("--format", choices=("text", "json"), default="text")


def run_lifecycle(args: argparse.Namespace) -> int:
    options = lifecycle.Options(
        root=(args.root or system.default_root()).expanduser().absolute(),
        yes=args.yes,
        codex=getattr(args, "codex", "auto"),
        skills_dir=getattr(args, "skills_dir", None),
        keep_previous=getattr(args, "keep_previous", False),
        tool_profile=getattr(args, "tool_profile", None),
    )
    out = options.out
    code = 1
    try:
        _check_platform()
        if args.module == "install":
            code = lifecycle.install_from(options, args.bundle, args.bundle_sha256)
        elif args.module == "update":
            if args.rollback:
                code = lifecycle.rollback(options)
            else:
                code = lifecycle.update(options, args.source, args.check)
        elif args.module == "profile":
            code = _profile(options, args)
        elif args.module == "repair":
            code = lifecycle.repair(options, args.source)
        else:
            code = lifecycle.uninstall(options, args.windows_uninstaller)
    except lifecycle.Declined as error:
        out.say(str(error), error=True)
        code = 3
    except artifacts.ChannelUnavailable as error:
        out.say(str(error), error=True)
        out.say("Your current installation was not changed.", error=True)
    except (
        lifecycle.LifecycleError,
        artifacts.ArtifactError,
        codex_config.AmbiguousConfig,
    ) as error:
        out.say(f"Stopped: {error}", error=True)
    except PermissionError as error:
        out.say(
            f"Stopped: no permission to write {error.filename or ''}. Run as your normal "
            "user (not administrator/sudo) and check the folder permissions.",
            error=True,
        )
    except OSError as error:
        out.say(f"Stopped: {error}", error=True)
    except KeyboardInterrupt:
        out.say("Interrupted. Run the same command again to resume safely.", error=True)
        code = 130
    log = out.save(options.root) if options.root.exists() else None
    if code not in (0, 3) and log is not None:
        out.say(f"Details were saved to {log}", error=True)
    if getattr(args, "pause", False) and sys.stdin and sys.stdin.isatty():
        try:
            input("\nPress Enter to close this window.")
        except EOFError:
            pass
    return code


def _profile(options: lifecycle.Options, args: argparse.Namespace) -> int:
    if args.action == "show":
        state = lifecycle.read_state(options.root)
        if state is None:
            raise lifecycle.LifecycleError(
                "BugAtlas is not installed with the installer."
            )
        options.out.say(f"profile: {state.get('tool_profile') or 'legacy (default)'}")
        return 0
    if args.name is None:
        raise lifecycle.LifecycleError("Choose legacy, routine or routine-3.")
    return lifecycle.set_profile(options, args.name)


def _check_platform() -> None:
    if sys.platform not in {"linux", "win32"}:
        raise lifecycle.LifecycleError(
            "The BugAtlas installer supports Linux and Windows. On other systems, see "
            "the advanced installation guide."
        )


def run_version(args: argparse.Namespace) -> int:
    import json
    from importlib.metadata import PackageNotFoundError, version
    from importlib.resources import files

    from ..sessions.store import SCHEMA_VERSION

    try:
        installed = version("bugatlas")
    except PackageNotFoundError:
        installed = "source checkout"
    try:
        build = json.loads(files("bugatlas").joinpath("_build.json").read_text("utf-8"))
        commit = build.get("source_commit") if isinstance(build, dict) else None
    except (OSError, ValueError):
        commit = None
    data = {
        "version": installed,
        "source_commit": commit,
        "session_schema": SCHEMA_VERSION,
        "python": sys.version.split()[0],
        "executable": sys.executable,
    }
    if args.format == "json":
        print(json.dumps(data, indent=2))
    else:
        print(f"BugAtlas {installed} (revision {commit or 'unknown'})")
    return 0
