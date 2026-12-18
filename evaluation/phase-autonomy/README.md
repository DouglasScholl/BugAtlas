# Agent autonomy: technical flows and the real-agent comparison plan

This folder holds the reproducible technical flows for the autonomy change (advisory
suggestions, own tests, closing with unexecuted offers) and the procedure for a later
comparison with real agents. Nothing here measures creativity or defect-finding efficacy.

## Technical flows (fictional data, local STDIO)

```sh
uv run --locked python evaluation/phase-autonomy/flows.py
uv run --locked pytest --no-cov tests/integration/test_autonomy_flows_stdio.py tests/integration/test_agent_autonomy.py
```

`flows.py` starts `bugatlas mcp serve --tool-profile routine-3` with temporary stores for
each flow and prints calls per tool, rejections and the closing report fields:

| Flow | What it shows |
| --- | --- |
| 1 recommendation accepted | An offer is run and recorded by its candidate ID |
| 2 recommendation ignored | Offers arrive, none is recorded; own tests close as `completed` |
| 3 spontaneous exploration | A surprise is deepened (suspected → confirmed) with no offer requested |
| 4 survey divergence | The agent starts an area other than the first ranked one |
| 5 scope protection | Own outcomes on `delete`, `system_update` and an unplanned `export` are refused (`authorization`, nothing changed) |
| 6 recovery | Observations survive a server restart; the resumed digest and vetoes are identical |
| 7 no catalog contribution | Offers judged irrelevant; own tests recorded; `completed` |

An own test costs `start_exploration`, one `explore_next` with `limit: 0` to save the executed
steps, one `record_outcomes` and `finish_exploration` (plus `get_catalog_info` once per
connection). With the same two observations, the save-only acknowledgement delivered
421 bytes against 964 bytes with offers (measured with the SDK client, delivered text, UTF-8).

## Real-agent comparison (not run yet)

The question: how many relevant functional scenarios does BugAtlas add to a competent agent's
exploration without reducing its autonomy, depth or efficiency? Count both contributions and
lost opportunities (work the agent would have done alone and did not do with BugAtlas).

### Arms

| Arm | Tools | Skills |
| --- | --- | --- |
| A | Playwright MCP only | none |
| B | Playwright MCP | `qa-exploration` and `bugatlas-routine` as shipped here, BugAtlas MCP **not** connected |
| C | Playwright MCP and BugAtlas MCP (`routine-3`, `--area-survey`, coverage memory off) | same Skills as B |

Arm B isolates the effect of the instructions from the effect of the catalog. In arm B the
adapter Skill finds no BugAtlas tools; keep it installed so B and C differ only by the server.

### Equal conditions

Same model, reasoning effort, client and client version; same disposable application build,
initial state, functional role and synthetic data; same objective, permissions, vetoes and
browser-call budget; independent sessions with no prior results, memory or notes; browser
calls counted independently of the agent (the STDIO counting proxy of decision 0033); several runs per
arm in a randomized order. Preserve every formal requirement of the benchmark protocol
(`benchmark/`, decision 0019–0022); this plan does not replace its criteria, and a pilot under
it is not a formal benchmark run.

### What to record per run

- Confirmed relevant defects and false positives, after independent human adjudication.
- Functional coverage (areas, surfaces, conditions exercised) and depth per investigation.
- Distinct hypotheses and spontaneous scenarios; scenarios added by an offer, by origin
  (own, suggested, complemented, adapted, unknown) as declared by the agent and checked by
  the reviewer against the transcript.
- Browser calls, MCP calls, tokens (from the client, if exposed), integration errors and
  rejections, redundant actions, evidence quality.
- Offers received, run, adapted and ignored; whether an own line of investigation was cut
  short to return to the tools.

Do not reuse the earlier S4 pilots as a gold standard or as hints, and keep their reported
defects out of prompts, data and Skills.

## Limits

- Deterministic tests show what the contract allows, not what agents do.
- An own test still needs a saved executed observation, `variations` and an evidence label;
  an own attempt that was blocked cannot be recorded as a discovery (only as an observation and
  in the closing summary).
- Refused outcomes stay in `explored.unresolved_results` until reconciled, so an attempted
  out-of-scope record keeps the session at `completed_with_gaps` by design.
