# Application context

Keep a compact map with the following information.

- Objective, authorized surface and excluded operations.
- Components and permitted actions grouped by feature.
- Starting state, relevant transitions and dependent inputs or representations.
- Rules and sources, boundary conditions and observable completion points.
- Where values are stored or can be read back through supported workflows.
- Synthetic data constraints, inferred relationships and important unknowns.

Maintain provenance at the claim level in this map. The retrieval query accepts a compact `origins` mapping with `observed`, `specified`, `inferred` or `unknown` values. When a facet mixes sources, summarize provenance in the map and omit a misleading aggregate origin. Unknowns belong in the summary. Use free text for a useful term that has no confirmed vocabulary mapping.

Illustrative `search_bug_patterns` arguments for a helpdesk edit screen, after seeing a form and Save action and learning the domain from the charter. The description contains synthesized observations and no customer record values.

```json
{
  "query": {
    "domains": ["helpdesk"],
    "components": ["form", "dropdown"],
    "operations": ["update"],
    "text": "Ticket category selection changes the visible subcategory options.",
    "origins": {"domains": "specified", "components": "observed"},
    "detail": "compact"
  },
  "limit": 3
}
```

If the suspected dependency remains unobserved, label it as an inference and use a hypothesis when testing it. Keep authorization rules outside retrieval too. Vocabulary and exclusions guide search, while the charter governs execution.
