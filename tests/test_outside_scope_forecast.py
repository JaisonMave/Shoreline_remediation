"""Owner decision, 8 December 2026: forecast outside the training range instead of declining, and label it.

`in_scope` keeps deciding the scope tier and the recommendation category; `forecastable` decides only whether a number is
computed. A number computed outside the validated scope must never be shown as a validated prediction.
"""
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import site_evidence as se  # noqa: E402
from src.shoreline_remediation import ui_evidence as E  # noqa: E402
from src.shoreline_remediation.decision_pipeline import CAT_RECOMMENDED, run_decision  # noqa: E402
from src.shoreline_remediation.model_interface import SCOPE_IN_RANGE, SCOPE_NEW_REGION, SCOPE_OUTSIDE  # noqa: E402
from src.shoreline_remediation.site_view import EXAMPLE_CELL  # noqa: E402

SITES = se.load_sites()
OUT_CELL = "7937_32452"            # Barataria, heavily oiled, status not_edge_2010, all four inputs present
TEXAS = {"lat": 29.2958, "lon": -94.9597}   # Galveston Bay (a TXY-3.0 cell centre); outside the training box
N_DRAWS = 200


def row(cell: str) -> dict:
    return SITES[SITES.cell == cell].iloc[0].to_dict()


def values(r: dict) -> dict:
    return {f: r[f] for f in se.FEATURES}


def edge_rows(report) -> list:
    return [x for x in report.natural_recovery["reference"] if "edge" in x["quantity"]]


# ---------------------------------------------------------------------------------------------------------------
# Flags

def test_out_of_scope_status_with_inputs_is_forecastable_but_not_in_scope():
    r = row(OUT_CELL)
    f = se.site_flags(values(r), r["status"], r["esi_main"], r["max_oiling"], r["lat"], r["lon"])
    assert f.forecastable and not f.in_scope and not f.validated_scope
    assert any("not a marsh edge in 2010" in x for x in f.out_of_scope)


def test_every_table_cell_with_valid_inputs_is_forecastable_and_no_other_is():
    for r in SITES.itertuples():
        f = se.site_flags({k: getattr(r, k) for k in se.FEATURES}, r.status, r.esi_main, r.max_oiling, r.lat, r.lon)
        complete = all(pd.notna(getattr(r, k)) for k in se.FEATURES)
        assert f.forecastable == (complete and r.esi_main == "10A" and r.status != "not_salt_marsh"), r.cell
        if r.status == "in_scope":
            assert f.in_scope
        else:
            assert not f.in_scope and not f.validated_scope


def test_forecastable_counts_by_status():
    n = {}
    for r in SITES.itertuples():
        f = se.site_flags({k: getattr(r, k) for k in se.FEATURES}, r.status, r.esi_main, r.max_oiling)
        n[r.status] = n.get(r.status, 0) + int(f.forecastable)
    assert n["in_scope"] == 12696
    assert n["river_delta"] == n["not_salt_marsh"] == n["no_pre_spill_trend"] == 0     # no inputs: still no number
    assert n["not_edge_2010"] > 8000 and n["measurement_disagreement"] == 406 and n["image_quality"] > 2000


def test_missing_or_impossible_inputs_block_the_forecast():
    base = values(row(EXAMPLE_CELL))
    for bad in ({"pre_rate": None}, {"pre_rate": float("nan")}, {"water_1km_2010": 1.2}, {"water_250m_2010": -0.1},
                {"fetch_mean_m": -5.0}, {"fetch_mean_m": float("inf")}, {"pre_rate": "abc"}):
        f = se.site_flags({**base, **bad})
        assert not f.forecastable and not f.in_scope
        assert any("missing input" in x for x in f.out_of_scope)


def test_validated_scope_needs_in_scope_and_no_extrapolation():
    r = row(EXAMPLE_CELL)
    f = se.site_flags(values(r), "in_scope", "10A", "Heavy", r["lat"], r["lon"])
    assert f.validated_scope and f.forecastable
    far = se.site_flags(values(r), "in_scope", "10A", "Heavy", TEXAS["lat"], TEXAS["lon"])
    assert far.in_scope and far.forecastable and not far.validated_scope and far.extrapolation


def test_range_and_region_reasons_are_reported_for_out_of_scope_sites_too():
    r = row(EXAMPLE_CELL)
    f = se.site_flags({**values(r), "fetch_mean_m": 9000.0}, "user_entered", "10A", "Heavy", TEXAS["lat"], TEXAS["lon"])
    assert f.forecastable and not f.in_scope
    assert any("user entered" in x.lower() or "entered by the user" in x for x in f.out_of_scope)
    assert any("fetch" in x.lower() for x in f.extrapolation) and any("outside the area" in x for x in f.extrapolation)


