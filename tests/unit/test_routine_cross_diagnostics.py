"""Cross-field routine outcome errors name the field, expected shape and an example."""

from __future__ import annotations

from bugatlas.diagnostics import _routine_cross


def _issue(message: str) -> dict[str, object]:
    return {"ctx": {"error": ValueError(message)}}


def test_blocked_and_origin_messages_are_specific() -> None:
    blocked = _routine_cross(_issue("blocked needs blocked_reason"))
    assert blocked is not None
    assert "blocked_reason" in str(blocked)
    origin = _routine_cross(_issue("Give exactly one of candidate or discovery"))
    assert origin is not None
    assert "discovery" in str(origin)


def test_unknown_messages_stay_generic() -> None:
    assert _routine_cross(_issue("something unrelated")) is None
