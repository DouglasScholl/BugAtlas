"""When is an in-flight reading allowed to count as settled (TASK-072, fictional)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from bugatlas.domain_intelligence import fold, in_flight, norm, wait_elapsed


def record(text: str, state: str | None = None) -> SimpleNamespace:
    fields = dict.fromkeys(
        (
            "detail",
            "value",
            "entity_id",
            "attribute",
            "component",
            "operation",
            "condition",
        )
    )
    return SimpleNamespace(
        observation=SimpleNamespace(subject=text, state=state, **fields)
    )


def in_flight_for(text: str, state: str | None = None, limits: str = "") -> bool:
    item = record(text, state)
    cited = (record(limits),) if limits else ()
    return in_flight(item, fold(text), cited)


@pytest.mark.parametrize(
    "text",
    [
        "Job is processing after 2 minutes",  # a duration alone proves nothing
        "Job is processing for 3 hours",
        "Job is processing",
        "Import is pending since 5 minutes",
        "Job processando ha 15 minutos",  # no documented limit, Portuguese
        "Job is processing (documented delay up to 10 minutes)",  # limit, no age
        "Job is processing after 5 minutes (documented 10 minutes)",  # still valid
        "Job is processing after 10 minutes, documented limit is 10 minutes",  # equal
        "Job processando ha 5 minutos, prazo documentado de 10 minutos",
        "Queue is waiting, expected within 1 hour",
    ],
)
def test_still_in_flight_without_evidence_the_wait_is_over(text: str) -> None:
    assert in_flight_for(text)


@pytest.mark.parametrize(
    "text",
    [
        "Job is processing after 15 minutes, documented limit is 10 minutes",
        "Job is processing, exceeded the documented window",
        "Job is processing and the deadline has passed",
        "Job still pending, SLA breached",
        "Job is pending, timed out",
        "Job processando ha 15 minutos, prazo documentado de 10 minutos",
        "Job processando, prazo vencido",
        "Job processando, passou do prazo",
        "Job is queued after 2 hours (expected up to 30 minutes)",
    ],
)
def test_wait_is_over_with_evidence(text: str) -> None:
    assert not in_flight_for(text)


@pytest.mark.parametrize(
    "text",
    [
        "Job is no longer processing",
        "Queue is not pending",
        "Nothing is queued",
        "Fila sem itens pendentes",
        "Job nao esta processando",
    ],
)
def test_negated_in_flight_words_do_not_count(text: str) -> None:
    assert not in_flight_for(text)


def test_documented_limit_may_come_from_another_cited_reading() -> None:
    reading = "Job is processing after 15 minutes"
    assert in_flight_for(reading)
    assert not in_flight_for(
        reading, limits=reading + " Documented delay up to 10 minutes"
    )


def test_state_field_alone_marks_a_reading_in_flight() -> None:
    assert in_flight_for("Report shows a status", state="processing")
    assert not in_flight_for("Report shows a status", state="completed")


def test_wait_elapsed_needs_both_age_and_limit() -> None:
    assert not wait_elapsed(norm("after 3 hours"), norm("after 3 hours"))
    assert not wait_elapsed(
        norm("documented 10 minutes"), norm("documented 10 minutes")
    )


@pytest.mark.parametrize(
    "text",
    [
        "Job processing; not overdue",
        "Job processing; never timed out",
        "Job processing; has not timed out",
        "Job processing; not yet past the documented deadline",
        "Job processando; prazo nao vencido",
        "Job processando; nao excedeu o prazo",
        "Job processing; the deadline has not passed",
        "Job processing; SLA not breached",
    ],
)
def test_a_denied_expiration_does_not_release_the_guard(text: str) -> None:
    assert in_flight_for(text)


@pytest.mark.parametrize(
    ("text", "limits", "released"),
    [
        ("Job processing for 0.5 hours", "documented limit 2 hours", False),
        ("Job processing for 2.5 hours", "documented limit 2 hours", True),
        ("Job processing for 3 hours", "documented limit 1.5 hours", True),
        ("Job processing for 1 hour", "documented limit 1.5 hours", False),
        ("Job processando ha 0,5 horas", "prazo documentado de 2 horas", False),
        ("Job processando ha 3 horas", "prazo documentado de 1,5 horas", True),
        (
            "Job processing for 1 hour 15 minutes",
            "documented limit 1 hour 30 minutes",
            False,
        ),
        (
            "Job processing for 1 hour 45 minutes",
            "documented limit 1 hour 30 minutes",
            True,
        ),
        ("Job processing for 15min", "documented limit 10min", True),
        ("Job processing for 5min", "documented limit 10min", False),
        ("Job processing for 3h", "documented limit 2h", True),
        ("Job processing for 90 seconds", "documented limit 1 minute", True),
    ],
)
def test_durations_are_read_with_their_decimals_units_and_parts(
    text: str, limits: str, released: bool
) -> None:
    assert in_flight_for(text, limits=limits) is (not released)
