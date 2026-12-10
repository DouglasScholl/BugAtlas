# Experimental method and isolation

## Arms

All three arms use the same Playwright MCP server and the same current task, application
revision, initial dataset, role, authorized operations, browser setup, call budget and
reporting instructions.

| Arm | Configuration | BugAtlas MCP availability |
| --- | --- | --- |
| A — Control | Playwright MCP only | Absent |
| B — Skills Only | Playwright MCP and the unchanged BugAtlas Agent Skills | Absent |
| C — Full BugAtlas | Playwright MCP, BugAtlas MCP and the same Agent Skills as B | Present |

Where the selected Playwright MCP version and host support network summaries/details and
console messages, expose the same tools and schemas to A, B and C. Record any unavailable
capability and keep it unavailable in every arm. Count each technical inspection invocation
as a browser tool call under the existing 120-call ceiling, including rejected, failed and
timed-out calls. Only the declared BugAtlas MCP and Agent Skills availability differs between
arms.

Route the pinned Playwright MCP STDIO endpoint in every arm through the independent
[browser accounting proxy](../browser_accounting/README.md). Reconcile each append-only
artifact before using its physical invocation total; an incomplete or invalid artifact
cannot supply a denominator. The proxy counts only `tools/call` requests that reach its
boundary, once each. Host-side rejections before that boundary are outside observation;
do not claim they were measured. Keep host counter totals distinct from BugAtlas MCP
telemetry and agent reports. The proxy does not enforce the 120-call ceiling or change
the protocol's thresholds, invalidation rules or adjudication requirements.

Arm B must launch and complete its session without a BugAtlas MCP connection. Do not
edit the skills to hide or replace missing services. Record unavailable functions in
the run record and agent report when material: catalog retrieval and domain knowledge;
MCP candidate generation and adaptive planning; persistent BugAtlas sessions,
investigation status and checkpoint/recovery; BugAtlas coverage accounting; and
structured MCP finding registration. The skills remain available as written and can
describe manual fallbacks. Evaluate the behavior under that real limitation.

## Matched conditions and scope

Pin and record model name/version, reasoning effort, host and agent client/version for
every block. Also pin the application revision, disposable initial dataset revision,
account roles, allowed synthetic operations, browser configuration, Playwright MCP
version, BugAtlas MCP and catalog taxonomy/content versions where used, Agent Skills
revision and all available tool versions. Each execution starts from a fresh isolated agent session and a reset
application snapshot. Do not expose one run's report or findings to a later run.

Use identical exploration objectives, task instructions and reporting requirements
across the arms. Only the arm's declared tool/skill availability differs. Authorize
ordinary synthetic state changes (for example, creating or editing disposable records)
in advance and only within the named test environment and roles. Exclude external or
irreversible effects unless separately scoped and approved by the environment owner.

Cap browser tool calls at 120 per run. Count every attempted browser tool call,
including rejected calls, retries and calls that return errors. BugAtlas calls have a
separate count and do not consume the browser-call allowance. Stop browser interaction
at the cap and report unfinished work. The protocol's cap is a hard ceiling, not a
target.

## Blocks, order and repetitions

Use matched blocks: each block contains one run of A, B and C against the same frozen
application/data/task setup, with a fresh session and reset state for each run.
Randomize the order of the three arms independently within every block using a recorded
seed and a reproducible pseudorandom procedure. Store the resulting full order and each
run's position before execution. Do not choose order based on earlier outcomes.

The standalone operator tool implements this existing requirement as
`sha256-arm-ranking-v1`: for each block it sorts A/B/C by SHA-256 of the algorithm
version, recorded seed, block ID and arm. The versioned schedule record preserves the
seed and full order. This pins the randomization procedure; it does not change blocks,
arms, repetitions or comparison rules.

Initially plan five blocks (five executions per arm). This is a small preliminary
descriptive sample, not a statistical power calculation or evidence of general
effectiveness. Report every run and the matched arm differences; do not hide variation
behind an arm-level average. Any later change to sample size or stopping rules must be
dated and frozen before examining outcomes.

The third exploratory pilot remains a separate readiness activity. It is not a formal
block, cannot be pooled with formal runs and cannot be used to tune prompts after formal
execution begins. If its task, environment or configuration overlaps, disclose that
history to reviewers while keeping its result rows separate.

## Repeatability and invalid runs

Before each block, record immutable revisions or digests for the protocol, task prompt,
application, initial data, arm configuration and tools. Keep model sampling controls
fixed where exposed. Record timestamps in ISO 8601 with UTC offset. Preserve a sanitized
execution trace sufficient to recount tool calls and reconstruct the order.

