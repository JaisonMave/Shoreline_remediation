"""V6.1 comprehensive map: points per location, forecasts from both models, the merged map and the Studio model reference.

Software checks only. A forecast shown here is never a validation: outside Louisiana every edge_loss_v1 number is an
extrapolation and HT-1.0 rev. 2 is a development model that did not pass its readiness gate.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
APP = str(ROOT / "src" / "shoreline_remediation" / "dashboard.py")

from src.shoreline_remediation import atlas_points as AP, point_forecasts as PF, site_evidence as SE  # noqa: E402
from src.shoreline_remediation.scenario_studio import equations as EQ, quick as Q, workspace as WS, editor as ED  # noqa: E402

EXT = ROOT / "data" / "external" / "map_points_v6_1_tm"              # the inventory the map uses (tidal-marsh rebuild)
EXT_RECORD = ROOT / "data" / "external" / "map_points_v6_1"         # first WorldCover-only build, kept as a record


def _point(location_id: str, marsh: bool = True) -> dict:
    d = AP.load_points()
    g = d[(d.location_id == location_id) & (d.marsh_edge == marsh) & (d.inputs_valid | (not marsh))]
    return g.iloc[0].to_dict()


# --- points ------------------------------------------------------------------------------------------------------

def test_every_location_has_points_and_its_own_colour():
    d = AP.load_points()
    assert set(d.location_id) == {loc.location_id for loc in AP.LOCATIONS}
    assert len({loc.colour for loc in AP.LOCATIONS}) == len(AP.LOCATIONS)
    counts = d.groupby("location_id").size()
    assert counts[[k for k in counts.index if k.startswith("louisiana:")]].sum() == 12696 and counts["texas"] == 350
    assert d.point_id.is_unique


def test_derived_points_carry_no_observation_and_their_files_match_checksums():
    d = AP.load_points()
    ext = d[d.status == "external_point"]
    assert len(ext) == 259 and ext.observed_rate.isna().all()
    assert set(ext.observed_label) == {"No observation at this derived point"}
    for folder in (EXT, EXT_RECORD):
        for line in (folder / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
            digest, name = line.split()
            assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest, (folder.name, name)
    raw = pd.read_csv(EXT / "points_inputs.csv")
    assert raw.water_1km_t0.between(0, 1).all() and raw.water_250m_t0.between(0, 1).all()
    assert raw.fetch_mean_m.between(0, 10000).all() and (raw.marsh_edge == (raw.tm_share_land >= 0.5)).all()


def test_nearest_point_matches_only_close_coordinates():
    p = _point("GB-1.0")
    assert AP.nearest_point(p["lat"], p["lon"])["point_id"] == p["point_id"]
    assert AP.nearest_point(0.0, 0.0) is None and AP.nearest_point("x", 1) is None


# --- forecasts ---------------------------------------------------------------------------------------------------

def test_non_marsh_point_gets_no_number_from_either_model():
    p = _point("GB-1.0", marsh=False)
    f = PF.forecast_point(p, None)
    assert f["edge_loss"] is None and f["ht"] is None and "not the salt-marsh edge" in f["blocked"]


@pytest.mark.parametrize("location_id", ["texas", "GB-1.0", "GV-1.0", "INTL-AMOCO-ILEGRANDE", "INTL-HEBEI-TAEAN"])
def test_outside_louisiana_both_models_forecast_and_neither_is_graded_validated(location_id):
    loc = AP.location(location_id)
    f = PF.forecast_point(_point(location_id), loc.calibration)
    el, ht = f["edge_loss"], f["ht"]
    assert f["blocked"] is None and el["rate"] is not None and ht["rate"] is not None
    assert el["grade"] == PF.EL_EXTRAPOLATION and SE.OUTSIDE_SCOPE_FORECAST_NOTE in el["reasons"]
    assert ht["grade"] == PF.HT_GRADE and "NOT READY" in ht["reasons"][0]
    assert ht["calibration"] == ("texas" if location_id == "texas" else "uncalibrated")
    assert el["lo"] < el["rate"] < el["hi"] and ht["lo"] < ht["rate"] < ht["hi"]


def test_louisiana_training_cell_keeps_the_validated_edge_loss_grade_and_the_basin_ht_term():
    p = AP.point_by_id("la:8018_32612")                       # Bay Jimmy worked example
    f = PF.forecast_point(p, AP.location(p["location_id"]).calibration)
    assert f["edge_loss"]["grade"] == PF.EL_VALIDATED and f["ht"]["calibration"] == "louisiana"
    assert f["edge_loss"]["rate"] == pytest.approx(SE.predict_edge_loss(PF.edge_loss_values(p))["rate"])


def test_texas_cells_that_failed_their_input_gate_get_no_number():
    d = AP.load_points()
    bad = d[(d.location_id == "texas") & ~d.inputs_valid.astype(bool)]
    assert len(bad) == 71
    assert "quality gate" in PF.forecast_point(bad.iloc[0].to_dict(), "texas")["blocked"]


def test_ht_forecast_refuses_invalid_inputs_and_uncalibrated_interval_is_from_the_card():
    with pytest.raises(ValueError):
        PF.ht_forecast({"water_1km": 2.0, "water_250m": 0.2, "fetch_mean_m": 100, "pre_rate": 0.1})
    v = {"water_1km": 0.4, "water_250m": 0.3, "fetch_mean_m": 500, "pre_rate": 0.2}
    f = PF.ht_forecast(v)
    off = PF.ht_card()["interval_offsets"]["uncalibrated"]
    assert f["lo"] == pytest.approx(f["rate"] + off["lower"]) and f["calibration"] == "uncalibrated"


def test_forecast_table_has_one_row_per_point_and_reasons_for_blanks():
    d = AP.load_points()
    t = PF.forecast_table(d[d.location_id == "INTL-HEBEI-TAEAN"], lambda _k: None)
    assert len(t) == 27 and t.ht_rev2_m_per_yr.notna().sum() == 7          # rebuilt inventory: 7 tidal-marsh points
    assert t[t.ht_rev2_m_per_yr.isna()].no_forecast_reason.notna().all()


# --- Scenario Studio model reference -------------------------------------------------------------------------------

def test_model_reference_is_saved_as_derived_with_a_citation_and_a_user_value_wins():
    ref = ((EQ.RETREAT_ENDPOINT, "background_rate", 0.7, "model-ht-1-0-rev2", "HT-1.0 card", "Model estimate 0.7"),)
    d = Q.build(Q.QuickRequest(30.36, -88.42, "marsh", model_reference=ref))
    row = next(r for r in Q.assumption_rows(d) if r["param"] == "background_rate")
    assert (row["origin"], row["value"]) == ("derived", 0.7)
    WS.from_dict(ED.clean(d))                                  # the workspace contract accepts it (source_ref resolves)
    user = Q.build(Q.QuickRequest(30.36, -88.42, "marsh", overrides=((EQ.RETREAT_ENDPOINT, "reference", "background_rate", 1.5),),
                                  model_reference=ref))
    row = next(r for r in Q.assumption_rows(user) if r["param"] == "background_rate")
    assert (row["origin"], row["value"]) == ("user_assumption", 1.5)


def test_quick_view_model_reference_helper_uses_the_chosen_model():
    from src.shoreline_remediation import ui_scenario_quick as QV
    p = _point("GV-1.0")
    req = Q.QuickRequest(p["lat"], p["lon"], "marsh")
    vals = {k: p[k] for k in PF.INPUTS}
    ht = QV.model_reference(req, QV.SRC_HT, vals, None, "test")
    assert ht[0][2] == pytest.approx(round(PF.ht_forecast(vals)["rate"], 6)) and ht[0][3] == "model-ht-1-0-rev2"
    assert QV.model_reference(req, QV.SRC_STARTER, vals, None, "test") == ()
    eq = Q.equation_for(req, EQ.RETREAT_ENDPOINT)
    assert ht[0][1] == ("background_rate" if eq == EQ.RETREAT_DECAY_EQUATION else "retreat_rate")


# --- dashboard -----------------------------------------------------------------------------------------------------

def test_comprehensive_map_shows_both_forecasts_and_hands_a_point_to_scenario_studio():
    from src.shoreline_remediation import ui_atlas as UA, ui_intl_cases as U, ui_scenario_quick as QV
    at = AppTest.from_file(APP, default_timeout=300)
    at.run()
    assert not at.exception, at.exception
    assert at.segmented_control(key=U.VIEW).options == ["Comprehensive map (all locations)",
                                                        "Any shoreline point (Scenario Studio)",
                                                        "Several sites (compare)"]  # V8.2 WP05
    p = _point("GV-1.0")
    at.session_state[UA.SEL] = p["point_id"]
    at.session_state[UA.FOCUS] = "point"
    at.run()
    assert not at.exception, at.exception
    assert [m.label for m in at.metric][:3] == [PF.EL_NAME, PF.HT_NAME, "No change"]
    assert any("Habitat unreliable here" in w.value for w in at.warning)          # Guadalete habitat warning
    at.button(key="atlas_to_studio").click().run()
    assert not at.exception, at.exception
    assert at.session_state[U.VIEW] == U.STUDIO and at.session_state[QV.HABITAT] == "marsh"
    ref = at.session_state[QV.MODEL_REF]
    assert ref and ref[0][3] == "model-ht-1-0-rev2" and "not ready" in ref[0][5]


def test_louisiana_cell_keeps_the_evidence_assessment_run_button_and_adds_the_forecast_card():
    from src.shoreline_remediation import ui_atlas as UA
    at = AppTest.from_file(APP, default_timeout=300)
    at.run()
    at.button(key="home_use_bay_jimmy").click().run()
    assert not at.exception, at.exception
    assert not at.button(key="home_run").disabled
    assert [m.label for m in at.metric][:3] == [PF.EL_NAME, PF.HT_NAME, "No change"]
    assert UA.SEL not in at.session_state or at.session_state[UA.SEL] in (None, "la:8018_32612")


# --- V6.1 QC: attribution, Texas gate reasons, hypothetical-only hand-off --------------------------------------------

def test_worldcover_and_landsat_credits_are_defined_once_and_used_per_location():
    assert "© ESA WorldCover project 2021" in AP.WORLDCOVER_CREDIT
    assert "Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium" in AP.WORLDCOVER_CREDIT
    assert "U.S. Geological Survey" in AP.LANDSAT_CREDIT
    for loc in AP.LOCATIONS:
        text = AP.attribution(loc.location_id)
        assert AP.LANDSAT_CREDIT in text
        assert (AP.WORLDCOVER_CREDIT in text) == (loc.kind == "external")


def test_downloaded_forecast_table_carries_the_data_credit_on_every_row():
    import io
    from src.shoreline_remediation import ui_atlas as UA
    d = AP.load_points()
    t = PF.forecast_table(d[d.location_id == "GV-1.0"].head(5), lambda _k: None)
    out = pd.read_csv(io.BytesIO(UA.download_csv(t, "GV-1.0")))
    assert len(out) == 5 and (out.source_attribution == AP.attribution("GV-1.0")).all()
    assert "ESA WorldCover" in out.source_attribution.iloc[0]


def test_texas_no_number_reasons_file_explains_all_71_cells_with_the_unchanged_gate():
    qc = pd.read_csv(ROOT / "results" / "map_points_v6_1_qc" / "texas_no_number_reasons.csv")
    d = AP.load_points()
    bad = set(d[(d.location_id == "texas") & ~d.inputs_valid.astype(bool)].point_id)
    assert set(qc.point_id) == bad and len(qc) == 71
    assert not (qc.reason == "UNEXPLAINED").any()
    assert (qc.abs_disagreement > 0.40).all()          # the predeclared agreement gate (MAX_DISAGREEMENT = 0.4)


def test_points_without_a_forecast_open_studio_as_a_plain_hypothetical():
    from src.shoreline_remediation import ui_atlas as UA, ui_intl_cases as U, ui_scenario_quick as QV
    d = AP.load_points()
    non_marsh = d[(d.location_id == "GV-1.0") & ~d.marsh_edge.astype(bool)].iloc[0].to_dict()
    failed_tx = d[(d.location_id == "texas") & ~d.inputs_valid.astype(bool)].iloc[0].to_dict()
    assert not UA.has_forecast(non_marsh) and not UA.has_forecast(failed_tx)
    assert UA.has_forecast(_point("GV-1.0"))
    for p, habitat in ((non_marsh, None), (failed_tx, "marsh")):
        at = AppTest.from_file(APP, default_timeout=300)
        at.run()
        at.session_state[UA.SEL] = p["point_id"]
        at.session_state[UA.FOCUS] = "point"
        at.run()
        assert not at.exception, at.exception
        b = at.button(key="atlas_to_studio")
        assert "hypothetical only" in b.label
        b.click().run()
        assert not at.exception, at.exception
        assert at.session_state[U.VIEW] == U.STUDIO
        assert at.session_state[QV.MODEL_SRC] == QV.SRC_STARTER
        assert not at.session_state[QV.MODEL_REF]
        assert at.session_state[QV.HABITAT] == habitat


def test_habitat_warning_reaches_the_summary_table_and_the_download_but_not_louisiana():
    import io
    from src.shoreline_remediation import ui_atlas as UA
    s = UA.summary_with_warnings().set_index("Location")
    assert s.at[AP.location("GV-1.0").label, "Habitat check"] == "Habitat unreliable here"
    assert s.at[AP.location("louisiana:barataria").label, "Habitat check"] == ""
    d = AP.load_points()
    t = PF.forecast_table(d[d.location_id == "INTL-HEBEI-TAEAN"].head(3), lambda _k: None)
    out = pd.read_csv(io.BytesIO(UA.download_csv(t, "INTL-HEBEI-TAEAN")))
    assert out.habitat_warning.str.startswith("Habitat unreliable here").all()
    tx = PF.forecast_table(d[d.location_id == "texas"].head(3), lambda _k: None)
    assert "habitat_warning" not in pd.read_csv(io.BytesIO(UA.download_csv(tx, "texas"))).columns
