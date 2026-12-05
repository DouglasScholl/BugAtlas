# Improvement backlog

## Phase 09.4.3

| ID | Finding | Disposition | Follow-up |
| --- | --- | --- | --- |
| IMP-006 | Contextual retrieval relevance | Addressed in the local ranker, alias normalization and contextual fixture evaluation. Existing development-set retrieval scores regressed slightly; labels need independent review. | Review held-out/development judgments and calibrate weights before claiming general relevance gains. |
| IMP-007 | Unknown taxonomy facet normalization | Addressed with common phrase aliases, preserved free text, bounded diagnostics, and suggestion-only handling for ambiguous terms. | Add aliases only when supported by observed application terminology and regression fixtures. |
| IMP-012 | Prioritization of non-obvious investigations | Addressed in all six Skills with investigation depth, feature relationships, grounded prerequisites and adaptive stopping. | Conduct optional human-reviewed agent trials; offline fixture validation is not behavior evidence. |
| IMP-013 | Exploratory budget efficiency | Addressed with effort-aware session recommendation ranking, interaction estimates and short-session planning guidance. | Compare estimates against browser counts only in an authorized later evaluation; BugAtlas does not observe those counts. |

The eight fictional domain-independent intelligence cases are development/held-out
evaluation fixtures, not new catalog rules. See the [evaluation report](EXPLORATORY_INTELLIGENCE.md)
for root-cause evidence, metrics, regressions and limitations.
