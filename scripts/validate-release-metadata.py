"""Validate a requested private release-preparation version and changelog."""

from __future__ import annotations

import argparse
import re
import tomllib
from pathlib import Path

VERSION_PATTERN = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:(?:-|\.)(?:dev|a|b|rc)\d+)?(?:\+[0-9A-Za-z.-]+)?$",
    re.IGNORECASE,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("version", help="expected project version")
    args = parser.parse_args()
    project = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    version = project["project"]["version"]
    if not VERSION_PATTERN.fullmatch(version):
        raise SystemExit(f"project version is not SemVer-compatible: {version}")
    if args.version != version:
        raise SystemExit(
            f"requested version {args.version!r} does not match pyproject.toml {version!r}"
        )
    changelog = Path("CHANGELOG.md").read_text(encoding="utf-8")
    section = re.search(
        r"^## (?:\[?Unreleased\]?|\[?" + re.escape(version) + r"\]?)\s*$",
        changelog,
        re.MULTILINE,
    )
    if not section:
        raise SystemExit(f"CHANGELOG.md has no Unreleased or {version} section")
    tail = changelog[section.end() :].split("\n## ", maxsplit=1)[0]
    if not re.search(r"^[-*] \S", tail, re.MULTILINE):
        raise SystemExit("the current changelog section has no release notes")
    print(f"Release metadata valid for {version}; changelog notes are present.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
