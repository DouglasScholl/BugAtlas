"""Dev scenarios of the exploratory-intelligence evaluation as regression tests.

Runs the scripted STDIO harness (fictional fixtures; simulated observations) and
requires every dev check to hold: stale suspicion discarded after a later
stabilized read, the inverse case kept, no duplicate titles, read-only wording,
no repeated closed investigations. It proves planner behaviour on fixtures only.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HARNESS = ROOT / "evaluation" / "exploratory-intelligence" / "harness.py"
# Measured +119 bytes over the 7233 baseline (entity, attribute, basis); a
# further increase needs a new measurement and justification, not a new limit.
SCHEMA_BYTES_LIMIT = 7400


def test_dev_scenarios_hold_and_schema_growth_is_bounded(tmp_path: Path) -> None:
    out = tmp_path / "after.json"
    subprocess.run(
        [
            sys.executable,
            str(HARNESS),
            "--checkout",
            str(ROOT),
            "--set",
            "dev",
            "--out",
            str(out),
        ],
        check=True,
        capture_output=True,
        timeout=600,
    )
    report = json.loads(out.read_text())
    failed = [
        (s["id"], c["metric"], c.get("detail"))
        for s in report["scenarios"]
        for c in s["checks"]
        if not c["ok"]
    ]
    assert not failed, failed
    assert report["totals"]["rejected"] == 0
    assert report["tool_schema_bytes"] <= SCHEMA_BYTES_LIMIT
    metrics = report["summary"]
    assert metrics["stale_after_evidence"]["total"] >= 2
    assert (
        metrics["settled_conflict_ready"]["ok"]
        == metrics["settled_conflict_ready"]["total"]
    )
