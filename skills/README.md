# BugAtlas Agent Skills

The [catalog](../knowledge/README.md) holds patterns and heuristics. [Retrieval](../docs/RETRIEVAL.md) ranks existing knowledge by application context. [BugAtlas MCP](../docs/MCP.md) provides this knowledge to the agent over local STDIO. Optional Playwright MCP provides browser capabilities. The agent applies the skills and coordinates both connections under the user's scope.

| Skill | Activate for | Main handoff |
| --- | --- | --- |
| [exploratory-testing](exploratory-testing/SKILL.md) | A bounded adaptive session across an authorized workflow | Four-tool flow, outcomes, gaps and final checkpoint |
| [context-analysis](context-analysis/SKILL.md) | Unfamiliar context or a functional relationship | Compact observation batch with provenance and unknowns |
| [bug-discovery](bug-discovery/SKILL.md) | Choosing what to investigate next | Grounded candidates and a falsifiable comparison |
| [edge-case-analysis](edge-case-analysis/SKILL.md) | Meaningful input, state, persistence or operation variation | Bounded variations with controlled comparison and oracle |
| [bug-investigation](bug-investigation/SKILL.md) | A suspicious result needing validation | Reproduction, oracle, classification and evidence |
| [bug-reporting](bug-reporting/SKILL.md) | Communicating outcomes or finalizing a session | Accurate batched outcomes, limitations and checkpoint |

## Profiles

The suite has three profiles, installed with `bugatlas skills install --profile legacy|routine|routine-3` (default `legacy`). The server must run the matching profile:

| Profile | Skills | Server contract |
| --- | --- | --- |
| `legacy` | the six skills above | 26 v1 tools (default profile) |
| `routine` | [qa-exploration](qa-exploration/SKILL.md) (tool-free methodology) and [bugatlas-routine](bugatlas-routine/SKILL.md) (adapter for `routine-2`) | `--tool-profile routine` |
| `routine-3` | the same two Skills | `--tool-profile routine-3` |

Switching profiles backs up and retires the other profile's Skills only when BugAtlas ownership is verified and no file was edited; edited, extended, symlinked or unrelated directories stay. The default does not change until real-agent validation and coordinated rollback checks pass.

Only the matching skill needs to load at first. A full session normally uses `start_exploration`, `explore_next`, `record_outcomes`, and `finish_exploration`; companion skills and extra tools are optional when their specific work is needed. Supporting procedures and examples are progressive-disclosure references. The descriptions fit portable frontmatter and use no client-specific hooks, preapproved tools or required scripts.

For shared or interrupted work, use the optional persistent session tools. The primary skill
links their live-schema workflow. Keep one-off requests lightweight and use session-local notes
when durable tools are unavailable. [Session architecture](../docs/SESSIONS.md)

## Install from a private checkout

1. Use the authenticated private checkout at a chosen revision. Choose the project or user skills directory in the table, then create the parent directory if needed. Use one location per client to avoid duplicate names.
2. Prefer `uv run --locked bugatlas skills install --client <client> --profile <profile> --destination <skills dir>`, which installs one matching set and can update it later. To copy by hand instead, copy only the directories of one profile, including its `SKILL.md` and all `references/` and `assets/` files. Keep each original directory name and skip any destination with an unrelated skill of the same name. For example, copy the entire `skill-directory` from `skills/skill-directory` to the selected skills directory. Keep `LICENSE` from the repository with any suite redistributed privately.
3. Start a new agent session in the target project for project-local discovery. Check the host's skill list if available and request a matching task. For a project change, you can copy the updated folder over its owned counterpart after reviewing the diff.
4. To uninstall, remove the specific folders you copied and start a fresh session. Remove the optional MCP server entries only if you added them for this installation.

