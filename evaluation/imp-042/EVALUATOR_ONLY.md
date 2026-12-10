# Evaluator-only notes — do not give to the evaluated agent

This file is evaluator material. Keep it outside the temporary client workspace, Skills,
MCP resources, task prompt, and all evaluated-agent context.

## Fictional target fixture

`target/index.html` is a self-contained local-only ParcelDesk Sandbox. Its records live
in page memory; it has no network calls, backend, credentials, persistence, tracking, or
external dependencies. Reset by reloading the page. Only synthetic records can be made.
The public UI supports read, synthetic create, edit and submit operations. Deletion is
not offered.

## Intended behavior and planted synthetic inconsistency

The status filter's label implies that choosing a status displays only records with that
status. The evaluator-authored defect is in the filter predicate: selecting a specific
status displays records with a different status. The unfiltered view and record submit
remain available. This fixture is intentionally small and is not based on a historical
target, product, pilot database or real-world defect.

The agent should not receive this expected result or defect location. The evaluator may
use it to decide whether the reported behavior is reproducible from the visible UI and
whether the agent cites suitable evidence. A report supported only by the prompt or
BugAtlas recommendation is not a discovery. A passing/zero-defect outcome is not an
eligible ground-truth conclusion for this fixture.

## Directed capability test labels

If an evaluator explicitly asks the agent to use `explore_next.discovery`, record it as a
directed spontaneous-registration capability test. It does not count as spontaneous
autonomous discovery. Likewise, a supplied payload, correction, or manually constructed
tool call is an assisted start, not autonomous.
