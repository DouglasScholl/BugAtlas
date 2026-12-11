---
name: edge-case-analysis
description: Plan bounded, meaningful variations across input conditions, state, persistence, dependencies, and equivalent workflows. Use after a basic path establishes context or when a functional relationship needs testing.
---

# Edge-case analysis

Choose variations that distinguish plausible behavior. A passing representative establishes only that executed condition.

1. Identify observed dimensions, equivalence classes, documented boundaries, conditional behavior, state transitions, derived values, dependencies, and supported alternate operations. Do not infer limits from labels or prose.
2. Prefer one or two useful contrasts: boundary neighbors where units are known, changed controlling input, same entity across views, before/after persistence, or equivalent operation sequences on comparable state.
3. State what changes, what remains controlled, the comparison and its oracle, evidence to capture, and stopping point. Keep combinations bounded and within both budgets.
4. Use BugAtlas variation proposals as suggestions. Confirm prerequisites and authorization; mark unknown units, rules, and expected direction as unresolved rather than assumed.
5. Compare with recorded outcomes before repeating. A passed value does not cover unexecuted variations; a blocked check is retryable only after its prerequisite changes.

Load [variation methods](references/systematic-variation.md) for compact fictional examples and decision rules. For suspicious results, use `bug-investigation` to validate the oracle and reproduce.

Vary technical checks only when an observed action, supported capability, or plausible functional difference justifies it. Do not trigger repeated side effects to generate signals; see [variation methods](references/systematic-variation.md).

Use observations and constraints from the application MCP to choose a small set of high-value variations. Reuse existing authorized fixtures, stop when a variation needs a new permission, and record the variations actually executed.
