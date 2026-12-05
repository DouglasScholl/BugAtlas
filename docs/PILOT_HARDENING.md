# Phase 09.4.2 — Pilot hardening

## Evidence and limits

The pilot report described opaque invalid_arguments responses, context updates that did
not persist, stale context in the final checkpoint, and zero coverage opportunities and
interactions. The owner's Windows session database and original rejected argument payloads
were not available in this development environment. The exact session's rejected writes
and final state therefore cannot be independently inspected.

We reproduced the relevant contracts through the official MCP protocol using temporary
SQLite stores and fictional e-commerce records. The regression test runs the actual STDIO
server in two separate processes and does not launch a browser. Its outcome strings are
explicit synthetic fixture markers; interaction counts remain zero.

## Verified causes

| Pilot symptom | Verified finding |
| --- | --- |
| Rejected calls gave little correction guidance | Before hardening, the MCP adapter caught the SDK's Pydantic ValidationError and replaced every schema failure with invalid_arguments: Check the tool input schema. Nested paths, missing fields, expected types and allowed values were discarded. The official client received an MCP tool error, but the diagnostic was not actionable. |
| Progressive context updates failed or lost context | The write schema accepted only a complete SessionContext, whose required summary made facts-only or surface-only updates invalid. Sending a new full context also replaced prior surfaces and facts. The documented contract did not explain this constraint. |
| Initial context remained in the checkpoint | A checkpoint is generated from the latest committed database snapshot. A rejected write is transactional and leaves both revision and context unchanged. This behavior is correct; without the original database and payloads, we cannot determine which pilot update failed or confirm whether a different client-side recovery issue contributed. |
| Coverage showed no opportunities | Coverage is derived from explicitly seeded scope opportunities plus surfaces in the latest context. The denominator is zero when neither source contains a surface. BugAtlas cannot observe Playwright MCP calls, so this means no opportunity was recorded, not that no browser testing happened. The pilot's registration and context history is unavailable, so we cannot determine which specific cause applied. |
| Coverage showed no interactions | Interactions are explicit agent-reported deltas; independent browser tool calls are not visible to BugAtlas. No recorded interaction count is not evidence that the browser was unused. The skills did not make this limit prominent enough. |
| Investigation tracking could be difficult to start | Registration requires a current opportunity ID. That ID is discoverable through coverage, but the skill reference did not clearly direct agents to retrieve coverage first. This is a guidance gap, not a database defect. |

The live input schemas matched the accepted Pydantic argument shapes. The error wrapper hid
that contract's actionable validation details; we found no mismatch in the controlled
calls. Existing tests already cover transactions, stale revisions, exact request replay,
and revision conflicts at the service boundary. The new STDIO scenario verifies recovery
across process restart.

## Implemented issues

| Issue | Resolution |
| --- | --- |
| IMP-008 — Actionable MCP validation errors | Tool-level Pydantic failures return a concise JSON diagnostic with stable error code, tool, field paths, safe reason, expected type or allowed values, correction suggestion, retryability and state_changed: false. SDK MCP tool-error semantics remain intact. |
| IMP-009 — Reliable session updates | Context patches can update summary, facts, questions or surfaces progressively. Omitted fields are retained, facts merge by key, and surfaces are added or updated by identity. An explicit replace_context switch preserves deliberate full replacement. Scope remains fixed. Successful receipts carry session ID, current revision and entity ID when applicable. |
| IMP-010 — Investigation and coverage reliability | Tool descriptions and skills explain coverage-first opportunity selection, explicit denominators, preserved blocked/inconclusive states and agent-reported counters. Coverage does not infer browser activity. |
| IMP-011 — Checkpoint consistency | Checkpoints are regenerated from persisted current state; a supplied known revision reports staleness. The STDIO restart scenario verifies context, revision, investigation states, coverage, gaps and remaining budget before completion and in the final report. |
| IMP-014 — MCP error recovery | Tool descriptions and session guidance document minimum create fields, progressive updates, receipts, revision refresh, one correction attempt, idempotent retries and current-state recovery. |

These issues are implemented on the task branch and remain pending independent review,
hosted checks and integration. No other improvement item is advanced by this phase.

## Compatibility

The existing MCP update arguments remain valid. Their context payload is now applied as
a progressive patch by default, so omitted facts and surfaces are retained. Callers that
previously relied on full replacement must add replace_context: true. Existing Python
callers that pass a SessionContext model keep replacement behavior. Tool outputs and the
tool count are unchanged.

## Error and response sizes

Before hardening, a missing-argument error was 47 UTF-8 bytes: “invalid_arguments: Check
the tool input schema.”

The same missing create_test_session arguments now produce a 418-byte JSON diagnostic:
the tool and missing session/request_id fields are named, their expected JSON types are
identified, the correction is stated, and the response reports retryable true and
state_changed false.

Measured through the MCP client, a create receipt was 83 compact JSON bytes and a context
update receipt was 82 bytes (its entity ID was a one-character context revision). The
successful response contract is unchanged and retains three fields. A receipt with a
36-character investigation ID is 117–119 bytes across one- to three-digit revisions.
This excludes transport framing.

The before measurement used the reproduced pre-change error text. The after measurement
used the same missing-argument call against the hardened MCP adapter. Added detail is
confined to rejected requests.

## Regression coverage

tests/integration/test_session_mcp.py validates advertised JSON schemas, structured
errors, privacy-safe nested diagnostics, successful receipts, partial updates and no-write
recovery. tests/integration/test_session_stdio_regression.py uses the official Python
SDK over STDIO, temporary databases, a server restart, and mutually checks the final
checkpoint, report and persisted state. It verifies no browser interactions were
invented. The existing session integration suite covers concurrent writes, stale
revisions, idempotency and rollback.

On the initial task base (Linux, CPython 3.12.14), 220 tests passed with 96% package
coverage. After syncing with the current Phase 09.3 base, 228 tests passed with **3,240
of 3,520 statements covered (92%)**. Session service coverage was 91%, session models
96%, session store 84%, session MCP adapter 97%, and MCP server 92%.

On the current base, Ruff lint and formatting, strict Mypy, package resource validation,
catalog/rule/skill validation, 24 skill evaluation fixtures, hypothesis and retrieval
smokes, index build/validation, official MCP and session recovery demos, and repository
template validation passed. The Linux wheel and sdist were built and validated, then
installed and smoke tested outside the checkout. Wheel install, sdist install, uv tool
install and uvx passed. Hosted checks for PR #13 have not yet run.

## Remaining evidence

To determine why each original pilot call was rejected and why its final checkpoint kept
the initial context, the additional evidence needed is the original redacted MCP argument
payloads and error responses, plus a sanitized export or checkpoint from
SES-92f33b2c4dc14d739fd2fac7a81c5c95. Do not include credentials, raw browser data or
private paths. The original database is not required to validate the new controlled
regression.
