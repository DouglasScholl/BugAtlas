# Symptoms

The catalog describes how software fails. A tester describes what the screen
showed, often in Portuguese. These files connect the two so that `routine-3` can
offer one comparison that fits the saved facts, or nothing.

| File | Content |
| --- | --- |
| `terms.yaml` | Word groups shared by the phrases, and the phrase grammar. |
| `signs_*.yaml` | Signs: one concept each, with the ways people say it in both languages. |
| `recipes.yaml` | For each pattern, the combinations of signs that make it worth a comparison, what withdraws it (`unless`) and the comparison itself. |
| `examples.yaml` | One set of tester notes per pattern. New facts are compared with the *signs* in them, never with their words. |

How a suggestion is reached:

1. Facts about the same thing are read together. A sign counts once, in whatever
   language. Denied clauses, help text and doubt are told apart; the saved text is
   never changed.
2. Some signs are computed from values, not words: networks that overlap, shares
   that do not add up, the same identifier in two spellings.
3. A pattern scores by the share of its best combination that is there and by how
   alike the facts are to its example, weighting rare signs more. A surprise needs
   less to be worth a comparison than a plain description. A fact that says "I
   checked, it is right" needs the most.
4. Below the threshold nothing is offered. That is a normal answer.

When editing:

- `compare` must be a comparison (`Compare …`). It must not ask for a change.
- Give a new phrase a near-identical fact that must stay silent, and add both to
  `tests/unit/test_symptoms.py`.
- Avoid phrases that say where the tester is ("list", "address"). They are true
  on every screen.
- `python scripts/validate-package-resources.py` checks the packaged copy.
- The search index does not contain these files. Editing them needs a server
  restart, not an index rebuild.

All entries are `needs_human_review`: a language model wrote them from the
catalog and from fictional notes. Nobody has reviewed them yet.
