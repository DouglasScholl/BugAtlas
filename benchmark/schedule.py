"""Versioned deterministic pseudorandom execution-order generation."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from jsonschema import Draft202012Validator  # type: ignore[import-untyped]

SCHEDULE_ALGORITHM = "sha256-arm-ranking-v1"
ARMS = ("A", "B", "C")


def generate_schedule(block_ids: list[str], seed: str) -> dict[str, object]:
    """Generate one reproducible randomized A/B/C order for each matched block.

    Each arm's rank is the SHA-256 digest of the algorithm version, seed, block ID,
    and arm. Sorting those pseudorandom ranks gives an order that is stable across
    Python versions and platforms. A lexical arm tie-break makes the ordering total.
    """
    if not seed:
        raise ValueError("schedule seed must not be empty")
    if not block_ids:
        raise ValueError("at least one matched block is required")
    if any(not block_id.strip() for block_id in block_ids):
        raise ValueError("matched block IDs must not be empty")
    if len(block_ids) != len(set(block_ids)):
        raise ValueError("matched block IDs must be unique")

    orders: list[dict[str, object]] = []
    for block_id in sorted(block_ids):
        arms = sorted(
            ARMS,
            key=lambda arm: (
                hashlib.sha256(
                    f"{SCHEDULE_ALGORITHM}\0{seed}\0{block_id}\0{arm}".encode()
                ).hexdigest(),
                arm,
            ),
        )
        orders.append({"block_id": block_id, "randomized_order": arms})
    schedule: dict[str, object] = {
        "record_type": "execution_schedule",
        "schema_version": "1.0.0",
        "algorithm": SCHEDULE_ALGORITHM,
        "seed": seed,
        "orders": orders,
    }
    schema = json.loads(
        (
            Path(__file__).parent / "schemas" / "execution-schedule.v1.schema.json"
        ).read_text(encoding="utf-8")
    )
    Draft202012Validator(schema).validate(schedule)
    return schedule
