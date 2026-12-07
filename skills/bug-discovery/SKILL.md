---
name: bug-discovery
description: Choose grounded, diverse functional investigations from application observations, relationships, and BugAtlas recommendations. Use when deciding what to test next.
---

# Bug discovery

Select what could reveal a meaningful defect. For a known symptom needing validation, use `bug-investigation`; for an unrelated request, skip this skill.

1. Start from the authorized scope and current observations. Prefer `explore_next` in the high-level workflow over separate catalog queries or standalone hypothesis calls.
2. Evaluate recommendations for contextual grounding, functional impact, investigative diversity, a usable oracle, cross-feature relevance, unexplored conditions, and reasonable effort. Scores rank candidates; they are not defect probabilities.
3. Choose a small set that answers distinct questions. Define the changed condition or operation, controlled state, comparison, expected completion point, evidence, and authorization before execution.
4. If no candidate is ready, use returned context-discovery suggestions or formulate a grounded agent-defined investigation through supported contracts. Do not invent application behavior or repeat an unchanged request to solicit different hypotheses.
5. Adapt priorities after outcomes and observations. Reuse prior retrieval when context is unchanged; request detail only when it changes the decision. Record only knowledge IDs actually used.

Load [candidate selection](references/candidate-selection.md) for ranking, fallback, and concise examples. Recommendations are leads; only an applicable oracle and observed evidence support a defect finding.

Newly observed network or console errors can focus the next authorized investigation, but do not establish a defect or root cause alone. Check whether the signal is new, action-related and relevant to a functional oracle before selecting a reproduction.
