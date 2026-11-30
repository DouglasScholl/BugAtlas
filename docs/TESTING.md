# Testing

## Local checks

Run from the repository root with Python 3.12 or newer and uv installed.

| Command | Purpose |
| --- | --- |
| `uv sync --locked` | Install the package and development tools using the committed resolution. |
| `uv run pytest` | Run the installed-package smoke test and print line coverage with missing lines. |
| `uv run ruff check .` | Lint the repository's Python code. |
| `uv run ruff format --check .` | Validate formatting. |
| `uv run mypy src` | Check source types using Python 3.12 compatibility settings. |
| `python3 -I scripts/validate-template.py` | Check template files, documentation structure and local links. |

The Python workflow runs on PRs and pushes to `main`, with Python 3.12, 3.13 and 3.14. The retained template workflow validates structure and reviews the PR title and evidence. Its PR jobs use the validator from the base commit.

## Test organization

- [Unit tests](../tests/unit) cover isolated functions and contracts. The package import and version test is the only test in Phase 01.
- [Integration tests](../tests/integration) will cover cooperating modules using temporary files, databases and sanitized local fixtures.
- [End-to-end tests](../tests/e2e) will cover supported entry points in controlled environments using documented setup and scope.
- [Benchmarks](../benchmarks/README.md) will measure exploratory testing outcomes with pinned fixtures, configurations and budgets.

Record commands, environment, Git reference, actual results and open checks in task or checkpoint records. Coverage is a report in Phase 01. The smoke test's coverage measures only the metadata module.

## Definition of Done

1. Meet the task's observable acceptance criteria and keep changes within scope.
2. Pass relevant local and GitHub checks. Record the reason for any pending check. Preserve failure evidence while remediation is in progress.
3. Update affected documentation, task state, decisions and handoff. Ensure a successor can recover the work from the referenced commit.
4. Integrate through the authorized review process and mark the task `DONE` after confirming the merge. See [Contributing](../CONTRIBUTING.md#commits-and-pull-requests).
