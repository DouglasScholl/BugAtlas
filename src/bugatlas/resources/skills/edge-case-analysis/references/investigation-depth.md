# Investigation depth

Use depth as a planning aid. Select only levels supported by observed functionality, a useful oracle and the authorized budget.

| Level | Focus |
| --- | --- |
| 1 — Basic function | Check one observed operation and its immediate result. |
| 2 — Boundaries and persistence | Check applicable limits, durable state or consistency. |
| 3 — Feature interaction | Change one supported feature and inspect its effect on a related feature. |
| 4 — Business invariant | Compare equivalent operations, calculations or state transitions against a documented rule. |
| 5 — Time and recovery | Check relevant elapsed time, interruption or restoration within scope. |

After a successful basic path, prefer one grounded deeper question over repeated ordinary variations. Do not force every level. A cost estimate is a planning hint, not an observed browser count; keep the experiment small enough to leave time for evaluating evidence and reporting.
