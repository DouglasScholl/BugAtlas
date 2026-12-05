---
name: context-analysis
description: Map application components, operations, states, rules and dependencies before designing exploratory tests. Use when the target workflow is unfamiliar or observations need to become a compact BugAtlas query.
---

# Context analysis

Use before selecting scenarios when scope or product behavior needs clarification. For an already understood workflow with one specific symptom, use the existing context and investigate the symptom directly.

1. Confirm the authorized target, roles, permitted operations and data. Inspect only explicitly authorized functional surfaces. Clarify a material uncertainty before interacting. Use inputs supplied by the user when tools are unavailable.
2. Collect the smallest useful view of the workflow. With Playwright MCP, favor current structured accessibility snapshots over broad page dumps. Map components, operations, observable states and transitions, dependent fields, feature relationships, external side effects and persistence boundaries. Keep observations compact and protect sensitive data.
3. Keep observed behavior, stated requirements, reasonable inferences, proposed test conditions, unknowns and explicit exclusions separate. A test condition is a hypothesis, not evidence that the feature exists. A generic storefront description does not imply billing, refunds, subscriptions or administrative workflows.
4. Record documented rules and their sources. Map relationships only when observed or reasonably inferred: shared records across views, dependent fields, derived values, configuration, state transitions, parent-child records, lifecycle stages or shared rules. Preserve uncertainty where the oracle is unavailable.
5. Produce the [context summary and query](references/context-model.md). Include supported facets plus concise free text for useful unfamiliar terms. An unsupported facet is a diagnostic, not proof that the feature is absent; use a confident suggestion or retain the term for lexical retrieval. Refine context after each material observation instead of front-loading discovery.

Use [Playwright inspection](references/playwright-inspection.md) when inspecting with the browser. Without it, label the summary's sources and distinguish a documentation-based map from direct observation.

When resuming a persistent session, read the current checkpoint before relying on earlier observations. Append newly observed surfaces and questions as a context revision. Keep the charter's authorization fixed and record out-of-scope observations without acting on them.
