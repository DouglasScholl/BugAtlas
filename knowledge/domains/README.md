# Business domains

The optional `applicability.domains` list describes contexts with a useful example or especially relevant business rule. Omit it for general guidance. A domain annotation by itself is insufficient to establish applicability. Use the record's criteria and the application's contract.

Register new terms in the [controlled vocabulary](../taxonomy/vocabulary.yaml) using the [taxonomy process](../taxonomy/README.md). Keep rules about a named product, customer, employer or proprietary system out of the source catalog.

## Adding or changing a domain (TASK-069)

Domains are composable: one application is usually several (Jira is `project_management`
+ `issue_tracking` + `workflow_automation` + `saas`). A domain may list `includes: [other_id]`
to share that domain's rules instead of copying them; the id must exist and not be itself.
Rules are shared, never duplicated across files, and no file may be empty.

Each rule needs the fields below. Missing intent or oracle makes the rule invalid.

| Field | Purpose |
| --- | --- |
| `kind`, `title`, `mechanism`, `oracle`, `unknown` | What may fail, how to tell, and what stays an open question when no requirement is known. |
| `procedure`, `variations` | Read-only-safe steps first. Steps that change data are dropped on a read-only surface. |
| `short` | A short handle used in candidate titles ("Permission parity"), never the observation text. |
| `fact` | The verified fact. Rules that verify the same fact share it so one check is recommended once (`count_vs_items`, `value_across_surfaces` form one class). |
| `entities` | Entity types the rule is about (role, order, sprint). |
| `requires` | Traits the surface must show: `ordering`, `summary_value`, `multiple_records`, `reference`, `state_values`, `quantity`, `identity`. A precedence rule needs `ordering`. |
| `unless` | Blockers that make the rule not applicable now: `empty_collection`, `unsettled_read`. |
| `operations`, `blocked_when` | Operations it needs, and the situations in which it stays blocked. |
| `safety` | Limits. Never instruct to bypass a security control. |

A rule that is not executable now is not offered as ready: it becomes conditional with the
missing condition stated (needs observation, out of scope, no entity, blocked, already satisfied).

Validate after every change:

```bash
cp knowledge/domains/*.yaml src/bugatlas/resources/knowledge/domains/
.venv/bin/python scripts/validate-package-resources.py
.venv/bin/pytest tests/unit/test_domain_intelligence.py tests/unit/test_product_recovery.py
```

Then add a fictional scenario for the new domain to `evaluation/exploratory-intelligence`
and keep a reserved case you did not use while writing the rule.

## Entities, relations and classification (TASK-071)

A domain is classified from what the session observed, so give it observable vocabulary.

1. **Domain** (`id`, `label`, `aliases`, `signals`, `purpose`, `includes`): the area. List
   only words that identify it. A word another domain also lists counts a third as much, so
   do not pad `signals` to raise a count; reuse knowledge with `includes` instead.
2. **Capability** (`capabilities[].signals` and rules): something the product does. Two
   distinct signals of one capability count as seen.
3. **Entity** (`entities: [{id, label, aliases}]`): a thing the product manages. Aliases are
   the other names and languages it appears under (`caixa postal` for mailbox).
4. **Relation** (`relations: [{pattern, a, b}]`): reuse one of the patterns in
   `universal.yaml` (`dangling_reference`, `state_across_views`, `collection_membership`,
   `quantity_reconciliation`, `consumption_vs_links`, `cascade_on_change`) between two
   entities of the domain or of an included one. Patterns that need a documented
   requirement (`needs_requirement`) are only hypotheses until the requirement is recorded.
   Add a new pattern to `universal.yaml` only if no existing one fits; write it once with
   `{a}` and `{b}` and give it a short handle.

Checks: `bugatlas knowledge validate`, `uv run --locked pytest tests/unit/test_domain_classification.py`,
then add a dev scenario and a reserved scenario to `evaluation/domain-classification`. Run
the reserved one once, after the entry is frozen. Never write a rule that turns a label into
permission: classification only selects knowledge, never authorizes an operation.

## Transversal mechanisms (TASK-072)

Mechanism knowledge lives as capabilities and rules in `universal.yaml`, which is always active,
so it applies to any domain without a per-product rule. To add one:

- reuse an existing rule when the mechanism is already covered; list the existing pattern ids in
  `refs` (at most four, validated) instead of copying their text;
- require `settled` when a difference may only be a delay (pending, processing, syncing,
  maintenance, waiting): the rule then stays conditional and asks for the documented
  completion time;
- keep the `fact` class unique per mechanism so memory does not repeat a concluded check.
