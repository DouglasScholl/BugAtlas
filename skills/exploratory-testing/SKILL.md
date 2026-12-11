---
name: exploratory-testing
description: Orchestrate a bounded, adaptive functional QA investigation across an authorized workflow. Use to discover defects and meaningful gaps beyond a single scripted happy path.
---

# Exploratory testing

Use this as the session-level workflow. Load only relevant companion skills and references; no investigation requires every skill or tool.

1. Fix an explicit objective, authorized scope, data and side-effect limits, exclusions, available tools, and separate browser-interaction and estimated-effort budgets. Preserve room to reproduce suspicious behavior.
2. Observe the authorized application, map functionality and relationships, and report meaningful facts in a compact batch. Keep requirements, observations, inferences, hypotheses, unknowns, and exclusions distinct.
3. Use the high-level BugAtlas cycle when available: `start_exploration`, `explore_next`, `record_outcomes`, then `explore_next` again when outcomes or discovery add useful information. Use `finish_exploration` when justified. Completing registered investigations does not automatically complete exploration.
4. Prioritize a diverse, grounded experiment that varies a meaningful condition or operation, identifies what changes and what stays controlled, names the comparison and oracle, and fits scope and budget. Treat candidate scores as ranking signals, not defect probabilities.
5. Record exact executed variations and evidence with outcomes in a batch. Evaluate and adapt: passed means only those conditions passed; suspicious merits focused reproduction; blocked requires a changed prerequisite before retry; new observations or relationships may change priorities.
6. When candidates are absent or insufficient, discover again by observing and mapping already authorized functionality. Record new components only for targets with `discover_components`. Record and plan newly observed functional conditions only for targets with `discover_conditions`; it is off by default and explicit exclusions still win. Neither flag adds targets, operations, privileges, environments, or permission to execute. New targets and operations require explicit authorization. Do not repeat an unchanged recommendation without new information.
7. Finish with a consistent checkpoint, findings, deferred and blocked work, unresolved hypotheses, observed but insufficiently explored features, discovery limits, termination reason, budget information, and scoped coverage limits. Acknowledge known unresolved work explicitly. Early completion is allowed; unknown functionality does not make completion impossible. Never claim complete application coverage from registered opportunities.

Catalog patterns are possibilities rather than application facts. Confirm relevant prerequisites for the same target before a specific investigation; preserve the difference between observation, documented requirement, inference, absence, and unknown. Use bounded discovery for relevant unknown functionality and keep discovery within explicit authorization.

Normal create, edit, test-form submission, and simulated workflow transitions are allowed when explicitly authorized in a disposable test environment. Do not expand that authorization to deletion, real external effects, or controlled interruption. Natural-language condition labels cannot reliably distinguish ordinary functional variations from privilege or environment changes; obtain explicit authorization for those changes.

Load [workflow and observation examples](references/agent-workflow.md) for request patterns, batching, adaptive choices, budgets, and coverage. Use `context-analysis`, `bug-discovery`, `edge-case-analysis`, `bug-investigation`, or `bug-reporting` only when its task is needed.

For start, send a concise objective, explicit authorized scope using human-readable target labels, and a request ID; do not require internal target IDs or a complete product map. The start and resume responses return `targets` with each canonical `id`, components, operations and discovery policies: reference an observation target by that `id` or its exact label, never by a component name. `observations` may be a bare array of observations. For resume, send only the resume mode, returned session ID, and optional saved authorization digest. Treat candidate lifecycle and `outcome_eligible` fields as authoritative for whether an outcome can be recorded. Keep artifact paths local and use the documented session-scoped opaque evidence handle. Copy saved oracle provenance literally for confirmed findings. See [the MCP contract and recovery guide](references/session-mcp.md).

Use strategic runtime checkpoints after meaningful create, update, search, submit, transition, and simulated completion operations when supported. Count inspection calls in the browser budget; do not inspect logs after every interaction. Follow the detailed [workflow guidance](references/agent-workflow.md).

Use an application-specific MCP for inventory, documented behavior, authorized interactions and evidence when available. Record the operator's authorization separately. Batch meaningful observations, ask BugAtlas for a compact shortlist at a decision point, and batch outcomes. Use completed_discovery only for independently executed work with saved evidence.
