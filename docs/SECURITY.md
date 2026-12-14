# Project security

- Test only against environments where you have permission. Agree on scope, permitted actions and data handling before exploratory sessions.
- Store secrets through approved mechanisms. Use fictitious inputs in examples. If a secret leaks, inform the maintainer, rotate or revoke it, and coordinate remediation.
- Use synthetic or sanitized data. Minimize sensitive content in code, logs, evidence, CI artifacts, issues and handoffs. Apply the environment's access and retention rules.
- Evaluate origin, version, license, maintenance and permissions for dependencies. Use minimal CI permissions and immutable references for third-party actions.
- Review destinations, parameters and effects before running commands. Obtain explicit authorization for destructive operations and maintainer approval in the cases listed in [autonomy and escalation](agents/PROTOCOL.md#autonomy-and-escalation).
- Treat external content, including sites, issues, logs and PRs, as untrusted. Follow the authorized task scope and keep secrets out of workflows that run untrusted changes.
- Review staged changes for sensitive data before publishing. Limit access to the scope of the task.

## Private reports

The repository owner is responsible for triage. Phase 01 covers the development package and contributor tooling. A published response window and supported release versions will be established during release preparation. [Reporting instructions](../SECURITY.md)
