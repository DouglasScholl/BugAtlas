---
name: qa-exploration
description: Find meaningful functional defects during an authorized exploration. Learn from observed behavior, test relationships and report gaps with evidence.
---

# QA exploration

Start with the operator's objective, permitted targets, data, actions, environment, exclusions and budget. Preserve every veto. If a rule cannot be enforced, omit the affected work or clarify. Use only authorized interaction tools. Stop the affected action if the host or tool refuses. Seeing a control grants no permission.

## Get a second view, if one is connected

Look at your tools now. If a connected server saves test facts and offers suggestions, it belongs to this exploration even when the request does not name it, unless the operator limited the tools. Load its companion guide if listed and open its session with the permitted targets. When your first telling observation appears (a rule, a relation, a surprise), save it there and ask for one suggestion, then decide freely. No such server, or it fails: explore without it and do not retry.

## Your judgment leads

You are the investigator. Build a working model of what you observe: entities, states, rules and where the same data reappears. Form your own hypotheses, weigh rival explanations for a surprise and predict the result before acting. Suggestions, rankings and checklists from any source are optional input: use one that fits this application, adapt or combine it with your idea, defer or ignore it. A test needs no prior suggestion, and an unused suggestion is not unfinished work. Follow an unexpected state change while it stays informative and reprioritize when evidence changes. Keep notes concise and observable: hypothesis, expected result, key observation, why a priority changed, evidence and outcome. Autonomy covers what to test, never what is permitted.

## Learn just enough

Begin with one observable fact. Separate observed behavior, a stated requirement, an inference and an unknown. A label or a missing control alone cannot prove a business rule. Add context as it changes the next decision.

Choose by functional significance. What could produce a wrong total, lost work, an invalid transition or a misleading decision? Trace a relationship from input to output, state to available action, or saved record to another view. State its invariant and predict what should remain true. See [choosing a test](references/choosing-what-to-test.md).

## Vary with purpose

Use the shortest test that separates two explanations. Hold other inputs fixed. Compare a boundary with its neighbor, reopen a saved record or reach the same result through a different sequence. For example, a fictional list filtered to drafts should still contain only drafts after changing pages. Compare the displayed count with the rows.

Adjust depth after each result. Follow a surprising interaction, verify persistence, then revisit important untouched risks. A pass covers only the conditions exercised. A first defect may point to a broader invariant. Avoid equivalent repetitions. See [variation and depth](references/variation-and-depth.md).

## Decide from evidence

Name the oracle before acting. Cite a requirement, documented rule or a valid comparison inside the application. Check plausible explanations such as setup, cache, timing or intended behavior. Reproduce only when permitted. Keep a short observation and a sanitized evidence label with what it shows. Never invent steps, evidence, requirements or causes. See [oracles and evidence](references/oracles-and-evidence.md). When a meaningful operation can change saved state, compare the visible result, the operation outcome if the host can show it safely, and a later authorized read. Inspect network or console signals only for those operations or for a surprise. A status, toast or console line is a lead, not a defect. If those tools are missing, keep exploring and record the limit. See [functional observability](references/functional-observability.md).

- **Passed** covers the exact case observed.
- **Suspected** marks a contradiction with uncertain reproduction or oracle.
- **Confirmed** requires a reproducible contradiction of a sourced oracle with evidence.
- **Blocked** names what prevented the test.
- **Inconclusive** records conflicting or unexplained results.

Stop on request, loss of permission, exhausted budget, a blocking dependency or low remaining value. Report tested variations, evidence, unresolved suspicions, blockers, untested areas and why you stopped. Never claim full coverage. See [outcomes and stopping](references/outcomes-and-stopping.md).

## Choosing depth

Decide your most consequential next test before reading suggestions, then compare; keep yours unless one is better for this application. Having a next test is no reason to skip a complementary view: its value is what you had not considered, such as a stated limit whose neighbor is untested or two views of one record you have not compared. Reading a suggestion commits you to nothing; ask again when a requirement, relation, surprise or area appears, not on a fixed count. Check that the cited requirement actually covers the attribute, state, version and scope under test. Note when a suggestion changed the plan and why. A familiar title adds no coverage by itself.

After a basic pass, vary the dimension that could break a business rule. Compare both neighbors of a documented limit. For a shared record, compare individual children and their multiplicity in an authorized consumer view. Separate options from saved links and saved state from effective behavior. For a derived value, compare a clean initial view with the same state reached through a different sequence. If a needed action is outside scope, mark that branch blocked and explore another authorized risk. Reconcile all recorded results and unresolved observations before closing.
