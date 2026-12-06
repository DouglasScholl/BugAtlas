from __future__ import annotations

import io
import sys
from pathlib import Path

from bugatlas.cli import main


def test_cli_escapes_unprintable_console_paths(monkeypatch, tmp_path: Path) -> None:
    output = io.BytesIO()
    errors = io.BytesIO()
    stdout = io.TextIOWrapper(output, encoding="cp1252")
    stderr = io.TextIOWrapper(errors, encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", stdout)
    monkeypatch.setattr(sys, "stderr", stderr)

    assert main(["index", "build", "--index", str(tmp_path / "index Ω.sqlite")]) == 0

    stdout.flush()
    assert b"index \\u03a9.sqlite" in output.getvalue()
