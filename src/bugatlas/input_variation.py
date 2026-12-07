"""Small reproducible variation plans derived from observed input dimensions."""

from __future__ import annotations

import json
from itertools import product
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .sessions.observations import InputDimension, Scalar

VariationKind = Literal[
    "equivalence_class",
    "boundary",
    "interior",
    "valid",
    "invalid",
    "pairwise",
    "state_dependent",
    "operation_sequence",
    "metamorphic",
]
VariationStatus = Literal[
    "proposed", "executed", "passed", "failed", "blocked", "inconclusive", "untested"
]


class VariationCase(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    kind: VariationKind
    status: VariationStatus = "proposed"
    values: dict[str, Scalar] = Field(default_factory=dict)
    sequence: tuple[str, ...] = ()
    comparison: str | None = None
    assumptions: tuple[str, ...] = ()
    observation_dimensions: tuple[str, ...] = ()


class VariationPlan(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    cases: tuple[VariationCase, ...]
    omitted: tuple[str, ...]
    assumptions: tuple[str, ...]
    pairwise_bounded: bool
    estimated_setup_operations: int | None = Field(default=None, ge=0)
    estimated_verification_checks: int | None = Field(default=None, ge=0)


def _stable_case(
    kind: VariationKind,
    values: dict[str, Scalar],
    sequence: tuple[str, ...],
    comparison: str | None,
) -> str:
    payload = json.dumps(
        [kind, values, sequence, comparison],
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    import hashlib

    return "VAR-" + hashlib.sha256(payload.encode()).hexdigest()[:20]


def _adjacent(value: Scalar) -> tuple[Scalar, ...]:
    # An integer step is a generic test convention; it is disclosed on each case.
    if isinstance(value, int) and not isinstance(value, bool):
        return (value - 1, value + 1)
    return ()


def plan_variations(
    dimensions: tuple[InputDimension, ...],
    *,
    budget: int = 24,
    state_values: tuple[str, ...] = (),
    relationships: tuple[str, ...] = (),
) -> VariationPlan:
    """Plan deduplicated examples without inferring undocumented business limits."""
    cap = min(max(budget, 1), 64)
    cases: list[VariationCase] = []
    omitted: list[str] = []
    assumptions: list[str] = []
    sequence_count = sum(min(len(item.operation_sequences), 1) for item in dimensions)
    late_reserve = (
        min(len(state_values), 2) + min(sequence_count, 1) + min(len(relationships), 1)
    )
    early_reserve = late_reserve + int(len(dimensions) > 1)
    case_limit = cap - min(max(0, cap - 1), early_reserve) if early_reserve else cap

    def add(
        kind: VariationKind,
        values: dict[str, Scalar],
        *,
        sequence: tuple[str, ...] = (),
        comparison: str | None = None,
        assumption: str | None = None,
        dims: tuple[str, ...] = (),
    ) -> None:
        if len(cases) >= case_limit:
            omitted.append(f"{kind}: execution budget reached")
            return
        case_id = _stable_case(kind, values, sequence, comparison)
        if any(item.id == case_id for item in cases):
            return
        used = (assumption,) if assumption else ()
        cases.append(
            VariationCase(
                id=case_id,
                kind=kind,
                values=values,
                sequence=sequence,
                comparison=comparison,
                assumptions=used,
                observation_dimensions=dims,
            )
        )
        if assumption:
            assumptions.append(assumption)

    axes: list[tuple[str, tuple[Scalar, ...], str]] = []
    for dimension in sorted(dimensions, key=lambda item: item.name.casefold()):
        name = dimension.name
        choices: list[tuple[Scalar, VariationKind]] = []
        for group in dimension.equivalence_classes:
            if group.values:
                class_kind: VariationKind = (
                    "invalid"
                    if "invalid" in group.label.casefold()
                    else "equivalence_class"
                )
                for value in group.values[:2]:
                    choices.append((value, class_kind))
            else:
                omitted.append(
                    f"{name}/{group.label}: class has no representative value"
                )
        for boundary in dimension.boundaries:
            if boundary.value is not None:
                choices.append((boundary.value, "boundary"))
                if boundary.kind in {"minimum", "maximum"}:
                    for value in _adjacent(boundary.value):
                        choices.append((value, "boundary"))
                        assumption = f"Adjacent numeric cases for {name} assume an integer increment of one; confirm the input's unit and precision."
                        # Attached below to ensure this testing convention is visible.
                        add(
                            "boundary",
                            {name: value},
                            assumption=assumption,
                            dims=(name,),
                        )
            if boundary.kind in {"below", "above"} and boundary.value is not None:
                add(
                    "invalid",
                    {name: boundary.value},
                    comparison="This value is recorded as below or above a boundary; only a stated constraint can define whether it must be rejected.",
                    dims=(name,),
                )
            elif boundary.kind in {"empty", "null", "zero"}:
                boundary_value: Scalar = (
                    ""
                    if boundary.kind == "empty"
                    else (None if boundary.kind == "null" else 0)
                )
                choices.append((boundary_value, "boundary"))
        for index, value in enumerate(dimension.supported_values[:4]):
            choices.append(
                (
                    value,
                    "interior"
                    if 0 < index < len(dimension.supported_values[:4]) - 1
                    else "valid",
                )
            )
        # Preserve first occurrence and value type while avoiding bool/int collisions.
        unique: dict[str, tuple[Scalar, VariationKind]] = {}
        for value, kind in choices:
            unique.setdefault(
                json.dumps(value, sort_keys=True, ensure_ascii=False), (value, kind)
            )
        bounded = tuple(item[0] for item in list(unique.values())[:4])
        for value, kind in list(unique.values())[:6]:
            add(kind, {name: value}, dims=(name,))
        if bounded:
            axes.append((name, bounded, "observed"))
        else:
            omitted.append(f"{name}: no supported values or structured representatives")

    # A bounded covering of pairs, not a claim of complete pairwise coverage.
    pairwise_created = False
    case_limit = cap - min(max(0, cap - 1), late_reserve) if late_reserve else cap
    for left_index, (left_name, left_values, _) in enumerate(axes):
        for right_name, right_values, _ in axes[left_index + 1 :]:
            before = len(cases)
            for left_value, right_value in product(left_values[:2], right_values[:2]):
                add(
                    "pairwise",
                    {left_name: left_value, right_name: right_value},
                    dims=(left_name, right_name),
                )
            pairwise_created = pairwise_created or len(cases) > before
    # Keep at least one slot for each available state, sequence, or metamorphic class.
    case_limit = cap
    if state_values:
        for state in state_values[:4]:
            add(
                "state_dependent",
                {"state": state},
                comparison="Repeat the same supported operation from each observed state.",
                dims=("state",),
            )
    for dimension in dimensions:
        for sequence in dimension.operation_sequences[:4]:
            add(
                "operation_sequence",
                {},
                sequence=sequence,
                comparison="Compare final states only when requirements say these sequences are equivalent.",
                dims=(dimension.name,),
            )
    for relation in relationships[:4]:
        if relation in {"shared_data", "derived_calculation", "workflow_transfer"}:
            add(
                "metamorphic",
                {},
                comparison=f"Compare outputs before and after a controlled, supported transformation related to {relation}; expected direction requires a stated rule.",
                dims=(),
            )

    if (
        not axes
        and not state_values
        and not any(item.operation_sequences for item in dimensions)
    ):
        assumptions.append(
            "No structured values or constraints were observed; discover supported inputs before choosing values."
        )
    # Valid/invalid classes are emitted only from observed classes and boundaries.
    # Unknown constraint language never becomes an assumed validation rule.
    invalid_available = any(
        boundary.kind in {"below", "above", "empty", "null"}
        for item in dimensions
        for boundary in item.boundaries
    )
    if not invalid_available:
        omitted.append(
            "invalid input classes: no explicitly observed invalid boundary or class"
        )
    return VariationPlan(
        cases=tuple(cases),
        omitted=tuple(dict.fromkeys(omitted)),
        assumptions=tuple(dict.fromkeys(assumptions)),
        pairwise_bounded=pairwise_created,
        estimated_setup_operations=sum(max(1, len(case.sequence)) for case in cases),
        estimated_verification_checks=len(cases),
    )
