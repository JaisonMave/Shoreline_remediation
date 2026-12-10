"""V8.2 audit follow-up: Advisor option profile (WP07), recovery PAH-decline extrapolation label (WP08), Studio guards (WP09).
Presentation wiring only; not scientific validation. Run: python -m pytest tests/test_v8_2_advisor_recovery_studio.py
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import advisor_view as AV, recovery_view as RV  # noqa: E402
from src.shoreline_remediation.scenario_studio import quick as Q  # noqa: E402


def test_profile_rows_carry_harm_prerequisite_evidence_and_quantitative_status():
    codes = list(AV.matrix_rows("10A"))
    rows = AV.option_profile_rows(codes, "10A", {"planting (after mechanical cleanup)": "Conditional"})
    assert len(rows) == len(codes) and rows
    for r in rows:
        assert set(r) >= {"Option", "Potential harm", "Prerequisite", "Evidence strength", "Quantitative effect", "Assessment category"}
        assert r["Potential harm"] and r["Quantitative effect"]
    by = {r["Option"]: r for r in rows}
    assert by["Planting (after mechanical cleanup)"]["Prerequisite"] == "presupposes Mechanical removal"
    assert by["Solidifiers"]["Prerequisite"] == "none recorded"


def test_quantitative_effect_text_never_overstates():
    assert AV.quantitative_effect_text("none").startswith("None")
    assert AV.quantitative_effect_text("M1 (descriptive only): x").startswith("Descriptive only")
    assert AV.quantitative_effect_text("M2: y").startswith("Comparison passed a method")


def test_no_response_stage_grouping_is_invented():
    assert "does not record" in AV.RESPONSE_STAGE_LIMITATION
    assert not any("immediate" in k.lower() for r in AV.option_profile_rows(list(AV.matrix_rows("10A")), "10A") for k in r)


def test_pah_decline_extrapolation_is_labelled_outside_station_area_and_numbers_unchanged():
    inside = RV.pah_decline_panel("Heavy")
    out = RV.pah_decline_panel("Heavy", ["site lies outside the area of the Deepwater Horizon PAH stations"])
    if inside.series:
        assert inside.series[0].evidence.startswith("Validated within Deepwater Horizon")
        assert out.series[0].evidence.startswith("Experimental: extrapolation")
        assert "not a validated prediction" in out.series[0].evidence
        assert inside.series[0].points == out.series[0].points


def test_pah_scope_reasons_flag_far_sites_and_missing_coordinates():
    assert RV.pah_scope_reasons({"lat": 29.3, "lon": -94.9}, "Heavy")        # Texas coast: outside the DWH station box
    assert RV.pah_scope_reasons({}, "Heavy")
    assert isinstance(RV.pah_scope_reasons({"lat": 29.45, "lon": -89.9}, "Heavy"), list)


def test_studio_untouched_intervention_starters_are_labelled_illustrative_not_evidence():
    assert "illustrative" in Q.STARTER_NOTE and "not measured" in Q.STARTER_NOTE
    assert Q.INTERVENTION_BASIS.startswith("User assumption")
