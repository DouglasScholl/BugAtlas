"""Compact, redacted diagnostics shared by MCP tool adapters."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from typing import Any

from mcp.types import TextContent
from pydantic import ValidationError

from .sessions.models import SanitizedTextError
from .sessions.store import SessionError

_VALIDATION_GUIDANCE: dict[str, tuple[str, str, bool]] = {
    "missing": ("Required field is missing.", "Supply this required field.", True),
    "extra_forbidden": (
        "The field name is not part of this tool's request contract.",
        "Correct the field name or remove the unsupported field.",
        True,
    ),
    "string_type": (
        "The value has the wrong data type.",
        "Supply a string value.",
        True,
    ),
    "int_type": (
        "The value has the wrong data type.",
        "Supply an integer value.",
        True,
    ),
    "float_type": ("The value has the wrong data type.", "Supply a number.", True),
    "bool_type": ("The value has the wrong data type.", "Supply true or false.", True),
    "list_type": (
        "The value has the wrong data type.",
        "Supply a list of values.",
        True,
    ),
    "tuple_type": (
        "The value has the wrong data type.",
        "Supply a list of values.",
        True,
    ),
    "string_pattern_mismatch": (
        "The value does not match the accepted format.",
        "Use a value matching the stated format.",
        True,
    ),
    "string_too_short": (
        "The value is shorter than the accepted minimum.",
        "Add enough content to meet the minimum length.",
        True,
    ),
    "string_too_long": (
        "The value exceeds the accepted maximum length.",
        "Shorten the value to the maximum length.",
        True,
    ),
    "too_short": (
        "The collection has fewer items than allowed.",
        "Add items to meet the minimum count.",
        True,
    ),
    "too_long": (
        "The collection exceeds its item limit.",
        "Reduce the collection to its maximum count.",
        True,
    ),
    "greater_than_equal": (
        "The number is below the accepted minimum.",
        "Increase it to the minimum bound.",
        True,
    ),
    "less_than_equal": (
        "The number exceeds the accepted maximum.",
        "Reduce it to the maximum bound.",
        True,
    ),
    "literal_error": (
        "The value is not an accepted literal.",
        "Use one of the documented literal values.",
        True,
    ),
    "enum": (
        "The value is not an accepted choice.",
        "Use one of the documented choices.",
        True,
    ),
}

ALSO_TARGETS_OPTIONAL = (
    "also_targets is optional: omit it for a normal start. Use it only to copy a "
    "one-target plan to up to seven other targets; never send [] or invent targets."
)

_SANITIZED_DIAGNOSTICS: dict[str, tuple[str, str, str]] = {
    "url": (
        "prohibited_url",
        "URL content is not allowed in this sanitized text field.",
        "Remove the URL. Do not move the address into environment or any other text field.",
    ),
    "credential": (
        "prohibited_credential_like_content",
        "Credential-like content is not allowed in this sanitized text field.",
        "Remove credentials and describe the issue without secret values.",
    ),
    "control": (
        "prohibited_control_character",
        "Control characters are not allowed in this sanitized text field.",
        "Remove control characters and submit plain text.",
    ),
    "multiline": (
        "prohibited_multiline_content",
        "This field accepts single-line text only.",
        "Keep every prohibition and permission. Join the lines with spaces. Do not shorten the statement or drop a clause.",
    ),
}

_DOMAIN_GUIDANCE: dict[str, tuple[str, str, bool | None, bool]] = {
    "authorization_ambiguous": (
        "Restriction meaning is unresolved, so the request was not authorized for execution.",
        "Keep the authorization statement unchanged. Represent each prohibition in scope.excluded_targets, scope.excluded_operations or scope.excluded_conditions and limit each target's operations; then set scope.restriction_resolution to represented_by_structured_scope. Ask the authorizing person when a restriction cannot be represented.",
        False,
        True,
    ),
    "authorization_conflict": (
        "The structured scope both permits and excludes the same item.",
        "Remove the conflicting grant from the plan (always safe); never remove an exclusion to bypass it. Ask the operator only if the grant is needed.",
        True,
        False,
    ),
    "authorization_provenance_missing": (
        "The session has no verifiable saved authorization manifest.",
        "Recover the original authorization details and resolve them explicitly before resuming.",
        False,
        True,
    ),
    "authorization_provenance_altered": (
        "The supplied authorization reference does not match the saved manifest.",
        "Recover the original authorization manifest and resolve the mismatch before resuming.",
        False,
        True,
    ),
    "authorization_unknown_target": (
        "The target is outside the session's authorized scope.",
        "Use one of valid_references: a returned canonical target ID or its exact authorized label. Component names are not targets; obtain explicit authorization before adding a target.",
        False,
        True,
    ),
    "authorization_ambiguous_target": (
        "The target reference matches more than one authorized target.",
        "Use one canonical target ID from valid_references; BugAtlas does not guess between targets.",
        False,
        False,
    ),
    "authorization_prohibited": (
        "The requested operation is explicitly excluded by the session scope.",
        "Keep the exclusion in place and request explicit authorization resolution.",
        False,
        True,
    ),
    "authorization_operation": (
        "The operation is not authorized for this target.",
        "Use an operation from the saved target scope or obtain explicit authorization.",
        False,
        True,
    ),
    "out_of_scope": (
        "The referenced work is outside the saved authorized scope.",
        "Use an in-scope reference or request explicit authorization before expanding scope.",
        False,
        True,
    ),
    "revision_conflict": (
        "The session revision changed since the request was prepared.",
        "Read the current checkpoint, reconcile already committed work, then submit a new intentional request with the current revision and a new request_id.",
        False,
        False,
    ),
    "request_conflict": (
        "This request_id was already used for a different request.",
        "Do not replay changed content with this ID; inspect the current checkpoint and use a new request_id for a new intentional write.",
        False,
        False,
    ),
    "investigation_not_found": (
        "The investigation reference is not registered in this session.",
        "Use the current response's persisted investigation_id, or a candidate marked outcome_eligible=true.",
        False,
        False,
    ),
    "invalid_capability": (
        "Capability status belongs to a feature observation.",
        "Set kind to feature, or omit capability_status if recording an interaction.",
        True,
        False,
    ),
    "observation_confidence_required": (
        "Inferred observations and capabilities require confidence.",
        "Supply low, medium, or high confidence without changing the evidence provenance.",
        True,
        False,
    ),
    "invalid_finding": (
        "The finding does not match the saved outcome, evidence, or oracle provenance.",
        "Read the current investigation details, use saved evidence handles, and copy oracle_source exactly.",
        False,
        False,
    ),
    "invalid_result": (
        "The result conflicts with the saved investigation evidence or outcome constraints.",
        "Use distinct evidence handles already saved for the investigation, keep at most eight total, and stay within the cumulative effort limit.",
        False,
        False,
    ),
    "invalid_scope": (
        "The structured scope is malformed (duplicate rows, limits or labels).",
        "Correct the named plan field and resend; keep every veto.",
        True,
        False,
    ),
    "invalid_term": (
        "A scope term is empty or a wildcard after normalization.",
        "Use a concrete component, operation or condition name; any wording is accepted.",
        True,
        False,
    ),
    "invalid_relationship": (
        "A relationship refers to observations that are not valid for this session request.",
        "Set observation_keys to keys from this submitted batch, or use saved observation_ids from this session.",
        False,
        False,
    ),
    "invalid_relationship_reference": (
        "A relationship refers to observations that are not valid for this session request.",
        "Set observation_keys to keys from this submitted batch, or use saved observation_ids from this session.",
        False,
        False,
    ),
    "session_closed": (
        "The session is terminal and cannot be resumed for new work.",
        "Read the final report; begin a new explicitly authorized session only if further work is approved.",
        False,
        True,
    ),
    "session_inactive": (
        "The session lifecycle does not currently allow this operation.",
        "Read the current status and use a supported lifecycle transition before continuing.",
        False,
        False,
    ),
    "invalid_transition": (
        "The requested lifecycle transition is not valid from the current state.",
        "Read the current checkpoint and choose a transition allowed from that status.",
        False,
        False,
    ),
    "future_revision": (
        "The requested revision is newer than the current session state.",
        "Read the current checkpoint and use its current revision.",
        False,
        False,
    ),
    "observation_not_found": (
        "One or more observation references are not saved in this session.",
        "Use stable observation IDs returned by this session and refresh the checkpoint after restart.",
        False,
        False,
    ),
    "opportunity_not_found": (
        "The requested opportunity is not registered in the current session.",
        "Record an in-scope observation that establishes the opportunity, then read a current checkpoint.",
        False,
        False,
    ),
    "invalid_discovery_evidence": (
        "The cited observations do not establish the exact proposed discovery.",
        "Cite saved observations on one target, component, operation and condition, at least one observed in an executed interaction. valid_references lists the usable cited IDs or attached handles. Omit evidence to reuse the handles attached to those observations.",
        True,
        False,
    ),
    "evidence_surface_mismatch": (
        "An evidence handle is attached only to observations on another target.",
        "Cite evidence that shows this investigation's own surface. valid_references lists handles attached to observations on its target; a new handle attached to no observation is accepted as opaque.",
        False,
        False,
    ),
    "candidate_unknown": (
        "The candidate is not in the current session's shortlist.",
        "Retrieve a current shortlist and use one of its candidate IDs.",
        False,
        False,
    ),
    "candidate_obsolete": (
        "The candidate belongs to an earlier session revision and is no longer available for detail recovery.",
        "Read the current checkpoint and request a fresh shortlist; do not register a duplicate.",
        False,
        False,
    ),
    "candidate_unavailable": (
        "The candidate is not currently eligible for the requested action.",
        "Refresh the shortlist and use a candidate whose lifecycle permits this action.",
        False,
        False,
    ),
    "relationship_evidence_required": (
        "The relationship needs references unless its provenance is explicitly inferred.",
        "Use observation_keys from this batch or same-session observation_ids; inferred relationships need confidence.",
        False,
        False,
    ),
    "relationship_confidence_required": (
        "An inferred relationship needs an explicit confidence value.",
        "Set confidence to low, medium, or high and keep inferred provenance explicit.",
        False,
        False,
    ),
    "invalid_discovery": (
        "The discovery request conflicts with its evidence or request fields.",
        "Use one supported discovery request with saved evidence and the current revision and request_id.",
        False,
        False,
    ),
    "session_limit": (
        "The session has reached its revision or history limit.",
        "Read the latest report and start a follow-up session only with explicit authorization.",
        False,
        False,
    ),
    "budget_exhausted": (
        "The declared session budget is exhausted.",
        "Review completed work and request explicit authorization before starting additional work.",
        False,
        True,
    ),
}


def schema_branch(node: dict[str, Any], part: str) -> dict[str, Any]:
    """Pick the union option that can contain ``part`` (an index or a field)."""
    options: list[dict[str, Any]] = [
        node,
        *node.get("anyOf", ()),
        *node.get("oneOf", ()),
    ]
    for option in options:
        if (
            ("items" in option)
            if part.isdigit()
            else (part in option.get("properties", {}))
        ):
            return option
    return next((item for item in options if "properties" in item), node)


def _path(location: tuple[str | int, ...], schema: dict[str, Any] | None) -> str:
    """Render only declared properties and actual sequence indices.

    Pydantic locations also contain client-supplied dictionary keys, extra
    fields and union labels. Stop at the first untrusted segment.
    """
    node = schema or {}
    safe: list[str] = []
    for part in location:
        parent = schema_branch(node, str(part))
        if isinstance(part, int) and part >= 0 and "items" in parent:
            safe.append(str(part))
            node = parent["items"]
        elif isinstance(part, str) and part in parent.get("properties", {}):
            safe.append(part)
            node = parent["properties"][part]
        else:
            safe.append("<invalid-key>")
            break
    return ".".join(safe) or "arguments"


def _expected(
    schema_lookup: Callable[[list[str]], str] | None, location: list[str]
) -> str:
    if schema_lookup is None:
        return "the declared type and constraints"
    try:
        return schema_lookup(location)[:240]
    except (KeyError, TypeError, AttributeError, IndexError, ValueError):
        return "the declared type and constraints"


def _observed_constraint(issue: Mapping[str, Any], kind: str) -> str | None:
    """Render only numeric bounds or trusted pattern metadata from validation."""
    context = issue.get("ctx")
    if not isinstance(context, dict):
        return None
    key, label = {
        "string_too_short": ("min_length", "minimum length"),
        "string_too_long": ("max_length", "maximum length"),
        "too_short": ("min_length", "minimum items"),
        "too_long": ("max_length", "maximum items"),
        "greater_than_equal": ("ge", "minimum"),
        "less_than_equal": ("le", "maximum"),
        "string_pattern_mismatch": ("pattern", "pattern"),
    }.get(kind, ("", ""))
    value = context.get(key)
    if key == "pattern" and isinstance(value, str) and len(value) <= 160:
        return f"{label} `{value}`"
    if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 100_000:
        return f"{label} {value}"
    return None


# Model-level validators of the routine contracts. Each names the field to fix, the
# accepted shape and a small example, instead of "value does not satisfy the contract".
_ROUTINE_CROSS: tuple[tuple[str, str, str, str, str, str], ...] = (
    (
        "Inferred observations require confidence",
        "missing_field",
        "An inferred observation needs a confidence level.",
        ".confidence",
        "low, medium or high",
        'Add "confidence" next to source "inferred", e.g. {"text":"...","source":"inferred","confidence":"low"}.',
    ),
    (
        "Inferred relations require confidence",
        "missing_field",
        "An inferred relation needs a confidence level.",
        ".confidence",
        "low, medium or high",
        'source defaults to inferred. If you saw the link in the application, set "source":"observed"; otherwise add "confidence" (low, medium or high). Only an observed link can support a discovery citation.',
    ),
    (
        "A severity requires severity_rationale",
        "missing_field",
        "A severity needs its rationale.",
        ".severity_rationale",
        "one line of text",
        "Add severity_rationale next to severity, or omit severity.",
    ),
    (
        "Give exactly one of candidate or discovery",
        "invalid_combination",
        "Each outcome names its origin once: a candidate or a discovery.",
        "",
        "exactly one of candidate (an HYP- id from explore_next) or discovery",
        'Use {"candidate":"HYP-...","outcome":"passed","summary":"..."} or put the executed work in "discovery".',
    ),
    (
        "blocked needs blocked_reason",
        "invalid_combination",
        "blocked_reason goes with the blocked outcome, and only with it.",
        ".blocked_reason",
        "blocked_reason (short text) only when outcome is blocked",
        'For blocked add "blocked_reason":"what is missing"; for any other outcome remove blocked_reason.',
    ),
    (
        "confirmed_defect needs finding.reproducibility",
        "missing_field",
        "A confirmed defect needs a reproducibility statement in its finding.",
        ".finding.reproducibility",
        "one line stating how often and under which conditions it repeats",
        'Add finding.reproducibility, e.g. "Repeated 2 of 2 times".',
    ),
    (
        "confirmed_defect needs finding",
        "missing_field",
        "A confirmed defect needs a finding.",
        ".finding",
        "finding: title, steps (1-12) and confidence_rationale",
        'Add "finding":{"title":"...","steps":["..."],"confidence_rationale":"..."} and a confidence.',
    ),
    (
        "confirmed_defect needs evidence",
        "missing_field",
        "A confirmed defect needs at least one evidence note.",
        ".evidence",
        "evidence: list of {ref, shows}",
        'Add "evidence":[{"ref":"label-1","shows":"what the capture shows"}].',
    ),
    (
        "Only defect outcomes take a finding",
        "invalid_combination",
        "A finding belongs to a suspected or confirmed defect.",
        ".finding",
        "finding only when outcome is suspected_defect or confirmed_defect",
        "Remove finding for passed, blocked and inconclusive outcomes and put the uncertainty in summary.",
    ),
    (
        "A finding needs confidence",
        "missing_field",
        "A finding needs the confidence of the outcome.",
        ".confidence",
        "low, medium or high",
        'Add "confidence":"low" (or medium, high) next to the finding.',
    ),
    (
        "discovery needs variations",
        "missing_field",
        "A discovery needs what was executed, and cannot be blocked.",
        ".variations",
        "variations: 1-12 short lines saying what varied; outcome other than blocked",
        'Add "variations":["what was executed"] and use passed, suspected_defect, confirmed_defect or inconclusive.',
    ),
)


def _routine_cross(
    issue: Mapping[str, Any],
) -> tuple[str, str, str, str, str] | None:
    context = issue.get("ctx")
    error = context.get("error") if isinstance(context, dict) else None
    message = str(error) if isinstance(error, (ValueError, TypeError)) else ""
    for marker, code, reason, suffix, expected, suggestion in _ROUTINE_CROSS:
        if marker in message:
            return code, reason, suffix, expected, suggestion
    return None


def _cross_field(issue: Mapping[str, Any], tool: str) -> tuple[str, str, str] | None:
    context = issue.get("ctx")
    error = context.get("error") if isinstance(context, dict) else None
    # Only map known validator classes/messages; never return arbitrary exception text.
    message = str(error) if isinstance(error, (ValueError, TypeError)) else ""
    known: tuple[tuple[str, str, str, str], ...] = (
        (
            "Starting requires objective",
            "missing_required_fields",
            "A start request is missing one or more required fields.",
            "For mode='start', supply request.objective, request.scope and request.request_id; omit resume_session_id.",
        ),
        (
            "Resuming requires only",
            "invalid_combination",
            "Resume accepts only its session reference and optional authorization digest.",
            "Remove start-only fields and use the saved session ID.",
        ),
        (
            "Observation writes require expected_revision and request_id",
            "missing_write_guards",
            "Observation writes require both a current revision and an idempotency key.",
            "Read the current session revision and use a stable request_id for this intended write.",
        ),
        (
            "Spontaneous discovery registration requires expected_revision and request_id",
            "missing_write_guards",
            "Spontaneous discovery writes require a current revision and idempotency key.",
            "Read the current checkpoint and supply its revision plus a stable request_id.",
        ),
        (
            "Supply exactly one investigation_id or candidate_id",
            "invalid_combination",
            "Choose exactly one persisted investigation reference.",
            "Use a returned investigation_id, or a candidate_id marked outcome_eligible=true.",
        ),
        (
            "Blocked outcomes require blocked_reason",
            "invalid_combination",
            "Blocked outcome fields must agree.",
            "Include blocked_reason only when outcome is blocked.",
        ),
        (
            "Confirmed defect outcomes require a validated finding report",
            "missing_required_fields",
            "A confirmed defect outcome requires a complete finding report.",
            "Use the registered investigation and include its saved oracle, reproduction steps, and evidence handles.",
        ),
        (
            "Seed opportunities must be within scope",
            "invalid_relationship",
            "A seed opportunity refers outside the declared target scope.",
            "Choose a seed whose target, component, operation, and condition are all explicitly authorized.",
        ),
        (
            "Target identifiers must be distinct",
            "duplicate_identifier",
            "Target identifiers must be unique after normalization.",
            "Use distinct target labels.",
        ),
        (
            "Surface dimensions must be distinct",
            "duplicate_identifier",
            "Opportunity dimensions must be unique.",
            "Remove or adjust the duplicate opportunity.",
        ),
        (
            "Context opportunity dimensions must be distinct",
            "duplicate_identifier",
            "Opportunity dimensions must be unique.",
            "Remove or adjust the duplicate opportunity.",
        ),
        (
            "A non-default disposition requires a rationale",
            "missing_required_fields",
            "A changed disposition requires a rationale.",
            "Provide a concise rationale for the selected disposition.",
        ),
        (
            "Supply the matching source ID",
            "invalid_combination",
            "The source kind and source identifier must agree.",
            "Supply the identifier that matches the selected source kind.",
        ),
        (
            "Catalog-backed hypotheses require the source fingerprint",
            "missing_required_fields",
            "Catalog-backed hypotheses require their source fingerprint.",
            "Supply the fingerprint returned with the source catalog.",
        ),
        (
            "A replacement context must include its summary",
            "missing_required_fields",
            "Replacing context requires a summary.",
            "Include context.summary when replace_context is true.",
        ),
        (
            "Supply at least one context field to update",
            "missing_required_fields",
            "A context patch must change at least one field.",
            "Supply one or more context fields to update.",
        ),
        (
            "Omit context fields that are unknown",
            "invalid_combination",
            "Unknown context fields must be omitted rather than set to null.",
            "Omit fields that are unknown; supply concrete values for fields being updated.",
        ),
        (
            "A relationship must cite observations",
            "invalid_relationship_reference",
            "This relationship requires observation references.",
            "Use observation_keys from this batch or saved observation_ids from this session.",
        ),
        (
            "Inferred relationships require a confidence level",
            "missing_required_fields",
            "An inferred relationship needs an explicit confidence value.",
            "Set confidence to low, medium, or high while preserving inferred provenance.",
        ),
        (
            "Inferred observations require a confidence level",
            "missing_required_fields",
            "An inferred observation needs an explicit confidence value.",
            "Set confidence to low, medium, or high while preserving inferred provenance.",
        ),
        (
            "Do not combine observations with detail_candidate_id",
            "invalid_combination",
            "Observation writes and candidate detail use separate calls.",
            "Record observations first, then request candidate detail in a separate call.",
        ),
        (
            "Omit request_id when no observation batch is supplied",
            "invalid_combination",
            "request_id applies only to an observation write.",
            "Remove request_id or supply a non-empty observation batch with expected_revision.",
        ),
        (
            "remaining_budget controls shortlist size",
            "invalid_combination",
            "remaining_budget does not apply to a single-candidate detail request.",
            "Remove remaining_budget for a detail request, or remove detail_candidate_id for a shortlist.",
        ),
    )
    known += (
        (
            "Supply exactly one investigation_id, candidate_id or completed_discovery",
            "invalid_combination",
            "Choose one investigation reference or an already executed discovery.",
            "Supply one of investigation_id, candidate_id or completed_discovery.",
        ),
        (
            "Completed discovery requires executed_variations",
            "invalid_combination",
            "Completed discovery requires an executed variation and non-blocked outcome.",
            "Use completed_discovery only after executing work and report what was executed.",
        ),
        (
            "A finding requires a suspected or confirmed defect outcome",
            "invalid_combination",
            "The finding field is valid only for suspected_defect or confirmed_defect.",
            "For inconclusive, passed or blocked outcomes, omit finding and summarize uncertainty in observations.",
        ),
        (
            "Finding classification must match the recorded defect outcome",
            "invalid_combination",
            "The finding classification must match outcome.",
            "Use the corresponding suspected_defect or confirmed_defect classification.",
        ),
    )
    for marker, code, reason, suggestion in known:
        if marker in message:
            return code, reason, suggestion
    if tool == "start_exploration":
        return (
            "invalid_combination",
            "Start and resume requests have different required fields.",
            "Use the mode-specific required fields shown in this tool's schema.",
        )
    return None


# These causes stay visible inside the byte budget. A later example must not
# push a URL or a multiline statement into details_omitted.
_ALWAYS_VISIBLE = frozenset(
    {
        "prohibited_url",
        "prohibited_multiline_content",
        "prohibited_control_character",
        "prohibited_credential_like_content",
    }
)
# Keep the first of each so a crowded payload still names the misplaced field
# and the size without retaining every repeated length error.
_FIRST_VISIBLE = frozenset(
    {"unknown_field", "missing_field", "maximum_length_exceeded"}
)


def validation_diagnostic(
    error: ValidationError,
    *,
    tool: str,
    envelope: str = "invalid_arguments",
    input_schema: dict[str, Any] | None = None,
    schema_lookup: Callable[[list[str]], str] | None = None,
    max_details: int = 12,
    max_bytes: int | None = None,
    example: Mapping[str, Any] | None = None,
    leading: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    flat_start = tool == "start_exploration" and "plan" in (input_schema or {}).get(
        "properties", {}
    )
    issues = error.errors(include_input=True)
    # A model-level error can be a side effect of an invalid or missing child value.
    # Prefer the direct child diagnostic and omit that duplicate root-level message.
    if any(len(issue.get("loc", ())) > 1 for issue in issues):
        issues = [issue for issue in issues if len(issue.get("loc", ())) > 1]
    # A list whose only items are invalid also reports `too_short`, because no
    # item survived. That count is a side effect of the item errors; drop it.
    locations = [tuple(issue.get("loc", ())) for issue in issues]
    issues = [
        issue
        for issue, location in zip(issues, locations, strict=True)
        if issue.get("type") != "too_short"
        or not any(
            len(other) > len(location) and other[: len(location)] == location
            for other in locations
        )
    ]
    details: list[dict[str, str]] = [dict(item) for item in (leading or ())]
    from_issues = [False] * len(details)
    for issue in issues[:max_details]:
        location = [str(part) for part in issue.get("loc", ())]
        field = _path(issue["loc"], input_schema)
        kind = str(issue.get("type", "invalid"))
        cross = _cross_field(issue, tool) if kind == "value_error" else None
        routine_cross = (
            _routine_cross(issue) if kind == "value_error" and cross is None else None
        )
        sanitized_error = (
            issue.get("ctx", {}).get("error")
            if isinstance(issue.get("ctx"), dict)
            else None
        )
        if isinstance(sanitized_error, SanitizedTextError):
            code, reason, suggestion = _SANITIZED_DIAGNOSTICS[sanitized_error.category]
            if sanitized_error.category == "url" and _leaf(location) == "environment":
                suggestion = (
                    "scope.environment is a label of at most 100 characters and cannot contain a URL. "
                    "Remove the address; do not paste it into another text field."
                )
            expected = (
                "single-line text without URLs, credentials, or control characters"
            )
        elif routine_cross is not None:
            code, reason, suffix, expected, suggestion = routine_cross
            field += suffix
        elif cross is not None:
            code, reason, suggestion = cross
            if tool == "record_outcomes" and "finding" in reason.casefold():
                field += ".finding"
            elif tool == "record_outcomes" and "Completed discovery" in reason:
                field += ".completed_discovery"
            expected = {
                "missing_write_guards": "request.expected_revision and request.request_id when observations are supplied",
                "missing_required_fields": "all required fields for the selected request variant",
                "invalid_relationship_reference": "same-batch observation_keys or saved same-session observation_ids",
            }.get(code, _expected(schema_lookup, location))
            if code == "missing_required_fields" and tool == "start_exploration":
                expected = "mode='start': request.objective, request.scope and request.request_id"
            if code == "invalid_combination":
                if tool == "start_exploration":
                    expected = "start: request.objective, request.scope and request.request_id; resume: request.mode='resume' and request.resume_session_id only"
                elif "remaining_budget" in reason:
                    expected = "omit request.remaining_budget when request.detail_candidate_id is supplied"
                elif "observation" in reason:
                    expected = (
                        "request.observations without request.detail_candidate_id"
                    )
                elif "investigation reference" in reason:
                    expected = "exactly one of request.investigation_id or request.candidate_id"
                elif "Blocked outcome" in reason:
                    expected = "blocked_reason only when outcome is blocked"
        else:
            reason, suggestion, _ = _VALIDATION_GUIDANCE.get(
                kind,
                (
                    "The value does not satisfy the request contract.",
                    "Correct this field using the published constraints.",
                    True,
                ),
            )
            code = {
                "missing": "missing_field",
                "extra_forbidden": "unknown_field",
                "string_type": "invalid_type",
                "int_type": "invalid_type",
                "float_type": "invalid_type",
                "bool_type": "invalid_type",
                "string_pattern_mismatch": "invalid_format",
                "string_too_short": "below_minimum_length",
                "string_too_long": "maximum_length_exceeded",
                "too_short": "below_minimum_count",
                "too_long": "maximum_count_exceeded",
                "greater_than_equal": "below_minimum",
                "less_than_equal": "above_maximum",
                "enum": "invalid_choice",
                "literal_error": "invalid_choice",
            }.get(kind, "invalid_value")
            if kind == "extra_forbidden" and location[-2:] == ["scope", "exclusions"]:
                suggestion = "Use scope.excluded_targets, scope.excluded_operations or scope.excluded_conditions. Preserve residual restrictions for operator clarification."
            field_hint = _FIELD_HINTS.get(
                (kind, next((p for p in reversed(location) if not p.isdigit()), ""))
            )
            if field_hint is not None:
                suggestion = field_hint
            expected = _expected(schema_lookup, location)
            constraint = _observed_constraint(issue, kind)
            if constraint and constraint not in expected:
                expected = f"{expected}; {constraint}"
            if kind == "string_pattern_mismatch" and any(
                x in ".".join(location)
                for x in (
                    "candidate_id",
                    "investigation_id",
                    "session_id",
                    "reference",
                    "request_id",
                )
            ):
                code = "malformed_identifier"
                reason = "The identifier does not match the required format."
                suggestion = "Retrieve a current identifier from this session's response and use it unchanged."
        if flat_start:
            if location[:1] == ["also_targets"] and (
                kind == "too_short" or issue.get("input") is None
            ):
                suggestion = ALSO_TARGETS_OPTIONAL
            elif _leaf(location) == "environment":
                suggestion = "Use an environment label of at most 100 characters without URLs or secrets."
            elif kind == "extra_forbidden":
                suggestion = "Keep all limits in plan and exclude. Clarify unrepresentable limits before retrying."
        details.append(
            {
                "code": code,
                "field": field,
                "reason": reason,
                "expected": expected,
                "suggestion": suggestion,
            }
        )
        from_issues.append(True)
    # Length is checked before content, so a too-long URL would otherwise
    # vanish as a size error and the address could be moved to another field.
    url_fields = {item["field"] for item in details if item["code"] == "prohibited_url"}
    for issue in issues[:max_details]:
        if str(issue.get("type")) != "string_too_long":
            continue
        raw = issue.get("input")
        if not isinstance(raw, str) or "://" not in raw:
            continue
        location = [str(part) for part in issue.get("loc", ())]
        field = _path(issue["loc"], input_schema)
        if field in url_fields:
            continue
        code, reason, suggestion = _SANITIZED_DIAGNOSTICS["url"]
        if _leaf(location) == "environment" and not flat_start:
            suggestion = (
                "scope.environment is a label of at most 100 characters and cannot contain a URL. "
                "Remove the address; do not paste it into another text field."
            )
        details.append(
            {
                "code": code,
                "field": field,
                "reason": reason,
                "expected": "single-line text without URLs, credentials, or control characters",
                "suggestion": suggestion,
            }
        )
        from_issues.append(False)
        url_fields.add(field)
    total = len(details) + len(issues) - sum(from_issues)
    _suggest_renames(details)
    if any(
        item["code"] == "unknown_field" and item["field"] == "statement"
        for item in details
    ):
        kept_details: list[dict[str, str]] = []
        kept_origins: list[bool] = []
        for item, origin in zip(details, from_issues, strict=True):
            if item["code"] == "missing_field" and item["field"].endswith("statement"):
                continue
            kept_details.append(item)
            kept_origins.append(origin)
        details = kept_details
        from_issues = kept_origins
    result: dict[str, Any] = {
        "error": envelope,
        "tool": tool,
        "details": details,
        "details_truncated": len(issues) > max_details,
        "retryable": True,
        "state_changed": False,
    }
    if example is not None:
        result["example"] = example
    if max_bytes is not None:
        result["class"] = "mechanical"

        # A prohibited URL stays in the visible details. The example is dropped
        # before that cause is counted only as details_omitted.
        def over() -> bool:
            return not _fits_error(result, max_bytes)

        def droppable() -> int | None:
            seen: set[str] = set()
            keep: set[int] = set()
            visible = _ALWAYS_VISIBLE | _FIRST_VISIBLE
            for index, item in enumerate(details):
                code = item["code"]
                if code in visible and code not in seen:
                    keep.add(index)
                if code in visible:
                    seen.add(code)
            for index in range(len(details) - 1, -1, -1):
                if index not in keep:
                    return index
            return None

        def shrink(cap: int) -> None:
            for item in details:
                for key in ("suggestion", "reason", "expected"):
                    value = item.get(key, "")
                    if len(value) > cap:
                        item[key] = value[: cap - 1] + "..."

        visible_now = any(
            item["code"] in _ALWAYS_VISIBLE or item["code"] in _FIRST_VISIBLE
            for item in details
        )
        if visible_now and over():
            result.pop("example", None)
        while over() and (index := droppable()) is not None and len(details) > 1:
            details.pop(index)
            from_issues.pop(index)
            result["details_truncated"] = True
        if over():
            result.pop("example", None)
        if len(details) < total:
            result["details_omitted"] = total - len(details)
            result["details_truncated"] = True
        for cap in (120, 80, 48):
            if not over():
                break
            shrink(cap)
        _bound_details(result, total, max_bytes)
    return result


def _json_bytes(value: object) -> int:
    # Match tool_error_message, which escapes non-ASCII. A false "fits" here
    # becomes a larger payload on the wire.
    return len(json.dumps(value, separators=(",", ":"), ensure_ascii=True).encode())


def _fits_error(result: dict[str, Any], limit: int, block_limit: int = 1200) -> bool:
    """Account for the second layer of escaping in the MCP content array."""
    text = tool_error_message(result)
    if len(text.encode()) > limit:
        return False
    block = TextContent(type="text", text=text)
    return _json_bytes([block.model_dump(mode="json")]) <= block_limit


def mechanical_diagnostic(
    details: list[dict[str, str]],
    *,
    tool: str,
    max_bytes: int | None = None,
) -> dict[str, Any]:
    """A shape error that Pydantic never saw, such as a field FastMCP ignores.

    Extra unknown fields stay a rejection. Only as many details as fit in
    ``max_bytes`` are returned; the rest are counted in ``details_omitted``.
    """
    total = len(details)
    result: dict[str, Any] = {
        "error": "invalid_arguments",
        "tool": tool,
        "details": details,
        "details_truncated": False,
        "retryable": True,
        "state_changed": False,
    }
    if max_bytes is None:
        return result

    result["class"] = "mechanical"
    result["details"] = [dict(item) for item in details]
    _bound_details(result, total, max_bytes)
    return result


def _bound_details(result: dict[str, Any], total: int, limit: int) -> None:
    """Keep distinct causes before repeated details, measuring the escaped payload."""
    details = result["details"]
    if _fits_error(result, limit):
        return
    seen: set[str] = set()
    distinct = []
    for item in details:
        if item["code"] not in seen:
            if _json_bytes(item["field"]) > 82:
                field = item["field"][:77]
                while _json_bytes(field) > 79:
                    field = field[:-1]
                item["field"] = field + "..."
            distinct.append(item)
            seen.add(item["code"])
    result["details"] = distinct
    while distinct:
        omitted = total - len(distinct)
        if omitted:
            result.update(details_truncated=True, details_omitted=omitted)
        if _fits_error(result, limit):
            return
        # Keep the field and cause even when prose will not fit.
        for item in distinct:
            item.pop("reason", None)
            item.pop("expected", None)
        if _fits_error(result, limit):
            return
        for item in reversed(distinct):
            item.pop("suggestion", None)
            if _fits_error(result, limit):
                return
        distinct.pop()
    result.update(details_truncated=True, details_omitted=total)
    if not _fits_error(result, limit):
        raise ValueError("Diagnostic limit smaller than mandatory envelope")


def _leaf(location: list[str]) -> str:
    return next((part for part in reversed(location) if not part.isdigit()), "")


_FIELD_HINTS = {
    (
        "string_too_long",
        "environment",
    ): "scope.environment accepts at most 100 characters and no URL. Use a short label; keep the longer authorization in scope.statement.",
    (
        "string_too_long",
        "subject",
    ): "Keep subject to a short statement (up to 100 characters) and put the longer description in detail (up to 500).",
    (
        "string_type",
        "evidence",
    ): "Observation evidence is a list of handle strings such as shot-1. Describe what a handle shows in detail.",
    (
        "string_too_long",
        "summary",
    ): "Keep the summary to 500 characters; record individual facts as observations instead.",
}


def _suggest_renames(details: list[dict[str, str]]) -> None:
    """Pair one missing required field with unknown fields of the same object."""
    missing: dict[str, list[str]] = {}
    for item in details:
        if item["code"] == "missing_field":
            parent, _, name = item["field"].rpartition(".")
            missing.setdefault(parent, []).append(name)
    for item in details:
        if item["code"] != "unknown_field":
            continue
        parent, _, name = item["field"].rpartition(".")
        names = missing.get(parent, [])
        if len(names) == 1:
            item["suggestion"] = (
                f"`{name}` is not a field here and required `{names[0]}` is missing. "
                f"If `{name}` carries that value, rename it to `{names[0]}`; otherwise remove it."
            )


def domain_diagnostic(error: SessionError, *, tool: str) -> dict[str, Any]:
    reason, suggestion, retryable, operator = _DOMAIN_GUIDANCE.get(
        error.code,
        (
            "The request conflicts with current session state or eligibility.",
            "Read the current checkpoint and correct the request using the returned state.",
            False,
            False,
        ),
    )
    detail: dict[str, Any] = {
        "code": error.code,
        "field": error.field
        or (
            "expected_revision"
            if error.code == "revision_conflict"
            else "request_id"
            if error.code == "request_conflict"
            else "request.resume_session_id"
            if error.code.startswith("authorization_provenance_")
            else "request.scope"
            if error.code
            in {"authorization_ambiguous", "authorization_conflict", "invalid_scope"}
            else "request.observations.target"
            if error.code
            in {"authorization_unknown_target", "authorization_ambiguous_target"}
            else "request.observations.operation"
            if error.code in {"authorization_prohibited", "authorization_operation"}
            else "request.discovery"
            if error.code.startswith("authorization_")
            else "request.observation_ids"
            if error.code in {"observation_not_found", "invalid_discovery_evidence"}
            else "request.observations.relationships"
            if error.code in {"invalid_relationship", "invalid_relationship_reference"}
            else "request.outcomes.investigation_id"
            if error.code == "investigation_not_found"
            else "result.evidence"
            if error.code == "invalid_result" and tool == "record_test_result"
            else "request.outcomes.evidence"
            if error.code in {"invalid_result", "evidence_surface_mismatch"}
            else "request.discovery"
            if error.code.startswith("candidate_")
            else "request.observations"
            if error.code == "out_of_scope"
            else "request"
        ),
        "reason": reason,
        "expected": (
            f"expected_revision {error.expected_revision} equal to current_revision {error.current_revision}"
            if error.code == "revision_conflict"
            and error.expected_revision is not None
            and error.current_revision is not None
            else "the same request_id may replay only the exact same request"
            if error.code == "request_conflict"
            else "observation_keys from this batch or observation_ids saved in this session"
            if error.code in {"invalid_relationship", "invalid_relationship_reference"}
            else "up to eight distinct evidence handles per investigation and the cumulative effort limit"
            if error.code == "invalid_result"
            else "a persisted in-progress investigation from this session"
            if error.code == "investigation_not_found"
            else "a current candidate in a state eligible for the requested action"
            if error.code.startswith("candidate_")
            else "a request valid for the current session state and saved authorization"
        ),
        "suggestion": suggestion,
    }
    result: dict[str, Any] = {
        "error": (
            "invalid_exploration"
            if tool
            in {
                "start_exploration",
                "explore_next",
                "record_outcomes",
                "finish_exploration",
            }
            else error.code
        ),
        "code": error.code,
        "tool": tool,
        "details": [detail],
        "retryable": retryable,
        # SessionError is raised before an atomic transaction commits. The high-level
        # adapter intercepts tracked IMP-037/038 partial commits before this translator.
        "state_changed": error.state_changed
        if error.state_changed is not None
        else False,
    }
    # `message` keeps plain-text error consumers usable while details carry the
    # structured recovery contract. It is a compact code and reason, not a request echo.
    result["message"] = f"{error.code}: {reason}"
    if error.expected_revision is not None:
        result["expected_revision"] = error.expected_revision
    if error.current_revision is not None:
        result["current_revision"] = error.current_revision
    if error.valid_references:
        result["valid_references"] = list(error.valid_references)
    if operator or error.code.startswith("authorization_"):
        result["requires_operator"] = True
    return result


def tool_error_message(diagnostic: Mapping[str, Any]) -> str:
    return json.dumps(diagnostic, separators=(",", ":"), ensure_ascii=True)


# Rejection classes separate legitimate refusals from contract friction:
# authorization (the saved scope or operator intent refuses the request; only
# these need the operator), integrity (session state, evidence or identity rules
# refuse it) and mechanical (a correctable argument: shape, type, length, a term
# or a reference the agent can fix and resend on its own).
_AUTHORIZATION_CODES = frozenset(
    {
        "out_of_scope",
        "restriction_conflict",
        "restriction_undeclared",
        "restriction_unverifiable",
        "restriction_not_in_statement",
    }
)
_INTEGRITY_CODES = frozenset(
    {
        "partial_response",
        "revision_conflict",
        "request_conflict",
        "evidence_surface_mismatch",
        "invalid_discovery_evidence",
        "duplicate_investigation",
        "duplicate_finding",
        "invalid_transition",
        "candidate_unknown",
        "candidate_unavailable",
        "candidate_obsolete",
        "investigation_not_found",
        "observation_not_found",
        "invalid_relationship",
        "invalid_relationship_reference",
        "oracle_source_mismatch",
        "invalid_finding",
        "invalid_result",
        "session_closed",
        "session_inactive",
        "session_not_found",
        "session_limit",
        "observation_limit",
        "budget_exhausted",
        "invalid_capability",
        "observation_confidence_required",
    }
)


def rejection_class(code: str) -> str:
    """Classify a rejection code as authorization, integrity or mechanical."""
    if code.startswith("authorization_") or code in _AUTHORIZATION_CODES:
        return "authorization"
    if code in _INTEGRITY_CODES:
        return "integrity"
    return "mechanical"


ROUTINE_ERROR_BYTES = 950
# A refused batch names the gaps of up to 10 items; no item may be dropped.
RECORD_ERROR_BYTES = 1800
RECORD_BLOCK_BYTES = 2600
_RECORD_EXAMPLE: dict[str, Any] = {
    "evidence": [{"ref": "shot1", "shows": "page 2 lists 74 rows"}],
    "confidence": "high",
    "variations": ["page 2, filter Overdue"],
}
_SES = "SES-" + "0" * 32
# A short synthetic corrected request per tool. They hold no caller input and are
# checked against the published input schemas by the test suite.
ROUTINE_ERROR_EXAMPLES: dict[str, dict[str, Any]] = {
    "start_exploration": {
        "objective": "Explore invoices",
        "scope": {
            "statement": "Test Invoices: read. Do not delete.",
            "environment": "Staging",
            "targets": [
                {
                    "label": "Invoices",
                    "allow": [{"component": "data_table", "operations": ["read"]}],
                }
            ],
            "restrictions": [
                {"text": "Do not delete", "excluded_operations": ["delete"]}
            ],
        },
    },
    "explore_next": {
        "session_id": _SES,
        "observations": [
            {
                "text": "Filter shows Draft rows",
                "component": "data_table",
                "operation": "filter",
            }
        ],
    },
    "record_outcomes": {
        "session_id": _SES,
        "outcomes": [
            {
                "candidate": "HYP-" + "0" * 24,
                "outcome": "passed",
                "summary": "Matched the rows",
            }
        ],
    },
    "finish_exploration": {"session_id": _SES},
}
# Corrected fragments for specific, otherwise unexplained rejections.
_SESSION_ID = re.compile(r"SES-[0-9a-f]{32}")


def fragment_example(
    error: SessionError, session_id: str | None
) -> dict[str, Any] | None:
    """How to obtain the real value for two rejections. Never a value to copy.

    A fixed ID or target would be rejected again, so these name the field to set and the
    call that returns the real value. The session ID is used only when the request carried
    a well-formed one (the session was found, so it is the caller's own).
    """
    field = error.field or ""
    if error.code == "authorization_ambiguous_target":
        return {
            "set": field,
            "to": "the label from valid_references that this belongs to",
        }
    if error.code == "candidate_unknown":
        sid = (
            session_id
            if session_id and _SESSION_ID.fullmatch(session_id)
            else "<this session's session_id>"
        )
        return {
            "set": field,
            "to": "an id from candidates[].id",
            "obtained_by": {"tool": "explore_next", "arguments": {"session_id": sid}},
        }
    return None


def fit_error(
    result: dict[str, Any], limit: int, block_limit: int = 1200
) -> dict[str, Any]:
    """Shrink free text, then references, until the error fits ``limit`` bytes."""
    for key, cap in (("detail", 240), ("fix", 240), ("detail", 120), ("fix", 120)):
        if _fits_error(result, limit, block_limit):
            break
        value = result.get(key)
        if isinstance(value, str) and len(value) > cap:
            result[key] = value[: cap - 1] + "…"
    while (
        not _fits_error(result, limit, block_limit)
        and len(result.get("valid_references", ())) > 3
    ):
        result["valid_references"] = result["valid_references"][:-1]
    for key in ("example", "valid_references", "detail", "field", "fix"):
        if _fits_error(result, limit, block_limit):
            return result
        result.pop(key, None)
        result["details_truncated"] = True
    if not _fits_error(result, limit, block_limit):
        raise ValueError("Diagnostic limit smaller than mandatory envelope")
    return result


_ROUTINE_FIX = {
    "partial_response": "The write is saved. Replay the identical request (same arguments) to read its result; do not change the payload, or the work is recorded twice.",
    "restriction_undeclared": 'Add the clause to scope.restrictions with the exclusions it implies, e.g. {"text": "Do not delete invoices", "excluded_operations": ["delete"]}. If it cannot be represented, ask the operator.',
    "restriction_conflict": "Remove the prohibited item from scope.targets[].allow, or ask the operator which one applies. BugAtlas does not choose.",
    "restriction_unverifiable": "Ask the operator to restate the limit as allowed targets and operations, or as an excluded operation, target or condition.",
    "restriction_not_in_statement": "The declared clause is absent from scope.statement. Put that exact clause back into the one-line statement. Do not remove the restriction.",
    "authorization_ambiguous": "Declare every restricting clause in scope.restrictions with its exclusions; ask the operator when one cannot be represented.",
    "authorization_ambiguous_target": "Set the field in example.set to the label in valid_references that matches this item; do not guess.",
    "candidate_unknown": "Call example.obtained_by, then set the field to an id from its candidates; do not reuse an ID from another session.",
    "evidence_surface_mismatch": "Use a different evidence label for this surface, or attach the label to an observation on this surface.",
    "oracle_source_mismatch": "Omit oracle_source; the candidate's saved source is used.",
    "invalid_discovery_evidence": "Keep citations of steps that happened: give them the primary's entity on the same target, or link each to the primary with an observed relation in explore_next, then resend. Drop only a citation that is not part of this result. Never invent a relation. Resend with corrects: the pending ref.",
    "revision_conflict": "Omit revision, or resend with current_revision after reviewing the change.",
}


def routine_diagnostic(
    error: SessionError,
    *,
    tool: str,
    session_id: str | None = None,
    flat_start: bool = False,
) -> dict[str, Any]:
    """Compact routine error: code, class, field, detail and one fix."""
    _, suggestion, retryable, operator = _DOMAIN_GUIDANCE.get(
        error.code,
        (
            "The request conflicts with current session state or eligibility.",
            "Read the current session state and correct the request.",
            False,
            False,
        ),
    )
    result: dict[str, Any] = {
        "error": error.code,
        "class": rejection_class(error.code),
        "tool": tool,
        "field": error.field or "",
        "detail": str(error)[:600],
        "fix": _ROUTINE_FIX.get(error.code, suggestion)[:400],
        "retryable": retryable or error.code == "partial_response",
        "state_changed": error.state_changed
        if error.state_changed is not None
        else False,
    }
    if error.expected_revision is not None:
        result["expected_revision"] = error.expected_revision
    if error.current_revision is not None:
        result["current_revision"] = error.current_revision
    if error.valid_references:
        result["valid_references"] = list(error.valid_references)[:12]
    if getattr(error, "pending", ()):
        result["pending"] = list(error.pending)[:10]
    if error.code == "incomplete_outcomes":
        gaps: dict[str, Any] = {
            "error": error.code,
            "class": result["class"],
            "tool": tool,
            "missing": {items: list(fields) for items, fields in error.missing},
            "conflicts": {items: list(fields) for items, fields in error.conflicts},
            "pending": list(error.pending),
            "fix": "Nothing was saved. Resend the whole batch with these fields.",
            "state_changed": False,
        }
        named = {field for _, fields in error.missing for field in fields}
        example = {k: v for k, v in _RECORD_EXAMPLE.items() if k in named}
        if example:
            gaps["example"] = example
        return fit_error(gaps, RECORD_ERROR_BYTES, RECORD_BLOCK_BYTES)
    if operator or (
        result["class"] == "authorization" and error.code not in _DOMAIN_GUIDANCE
    ):
        result["requires_operator"] = True
    if flat_start:
        if error.code == "session_not_found":
            result["fix"] = (
                "Resume with the original contract and store. Older sessions require routine-2."
            )
        elif error.code in {"invalid_start", "invalid_resume"}:
            result["fix"] = (
                "Use objective, environment and plan or resume by session_id. Preserve all vetoes."
            )
        elif error.code in {"invalid_scope", "invalid_term"}:
            result["fix"] = (
                "Correct the named plan field as the detail says and resend; keep every veto."
            )
        elif error.code == "authorization_conflict":
            result["fix"] = (
                "Remove the conflicting item from the plan, never the veto. Ask the operator only if the plan must keep it."
            )
        return fit_error(result, ROUTINE_ERROR_BYTES)
    corrected = fragment_example(error, session_id) or (
        ROUTINE_ERROR_EXAMPLES.get(tool) if result["class"] == "mechanical" else None
    )
    if corrected is not None:
        result["example"] = corrected
    return fit_error(result, ROUTINE_ERROR_BYTES)
