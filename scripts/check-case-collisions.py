"""Fail when tracked paths collide on case-insensitive filesystems."""

from __future__ import annotations

import subprocess
import sys
from collections import defaultdict
from pathlib import Path, PurePosixPath


def find_collisions(paths: list[str]) -> list[list[str]]:
    """Return colliding full paths or directory components, ignoring case."""
    variants: dict[str, set[str]] = defaultdict(set)
    for path in paths:
        components = PurePosixPath(path).parts
        for index in range(1, len(components) + 1):
            prefix = "/".join(components[:index])
            variants[prefix.casefold()].add(prefix)

    return sorted(
        [sorted(names) for names in variants.values() if len(names) > 1],
        key=lambda names: names[0].casefold(),
    )


def main() -> int:
    """Check Git's tracked paths, including every directory component."""
    repo_root = Path(__file__).resolve().parent.parent
    result = subprocess.run(
        ["git", "-C", str(repo_root), "ls-files", "-z"],
        check=True,
        capture_output=True,
    )
    paths = [
        path.decode(errors="surrogateescape")
        for path in result.stdout.split(b"\0")
        if path
    ]
    collisions = find_collisions(paths)
    if collisions:
        print("Case-insensitive collisions in tracked paths:", file=sys.stderr)
        for collision in collisions:
            print("  " + " <> ".join(collision), file=sys.stderr)
        return 1

    print(f"No case-insensitive collisions found in {len(paths)} tracked paths.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
