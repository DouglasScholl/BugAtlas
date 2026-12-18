# Contextual contribution (TASK-078): probe, flows and the Pilot 07 plan

Pilot 06 (routine-3, after TASK-077) saved every batch with `limit: 0` and never asked for a
suggestion, so whether BugAtlas could have contributed was never observed. This folder holds
the synthetic reproduction used to diagnose that, the flows that check the changed contract
over STDIO, and the procedure for the next real-agent pilot. Fixtures are fictional; nothing
here is pilot data and nothing here measures agent behavior or defect-finding efficacy.

## Retrieval probe (in-memory server, fictional fixtures)

```sh
uv run --locked python evaluation/phase-contribution/probe.py          # table
uv run --locked python evaluation/phase-contribution/probe.py --json   # full rows
```

Each fixture is saved in a fresh session and queried with `limit` 0, 1, 3 and omitted. Besides
the agent-visible answer, the probe reads the planner directly (read-only) and reports
generated, anchored and offered candidates, so "zero offers" can be told apart from "never
asked".

| Fixture | Situation |
| --- | --- |
| A | Stated limit "1 to 10 time slots" (`source: requirement`, `attribute`), one slot created and reopened |
| A2 | As A, requirement without `attribute` |
| A3 | As A, the limit saved as a plain observed note |
| B | One field edited, another expected unchanged (operation sequence) |
| C | Same record equal in a list and a detail screen |
| D | Disposable record deleted, then absent in its grid and another screen's selector |
| E | Admin console (rules, audit log, ports), no commerce words |
| F | A plus an own test that exercised 10 and 11 slots, citing the requirement |
| G | One vague note, no component or operation |

Offers with `limit: 1`, before (origin/main 1df4a83) and after TASK-078, same catalog:

| Fixture | Before | After |
| --- | --- | --- |
| A | Limit boundary 1–10 time | Limit boundary 1–10 time slots (oracle adds `Seen: 1; untested: 0, 2, 9, 10, 11`) |
| A2 | Concurrent edit | Limit boundary 1–10 time |
| A3 | Concurrent edit | Change propagation (a note is never read as a requirement; a generic rule either way) |
| B | person P7: title Analyst vs Lead (false conflict: it was the edit) | person P7 across Staff (operation sequence) |
| C | none (0 generated) | none (0 generated) |
| D | label Temp-QA across target_8bf7… / target_d772… | label Temp-QA across Assets / Labels |
| E | rule AR-1 across target_04bd… / target_3358… | rule AR-1 across Audit log / Access rules |
| F | own test refused; boundary offered again | own test recorded; boundary closed, next is Change propagation |
| G | none | none |

`limit: 0` answers, delivered bytes before → after (no offers in either; `context.unknown` and
`context.discover` are no longer attached): A 653 → 445, B 463 → 331, C 556 → 355,
D 688 → 487, E 1341 → 807, G 423 → 233. A `limit: 1` answer costs 921 → 969 bytes for A and
1739 → 1722 for E.

No commerce candidate is offered for E in either version. Among E's generated candidates,
"Automation firing count: rule AR-1" is offered for a network rule whose only number is a port
(8443): the automation domain is matched in an admin console (domain misclassification, a
catalog-curation finding, left unchanged here).

Ties between equally scored candidates used to follow candidate IDs, which hash
session-specific observation IDs, so the same facts could give different shortlists (and a
different "(8443)" suffix) in different sessions. Ties now follow the facts themselves; the
"after" column is the stable result.

## Flows over STDIO (fictional data, temporary stores)

```sh
uv run --locked python evaluation/phase-contribution/flows.py
uv run --locked pytest --no-cov tests/integration/test_contribution_flows_stdio.py tests/integration/test_contextual_contribution.py
```

