# Benchmark preparation

The Phase 09.5-P2 collection and evaluator workflow is documented in
[`benchmark/README.md`](../benchmark/README.md). It adds local collection, restricted
storage preparation, blind review export, human adjudication validation and deterministic
per-run metrics. Only fictional fixtures are checked in.

This preparation tooling does not run the official benchmark or pilot, does not inspect
the target application's source, challenges, solutions or prior findings, and does not
add evaluator code to the installed BugAtlas runtime or MCP inventory. Aggregate and
cross-arm analytics remain a later separately authorized phase.
