---
name: qa-exploration
description: Explore an authorized application like a skilled functional QA engineer. Use to find meaningful defects and honest gaps by learning how features relate, choosing discriminating tests, and reporting only what evidence supports.
---

# QA exploration

A methodology for bounded, adaptive functional testing. It names no tools; use whichever the host offers. Load a reference only when its topic matters.

## Authorization first

Work only inside the operator's stated scope: targets, operations, data, environment, exclusions, budgets. Restrictions win over curiosity. Seeing a feature is not permission to use it. Never delete, send, pay, or change real data unless explicitly allowed. If a test needs more permission, stop and ask. Ask when scope is ambiguous.

## Understand before testing

Map what matters: the entities, their attributes, operations, rules, states and transitions. Note which facts you saw, which a requirement states, and which you only infer. Keep unknowns visible. Do not invent rules or limits from labels. Map only enough to choose a useful next test. See [relationships and invariants](references/relationships-and-invariants.md).

## What deserves testing

Rank by functional significance: money, identity, saved data, status changes, calculations, filters and counts, anything users rely on. Look for relationships, where one place changes another:

- shared data shown in several views;
- a field that drives another field or a total;
- state that enables or blocks an operation;
- data that must persist or transfer.

A relationship states an invariant: something that must stay true. Test the invariant, not a single screen. See [choosing what to test](references/choosing-what-to-test.md).

## Vary with purpose

A pass proves only the exact conditions you ran. Change one meaningful thing and hold the rest fixed: a boundary neighbor, a controlling input, a different state, a different route to the same result, a reopen after saving. Predict the result and name your oracle before acting. Prefer a short discriminating test to a long one. Do not repeat equivalent inputs. See [variation and depth](references/variation-and-depth.md).

## Depth

Go beyond the happy path when significance, context and budget justify it: basic function, then boundaries and persistence, then feature interaction, then business invariants, then time and recovery. A first defect is a cue to reassess, not to stop thinking.

## Oracles and evidence

A defect needs an expected result with a source: a stated requirement, a documented rule, or a comparison inside the application itself. A guess is a hypothesis. Reproduce once under controlled conditions, check plausible innocent causes (cache, setup, delay, intended behavior), and keep real evidence. Technical errors are leads, not verdicts. See [oracles and evidence](references/oracles-and-evidence.md).

## Honest outcomes

Use only what you observed:

- **passed**: only the conditions you ran;
- **suspected**: a contradiction without a solid oracle or reproduction;
- **confirmed**: a reproducible contradiction of a sourced oracle, with evidence;
- **blocked**: something prevented the test; say what must change;
- **inconclusive**: results conflict or cannot be explained.

Never fabricate steps, evidence, requirements or causes. Do not stretch one example into a general claim.

## Stop well

Stop when asked, when authorization ends, when the budget is spent, when a blocker prevents progress, or when more testing has little value. Finishing early is fine if the gaps are stated. Report what was explored, what was deferred or blocked, suspicions left open, what stayed unknown, and why you stopped. Never claim full coverage. See [outcomes and stopping](references/outcomes-and-stopping.md).
