---
name: bug-reporting
description: Communicate functional QA outcomes and findings accurately from observed evidence. Use to produce a concise report or finalize a persistent exploration.
---

# Bug reporting

Report what was actually observed and what remains unknown. Do not require a defect to make a session useful.

1. Preserve classification: confirmed defect, suspected defect, passed, blocked, inconclusive, not applicable, or requirement ambiguity. A confirmed defect needs a violated applicable oracle and reproducible evidence.
2. Record the target, relevant starting conditions, exact executed variations, expected and actual results, completion point, evidence handles, and limits. Distinguish executed from proposed conditions.
3. For a persistent exploration, batch outcomes with `record_outcomes`, then use `finish_exploration` with the current revision. Resolve or explicitly acknowledge unresolved work; preserve it in the final result.
4. Describe coverage only by its independent evidence dimensions. Registered opportunities are not full application coverage. Report unknown areas and do not optimize for an arbitrary percentage.
5. Use the [report template](assets/bug-report.md) or [schema](assets/bug-report.schema.json) when requested. Include only real BugAtlas IDs and evidence. Never fabricate browser actions, evidence handles, or findings.

Load [outcome and finalization guidance](references/outcomes-and-finalization.md) for compact batches, classification, and coverage language. External issue creation is outside this workflow.

Include only sanitized technical evidence that was actually captured; label unavailable or uninspected signals explicitly. See [outcome and finalization guidance](references/outcomes-and-finalization.md).

For inconclusive results, omit finding and describe the uncertainty in observations. Cite only evidence that shows the asserted result on the investigated surface. Include a completed_discovery only for independently executed work with saved interaction evidence and at least one executed variation.
