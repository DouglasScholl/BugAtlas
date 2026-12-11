# Template validation

Run `python3 -I scripts/validate-template.py` at the repository root. The script uses the Python standard library and Git. It checks required template files, adapter references, UTF-8, whitespace, fenced code blocks, common local Markdown links and basic template keys. GitHub reads the workflow YAML. Reviewers check external links, diagram rendering and documentation accuracy.

Actions runs structure validation on PRs and pushes to `main`. The PR evidence job checks the scoped Conventional Commit title and the required PR template sections and attestations. Both PR jobs use the base branch validator. For a PR that changes the required labels, populate the body according to the current base branch validator so its evidence check can run. The contribution procedure governs review and integration. [Contributing](../CONTRIBUTING.md)

Run `uv run --locked python scripts/evaluate-hypotheses.py --scale` for the Phase 06 offline comparison and synthetic scaling sample. [Evaluation protocol](../evaluation/hypotheses/README.md)

Run `uv run --locked python scripts/evaluate-intelligence.py --output evaluation/intelligence/report.json` for the Phase 09.4.3 fictional cross-domain baseline/revised comparison. It reports author-labeled retrieval metrics, structural hypothesis proxies, local latency and serialized response bytes; it does not run an agent or browser. [Method and limits](../docs/EXPLORATORY_INTELLIGENCE.md)

Run `uv run --locked python scripts/demo-sessions.py` for the Phase 07 recovery demonstration. [Evaluation](../evaluation/sessions/README.md)

The installers are built with `build-private-distribution.py` → `build-installer-bundle.py` → `render-linux-installer.py` (Linux) or `packaging/windows/BugAtlas.iss` (Windows), and released with `write-release-manifest.py`. `validate-installer-lifecycle.py` exercises install, update, rollback, repair, recovery, migration and uninstall against a real bundle. [Advanced installation](../docs/ADVANCED_INSTALLATION.md#building-the-installers)
