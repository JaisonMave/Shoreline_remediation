"""Tests for the X-PM2 evaluation harnesses (software-only fixtures + built-output checks). Not scientific validation."""
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "validation"))
sys.path.insert(0, str(ROOT))
import v8_3_x_pm2 as X  # noqa: E402

OUT = ROOT / "results/v8_3_experiments/x_pm2"


# ------------------------------------------------------------------ metrics and table checks
def test_sk_metrics_known_values():
    y = np.array([1.0, -1.0, 2.0, 0.0, -2.0])
    p = np.array([1.0, -1.0, 2.0, 0.0, -2.0])
    m = X.sk_metrics(y, p)
    assert m["r2"] == pytest.approx(1.0) and m["rmse"] == 0 and m["bias"] == 0 and m["spearman"] == pytest.approx(1.0)
    assert m["sign_accuracy"] == 1.0
    q = X.sk_metrics(y, y + 1.0)
    assert q["bias"] == pytest.approx(1.0) and q["rmse"] == pytest.approx(1.0)
    assert np.isnan(X.sign_accuracy([0.0, 0.0], [1.0, -1.0]))  # no nonzero observation


def test_check_pred_table_rejects_bad_output():
    ok = pd.DataFrame({"a": [1, 2], "v": [0.1, 0.2]})
    X._check_pred_table(ok, ["a"], "v", 2)
    with pytest.raises(ValueError):
        X._check_pred_table(ok, ["a"], "v", 3)
    with pytest.raises(ValueError):
        X._check_pred_table(pd.DataFrame({"a": [1, 1], "v": [0.1, 0.2]}), ["a"], "v", 2)
    with pytest.raises(ValueError):
        X._check_pred_table(pd.DataFrame({"a": [1, 2], "v": [0.1, np.nan]}), ["a"], "v", 2)
    with pytest.raises(ValueError):
        X._check_pred_table(ok.rename(columns={"v": "w"}), ["a"], "v", 2)


# ------------------------------------------------------------------ (a) CRMS pairs harness, synthetic
def _synthetic_pairs(n_sites=12, per=5, seed=1):
    rng = np.random.default_rng(seed)
    rows = []
    for s in range(n_sites):
        for k in range(per):
            c = float(rng.uniform(40, 90))
            rows.append({"site": f"S{s}", "basin": f"B{s % 3}", "year_t": 2010 + k, "marsh_type_base": ["Brackish", "Saline"][s % 2],
                         "cover_t": c, "dcover": float(rng.normal(0, 8))})
    d = pd.DataFrame(rows)
    d["cover_t1"] = d.cover_t + d.dcover
    return d


def test_score_veg_perfect_and_context_columns():
    d = _synthetic_pairs()
    sim = pd.DataFrame({"site": d.site, "year_t": d.year_t, "pred_cover_t1": d.cover_t1})
    ctx = d[["site", "year_t"]].assign(pred_A1=0.0)
    r = X.score_veg(d, sim, n_boot=40, context=ctx)
    lb = r["leaderboard"].set_index("model")
    assert lb.loc["SIM", "r2"] == pytest.approx(1.0) and lb.loc["SIM", "rmse"] == pytest.approx(0)
    assert lb.loc["A1", "role"].startswith("context")
    assert "SIM" in set(r["paired_dR2_vs_A1"].model) and (r["paired_dR2_vs_A1"].dR2_vs_A1 > 0).all()
    assert set(r["per_basin"].basin) == {"B0", "B1", "B2"} and set(r["per_marsh_type"].marsh_type) == {"Brackish", "Saline"}
    assert r["bounds"]["within_0_100"] in (True, False)


def test_score_veg_rejects_missing_rows_and_nan():
    d = _synthetic_pairs()
    ctx = d[["site", "year_t"]].assign(pred_A1=0.0)
    sim = pd.DataFrame({"site": d.site, "year_t": d.year_t, "pred_cover_t1": d.cover_t1})
    with pytest.raises(ValueError):
        X.score_veg(d, sim.iloc[:-1], n_boot=10, context=ctx)
    bad = sim.copy()
    bad.loc[0, "pred_cover_t1"] = np.nan
    with pytest.raises(ValueError):
        X.score_veg(d, bad, n_boot=10, context=ctx)


def test_veg_pairs_inputs_have_no_leakage():
    d = X.load_veg_pairs()
    assert len(d) == 6011 and d.site.nunique() == 335
    inp = X.veg_sim_inputs(d)
    banned = [c for c in inp.columns if c.endswith("_t1") or c in ("dcover", "cover_t1")]
    assert banned == []
    assert set(X.VEG_INPUT_COLS) == set(inp.columns) and inp.mhw_navd88_m.notna().all()
    ctx = X.load_veg_context(d)
    assert len(ctx) == 6011 and ctx["pred_A1"].notna().all()


def test_lobo_basins_identical_to_xb2():
    d = X.load_veg_pairs()
    p = pd.read_csv(X.XB2_PRED)
    assert set(d.basin) == set(p[p.protocol == "LOBO"].basin) and d.basin.nunique() == 10


# ------------------------------------------------------------------ (b) B-BENCH, software check with a copy-of-truth fixture
def test_bbench_inputs_hide_observations_and_harness_runs():
    u = X.load_bbench()
    assert set(X.bbench_sim_inputs(u).columns) == set(X.BBENCH_INPUT_COLS)
    assert u[u.subset == "all"].study.nunique() == 9 and len(u[u.subset == "all"]) == 37
    sim = pd.DataFrame({"subset": u.subset, "unit": u.unit, "pred_lnRR": u.lnRR})   # fixture only: truth copy
    r = X.score_bbench(u, sim, n_boot=30)
    lb = r["leaderboard"]
    s = lb[lb.model == "SIM"]
    assert (s.rmse_obs.abs() < 1e-12).all() and (s.studies_worse_than_M0 == 0).all()
    assert bool(r["gates"].GB4_finite.all()) and set(r["gates"].subset) == {"all", "heavy"}


