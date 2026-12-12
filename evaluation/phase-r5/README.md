# R5 evaluation: Skill context and contract checks

Reproduce: `uv run python evaluation/phase-r5/measure_r5.py evaluation/phase-r5/measurements.json`.

Every number is UTF-8 bytes. Tokens were not observed and none is reported. The three
channels are independent; do not add them to a single "context cost".

| Channel | Measured | Ceiling |
| --- | --- | --- |
| `qa-exploration/SKILL.md` | 3,813 B | 6,000 B |
| `bugatlas-routine/SKILL.md` | 2,429 B | 3,000 B |
| On-demand references | qa-exploration 10,936 B (five files); adapter 4,199 B (one file) | none stated |
| Routine input schemas + descriptions, R3/R4 accounting (compact JSON of each `inputSchema` plus raw UTF-8 description) | 8,821 B | R3/R4 baseline 8,821 B (equal) |
| Routine `tools/list` entries, R5 accounting (compact JSON of `{name, description, inputSchema}`) | 9,114 B | not comparable to the R3/R4 figure |
| Routine output schemas | 5,569 B | R3/R4 baseline 5,569 B (equal) |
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
