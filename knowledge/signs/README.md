# Signs

What a tester's saved facts can tell: that something surprising happened, or that a
thing was checked and is right. `routine-3` reads them to decide **when to stay
silent**. They never choose what to suggest.

| File | Content |
| --- | --- |
| `terms.yaml` | Word groups shared by the phrases, and the phrase grammar. |
| `signs_*.yaml` | One concept each, with the ways people say it in Portuguese and English. |

- `tension: true` marks a surprise or an open question. `calm: true` marks a fact
  that ends well. The others only help to read these two.
- Denied clauses and help text are told apart. The saved text is never changed.
- Overlapping networks are computed from the values, not from words. Domain rules can
  name signs they need (`signs`, `unless_signs`).
- Give a new phrase a near-identical fact that must stay silent, and add both to
  `tests/unit/test_fact_signs.py`.
- The search index does not contain these files. Editing them needs a server restart.

All entries are `needs_human_review`: a language model wrote them, and nobody has
reviewed them yet. Suggestions built from such phrases were tried and removed,
because they did not hold on unseen wording: see `docs/TASK_083_REVIEW.md`.