| Client | Project location | User location | Status |
| --- | --- | --- | --- |
| Codex | `<repo>/.agents/skills/` | `~/.agents/skills/` | Official paths reviewed. Client execution pending. [Codex documentation](https://developers.openai.com/codex/skills) |
| Claude Code | `<repo>/.claude/skills/` | `~/.claude/skills/` | Official paths reviewed. Client execution pending. [Claude Code documentation](https://code.claude.com/docs/en/skills) |
| Cursor | `<repo>/.cursor/skills/` | `~/.cursor/skills/` | Official paths reviewed. Client execution pending. [Cursor documentation](https://cursor.com/help/customization/skills) |
| Generic Agent Skills client | Host's project skills directory | Host's user skills directory if supported | The format and complete directory copies were validated locally. Discovery and activation depend on the host. [Agent Skills specification](https://agentskills.io/specification) |

Copying full directories and resolving the packaged references was tested on Linux. The same relative layout is intended for Windows and macOS, where skill client execution remains pending. The Python wheel ships the validation CLI. Distribute the skill directories from the source checkout as independent folders, with their bundled files and repository license for suite distribution. Verify any future archive after extracting it, including a single directory and the complete suite.

From the BugAtlas checkout, the validator accepts the source tree, a copy of the complete suite or just one skill.

```sh
uv sync --locked
uv run --locked bugatlas skills validate
uv run --locked bugatlas skills validate --root /path/to/copied/skills
uv run --locked bugatlas skills validate --skill /path/to/copied/skills/bug-reporting
```

Use the documented folders for client discovery. CLI validation can run against an arbitrary path and does not install anything. Paths use the local operating system's syntax. Inside a skill, use forward-slash Markdown links to portable local files. The validator checks recognized Markdown links and images, path containment, frontmatter, empty files, the 500-line instruction ceiling, and required distribution files. The repository template validator also checks heading anchors in the source tree. Validation returns 0 for success, 1 for issues, and 2 for command usage errors.

## Optional MCP connections

Install BugAtlas with `uv sync --locked` in the authenticated checkout and adapt the local paths below. Enable Playwright MCP only for authorized browser work. Current upstream Playwright MCP setup requires Node.js 20 or newer. Pin the Playwright MCP version for a reproducible evaluation. The isolated profile option uses a separate browser profile. [BugAtlas MCP configuration](../docs/MCP.md) · [Playwright MCP documentation](https://github.com/microsoft/playwright-mcp)

For Codex, merge these entries into your permitted client configuration.

```toml
[mcp_servers.bugatlas]
command = "uv"
args = ["--directory", "/absolute/path/to/BugAtlas", "run", "--locked", "bugatlas", "mcp", "serve"]

[mcp_servers.playwright]
command = "npx"
args = ["-y", "@playwright/mcp", "--isolated"]
```

For Claude Code, use the relevant permitted project MCP configuration such as `.mcp.json`. For Cursor, merge the host entries into `.cursor/mcp.json` and follow the host's approval controls. Generic clients configure the executable and argument array using their own STDIO setup.

```json
{
  "mcpServers": {
    "bugatlas": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/BugAtlas", "run", "--locked", "bugatlas", "mcp", "serve"]
    },
    "playwright": {
      "command": "npx",
      "args": ["-y", "@playwright/mcp", "--isolated"]
    }
  }
}
```

BugAtlas's official Python MCP SDK client was tested over STDIO. Playwright MCP examples and the Codex, Claude Code and Cursor combinations remain documented configurations. Check the tool list exposed in your session before making any calls. [Tool contract mapping](bug-discovery/references/bugatlas-mcp.md)

## Contribute

- Start by identifying an activation or methodology gap. Improve a focused existing skill when its responsibility fits. Propose a new skill only for a distinct job with a clear handoff and update the suite inventory and evaluation fixtures.
- Write a compact description that helps an agent select the skill from a realistic request. Include when to skip it, what it consumes, how decisions and transitions work, and what it produces. Keep procedures and examples in optional local references with clear reasons to load them.
- Review scope and stopping behavior, evidence and test oracles, fallback modes, portability and ambiguous instructions. Exercise standalone copies. If MCP contracts change, update the mapping, check example calls against current schemas and describe any compatibility differences. Apply the same review to changes that would increase skill or tool context.
- Add or update realistic positive, narrow, and unrelated activation cases as applicable. Run structural and integration tests. Use the behavioral rubric and evidence for any claims of workflow improvement. [Evaluation procedure](../evaluation/skills/README.md)
- Protect evidence and keep example systems and data fictional. Submit findings, limitations, context-size changes and the evidence for any behavioral claim through the [contribution workflow](../CONTRIBUTING.md).

[Workflow design and complete examples](../docs/AGENT_SKILLS.md)
