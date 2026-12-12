"""Bound the advanced checkpoint for the ``full`` profile (R2 section 7: at most 8,000 B).

``structuredContent`` of ``get_session_checkpoint`` is rebuilt here, never the stored
session. Its fields are kept as published (some nullable fields are required by the output
schema). While the payload is over the budget, whole list items are removed in a fixed
order, the omission is declared in ``omitted`` (a count and the IDs of what was left out)
and ``truncated`` is set. The delivered text additionally leaves out null members. Authorization data (``scope``, ``authorization_manifest``, ``session``) is never
touched. The ``legacy`` profile does not call this module.
"""

from __future__ import annotations

import json
from typing import Any

# R2 section 7 ceiling, checked on the largest surface (see ``effective_bytes``).
CHECKPOINT_BYTES = 8000
# What is cut first, and the smallest number of items left in each list.
_ORDER: tuple[tuple[str, int], ...] = (
    ("recommendations", 2),
    ("completed", 3),
    ("gaps", 4),
    ("findings", 3),
    ("active", 3),
    ("recommendations", 1),
    ("completed", 1),
    ("gaps", 2),
    ("findings", 1),
    ("active", 1),
    ("gaps", 0),
    ("completed", 0),
    ("recommendations", 0),
)
MORE = (
    "Omitted items are listed in `omitted`. generate_session_report (detail=detailed, "
    "limit, offset) pages investigations and findings; suggest_next_investigation ranks "
    "recommendations; get_exploration_coverage lists every opportunity."
)


def _size(value: object) -> int:
    return len(json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode())


def without_nulls(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: without_nulls(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [without_nulls(item) for item in value]
    return value


def _identifier(item: Any) -> str | None:
    if isinstance(item, dict):
        for key in ("id", "opportunity_id", "investigation_id"):
            if isinstance(item.get(key), str):
                return str(item[key])
    return None


def _content_array_bytes(payload: dict[str, Any]) -> int:
    """Bytes of the text block as delivered in ``result.content`` (JSON-escaped string)."""
    text = json.dumps(without_nulls(payload), separators=(",", ":"), ensure_ascii=False)
    block = {"type": "text", "text": text, "annotations": None, "meta": None}
    return _size([block])


def effective_bytes(payload: dict[str, Any]) -> int:
    """Largest surface of a payload: structured domain, delivered text or content array."""
    return max(
        _size(payload), _size(without_nulls(payload)), _content_array_bytes(payload)
    )


def _candidate(
    bounded: dict[str, Any], omitted: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    if not omitted:
        return bounded
    return {**bounded, "omitted": omitted, "more": MORE, "truncated": True}


def bound_checkpoint(
    payload: dict[str, Any], max_bytes: int = CHECKPOINT_BYTES
) -> dict[str, Any]:
    """Return the payload, shortened if needed and never silently.

    The decision uses the final representation (including ``omitted``, ``more`` and
    ``truncated``) on every surface, with JSON escaping. Only list items are removed.
    If the data that must stay (scope, authorization manifest, session, counts) alone
    exceed ``max_bytes``, the result is returned as small as it can be made without
    touching authorization data; callers can detect that with ``effective_bytes``.
    """
    bounded = dict(payload)
    omitted: dict[str, dict[str, Any]] = {}
    for name, keep in _ORDER:
        if effective_bytes(_candidate(bounded, omitted)) <= max_bytes:
            break
        items = bounded.get(name)
        if not isinstance(items, list) or len(items) <= keep:
            continue
        # Keep the head for ranked lists and the most recent items for history.
        recent = name in {"completed", "active", "findings"}
        kept, dropped = (
            (items[len(items) - keep :], items[: len(items) - keep])
            if recent
            else (items[:keep], items[keep:])
        )
        bounded[name] = kept
        entry = omitted.setdefault(name, {"count": 0, "ids": []})
        entry["count"] += len(dropped)
        entry["ids"] = (
            entry["ids"] + [i for i in map(_identifier, dropped) if i is not None]
        )[:12]
    result = _candidate(bounded, omitted)
    if effective_bytes(result) > max_bytes:
        result = _project_scope(result, max_bytes)
    return result


def _project_scope(payload: dict[str, Any], max_bytes: int) -> dict[str, Any]:
    """Show fewer targets when the mandatory scope alone exceeds the ceiling.

    Every shown target is complete (its pairs, conditions and restrictions). Restrictions,
    exclusions and the environment are kept for the whole scope. At least one target is
    kept. Omitted targets are named, never described as allowed or denied, and the full
    scope stays readable through generate_session_report (its ``checkpoint.scope`` is not
    bounded). The authorization manifest and its digest are untouched.
    """
    scope = payload.get("scope")
    targets = scope.get("targets") if isinstance(scope, dict) else None
    if not isinstance(scope, dict) or not isinstance(targets, list) or len(targets) < 2:
        return payload
    for shown in range(len(targets) - 1, 0, -1):
        dropped = targets[shown:]
        candidate = {
            **payload,
            "scope": {**scope, "targets": targets[:shown]},
            "scope_projection": {
                "complete": False,
                "targets_total": len(targets),
                "targets_shown": shown,
                "omitted_targets": [
                    {"id": t.get("id"), "label": t.get("label")} for t in dropped
                ],
                "note": "Omitted targets are neither allowed nor denied by this view. "
                "authorization_manifest.digest covers the full scope. Read it with "
                "generate_session_report (checkpoint.scope).",
            },
            "truncated": True,
        }
        if effective_bytes(candidate) <= max_bytes or shown == 1:
            return candidate
    return payload
