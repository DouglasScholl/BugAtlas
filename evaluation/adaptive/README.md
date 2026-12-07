# Adaptive planning evaluation

Run the fixed fictional comparison with:

```sh
UV_CACHE_DIR=/tmp/bugatlas-uv-cache uv run --locked python scripts/evaluate-adaptive-planning.py
```

The script compares static score ordering with the production adaptive ranker on the same
three candidate envelopes, outcome record, executed variation IDs, newer observation state,
and ordinal remaining interaction budget for each fixture. The development and held-out
splits have eight disjoint cases each. The generated `report.json` records per-case and
aggregate recommendation redundancy, variation-kind diversity, proposed and reported
executed variation counts, multidimensional coverage denominators, budget adherence,
serialized candidate bytes, and local ranking latency.

| Split | Static repeats after outcome | Adaptive repeats | Budget violations | Median serialized bytes, static/adaptive | Median adaptive latency |
| --- | ---: | ---: | ---: | ---: | ---: |
| Development, 8 fictional cases | 8 | 0 | 0 | 5,510 / 4,100 | 0.066 ms |
| Held out, 8 fictional cases | 8 | 0 | 0 | 5,516 / 3,082 | 0.051 ms |

Variation diversity is reported per case in the machine-readable report. The adaptive
planner preserves multiple variation kinds on these cases while honoring the reported
budget. Static/adaptive payloads differ because adaptive candidate objectives and reasons
carry outcome-specific information, so byte deltas are not a tokenizer or user effort
measurement.

MCP efficiency was measured separately using the official Python MCP SDK STDIO fixture.
The Phase 09.4.6.4 matched workflow remains four high-level MCP calls versus 38 low-level
calls; adaptive ranking adds no public tool. The Phase 09.4.6.5 recovery scenario currently
measures 19 calls because it includes additional adaptive shortlist, coverage and registered
follow-up detail reads.
Local latencies are single-run observations. The evaluation launches no browser, has no
external LLM, and uses no defect labels or ground truth. Its results establish only
structural behavior on author-created fixtures; they do not claim improved defect
discovery. Fixture and report judgments have not had independent semantic review.
