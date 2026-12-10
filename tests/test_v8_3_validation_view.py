"""V8.3 WP11: data layer and render smoke tests for the read-only Model validation (V8.3) view."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from src.shoreline_remediation import ui_nav
from src.shoreline_remediation import v8_3_validation_data as D

APP = str(Path(__file__).resolve().parents[1] / "src/shoreline_remediation/dashboard.py")


def _row(lb, model):
    r = lb[lb["model"] == model]
    assert len(r) == 1
    return r.iloc[0]


def test_physical_leaderboard_validation():
    lb = D.pillar_leaderboard("physical", source=D.VALIDATION)
    assert len(lb) == 19
    r = _row(lb, "OLS_M1")
    assert r["n_obs"] == 12696 and r["n_groups"] == 3
    assert abs(r["r2"] - 0.0842) < 5e-4 and abs(r["rmse"] - 2.18881) < 1e-4
    assert r["status"] == D.STATUS_VALIDATED and r["protocol"] == "held-out (leave-one-basin-out)"
    assert _row(lb, "M0")["r2"] < 0     # negative R2 preserved


def test_physical_experiments_common_cohort():
    lb = D.pillar_leaderboard("physical", source=D.EXPERIMENTS)
    assert len(lb) == 21 and (lb["n_obs"] == 11048).all()
    assert (lb["status"] != D.STATUS_VALIDATED).all()


def test_chemical_scales_and_headline():
    ch = D.pillar_leaderboard("chemical", source=D.EXPERIMENTS, scale="change")
    ab = D.pillar_leaderboard("chemical", source=D.EXPERIMENTS, scale="absolute")
    c3 = _row(ch, "C3")
    assert abs(c3["r2"] - 0.336276) < 1e-5 and c3["n_obs"] == 130 and c3["n_groups"] == 61
    assert _row(ab, "C3")["r2"] > c3["r2"]                       # absolute R2 inflated by the initial concentration
    assert abs(_row(ab, "C3")["rmse"] - c3["rmse"]) < 1e-9       # RMSE is scale independent
    assert _row(ch, "C0")["r2"] < 0
    assert D.pillar_leaderboard("chemical", source=D.VALIDATION, cohort="core").query("model=='pah_decline_v1_M1'").empty is True
    dec = D.pillar_leaderboard("chemical", source=D.VALIDATION, cohort="decline_v1")
    assert _row(dec, "pah_decline_v1_M1")["status"] == D.STATUS_VALIDATED


def test_biological_leaderboard_uses_log_ratio_rows():
    lb = D.pillar_leaderboard("biological", source=D.VALIDATION, cohort="all")
    assert len(lb) == 7 and (lb["n_obs"] == 37).all() and (lb["n_groups"] == 9).all()
    m2 = _row(lb, "M2")
    assert m2["status"] == D.STATUS_EXPERIMENTAL and abs(m2["r2"] - (-0.074126)) < 1e-5


CASES = [("physical", D.VALIDATION, "all_cells", "change"), ("physical", D.EXPERIMENTS, "common", "change"),
         ("chemical", D.VALIDATION, "core", "change"), ("chemical", D.VALIDATION, "core", "absolute"),
         ("chemical", D.EXPERIMENTS, "core", "change"), ("chemical", D.EXPERIMENTS, "core", "absolute"),
         ("biological", D.VALIDATION, "all", "change"), ("biological", D.VALIDATION, "heavy", "change"),
         ("biological", D.EXPERIMENTS, "all", "change"), ("biological", D.EXPERIMENTS, "heavy:anchored_later_units", "change")]


@pytest.mark.parametrize("pillar,source,cohort,scale", CASES)
def test_recomputed_metrics_match_leaderboard(pillar, source, cohort, scale):
    lb = D.pillar_leaderboard(pillar, source=source, cohort=cohort, scale=scale)
    assert len(lb)
    checked = 0
    for r in lb.itertuples():
        f = D.scatter_frame(pillar, r.model, source=source, cohort=cohort, scale=scale)
        if f.empty:
            continue
        m = D.frame_metrics(f)
        assert m["n"] == r.n_obs
        # files with 6 significant digits (physical validation, biological) differ by rounding only
        tol = 6e-5 if r.model in ("B6", "persist") or (pillar == "physical" and source == D.EXPERIMENTS) else 5e-6
        assert abs(m["r2"] - r.r2) < tol, (r.model, m["r2"], r.r2)
        assert abs(m["rmse"] - r.rmse) < 1e-4
        checked += 1
    assert checked >= 2


def test_negative_r2_preserved_in_frame_metrics():
    f = D.scatter_frame("chemical", "C0", source=D.EXPERIMENTS)
    assert D.frame_metrics(f)["r2"] < 0
    obs = f["observed"].to_numpy()
    p = f["predicted"].to_numpy()
    assert abs(D.frame_metrics(f)["r2"] - (1 - ((obs - p) ** 2).sum() / ((obs - obs.mean()) ** 2).sum())) < 1e-12


def test_group_breakdown_and_filter():
    f = D.scatter_frame("physical", "OLS_M1", source=D.VALIDATION)
    assert set(D.group_options(f)) == {"barataria", "breton", "terrebonne"}
    bd = D.group_breakdown(f)
    assert bd["n"].sum() == len(f)
    sub = D.filter_groups(f, ["breton"])
    assert set(sub["group"]) == {"breton"} and len(D.filter_groups(f, None)) == len(f)
    assert np.allclose(f["residual"], f["observed"] - f["predicted"])


def test_later_interval_and_gates_tables():
    assert len(D.later_interval_table()) == 9 and (D.later_interval_table()["n_intervals"] == 69).all()
    assert "r2" in D.later_interval_table().columns
    assert D.rtm_diagnostic()["intervals_from_t0"]["n_intervals"] == 130


def test_missing_files_raise_unavailable(tmp_path, monkeypatch):
    monkeypatch.setattr(D, "RESULTS_DIR", tmp_path)
    with pytest.raises(D.ValidationDataUnavailable):
        D.pillar_leaderboard("physical")
    with pytest.raises(D.ValidationDataUnavailable):
        D.scatter_frame("chemical", "C3", source=D.EXPERIMENTS)
    with pytest.raises(D.ValidationDataUnavailable):
        D.later_interval_table()
    with pytest.raises(ValueError):
        D.pillar_leaderboard("integrated")


def test_one_source_missing_is_reported(tmp_path, monkeypatch):
    import shutil
    src = Path(D.RESULTS_DIR) / "v8_3_experiments"
    shutil.copytree(src, tmp_path / "v8_3_experiments", ignore=shutil.ignore_patterns("*.parquet", "heldout_predictions.csv"))
    monkeypatch.setattr(D, "RESULTS_DIR", tmp_path)
    lb = D.pillar_leaderboard("physical")
    assert set(lb["source"]) == {D.EXPERIMENTS} and lb.attrs["unavailable"]


def test_nav_registers_secondary_page_without_changing_pages():
    assert "validation_v8_3" not in ui_nav.PAGES
    assert ui_nav.SECONDARY_PAGES["validation_v8_3"] and ui_nav.NAV_GROUP["validation_v8_3"] == "evidence"
    assert ui_nav.PAGE_ALIASES["studio"] == ("landing", ui_nav.STUDIO_VIEW)


def test_view_renders_with_tabs_and_text():
    at = AppTest.from_file(APP, default_timeout=300)
    at.query_params["page"] = "validation_v8_3"
    at.run()
    assert not at.exception, at.exception
    labels = [t.label for t in at.tabs]
    assert labels[:5] == ["Physical", "Chemical", "Biological", "Integrated", "Interventions"]
    text = " ".join(i.value for i in at.info)
    assert "V8_3_INTEGRATED_FRAMEWORK" in text and "V8_3_RELEASE_REPORT" in text
    assert any("linked" in c.value for c in at.caption)
    assert at.dataframe  # leaderboard tables rendered


def test_chemical_absolute_toggle_shows_warning():
    at = AppTest.from_file(APP, default_timeout=300)
    at.query_params["page"] = "validation_v8_3"
    at.run()
    at.radio(key="v83_scale_chemical").set_value("Absolute ln PAH").run()
    assert not at.exception, at.exception
    assert any("inflated" in w.value for w in at.warning)


def test_evidence_page_links_to_view():
    at = AppTest.from_file(APP, default_timeout=300)
    at.query_params["page"] = "evidence"
    at.run()
    btn = [b for b in at.button if b.key == "ec_open_v83_validation"]
    assert btn
    btn[0].click().run()
    assert not at.exception, at.exception
    assert at.session_state["page"] == "evidence" and at.session_state["sr_subpage"] == "validation_v8_3"


def test_biological_study_weighted_metrics_exposed():
    """B-BENCH headline statistics are study-weighted; both sources expose them next to observation-weighted values."""
    from src.shoreline_remediation import v8_3_validation_data as VD
    v = VD.pillar_leaderboard("biological", source="validation", cohort="all").set_index("model")
    assert abs(v.loc["M1", "r2_study_weighted"] - 0.027797) < 1e-5 and abs(v.loc["M0", "r2_study_weighted"] + 0.1227) < 1e-4
    assert abs(v.loc["M1", "r2"] + 0.030628) < 1e-5                      # observation-weighted, negative kept
    e = VD.pillar_leaderboard("biological", source="experiments", cohort="all").set_index("model")
    assert abs(e.loc["B3", "rmse_study_weighted"] - 0.587) < 1e-3
