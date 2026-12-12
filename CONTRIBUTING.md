# Contributing

Read the agent instructions and collaboration protocol. Use one branch per task, such as `feature/TASK-002-knowledge-taxonomy`, `fix/TASK-003-description` or `docs/TASK-004-description`. See [AGENTS.md](AGENTS.md) and the [protocol](docs/agents/PROTOCOL.md).

## Knowledge contributions

Patterns and heuristics are YAML records. QA professionals may start with the [knowledge contribution issue form](.github/ISSUE_TEMPLATE/knowledge.yml); Python development experience is not required to describe a useful pattern, heuristic, rule, or evaluation scenario. Maintainers can help map the proposal to the catalog. Contributors making the repository changes can follow the [catalog guide](knowledge/README.md), use its templates, validate the full catalog from the repository root, and review original guidance with appropriate references against the [knowledge rubric](docs/KNOWLEDGE_REVIEW.md).

## Combination rule contributions

Use the [rule authoring guide](knowledge/rules/README.md) and the supplied template. Link actual
knowledge IDs, exercise one meaningful mechanism, document the prerequisites and alternatives,
and run the rule and hypothesis evaluation checks.

## Agent Skills contributions

Follow the [skill contribution guide](skills/README.md#contribute) and review
changed instructions for activation, context size, scope, evidence quality,
tool fallbacks and standalone distribution. Run the skill and fixture validators.
Use the [behavioral evaluation rubric](evaluation/skills/README.md) for claims about agent execution.

## Commits and pull requests

1. For each completed stage, review the diff, run checks, and update documentation, task records and checkpoints. Use `git add -- <paths>` and inspect `git diff --cached` for scope and sensitive content. Use a separate worktree or coordinate with the owner if staging contains another task's work.
2. Commit the authorized changes using scoped Conventional Commits and the configured Git identity. Preserve authorship and signatures. Omit co-authorship trailers and promotional signatures. See the [commit standard](docs/STANDARDS.md#commits).
3. Push the branch with `git push -u origin <branch>` and use `gh pr view` to check for an existing PR. If needed, fill in the [PR template](.github/PULL_REQUEST_TEMPLATE.md), reference the task and use `gh pr create --base main --head <branch> --title '<scoped title>' --body-file <file>`.
4. Send the PR and head SHA for authorized independent review. If an authorized reviewer is configured, request review with `gh pr edit <pr> --add-reviewer <login>`. Follow `gh pr checks <pr> --watch` and check the configured required checks. The template validates structure and submission evidence. Reviewers check the diff, criteria, validation, architecture, security and regressions. Workflow, security, permission changes and destructive or out-of-scope changes require human approval. Formal GitHub approval requires a distinct authorized identity.
5. Confirm the current head SHA, reviews and checks with `gh pr view <pr> --json headRefOid,mergeStateStatus,reviewDecision,statusCheckRollup`. With safeguards in place, queue the approved PR using `gh pr merge <pr> --auto --squash --match-head-commit <reviewed-sha>` when enabled. If the SHA changes or a check fails, review and validate again. Keep integration pending if required protection, checks or approvals are unavailable.
6. Confirm `MERGED` and record the integrated SHA with `gh pr view <pr> --json state,mergeCommit`. Synchronize the `main` worktree with `git pull --ff-only`. Mark the task `DONE` in the official tracker or integrate a short maintenance PR for the Markdown board and handoff. Apply the same review and validation to that PR. Clean up the integrated branch and worktree when safe.

### Merge policy

- A PR is integrated only after an independent review of the exact head SHA that will be merged. The review must be traceable (reviewer, run or review id, SHA) and cover the diff, documentation, pending items and tests. A new head requires a new review.
- Repository protections and required checks stay in force and are never bypassed. When GitHub does not provide a formal approval, record the internal review as such: it is not a GitHub approval.
- An HTTP 401 from the GitHub review API does not block integration by itself. Record it, keep the other protections and integrate through the permitted route.
- A worker never approves or merges its own work. The orchestrator integrates reviewed work, records the merge SHA and moves on.
- A PR with an applicable mandatory acceptance criterion (for example an ADR gate) still pending must not be integrated. Say so in the PR and the task record. The sequence of PR #59 (integrated before ADR 0042 gate item 4 was declared mandatory) is a historical record and not a precedent.
- The orchestrator holds standing authorization to merge a technically approved PR without routine confirmation, within the rules above.

## Git Worktrees

```sh
git fetch origin
git worktree list
git worktree add -b feature/TASK-002-description ../bugatlas-task-002 origin/main
```

Record the task, branch and worktree in the board. To resume an existing branch, check that it is free and use `git worktree add ../bugatlas-task-002 feature/TASK-002-description`. Coordinate conflicts, review the diff against `origin/main` and rerun checks after merging current changes from `origin/main`.

After integration, verify that the worktree is clean before `git worktree remove ../bugatlas-task-002`. Use `git branch -d` only when Git recognizes the merge. Squash merges can leave the original branch unrecognized. Destructive commands, removing unmerged work and rewriting shared history require explicit authorization.

## GitHub configuration

- Confirm private visibility, `main`, Issues, Actions and read/write access for the authorized actors. Keep the repository private until the project owner authorizes publication.
- Protect `main` with required PRs, independent approval, dismissal of stale approvals, conversation resolution, blocked force pushes and protections that apply to administrators. Assign an authorized human reviewer for critical changes.
- After the first run, configure the inherited **Estrutura do template** and **Evidências da pull request** checks and the **Python 3.12**, **Python 3.13** and **Python 3.14** checks. Use a private repository plan that supports the required safeguards.
- Enable squash merging and auto-merge where supported by the repository and protections. Keep automatic integration disabled when the safeguards or authorized review cannot be established.
- The template copies files. Configure governance in the derived repository. Workflows use read-only contents access and require no extra secrets.
