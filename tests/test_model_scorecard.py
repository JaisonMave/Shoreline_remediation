"""Tests for the "Models at a glance" scorecard (model_scorecard.py) and its Streamlit view (ui_model_overview.py).

The scorecard re-reads frozen result files and model cards; nothing is recomputed except the improvement percentage
and its interval. These tests pin every headline number to its source file, check the arithmetic and the status
labels against the registry, and check that a missing source degrades to a warning instead of an error.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import pandas as pd
import pytest

from src.shoreline_remediation import model_scorecard as S
from src.shoreline_remediation import model_validation_data as MV

ROOT = Path(__file__).resolve().parents[1]
APP = str(ROOT / "src" / "shoreline_remediation" / "dashboard.py")


def _by_label() -> dict:
    return {r["label"]: r for r in S.records() if r.get("available")}


def _csv(rel: str) -> pd.DataFrame:
    return pd.read_csv(ROOT / rel, encoding="utf-8-sig")


def _json(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------------------------------------------
# Arithmetic

def test_improvement_pct_is_relative_error_reduction():
    assert S.improvement_pct(0.9, 1.0) == pytest.approx(10.0)
    assert S.improvement_pct(1.1, 1.0) == pytest.approx(-10.0)
    assert S.improvement_pct(2.0, 2.0) == 0.0


def test_interval_of_the_gain_is_the_negated_rescaled_difference_interval():
    r = S._rec(model_id="x", title="x", model_score=0.9, baseline_score=1.0, diff_ci90=(-0.2, 0.05))
    lo, hi = r["improvement_ci90"]
    assert (lo, hi) == (pytest.approx(-5.0), pytest.approx(20.0))
    assert lo < r["improvement_pct"] < hi
    assert S._rec(model_id="y", title="y")["improvement_pct"] is None


def test_every_record_is_available_and_its_interval_brackets_the_point_estimate():
    assert S.unavailable() == []
    for r in S.records():
        if r.get("improvement_pct") is not None and r["improvement_ci90"] is not None:
            lo, hi = r["improvement_ci90"]
            assert lo <= r["improvement_pct"] <= hi, r["label"]


# ---------------------------------------------------------------------------------------------------------------
# Numbers equal their sources

def test_edge_loss_v1_numbers_come_from_the_card_and_the_leaderboard():
    r = _by_label()["Marsh-edge loss v1"]
    card = _json("models/p5_edge_loss_v1.json")
    assert r["model_score"] == pytest.approx(card["lobo_mae"])
    assert r["baseline_score"] == pytest.approx(card["lobo_mae_no_predictor"])
    m0 = _csv("results/ml_benchmarks/edge_loss_leaderboard.csv").set_index("model").loc["M0"]
    assert float(m0["mae_pooled_3basin"]) == pytest.approx(card["lobo_mae_no_predictor"], abs=1e-4)
    assert r["diff_ci90"] == (pytest.approx(-m0["pooled_diff_hi90"]), pytest.approx(-m0["pooled_diff_lo90"]))
    lo, hi = r["improvement_ci90"]
    assert 0 < lo < r["improvement_pct"] < hi
    # the deployed 0.90 pooled coverage is in-sample by construction: it must not be shown as a held-out score
    assert r["coverage90"] is None and "by construction" in r["coverage_note"]
    assert r["group"] == S.GROUP_VALIDATED


def test_pah_decline_numbers_come_from_the_frozen_summary():
    r = _by_label()["Soil PAH decline"]
    row = _csv("results/pah_decline/summary.csv").set_index("outcome").loc["PAH sum"]
    assert r["model_score"] == pytest.approx(row["MAE_M1"])
    assert r["baseline_score"] == pytest.approx(row["MAE_M0"])
    assert r["diff_ci90"] == (pytest.approx(row["diff_lo90"]), pytest.approx(row["diff_hi90"]))
    assert r["coverage90"] == pytest.approx(row["pi90_coverage"])
    assert r["improvement_ci90"][0] > 0


def test_hgbr_veg_and_mangrove_numbers_come_from_their_cards():
    recs = _by_label()
    hg = _json("models/pah_hgbr_l1_mono_v1.json")
    r = recs["Soil PAH: monotone boosting"]
    assert r["model_score"] == pytest.approx(hg["core_metrics"]["HGBR_L1_Mono_ClassMean"]["MAE"])
    assert r["baseline_score"] == pytest.approx(hg["core_metrics"]["B_emp_fold"]["MAE"])
    mg = _json("models/mangrove_damage_v1.json")
    for key, short in S._MANGROVE_SHORT.items():
        o = mg["outcomes"][key]
        r = recs[f"Mangrove damage: {short}"]
        assert r["model_score"] == pytest.approx(o["mae_m1"]) and r["baseline_score"] == pytest.approx(o["mae_m0"])
    assert "years 3 to 5" in recs["Mangrove damage: leaves per shoot"]["predicts"]
    assert "not usable" in recs["Mangrove damage: root oil cover (%)"]["verdict"]
    veg = recs["Vegetation recovery curve"]
    lo, hi = veg["improvement_ci90"]
    assert lo < 0 < hi and "heavy oiling" in veg["verdict"]


def test_mpx_rows_are_external_checks_read_from_the_location_metrics():
    gb = _csv("results/map_point_external_check_v1/location_metrics.csv")
    gb = gb[gb["location_id"] == "GB-1.0"].set_index("model")
    recs = _by_label()
    for key, label in (("edge_loss_v1", "edge_loss_v1 at Grand Bay (MPX-1.0)"),
                       ("ht_rev2", "HT-1.0 rev. 2 at Grand Bay (MPX-1.0)")):
        r = recs[label]
        assert r["group"] == S.GROUP_EXTERNAL
        assert r["model_score"] == pytest.approx(gb.loc[key, "mae"])
        assert r["baseline_score"] == pytest.approx(gb.loc["no_change", "mae"])
        assert "not evidence of good calibration" in r["coverage_note"]
        assert "unchanged" in r["trained_on"] and "Changes no model's status" in r["verdict"]


def test_composer_reports_its_bias_gate_and_is_left_out_of_the_improvement_chart():
    r = _by_label()["Scenario composer: natural recovery"]
    assert r["metric"] == "bias" and r["improvement_pct"] is None
    assert abs(r["bias"]) > r["bias_limit"]
    assert r["label"] not in set(S.skill_frame()["Model"])


# ---------------------------------------------------------------------------------------------------------------
# Status labels follow the registry; wording never over-claims

def test_groups_follow_the_registry_state():
    states = {m["model_id"]: m["state"] for m in MV.inventory()}
    for r in S.records():
        if r["group"] in (S.GROUP_VALIDATED, S.GROUP_EXPERIMENTAL):
            assert r["model_id"] in states, r["model_id"]
            assert (r["group"] == S.GROUP_VALIDATED) == (states[r["model_id"]] == "validated"), r["label"]
    validated = {r["model_id"] for r in S.records() if r["group"] == S.GROUP_VALIDATED}
    assert validated == {m for m, s in states.items() if s == "validated"} == {"edge_loss_v1", "pah_decline_v1"}
    assert "process_model_v3" not in states
    assert _by_label()["Shoreline process model v3"]["group"] == S.GROUP_RESEARCH


def test_only_validated_models_are_called_validated():
    for r in S.records():
        if r["group"] != S.GROUP_VALIDATED:
            assert not re.search(r"(?<!not )\bvalidated for\b", r["verdict"], re.I), r["label"]


def test_interval_wording_matches_the_sign_of_the_gain():
    for r in S.records():
        assert "range of the gain stays below zero" not in r["verdict"]
        ci = r.get("improvement_ci90")
        if ci is None:
            continue
        if "interval of the gain is above zero" in r["verdict"] or "interval of the gain stays above zero" in r["verdict"]:
            assert ci[0] > 0, r["label"]
        if "interval of the gain includes zero" in r["verdict"]:
            assert ci[0] < 0 < ci[1], r["label"]


def test_headline_counts():
    k = S.skill_frame()
    scored = k[k.Group != S.GROUP_EXTERNAL]
    assert len(scored) == 14 and int((scored["Improvement (%)"] > 0).sum()) == 7
    with_ci = scored["CI low"].notna()
    assert int(with_ci.sum()) == 11 and int((scored["CI low"] > 0).sum()) == 5


# ---------------------------------------------------------------------------------------------------------------
# Table and benchmark frames

def test_table_has_every_text_column_filled():
    t = S.table()
    assert len(t) == len([r for r in S.records() if r.get("available")])
    for col in ("Model", "Status", "Predicts", "Method", "Trained on", "How it was tested", "Held-out data",
                "Error: model vs baseline", "90% range coverage", "Verdict", "Source"):
        assert t[col].map(lambda v: isinstance(v, str) and v.strip() != "").all(), col
    assert not t["Model"].duplicated().any()


def test_benchmark_frame_drops_the_reference_rows_and_names_the_baselines():
    b = S.benchmark_frame()
    assert not b.empty
    assert not b["Model"].isin(["OLS_M1", "B_emp_fold"]).any()
    assert set(S.BENCHMARK_BASELINE_NAMES.values()) <= set(b["Model"])
    for _, r in b.iterrows():
        assert r["Improvement (%)"] == pytest.approx(S.improvement_pct(r["MAE"], r["Reference MAE"]), abs=0.01)
    assert b["Task"].nunique() == 2


# ---------------------------------------------------------------------------------------------------------------
# Missing sources degrade gracefully

def test_a_reader_that_fails_becomes_an_unavailable_entry(monkeypatch):
    def broken():
        raise OSError("gone")
    monkeypatch.setattr(S, "_READERS", (broken, S._pah_decline_v1))
    S.records.cache_clear()
    try:
        miss = S.unavailable()
        assert len(miss) == 1 and "could not be read" in miss[0]["reason"]
        assert list(S.skill_frame()["Model"]) == ["Soil PAH decline"]
        assert len(S.table()) == 1
    finally:
        monkeypatch.undo()
        S.records.cache_clear()


def test_a_missing_result_directory_reports_every_file_reader_unavailable(monkeypatch, tmp_path):
    monkeypatch.setattr(S, "ROOT", tmp_path)
    S.records.cache_clear()
    try:
        miss = S.unavailable()
        assert len(miss) >= 10
        assert all(not math.isnan(len(m["reason"])) and m["reason"] for m in miss)
    finally:
        monkeypatch.undo()
        S.records.cache_clear()


# ---------------------------------------------------------------------------------------------------------------
# Charts and page

def test_detail_charts_build_for_every_record():
    from src.shoreline_remediation import ui_model_overview as OV
    for r in S.records():
        if r.get("detail") is not None:
            spec = OV.detail_chart(r).to_dict()
            assert spec, r["label"]
    spec = OV.improvement_chart(S.skill_frame(), "Model", facet_order=list(S.GROUP_ORDER)).to_dict()
    assert spec


def test_models_at_a_glance_tab_renders():
    from streamlit.testing.v1 import AppTest
    from src.shoreline_remediation import ui_models
    at = AppTest.from_file(APP, default_timeout=300)
    at.run()
    at.segmented_control(key="page").set_value("evidence").run()   # V6.2: models is a sub-page of Evidence & Confidence
    at.session_state["sr_subpage"] = "models"
    at.run()
    assert not at.exception, at.exception
    assert ui_models.GLANCE_TAB in [t.label for t in at.tabs]   # V6.2: nested under the "Models and validation" tab
    txt = " ".join([m.value for m in at.markdown] + [c.value for c in at.caption] + [i.value for i in at.info])
    for s in ("How much each model beats its simplest baseline", "Models table", "Model by model",
              "Marsh-edge loss v1", "Not adopted", "External check", S.VALIDATION_NOTE[:40]):
        assert s in txt, s
    labels = [m.label for m in at.metric]
    for s in ("Models", "Validated within scope", "Beat their baseline", "Gain proven (90% interval)"):
        assert s in labels, s
    labels = [r["label"] for r in S.records() if r.get("available")]
    for lab in labels[:3] + labels[-2:]:
        at.selectbox(key="mv_glance_model").set_value(lab).run()
        assert not at.exception, (lab, at.exception)
        assert any(lab in m.value for m in at.markdown), lab
