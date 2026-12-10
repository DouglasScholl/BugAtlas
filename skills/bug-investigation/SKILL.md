---
name: bug-investigation
description: Reproduce a suspicious application result, validate its oracle, and classify it with traceable evidence. Use when a specific unexpected behavior is already observed.
---

# Bug investigation

Determine what the evidence supports. For planning new areas, use exploratory testing or bug discovery; do not turn unfamiliar behavior into a defect by itself.

1. Preserve the original observation, source, target, starting state, completion point, executed variation, and available evidence. Reconfirm scope and remaining browser and effort budgets.
2. Identify an applicable oracle and its source. Separate explicit requirements from observed comparisons and exploratory expectations. If the oracle is missing, report the uncertainty.
3. Reproduce through an authorized functional workflow with controlled data. Keep relevant conditions constant, test the exact suspected variation, check plausible explanations, and retain evidence that exists.
4. Batch the actual outcome, exact executed variations, new observations, evidence handles, and effort through `record_outcomes` when using the high-level workflow. Recover from a rejected call using its field guidance; after a revision conflict, refresh current state and submit with a new request ID.
5. Classify as confirmed defect only when a reproducible result contradicts an applicable oracle with sufficient evidence. Otherwise use suspected, passed, blocked, inconclusive, or requirement ambiguity as supported.

Load [oracle and reproduction guidance](references/oracle-and-reproduction.md) for evidence standards and rejected-call recovery. Do not invent evidence, interactions, requirements, or root cause.

When supported, correlate a suspicious signal with the authorized action, visible result, response/application outcome, and meaningful completion point. Reproduce safely and check the applicable oracle; see [oracle and reproduction guidance](references/oracle-and-reproduction.md).

Retrieve full detail for the selected candidate. Use the application MCP for authorized actions and evidence. Check catalog prerequisites and compare the observed result with a documented or otherwise justified oracle; catalog guidance remains a hypothesis.
