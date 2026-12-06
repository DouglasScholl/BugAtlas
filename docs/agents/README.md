# Agent Integration Guides

BugAtlas is a local MCP STDIO server. Playwright MCP is another local MCP server used when browser interaction is allowed. Add both as separate servers, copy the full skill folders into the target host's skill path, and restart or refresh the host before checking discovery.

## Verification status

| Integration | Configuration documentation | Executed here |
| --- | --- | --- |
| Official Python MCP SDK client | STDIO, tool discovery, invocation | Yes, using the repository smoke script |
| Codex | Current TOML/config paths reviewed | Host connection and skill activation pending |
| Claude Code | Current project MCP JSON and skill paths reviewed | Host connection and skill activation pending |
| Cursor | Current project MCP JSON and skill paths reviewed | Host connection and skill activation pending |
| Playwright MCP | Current Node.js 20+ and `npx` setup reviewed | Browser server integration pending |

These guides describe configuration formats, not proof that those agents connected successfully. See the individual setup: [Codex](codex.md), [Claude Code](claude-code.md), [Cursor](cursor.md), and [generic MCP clients](generic-mcp.md).

For a complete guided run after setup, use [Getting Started](../getting-started.md). For source-checkout setup, see [Installation](../SOURCE_CHECKOUT.md); for storage paths and safety behavior, see the [detailed installation guide](../INSTALLATION.md) and [Troubleshooting](../troubleshooting.md).
