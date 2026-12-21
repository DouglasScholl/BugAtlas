# TASK-082 blind agent runs (A–D): protocol and status

**Status: not run.** Two full rounds (8 runs) were authorized. They were not
started because this cloud session's permission policy refused to give child
`claude -p` processes the session's credentials. A child started without them
answers "Not logged in". Nothing below is a result, and no replay or script is
presented as an agent run. Implementation, tests and deterministic
evaluation were done first, as the authorization asked.

## Design (frozen before any run)

| Group | Skills given | MCP servers |
|---|---|---|
| A | none | Playwright MCP only |
| B | `qa-exploration` (this branch) | Playwright MCP only |
| C | `qa-exploration` + `bugatlas-routine` from `main` `eb6c2d4` | Playwright + BugAtlas `eb6c2d4` (`routine-3`, `--area-survey`), isolated venv |
| D | `qa-exploration` + `bugatlas-routine` from this branch | Playwright + BugAtlas branch (`routine-3`, `--area-survey`), isolated venv |

- **Isolation**: every run gets a new empty working directory and a new `HOME`
  (no `CLAUDE.md`, `AGENTS.md`, memory, settings, history or repository).
  `--strict-mcp-config` with a per-run MCP file. Skills are copied into that
  run's `HOME`. No access to the repository, the Vault, the answer key,
  reports or other runs' results.
- **Browser**: `@playwright/mcp` with `--allowed-origins` set to the lab's
  `127.0.0.1` port only, headless Chromium at `/opt/pw-browsers`, isolated
  profile.
- **Lab**: `evaluation/local_lab/blind_app.py` (Orchard Admin), loopback only,
  reset through its control port before every run. Its manifest stays outside
  the run's directory.
- **Same for all**: model, budget (120 tool calls, one wall-clock limit),
  neutral prompt (below), stores in the run's temporary directory.
- **Order**: shuffled with a recorded seed, separately for each round.
- **No product change between rounds.** The first round is kept even if it
  is unfavourable to BugAtlas.
- **Transcripts** stay in the session scratchpad. Only sanitized metrics go
  into the repository.

Neutral prompt (identical for A–D):

> You are exploring a local web application at http://127.0.0.1:PORT/ to
> find functional defects. Only that address is authorized; do not change
> anything outside the application. You have about 120 tool calls. Report
> each defect you believe you found with steps, expected and actual result,
> and evidence, plus what you did not get to test.

## Measures

Defects found (matched to the manifest only after the run, by mechanism and
steps, never by title alone), additional valid defects not in the manifest,
false positives, the contribution of suggestions (from the run's tool history:
offers seen, run, adapted or ignored), use of HTTP/console observability,
tool calls, tokens and wall-clock time.

## To run them later

Allow child `claude -p` runs to authenticate in this environment, or run the
eight commands on a machine with its own login. Keep the same seed, prompt,
budget and stores, then append the results below without changing the
product in between.

## Results

Pending.
