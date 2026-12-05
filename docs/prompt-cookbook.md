# Prompt Cookbook

Copy a prompt and fill in every bracket before browser testing. Only use a target you are allowed to test. Use synthetic data, name permitted operations and exclusions, and pause when a side effect or scope boundary is unclear. Prompts ask the agent to orchestrate BugAtlas and browser tools as needed; you do not need to call MCP tools one by one.

## Beginner prompts

### 1. Start a complete exploratory session

> Activate the `exploratory-testing` skill. Explore **[module/workflow]** on **[authorized test URL and environment]**. I authorize **[operations]** using **[synthetic test account/record]**. Do not use production, real customer data, destructive actions, messages to real people, or payment systems. Stop after **[time/interactions]**, if you leave that environment, or if an action may affect real data. Use BugAtlas to retrieve relevant patterns and generate a few hypotheses, investigate them with Playwright against clear product oracles, keep sanitized evidence references, review coverage gaps, and prepare a report. Ask me before expanding scope.

### 2. Test one application module

> On **[authorized environment]**, test only **[module]** for **[objective]**. Use **[controlled data]** and allow only **[operations]**. Exclude **[explicit exclusions]**. Map the key states and rules, use relevant BugAtlas patterns, investigate the highest-value hypotheses, and summarize passed, suspected, confirmed, and untested areas. Stop after **[budget]**.

### 3. Investigate a suspected bug

> Investigate this symptom in **[authorized test environment]**: **[symptom]**. You may use **[specific synthetic record and allowed operations]**. Do not repeat an action that could cause irreversible effects. Find an applicable oracle, compare expected and observed behavior, capture sanitized evidence, and classify it as confirmed, suspected, inconclusive, or not reproduced. Do not claim confirmation without evidence.

### 4. Review exploratory coverage

> Review session **[session ID]**. Read the latest checkpoint first, then inspect coverage and recommendations. Identify important gaps across states, boundaries, transitions, feature interactions, and persistence. Keep the existing charter fixed, label excluded or blocked areas, and recommend only in-scope next steps. Do not interact with the application until I approve the next action.

### 5. Continue a session

> Resume BugAtlas session **[session ID]**. Read the current checkpoint and revision before acting. Confirm its target, scope, exclusions, budget, and active investigations. Use only that authorization. Reconcile any newer activity, continue with a fresh request ID at the current revision, and stop if the target or permissions differ from the charter.

### 6. Generate a final QA report

> Prepare the final report for session **[session ID]** from its recorded evidence. Separate confirmed defects, suspicions, passed investigations, and unknowns. Include the scope, environment, oracle, sanitized evidence handles, coverage gaps, limits, and stop reason. Do not add findings that are absent from the session record. Ask me to review before sharing.

### 7. Time-box an exploratory session

> Run a **[15]-minute** exploratory session on **[module]** at **[authorized test URL]**. Use only **[synthetic account/record]** and **[allowed operations]**; exclude **[actions/data]**. Spend the first part mapping context, then retrieve patterns and generate at most **[3]** hypotheses. Leave time for evidence, coverage review, and a concise report. Stop at the time limit or earlier on scope uncertainty.

## Advanced QA prompts

### 8. Investigate non-obvious functional defects

> Activate `exploratory-testing`, `context-analysis`, and `edge-case-analysis` as useful. For **[authorized module and build]**, build a compact state/dependency map and distinguish observed, specified, and inferred facts. Use BugAtlas contextual retrieval and hypothesis generation to identify high-impact, non-obvious combinations across **[roles/states/boundaries/interactions]**. Investigate only cases with a defensible oracle and authorized setup. Budget **[N]** interactions and **[time]**. Keep one variable controlled per comparison, record each observation, check durable reads where permitted, and review uncovered dimensions before reporting. Do not broaden scope or use live customer data.

### 9. Test business rules and workflows

> Explore **[named workflow]** in **[authorized environment]** against these supplied business rules: **[rules/source]**. Use controlled records **[aliases]** and permit **[create/update/read/etc.]** only. Do not delete data, trigger real notifications, or submit real payments. Map valid transitions and denied transitions, retrieve BugAtlas knowledge about workflow and rule interactions, and select a small set of discriminating comparisons. Capture the rule source as the oracle, distinguish an application rule from an assumption, and report untested transitions and data cleanup needs.

### 10. Time-boxed session with an explicit coverage gate

> Lead a **[30]-minute** session for **[module]** at **[authorized host/build]**. Fixed scope: **[roles, components, operations, conditions]**. Exclusions: **[explicit list]**. Data: **[synthetic fixture aliases]**. Budget: **[N]** browser interactions and no more than **[M]** hypotheses. Use BugAtlas search and generation, diversify hypotheses, and execute with Playwright only when an oracle and safe setup are available. Reserve the final **[5] minutes** for session coverage and report. Stop earlier on any permission uncertainty, environment change, or risky side effect.

### 11. Compare a suspected defect across a controlled condition

> In **[authorized test system]**, investigate whether **[suspected behavior]** changes when **[one condition]** changes. Use two synthetic records or a reversible fixture as authorized; hold other fields constant. Do not alter global configuration or test unrelated users. Use BugAtlas for candidate failure mechanisms, then compare both outcomes against **[oracle source]**. Record versions, actions, completion points, sanitized evidence, alternative explanations, repeatability, and confidence. Keep the conclusion at suspected or inconclusive if the oracle or evidence is incomplete.

For the full workflow and responsibilities, see [Getting Started](getting-started.md). MCP calls should use the live tool schema exposed by the selected host.
