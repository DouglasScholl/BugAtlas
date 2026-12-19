# Testing

## Local checks

Run from the repository root with Python 3.12 or newer and uv installed.

| Command | Purpose |
| --- | --- |
| `uv sync --locked` | Install the package and development tools using the committed resolution. |
| `uv run bugatlas skills validate` | Validate frontmatter, portable local references and required files for all eight skills (six legacy, two routine profile). |
| `uv run bugatlas skills validate-evaluation` | Validate Phase 05 behavioral scenarios and scoring anchors. |
| `uv run bugatlas knowledge rules validate` | Validate combination rules and their references. |
| `uv run --locked python scripts/evaluate-hypotheses.py --smoke` | Validate all hypothesis fixtures and compare representative cases without model or browser services. |
| `uv run bugatlas knowledge validate` | Validate every catalog file, taxonomy value and cross-reference. |
| `uv run pytest` | Run package, catalog and CLI tests and report line coverage. |
| `uv run ruff check .` | Lint the repository's Python code. |
| `uv run ruff format --check .` | Validate formatting. |
| `uv run mypy src` | Check source types using Python 3.12 compatibility settings. |
| `python3 -I scripts/validate-template.py` | Check template files, documentation structure and local links. |
| `uv run --locked pytest tests/integration/test_local_lab.py` | Exercise the loopback lab controls, defect variants and reset. |
| `uv run --locked python scripts/evaluate-task080-retrieval.py` | Replay the pre-registered TASK-080B retrieval cases (historical, dev, holdout) and the legacy TASK-080 aggregate. `--summary` prints rates with numerators and denominators. |
| `uv run --locked pytest tests/integration/test_blind_lab.py` | Exercise the blind lab: both configurations, controls on a separate port, no answer key in pages or network. |
| `NODE_PATH=<global node_modules> node evaluation/local_lab/browser/blind-lab.cjs` | Drive the six blind-lab flows in a real Chromium with Node Playwright (optional, local only). |
| `uv run --locked python evaluation/task080b/capture_routine3.py` | Capture what an agent receives from routine-3 over stdio for fixed synthetic contexts. |
| `uv run --locked python evaluation/task080b/measure_budgets.py` | Measure routine-3 schema, payload and Skill sizes in UTF-8 bytes. |
| `uv run --locked python evaluation/task081b/funnel.py evaluation/task081b/contexts_dev.json` | Score routine-3 catalog offers against pre-registered expectations and trace the retrieval funnel (development only; add `--trace`, or `--score/--shared/--top/--text` for sensitivity). |
| `uv run --locked python evaluation/task081b/summarize_budgets.py` | Summarize offer, shortlist, detail and record sizes from the TASK-081B results and captures. |
| `uv run --locked python evaluation/task081b/funnel.py evaluation/task081c/contexts_independent.json` | TASK-081C independent contexts (pre-registered; run once per version). |

