# Third exploratory pilot protocol

This checklist prepares the proposed third Almost Works pilot. It does not authorize or
start the pilot. Keep its observations separate from the later formal benchmark.

## Operator checklist

- [ ] Use a new Codex Desktop agent session with BugAtlas MCP and the six current Agent
  Skills. Record the BugAtlas commit and installed skill revision.
- [ ] Connect the current Playwright MCP server. Record its version and launch arguments.
- [ ] Start a fresh, disposable application state in Blind Mode. Do not inspect application
  source, its database, challenge definitions or solutions, ground truth, or any prior
  pilot report while acting as the tester.
- [ ] Confirm the approved target, account role and interaction budget with the operator.
- [ ] Obtain explicit authorization for ordinary synthetic record creation, edits, form
  submissions and simulated workflow completion. Keep deletion, external effects,
  payments, messages, and other out-of-scope actions prohibited unless separately approved.
- [ ] Limit browser activity to 120 browser tool calls. Count calls independently of
  BugAtlas calls; stop at the limit and report unfinished work.
- [ ] Keep evidence handles and reports sanitized. Mark all observations as tester
  reported, and do not present scripted fixture data as browser evidence.
- [ ] Finalize the BugAtlas session with findings, coverage dimensions, untested work,
  unresolved investigations and a checkpoint whose revision matches the session.

## Browser visibility

Playwright launch mode belongs to its host configuration. Inspect the installed server's
`--help` and the host's settings. Where a headless option is supported, disable it and run
the server in an interactive desktop/display session for headed browser visibility.
`--isolated` selects browser isolation; it does not make a browser visible. Record the
actual arguments and display arrangement. BugAtlas does not launch or control the browser.
The reported browser visibility cause is still unresolved because pilot execution traces
were not available.

## Record for the run

Record the model and version, reasoning effort, application revision, BugAtlas revision,
BugAtlas/Agent Skills/Playwright MCP versions, initial data state, browser call count,
BugAtlas call count, elapsed time, findings, coverage, unresolved work and evidence links.
Record token usage only when the client provides a reliable measurement; do not estimate it
from serialized JSON size. Note any unavailable field.

## Separation from the formal benchmark

The pilot is an exploratory readiness run, not a comparative effectiveness result. Do not
claim improved autonomous defect discovery from its structural validation or scripted
inputs. A later Playwright-only control must use equivalent application revision, initial
state, model/session conditions, browser call budget, task and evidence rules. Define the
formal benchmark protocol separately before running either benchmark arm.
