"""Deterministic references to authorized targets and scope vocabulary.

One resolver is shared by the high-level workflow and the low-level context
update so that a canonical target ID returned by BugAtlas, the exact
authorized label and their unambiguous normalized forms name the same target
everywhere. Resolution never grants authorization: it only maps a reference to
a target that already exists in the persisted scope, and it rejects unknown or
ambiguous references instead of guessing.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Iterable

from ..context import ALIASES, clean, slug
from .models import SessionScope, Surface, Target
from .store import SessionError

MAX_REFERENCE_HINTS = 12


def canonical_term(value: str, dimension: str) -> str:
    """Normalize a component, operation or condition label to its canonical key.

    Only aliases explicitly listed in the shared vocabulary are mapped. Words in
    other languages or custom labels keep their own normalized key; they are
    never treated as translations of a taxonomy value.
    """
    normalized = slug(value)
    normalized = ALIASES.get(dimension, {}).get(normalized, normalized)
    decomposed = (
        unicodedata.normalize("NFKD", normalized).encode("ascii", "ignore").decode()
    )
    safe = re.sub(r"[^a-z0-9_]+", "_", decomposed).strip("_")
    return safe[:64] or "unknown"


def canonical_target_id(label: str) -> str:
    """Return the stable canonical ID that the workflow derives from a label."""
    digest = hashlib.sha256(slug(label).encode()).hexdigest()[:12]
    return f"target_{digest}"


def normalized_reference(value: str) -> str:
    """Case-, accent-, spacing- and punctuation-insensitive reference form."""
    folded = (
        unicodedata.normalize("NFKD", clean(value)).encode("ascii", "ignore").decode()
    )
    return re.sub(r"[^a-z0-9]+", "_", folded).strip("_")


def target_reference_hints(targets: Iterable[Target]) -> tuple[str, ...]:
    """Bounded `id (label)` hints for recovery from the authorized scope only."""
    return tuple(f"{item.id} ({item.label})" for item in targets)[:MAX_REFERENCE_HINTS]


def reference_collisions(targets: Iterable[Target]) -> tuple[str, ...]:
    """Return normalized forms shared by more than one target's ID or label."""
    owners: dict[str, set[str]] = {}
    for target in targets:
        for form in {
            normalized_reference(target.id),
            normalized_reference(target.label),
        }:
            if form:
                owners.setdefault(form, set()).add(target.id)
    return tuple(sorted(form for form, ids in owners.items() if len(ids) > 1))


class TargetResolver:
    """Resolve a target reference within one persisted authorization scope."""

    def __init__(self, scope: SessionScope) -> None:
        self.scope = scope
        self.targets = scope.targets
        self._by_id = {item.id: item for item in scope.targets}
        self._by_label: dict[str, list[Target]] = {}
        self._by_form: dict[str, dict[str, Target]] = {}
        for item in scope.targets:
            self._by_label.setdefault(item.label, []).append(item)
            for form in {
                normalized_reference(item.id),
                normalized_reference(item.label),
                normalized_reference(slug(item.label)),
            }:
                if form:
                    self._by_form.setdefault(form, {})[item.id] = item

    @property
    def hints(self) -> tuple[str, ...]:
        return target_reference_hints(self.targets)

    def _error(self, code: str, message: str, field: str | None) -> SessionError:
        return SessionError(code, message, field=field, valid_references=self.hints)

    def resolve(self, reference: str, *, field: str | None = None) -> Target:
        """Map an exact ID, exact label or unambiguous normalized form to a target."""
        value = reference.strip()
        candidates: list[Target] = [
            *([self._by_id[value]] if value in self._by_id else []),
            *self._by_label.get(value, []),
            *self._by_form.get(normalized_reference(value), {}).values(),
        ]
        matches: dict[str, Target] = {item.id: item for item in candidates}
        if len(matches) > 1:
            # An ID, label or normalized form shared by different targets is
            # never resolved by preference; the caller must use one exact ID.
            raise self._error(
                "authorization_ambiguous_target",
                "The target reference matches more than one authorized target. Use one of the canonical target IDs returned by BugAtlas.",
                field,
            )
        if matches:
            return next(iter(matches.values()))
        raise self._error(
            "authorization_unknown_target",
            "The target is not in the authorized session scope. Use a returned canonical target ID or an authorized target label; observations cannot add targets.",
            field,
        )

    def resolve_key(self, reference: str) -> str:
        """Resolve a low-level key, returning it unchanged when it is unknown.

        Unknown keys stay visible to the existing out-of-scope classification
        instead of being silently mapped to a different authorized target.
        """
        if reference in self._by_id:
            return reference
        matches = self._by_form.get(normalized_reference(reference), {})
        if len(matches) > 1:
            raise self._error(
                "authorization_ambiguous_target",
                "The normalized target key matches more than one authorized target. Use one canonical target ID from the session scope.",
                "change.context.surfaces.target",
            )
        return next(iter(matches)) if matches else reference


def resolve_surface(scope: SessionScope, surface: Surface) -> Surface:
    """Apply the shared target and vocabulary resolution to a context surface.

    Exact keys always win, so legacy sessions with custom keys are unchanged.
    An alias is applied only when it lands on a key already authorized for the
    resolved target; otherwise the original key is kept and classified as out
    of scope by the existing policy.
    """
    target_key = TargetResolver(scope).resolve_key(surface.target)
    target = next((item for item in scope.targets if item.id == target_key), None)
    if target is None:
        return surface.model_copy(update={"target": target_key})

    def resolved(
        value: str | None, dimension: str, allowed: tuple[str, ...]
    ) -> str | None:
        if value is None or value in allowed:
            return value
        candidate = canonical_term(value, dimension)
        return candidate if candidate in allowed else value

    return surface.model_copy(
        update={
            "target": target_key,
            "component": resolved(surface.component, "components", target.components),
            "operation": resolved(surface.operation, "operations", target.operations),
            "condition": resolved(surface.condition, "conditions", target.conditions),
        }
    )
