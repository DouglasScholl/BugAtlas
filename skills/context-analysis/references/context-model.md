# Compact application context

Keep a short map of the facts needed to choose a safe and useful next experiment:

- Objective, authorized targets/operations, exclusions, data limits and budgets.
- Relevant entities, components, attributes, operations, states and observed transitions.
- Requirements and their sources, constraints, boundaries and completion points.
- Supported functional relationships, dependencies, derived values and persistence reads.
- Important unknowns and unanswered questions.

At claim level, distinguish `observed`, `stated_requirement`, `inferred`, `hypothesis`, `unknown`, and `excluded`. Keep contradictions separate. Give confidence and rationale for inferences. A domain label does not imply unseen workflows such as billing or refunds. Unknown terminology may remain free text; a taxonomy warning is not proof of absence.

## Example batch

Fictional helpdesk edit form. Submit only observations actually supported by the authorized view and source note. In persistent exploration, send a meaningful batch with `start_exploration` or `explore_next` rather than making one administrative write per observation.

```json
{
  "observations": [
    {"key":"category","kind":"attribute","subject":"Ticket category","target":"Ticket editor","attribute":"category","value":"Network","provenance":"observed","evidence":["screen-2"]},
    {"key":"subcategory","kind":"attribute","subject":"Ticket subcategory options","target":"Ticket editor","attribute":"subcategory","value":"Options changed after category selection","provenance":"observed","evidence":["screen-3"]},
    {"kind":"constraint","subject":"Only valid category and subcategory pairs may be saved","provenance":"stated_requirement","evidence":["product-note-1"]},
    {"kind":"note","subject":"Whether the pair remains valid after reopening","provenance":"unknown"}
  ],
  "relationships": [
    {"kind":"dependent_attribute","observation_keys":["category","subcategory"],"description":"The visible subcategory options changed after category selection.","provenance":"observed"}
  ]
}
```

Standalone catalog retrieval is optional only when a specific knowledge lookup can change a focused decision. Prefer the high-level exploration plan for session work. Do not call taxonomy tools to force every observation into fixed labels, and do not repeat searches when context is unchanged.
