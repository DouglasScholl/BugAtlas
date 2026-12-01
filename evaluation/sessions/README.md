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
