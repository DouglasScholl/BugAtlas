# Phase 03 evaluation results

The initial evaluation used 36 author-labeled queries, 12 development and 24 held out,
against 100 active patterns and 25 active heuristics. The [full report](../evaluation/results.json)
contains both splits for K=5 and K=10 and the result IDs for every query. The [evaluation guide](RETRIEVAL.md#evaluation)
defines the metrics and the reproduction command.

| Held-out mode | K | Precision | Recall | MRR | nDCG | Mean categories | Median ms | P95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Structured | 5 | .150 | .750 | .512 | .571 | 2.292 | 8.56 | 13.22 |
| Structured | 10 | .079 | .792 | .517 | .584 | 3.875 | 8.35 | 12.75 |
| Lexical | 5 | .175 | .875 | .747 | .779 | 3.708 | 12.95 | 15.74 |
| Lexical | 10 | .092 | .917 | .751 | .791 | 6.333 | 11.76 | 15.02 |
| Hybrid | 5 | .175 | .875 | .637 | .696 | 3.208 | 10.12 | 16.26 |
| Hybrid | 10 | .092 | .917 | .641 | .708 | 5.708 | 14.01 | 16.58 |
| Hybrid diversified | 5 | .150 | .750 | .595 | .634 | 3.667 | 32.34 | 42.01 |

No labeled exclusions or duplicate results were observed. The hybrid tied lexical recall at K=5
and ranked the judged hits lower overall. Broad facets can favor less specific candidates. In
RET-028, the hybrid promoted other records with integration-related operations over the expected
out-of-order event pattern. In RET-016, a lexical-only description of sort ties was too indirect
to surface the judged entry in the top five. Diversification increased mean category count
and lowered recall on these narrow labels. Future calibration should compare feature ablations
on a reviewed development set. The held-out labels were left unchanged.

Windows 11, AMD64 Family 25 Model 80, CPython 3.12.0 and SQLite 3.42.0 produced a cold
index build of 66.27 ms and a 385,024-byte index. Each held-out row summarizes 72 warm
calls. A representative five-result sample serialized to 1,630 bytes compact, 3,747 bytes
detailed and 10,750 bytes as full canonical entries. At 10× scale, 1,250 records with
synthetic IDs and remapped links took 206.85 ms to build into 3,223,552 bytes. Thirty
warm hybrid calls returned a median of 66.12 ms and a P95 of 100.10 ms. Repeated record
shapes are suitable for a size check and would distort relevance judgments, so the
scaling run measures performance only.

## Observed CLI examples

```text
index build / index validate: valid: Index matches the catalog.
knowledge search --context examples/contexts/helpdesk.yaml --limit 2:
  DATA-008 59.2105, DATA-001 56.6842
  Both matched components, operations, conditions and lexical text.
  DATA-012, SEARCH-008 and STATE-008 were excluded by operations=delete.
knowledge search --type heuristic --query "state transitions" --limit 1:
  HEUR-003 Map transitions 100 (potentially_applicable)
knowledge related TIME-001 --limit 4:
  HEUR-007, HEUR-019, TIME-003 and TIME-004 (explicit, depth 1)
```

```json
{
  "results": [
    {
      "id": "DATA-001",
      "name": "Silent Partial Persistence",
      "category": "data_integrity",
      "description": "A write acknowledges success while only some required changes are durable.",
      "score": 100.0,
      "applicability": "potentially_applicable",
      "rationale": "Matched lexical. Confirm product-specific applicability."
    }
  ],
  "diagnostics": []
}
```

The JSON example came from `knowledge search "silent partial persistence" --limit 1 --format json`.
These judgments measure retrieval relevance. They provide no measurement of an agent's ability
to discover defects.

Phase 09.4.3 adjusts contextual weights and alias behavior. Its before/after results on both
this frozen retrieval set and additional fictional applications are in the
[exploratory intelligence report](EXPLORATORY_INTELLIGENCE.md). The development-set regression
and author-label limits are recorded there.
