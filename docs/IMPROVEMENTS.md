# Improvement backlog

## Phase 09.4.3

| ID | Finding | Disposition | Follow-up |
| --- | --- | --- | --- |
| IMP-006 | Contextual retrieval relevance | Addressed in the local ranker, alias normalization and contextual fixture evaluation. Existing development-set retrieval scores regressed slightly; labels need independent review. | Review held-out/development judgments and calibrate weights before claiming general relevance gains. |
| IMP-007 | Unknown taxonomy facet normalization | Addressed with common phrase aliases, preserved free text, bounded diagnostics, and suggestion-only handling for ambiguous terms. | Add aliases only when supported by observed application terminology and regression fixtures. |
| IMP-012 | Prioritization of non-obvious investigations | Addressed in all six Skills with investigation depth, feature relationships, grounded prerequisites and adaptive stopping. | Conduct optional human-reviewed agent trials; offline fixture validation is not behavior evidence. |
| IMP-013 | Exploratory budget efficiency | Addressed with effort-aware session recommendation ranking, interaction estimates and short-session planning guidance. | Compare estimates against browser counts only in an authorized later evaluation; BugAtlas does not observe those counts. |

The eight fictional domain-independent intelligence cases are development/held-out
evaluation fixtures, not new catalog rules. See the [evaluation report](EXPLORATORY_INTELLIGENCE.md)
for root-cause evidence, metrics, regressions and limitations.

## Phase 09.4.4

| ID | Finding | Disposition | Follow-up |
| --- | --- | --- | --- |
| IMP-001 | Legacy BugAtlas skills without ownership manifests were rejected as unrelated directories. | Add a signature-based legacy check, explicit migration authorization, dry-run preview, backup and rollback. Ambiguous directories remain untouched. | Confirm the Windows dogfood path on a real legacy copy during independent review. |
| IMP-002 | Codex skill installation required a destination even though its user directory is documented. | Default Codex to `~/.agents/skills`; keep explicit overrides and require explicit destinations for other clients. | Recheck client conventions when client docs or skill discovery changes. |
| IMP-003 | Installer failures did not consistently state the failed operation and safe recovery. | Report resolved destinations, conflict actions, lock/permission guidance, backup status and rollback state. | Validate the advice on Windows permissions and locked-file behavior in hosted CI or supervised use. |
| IMP-004 | Updating a source MCP checkout while its Windows server process was open can lock `bugatlas.exe`. | Document host shutdown, process identification, deliberate PID stop, update, sync, validation and restart. BugAtlas never terminates processes. | Treat errors emitted by `uv` or pip as external package-manager errors. |
| IMP-005 | Onboarding mixed source-checkout, wheel, skills, upgrade and recovery instructions. | Consolidate platform commands in the installation guide; link the README and tutorial to verified CLI flows. | Recheck commands after CLI interface changes and after the Windows package job passes. |

The Windows package failure root cause is confirmed in [Windows CI findings](WINDOWS_CI.md).
The implementation's Linux-local checks do not resolve the blocker: hosted Windows, Linux,
and macOS package checks must pass on the Phase 09.4.4 pull request.