# ------------------------------------------------------------------ (c) C-BENCH
def test_cbench_inputs_and_harness():
    P = X.load_cbench()
    assert len(P) == 130 and P.station.nunique() == 61
    assert set(X.cbench_sim_inputs(P).columns) == set(X.CBENCH_INPUT_COLS)
    sim = pd.DataFrame({"station": P.station, "t": P.t, "pred_change": P.obs})        # fixture only: truth copy
    r = X.score_cbench(P, {"SIM": sim}, n_boot=30)
    pr = r["primary_later_interval"].set_index("model")
    assert pr.loc["SIM", "n"] == 69 and pr.loc["SIM", "n_stations"] == 40
    assert pr.loc["SIM", "r2"] == pytest.approx(1.0) and bool(pr.loc["SIM", "GC1"]) and bool(pr.loc["SIM", "GC2"])
    assert {"C0", "B_emp_fold", "H0r"} <= set(pr.index)
    assert pr.loc["C0", "r2"] == pytest.approx(-0.324684, abs=1e-5)      # same C0 as X-C2/X-C3
    assert pr.loc["H0r", "r2"] == pytest.approx(0.0400062, abs=1e-5)


# ------------------------------------------------------------------ (d) v3 regeneration (structure only, small n)
def test_regenerate_v3_small_n_is_deterministic_and_rows_match_frozen():
    a = X.regenerate_v3(n=6)
    b = X.regenerate_v3(n=6)
    assert np.array_equal(a.P_v3c_burial_calibrated.to_numpy(), b.P_v3c_burial_calibrated.to_numpy())
    chk = X.check_v3_reproduction(a)
    assert chk["rows_identical_to_frozen_station_predictions"] is True
    assert chk["reproduces_core_metrics"] is False and chk["n_draws"] == 6      # 6 draws cannot reproduce 1,500 draws


# ------------------------------------------------------------------ parameter table and built outputs
def test_parameter_table_integrity():
    p = pd.read_csv(X.PARAMS_CSV, dtype=str, keep_default_na=False)
    assert list(p.columns) == ["name", "value", "low", "high", "units", "process", "citation", "doi_or_url", "verified",
                               "note", "marsh_type_dependent", "oiling_class_dependent"]
    assert p.name.is_unique and set(p.verified) <= {"yes", "no"}
    ok = p[p.verified == "yes"]
    assert ok.doi_or_url.str.strip().ne("").all()
    for doi in ok.doi_or_url:
        assert doi.startswith(("10.", "https://")) or doi == "not retrieved", doi  # never an invented DOI
    for nm in ("mem_a", "mem_b", "mem_c"):
        assert p.set_index("name").loc[nm, "doi_or_url"] == "10.1016/j.ecolmodel.2016.01.013"
    assert (p.set_index("name").loc[[n for n in p.name if n.startswith("salinity_stress_S50")], "verified"] == "no").all()


def test_mem_derived_values_consistent_with_abc():
    p = pd.read_csv(X.PARAMS_CSV).set_index("name")
    a, b, c = (float(p.loc[k, "value"]) for k in ("mem_a", "mem_b", "mem_c"))
    assert float(p.loc["mem_Dopt", "value"]) == pytest.approx(-a / (2 * b), abs=1e-4)
    assert float(p.loc["mem_Bmax", "value"]) == pytest.approx(c - a * a / (4 * b), abs=0.01)
    for k in ("mem_D_zero_biomass_low", "mem_D_zero_biomass_high"):
        d = float(p.loc[k, "value"])
        assert abs(a * d + b * d * d + c) < 0.1


@pytest.mark.skipif(not (OUT / "summary.json").exists(), reason="X-PM2 outputs not built")
def test_built_outputs():
    s = json.loads((OUT / "summary.json").read_text())
    assert s["vegetation_simulator_compared"] is False and s["veg_c"].startswith("dropped")
    assert s["parameters_csv_sha256"] == X.sha256_file(X.PARAMS_CSV)
    pre = json.loads((OUT / "deviations_prescoring.json").read_text())
    assert pre["parameters_csv_sha256"] == s["parameters_csv_sha256"] and len(pre["DEVIATIONS"]) >= 6
    assert s["v3_reproduction"]["rows_identical_to_frozen_station_predictions"] is True
    rec = json.loads((OUT / "recompute_sklearn_cbench.json").read_text())
    for k in rec:
        for m in rec[k].values():
            assert m["max_abs_diff_r2_vs_leaderboard"] < 1e-6
    lb = pd.read_csv(OUT / "leaderboard_cbench_primary_later_interval.csv").set_index("model")
    assert lb.loc["C0", "n"] == 69 and "P_v3c_burial_calibrated" in lb.index


def test_frozen_assets_untouched():
    out = subprocess.run(["git", "status", "--porcelain", "--", "models", "results/f5_process", "results/f5_process_v3",
                          "results/v8_3_experiments/x_b2", "results/v8_3_experiments/x_c2", "results/v8_3_experiments/x_c3"],
                         cwd=ROOT, capture_output=True, text=True).stdout
    assert out.strip() == ""
