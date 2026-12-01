# 0006 — Local MCP STDIO adapter

## Status

Accepted for Phase 04 implementation.

## Decision

Use FastMCP from the official, locked MCP Python SDK and expose only local STDIO.
Tool wrappers validate inputs and delegate to the typed retrieval service. Keep
index administration in startup configuration and the developer CLI. Use the
SDK's structured output and client session interfaces.

## Consequences

The server can run without a network connection, browser installation or external
credentials. YAML remains external to the wheel. The host controls permissions
and manages any separate browser tooling. See [MCP guide](../MCP.md).