GitHub Actions is currently disabled, so the workflows below do not run and produce no Actions results. Check what the PR actually shows; other providers may report checks. Run the commands above locally and record the head SHA, commands, environment and observed results in the PR ([evidence without hosted checks](../CONTRIBUTING.md#evidence-without-hosted-checks)). Local results do not replace required hosted checks. They do not authorize a bypass.

If Actions is enabled with the maintainer's authorization, the Python workflow runs on PRs and pushes to `main`, with Python 3.12, 3.13 and 3.14. Each matrix job validates the complete catalog, skill distribution and behavioral evaluation fixtures before running tests. The retained template workflow validates structure and reviews the PR title and evidence. Its PR jobs use the validator from the base commit.

The private distribution workflow runs on Windows, Linux and macOS. It builds wheel and
source archives, validates resource/archive contents, then installs and exercises each
artifact outside the checkout. The smoke includes catalog, doctor, skills, index, sessions,
and the official MCP SDK handshake. To reproduce the Linux job locally:

```sh
uv build --clear --out-dir dist
python scripts/validate-distributions.py
python scripts/smoke-distributions.py
```

## Test organization

- [Unit tests](../tests/unit) cover isolated functions and contracts. The package import and version test covers the installed package metadata.
- [Integration tests](../tests/integration) exercise the complete source catalog, YAML errors in temporary fixtures, deterministic loading and CLI output and process status.
- [End-to-end tests](../tests/e2e) will cover supported entry points in controlled environments using documented setup and scope.
- [Benchmarks](../benchmarks/README.md) will measure exploratory testing outcomes with pinned fixtures, configurations and budgets.

Record commands, environment, Git reference, actual results and open checks in the external task record. Phase 02 targets at least 80% line coverage of the Python knowledge layer. Apply the independent human review rubric to evaluate the substance of the entries. [Knowledge review](KNOWLEDGE_REVIEW.md)

Phase 05 tests exercise standalone skill directories, CLI exit statuses, the finding JSON
Schema, deterministic evaluation reports and documented tool inputs against live BugAtlas
MCP schemas. The unit tests have no agent or browser dependency. Use the
[behavioral evaluation procedure](../evaluation/skills/README.md) for separate human-reviewed trials.

Phase 06 tests exercise rule schemas, exclusions and compatibility, generation limits, ranking
and deduplication, CLI output and real MCP STDIO. The Python matrix also validates the rule
catalog and runs the offline hypothesis evaluation smoke. [Evaluation protocol](../evaluation/hypotheses/README.md)

Phase 07 adds SQLite migration, revision conflict, lifecycle, portable import, reporting and
coverage tests and a two-process STDIO recovery smoke test. [Session evaluation](../evaluation/sessions/README.md)

Phase 09.4.6.2 adds fictional domain-independent observation cases covering provenance,
contradictions, open terminology, relationship grounding, deduplication, progressive writes,
scope, input dimensions, migration, export/import, CLI reporting and restart recovery. These
structural checks do not measure defect discovery. [Observation model and evaluation limits](OBSERVATIONS.md)

Phase 09.4.6.3 covers applicability for every invariant family, oracle provenance, exclusions,
unknown and conflicting evidence, deterministic IDs, variation boundaries and pairwise budgets,
session-revision snapshots, scope intersections, empty-context discovery and the previous
catalog generator. Development and held-out fictional cases are separate. Run
`uv run --locked python scripts/evaluate-invariants.py` for paired offline measurements.
[Planner semantics and limits](HYPOTHESIS_PLANNER.md)

Phase 09.4.2 adds structured MCP validation diagnostics, progressive context patch checks,
and an official Python SDK STDIO regression that starts a second server process against
the same isolated temporary databases. The scenario records synthetic fixture markers
only; it does not launch a browser or require external services.

Phase 09.4.3 adds realistic context normalization and eight cross-domain fictional
retrieval/hypothesis scenarios. Run
`uv run --locked python scripts/evaluate-intelligence.py --output evaluation/intelligence/report.json`
to reproduce the revised results. See [the evaluation and its limits](EXPLORATORY_INTELLIGENCE.md).

Phase 09.4.4 covers Windows console output with a cp1252 regression, Codex default path
resolution, dry-run behavior, legacy ownership signatures, authorized migration, backups,
rollback, ambiguity protection, managed updates, and concise lock diagnostics. The hosted
Windows package install remains the acceptance check for the originally reported failure.
The distribution smoke also checks package resources and skill installation with a
read-only installed package directory on Unix-like systems.

Phase 09.4.6.5 adds direct adaptive-ranking scenarios for passed representatives,
suspected outcomes, blocked prerequisites, aggregate effort budgets and diverse sources.
The official MCP STDIO regression covers persisted variation proposals/results, restart
recovery, coverage dimensions, exclusions, outcome replay and finalization. Run
`uv run --locked python scripts/evaluate-adaptive-planning.py` for paired static/adaptive
fictional development and held-out comparisons; its results do not claim defect discovery.

## Definition of Done

1. Meet the task's observable acceptance criteria and keep changes within scope.
2. Pass relevant local and GitHub checks. Record the reason for any pending check. Preserve failure evidence while remediation is in progress.
3. Update affected product documentation. Record task state, decisions and handoff outside the repository. Ensure a successor can recover the work from the referenced commit.
4. Integrate through the authorized review process and mark the task `DONE` after confirming the merge. See [Contributing](../CONTRIBUTING.md#commits-and-pull-requests).
