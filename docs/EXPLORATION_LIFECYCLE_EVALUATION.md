# Exploration lifecycle scripted evaluation

This comparison characterizes one fictional STDIO scenario: an authorized session
starts with zero registered opportunities, no observations, and an unknown interaction
limit. The baseline is the pinned pre-correction runtime at PR #32 merge `b7ac167`;
the updated run is the Phase 09.4.8.4 working tree. Both use the official MCP Python
SDK, the same scripted request path, and temporary SQLite stores. The old fixture's
configured interaction limit was set to unknown for the equivalent comparison.

| Measure | Before | After (decision path) | After (with acknowledged early finish) |
| --- | ---: | ---: | ---: |
| Recommendation | `stop` | `discover` (`further_authorized_discovery`) | same |
| Recommendation types in response | 1 | 1 | 1 |
| Repeated suggestions in response | 0 | 0 | 0 |
| MCP calls | 3 | 3 | 5 |
| Response bytes | 2,502 checkpoint bytes | 4,176 checkpoint bytes | 18,043 total workflow bytes |
| Known gaps preserved | 0 | 1 | 1 |

The equivalent decision path keeps the call count unchanged while replacing the
ambiguous stop with a bounded discovery recommendation. Its checkpoint response grows
by 1,674 bytes (66.9%) to expose lifecycle, budget uncertainty, and known gaps. The
early-finish path adds two explicit finish calls and requires acknowledgement of the
known gap; it records the acknowledged gap in the report.

The updated measurement is emitted by
`tests/integration/test_contract_regression_baseline_stdio.py::test_checkpoint_recommends_discovery_when_registered_opportunities_are_empty`
as `SCRIPTED_LIFECYCLE_METRICS`. The baseline was measured on the same test in the
temporary `b7ac167` worktree as `SCRIPTED_LIFECYCLE_BASELINE`. The fixture also checks
that `null` interactions remain unknown and that external browser telemetry is not
reported as a numeric budget.

This is a scripted protocol comparison, not a real-agent trial. A single scenario
cannot establish general recommendation diversity, agent usefulness, or defect
detection performance. No browser calls, autonomous agents, Almost Works material,
real session data, or official benchmark were used.

## Lifecycle recommendation reason regression

The PR #33 review supplied three authorized targets with 100-character labels. The
original discovery reason concatenated the labels into a 590-character
`Recommendation.reason`, exceeding its 500-character model limit and raising a
Pydantic `ValidationError`. The hotfix keeps the reason concise and returns complete
authorized target records in `discovery_targets`; `known_gaps` and uncertainty remain
separate structured fields.

`tests/integration/test_sessions.py` checks three, four and twelve maximum-length
targets, including a 100-character international label, the text boundary, preserved
gaps, and read-only recommendation/checkpoint/report calls. The official SDK STDIO
regression in `tests/integration/test_session_stdio_regression.py` exercises twelve
targets over a temporary SQLite store and validates checkpoint and report responses.
These tests assert that reads do not change session revision or status.
