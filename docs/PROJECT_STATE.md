# Project state

| Field | Status |
| --- | --- |
| Current phase | Phase 06 — heuristic engine, in integration review |
| Updated | 2026-12-01 |
| Integrated in Phase 02 | YAML taxonomy, 100 defect patterns across 12 categories, 25 heuristics, typed catalog loading, validation and statistics CLI, and a catalog validation step in the Python CI matrix. |
| Local verification | On CPython 3.12.14, 3.13.18 and 3.14.10, 34 tests passed on each version, along with catalog validation, Ruff and strict Mypy. Template validation, actionlint and a clean wheel install passed. Python 3.12 line coverage for the knowledge layer was 99.60% (251 of 252 statements). |
| Integration | Phase 01 was integrated via PRs #1 and #2. [PR #3](https://github.com/DouglasScholl/BugAtlas/pull/3) integrated Phase 02 at `27b07e557c4cf282f6f39217205a17f2ed942e06`. Python passed on the PR and after merge. The PR evidence check failed and was skipped on the subsequent push. See the [checkpoint](agents/CHECKPOINTS.md#task-002--integration-and-remediation). |
| Known limitations | All 125 entries require independent semantic review. The wheel supplies the CLI and Python modules, with the YAML catalog loaded from a checkout or another source directory. |
| Phase 02.1 correction | [PR #4](https://github.com/DouglasScholl/BugAtlas/pull/4) integrated at `91a78124d37db25fdf894888f4701196f5b16767` and passed both push workflows. [PR #3 evidence](https://github.com/DouglasScholl/BugAtlas/actions/runs/46544570984) passed after its description was completed retrospectively. |
| Phase 03 | [PR #5](https://github.com/DouglasScholl/BugAtlas/pull/5) merged at `7deecc24f55a4a7a8a5f44701a14fc1bb1d4da77`. See [retrieval](RETRIEVAL.md) and [evaluation](RETRIEVAL_EVALUATION.md). |
| Phase 04 | [PR #6](https://github.com/DouglasScholl/BugAtlas/pull/6) merged at `5f2aef1`, adding local STDIO and eight schema-backed tools. Phase 05 repeated the baseline on Linux, with 49 tests passing and an official MCP SDK handshake. [MCP guide](MCP.md) |
| Phase 05 | Six Agent Skills, independent directory validation, 24 behavior fixtures, offline report generation and CI steps on `feat/agent-skills`. On Linux with CPython 3.12.14, 3.13.5 and 3.14.10, 102 tests passed on each version. On 3.12, the new utilities covered 301 of 304 statements (99.01%). [Architecture and examples](AGENT_SKILLS.md) |
| Phase 05 integration | [PR #7](https://github.com/DouglasScholl/BugAtlas/pull/7) merged at `60d98da` after passing PR CI. Independent review evidence and live agent trials remain pending. |
| Phase 06 | 32 versioned combination rules, bounded generation, three new read-only MCP tools, CLI integration, skill guidance, and a 44-case offline comparison. The local suite passed 145 tests with full engine statement coverage. [Engine](HEURISTIC_ENGINE.md) · [Measured results](../evaluation/hypotheses/README.md) |
| Next priority | Complete Phase 06 hosted checks and independent human review, then consider separately authorized session and coverage management. |

See the [task board](agents/TASKS.md), [handoff](agents/HANDOFF.md), [roadmap](ROADMAP.md) and [decisions](decisions/README.md). Use Git for the history and update this summary when the state materially changes.
