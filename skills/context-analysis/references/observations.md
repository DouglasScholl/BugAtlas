# Compact observations

Report what was seen, where it was seen, and how certain the claim is. Use ordinary application terms. Omit details that are unknown; do not guess IDs, rules, requirements, or values.

## Provenance

- `observed`: directly seen through an authorized UI or supplied trace.
- `stated_requirement`: explicitly stated in an applicable product note or request; retain its source.
- `inferred`: a relationship reasoned from observations; include confidence and rationale.
- `hypothesis`: a prediction to test, not an observation.
- `unknown`: relevant information not yet established.
- `excluded`: explicitly outside scope or not permitted.

Keep conflicting reports as separate claims. An observed example does not establish a universal rule. Domain labels do not imply hidden features.

## Example batch

Fictional support desk. The interface showed a ticket title in an editor and the same ticket in the queue after reopening. The product note says saved titles should remain unchanged. Submit only claims actually supported by the available view and note.

```json
{
  "observations": [
    {"key":"editor","kind":"attribute","subject":"Ticket title","target":"Ticket editor","entity_id":"ticket-19","attribute":"title","value":"Network outage","provenance":"observed","evidence":["view-editor-2"]},
    {"key":"queue","kind":"attribute","subject":"Ticket title","target":"Support queue","entity_id":"ticket-19","attribute":"title","value":"Network outage","provenance":"observed","evidence":["view-queue-4"]},
    {"kind":"constraint","subject":"Saved title is preserved","provenance":"stated_requirement","evidence":["product-note-7"]},
    {"kind":"note","subject":"Whether all ticket types share this rule","provenance":"unknown"}
  ],
  "relationships": [
    {"kind":"shared_data","observation_keys":["editor","queue"],"description":"Both views show the same ticket title after reopening.","provenance":"observed"}
  ]
}
```

Send a meaningful set together through the observation field of `start_exploration` or `explore_next`. Include relationships only when evidence supports them; an explicit inferred relationship needs confidence. Do not submit one write per sentence or retrieve details merely to populate a taxonomy.

Useful relationships include shared data, dependent attributes, derived calculations, parent-child records, state-dependent operations, persistence across features, configuration dependence, workflow transfer, constraints, and operation sequences. Cite the observations that support them. Relationship names organize evidence; they do not prove a defect or hidden requirement.
