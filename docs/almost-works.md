# Almost Works Demonstration

[Almost Works](https://github.com/DouglasScholl/almost-works) is a separate private repository containing a fictional commerce application for functional and exploratory testing practice. It is the recommended BugAtlas demonstration target for collaborators who have access to both repositories. The two projects stay independent: do not copy Almost Works source, dependencies, databases, or container images into BugAtlas.

## Safety and evaluation boundary

Use **Blind Mode**, which is the default documented by Almost Works. Keep its source checkout, logs, configuration, internal challenge definitions, and evaluator materials away from the testing agent. Do not switch to Challenge Mode during a blind evaluation. Only provide the user-facing local URL and an operator-provided test account. Do not publish or paste hidden solutions into a prompt. The application is fictional, with simulated checkout; never enter real personal or payment information.

The separate application repository README and [installation guide](https://github.com/DouglasScholl/almost-works/blob/main/docs/INSTALLATION.md) are the source of truth for its current setup. Access to that repository is required.

## Install and launch Almost Works

Its documented requirements are Git access, Docker Engine with Docker Compose v2, and a free local port (3000 by default). From a terminal:

```sh
git clone https://github.com/DouglasScholl/almost-works.git
cd almost-works
cp .env.example .env
docker compose up --build --wait
```

Open `http://localhost:3000` and confirm `http://localhost:3000/api/health` is ready. The checked-in environment example selects Blind Mode and binds locally. Do not expose the port to a public network.

If demo accounts are needed, an operator should follow the Almost Works installation guide and choose a synthetic password locally through `DEMO_PASSWORD`. The repository creates accounts only when seeded; no shared default password exists. Use the operator-set password and never put it in BugAtlas session notes or AI prompts. On macOS/Linux, the source guide uses `read -s` before `docker compose exec`; on Windows, it documents PowerShell `Read-Host -AsSecureString`.

To make a repeatable local run, record the Almost Works commit or release, Docker/Compose versions, mode (`blind`), selected `WEB_PORT`, chosen demo role, and the seed state. Use dedicated synthetic accounts. Do not use the reset procedure unless the environment is disposable and the operator intentionally approves losing its local data; the app's reset removes local accounts and activity.

## Connect BugAtlas and Playwright

Install BugAtlas from its private checkout using [How to Install](SOURCE_CHECKOUT.md). Configure the BugAtlas and Playwright MCP servers in the client, then verify their tool lists. Start both from the selected agent host. Navigate Playwright only to `http://localhost:3000` after the human confirms the local target. Ask the agent to use the BugAtlas skills and tools with an explicit module, budget, synthetic data, and exclusions.

Example prompt:

> Use `exploratory-testing` for the local Almost Works Blind Mode instance at `http://localhost:3000`. I authorize functional exploration of **[storefront search and cart]** using synthetic demo account **[role only; do not record its password]** and the application's fictional catalog. You may search, add/remove products from the cart, and inspect the resulting totals. Do not use Challenge Mode, inspect source or hidden files, inspect logs or environment settings, submit a checkout, contact anyone, or test outside the local app. Stop after 15 minutes or 12 browser interactions. Use BugAtlas to retrieve relevant patterns and generate a few hypotheses; test only against visible product behavior and documented user-facing rules. Record sanitized observations, review coverage, and prepare a report without claiming unsupported defects.

Replace the example scope with the specific operations you personally authorize. Some workflows can save server-side state. Ask before checkout or any other operation with a persistent side effect.

## Review findings without revealing answers

Use the BugAtlas report to review observed behavior, expected-versus-actual comparisons, evidence handles, confidence, and remaining coverage. Have the operator independently review findings. Do not compare the agent's report against evaluator ground truth until blind testing is complete and the evaluator authorizes that step. The BugAtlas repository does not include Almost Works challenge answers or app artifacts.

Stop the app with `docker compose down`. For configuration issues, port changes, account seeding, data reset, or startup failures, use the Almost Works [installation troubleshooting section](https://github.com/DouglasScholl/almost-works/blob/main/docs/INSTALLATION.md#troubleshooting).
