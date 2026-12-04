# Generic MCP-Compatible Clients

Any client that supports local MCP STDIO can launch BugAtlas using an executable, arguments, and working directory. The working directory must be the BugAtlas checkout because the catalog defaults to `knowledge/` there. The JSON below is an illustrative common shape; each host may use different property names or approval controls. Check its official docs before copying it.

```json
{
  "mcpServers": {
    "bugatlas": {
      "type": "stdio",
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/BugAtlas", "run", "--locked", "bugatlas", "mcp", "serve", "--transport", "stdio"]
    },
    "playwright": {
      "type": "stdio",
      "command": "npx",
      "args": ["-y", "@playwright/mcp", "--isolated"]
    }
  }
}
```

BugAtlas uses the official Python SDK. `scripts/demo-mcp.py --smoke` exercises protocol initialization, tool discovery, and invocation independently of any particular host. Host support still needs verification in the selected client.

## Skills

Agent Skills files are portable folders, but discovery locations are host-specific. Copy full folders from `skills/` to a path documented by your host. Each has `SKILL.md` and may reference nearby files, so do not flatten or rename contents. Activate `exploratory-testing` for a whole scoped session, then use the focused skills as helpful.

## Start and resume

Ask the agent to start a bounded exploratory session against an explicitly authorized target. Include the allowed operations, controlled data, exclusions, time/action budget, and stop conditions. BugAtlas provides `create_test_session`, `get_session_checkpoint`, `get_exploration_coverage`, and `generate_session_report`; Playwright MCP performs browser actions. For an interrupted run, provide the session ID and ask the client to load the latest checkpoint and reconcile changes before resuming.

For MCP approval flows, logs, and configuration schema, follow the host's documentation. If either connection fails, check the process can run from the configured checkout and that the host PATH includes `uv` and (for Playwright) Node.js 20+ with `npx`.
