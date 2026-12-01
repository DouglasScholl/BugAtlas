# Project state

| Field | Status |
| --- | --- |
| Current phase | Phase 04 — MCP STDIO adapter, in review |
| Updated | 2026-12-01 |
| Integrated in Phase 02 | YAML taxonomy, 100 defect patterns across 12 categories, 25 heuristics, typed catalog loading, validation and statistics CLI, and a catalog validation step in the Python CI matrix. |
| Local verification | On CPython 3.12.14, 3.13.18 and 3.14.10, 34 tests passed on each version, along with catalog validation, Ruff and strict Mypy. Template validation, actionlint and a clean wheel install passed. Python 3.12 line coverage for the knowledge layer was 99.60% (251 of 252 statements). |
| Integration | Phase 01 was integrated via PRs #1 and #2. [PR #3](https://github.com/DouglasScholl/BugAtlas/pull/3) integrated Phase 02 at `27b07e557c4cf282f6f39217205a17f2ed942e06`. Python passed on the PR and after merge. The PR evidence check failed and was skipped on the subsequent push. See the [checkpoint](agents/CHECKPOINTS.md#task-002--integration-and-remediation). |
| Known limitations | All 125 entries require independent semantic review. The wheel supplies the CLI and Python modules, with the YAML catalog loaded from a checkout or another source directory. |
| Phase 02.1 correction | [PR #4](https://github.com/DouglasScholl/BugAtlas/pull/4) integrated at `91a78124d37db25fdf894888f4701196f5b16767` and passed both push workflows. [PR #3 evidence](https://github.com/DouglasScholl/BugAtlas/actions/runs/46544570984) passed after its description was completed retrospectively. |
| Phase 03 | [PR #5](https://github.com/DouglasScholl/BugAtlas/pull/5) merged at `7deecc24f55a4a7a8a5f44701a14fc1bb1d4da77`. See [retrieval](RETRIEVAL.md) and [evaluation](RETRIEVAL_EVALUATION.md). |
| Phase 04 | STDIO server and eight schema-backed tools on `feat/mcp-server`. [MCP guide](MCP.md) |
| Next priority | Verify hosted checks, arrange independent review and confirm safeguards before Phase 04 integration. |

See the [task board](agents/TASKS.md), [handoff](agents/HANDOFF.md), [roadmap](ROADMAP.md) and [decisions](decisions/README.md). Use Git for the history and update this summary when the state materially changes.
