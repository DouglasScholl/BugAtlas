"""When is an in-flight reading allowed to count as settled (TASK-072, fictional)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from bugatlas.domain_intelligence import fold, in_flight, wait_elapsed


def record(text: str, state: str | None = None) -> SimpleNamespace:
    return SimpleNamespace(observation=SimpleNamespace(state=state, subject=text))


def in_flight_for(text: str, state: str | None = None, limits: str = "") -> bool:
    folded = fold(text)
    return in_flight(record(text, state), folded, fold(limits) if limits else folded)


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
    assert not wait_elapsed(fold("after 3 hours"), fold("after 3 hours"))
    assert not wait_elapsed(
        fold("documented 10 minutes"), fold("documented 10 minutes")
    )
