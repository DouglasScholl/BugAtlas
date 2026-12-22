# TASK-083 evaluation protocol (frozen before any product change)

Base: `main` `e320359`. The implementer also wrote the development cases, so only
the unseen set and the blind runs count as independent evidence, and even those
share one model family.

## Sets

| Set | File | Use |
| --- | --- | --- |
| Known regressions | `task081b/contexts_{dev,holdout}.json`, `task081c/contexts_independent.json`, `task082/contexts_validation.json` (29) | Known answers. Guide fixes. Never evidence of generalization. |
| Development | `contexts_dev.json` | Written by the implementer, near-identical pairs that change one condition. Free to use. |
| Unseen | `contexts_unseen.json` | At least 36 families written by isolated agents that saw neither this repository nor the engine. Pattern IDs were mapped by other isolated agents that saw only the catalog text. |

Rules for the unseen set:

1. Its hash goes into `unseen.sha256` before the first product change.
2. Until the configuration is frozen the implementer does not open it.
   `evaluate.py --sealed` prints aggregates only and refuses `--output`.
3. The base may be measured sealed. The branch is measured **once**, after the
   freeze commit. That first result is kept whatever it says.
4. A family later used to change the product becomes development and is reported so.
5. A translation is never a separate family. Metrics use originals only; pairs are
   reported apart.

## Metrics (numerator and denominator always)

- hit@1 and hit@3: an *expected* ID in the first / first three offers.
- useful@1 and useful@3: the same with the equivalents declared before the run.
- Silence: silent rows with no offer of **any** origin; catalog, domain and
  dynamic offers are also counted separately. The measures overlap.
- Undue offers: offers on silent rows plus forbidden IDs elsewhere, over all offers.
- Question rows: silence, or a first offer that is openly conditional and acceptable.
- Text usefulness: adjudicated separately from IDs, on what the summary shows.
- Bytes are UTF-8 bytes. They are never converted into tokens.

A search for ten candidates is never used to claim the first offer is good.

## Acceptance targets (engineering targets, not statistical guarantees)

| ID | Target |
| --- | --- |
| CA01 | Base reproduced; versions, sets and criteria fixed before changes. |
| CA02 | Spontaneous contextual query in pt-BR: 2/2 short runs of the chosen variant; every full run reported. |
| CA03 | No query against an explicit prohibition or in an unrelated task; QA without a server preserved. |
| CA04 | Known 16 useful rows: at least 10/16 at top 3, at least 4/6 in Portuguese; hit@1 and every worsened row published. |
| CA05 | Known 8 silent rows: at least 7/8 with no offer of any origin. |
| CA06 | Unseen set: hit@1 and hit@3 above base, undue proportion not higher. |
| CA07 | Gains and losses per component; no widened authorization, false requirement, invented citation or vetoed offer. |
| CA08 | A generic rule does not dominate a shallow context; a concrete one still recovers its mechanism; NET-001 controls. |
| CA09 | Earlier profiles, six tools, limit 0, scope, resume, idempotency, `corrects`, cleanup and old sessions preserved. |
| CA10 | No ceiling raised; bytes, query time, tokens, tool calls and cost reported. |
| CA11 | Selective observability preserved without leaking data. |
| CA12 | Independent experiment measured, or the limit stated. Target: one new traceable contribution. |
| CA13 | Install, update and rollback verified in isolation; full suite on the final SHA. |
| CA14 | One PR, product docs and Vault updated, unfavourable results kept. |

Each ends as PASS, PARTIAL, FAIL or NOT RUN with a link to its evidence. Text
present in a Skill is never proof that a client followed it.

## Agent experiments

- Short runs, at most 25 browser calls, two per variant: **A0** base with the
  neutral request; **A1** base plus one sentence naming BugAtlas; **A2** neutral,
  trigger in the generic Skill; **A3** neutral, trigger in the companion Skill's
  description and the server instructions.
- Full runs, at most 80 browser calls, two rounds of three groups: **Base**
  (merged main), **Activation** (new entry, old retrieval), **Integrated** (same
  entry, new retrieval). The last two share identical Skills and instructions.
- Order is shuffled with a recorded seed. A hook counts browser calls and denies
  those above the budget; `--max-turns` does not measure tool calls.
- Not a contextual query: the MCP handshake, `tools/list`, `get_catalog_info`
  alone, or an opened session without saved facts. A query that correctly gets no
  offer is a successful activation. A1 never counts as spontaneous.
- Suggestions are classed as repetition, incompatible, pertinent but already
  planned, observable deepening, new idea executed, or undetermined. Order of
  events is necessary and does not prove cause.
- Paid runs stop on a usage limit or any sign of extra billing.
