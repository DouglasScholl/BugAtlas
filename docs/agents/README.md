# Agent Integration Guides

BugAtlas is a local MCP STDIO server. Playwright MCP is another local MCP server used when browser interaction is allowed. Add both as separate servers, install the Skills with `bugatlas skills install`, and restart or refresh the host before checking discovery.

## Verification status

| Integration | Configuration documentation | Executed here |
| --- | --- | --- |
| Official Python MCP SDK client | STDIO, tool discovery, invocation | Yes, using the repository smoke script |
| Codex | Current TOML/config paths reviewed | Host connection and skill activation pending |
| Claude Code | Current project MCP JSON and skill paths reviewed | Host connection and skill activation pending |
| Cursor | Current project MCP JSON and skill paths reviewed | Host connection and skill activation pending |
| Playwright MCP | Current Node.js 20+ and `npx` setup reviewed | Browser server integration pending |

The Claude Code, Cursor and generic guides set up the `routine-3` pair (two Skills, five tools). The Codex guide and the installers keep the `legacy` pair (six Skills, 26 tools), which is still the default. Skills and server must always be the same pair. Each pair keeps its own session files: after switching, older sessions stay on disk and are read with the old pair.

These guides describe configuration formats, not proof that those agents connected successfully. See the individual setup: [Codex](codex.md), [Claude Code](claude-code.md), [Cursor](cursor.md), and [generic MCP clients](generic-mcp.md).

For a complete guided run with the `legacy` pair, use [Getting Started](../getting-started.md). For storage paths and safety behavior, see [Installation](../INSTALLATION.md) and [Troubleshooting](../troubleshooting.md).
