"""Read the saved, authoritative scope in small exact pages (``explore_next scope_offset``).

A focused v3 read returns only one target and global limits. Its full_digest
identifies the complete document and cannot be recomputed from the projection.
The document contains charter, scope and (v3 only) planning_contract. The digest
is the SHA-256 of its canonical JSON (omitting false ``discover_conditions``, see
``sessions.models.authorization_digest``). It is fixed for the session: there is no operation
that changes it, so every read of one session returns the same items, digest and ``at``/``of``.
The document is flattened, in a fixed order, into items ``{"p": path, "v": value}``:
a scalar or empty container is one item, a list of scalars or pairs is split into chunks of
at most ``CHUNK_BYTES``, and a long string is split into pieces. Rebuilding the scope is:
set ``p`` to ``v`` for a scalar, and append ``v`` to what ``p`` already holds for a list or a
string. Paths use field names and list indexes (``targets.0.allowed_pairs``). Nothing is
summarized, inferred or recomputed, so an item that is not listed is simply on a later page.
"""

from __future__ import annotations

import json
from typing import Any

from .response_budget import surface_bytes

CHUNK_BYTES = 500
PAGE_BYTES = 3300  # leaves room under the 3,500 B page ceiling for escaping and framing


def _size(value: Any) -> int:
    return len(json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode())


def _flat(value: Any) -> bool:
    return not isinstance(value, dict) and (
        not isinstance(value, list)
        or all(not isinstance(i, dict) and not _has_dict(i) for i in value)
    )


def _has_dict(value: Any) -> bool:
    if isinstance(value, dict):
        return True
    return isinstance(value, list) and any(_has_dict(i) for i in value)


def _pieces(text: str) -> list[str]:
    out: list[str] = []
    current = ""
    for char in text:
        if _size(current + char) > CHUNK_BYTES and current:
            out.append(current)
            current = ""
        current += char
    out.append(current)
    return out


def items(value: Any, path: str = "") -> list[dict[str, Any]]:
    """Every item of ``value`` in order. Deterministic and independent of any page."""
    if isinstance(value, dict):
        if not value:
            return [{"p": path, "v": {}}]
        out: list[dict[str, Any]] = []
        for key, child in value.items():
            out.extend(items(child, f"{path}.{key}" if path else key))
        return out
    if isinstance(value, list):
        if not value:
            return [{"p": path, "v": []}]
        if _flat(value):
            chunks: list[list[Any]] = [[]]
            for element in value:
                if chunks[-1] and _size(chunks[-1] + [element]) > CHUNK_BYTES:
                    chunks.append([])
                chunks[-1].append(element)
            return [{"p": path, "v": chunk} for chunk in chunks]
        out = []
        for index, child in enumerate(value):
            out.extend(items(child, f"{path}.{index}"))
        return out
    if isinstance(value, str) and _size(value) > CHUNK_BYTES:
        return [{"p": path, "v": piece} for piece in _pieces(value)]
    return [{"p": path, "v": value}]


def rebuild(parts: list[dict[str, Any]]) -> Any:
    """Inverse of ``items`` (used by clients and by the tests)."""
    root: dict[str, Any] = {}
    for part in parts:
        keys = part["p"].split(".")
        node: Any = root
        for key in keys[:-1]:
            node = node.setdefault(key, {})
        last = keys[-1]
        value = part["v"]  # present on both channels, null included
        if isinstance(value, (list, str)) and last in node and value != []:
            node[last] = node[last] + value
        else:
            node[last] = value
    return _lists(root)


def _lists(node: Any) -> Any:
    if isinstance(node, dict):
        if node and all(k.isdigit() for k in node):
            return [_lists(node[k]) for k in sorted(node, key=int)]
        return {k: _lists(v) for k, v in node.items()}
    return node


def page(
    document: dict[str, Any],
    digest: str,
    offset: int,
    revision: int,
    *,
    target_id: str | None = None,
) -> dict[str, Any] | None:
    """The items from ``offset`` that fit one page, or ``None`` when offset is past the end."""
    identity = (
        {"full_digest": digest, "target_id": target_id}
        if target_id
        else {"digest": digest}
    )
    every = items(document)
    total = len(every)
    if offset >= total:
        return None
    chosen: list[dict[str, Any]] = []
    for index in range(offset, total):
        trial = {
            **identity,
            "at": offset,
            "of": total,
            "next": index + 1 if index + 1 < total else None,
            "items": [*chosen, every[index]],
        }
        framed = {"revision": revision, "deferred": {}, "scope_view": trial}
        if chosen and surface_bytes(framed) > PAGE_BYTES:
            break
        chosen.append(every[index])
    end = offset + len(chosen)
    return {
        **identity,
        "at": offset,
        "of": total,
        "next": end if end < total else None,
        "items": chosen,
    }
