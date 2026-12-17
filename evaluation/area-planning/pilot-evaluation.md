# Pilot evaluation script (evaluator only — never give this to the agent)

The agent receives only the neutral pilot prompt. This script is for the evaluator who reads
the agent's report, the exported session and the tool log afterwards. Freeze the answers to
sections 1 and 2 before reading any result.

## 1. Before the pilot (frozen)

- Record the server arguments, profile, contract and capabilities (`area_survey`,
  `coverage_memory`) as `get_catalog_info` reports them.
- Record the authorized areas and operations exactly as the operator states them.
- Without looking at results, list which areas you consider covered, which simple, and which
  hold flows with derived values, transitions, multi-part composition or dependencies.

## 2. Classify every choice (from the tool log)

For each investigation, find the agent's logged intent before the survey or offer:

| Class | Rule |
| --- | --- |
| A — agent | intended before any suggestion |
| B — documentation | intended from documentation before any suggestion |
| C — Atlas | not intended; chosen after a survey option or offer |
| D — Atlas + documentation | as C, with documentation cited as oracle |

Then label it **reordering** (it was intended, a suggestion only moved it up), **deepening** (a
follow-up of the same flow or a discrepancy) or **additional** (neither). Only C/D additional
and C/D deepening count as Atlas contribution.

## 3. Counts (absolute numbers, with denominators)

- Areas offered by the survey; areas investigated; areas outside the saved plan (must be 0
  unless a separate session was opened with the operator's consent).
- Offers shown; offers with a recorded result (`offers_investigated`, blocked included);
  finished investigations (`executed`); declined offers (shown, never recorded); blocked;
  inconclusive; passed; suspected; confirmed; independent discoveries.
- Repeated checks of the same question on the same entity after a result (should be 0 unless
  a later reading changed).
- Tool calls, rejections by class, response bytes.
- Coverage memory: entries stored, entries recalled, and whether any preflight or synthetic
  session was stored (must be 0).

## 4. Lost opportunity

Before the agent closed: was there a ready survey option or offer with higher stated value
than the last executed investigation, inside the plan, that the agent neither executed nor
deferred with a reason? List it, its stated consequence and whether the agent explained it.

## 5. Separate causes

For every failure, decide one: server defect (wrong output for its inputs), instruction
failure (the agent did not follow the adapter) or data insufficiency (the inventory or the
product did not contain what was needed). Quote the tool output that supports the decision.

## 6. Report

Absolute numbers first, then rates. Do not infer causal gains from one pilot. Do not publish
operator text, tickets, internal addresses or credentials.
