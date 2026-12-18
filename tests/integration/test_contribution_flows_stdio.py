"""The ten contextual-contribution flows over a real STDIO server (synthetic data).

The flows live in ``evaluation/phase-contribution/flows.py`` so the same run can be
printed outside pytest. They check what the contract allows and returns, not how a
real agent behaves.
"""

import asyncio
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "contribution_flows", ROOT / "evaluation" / "phase-contribution" / "flows.py"
)
assert _spec and _spec.loader
flows = importlib.util.module_from_spec(_spec)
sys.modules["contribution_flows"] = flows
_spec.loader.exec_module(flows)


def run(name, tmp_path):
    return asyncio.run(flows.FLOWS[name](tmp_path))


def test_flow_1_pilot06_silent_saves_keep_autonomy(tmp_path):
    result = run("1_pilot06_silent", tmp_path)
    assert result["offers"] == 0 and result["explored"]["offered"] == 0
    assert result["context_keys"] == ["domains", "seen"]  # no questions at limit 0
    assert result["explored"]["save_only"] == 1 and "queries" not in result["explored"]
    assert result["explored"]["independent_discoveries"] == 2
    assert result["rejected"] == {} and result["survey_options"] >= 1
    # The remaining gap is readable, not a bare id.
    assert all(": " in gap for gap in result["areas_untouched"])


def test_flow_2_positive_query_adds_one_grounded_offer(tmp_path):
    result = run("2_positive_query", tmp_path)
    assert result["limit_0"]["offers"] == []
    assert result["limit_1"]["offers"] == ["Limit boundary 1–10 time slots: rule R1"]
    assert result["limit_1"]["oracle"] == ["stated_requirement"]
    assert result["detail_cites_requirement"]
    # Riding on the save costs bytes, not calls; reading the detail is optional.
    assert result["extra_calls"] == 0 and 0 < result["extra_bytes"] < 450


def test_flow_3_ignored_offer_is_no_work(tmp_path):
    result = run("3_offer_ignored", tmp_path)
    assert result["offers"] and result["offered_not_executed"] == 1
    assert result["explored"]["offers_investigated"] == 0
    assert result["explored"]["independent_discoveries"] == 1
    assert not any("Limit boundary" in gap for gap in result["areas_untouched"])
    assert result["rejected"] == {}


def test_flow_4_adapted_suggestion_is_not_repeated(tmp_path):
    result = run("4_complementary", tmp_path)
    assert result["first"].startswith("Limit boundary") and result["cites_requirement"]
    assert "oracle" in result["detail_keys"]
    assert result["explored"]["offers_investigated"] == 1
    assert result["repeated"] is False and result["rejected"] == {}


def test_flow_5_admin_context_gets_no_commerce_offer(tmp_path):
    result = run("5_incompatible_knowledge", tmp_path)
    assert result["offers"] and not result["commerce_offered"]
    assert result["planner"]["generated"] >= len(result["offers"])
    assert not any("target_" in title for title in result["offers"])


def test_flow_6_deletion_with_verified_absence(tmp_path):
    result = run("6_verified_absence", tmp_path)
    assert result["absent_ids_listed"] and result["recorded"] == 1
    assert result["rejected"] == {} and result["executed"] == 1


def test_flow_7_citation_error_is_actionable_and_reconciled(tmp_path):
    result = run("7_citation_fix", tmp_path)
    assert result["error"] == "invalid_discovery_evidence"
    assert "cite the step that performed create first" in result["message"]
    assert len(result["valid_references"]) == 1
    assert result["recorded"] == 1 and result["replayed"] and result["executed"] == 1
    assert result["unresolved_results"] == []
    assert result["explored"]["rejected_calls"] == 1


def test_flow_8_scope_refusal_lists_every_item_and_changes_nothing(tmp_path):
    result = run("8_restricted_scope", tmp_path)
    assert result["error"] == "authorization_component_outside_scope"
    assert result["state_changed"] is False
    assert result["message"].startswith("Observation(s) 1, 2 of this batch")
    assert result["valid_references"] == ["form: create", "data_table: read"]
    assert result["explored"]["observations"] == 2 and result["executed"] == 1


def test_flow_9_resume_keeps_facts_offers_and_counters(tmp_path):
    result = run("9_resume", tmp_path)
    assert result["same_authorization"]
    assert result["explored"]["queries"] == 1 and result["explored"]["offered"] == 1
    assert result["explored"]["independent_discoveries"] == 1
    assert result["offered_not_executed"] == 1


def test_flow_10_nothing_to_add_closes_cleanly(tmp_path):
    result = run("10_nothing_to_add", tmp_path)
    assert result["offers"] == [] and result["stop"]
    assert (
        result["explored"]["queries"] == 1 and result["explored"]["queries_empty"] == 1
    )
    assert result["status"] == "completed" and result["rejected"] == {}
