# Phase 09.4.6.7 integration validation

## Scope and evidence boundary

This verification starts from the PR #22 merge `420ef52f2b6a490ac1ec3611c07e02c327e3f238`.
It checks the existing observation-driven architecture through its four additive
high-level MCP operations and the existing session, observation, retrieval, planner,
coverage, reporting and persistence services. No public tool or session schema change is
made. All outcomes in the new lifecycle regression are explicitly fictional; it launches
the real local STDIO server but no browser.

## Example trace

In the e-commerce fixture, the client starts an authorized disposable session with no
product-specific assumptions. One `explore_next` request adds two fictional observations
and a cited operation-sequence relationship while asking for a plan. The planner returns
registered candidates with procedures and variation IDs. One batched `record_outcomes`
call reports passed representatives and their evidence handles. A subsequent adaptive
plan omits those completed candidate IDs and preserves additional work as unresolved. The
finish call acknowledges that work, reports zero findings, and returns the checkpoint at
the final session revision. SQLite inspection after the server closes confirms stored
observations, relationship citations, investigation outcomes, variation IDs, session
completion, and no finding rows.

The same lifecycle uses unrelated fictional terms for e-commerce, helpdesk, CRM, inventory,
scheduling and generic CRUD. Across six sessions it records 12 observations, six
relationships and 24 passed investigations. It makes 30 BugAtlas calls (five per session),
with zero administrative calls, candidate-detail requests or rejected requests. Compact
candidate output was sufficient in this run. One local sample summed 2,804 ms in tool-call
latency and serialized 18,646 request bytes and 134,070 response bytes. These are JSON byte
counts, not token counts; the response total includes six separate session reports.

## Reliability scenarios

The official Python MCP SDK integration suite uses child-process STDIO and isolated SQLite
stores. Existing recovery coverage exercises process restart and explicit resume, rejected
out-of-scope observations, stale revision refresh, atomic outcome batch rollback, exact
request replay, mixed passed/blocked/suspected outcomes, candidate detail recovery,
variation follow-up lineage, suppression of blocked work, and finalization with unresolved
work. The new six-domain scenario verifies final persisted rows rather than response codes
alone. Existing store and service tests cover legacy migration, revision conflicts,
report pagination, finding registration and export/import.

The skill-contract integration test compares documented MCP argument names and examples
with live tool schemas. The packaging resource validator compares source skills and
evaluation fixtures with their bundled copies. The six-skill validator checks progressive
references, valid examples, preferred high-level operations, optional candidate details,
batched outcomes, explicit synthetic-action authorization and coverage limits. Behavioral
skill evaluations remain `not_evaluated`; no model execution was run or scored.

Offline fictional planner, observation, knowledge and skill fixtures cover partial or
conflicting context, unsupported vocabulary, weak or missing oracles, exhausted budgets,
blocked work, negative applicability and valid zero-finding outcomes. These validate
structure and deterministic behavior; they are not application or agent trials.

## Efficiency

| Workflow | BugAtlas calls | Administrative calls | Rejected and recovered requests | Detail reads | Request bytes | Response bytes | Local tool latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Six short fictional domain sessions | 30 total / 5 each | 0 | 0 | 0 | 18,646 | 134,070 | 2,804 ms summed |
| Eight-investigation compact comparison | 4 high-level / 38 low-level | 0 / 6 plus low-level per-investigation calls | 0 | Not required | 8,743 / 11,760 | 21,946 / 52,197 | 495 / 1,029 ms summed |
| Recovery and adaptive follow-up regression | 19 total | 3 | 3, each followed by a state/revision check or corrected request | 3 | 7,908 | 64,037 | 1,493 ms summed |

In the recovery path the planner registered three candidates; compact shortlist and
candidate-detail responses were 5,657 and 3,308 bytes. The eight-investigation comparison
measures serialized JSON at the MCP boundary and local elapsed call time. It is a scripted
comparison with matched tasks, not an agent trial.

The 4-versus-38 result is a matched scripted comparison, not a guarantee for adaptive
exploration. The 19-call recovery path includes deliberately rejected requests,
retries, administration and recovery checks. Five calls per short domain session are
within the proposed 10–15 call target in this fixture, while its multi-candidate response
payload and unresolved follow-up show why evidence and investigation quality must remain
part of the comparison. The counts do not include browser calls. No tokenizer was used.
The standalone [workflow report](SIMPLIFIED_MCP_WORKFLOW.md) documents the earlier
comparison method and its non-equivalent observation payload limits.

## Release candidate and limits

The final local suite passed 302 tests in 112.48 seconds on Linux CPython 3.12.14 with 88%
overall statement coverage. Adaptive ranker coverage rose from the prior 82% to 100% (107
statements). Ruff, format, strict Mypy (34 source files), template, release metadata,
596-path collision, package-resource, catalog/rule/skill/knowledge validators and offline
evaluations passed. `uv sync --locked` passed; generic skill installation and repeat
upgrade both passed against a disposable `/tmp` destination. Legacy skill migration,
backup rollback, and previous session-schema migration plus invalid/future-store preservation
have regression coverage in the full suite.

The Linux wheel (367,754 bytes) and sdist (225,410 bytes) passed archive validation and
outside-checkout smoke. Both installed 868,894 bytes of code/resources, built the index,
passed doctor and MCP startup/handshake, and passed `uv tool install` and `uvx`; startup,
index and doctor timings are recorded in the checkpoint. Hosted checks passed on final
implementation head `76c15f3`: Python 3.12/3.13/3.14 in [run 47827955012](https://github.com/DouglasScholl/BugAtlas/actions/runs/47827955012), Windows/Linux/macOS package install in [run 47827955091](https://github.com/DouglasScholl/BugAtlas/actions/runs/47827955091), and template/evidence checks in [run 47828098573](https://github.com/DouglasScholl/BugAtlas/actions/runs/47828098573). A first evidence attempt failed only because the PR title lacked the required scope; the title was fixed and the final run passed.

Private [PR #23](https://github.com/DouglasScholl/BugAtlas/pull/23) merged to `main` at
`732afea33abf9b6b4a578e01b429e317295b2271`; its final head `fa9d538` passed the Python
3.12/3.13/3.14, Windows/Linux/macOS distribution and template/evidence checks. GitHub
reports no submitted review and an empty review decision; independent human review remains
a governance follow-up. The behavioral report is unreviewed, catalog and authored
evaluation labels still need semantic review, and browser visibility root cause remains
unresolved. No pilot, formal benchmark, package publication or Phase 09.4.7 work occurred.

See [the task record](agents/TASKS.md#task-020--integration-and-validation),
[the checkpoint](agents/CHECKPOINTS.md#task-020--integration-validation), and [the pilot
protocol](THIRD_PILOT.md).
