# Handoffs

Use the [handoff template](../../templates/HANDOFF.md) to record a transfer. Keep the latest record per task here or link to its canonical location. The successor confirms the reference, next action and ownership on the [task board](TASKS.md).

| Task | Latest handoff | Git reference | Date |
| --- | --- | --- | --- |
| TASK-001 | [Repository bootstrap](#task-001--repository-bootstrap) | `d72f632331b2c9783149d02bd0fa0760b2957a38` | 2026-11-30 |
| TASK-002 | [Knowledge foundation](#task-002--knowledge-foundation) | `fix/knowledge-foundation-remediation` | 2026-11-30 |
| TASK-003 | [Contextual knowledge retrieval](#task-003--contextual-knowledge-retrieval) | `feat/contextual-retrieval-engine` | 2026-11-30 |
| TASK-004 | [MCP STDIO adapter](#task-004--mcp-stdio-adapter) | `feat/mcp-server` | 2026-12-01 |
| TASK-008 | [Packaging and installation experience](#task-008--packaging-and-installation-experience) | `feat/distribution-and-installation` | 2026-12-04 |

## TASK-001 — Repository bootstrap

- Task — [TASK-001](TASKS.md#task-001--repository-bootstrap).
- Owner — bootstrap session. The repository owner created the private repository.
- Worktree — `/workspace/bugatlas-github` on `docs/TASK-001-record-integration` with the private BugAtlas repository as `origin`. Local `main` was synchronized to the integrated commit.
- Reference — integrated commit `d72f632331b2c9783149d02bd0fa0760b2957a38`, with successful checks on PR head `ff3f2307eafb81682b6a2a40d66ef8d85dc6eef8`.
- State — package, tests, CI and documentation are implemented and locally validated. The private repository and active inherited workflow are verified. The bootstrap PR is merged. All five PR checks and both post-merge workflows passed. The PR has an empty review history, and the branch is unprotected. [PR #1](https://github.com/DouglasScholl/BugAtlas/pull/1)
- Changes — the bootstrap changes are available in PR #1. Key paths include `src/bugatlas/`, `tests/unit/`, `pyproject.toml`, `uv.lock`, `.github/workflows/python.yml`, and the template's documentation, adapter and review files.
- Decisions — local-first module boundaries, Git-backed context and phased dependencies. [ADRs](../decisions/README.md)
- Verification — see the [post-merge checkpoint](CHECKPOINTS.md#task-001--post-merge-verification) for the integrated SHA and Actions runs.
- Repository administration — GitHub returned HTTP 403 for description, topics and the update that would require the five checks and an independent approval on `main`. The PR author is the only registered collaborator.
- Next action — the owner should configure the repository safeguards and arrange an independent review of the integrated bootstrap. Record the outcome and follow the review procedure for pending changes. Follow the [contribution workflow](../../CONTRIBUTING.md#commits-and-pull-requests).
- Follow-up — keep TASK-001 `BLOCKED` until the governance and review items are resolved. Leave [TASK-002](TASKS.md#task-002--define-the-knowledge-foundation) in the backlog pending Phase 02 authorization.

## TASK-002 — Knowledge foundation

- Task — [TASK-002](TASKS.md#task-002--define-the-knowledge-foundation).
- Integrated reference — [PR #3](https://github.com/DouglasScholl/BugAtlas/pull/3), merged into `main` at `27b07e557c4cf282f6f39217205a17f2ed942e06`.
- Verification — Python passed on the PR and on the merge commit. The inherited PR evidence check failed before and after the merge. The post-merge push ran the structure check. [Checkpoint](CHECKPOINTS.md#task-002--integration-and-remediation)
- Corrective branch — `fix/knowledge-foundation-remediation`. Advisory heuristic categories and explicit links have a documented consumer rule. The [review](../KNOWLEDGE_REVIEW.md#phase-021-review) records each flagged link and the priority fixture observations.
- Next action — confirm hosted checks on the corrective PR and arrange an authorized independent review. The owner should verify and configure the required checks and independent approval on `main`. The historical PR evidence gap remains recorded in the checkpoint.
- Follow-up — [PR #4](https://github.com/DouglasScholl/BugAtlas/pull/4) integrated at `91a78124d37db25fdf894888f4701196f5b16767` with passing push workflows. The latest PR #3 evidence check passed after a retrospective description correction. Catalog records still carry `needs_human_review`.

## TASK-003 — Contextual knowledge retrieval

- Reference — `feat/contextual-retrieval-engine`, from Phase 02.1 merge `91a78124d37db25fdf894888f4701196f5b16767`.
- Deliverable — local catalog index, explainable retrieval API and CLI, 36 judged evaluation contexts, tests and CI smoke checks. [Retrieval](../RETRIEVAL.md) · [Evaluation](../RETRIEVAL_EVALUATION.md)
- Next action — verify the corrective evidence and Phase 03 hosted checks, obtain an independent human review and confirm the repository safeguards. Integrate under the contribution procedure. Phase 04 needs separate authorization.

## TASK-004 — MCP STDIO adapter

- Base — [PR #5](https://github.com/DouglasScholl/BugAtlas/pull/5) merged at `7deecc24f55a4a7a8a5f44701a14fc1bb1d4da77`.
- Delivery — `feat/mcp-server`, official SDK, tool contracts, local demo and CI checks. [MCP guide](../MCP.md)
- Next action — Check the current PR head, obtain human review of the workflow change and confirm repository safeguards before merging. Phase 05 requires separate authorization.

## TASK-005 — Agent Skills

- Owner and branch — Phase 05 session on `feat/agent-skills`, based on the integrated Phase 04 main at `5f2aef1`.
- Changes — six self-contained skill directories with local resources, validation and evaluation CLI, example report and three workflow walkthroughs, 24 behavioral cases, and CI validation for the source suite. [Installation](../../skills/README.md) · [Architecture](../AGENT_SKILLS.md)
- Evidence — baseline, structural validation, upstream spec validator, local MCP contract validation and test coverage are in the [checkpoint](CHECKPOINTS.md#task-005--skill-validation). The [evaluation report](../../evaluation/skills/report.json) records pending trials.
- Remaining review — the current PR head needs passing hosted checks, confirmed safeguards and independent human review for the CI changes. Local validation does not establish agent activation or behavioral improvements.
- Next action — review and integrate Phase 05 using the existing contribution procedure. Use pinned host setups for optional supervised trials. Keep Phase 06 pending separate authorization.

## TASK-006 — Heuristic engine

- Branch — `feat/heuristic-engine`, based on integrated Phase 05 at `60d98da`.
- Changes — 32 rules and a reusable template, scoped compatibility and generation, compact and detailed explanations, Python and CLI entry points, 3 new MCP tools, and updates to four Agent Skills. [Architecture and examples](../HEURISTIC_ENGINE.md)
- Evidence — [checkpoint](CHECKPOINTS.md#task-006--heuristic-engine-verification), [offline measurements](../../evaluation/hypotheses/README.md) and [ADR 0008](../decisions/0008-bounded-contextual-hypotheses.md).
- Open review — verify current-head CI and repository safeguards and obtain independent human workflow approval. Independently review the new rule catalog and fixture judgments before interpreting them as measures of practical QA quality.
- Next action — integrate Phase 06 through the contribution workflow. Session and coverage management is the next implementation phase and requires separate authorization.

## TASK-007 — Persistent sessions

- Branch — `feat/session-coverage-management`, based on integrated Phase 06 at `06ee288`.
- Changes — independent SQLite migrations and revisions, append-only history, exact write replay, explicit coverage, scoped recommendations and portable QA reports. CLI and MCP share the domain service. Six Agent Skills can recover and continue sessions. [Architecture and procedures](../SESSIONS.md)
- Evidence — [local results](CHECKPOINTS.md#task-007--session-verification) and the [executed recovery demonstration](../../evaluation/sessions/stdio-demo.json).
- Open review — verify hosted checks and repository safeguards on the current PR, then obtain independent workflow approval. Recorded measurements describe local fixture mechanics and latency.
- Next action — integrate Phase 07 through the established review workflow. The Phase 08 autonomous benchmark needs separate authorization.

## TASK-008 — Packaging and installation experience

- Authorization — the user requested Phase 09.3 implementation, private distribution
  preparation, validation and documentation. Package publication is expressly prohibited.
- Base and branch — baseline `6c1d020` was on `work`; implementation is on
  `feat/distribution-and-installation`.
- Predecessor review — project state, task board, architecture, standards, ADR index, tests,
  roadmap, handoff and checkpoints were read. The recorded project state named Phase 07 as
  current. No implementation or completion records for Phase 09.1 or 09.2 were present in
  this checkout, so their review remains unverified.
- Implementation — bundled catalog and skills, `importlib.resources` discovery, platform
  cache/data/config/log paths, automatic index and session initialization, `doctor`, skills
  list/install/uninstall, package resource checks, artifact validation and isolated smoke
  scripts, private three-OS distribution workflow, manual private release-preparation workflow,
  and bilingual installation guides. See [ADR 0010](../decisions/0010-portable-package-and-user-storage.md).
- Validation — 226 tests passed on Linux/CPython 3.12.14; lint, formatting, Mypy, pip/pipx/uv
  local installs, source and wheel smoke checks, and MCP SDK handshake/tool invocation passed.
  Actual sizes and smoke timings are recorded in the [checkpoint](CHECKPOINTS.md#task-008--packaging-and-installation-experience).
  Do not report unobserved hosted platform results as successful.
- Constraints — only Linux with CPython 3.12 is available locally. Check current GitHub
  permissions and safeguards before PR creation. Do not bypass them. Do not publish a package,
  marketplace listing or public release. Do not start Phase 09.4.
- PR — [private PR #12](https://github.com/DouglasScholl/BugAtlas/pull/12) is open from commit
  `837ee289947129f29dd365301b03003682651cfc`. GitHub had not reported hosted runs at the
  checkpoint. Review Linux, Windows and macOS checks and obtain required independent approval
  before merge.
- Next action — monitor PR checks, address failures, and wait for independent workflow and
  storage migration review. Do not merge around required safeguards.
