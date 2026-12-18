# Contributing

Use one branch per task, such as `feature/TASK-002-knowledge-taxonomy`, `fix/TASK-003-description` or `docs/TASK-004-description`. Agents follow [AGENTS.md](AGENTS.md).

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

1. For each completed stage, review the diff, run checks, and update affected documentation. Keep agent task records and checkpoints outside the repository. Use `git add -- <paths>` and inspect `git diff --cached` for scope and sensitive content. Use a separate worktree or coordinate with the owner if staging contains another task's work.
2. Commit the authorized changes using scoped Conventional Commits and the configured Git identity. Preserve authorship and signatures. Omit co-authorship trailers and promotional signatures. See the [commit standard](docs/STANDARDS.md#commits).
3. Push the branch with `git push -u origin <branch>` and use `gh pr view` to check for an existing PR. If needed, fill in the [PR template](.github/PULL_REQUEST_TEMPLATE.md), reference the task and use `gh pr create --base main --head <branch> --title '<scoped title>' --body-file <file>`.
4. Send the PR and its head SHA to an independent reviewer (see the [merge policy](#merge-policy)). A formal GitHub review needs a distinct authorized identity and is requested with `gh pr edit <pr> --add-reviewer <login>` when one is configured. Record the evidence required by [Evidence without hosted checks](#evidence-without-hosted-checks). Reviewers check the diff, documentation, criteria, validation, architecture, security and regressions at that head.
5. Confirm the head SHA, reviews and checks with `gh pr view <pr> --json headRefOid,mergeStateStatus,reviewDecision,statusCheckRollup`. The supervisor integrates, with `gh pr merge <pr> --squash --match-head-commit <reviewed-sha>` (or `--auto` when auto-merge is enabled and protections exist). If the head changes, review and validate again. Keep integration pending if a required protection, check or approval is unavailable. Never work around one.
6. Confirm `MERGED` and record the integrated SHA with `gh pr view <pr> --json state,mergeCommit`. Synchronize the `main` worktree with `git pull --ff-only`. The supervisor marks the task `DONE`; follow [Recording the merge](#recording-the-merge). Clean up the integrated branch and worktree when safe.

### Merge policy

This section is the canonical rule for review and integration. Other documents link here instead of restating it.

- **Roles.** A worker owns one coherent task, implements and validates it, and requests review. The independent reviewer is a distinct session or identity that did not author the change. The supervisor (orchestrator) integrates. A worker never approves or merges its own work.
- **Exact head.** A PR is integrated only after an independent review of the exact head SHA that will be merged. The review is traceable (reviewer, run or review id, SHA) and covers the diff, the documentation, pending items and tests. Documentation-only changes get the same review of the final head. A new head requires a new review.
- **Protections stay in force.** Repository protections and required checks apply as configured and are never bypassed: no admin override, no force push, no disabling of protections or workflows to obtain a merge. Where a protection is not configured or a hosted check does not exist, say so; do not treat the policy in this section as if it were enforced by GitHub.
- **Internal review is not GitHub approval.** An internal review run (for example Luna in Orchestrator) is recorded as an internal review. It does not satisfy required reviews or branch protection and never authorizes a merge on its own. An HTTP 401 from the GitHub review API does not block integration by itself: record it, keep the other protections and integrate through the permitted route.
- **Pending mandatory criteria.** A PR with an applicable mandatory acceptance criterion (for example an ADR gate) still pending must not be integrated. Say so in the PR and the task record. Prior merges do not waive acceptance criteria.
- **Standing authorization.** The supervisor may merge a technically approved PR without routine confirmation, within the rules above. See [maintainer approval](#maintainer-approval).

### Maintainer approval

Obtain explicit approval before changing scope, accepted decisions, technology or dependencies, enabling Actions, modifying workflows, permissions or protections, publishing releases or taking sensitive or destructive actions. This includes decisions about credentials, private data, security and cost. Escalate blocked approvals, exhausted quotas and persistent blockers after trying alternatives. Final roadmap acceptance belongs to the maintainer. Resolve ordinary implementation and validation issues within the approved scope.

### Evidence without hosted checks

GitHub Actions is disabled for this repository, so no Actions check runs. Read the PR instead of predicting: `statusCheckRollup` may still list checks from other providers. State in the PR which checks it shows and that none comes from Actions; do not describe missing checks as passed or as "not applicable".

- Local evidence is mandatory, is recorded in the PR and states: the exact head SHA, the commands, the environment (OS, interpreter and tool versions) and the observed results, including failures and skipped checks.
- Local evidence supports the review. It does not equal a required hosted check, does not satisfy a protection that requires one, and does not permit a bypass. If a required check cannot run, integration waits for the maintainer.
- Re-run the relevant checks when the head changes. Evidence recorded for an earlier SHA stays labeled with that SHA.

### Recording the merge

Record the integrated SHA, reviewed head and review reference in the external task record. Keep handoffs there and avoid bookkeeping-only pull requests.

## Git Worktrees

```sh
git fetch origin
git worktree list
git worktree add -b feature/TASK-002-description ../bugatlas-task-002 origin/main
```

Record the task, branch and worktree in the external task record. To resume an existing branch, check that it is free and use `git worktree add ../bugatlas-task-002 feature/TASK-002-description`. Coordinate conflicts, review the diff against `origin/main` and rerun checks after merging current changes from `origin/main`.

After integration, verify that the worktree is clean before `git worktree remove ../bugatlas-task-002`. Use `git branch -d` only when Git recognizes the merge. Squash merges can leave the original branch unrecognized. Destructive commands, removing unmerged work and rewriting shared history require explicit authorization.

## GitHub configuration

This section describes the safeguards the project intends to have. It is not a record of what is configured: verify the live settings before relying on any of them, and report a missing one instead of assuming it.

- Confirm private visibility, `main`, Issues and read/write access for the authorized actors. Keep the repository private until the project owner authorizes publication.
- Protect `main` with required PRs, independent approval, dismissal of stale approvals, conversation resolution, blocked force pushes and protections that apply to administrators. Assign an authorized human reviewer for the changes that need maintainer approval ([criteria](#maintainer-approval)).
- GitHub Actions is currently disabled. The retained workflows (**Estrutura do template**, **Evidências da pull request**, **Python 3.12**, **Python 3.13**, **Python 3.14** and the distribution and installer workflows) do not run, so they cannot be required checks. Enabling Actions, or changing a workflow or protection, needs the maintainer's explicit authorization. Until then follow [Evidence without hosted checks](#evidence-without-hosted-checks). Enabling Actions and configuring any check as required are separate maintainer-authorized changes; this document does not do either.
- Enable squash merging and auto-merge only where the repository and protections support them. Keep automatic integration disabled when the safeguards or authorized review cannot be established.
- The template copies files. Configure governance in the derived repository. Workflows use read-only contents access and require no extra secrets.
