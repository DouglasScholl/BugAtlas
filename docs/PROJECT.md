# Project

BugAtlas provides portable testing knowledge to AI agents doing exploratory software testing. The project is intended for QA engineers, developers and teams using agent-driven browser automation against applications they are authorized to test.

Agents can execute obvious scenarios but often lack repeatable ways to investigate unusual state sequences, policy combinations and other contextual edges. BugAtlas will supply structured defect patterns, test heuristics and session context so an agent can select hypotheses and record evidence. Playwright MCP can carry out the browser actions the agent chooses.

## Scope and success

- **Phase 01** delivers a private GitHub repository based on the multi-agent template, architecture and contributor documentation, an installable Python package, a locked development environment, local quality checks and CI.
- **Phase 02** defines the taxonomy, versioned defect patterns and heuristics, and the local validation and statistics workflow.
- **Later phases** add context and retrieval, the MCP and Agent Skills surfaces, heuristic generation, sessions and coverage, evidence reporting and reproducible benchmarks.
- **Evaluation** will compare observed functional defect discovery and evidence quality with a baseline agent on the same authorized fixture, using a documented setup and budget. See the [roadmap](ROADMAP.md) for delivery order.
- **System boundary** keeps reasoning with the AI agent, testing knowledge with BugAtlas and browser interaction with Playwright MCP. Core BugAtlas features will run locally without external AI service credentials. See the [architecture](ARCHITECTURE.md).
