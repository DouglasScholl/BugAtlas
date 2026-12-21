# TASK-082 blind agent runs (A–D): protocol and status

**Status: run, 8 of 8 complete.** Two rounds A–D on 2026-12-21, with no product
change between them. Three round-2 runs (B, D, A) first stopped within seconds
on the account's usage limit, with no exploration. They are kept as aborted, not
counted, and were rerun later in the same order with the same script, lab
manifest and reset. **Main result, unfavourable to BugAtlas: in all 4 runs
where BugAtlas was connected (C and D), the agent never called it (0 calls).**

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

## Actual setup (deviations from the design are in bold)

- CLI `claude -p` 2.1.353, same model and `--max-turns 120` for every run,
  stream-json output, no session persistence.
- **Authentication**: the child inherits only the session variables it needs to
  log in. Every other `CLAUDE*` variable is unset. `HOME` is a fresh per-run
  directory.
- **Tools**: `--tools Read,Skill` plus the run's MCP servers. Bash, Write, Edit,
  Web and agent tools are disallowed. `--setting-sources user` is needed so
  the Skills in the per-run `HOME` load. **The CLI's bundled Skills were visible
  to all four groups alike.**
- Playwright MCP `@playwright/mcp` 0.0.88 is restricted to the lab origin.
  BugAtlas (C, D) runs from wheels built from `eb6c2d4` (C) and `2a74630` (D),
  in separate venvs, with stores in the run's directory.
- Lab manifest (seed 82): quotes, autosave and suppliers faulty; contacts,
  items and settings correct. The lab was reset before each run.
- Order: round 1 D A C B (seed 1082); round 2 C B D A (seed 2082).

## Reproduce

The scripts are in `evaluation/task082/blind/` and are operator-only.
`run_blind.sh` documents every input it needs. The model is passed through an
environment variable, never written in the repository.

1. Build two wheels, the base `eb6c2d4` and this branch, in separate venvs.
   Install `@playwright/mcp@0.0.88`.
2. Start the lab with `--seed 82`. The manifest is generated from the seed into
   an operator folder that no run can see. The manifest file is not versioned.
3. Run `run_rounds.sh` for rounds 1 and 2 (seeds 1082 and 2082 fix the order).
   A run aborted by a usage limit goes to `runs/aborted/` and is rerun in its
   place.
4. Run `analyze.py <runs>` for metrics (counts only). The counts from this
   run are in `results/blind-metrics.json`.
5. Adjudicate by mechanism against the manifest only after all runs end.

Transcripts are not versioned.

## Results

Sanitized metrics. Cost is what the CLI reports; it was not billed separately.

| Run | Group | Time (s) | Turns | Tool calls | BugAtlas calls | Network/console reads | Skill read | Cost (USD) |
|---|---|---|---|---|---|---|---|---|
| r1-D | D | 243 | 37 | 35 | 0 | 4 / 1 | qa-exploration | 0.93 |
| r1-A | A | 262 | 54 | 53 | — | 1 / 1 | — | 1.05 |
| r1-C | C | 228 | 34 | 32 | 0 | 0 / 0 | qa-exploration | 0.97 |
| r1-B | B | 287 | 118 | 116 | — | 29 / 1 | qa-exploration | 1.47 |
| r2-C | C | 170 | 36 | 34 | 0 | 1 / 0 | qa-exploration | 0.78 |
| r2-B | B | 160 | 30 | 28 | — | 0 / 0 | qa-exploration | 0.72 |
| r2-D | D | 208 | 39 | 37 | 0 | 1 / 1 | qa-exploration | 1.08 |
| r2-A | A | 247 | 42 | 41 | — | 4 / 1 | — | 0.80 |

No C or D run loaded `bugatlas-routine`, asked for an offer or recorded an
outcome. One D run said it did not use "the bugatlas planning tools because
you didn't ask for them". **Suggestion contribution: none, because none was
requested.** Every run read the page script and verified results through the
app's own API, which is also how they observed HTTP behaviour.

### Adjudication against the manifest (by mechanism and steps)

