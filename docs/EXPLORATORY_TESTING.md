# Exploratory testing methodologies

The following methods will guide BugAtlas catalog entries, agent instructions and evidence collection. Use them for functional testing in environments the tester has permission to assess.

| Method | Planned use in BugAtlas |
| --- | --- |
| Session-Based Test Management (SBTM) | Structure sessions around a time-boxed charter. Record areas explored, findings, obstacles and follow-up questions for debrief. |
| SFDPOT | Describe scope by Structure, Function, Data, Platform, Operations and Time. Use the dimensions to notice influences that a feature list may miss. |
| Boundary Value Analysis | Choose values at, just inside and just outside a meaningful limit. Record applicable bounds and inclusivity. |
| Equivalence Partitioning | Group input values or conditions expected to behave alike and sample representative valid and invalid partitions. |
| State Transition Testing | Model states, events and expected transitions. Examine legal transitions and invalid transitions with permission, timing or history constraints. |
| Decision Table Testing | Link feasible combinations of conditions to expected outcomes and identify conflicts or uncovered rules. |
| Risk-Based Testing | Prioritize charters and scenarios by likelihood and impact, and document the basis for the priority. |
| Error Guessing | Use past defect mechanisms and product clues to derive testable hypotheses, then verify the outcomes with evidence. |
| Pairwise Testing | For larger combinations, cover pairs of values across input factors while respecting constraints. Keep explicit higher-order scenarios where risk warrants them. |
| CRUD lifecycle analysis | Trace create, read, update and delete behavior across permissions, views and related records. Consider persistence, archival and restore where the application supports them. |

A knowledge contribution should state when a pattern applies, how to explore it, what a correct outcome looks like, and what evidence supports a finding. Include a reference and license where material is reused. Use original examples and avoid proprietary catalogs, copyrighted training materials and confidential information. Include scope, prerequisites, reproduction steps, expected and observed behavior, and sanitized evidence in defect reports. [Security policy](SECURITY.md)

Further reading is available in the [ISTQB glossary](https://glossary.istqb.org/), [Session-Based Test Management](https://www.satisfice.com/download/session-based-test-management), [Heuristic Test Strategy Model](https://www.satisfice.com/download/heuristic-test-strategy-model), and the [NIST combinatorial testing project](https://csrc.nist.gov/projects/automated-combinatorial-testing-for-software).