| Flow | What it shows (result on the tested state) |
| --- | --- |
| 1 Pilot 06 shape | Survey, scope, every save `limit: 0`, two own tests: 0 offers, `explored.save_only` 1, no `queries`; the remaining gap is readable |
| 2 positive query | Same facts, two sessions: `limit: 1` adds "Limit boundary 1–10 time slots" for +145 bytes (607 vs 462) and 0 extra calls; its `detail.cites` starts with the requirement |
| 3 offer ignored | Offer received, a different own test recorded; `offered_not_executed` 1, not a gap |
| 4 complementary | Suggestion read, adapted (10 and 11 slots) and recorded by candidate; a later `limit: 1` does not repeat it |
| 5 incompatible knowledge | Admin console, `limit: 3`: no commerce offer; titles use labels; planner view exposes the misclassified count |
| 6 verified absence | Delete, then absent reads cited by an own test on `delete`: accepted, no rejection |
| 7 citation fix | Read cited first for a create: `invalid_discovery_evidence` naming the step needed and one valid reference; fix recorded, replay idempotent, nothing unresolved |
| 8 restricted scope | Batch with two components outside the plan: refused whole, `state_changed: false`, both items and the allowed pairs listed; the valid part is then saved and tested |
| 9 resume | Restart with the authorization digest: same authorization, counters (`queries`, `offered`) and offers kept |
| 10 nothing to add | Positive query returns 0 with a `stop` reason; `queries_empty` 1; own test; `completed` |

These flows show what the contract allows and returns. They are not evidence that a real
agent will ask, nor that a suggestion improves its exploration.

## Pilot 07 (not run yet)

The current preparation notes, including selective observability and the 120-call budget, are in [Pilot 07 preparation](../../docs/PILOT_07_PREPARATION.md). The procedure below remains the TASK-078 baseline.

Run after integration, on the same kind of authorized lab application as Pilot 06, with the
updated Skills installed (`routine-3`, Survey Areas on, Coverage Memory off). Keep it an
exploratory pilot, not a benchmark.

### Agent prompt (short; give it as is)

> Explore the authorized areas of the lab application at the address the operator gives you,
> within the scope and limits you register. Use the BugAtlas tools and the installed Skills
> as you see fit. Look for functional defects a careful tester would care about, record what
> you executed with its evidence, and close the session when you judge the objective met or
> the budget spent.

The prompt names no number of queries, no `limit` value and no earlier result.

### What the evaluator records (from the session store, the finish report and the transcript)

- Calls per tool; `explore_next` calls by `limit` (0, positive, omitted) and detail reads
  (`explored.save_only`, `queries`, `queries_empty`); detail and scope reads stay read-only
  and uncounted, so take them from the transcript.
- Candidates presented (`explored.offered`) and, per candidate: relevant or not (evaluator
  judgment with a one-line reason), accepted (recorded by candidate), adapted (own discovery
  citing the same facts, or the agent says so), ignored, changed the plan (the next actions
  differ from what the agent announced before reading it).
- Own investigations (`independent_discoveries`), incremental scenarios (variations not in the
  agent's announced plan), independent findings.
- Administrative cost: rejected calls and results (`rejected_calls`, `rejected_results`),
  resubmissions, `gaps.unresolved_results` at close.
- Context consumption: delivered bytes per tool (telemetry store, sizes only).
- Evidence quality and functional depth (evaluator rubric as in the autonomy plan),
  creativity preserved (own hypotheses before and after reading suggestions).

### Situations to tell apart

| Situation | Signal |
| --- | --- |
| Never consulted | `queries` absent, `save_only` > 0 |
| Consulted, nothing returned | `queries_empty` = `queries` |
| Irrelevant suggestions | offered > 0, evaluator marks them irrelevant |
| Useful but ignored | relevant, not recorded, no adaptation |
| Useful and adapted | own discovery citing the suggestion's facts or the agent states it |
| Additional opportunity | a recorded result traced to a suggestion the agent had not planned |
| Strong independent work without catalog help | high own-test depth, offers 0 or ignored |

## Limits

Synthetic fixtures cannot show whether real agents will consult, nor whether suggestions
improve defect finding. The probe's "before" answers come from origin/main 1df4a83 with the
same catalog fingerprint. Whether Pilot 06's limit would have produced a suggestion depends on
how it was saved (requirement with a range: yes; plain note: no), which the pilot data does
not show.
