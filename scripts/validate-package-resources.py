"""Check that the wheel's bundled runtime data matches canonical sources."""

from __future__ import annotations

import filecmp
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def files(root: Path, *, omit_readmes: bool = False) -> set[Path]:
    return {
        path.relative_to(root)
        for path in root.rglob("*")
        if path.is_file() and not (omit_readmes and path.name == "README.md")
    }


def main() -> int:
    failed = False
    for name in ("knowledge", "skills"):
        source = ROOT / name
        packaged = ROOT / "src" / "bugatlas" / "resources" / name
        source_files = files(source, omit_readmes=True)
        packaged_files = files(packaged)
        if source_files != packaged_files:
            print(
                f"{name}: packaged file inventory differs from canonical source",
                file=sys.stderr,
            )
            failed = True
            continue
        for relative in sorted(source_files):
            if not filecmp.cmp(source / relative, packaged / relative, shallow=False):
                print(f"{name}/{relative}: packaged copy is stale", file=sys.stderr)
                failed = True
    fixture = ROOT / "evaluation" / "skills" / "scenarios.json"
    packaged_fixture = (
        ROOT
        / "src"
        / "bugatlas"
        / "resources"
        / "evaluation"
        / "skills"
        / "scenarios.json"
    )
    if not filecmp.cmp(fixture, packaged_fixture, shallow=False):
        print("skill evaluation fixture: packaged copy is stale", file=sys.stderr)
        failed = True
    if not failed:
        print(
            "Package resources: passed (knowledge catalog and skills are synchronized)"
        )
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
