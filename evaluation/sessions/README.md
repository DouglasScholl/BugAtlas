# Phase 07 session evaluation

The evaluation uses disposable local databases, controlled clocks and fictional helpdesk
fixtures. The deterministic tests check state and data invariants. Measured latency
samples are observations about the local run. Recommendation usefulness, QA findings
and efficacy in real products require independent review.

## Reproduce

```sh
uv run --locked pytest -q tests/integration/test_sessions.py tests/integration/test_session_mcp.py
uv run --locked python scripts/demo-sessions.py --output /tmp/bugatlas-session-demo.json
```

The tests enumerate all 36 pairs of session lifecycle states. Additional cases check the
migration from schema 1 to 2, foreign and corrupt files, index protection, conflict
handling, rollback after an interrupted process, duplicate prevention, repeat rationales,
per-context identity, scope, coverage dispositions and denominators, budget exhaustion,
evidence thresholds, export tampering and collisions, client contracts and privacy.

The actual demonstration uses two official SDK STDIO connections to the same disposable
SQLite store. The first client registered a fictional comparison and paused. The second
client reconnected with the previous revision, recovered the active investigation and
saw a stale checkpoint. It recorded a fictional confirmed result and linked finding,
then verified duplicate rejection and registered an explicit reproduction. The initial
coverage was 0/1 and reached 1/1. Discovery of a second authorized surface changed it to
1/2. The final report came from a persisted completed session. The observations were
supplied by the fictional fixture. The run exercised session mechanics through MCP.

[Executed STDIO results and timings](stdio-demo.json) · [Deterministic scenario outcomes](invariants.json)

## Observed measurements

All 74 deterministic session cases passed. The complete suite passed 219 tests.
The new Python modules and adapters reached 93.41% statement coverage.

The recorded run used Linux, Python 3.12.14 and SQLite 3.53.1. The compact
checkpoint was 2,797 UTF-8 bytes, measured as serialized structured content.
Both processes negotiated MCP 2025-11-25.

| Measurement | Observed |
| --- | ---: |
| Create, including first store initialization | 22.21 ms |
| Durable writes after creation, median of 11 | 6.36 ms |
| Recommendations, median of 5 | 16.63 ms |
| New process through recovered checkpoint | 1114.27 ms |
| Checkpoint tool call after the new handshake | 76.62 ms |

Timings include local STDIO round trips. The end-to-end recovery sample also includes
server startup, knowledge loading and the handshake. CI asserts outcomes and invariants.
