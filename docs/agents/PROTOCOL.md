# Collaboration protocol

1. **Start.** Confirm Git state, project status, task and the relevant handoff or checkpoint. Load module details and decisions as needed. [Agent instructions](../../AGENTS.md)
2. **Claim.** Choose a `READY` task with satisfied dependencies. Verify ownership, reserve it in the official board, announce the worktree and coordinate changes to shared files. [Task board](TASKS.md)
3. **Plan.** Link acceptance criteria to checks, identify affected files and interfaces, and write a checkpoint. A session may perform multiple roles. [Agent roles](ROLES.md)
4. **Implement.** Work on the task branch. Use separate worktrees for concurrent work. Record checkpoints at meaningful transitions and make atomic commits after review and validation.
5. **Validate and integrate.** Record observed outcomes, push the branch and open or reuse a PR. Record local evidence and follow independent review of the exact head. Maintainer approval is needed only in the cases listed in [autonomy and escalation](#autonomy-and-escalation). The [merge policy](../../CONTRIBUTING.md#merge-policy) and [evidence without hosted checks](../../CONTRIBUTING.md#evidence-without-hosted-checks) are canonical: workers never approve or merge their own work, and the supervisor integrates.
6. **Transfer.** Preserve context in Git or the official tracker. Record a recoverable commit, worktree state and a concrete next action. Confirm the reference and ownership transfer with the successor. [Handoffs](HANDOFF.md)
7. **Resolve conflicts.** Pause edits to conflicting files, compare their bases and diffs, coordinate with the owners and rerun checks after resolution. Decide ordinary technical choices inside the authorized architecture with the owners. Escalate only a disagreement that would change the approved scope, the roadmap or an accepted ADR ([criteria](#autonomy-and-escalation)).
8. **Recover.** Verify branch, worktree, HEAD and pending changes. Compare them with the last checkpoint, identify the last reliable state and record discrepancies. If local changes are inaccessible, coordinate with the owner before recreating them.
9. **Close.** Update the relevant task, state, ADR and handoff. After confirmed merge, synchronize `main`, record the integrated SHA, mark the task `DONE` and record the next priority. Fold these records into the next task's PR ([recording the merge](../../CONTRIBUTING.md#recording-the-merge)); do not open a standalone PR for a routine merge.

In sequential sessions, the successor claims work after handoff. Concurrent sessions keep distinct reservations and coordinate interface changes and merge order.

## Autonomy and escalation

The maintainer approves the roadmap once. Within an approved roadmap the supervisor assigns, sequences and integrates work without asking again, and a worker owns one coherent task end to end. Ordinary problems are resolved by the owner: a failing test or check, a review finding, a merge conflict, a stale branch, a flaky tool or a documentation gap. Fix, re-run, record the result and continue.

Stop and ask the maintainer only for:

- a pending authorization the agent cannot grant itself: enabling Actions, approving a host or account tool, changing a protection, workflow, permission or security setting, or publishing a release;
- a material change outside the approved scope, roadmap or an accepted ADR, or a technology change (stack, runtime or a new dependency that [AGENTS.md](../../AGENTS.md) requires authorization for). A technical choice inside the authorized architecture and technology is ordinary;
- a sensitive decision (security, credentials, permissions, data, cost, publication, destructive action);
- exhausted quotas or credits that block the work;
- a persistent blocker that repeated, different attempts did not remove, reported with what was tried;
- the final acceptance of the roadmap, once its gates are met.

These cases also define which changes are critical and need human approval. Anything else is not escalated.

ADR gates and their criteria stay as written, for example ADR 0042 gate item 4. The supervisor coordinates the validation a gate requires. A host or account authorization that the validation needs but is pending is reported as a pending authorization (first bullet); it is not a pass, and it does not move the gate's technical decision to the maintainer. A gate is not met until its criteria are observed.

Report the pending item, what is blocked and the concrete next action. Do not pause an unrelated task while waiting. The workflow rules live in this repository. The authorization and policies of the host or tool (sandbox, approvals, permissions) continue to apply and are not copied here: apply both, and escalate a conflict you cannot satisfy under both.

## Sources of truth

| Information | Source |
| --- | --- |
| Agent behavior | [AGENTS.md](../../AGENTS.md) |
| Requirements and scope | [PROJECT.md](../PROJECT.md) |
| Architecture | [ARCHITECTURE.md](../ARCHITECTURE.md) |
| Technical standards | [STANDARDS.md](../STANDARDS.md) |
| Review, integration and evidence | [Merge policy](../../CONTRIBUTING.md#merge-policy) |
| Autonomy and escalation | [This protocol](#autonomy-and-escalation) |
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
