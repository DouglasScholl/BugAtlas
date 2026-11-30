"""Check developer-facing output and process exit status."""

import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

from bugatlas.cli import main
from bugatlas.knowledge import load_catalog


def test_validation_and_statistics(capsys: pytest.CaptureFixture[str]) -> None:
    catalog = load_catalog(Path("knowledge"))
    assert main(["knowledge", "validate"]) == 0
    summary = capsys.readouterr()
    assert summary.out == (
        f"Validation: passed ({len(catalog.patterns)} patterns, {len(catalog.heuristics)} heuristics)\n"
    )
    assert summary.err == ""
    assert main(["knowledge", "stats"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[:3] == [
        f"Defect patterns: {len(catalog.patterns)}",
        f"Heuristics: {len(catalog.heuristics)}",
        "Patterns per category:",
    ]
    counts = Counter(record.category for record in catalog.patterns)
    for category in catalog.taxonomy.categories:
        assert f"  {category}: {counts[category]}" in lines
    for label, entries in (
        ("patterns", catalog.patterns),
        ("heuristics", catalog.heuristics),
    ):
        active = sum(record.status == "active" for record in entries)
        assert (
            f"  {label}: {active} active, {len(entries) - active} deprecated" in lines
        )
    assert f"Taxonomy schema version: {catalog.taxonomy.schema_version}" in lines
    assert lines[-2:] == [
        f"  1.0: {len(catalog.patterns) + len(catalog.heuristics)}",
        "Validation: passed",
    ]


@pytest.mark.parametrize("command", ["validate", "stats"])
def test_invalid_catalog_has_no_success_output(
    tmp_path: Path, command: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["knowledge", command, "--root", str(tmp_path)]) == 1
    output = capsys.readouterr()
    assert not output.out
    assert "[missing_directory]" in output.err
    assert "vocabulary.yaml" in output.err
    assert "Validation: failed (3 issues)" in output.err


def test_real_cli_process_exit_codes(tmp_path: Path) -> None:
    executable = Path(sys.executable).with_name("bugatlas")
    for args, code in (
        (["knowledge", "validate"], 0),
        (["knowledge", "validate", "--root", str(tmp_path)], 1),
        (["knowledge", "unknown"], 2),
    ):
        result = subprocess.run(
            [str(executable), *args], capture_output=True, text=True, check=False
        )
        assert result.returncode == code, result.stderr