def test_salt_marsh_only():
    r = row(EXAMPLE_CELL)
    for status, esi in (("in_scope", "3A"), ("not_salt_marsh", "10A"), ("user_entered", "10B")):
        assert not se.site_flags(values(r), status, esi).forecastable


# ---------------------------------------------------------------------------------------------------------------
# Decision pipeline

def test_pipeline_forecasts_an_out_of_scope_cell_and_labels_it():
    report = run_decision(row(OUT_CELL), habitat="salt_marsh", n_draws=N_DRAWS)
    rows = edge_rows(report)
    assert [x["quantity"].split(" ")[0] for x in rows] == ["edge-loss", "natural", "natural"]
    for x in rows:
        assert x["value"] is not None and x["scope"] == SCOPE_OUTSIDE and x["outside_validated_scope"]
        assert x["evidence_state"].startswith("experimental") and "not a validated prediction" in x["extrapolation_note"]
        assert E.reference_grade(x) == "experimental"
    assert report.scope_tier == "experimental"                                  # the tier is not raised
    assert not any(o["recommendation_category"] == CAT_RECOMMENDED for o in report.options)
    assert any(a["kind"] == "extrapolated_forecast" for a in report.abstentions)
    traj = report.plots["cumulative_edge_loss"]
    assert traj["series"] and traj["outside_validated_scope"] and "not a validated prediction" in traj["extrapolation_note"]


def test_out_of_scope_value_is_the_unchanged_model_arithmetic():
    r = row(OUT_CELL)
    report = run_decision(r, habitat="salt_marsh", n_draws=N_DRAWS)
    expected = se.predict_edge_loss(values(r))
    got = edge_rows(report)[0]
    assert got["value"] == pytest.approx(expected["rate"]) and got["lo90"] == pytest.approx(expected["lo"])
    assert got["hi90"] == pytest.approx(expected["hi"])


def test_validated_in_scope_cell_is_unchanged():
    report = run_decision(row(EXAMPLE_CELL), habitat="salt_marsh", n_draws=N_DRAWS)
    for x in edge_rows(report):
        assert x["scope"] == SCOPE_IN_RANGE and "outside_validated_scope" not in x and "evidence_state" not in x
    assert E.reference_grade(edge_rows(report)[0]) == "validated"
    assert not any(a["kind"] == "extrapolated_forecast" for a in report.abstentions)
    assert "outside_validated_scope" not in report.plots["cumulative_edge_loss"]


def test_cell_without_inputs_still_gets_no_number():
    r = SITES[SITES.status == "river_delta"].iloc[0].to_dict()
    report = run_decision(r, habitat="salt_marsh", n_draws=N_DRAWS)
    (only,) = edge_rows(report)
    assert only["status"] == "no model" and only["value"] is None and "river delta" in only["reason"].lower()


def test_typed_place_with_entered_inputs_is_forecast_as_a_new_region():
    site = {**values(row(EXAMPLE_CELL)), **TEXAS, "esi_main": "10A", "max_oiling": "Heavy", "status": "user_entered",
            "cell": "typed place", "basin": "typed place", "segment": "-"}
    report = run_decision(site, habitat="salt_marsh", n_draws=N_DRAWS)
    first = edge_rows(report)[0]
    assert first["value"] is not None and first["scope"] == SCOPE_NEW_REGION and first["outside_validated_scope"]
    assert E.reference_grade(first) == "experimental" and report.scope_tier == "experimental"


# ---------------------------------------------------------------------------------------------------------------
# Display grade

@pytest.mark.parametrize("scope", [SCOPE_OUTSIDE, SCOPE_NEW_REGION])
def test_a_validated_model_outside_its_scope_is_never_graded_validated(scope):
    assert E.reference_grade({"state": "validated", "scope": scope}) == "experimental"
    assert E.reference_grade({"state": "validated", "scope": SCOPE_IN_RANGE}) == "validated"
    assert E.reference_grade({"state": "validated", "outside_validated_scope": True}) == "experimental"
    assert E.reference_grade({"state": "experimental", "scope": scope}) == "experimental"


# ---------------------------------------------------------------------------------------------------------------
# Dashboard (AppTest)

def _app():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "src" / "shoreline_remediation" / "dashboard.py"), default_timeout=300)
    at.run()
    at.segmented_control(key="page").set_value("site").run()
    return at


def _text(at) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption] + [i.value for i in at.info] + [w.value for w in at.warning]
    parts += [e.value for e in at.error]
    parts += [str(t.value.to_numpy().ravel().tolist()) + " ".join(map(str, t.value.columns)) for t in at.dataframe]
    return " ".join(parts)


