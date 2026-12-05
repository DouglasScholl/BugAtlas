# Application context

Keep a compact map with the following information. Label each relevant claim as:

- **Observed** — directly seen through an authorized surface.
- **Specified** — stated in a user or product requirement, with its source.
- **Inferred** — a supported relationship that still needs verification.
- **Proposed** — a testing condition, not evidence that the feature exists.
- **Unknown** — not established by the current context.
- **Excluded** — explicitly outside authorization or the requested test scope.

- Objective, authorized surface and exclusions, including workflows not represented by canonical operations.
- Components and permitted actions grouped by feature.
- Starting state, relevant transitions and dependent inputs or representations.
- Rules and sources, boundary conditions and observable completion points.
- Where values are stored or can be read back through supported workflows.
- Synthetic data constraints, inferred relationships and important unknowns.

Maintain provenance at the claim level in this map. The retrieval query accepts a compact `origins` mapping with `observed`, `specified`, `inferred` or `unknown` values. When a facet mixes sources, summarize provenance in the map and omit a misleading aggregate origin. A generic domain name does not imply billing, refunds, subscriptions, administration or another unseen workflow. Unknowns belong in the summary. Use free text for a useful term that has no confirmed vocabulary mapping; a taxonomy warning is not evidence that the feature is absent. Keep authorization exclusions in the charter and query when the structured operation or component is recognized.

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
