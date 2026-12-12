# R5 evaluation: Skill context and contract checks

The R2 section 7 limits, the response columns, the before/after table and the open items are in
[docs/CONTEXT_BUDGETS.md](../../docs/CONTEXT_BUDGETS.md). The harness is `budgets.py`
(output `budgets.json`); the tables below predate it and use the R3/R4 and R5 accounting
labelled in each row.

Reproduce: `uv run python evaluation/phase-r5/budgets.py evaluation/phase-r5/budgets.json`.

Update (final runtime changes): the static ceilings and the per-response ceilings in `budgets.py`
pass on the tested cases, on both the delivered text and the content array, and the ordinary-flow
averages pass, including the `full` advanced checkpoint (7,034 / 7,664 B on
the extreme session, with explicit omission metadata counted), error corrected examples, and five
candidates at `limit` 5. The exact-pair checkpoint defect was fixed in `full` only at R5; R6 fixed the `legacy`
checkpoint too (see `evaluation/phase-r6`). In the stress case of seven optional scope pages plus one executed investigation, 9 calls and 19,287 B (request plus delivered text; 21,533 B by content array) exceed the average limits of 1.5 calls and 3,500 B; the optional flow and its telemetry are kept, not excluded. The older tables below are historical.

Every number is UTF-8 bytes. Tokens were not observed and none is reported. The three
channels are independent; do not add them to a single "context cost".

| Channel | Measured | Ceiling |
| --- | --- | --- |
| `qa-exploration/SKILL.md` | 3,813 B | 6,000 B |
| `bugatlas-routine/SKILL.md` | 2,595 B | 3,000 B |
| On-demand references | qa-exploration 10,936 B (five files); adapter 5,330 B (one file) | none stated |
| Routine input schemas + descriptions, R3/R4 accounting (compact JSON of each `inputSchema` plus raw UTF-8 description) | 8,919 B | R3/R4 baseline 8,821 B (+98 B for the optional `scope_offset`); limit 9,000 B |
| Routine `tools/list` entries, R5 accounting (compact JSON of `{name, description, inputSchema}`) | 9,114 B | not comparable to the R3/R4 figure |
| Routine output schemas | 5,933 B | R3/R4 baseline 5,569 B (+364 B for the optional partial authorization and scope pages); limit 6,000 B |
| Documented R5 flow, actual responses (6 calls) | 7,582 B, largest 1,770 B | none; the R3 scenario is a different flow (largest 1,812 B) and is not compared |

Schemas: the two schema figures use different accounting and both are kept with their own
labels. With the R3/R4 accounting the number is equal to the baseline. The full `tools/list`
for the `routine` profile has the same SHA-256 (`bb9c6e04745d8a84445fb8c93f2b20d1c2c46c40dd1a764d1c235cad4c5b6920`)
at base `e69fbd8` and at this revision, so the listing is identical, not only equal in size. The base figure was taken with a one-off script run against a temporary checkout of `e69fbd8`; it is not part of the repository.
Responses are compared only between runs of the same flow and serialization.

Limits: the R2 design document and its numeric budgets are not in the repository, so
only the two stated Skill ceilings are enforced (by `tests/integration/test_routine_skill_contracts.py`).
Responses come from one fictional flow. No real agent used the Skills.

Contract checks: all five reference examples validate against the live `routine`
input schemas and run in order against a real in-process server. They found a drift in
`ROUTINE_MCP_CONTRACT.md`, which showed `CAND-…` candidate IDs; the server uses `HYP-…`.

## Local full-suite result (Windows 11, CPython 3.12, `uv run pytest -q`)

R5 tree (`4d168a9`): 6 failed, 652 passed, 11 skipped in 594.95 s. The same six nodes were
rerun in one focused round on a clean checkout of `e69fbd8` with its own locked environment
and the same command. All six fail there too (5 on the first round; the sixth,
`test_large_downstream_response_is_forwarded_without_line_limit`, passed once on the first
base round and then failed 3 of 3 on both trees). No failure is an R5 regression.

| Node | Cause observed | Class |
| --- | --- | --- |
| `test_browser_accounting.py::test_explicit_cancellation_notification_is_counted_separately` | proxy subprocess exits with code 1 (`assert 1 == 0`) | pre-existing, Windows |
| `test_browser_accounting.py::test_downstream_exit_terminates_proxy_while_upstream_is_idle` | same exit code 1 | pre-existing, Windows |
| `test_browser_accounting.py::test_large_downstream_response_is_forwarded_without_line_limit` | same exit code 1 | pre-existing, Windows |
| `test_installation_lifecycle.py::test_failed_activation_restores_skills_state_and_codex` | `[('slots','install')] != [('2.0-new','install')]` in the lifecycle fixture | pre-existing |
| `test_benchmark_analytics.py::test_cli_aggregate_compare_and_all_portable_exports` | asserts the English "File exists" text; Windows returns a localized `WinError 183` message | pre-existing, Windows/locale |
| `test_benchmark_evaluator.py::test_collection_integrity_and_adjudication_history_are_append_only` | asserts POSIX mode `0o700`; Windows reports `0o777` | pre-existing, Windows |

Causes for the first four were read from assertion output only; the exit-code-1 cause of the
three proxy tests and the `slots` fixture mismatch were not diagnosed further. Linux, the
only supported CI matrix with Actions enabled, was not run here.

`uv run mypy src` reports `installation/system.py:71: Unused "type: ignore"` identically on
`e69fbd8` and on this tree. The template validator also reports CRLF-checkout errors for
files this PR does not touch. Distribution build, `validate-distributions.py` and
`smoke-distributions.py` passed on the pre-commit tree; the wheel contains the 12 files of
the two new Skills.
