# GitHub repository settings for Phase 09.2

> **Historical record (Phase 09.2).** The settings and the statement about PR #11 below are a snapshot, not the current state, and the checks named here do not run while GitHub Actions is disabled. The review, integration and evidence rules are in the [merge policy](../CONTRIBUTING.md#merge-policy); verify live settings before relying on this page.

The repository was confirmed `PRIVATE` on 2026-12-04. Do not change its visibility.

The connected GitHub integration returned HTTP 403 (`Resource not accessible by integration`) for the repository metadata update. Description and topics remain unchanged until a repository owner applies them in GitHub settings.

## Description

Open **Settings → General → About → Edit** and set the description to:

> An open-source knowledge engine for AI-powered exploratory software testing.

## Topics

In the **About** panel, choose **Edit topics** and add:

`quality-assurance`, `exploratory-testing`, `software-testing`, `ai-agents`, `agent-skills`, `mcp`, `playwright`, `test-automation`, `knowledge-engineering`, `python`.

## Social preview

In **Settings → General → Social preview**, upload [`assets/brand/github-social-preview.png`](../assets/brand/github-social-preview.png) (1280 × 640). The local asset is prepared; GitHub has no metadata write path available through the connected integration in this environment.

## Already present in the repository

The repository already contains GitHub issue forms for defect reports, feature proposals, and project tasks; a pull request template; `SECURITY.md`; `CONTRIBUTING.md`; `CODE_OF_CONDUCT.md`; and the MIT `LICENSE`. The Phase 09.2 change adds a knowledge contribution form. Repository privacy was rechecked after the attempted metadata update and remains private.

## Branch safeguards

GitHub reports `main` as unprotected (`protected: false`). An attempt to read the full protection configuration returned HTTP 403. Do not merge PR #11 until the repository owner confirms the required safeguards. In **Settings → Branches → Branch protection rules**, add a rule for `main` with:

- Require pull requests before merging and at least one approval from an authorized independent reviewer.
- Dismiss stale approvals when new commits are pushed and require approval of the latest push where available.
- Require all conversations to be resolved before merging.
- Require the current checks: Python 3.12, Python 3.13, Python 3.14, Estrutura do template, and Evidências da pull request.
- Block force pushes and deletions; apply the rule to administrators.

Confirm the rule applies to `main` and that all named checks are available before enabling the merge workflow. This task has not changed branch protection.
