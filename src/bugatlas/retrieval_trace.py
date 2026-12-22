"""Off-by-default trace of how ``explore_next`` chose its suggestions.

Set ``BUGATLAS_RETRIEVAL_TRACE`` to a local file path (or assign ``SINK`` a
list in tests and evaluation scripts) to record, per query, every stage a
candidate passed or left: the planner funnel (generated, dropped and why,
"strong" set), the ranked anchored list, the guidance-scope filter, the cut
by ``limit`` and the cut by the shortlist byte ceiling.

Nothing is added to any response, and nothing is written when neither is set.
Records carry IDs, sources, pattern IDs, surfaces, positions and reasons; free
text is cut to 80 characters and observation text is never copied.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any

ENV = "BUGATLAS_RETRIEVAL_TRACE"

# Tests and evaluation scripts may set this to a list; each query appends one record.
SINK: list[dict[str, Any]] | None = None

_events: ContextVar[list[dict[str, Any]] | None] = ContextVar(
    "bugatlas_retrieval_trace", default=None
)


def enabled() -> bool:
    return SINK is not None or bool(os.environ.get(ENV))


def note(event: str, **data: Any) -> None:
    """Add one stage to the current query's record; a no-op when tracing is off."""
    events = _events.get()
    if events is not None:
        events.append({"event": event, **data})


def short(text: str | None, size: int = 80) -> str | None:
    if text is None:
        return None
    return text if len(text) <= size else text[: size - 1] + "…"


@contextmanager
def query(tool: str, **meta: Any) -> Iterator[None]:
    """Collect the stages of one query; write them out when it ends."""
    if not enabled():
        yield
        return
    from . import hypothesis_planner

    events: list[dict[str, Any]] = []
    token = _events.set(events)
    previous = hypothesis_planner.PLANNER_TRACE
    hypothesis_planner.PLANNER_TRACE = events
    try:
        yield
    finally:
        hypothesis_planner.PLANNER_TRACE = previous
        _events.reset(token)
        record = {"tool": tool, **meta, "events": events}
        if SINK is not None:
            SINK.append(record)
        path = os.environ.get(ENV)
        if path:
            with Path(path).open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
