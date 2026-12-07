# Benchmark analytics and preparation

The Phase 09.5-P2 collection/evaluator and Phase 09.5-P3 analytics workflows are
documented in
[`benchmark/README.md`](../benchmark/README.md). It adds local collection, restricted
storage preparation, blind review export, human adjudication validation and deterministic
per-run metrics, followed by validated aggregation, matched-arm comparisons and portable
JSON, CSV, Markdown and self-contained HTML reports. Only fictional fixtures are checked
in.

This preparation tooling does not run the official benchmark or pilot, does not inspect
the target application's source, challenges, solutions or prior findings, and does not
add evaluator code to the installed BugAtlas runtime or MCP inventory. It does not run
actual agent trials or the official benchmark.
