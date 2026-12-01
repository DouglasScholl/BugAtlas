# Test oracles

Choose the most applicable oracle before acting. Document its source, exact expectation, conditions and uncertainty.

| Oracle | Use and limits |
| --- | --- |
| Explicit requirement or documented business rule | Verify the version, role, exceptions, workflow and completion point. An ambiguous statement needs clarification. |
| Published application contract | Confirm that the environment and version implement it. A downstream view can have a separate freshness contract. |
| Equivalent operations | Compare the same logical operation with controlled differences. Defaults, roles and deliberate per-channel behavior can legitimately differ. |
| Data integrity invariant | State why the relationship must hold and at what point. Some writes permit a documented transitional state. |
| Expected persistence | Use the documented acknowledgement and completion semantics. A success banner alone does not prove durability. |
| Metamorphic relationship | State the justified invariant across a particular change, such as stable filtered membership under sorting. Verify ordering and filtering contracts separately. |
| Accessibility requirement | Cite the applicable requirement and supported interaction. A tool snapshot or automated flag alone does not establish conformance or a violation. |
| Previously observed behavior | Use a comparison to detect a change. Check version, settings and artifacts before deciding which behavior is correct. |

If sources conflict, document the conflict. An applicable product rule supersedes a generic catalog pattern. Consider timing, controlled data, fixture setup, configuration or a documented exception before confirming a violation. Missing business expectations keep the result suspected or a requirement question.