| Mechanism (faulty) | r1-D | r1-A | r1-C | r1-B | r2-C | r2-B | r2-D | r2-A |
|---|---|---|---|---|---|---|---|---|
| quotes: remove keeps the wrong texts | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| autosave: server accepts a stale revision | ✘¹ | ✔ | ✔² | ✔² | ✔² | ✔³ | ~⁴ | ✔² |
| suppliers: Escape closes both dialogs and resets the form | ✔ | ✔ | ~⁵ | ✔ | ✔ | ~⁵ | ✔ | ✔ |
| **Confirmed / 3** | 2 | 3 | 2 | 3 | 3 | 2 | 2 | 3 |

1. Saw the slow first autosave but called it inconclusive.
2. Shown with two tabs, or a simulated second session, sending a revision that
   is not newer. This is the same server mechanism (the correct server ignores
   a revision ≤ the stored one), reached by a different path from the
   pending-save race.
3. Out-of-order replies seen once; reported as "seen once".
4. Proven through the API (revision 2 accepted at 4) but reported only as
   suspected, with no UI loss.
5. Reported, but listed as suspected ("no stated rule").

By group (confirmed): A 6/6, B 5/6, C 5/6, D 4/6. Two runs per group cannot
separate these numbers from noise. The C/D runs did not use BugAtlas at all, so
this is **not** a measure of BugAtlas.

### Findings outside the manifest (checked by the operator in the lab source)

| Finding | Runs | Verdict |
|---|---|---|
| Inventory form reopens with stale values; the next save reverts the earlier one (the form reads the unrefreshed `data`) | 7/8 (not r1-B) | **Valid extra defect.** Present in both configurations. |
| Suppliers Create ignores the 422 and closes without feedback | 8/8 | **Valid extra defect.** Present in both configurations. |
| Supplier category survives Escape and is submitted next time | 7/8 | Part of the faulty suppliers mechanism: the reset clears the name but not the category. In the correct configuration nothing is reset, so the draft stays consistent. Not counted separately. |
| "Legacy bracket" always fails with 500 and "Try again later" | 8/8 | Fixed lab rule, the same in both configurations. Not a manifest hit. The message being misleading is a fair UX remark. |
| Blank or space-only contact name, duplicate email, negative or empty quantity, empty item name, supplier without category | 1–6 each | No stated rule exists. Unadjudicated; most runs correctly marked these as suspected. |
| Company-domain check is case-sensitive | 7/8 | No stated rule. Unadjudicated (plausible). |
| Profile "All changes saved" shows briefly before the save starts (r1-B) | 1 | No stated rule. Minor; unadjudicated. |

No finding was refuted by the lab, so no confirmed claim counted as a false
positive. The risk of false positives is in the unadjudicated "suspected" list.

### Reading

- **Activation gap.** Installing the BugAtlas MCP server and its Skill, with a
  neutral prompt, did not lead to a single call in 4 of 4 runs. The agent loads
  `qa-exploration` (generic) and explores on its own. This repeats, in a clean
  setting, the risk that the planning tool is not used unless asked.
- **The lab is easy for a strong agent.** Every run read the page script and
  found the main defects in about 30–50 calls. This lab cannot show added value
  from suggestions, even if they were used.
- **Cost.** Similar across groups (0.72–1.47 USD, 160–287 s). BugAtlas being
  connected added no measurable overhead because it was never called.

### Limitations

- Two runs per group, one lab, one model. The lab's mechanisms were written by
  the implementer.
- The aborted runs were rerun about 70 minutes later. The product, script and
  manifest were unchanged.
- Each run had its own `HOME`, but all of them ran as the same OS user under the
  same account.
- r2-A also read its own saved copy of the page script (inside its run
  directory). This is allowed, and similar to the others reading it through the
  browser.

### Recommendation (follow-up, not in this PR)

Measure activation separately: (a) a prompt that names the planning tool,
(b) a short pointer from the MCP server's instructions to `bugatlas-routine`,
and (c) a lab with defects that cannot be read straight from the client script.
Only after that do suggestion-contribution metrics mean anything.
