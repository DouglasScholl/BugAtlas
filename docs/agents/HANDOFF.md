# Handoffs

Use the [handoff template](../../templates/HANDOFF.md) to record a transfer. Keep the latest record per task here or link to its canonical location. The successor confirms the reference, next action and ownership on the [task board](TASKS.md).

| Task | Latest handoff | Git reference | Date |
| --- | --- | --- | --- |
| TASK-001 | [Repository bootstrap](#task-001--repository-bootstrap) | `d72f632331b2c9783149d02bd0fa0760b2957a38` | 2026-11-30 |
| TASK-002 | [Knowledge foundation](#task-002--knowledge-foundation) | `feat/knowledge-foundation` | 2026-11-30 |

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
- Checkout — `/workspace/BugAtlas`, branch `feat/knowledge-foundation`, based on `781c20ae5348d67ef09e547b278785807b46365d` from `main`.
- Deliverable — versioned taxonomy, 100 patterns, 25 heuristics, deterministic validation and statistics CLI, tests, CI and QA contribution guides. [Catalog](../../knowledge/README.md) · [ADR 0004](../decisions/0004-versioned-knowledge-catalog.md)
- Verification — local Python matrix and workflow validation passed. [Checkpoint](CHECKPOINTS.md#task-002--local-verification)
- Review — every pattern and heuristic has `needs_human_review`. Direct access to several source sites was restricted during authoring. [Review rubric](../KNOWLEDGE_REVIEW.md)
- Integration — GitHub accepted the branch push. The cloud proxy denied `api.github.com` with HTTP 403 when the CLI tried to open the PR. The proposed title and body passed the base branch's PR evidence validator locally.
- Next action — open the PR in an authenticated GitHub session. Then complete hosted checks and independent review of the workflow and catalog. Preserve private visibility and confirm branch safeguards before integration. [Open PR form](https://github.com/DouglasScholl/BugAtlas/pull/new/feat/knowledge-foundation)
