# Generic MCP-Compatible Clients

Any client that supports local MCP STDIO can launch BugAtlas using an executable, arguments, and working directory. The working directory must be the BugAtlas checkout because the catalog defaults to `knowledge/` there. The JSON below is an illustrative common shape; each host may use different property names or approval controls. Check its official docs before copying it.

```json
{
  "mcpServers": {
    "bugatlas": {
      "type": "stdio",
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/BugAtlas", "run", "--locked", "bugatlas", "mcp", "serve", "--transport", "stdio", "--tool-profile", "routine-3"]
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

Agent Skills files are portable folders, but discovery locations are host-specific. Install the two that match the server entry above into the path documented by your host, from the BugAtlas checkout:

```sh
uv run --locked bugatlas skills install --client generic --profile routine-3 --destination /path/to/your-host/skills --dry-run
uv run --locked bugatlas skills install --client generic --profile routine-3 --destination /path/to/your-host/skills
```

The Skills and the server must be the same pair: `routine-3` Skills with a `--tool-profile routine-3` server. Without that option the server starts the older `legacy` contract and these Skills stop at the mismatch.

Each folder has `SKILL.md` and references nearby files, so do not flatten or rename contents. Check that the BugAtlas server lists five tools: `get_catalog_info`, `start_exploration`, `explore_next`, `record_outcomes` and `finish_exploration`. A list of about 26 tools means the `--tool-profile` option is missing.

## Start and resume

Ask the agent to start a bounded exploratory session against an explicitly authorized target. Include the allowed operations, controlled data, exclusions, time/action budget, and stop conditions. BugAtlas opens the session with `start_exploration`, saves observations and offers optional checks with `explore_next`, records results with `record_outcomes` and closes with `finish_exploration`; Playwright MCP performs browser actions. For an interrupted run, provide the session ID. See [the routine contract](../ROUTINE_MCP_CONTRACT.md).

For MCP approval flows, logs, and configuration schema, follow the host's documentation. If either connection fails, check the process can run from the configured checkout and that the host PATH includes `uv` and (for Playwright) Node.js 20+ with `npx`.
