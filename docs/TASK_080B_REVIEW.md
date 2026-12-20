# TASK-080B review

Independent review of the TASK-080 catalog and retrieval change. Everything below was measured locally with synthetic contexts. No external system was contacted.

## Abstention regression

`insufficient_query` judged only free text, so a query made of a known tag (`autosave`) or a domain alias (`online_store`) was treated as empty and returned no results. The check now counts every normalized facet first (tags only when an entry declares them), and `unresolved_domains` applies the domain aliases. An unknown tag, an unknown domain or a query of generic words still abstains. Tests: `tests/integration/knowledge/test_task080b_abstention.py`.

## Reopen is not approval

Q09 ("a reopened ticket") had STATE-007 as its expected answer, but a reopen alone does not mean an approval exists. The gabarito was revised to forbid approval patterns and STATE-014 for that context, and a context with a real approval (Q09A) was added. A presumption gate in `applicability.py` marks an entry incompatible when it presumes a capability (decision workflow, parent-child hierarchy) that the query neither names nor documents. The planner applies the same gate. Tests: `test_task080b_reopen_approval.py`.

## Metrics

`scripts/retrieval_metrics.py` computes HitRate@k over `must` cases, Precision@k only for fully judged top-k lists, the incompatible rate, correct and improper abstention, and scenario pass, always with numerator and denominator. Cases were pre-registered in `evaluation/task080b/retrieval_cases.json` before the holdout ran. Main, the received head and this head were measured the same way (`report-main-eb5d32f.json`, `report-task080-6598570.json`, `report-task080b.json`).

| Set | Metric | main | received | this head |
| --- | --- | --- | --- | --- |
| Legacy TASK-080 (12 cases, original pass rule) | pass@1 / pass@3 | 0.750 / 0.583 | 1.000 / 1.000 | 0.917 / 0.917 |
| Historical | HitRate@1 | 2/4 | 4/4 | 4/4 |
| Historical | incompatible in top 5 | 8/65 | 4/55 | 0/55 |
| Historical | scenario pass | 6/13 | 12/13 | 13/13 |
| Dev | HitRate@1 | 5/10 | 9/10 | 9/10 |
| Dev | scenario pass | 9/16 | 13/16 | 15/16 |
| Holdout | HitRate@1 / @3 | 10/12 / 12/12 | 10/12 / 11/12 | 11/12 / 12/12 |
| Holdout | scenario pass | 13/16 | 15/16 | 16/16 |

The legacy drop from 1.0 comes from the corrected Q09 gabarito, not from worse retrieval. Precision@3 is not computable: no case judges every item of its top 3. Holdout H06 is compromised: RACE-003 gained `generic_web` after H06 was seen. Remaining misses: D04 (STATE-007 at rank 4) and H05 (TIME-007 at rank 3).

## What routine-3 actually delivers

`evaluation/task080b/capture_routine3.py` runs the real CLI over stdio for 19 contexts. On main, the received head and this head the offers are identical. With `limit: 1` the agent receives a domain invariant or nothing; no catalog pattern reached the first offer, not even with a direct recipe or a named symptom. With `limit: 5` one catalog pattern appeared (SEARCH-001). The catalog work reaches `search` and the full profile, not the routine-3 offer. Changing that needs a separate planner task.

Follow-up (planner retrieval anchoring, see [HYPOTHESIS_PLANNER.md](HYPOTHESIS_PLANNER.md)): with the same 19 contexts, the first offer at `limit: 1` is a catalog pattern in 6 contexts (C01 RULE-009, C03 and C19 DATA-020, C06 STATE-001, C08 TIME-001, C10 INPUT-002), up from 0. C02 offers STATE-014 second. The plain, reopen-only, unknown-domain and administrative contexts (C07, C12, C13, C14) still get no catalog offer. Portuguese readings (C11, C15, C16) get none, because catalog text is English. C06 offers STATE-001 rather than STATE-007. The largest `explore_next` response at `limit: 5` grew from 2301 to 2807 bytes; a conditional brief can reach about 505 bytes because the existing brief caps (title 105, check 165, needs 120) allow it.

## Context budgets

`evaluation/task080b/measure_budgets.py` (UTF-8 bytes of compact JSON). Reports: `budgets-main-eb5d32f.json`, `budgets-task080b.json`.

| Structure | Limit (test) | main | this head | Margin |
| --- | --- | --- | --- | --- |
| routine-3 inputs + descriptions | 8200 (`test_routine_three`) | 8198 | 8198 | 2 |
| routine-3 output schemas | 6400 (`test_routine_three`) | 5940 | 5940 | 460 |
| routine (routine-2) output schemas | 6400 (`test_routine_stdio`) | 6399 | 6399 | 1 |
| routine (routine-2) inputs + descriptions | 9000 (`test_routine_stdio`) | 8997 | 8997 | 3 |
| largest tool input (`survey_areas`) | 2900 each | 2851 | 2851 | 49 |
| server instructions | 600 | 598 | 598 | 2 |
| `qa-exploration/SKILL.md` | 6000 | 4927 | 5364 | 636 |
| `bugatlas-routine/SKILL.md` | 3000 | 2866 | 2866 | 134 |
| `functional-observability.md` | 8000 | absent | 3836 | 4164 |

The 8198/8200 and 6399/6400 figures predate TASK-080 and belong to the tool schemas, which this change does not touch. With `--area-survey` the six routine-3 tools total 11569 input bytes; no test caps that total. Response payloads are unchanged from main (largest observed: `survey_areas` with 12 areas, 2270 bytes).

## Recommendations that assume capabilities

RACE-001 and RACE-007 now start with ordinary interface steps. Holding or slowing a response is a conditional step, and the record says "not exercised" when the window cannot be reached. RACE-002, RACE-004, RACE-006, RACE-008 and TIME-008 still assume delay control and were left for a later task.

## Blind lab

`evaluation/local_lab/blind_app.py` serves a synthetic admin on loopback with six mechanisms (reused form, middle-row removal, autosave, false success on HTTP 500, HTTP 200 with a functional error, nested dialog and Escape). Each runs as correct or faulty code chosen by a manifest the explorer never sees. Reset and shutdown live on a separate control port. See [`evaluation/local_lab/README.md`](../evaluation/local_lab/README.md).

## Clients

Install commands for Cursor, Codex and Claude Code were run into temporary directories and the Skills validated. The documented `uv --directory ... mcp serve --tool-profile routine-3 --area-survey` command was started from another directory and listed the six tools. The user's client configuration was not read or changed. On Linux, Claude Code and Codex need only a CLI and one config file; Cursor needs the GUI MCP settings plus a restart.

TASK-081B (Portuguese readings, evidence anchoring, budgets and an independent evaluation) is in
[TASK_081B_REVIEW.md](TASK_081B_REVIEW.md).