def test_dashboard_out_of_scope_cell_shows_a_labelled_forecast():
    r = row(OUT_CELL)
    at = _app()
    at.radio(key="site_mode").set_value("Pick a Louisiana edge cell").run()
    at.selectbox(key="pick_basin").set_value(r["basin"]).run()
    at.checkbox(key="pick_scope").uncheck().run()
    at.selectbox(key="pick_seg").set_value(r["segment"]).run()
    at.selectbox(key="pick_cell").set_value(r["cell"]).run()
    at.button(key="run_marsh").click().run()
    assert not at.exception, at.exception
    warnings = " ".join(w.value for w in at.warning)
    assert "Outside the validated scope" in warnings and "not a validated prediction" in warnings
    assert not any("No prediction for this site" in i.value for i in at.info)
    assert not any("not a marsh edge" in e.value.lower() for e in at.error)      # a reason, no longer a refusal
    text = _text(at)
    assert "edge-loss rate 2010-2015" in text


def test_dashboard_typed_place_with_entered_inputs_gets_a_labelled_forecast():
    at = _app()
    at.radio(key="site_mode").set_value("New site (enter values)").run()
    at.number_input(key="new_lat").set_value(TEXAS["lat"]).run()
    at.number_input(key="new_lon").set_value(TEXAS["lon"]).run()
    at.toggle(key="new_inputs_on").set_value(True).run()
    assert not at.exception, at.exception
    assert any("No forecast yet" in i.value for i in at.info)                    # nothing is filled in for the user
    for f, v in {"water_1km_2010": 0.34, "water_250m_2010": 0.22, "fetch_mean_m": 521.0, "pre_rate": 0.46}.items():
        at.number_input(key=f"new_in_{f}").set_value(v).run()
    assert not any("No forecast yet" in i.value for i in at.info)
    at.button(key="run_marsh").click().run()
    assert not at.exception, at.exception
    warnings = " ".join(w.value for w in at.warning)
    assert "Outside the validated scope" in warnings and "outside the area of the training cells" in warnings
    text = _text(at)
    assert "edge-loss rate 2010-2015" in text and "typed place" in text.lower()


# ---------------------------------------------------------------------------------------------------------------
# Typed places have one oiling control, and the run uses it

def test_typed_place_runs_with_the_oiling_class_the_scenario_carries():
    from src.shoreline_remediation import site_view as SV
    sv = SV.ScenarioValues("light", "light", None, "Heavy", None)
    for site in ({"esi_main": "10A", "max_oiling": "Light", "source": "new site", "cell": "new site", "segment": "-",
                  "basin": "new site", "status": SV.NO_SITE_RECORD, "lat": 29.4, "lon": -89.9},
                 {**values(row(EXAMPLE_CELL)), **TEXAS, "esi_main": "10A", "max_oiling": "Light", "status": SV.USER_ENTERED,
                  "cell": SV.TYPED_PLACE_CELL, "basin": "typed place", "segment": "-", "source": SV.ENTERED_INPUTS}):
        req = SV.marsh_run_request(site, sv)
        heavy = SV.T.OILING_LABELS["Heavy"]
        assert heavy in req["crumb"]["oiling"] and heavy in req["where"]
        if site["source"] == "new site":
            assert req["spec"][2] == "Heavy"
        else:
            assert req["crumb"]["site_row"]["max_oiling"] == "Heavy"
    known = SV.marsh_run_request(SV.site_for_cell(EXAMPLE_CELL), SV.ScenarioValues("light", "light", None, "Heavy", None))
    assert known["flags"] is not None and known["flags"].in_scope      # a known cell still gets its scope flags


def test_dashboard_typed_place_has_one_oiling_control_and_runs_with_it():
    from src.shoreline_remediation import site_view as SV
    at = _app()
    at.radio(key="site_mode").set_value("New site (enter values)").run()
    at.selectbox(key="new_oil").set_value("Heavy").run()
    assert not at.exception, at.exception
    assert "site_oiling" not in [s.key for s in at.selectbox]            # no second, ignored oiling selectbox
    assert any("entered under Place above" in m.value for m in at.markdown)
    at.button(key="run_marsh").click().run()
    rec = at.session_state[SV.BOARD_RUN_KEY]
    assert rec["spec"][0] == "scenario" and rec["spec"][2] == "Heavy"
    at.selectbox(key="new_oil").set_value("Light").run()
    at.button(key="run_marsh").click().run()
    rec = at.session_state[SV.BOARD_RUN_KEY]
    assert rec["spec"][2] == "Light"
