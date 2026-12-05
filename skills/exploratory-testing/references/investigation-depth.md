# Investigation depth

Use depth as a planning aid. Choose a level when the context and oracle support it; do not treat every level as a checklist or promise a particular defect.

| Level | Investigation focus | Example question |
| --- | --- | --- |
| 1 — Basic function | One operation and its immediate result | Does the observed save complete and show its result? |
| 2 — Boundaries and persistence | Applicable limits, durable state and consistency | Do values persist after the documented completion point? |
| 3 — Feature interaction | A supported change in one feature and its effect on another | Does changing a controlling field update the dependent value? |
| 4 — Business invariant | A documented rule across equivalent operations, calculations or transitions | Do detail and list views agree after an authorized edit? |
| 5 — Time and recovery | Relevant elapsed time, interruption or state restoration within scope | Does a permitted interrupted draft recover according to its stated behavior? |

Move beyond a successful basic path when the objective, context and remaining budget support a discriminating question. Prefer a short test with a clear comparison and oracle over an expensive sequence with no decision value. A cost estimate is a planning hint; BugAtlas does not observe independent browser activity.

For short sessions, establish only enough context to choose a few high-value investigations, execute and evaluate them, update the working model, and keep room for focused validation and reporting when feasible. Use the actual charter and remaining budget; there is no universal percentage or minimum finding count.
