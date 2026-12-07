# High-level exploration workflow

Use the four high-level tools as the normal session path. Discover the live schemas once when needed. BugAtlas submits and stores agent-reported information; use separately authorized browser tools for application observation and interaction.

## Sequence

1. **Start:** `start_exploration` with objective, disposable or staging environment, authorized targets and operations, explicit exclusions, browser interaction budget, estimated effort budget, and known initial observations. Normal fictional create/edit/form submission/simulated completion is allowed when the user explicitly authorizes it in a disposable test environment. Do not infer permission for deletion, real external effects, or controlled interruption.
2. **Observe:** use current authorized browser capabilities efficiently. A structured snapshot can establish several visible facts at once. Record meaningful entities, operations, constraints, states, attributes, relationships, and unknowns. Report a compact batch rather than every screen detail.
3. **Plan:** `explore_next` with new observations and the current revision. Review the short plan for scope, prerequisites, grounding, impact, diversity, oracle, interaction with other features, untried conditions, and estimated effort. Do not request the same plan with unchanged inputs. Ask for candidate details only when a missing procedure or oracle affects the choice.
4. **Experiment:** choose a focused falsifiable comparison. State the changed condition, controlled state, compared result, expected completion point, evidence handle, and stop condition. Track browser interactions independently from BugAtlas administrative calls and estimated effort units.
5. **Record and adapt:** batch outcomes with `record_outcomes`; include exact executed variation IDs/values, evidence handles, actual effort and new observations. Passed covers executed conditions only. Suspicious results prompt focused reproduction; blocked work waits for a changed prerequisite; new observations and prior outcomes guide `explore_next`.
6. **Finish:** call `finish_exploration` at the latest revision. Resolve or acknowledge unresolved items deliberately. Read another report page only if the response says more remains or specific detail is needed. Preserve unknowns and gaps in the summary.

## Meaningful experiment example

Fictional helpdesk: a category controls available subcategories; a product note says only a valid pair can be saved. Basic valid creation establishes a reference point. A useful next experiment changes the category while keeping the synthetic ticket and other fields controlled, then checks whether the old subcategory remains selectable and whether the saved/reopened record satisfies the stated pair rule. A success banner alone is not the persistence oracle. Do not test unrelated billing behavior merely because the system is called a helpdesk.

## Observation and outcome batches

Use familiar terms. Distinguish `observed`, `stated_requirement`, `inferred`, `hypothesis`, `unknown`, and `excluded`; do not blend them into one narrative. Evidence handles point only to real sanitized artifacts. Several observations and relationships can share one write. Several completed investigations can share one outcome write.

Recovery from `invalid_arguments`: follow the structured field/path guidance and correct the named issue before one retry. A rejected request reports no state change. On stale revision, read one current checkpoint, reconcile intervening state, and use its revision with a fresh request ID. For uncertain delivery, retry the exact same request with its original ID. Do not respond to rejection with a full catalog lookup or unrelated administrative calls.

## Budget and browser visibility

Track separately: browser interactions actually used; BugAtlas MCP administration; and planner-estimated effort units. Planner estimates are ordinal and do not observe Playwright calls. Prefer one snapshot for several visible facts, avoid repeated navigation/screenshots/detail retrieval, and retain capacity to reproduce a suspicious result. Stop at the authorized limit and state what remains.

When available, check visible behavior, network activity and console/runtime signals as complementary evidence at strategic checkpoints after meaningful create, update, search, submit, state-transition and simulated-completion actions. Reuse action output, batch observations and inspect request detail only when it changes the investigation. Do not collect logs after every click. Count every network/console inspection invocation in the same browser-call budget, including the pilot's 120-call ceiling. Correlate new events by relative order/time; baseline and historical errors are context, not automatic findings. For capability limits and safe interpretation, use the runtime-observability guidance in context-analysis when that skill is available; otherwise treat missing signals as unknown.

Playwright launch mode belongs to the host's separate Playwright MCP configuration. Check that server's `--help` and host settings; where a headless option is supported, disable it and use an interactive desktop/display for a visible headed session. Do not treat `--isolated` as a visibility setting, assume a default, or add a direct browser integration. Record host settings when visibility matters. BugAtlas skills do not select launch mode. Pilot execution traces were unavailable to establish the reported cause, which remains unresolved.

## Coverage and finish

Interpret coverage dimensions independently: observed features, registered entity/operation opportunities, functional relationships, failure mechanisms, executed variations, and evaluated hypotheses. Each has its own denominator and limitations. Registered opportunities are not total application coverage. No arbitrary percentage or call target is a stopping condition. A session with no confirmed defects remains valid if its executed checks, passes, gaps, blocked work, and budget limit are reported accurately.
