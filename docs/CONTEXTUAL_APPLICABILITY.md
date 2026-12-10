# Phase 09.6.6 — Contextual applicability gate

## Baseline and scope

PR #47 merged into `main` at `0bb2967cf3381f90fa9125182c7cdeddb10c41b4` on
2026-12-10. The baseline catalog has 114 patterns, 26 heuristics and 32 combination
rules. Phase 09.6.5 documented six new-pattern retrieval matches across two negative
fictional contexts. Its report did not retain the serialized query payloads. Rebuilding
queries from the reported facets reproduced two new-pattern matches in the no-scheduler
top 10 and one in the no-protected-settings top 10. The reported total of six could not
be reproduced exactly from the abbreviated table inputs; the retained cases still
reproduced the underlying failure mode. Retrieval matches and selected investigations
are separate results.

The baseline was rerun from commit `0bb2967` with the six fictional contexts summarized
in the Phase 09.6.5 report. The executable case definitions, after-gate output, response
sizes, local timings and synthetic index scales are in
[`phase-0966-results.json`](../evaluation/applicability/phase-0966-results.json). Run
`uv run --locked python scripts/evaluate-contextual-applicability.py` to regenerate them.
Catalog scale cases clone generic patterns in temporary directories; no scale fixtures
are added to production knowledge or frozen benchmark ground truth.

## Decisions

- Keep relevance ranking unchanged and report pattern prerequisite status separately.
- Add optional open-vocabulary `required_capabilities` metadata to existing pattern
  applicability. Add it to the 12 Phase 09.6.5 patterns only; no entries or rules were
  added, and IDs stayed stable.
- Carry target-scoped evidence as `observed`, `documented`, `inferred`, `absent`,
  `unknown` or `out_of_scope`. Inference requires confidence. Contradictory evidence
  remains conditional. A missing assertion is unknown.
- Reuse `ObservationDraft(kind="feature")` and `ObservationSnapshot` for incremental
  evidence. Session planning applies evidence separately for each authorized target.
  Target IDs participate in catalog hypothesis identity to avoid cross-target deduping.
- Keep authorization in the existing session manifest, allowlists and exclusions. A
  capability observation never authorizes an operation. An out-of-scope status is
  controlling.
- Unknown prerequisites remain visible as conditional matches and context-discovery
  candidates. New evidence is consumed on the next existing planning request.
- No LLM dependency, new MCP tool, new Skill, new planner, catalog entry, taxonomy term
  or combination rule was added.

## Evaluation

The baseline used the pre-change package at merged `main` and 15 warm searches per case;
the new run used the same case queries, 15 warm searches and five planner runs. Timings
are local single-process samples in Linux CPython 3.12.14, not service-level benchmarks.
Serialized bytes are not token counts or savings.

| Fictional case | Expected target rank before → after | New-pattern matches in baseline top 10 | Prerequisite outcome after | Pattern result bytes before → after | Warm retrieval median ms before → after | Planner median ms before → after |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| Positive audit history | 2 → 2 | 5 | `DATA-013` satisfied; one secondary prerequisite remains conditional | 4,813 → 6,743 (+40.1%) | 61.937 → 64.188 (+3.6%) | 13.791 → 14.545 (+5.5%) |
| Positive recurring schedule | 1 → 1 | 2 | `STATE-013`, `RECOV-011` satisfied | 4,510 → 6,063 (+34.4%) | 61.668 → 63.567 (+3.1%) | 12.380 → 13.583 (+9.7%) |
| Positive protected field | 1 → 1 | 5 | `ROLE-007` satisfied; unresolved secondary capabilities stay conditional | 4,596 → 6,631 (+44.3%) | 61.634 → 63.077 (+2.3%) | 13.605 → 14.586 (+7.2%) |
| Negative: no scheduler | None → None | 2 | Both returned new-pattern matches (`ROLE-008`, `RULE-012`) incompatible; zero actionable matches | 4,928 → 6,666 (+35.3%) | 41.851 → 42.310 (+1.1%) | 12.878 → 13.572 (+5.4%) |
| Negative: no protected settings | None → None | 1 | `ROLE-008` incompatible; zero actionable matches | 4,764 → 6,267 (+31.5%) | 34.040 → 35.065 (+3.0%) | 13.348 → 13.731 (+2.9%) |
| Incomplete audit context | 1 → 1 | 5 | All five retrieved new patterns conditional; `DATA-013` remains rank 1 for bounded follow-up | 4,687 → 6,506 (+38.8%) | 65.365 → 66.838 (+2.3%) | 0.105 → 0.109 (+3.8%, under 0.01 ms absolute) |

Exact positive-mechanism recall stayed 3/3 at K=10 for this authored fixture set; exact
rank-1 stayed 2/3. The gate did not change ordering. In both reconstructed negative
contexts every returned new-pattern match was explicitly marked incompatible and no such
match was selected as an actionable planner candidate. Unknown history remained visible,
not falsely confirmed. Positive outcomes are fictional retrieval judgments, not real
defect findings.

The additional output fields increase serialized retrieval responses by 31.5–44.3% in
these cases. Response evidence is explicit provenance and target scope; token counts were
not measured. The derived SQLite index remained 446,464 bytes (no change from the
Phase 09.6.5 catalog index); one local rebuild was 34.936 ms versus the earlier 29.354 ms
sample. The build-time difference is directional and affected by timing noise; the schema
metadata is not indexed. There are no additional MCP tools or administrative calls. Known
evidence travels in the existing retrieval/planning request, while the existing
`explore_next` response can request useful context discovery for unknown prerequisites.
The official-SDK published schemas for the four high-level tools total 34,534 serialized
bytes after the additive evidence fields, +885 bytes (+2.6%) relative to the previous
captured schema. This is a schema-byte measurement, not a token measurement. The updated
response-efficiency schema capture and its regression check preserve the historical
comparison values; benchmark fixtures and ground truth were not changed.

Synthetic index measurements:

| Patterns | Index bytes | Index build ms | Warm search median ms |
| ---: | ---: | ---: | ---: |
| 114 | 446,464 | 34.936 | 34–67 across the six scenarios |
| 500 | 1,404,928 | 95.698 | 221.532 |
| 1,000 | 2,641,920 | 165.507 | 474.549 |

The larger indexes duplicate generic records to evaluate scaling, so the timings describe
index/search growth and not real catalog relevance. Contextual pattern tests and planner
tests also exercise absent, unknown, inferred, conflicting, out-of-scope, target-specific
and incrementally observed capabilities through the official Python MCP SDK and the
revision-consistent session planner.

## Limits and follow-up

This synthetic evaluation does not test autonomous agents, browser interaction, real
applications or defect discovery. Original Phase 09.6.5 serialized inputs were unavailable,
so exact reproduction of all six negative matches remains limited as described above.
Human semantic review of the 12 new patterns remains open from Phase 09.6.5. Phase 09.6.7
integrated validation and release readiness remains pending. Pilot 05 stays pending and
the formal comparative benchmark remains NO-GO.
