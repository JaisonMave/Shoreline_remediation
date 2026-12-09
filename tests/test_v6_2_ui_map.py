"""V6.2 Session 5 (UI-B): comprehensive-map habitat check, abstention rules, D4 references, ?focus= deep link.

Software checks only. Nothing here validates a model; the references are post-hoc comparisons on opened data."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
APP = str(ROOT / "src" / "shoreline_remediation" / "dashboard.py")

from src.shoreline_remediation import (atlas_habitat as AH, atlas_points as AP, point_forecasts as PF,  # noqa: E402
                                       regional_baselines as RB, ui_atlas as UA, ui_status as S)

SUMMARY = pd.read_csv(ROOT / "results" / "v6_2_regional" / "benchmarks" / "summary.csv")
INV = pd.read_csv(ROOT / "data" / "external" / "map_points_v6_2" / "qualified_inventory.csv", keep_default_na=False)
LA_ID = "la:8018_32612"                                           # Bay Jimmy worked example
GB_QUALIFIED = "GB-1.0:3669_33627"
GB_NON_MARSH = "GB-1.0:3639_33626"


def _first(category: str, location: str | None = None, exclude_gb: bool = False) -> str:
    g = INV[INV.habitat_category == category]
    if location:
        g = g[g.location_id == location]
    if exclude_gb:
        g = g[g.location_id != "GB-1.0"]
    return g.iloc[0].point_id


INTL_UNCERTAIN = _first("probable_marsh_edge", exclude_gb=True)
NON_MARSH_INTL = _first("non_marsh_shoreline", "INTL-HEBEI-TAEAN")


def _tx_valid() -> str:
    d = AP.load_points()
    return d[(d.location_id == "texas") & d.inputs_valid.astype(bool)].iloc[0].point_id


def _decide(pid: str) -> dict:
    p = AP.point_by_id(pid)
    loc = AP.location(p["location_id"])
    f = PF.forecast_point(p, loc.calibration)
    hq = AH.point_habitat(p, loc.kind)
    return RB.primary_decision(p, loc.kind, hq["habitat_key"], f)


# --- regional_baselines: values traced to summary.csv ---------------------------------------------------------------

def _mae(ds, pred):
    return float(SUMMARY[(SUMMARY.dataset == ds) & (SUMMARY.predictor == pred)].MAE.iloc[0])


def test_texas_references_are_the_summary_values():
    r = RB.references("texas")
    by = {x["key"]: x for x in r["rows"]}
    assert r["available"] and r["n_units"] == 278 and "2012 to 2018" in r["period"]
    assert by["no_change"]["mae"] == pytest.approx(_mae("TX_TXY3_2018", "B0")) == pytest.approx(1.946, abs=1e-3)
    assert by["edge_loss_v1"]["mae"] == pytest.approx(2.129, abs=1e-3) and not r["model_beats_no_change"]
    assert by["regional_mean"]["mae"] == pytest.approx(_mae("TX_TXY3_2018", "B2"))
    assert "no change had a lower error" in RB.reference_sentence(r)


def test_texas_observed_mean_matches_the_stored_cell_outcomes():
    cells = pd.read_csv(ROOT / "results" / "txy_edge_v3" / "cell_results.csv")
    assert RB.observed_mean_rate("TX_TXY3_2018") == pytest.approx(cells.rate_2018.mean(), abs=1e-9)


def test_grand_bay_references_are_the_summary_values():
    r = RB.references("GB-1.0")
    by = {x["key"]: x for x in r["rows"]}
    assert r["n_units"] == 11 and r["model_beats_no_change"]
    assert by["edge_loss_v1"]["mae"] == pytest.approx(0.751, abs=1e-3) and by["no_change"]["mae"] == pytest.approx(2.009, abs=1e-3)
    assert by["regional_mean"]["value"] == pytest.approx(2.009, abs=1e-3)       # = -mean signed error of "no change"


def test_louisiana_references_and_unknown_regions():
    assert RB.references("louisiana:breton")["n_units"] == 8592
    for loc in ("GV-1.0", "INTL-HEBEI-TAEAN", "INTL-B120-RAMISLAND", "nowhere", None):
        r = RB.references(loc)
        assert r["available"] is False and "Not available" in r["text"] and r["rows"] == []


def test_every_reference_number_exists_in_the_summary_file():
    for loc in ("texas", "GB-1.0", "louisiana:barataria"):
        r = RB.references(loc)
        for row in r["rows"]:
            assert any(abs(SUMMARY.MAE - row["mae"]) < 1e-12)


# --- habitat key mapping on real inventory rows -----------------------------------------------------------------------

def test_qualification_maps_real_inventory_rows_to_habitat_keys():
    expect = {"qualified_marsh_edge": "qualified", "probable_marsh_edge": "uncertain", "non_marsh_shoreline": "not_applicable"}
    for cat, key in expect.items():
        q = AH.qualification(_first(cat))
        assert q["habitat_key"] == key and q["category"] == cat and q["habitat_key"] in S.HABITAT
    assert AH.qualification(NON_MARSH_INTL)["forecast_allowed"] is False and AH.qualification(GB_QUALIFIED)["reasons"]
    assert AH.qualification(LA_ID) is None and AH.qualification("nope") is None


def test_every_inventory_point_is_on_the_map_and_keys_are_complete():
    d = AP.load_points()
    ext = d[d.status == "external_point"]
    keys = AH.habitat_keys(ext.point_id, ext.location_id, ["external"] * len(ext))
    assert len(keys) == 259 and set(keys) <= set(S.HABITAT)
    assert AH.habitat_keys([LA_ID, "x"], ["l", "l"], ["louisiana_basin", "external"]) == ["qualified", "missing"]
    assert AH.point_habitat({"point_id": "x"}, "external")["habitat_key"] == "missing"


def test_layer_frame_colours_follow_the_habitat_check():
    f = UA._layer_frame()
    assert set(f.check) <= {S.habitat_label(k) for k in S.HABITAT}
    assert len(f) > 0 and (f.forecast.isin(["validated forecast available", "no validated forecast"])).all()
    assert "Small dot" in UA.legend_html() and "study location" in UA.legend_html().lower() and "80 percent" in UA.legend_html()


# --- abstention rules ------------------------------------------------------------------------------------------------

def test_louisiana_in_scope_cell_shows_a_validated_number():
    d = _decide(LA_ID)
    assert d["mode"] == RB.VALIDATED and d["number"]["grade"] == PF.EL_VALIDATED and d["number"]["rate"] is not None


@pytest.mark.parametrize("pid", [_tx_valid(), GB_QUALIFIED, INTL_UNCERTAIN, GB_NON_MARSH, NON_MARSH_INTL])
def test_every_other_point_abstains_with_a_plain_reason(pid):
    d = _decide(pid)
    assert d["mode"] == RB.ABSTAIN and d["number"] is None and d["reason"].startswith("No validated forecast")


def test_non_marsh_and_failed_input_points_have_no_research_numbers():
    why = RB.research_reasons("GB-1.0", "external", "not_applicable")
    assert why["represented"] is False and "do not represent" in why["edge_loss"]
    assert RB.research_reasons("texas", "texas", "qualified")["edge_loss"].startswith("Extrapolation: in Texas no change beat it")
    assert "11 units" in RB.research_reasons("GB-1.0", "external", "uncertain")["edge_loss"]


# --- ?focus= deep link ------------------------------------------------------------------------------------------------

def test_parse_focus_accepts_point_and_cell_ids_and_ignores_unknown():
    assert UA.parse_focus(LA_ID) == LA_ID and UA.parse_focus("8018_32612") == LA_ID
    assert UA.parse_focus(GB_QUALIFIED) == GB_QUALIFIED
    assert UA.parse_focus(["tx:" + _tx_valid().split(":")[1]]) == _tx_valid()
    for bad in (None, "", "nope", "la:", "x" * 200, 5):
        assert UA.parse_focus(bad) is None


def _app(focus: str | None, page: str = "landing") -> AppTest:
    at = AppTest.from_file(APP, default_timeout=300)
    at.query_params["page"] = page
    if focus:
        at.query_params["focus"] = focus
    at.run()
    assert not at.exception, at.exception
    return at


def _text(at) -> str:
    return " ".join([m.value for m in at.markdown] + [c.value for c in at.caption] + [i.value for i in at.info]
                    + [e.label for e in at.expander])


def test_focus_selects_a_louisiana_cell_with_a_validated_primary_number():
    at = _app(LA_ID)
    assert at.session_state[UA.SEL] == LA_ID and at.session_state[UA.FOCUS] == "point"
    assert at.metric[0].label == PF.EL_NAME
    assert "Research comparison (not an operational forecast)" in _text(at) and "Validated within scope" in _text(at)


def test_focus_grand_bay_abstains_and_shows_d4_references_and_research_section():
    at = _app(GB_QUALIFIED)
    t = _text(at)
    assert at.session_state[UA.SEL] == GB_QUALIFIED
    assert "No validated forecast for this location" in t and "Research comparison (not an operational forecast)" in t
    assert "Habitat check" in t and "Simple local references" in t
    assert [m.label for m in at.metric][:3] == [PF.EL_NAME, PF.HT_NAME, "No change"]      # research numbers only


def test_focus_texas_and_international_and_non_marsh():
    t = _text(_app(_tx_valid()))
    assert "No validated forecast" in t and "no change had a lower error than the model" in t
    t = _text(_app(INTL_UNCERTAIN))
    assert "Not available" in t or "not available" in t
    at = _app(NON_MARSH_INTL)
    assert not at.metric and "do not represent this habitat" in _text(at)


def test_unknown_focus_shows_a_gentle_notice_and_selects_nothing():
    at = _app("no-such-point")
    assert UA.SEL not in at.session_state or at.session_state[UA.SEL] is None
    assert "was not found on the map" in _text(at)


def test_existing_studio_link_still_opens_studio_with_its_point():
    at = AppTest.from_file(APP, default_timeout=300)
    at.query_params["page"] = "studio"
    at.query_params["qlat"], at.query_params["qlon"], at.query_params["qshore"] = "29.4", "-89.9", "marsh"
    at.run()
    assert not at.exception, at.exception
