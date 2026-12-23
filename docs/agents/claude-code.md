# Claude Code

Claude Code supports project `.mcp.json` configuration and project skills in `.claude/skills/`. This JSON shape and paths were reviewed against current Claude Code documentation. The live host connection and skill activation have not been run here.

## Install skills

Run this from the BugAtlas checkout. It installs `qa-exploration` and `bugatlas-routine`, the two Skills that match the server entry below:

```sh
uv run --locked bugatlas skills install --client claude-code --profile routine-3 --destination /path/to/your-app/.claude/skills --dry-run
uv run --locked bugatlas skills install --client claude-code --profile routine-3 --destination /path/to/your-app/.claude/skills
```

The Skills and the server must be the same pair: `routine-3` Skills with a `--tool-profile routine-3` server. Without that option the server starts the older `legacy` contract and these Skills stop at the mismatch.

If you copied the whole `skills/` folder before, as this guide used to say, the command stops without changing anything. Repeat it with `--migrate-legacy --dry-run`, review the plan, then run it without `--dry-run`: the old copies are backed up next to the destination.

For user scope, use `--destination ~/.claude/skills`. Check each copy with `uv run --locked bugatlas skills validate --skill <skills dir>/qa-exploration`, and the same for `bugatlas-routine`.

## Register MCP servers

Create or merge this complete `.mcp.json` in the project where Claude Code runs. Replace `/absolute/path/to/BugAtlas` with the checkout path. Keep secrets out of this file.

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

Node.js 20+ is required for the Playwright server. Remove the `playwright` object if browser work is not authorized or needed.

## Verify and use

Restart Claude Code or approve the project MCP servers if prompted. Check `/mcp` for server status and tools. Check that the BugAtlas server lists five tools: `get_catalog_info`, `start_exploration`, `explore_next`, `record_outcomes` and `finish_exploration`. A list of about 26 tools means the `--tool-profile` option is missing.

Ask Claude to explore a specific authorized module with `qa-exploration` and `bugatlas-routine`, and state the exclusions and the budget. To resume, provide the session ID. See [the routine contract](../ROUTINE_MCP_CONTRACT.md).

## Troubleshooting

- Validate `.mcp.json` as JSON and ensure it is in the project directory Claude Code opened.
- Confirm `uv` and `npx` resolve in the launched Claude Code environment, not only in another shell.
- Test BugAtlas from a terminal with `uv --directory /absolute/path/to/BugAtlas run --locked bugatlas mcp serve --tool-profile routine-3`; Ctrl+C stops the foreground server.
- If the catalog cannot be found, correct the `--directory` argument to the repository root.
- If a skill is missing, check `.claude/skills/<skill-name>/SKILL.md` and reload the project.
