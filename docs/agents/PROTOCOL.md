# Collaboration protocol

1. **Start.** Confirm Git state, project status, task and the relevant handoff or checkpoint. Load module details and decisions as needed. [Agent instructions](../../AGENTS.md)
2. **Claim.** Choose a `READY` task with satisfied dependencies. Verify ownership, reserve it in the official board, announce the worktree and coordinate changes to shared files. [Task board](TASKS.md)
3. **Plan.** Link acceptance criteria to checks, identify affected files and interfaces, and write a checkpoint. A session may perform multiple roles. [Agent roles](ROLES.md)
4. **Implement.** Work on the task branch. Use separate worktrees for concurrent work. Record checkpoints at meaningful transitions and make atomic commits after review and validation.
5. **Validate and integrate.** Record observed outcomes, push the branch and open or reuse a PR. Follow CI and independent review. Critical changes require human approval. [Contribution workflow](../../CONTRIBUTING.md#commits-and-pull-requests) and [merge policy](../../CONTRIBUTING.md#merge-policy): the exact head needs a traceable independent review, workers never approve or merge their own work, the orchestrator integrates.
6. **Transfer.** Preserve context in Git or the official tracker. Record a recoverable commit, worktree state and a concrete next action. Confirm the reference and ownership transfer with the successor. [Handoffs](HANDOFF.md)
7. **Resolve conflicts.** Pause edits to conflicting files, compare their bases and diffs, coordinate with the owners and rerun checks after resolution. Escalate disagreements about scope or architecture to the maintainer.
8. **Recover.** Verify branch, worktree, HEAD and pending changes. Compare them with the last checkpoint, identify the last reliable state and record discrepancies. If local changes are inaccessible, coordinate with the owner before recreating them.
9. **Close.** Update the relevant task, state, ADR and handoff. After confirmed merge, synchronize `main`, record the integrated SHA, mark the task `DONE` and record the next priority.

In sequential sessions, the successor claims work after handoff. Concurrent sessions keep distinct reservations and coordinate interface changes and merge order.

## Sources of truth

| Information | Source |
| --- | --- |
| Agent behavior | [AGENTS.md](../../AGENTS.md) |
| Requirements and scope | [PROJECT.md](../PROJECT.md) |
| Architecture | [ARCHITECTURE.md](../ARCHITECTURE.md) |
| Technical standards | [STANDARDS.md](../STANDARDS.md) |
| Task ownership and status | [TASKS.md](TASKS.md) or the official tracker |
| Project summary | [PROJECT_STATE.md](../PROJECT_STATE.md) |
| Handoffs | [HANDOFF.md](HANDOFF.md) |
| Intermediate progress | [CHECKPOINTS.md](CHECKPOINTS.md) |
| Durable operational knowledge | [MEMORY.md](MEMORY.md) |
| Architecture decisions and rationale | [ADRs](../decisions/README.md) |
| Implementation | Source at the referenced Git commit |
| Evidence of behavior | Tests and observed results for the recorded commit and environment |

If implementation and documents disagree, verify the commit, history and evidence before changing scope. Report the discrepancy and update the relevant source. Use links to reuse context.

## Future MCP access to contributor context

The contributor workflow runs on Git and Markdown. A future contributor-context service could expose reads such as `get_project_context`, `get_project_standards`, `get_current_task`, `get_last_checkpoint` and `get_project_summary`. Writes such as `claim_task`, `release_task`, `update_task_status`, `save_checkpoint`, `register_decision` and `handoff_task` would have to use the canonical store and preserve IDs, authorship, timestamps, Git references and permissions. Concurrent claims would need atomic conditional writes with versioned records and idempotent request IDs. This template extension is independent of the product's planned MCP interface.
