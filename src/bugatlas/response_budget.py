"""What an agent receives from a routine tool, and how many bytes each surface takes.

Null members are left out of structured payloads and texts, except the ``v`` of a scope-page
item: ``{"p": "scope.narrative_resolution", "v": null}`` keeps its null on both channels,
so a rebuilt scope is exact.

``without_nulls`` and ``text_view`` define the delivered text of a routine payload; the
server uses them to build it, and the workflow uses ``surface_bytes`` to decide, before
answering, whether a response fits its R2 ceiling on every surface (structured payload,
delivered text and the JSON-escaped text block of the content array).
"""

from __future__ import annotations

import json
from typing import Any

_FALSE_FLAGS = frozenset({"replayed", "over_budget", "partial"})


def _is_value(key: str, holder: dict[str, Any]) -> bool:
    """``v`` of a scope-page item (``{"p": path, "v": value}``): null is a real value there."""
    return key == "v" and "p" in holder


def without_nulls(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            k: without_nulls(v)
            for k, v in value.items()
            if v is not None or _is_value(k, value)
        }
    if isinstance(value, list):
        return [without_nulls(item) for item in value]
    return value


def text_view(payload: dict[str, Any]) -> dict[str, Any]:
    """The agent-facing text projection of a routine payload."""
    parent: str | None = None

    def walk(value: Any, key: str | None = None) -> Any:
        nonlocal parent
        if isinstance(value, list):
            return [walk(item) for item in value]
        if not isinstance(value, dict):
            return value
        outer = parent
        if isinstance(value.get("candidate"), str):
            parent = value["candidate"]
        out: dict[str, Any] = {}
        for name, item in value.items():
            if (item is None and not _is_value(name, value)) or (
                name in _FALSE_FLAGS and item is False
            ):
                continue
            if name == "note" and "recorded" in value:
                continue
            if name == "follows" and item == parent and key == "follow_up":
                continue
            out[name] = walk(item, name)
        parent = outer
        return out

    return walk(payload)  # type: ignore[no-any-return]


def compact(value: Any) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def surface_bytes(payload: dict[str, Any]) -> int:
    """Largest of the structured payload, the delivered text and the content array."""
    structured = without_nulls(payload)
    text = compact(text_view(structured))
    block = {"type": "text", "text": text, "annotations": None, "meta": None}
    return max(
        len(compact(structured).encode()),
        len(text.encode()),
        len(compact([block]).encode()),
    )