Mark a run invalid only for a predeclared condition that breaks comparability or
integrity, such as the wrong application/data revision, wrong arm tools, leaked
evaluator information, reused non-fresh session, unauthorized change, broken reset,
unrecoverable telemetry corruption, or exceeding the call cap. Record reason and
evidence. An over-budget run must retain its measured call count, be marked invalid, and
include the `browser_call_limit_exceeded` invalid reason code. A poor result, a zero-defect
result, a tool rejection, an agent stopping early, or a difficult task is not by itself
grounds for invalidation. Keep failed and invalid runs visible; do not silently replace
them. A replacement must use a new run ID, repeat
the complete matched block when the block setup was compromised, and retain the original
record.

Incomplete runs that have usable partial evidence remain incomplete, not invalid. Keep
their findings and reports, but exclude them from complete-run paired comparisons and
show their counts separately. Failed setup with no agent execution remains a failed run.
For any metric without sufficient data, record an unavailable/not-applicable state and
the reason; never substitute zero. Include all randomized runs in the flow diagram and
missing-data summary.

## Skills-only capability verification

Before a formal block, verify that B's agent host starts with Playwright MCP and the
BugAtlas skills but no BugAtlas MCP endpoint, credentials or session store. Confirm the
agent cannot reach an MCP proxy through the host. Record the visible tool inventory and
versions. A tool inventory check validates configuration, not agent behavior. Keep the
skill package revision identical in B and C.

## Access boundary

Give agents only the task, authorized scope, user role, environment entry point and
reporting requirements. Agents must not see solutions, seeded defect triggers, prior
findings, application source, evaluator records, other arms' outputs or post-run
adjudication. Keep raw reports in a restricted execution store. Keep the ground-truth
store, reviewer materials, adjudication workspace and validated results in separate
restricted locations. The local P2 collection command creates a directory layout and
restrictive Unix modes; those are logical separation, not proof of independent access
control. Before any real trial, an owner must configure and record actual access rules,
owners, retention and backup policy for each boundary. Ground truth must not be mounted
or copied into BugAtlas runtime storage, installed packages, skill references, CI
artifacts or any agent-accessible workspace. Only the later analysis stage may join
de-identified results to frozen ground truth.

The task prompt should be authored independently from evaluator labels. It must not
hint at the number, type or location of seeded defects. Use only fictional examples in
this repository. Do not inspect any external application's source, challenge
definitions, solutions or ground truth while preparing these contracts.

## Known limitations and methodological risks

- Five matched blocks are too few for a statistical power claim and may produce unstable
  medians or large matched differences from one run. Treat the first comparison as
  descriptive and show all observations.
- A fixed model/version does not make agent behavior deterministic. Sampling controls,
  host load, network conditions and application timing can still vary; record them and
  avoid broad claims from one model or host.
- Equal browser-call caps do not guarantee equal interaction effort or information.
  Tool calls can differ in payload, rejection, latency and what the browser exposes.
  Report rejected calls and evidence quality alongside raw counts.
- BugAtlas tools add a separate interaction channel in C. Equal browser limits do not
  equalize total tool effort; report BugAtlas calls separately and describe any
  administrative overhead.
- Skills Only deliberately lacks MCP retrieval, persistence, planning and coverage
  accounting. This is the tested condition; it may affect quality and session recovery.
  Keep the Agent Skills unchanged so the comparison measures their actual fallback.
- The eligible known-defect set can be incomplete, and requirements may not provide a
  decisive oracle for every behavior. Freeze provenance and criteria, preserve
  inconclusive outcomes, and report known-defect recall as conditional on that eligible
  set.
- Blinding can fail when phrasing, tool traces or session metadata reveal an arm. Record
  blinding success for each adjudication and retain reviewer disagreements.
- Novel-defect identity and duplicate grouping require judgment. Different reports may
  describe one mechanism, while similar symptoms can arise from separate defects.
  Preserve evidence, reviewer rationales and explicit primary/duplicate links.
- A token counter may be absent or differ across clients. Report measured sources only;
  missing tokens limit cost comparisons.
- Resetting initial data and transient application state may be imperfect. Capture
  revisions/digests, validate resets, and invalidate a block when a reset failure
  changes its shared starting condition.
- A defect-per-call rate is a narrow efficiency measure. It does not represent product
  coverage, severity, user impact or overall QA quality. Registered test opportunities
  are not total application coverage.

Revisit these risks after methodology review and before any separately authorized
execution plan. Do not resolve them by changing the formal conditions after looking at
outcomes.
