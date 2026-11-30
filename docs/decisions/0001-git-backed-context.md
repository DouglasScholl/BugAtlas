# ADR 0001 — Git-backed contributor context

- Date — 2026-11-24
- Status — `ACCEPTED`

## Context and problem

Agent tools and sessions may change during a task. The project needs a way to recover work and find its exact state using tools the team already uses.

## Alternatives considered

- Store context in versioned Markdown.
- Require an external tracker or MCP service from the outset.

## Decision and rationale

Use Git-backed Markdown as the portable foundation. Keep requirements, decisions and operational records in their existing canonical locations. An official external tracker can replace the board when coordination requires exclusive concurrent claims.

## Consequences and impact

Agents can load relevant context on demand and recover work using Git references. Agents are responsible for writing checkpoints during execution. Concurrent claims require coordination beyond Markdown.

## References

[Collaboration protocol](../agents/PROTOCOL.md) · [Task board](../agents/TASKS.md)
