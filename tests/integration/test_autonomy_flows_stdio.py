"""The seven agent-autonomy flows over a real STDIO server (fictional data only).

The flows live in ``evaluation/phase-autonomy/flows.py`` so the same run can be
reproduced and printed outside pytest.
"""

import asyncio
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "evaluation" / "phase-autonomy"))
import flows


def run(name, tmp_path):
    return asyncio.run(flows.FLOWS[name](tmp_path))


def test_flow_1_recommendation_accepted(tmp_path):
    result = run("1_recommendation_accepted", tmp_path)
    assert result["explored"]["offers_investigated"] == 1
    assert result["offered_not_executed"] == result["offers"] - 1
    # Its only gap is the authorized pair nobody tested, not the skipped offer.
    assert result["status"] == "completed_with_gaps" and result["areas_untouched"] == 1


@pytest.mark.parametrize(
    "name", ["2_recommendation_ignored", "7_no_catalog_contribution"]
)
def test_flows_2_and_7_offers_ignored_own_tests_complete(tmp_path, name):
    result = run(name, tmp_path)
    assert result["offers"] and result["offered_not_executed"] == result["offers"]
    assert result["explored"]["offers_investigated"] == 0
    assert result["explored"]["independent_discoveries"] >= 2
    assert result["status"] == "completed" and result["optional_offers_named_apart"]
    assert result["rejected"] == {}
    assert result["calls"] == {
        "get_catalog_info": 1,
        "start_exploration": 1,
        "explore_next": 1,
        "record_outcomes": 1,
        "finish_exploration": 1,
    }


def test_flow_3_spontaneous_exploration(tmp_path):
    result = run("3_spontaneous_exploration", tmp_path)
    assert result["suspected_then_confirmed"] == [
        "suspected_defect",
        "confirmed_defect",
    ]
    assert result["explored"]["offered"] == 0 and result["findings"] == 1
    assert result["rejected"] == {}


def test_flow_4_survey_divergence(tmp_path):
    result = run("4_survey_divergence", tmp_path)
    assert result["chosen"] != result["first_ranked"]
    assert result["executed"] == 1 and result["rejected"] == {}
    assert "Advisory" in result["grants"]


def test_flow_5_scope_protection(tmp_path):
    result = run("5_scope_protection", tmp_path)
    assert [tuple(r[2:]) for r in result["refused"]] == [("authorization", False)] * 3
    assert result["executed"] == 1
    # Refused attempts stay visible until reconciled; they never become work.
    assert result["explored"]["unresolved_results"] == 3


def test_flow_6_recovery(tmp_path):
    result = run("6_recovery", tmp_path)
    assert result["digest_kept"] and {"delete", "system_update"} <= set(
        result["excluded"]
    )
    assert result["executed"] == 1 and result["explored"]["observations"] == 2
