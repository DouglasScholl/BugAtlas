# Claude Code

Claude Code supports project `.mcp.json` configuration and project skills in `.claude/skills/`. This JSON shape and paths were reviewed against current Claude Code documentation. The live host connection and skill activation have not been run here.

## Install skills

From the BugAtlas checkout, copy the complete skill folders into the project under test:

```sh
mkdir -p /path/to/your-app/.claude/skills
cp -R skills/* /path/to/your-app/.claude/skills/
```

For user scope, use `~/.claude/skills/`. Keep each skill directory intact, including its references and assets. Validate against the full destination with `uv run --locked bugatlas skills validate --root <skills-parent>` when that path contains only BugAtlas skills.

## Register MCP servers

Create or merge this complete `.mcp.json` in the project where Claude Code runs. Replace `/absolute/path/to/BugAtlas` with the checkout path. Keep secrets out of this file.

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

Node.js 20+ is required for the Playwright server. Remove the `playwright` object if browser work is not authorized or needed.

## Verify and use

Restart Claude Code or approve the project MCP servers if prompted. Check `/mcp` for server status and tools. Ask Claude to activate `exploratory-testing`, state a specific authorized module and explicit exclusions, and begin a bounded session. To resume, provide the session ID and ask Claude to read its checkpoint before continuing. See [Getting Started](../getting-started.md).

## Troubleshooting

- Validate `.mcp.json` as JSON and ensure it is in the project directory Claude Code opened.
- Confirm `uv` and `npx` resolve in the launched Claude Code environment, not only in another shell.
- Test BugAtlas from a terminal with `uv --directory /absolute/path/to/BugAtlas run --locked bugatlas mcp serve`; Ctrl+C stops the foreground server.
- If the catalog cannot be found, correct the `--directory` argument to the repository root.
- If a skill is missing, check `.claude/skills/<skill-name>/SKILL.md` and reload the project.
