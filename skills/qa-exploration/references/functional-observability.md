# Functional observability

Use this note only when an operation can change saved or applied state, or when the visible result is surprising. Do not inspect network or console output after every click.

## Three layers

When the host makes them available, compare:

1. What the interface showed.
2. What the corresponding operation returned.
3. What remained saved or applied after the documented completion point.

These layers are independent. A success message, a transport status or a console line is an investigation lead. None of them proves a defect by itself.

Discover the live inspection tools and their schemas in the current host. Availability and fields vary. If a tool is missing, continue the functional exploration and record that limit. A missing network entry does not prove that no request was sent.

## When to look

Prefer operations with durable effects: create, edit, delete, apply settings, change state, import, export, bulk actions, and relevant automatic saves. Also look when you see a success message that may be wrong, endless loading, a missing result, stale data, a spontaneous revert, a mismatch after reread, a partial failure, or an optimistic control.

Reuse history already captured. Group compatible observations. Open one request detail only when the list is not enough. Inspect the console selectively and skip errors already understood. Keep budget for restoration and ordinary functional checks.

## How to read common outcomes

- HTTP 200 with a matching durable result can be success. HTTP 200 with a functional error in the body is not success.
- HTTP 201 can mean created; still reread the record when persistence matters.
- HTTP 202 means accepted work. Wait for the documented completion point before judging the result.
- HTTP 204 can be a successful write with no body. Confirm with an authorized read.
- HTTP 400 or 422 during a negative validation case can be the expected result.
- HTTP 404 on a secondary resource is not automatically a defect in the primary operation.
- HTTP 409 can be an expected functional conflict.
- HTTP 500 during an authorized operation is a lead. Correlate it with the action, the message and the saved state.
- A cancelled request can be normal when a newer query or navigation superseded it.
- Duplicate requests matter only when one user intent produced extra durable effects.
- A request with no observable response is a limit, not proof of failure.
- Some operations complete without an immediate request. Judge them by the documented completion point.
- A JavaScript error, rejected promise or render failure matters when its timing and workflow match the operation. Unrelated console history is noise.

## Correlation

When you can, keep the action, method, sanitized operation label, status, relative order, relevant functional result, visible message, later state, and related console errors together.

Do not assume the last request belongs to the last action. Background refresh, polling and parallel reads can interleave. If the association is unclear, record that limit.

## Safety and privacy

Observe only the authorized functional actions you performed. Do not modify, replay or rewrite requests. Do not discover endpoints, capture credentials, collect traffic in bulk, or test availability or security controls.

Keep evidence minimal and sanitized. Do not retain tokens, cookies, passwords, authentication headers, sensitive session identifiers, full bodies with personal information, or URLs with sensitive parameters. If a tool cannot limit exposure, do not request the sensitive detail.

## Compact note

A short record can name the action, sanitized method and route, status or failure category, a short functional summary, a related console message if any, relative order, visible result, later read, and the remaining uncertainty.
