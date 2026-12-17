"""Counterfactual pilot accounting, with no corporate data."""

import runpy
from pathlib import Path

import pytest

module = runpy.run_path(
    str(Path(__file__).resolve().parents[2] / "scripts/evaluate-recovery.py")
)
compare = module["compare"]


def pilot():
    return [
        {
            "case": "fixture",
            "agent": "model",
            "replicate": "one",
            "version": "v1",
            "budget": "20",
            "split": "reserved",
            "arm": arm,
            "eligibility": "eligible",
            "retrieved": "atlas" in arm,
            "generated": "atlas" in arm,
            "authorized": True,
            "top3": "atlas" in arm,
            "selected": True,
            "executed": True,
            "registered": "atlas" in arm,
            "changed_choice": arm == "vault_atlas",
            "prior_choice": arm != "vault_atlas",
            "confirmed": False,
            "oracle_valid": True,
            "origin": "D" if arm == "vault_atlas" else "A",
            "calls": 2,
            "rejections": 0,
            "seconds": 10,
        }
        for arm in module["ARMS"]
    ]


def test_matched_arms_and_prospective_attribution():
    rows = pilot()
    result = compare(rows)
    assert result["reserved/vault_atlas"]["new_choices"] == 1
    assert result["reserved/browser"]["top3_per_eligible"] is None
    with pytest.raises(ValueError, match="matched"):
        compare(rows[:-1])
    rows[-1]["prior_choice"] = True
    with pytest.raises(ValueError, match="attribution"):
        compare(rows)


def test_blocked_case_does_not_inflate_recall():
    rows = pilot()
    for row in rows:
        row.update(
            eligibility="vetoed",
            executed=False,
            registered=False,
            authorized=False,
            selected=False,
            top3=False,
            changed_choice=False,
        )
    assert compare(rows)["reserved/atlas"]["top3_per_eligible"] is None
    rows[0].update(executed=True, selected=True, authorized=True)
    with pytest.raises(ValueError, match="eligibility"):
        compare(rows)


def test_controls_and_split_isolation():
    rows = pilot()
    for row in rows:
        row.update(
            eligibility="negative_control",
            changed_choice=False,
            selected=False,
            executed=False,
            registered=False,
        )
    result = compare(rows)["reserved/atlas"]
    assert result["correct_abstentions"] == result["false_top3"] == 1
    assert result["eligible"] == 0
    with pytest.raises(ValueError, match="splits"):
        compare(rows + [dict(row, split="development") for row in rows])
    rows[0]["origin"] = "C"
    with pytest.raises(ValueError, match="origin"):
        compare(rows)
