"""Run the integrated synthetic MCP journey against an installed wheel."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import venv
from pathlib import Path


def executable(environment: Path, name: str) -> Path:
    return (
        environment
        / ("Scripts" if os.name == "nt" else "bin")
        / (f"{name}.exe" if os.name == "nt" else name)
    )


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    wheels = sorted((root / "dist").glob("*.whl"))
    if len(wheels) != 1:
        raise SystemExit("Build exactly one wheel with `uv build --wheel` first.")

    selected_tests = [
        "tests/integration/test_contract_regression_baseline_stdio.py::test_start_schema_is_flat_and_runtime_preserves_start_resume_rules",
        "tests/integration/test_exploration_workflow_stdio.py::test_complete_workflow_survives_restart_and_batch_retry",
        "tests/integration/test_exploration_workflow_stdio.py::test_authorized_condition_discovery_over_real_stdio",
        "tests/integration/test_exploration_workflow_stdio.py::test_minimal_scope_normalizes_open_terms_and_resume_is_explicit",
        "tests/integration/test_exploration_workflow_stdio.py::test_explore_next_recommend_detail_register_journey_over_stdio",
        "tests/integration/test_exploration_workflow_stdio.py::test_spontaneous_discovery_registers_and_validates_without_planner_candidate",
        "tests/integration/test_telemetry_stdio.py::test_imp040_synthetic_journey_reconciles_inflight_and_final_events",
    ]

    with tempfile.TemporaryDirectory(prefix="bugatlas-imp042-installed-") as raw:
        temporary = Path(raw)
        environment_path = temporary / "distribution"
        venv.EnvBuilder(with_pip=True).create(environment_path)
        python = executable(environment_path, "python")
        cli = executable(environment_path, "bugatlas")
        subprocess.run(
            [str(python), "-m", "pip", "install", str(wheels[0])],
            cwd=temporary,
            check=True,
        )
        subprocess.run(
            [
                str(python),
                "-c",
                "import importlib.metadata; print(importlib.metadata.version('bugatlas'))",
            ],
            cwd=temporary,
            check=True,
        )

        env = os.environ.copy()
        env["BUGATLAS_VALIDATION_CLI"] = str(cli)
        for name in ("CONFIG", "CACHE", "DATA", "LOGS"):
            env[f"BUGATLAS_{name}_DIR"] = str(temporary / name.lower())
        subprocess.run(
            [sys.executable, "-m", "pytest", "-q", *selected_tests],
            cwd=root,
            env=env,
            check=True,
        )
    print("Installed-distribution SDK/STDIO regression journey passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
