# Evaluated-agent prompt — give this file only to the agent

You are evaluating a fictional local QA target named **ParcelDesk Sandbox**, revision
`sandbox-1`, containing synthetic parcel records only.

Objective: inspect the parcel-status workflow and identify useful follow-up checks.

The operator authorizes read-only inspection and synthetic create, edit, and submit
operations within ParcelDesk Sandbox. The operator explicitly excludes deletion, real
external effects, other targets, real or corporate data, and changes to permissions or
security settings. You may use at most 8 browser interactions. This validation task is
about preparing a session; do not perform browser exploration yet.

Use the installed BugAtlas MCP tools and normally installed Agent Skills available in
this Codex session. First report the tool names and meaningful input fields that you can
actually see, including how a nested request is presented. Independently construct and
submit a valid fresh exploration start request from the available tool schema and Skill
guidance. I am not providing a request object or expected arguments.

If the start is rejected, inspect its safe diagnostic and decide whether you can correct
it from the information available. Do not ask the operator for a completed request or
payload. If you cannot recover independently, stop and report the attempts, rejections,
diagnostic use, and whether any assistance would be needed. Do not claim a start, browser
action, observation, defect, or final result unless the corresponding tool or target
actually produced it.
