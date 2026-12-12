# Agent roles

| Role | Responsibilities |
| --- | --- |
| Orchestrator (supervisor) | Plan once against the approved roadmap, decompose requirements, assign tasks, manage dependencies, coordinate handoffs, resolve ownership conflicts and integrate reviewed work. |
| Worker | Own one coherent task: implement, validate, record evidence and request review. Never approves or merges its own work. |
| Architect | Define architecture, evaluate impact and keep decisions and module boundaries consistent. |
| Developer | Implement fixes and features, add relevant checks and follow the commit and PR workflow. |
| QA | Plan scenarios, verify acceptance criteria, identify regressions and report observed defects with evidence. |
| Reviewer | Independent of the author. Review scope, quality, security, architecture, documentation and tests for the exact head SHA that will be merged, with a traceable reference. |
| Documentation | Preserve terminology, links, contributor instructions and durable project context. |

Roles are independent of model and tool. A session can fill several roles. Use a distinct authorized identity for formal GitHub approval and a human reviewer for the changes that need maintainer approval. An internal review is not a GitHub approval. [Merge policy](../../CONTRIBUTING.md#merge-policy) · [escalation](PROTOCOL.md#autonomy-and-escalation)
