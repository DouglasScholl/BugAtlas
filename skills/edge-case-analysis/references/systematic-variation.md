# Systematic variation

Technical signal checks are strategic observations, not a per-interaction checklist. Reuse outputs and inspect only when an authorized functional action or plausible difference makes a checkpoint useful. Count each observation call in the same browser budget. Do not create duplicate side effects to generate a signal.

Select a small number of variations that test a supported distinction. Use actual observed dimensions and stated rules. Unknown limits, units, transitions, and hidden storage are discovery questions, not test values or requirements to invent.

## Variation choices

- **Equivalence classes:** choose representatives whose behavior could reasonably differ (for example, a current record and an explicitly identified legacy record).
- **Boundaries:** use documented or observed minimum/maximum markers and adjacent values only when unit and precision are known. Otherwise ask or mark unknown.
- **Conditional behavior:** alter one controlling field while holding the entity and other relevant state fixed; observe whether dependent choices and saved values remain valid under the sourced rule.
- **Derived calculations:** compare displayed or stored result with an independent calculation only when inputs, formula, rounding, and completion point are known.
- **State and sequence:** compare valid observed transitions or equivalent operation orders when the intended final state is stated. Idempotency and reversibility are normative only when required.
- **Persistence and transfer:** compare the same entity and attributes after the documented save point, reopen, or authorized destination workflow. A banner is not a durable read.
- **Alternative operations/views:** compare only when both paths represent the same intent on comparable state.

## Compact plan format

```text
Question: Does changing the category leave an invalid subcategory selected?
Change: Category A → category B on the same synthetic draft.
Hold constant: Other fields, record identity, and user role.
Compare: Current selection and reopened saved pair.
Oracle: Product note says only a valid category/subcategory pair may save.
Evidence: Real handles for before, validation response, and permitted reopen.
Stop: One controlled change and one read-back; no payment or external submit.
```

Plan bounded pairwise or combinations only when interactions are plausible and the budget supports them. A planner's pairwise label does not mean full combinatorial coverage. Record exact executed values and outcomes; proposed or unexecuted variations remain untested.
