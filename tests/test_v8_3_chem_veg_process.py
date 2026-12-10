"""Tests for validation/v8_3_chem_process.py (X-C2) and validation/v8_3_veg_process.py (X-B1).
All fixtures marked SYNTHETIC are generated here; they are not observations."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src", ROOT / "validation", ROOT / "scripts"):
    sys.path.insert(0, str(p))
import v8_3_chem_process as CP  # noqa: E402
import v8_3_veg_process as VP  # noqa: E402


# ------------------------------------------------------------------ X-C2
def synth_chem(n_st=30, seed=0, wave_effect=-0.8):
    """SYNTHETIC stations. True rate DEcreases with wave power (opposite to the K2 a-priori sign) so an unconstrained fit
    wants a negative wave coefficient and a sign-constrained fit must not."""
    rng = np.random.default_rng(seed)
    rows = []
    for s in range(n_st):
        feats = {"elev_median_m": rng.normal(-0.3, 0.5), "inundation_depth_m": rng.normal(0.5, 0.5),
                 "mn_tidal_range_m": rng.normal(0.33, 0.05), "fetch_mean16_m": rng.uniform(200, 4000),
                 "wave_power_mean_w_m": rng.uniform(0.5, 19), "dist_open_water_m": rng.uniform(0, 150),
                 "crms_om_pct": rng.uniform(5, 30), "crms_bd_gcm3": rng.uniform(0.19, 1.0),
                 "dist_mississippi_channel_km": rng.uniform(0.2, 70)}
        k = np.exp(-1.0 + wave_effect * (np.log1p(feats["wave_power_mean_w_m"]) - 1.8))
        for el in (0.4, 1.2, 2.0):
            rows.append({"station": f"S{s}", "fold": s % 5, "elapsed": el, "obs": -k * el + rng.normal(0, 0.05),
                         "oil_class": "heavy" if s % 2 else "moderate", **feats})
    return pd.DataFrame(rows)


def test_feature_names_and_transform():
    df = synth_chem(5)
    X = CP.transform_features(df)
    assert list(X.columns) == CP.feature_names() and np.isfinite(X.to_numpy()).all()
    assert np.allclose(X["log1p(wave_power_mean_w_m)"], np.log1p(df.wave_power_mean_w_m))


def test_k2_signs_respected_and_k1_free():
    df = synth_chem()
    X = CP.transform_features(df)
    _, i1 = CP.fit_rate_model(X, df.station, df.elapsed, df.obs, None)
    _, i2 = CP.fit_rate_model(X, df.station, df.elapsed, df.obs, CP.K2_SIGNS)
    assert i1["b"]["log1p(wave_power_mean_w_m)"] < -0.1            # unconstrained model follows the (synthetic) data
    for name, sgn in CP.K2_SIGNS.items():
        assert sgn * i2["b"][name] >= -1e-9, f"{name} violates its sign constraint"
    assert i2["b"]["log1p(wave_power_mean_w_m)"] == pytest.approx(0.0, abs=1e-6)   # pinned at the zero bound


def test_unknown_sign_key_is_an_error_not_silently_ignored():
    with pytest.raises(ValueError):
        CP.sign_bounds(["a", "b"], {"c": 1})


def test_k2_signs_match_real_feature_names():
    assert set(CP.K2_SIGNS) <= set(CP.feature_names())


def test_scaler_fitted_on_training_stations_only():
    df = synth_chem(20)
    X = CP.transform_features(df)
    tr = df.fold != 0
    sc = CP.Standardiser().fit(X[tr], df.station[tr])
    uniq = X[tr].assign(s=df.station[tr]).drop_duplicates("s").drop(columns="s")
    assert np.allclose(sc.mean_.to_numpy(), uniq.mean().to_numpy())
    assert not np.allclose(sc.mean_.to_numpy(), X.drop_duplicates().mean().to_numpy())    # differs from all-data mean
    # predictions must not change if test-fold feature values are altered (they are never used to fit)
    g1, _ = CP.fit_rate_model(X[tr], df.station[tr], df.elapsed[tr], df.obs[tr], None)
    X2 = X.copy()
    X2.loc[~tr, "crms_om_pct"] += 1000.0
    g2, _ = CP.fit_rate_model(X2[tr], df.station[tr], df.elapsed[tr], df.obs[tr], None)
    assert np.allclose(g1(X[tr], df.elapsed[tr]), g2(X2[tr], df.elapsed[tr]))


def test_standardiser_counts_each_station_once():
    X = pd.DataFrame({"a": [0.0, 0.0, 0.0, 10.0]})                 # SYNTHETIC: station s1 has three rows
    sc = CP.Standardiser().fit(X, pd.Series(["s1", "s1", "s1", "s2"]))
    assert sc.mean_["a"] == pytest.approx(5.0)


def test_cross_validate_no_station_overlap_and_all_predicted():
    df = synth_chem(20)
    X = CP.transform_features(df)
    pred, info = CP.cross_validate(df, X)
    for m in ("K1", "K2", "HGBR_L1"):
        assert np.isfinite(pred[m]).all()
    assert len(info["K1"]) == 5
    assert (pred["K1"] <= 0).all()                                    # first-order decay never predicts an increase


def test_cross_validate_detects_station_overlap():
    df = synth_chem(20)
    df.loc[df.index[0], "fold"] = (df.fold.iloc[0] + 1) % 5          # one row of station S0 moved to another fold
    with pytest.raises(AssertionError):
        CP.cross_validate(df, CP.transform_features(df))


def test_interval_frame_matches_definition():
    P = pd.DataFrame({"station": ["a", "a", "a", "b"], "oil_class": ["heavy"] * 3 + ["moderate"],
                      "obs": [-0.1, -0.4, -0.5, -0.2], "m": [-0.2, -0.3, -0.6, -0.1]})
    L = CP.interval_frame(P, np.array([1.0, 2.0, 3.0, 1.0]), ["m"])
    assert len(L) == 2 and np.allclose(L.obs, [-0.3, -0.1]) and np.allclose(L.m, [-0.1, -0.3])


def test_score_table_gates_and_recomputed_r2():
    from sklearn.metrics import r2_score
    rng = np.random.default_rng(1)
    D = pd.DataFrame({"station": np.repeat([f"s{i}" for i in range(15)], 3), "oil_class": np.repeat(["heavy", "moderate", "heavy"] * 5, 3)})
    D["obs"] = rng.normal(size=len(D))
    D["C0"] = 0.0
    D["good"] = D.obs + rng.normal(0, 0.1, len(D))                    # SYNTHETIC near-perfect model
    D["ref"] = D.obs * 0.2
    t = CP.score_table(D, ["C0", "good", "ref"], ref="ref", n_boot=100).set_index("model")
    assert t.loc["good", "r2"] == pytest.approx(r2_score(D.obs, D.good))
    assert bool(t.loc["good", "GC1"]) and bool(t.loc["good", "GC2"]) and bool(t.loc["good", "GC3"])
    assert not bool(t.loc["C0", "GC2"])


def test_real_xc2_outputs_exist_and_recompute_matches():
    d = ROOT / "results/v8_3_experiments/x_c2"
    if not (d / "summary.json").exists():
        pytest.skip("X-C2 results not generated")
    rec = json.loads((d / "recompute_sklearn.json").read_text())
    for part in rec.values():
        for m in part.values():
            assert m["max_abs_diff_vs_leaderboard_r2"] < 1e-5


# ------------------------------------------------------------------ X-B1
def synth_veg(n_studies=6, seed=0):
    """SYNTHETIC studies, 4 units each, lnRR depends on t and a study-level feature."""
    rng = np.random.default_rng(seed)
    rows = []
    for s in range(n_studies):
        f = rng.normal()
        for k, t in enumerate((0.5, 1.5, 2.5, 3.5)):
            rows.append({"study": f"St{s}", "year": 2010 + k, "zone": 1, "t": t, "lnRR": -0.8 * np.exp(-t / 2) + 0.3 * f + rng.normal(0, 0.05),
                         "reference_cover": 60.0, "heavy": float(s % 2 == 0), "elev_median_m": f, **{n: rng.normal() for n in VP.feat_names()[1:]}})
    d = pd.DataFrame(rows)
    d[VP.feat_names()[0]] = d.elev_median_m
    return d


def test_loso_no_study_overlap_and_oof_residuals():
    u = synth_veg()
    p = VP.loso(u, VP.feat_names())
    assert set(p.study) == set(u.study) and np.isfinite(p[VP.MODELS].to_numpy()).all()
    s = "St0"
    tr = u[u.study != s]
    f = VP.fit_m0_ridge(tr, VP.feat_names())
    manual = np.empty(len(tr))
    for q in tr.study.unique():
        m = (tr.study == q).to_numpy()
        manual[m] = tr.lnRR.to_numpy()[m] - tr.lnRR[~m].mean()
    assert np.allclose(f.oof_residuals, manual)                       # out-of-fold, never in-sample


def test_veg_scaler_uses_training_rows_only():
    u = synth_veg()
    tr = u[u.study != "St1"]
    f = VP.fit_m0_ridge(tr, VP.feat_names())
    A = VP.design(tr, VP.feat_names())
    assert np.allclose(f.scaler.mu_, A.mean(0))
    te = u[u.study == "St1"].copy()
    te2 = te.assign(**{VP.feat_names()[1]: te[VP.feat_names()[1]] + 50})
    assert np.allclose(VP.fit_m0_ridge(tr, VP.feat_names())(te), f(te))   # deterministic, test never enters the fit
    assert not np.allclose(f(te), f(te2))                               # but the prediction does use test features


def test_ridge_needs_three_training_studies():
    u = synth_veg(3)
    with pytest.raises(ValueError):
        VP.fit_m0_ridge(u[u.study != "St0"], VP.feat_names())


def test_run_cohort_and_gates_on_synthetic():
    u = synth_veg(8)       # 8 studies -> 4 heavy studies, as in B-BENCH
    ua = u[["study", "year", "zone", "t", "lnRR", "reference_cover"]].assign(subset="all")
    uh = ua[u.heavy.to_numpy() == 1.0]
    sfeat = u.groupby("study")[VP.feat_names()].mean()
    # study-level features: build from the synthetic table directly
    all_tab, heavy_tab, preds = VP.run_cohort(ua, uh, sfeat, n_boot=50)
    assert set(all_tab.model) == set(VP.MODELS) and all_tab.n_studies.iloc[0] == 8
    g = VP.apply_gates(all_tab, heavy_tab)
    assert set(g) == {"M0_ridge", "HGBR_L1"} and all(isinstance(v["gates_pass"], bool) for v in g.values())


def test_study_features_average_over_sites():
    sf = pd.DataFrame({"study": ["A", "A", "B"], "elev_median_m": [0.0, 1.0, 5.0], "inundation_depth_m": 1.0, "mn_tidal_range_m": 0.3,
                       "fetch_mean16_m": 100.0, "wave_power_mean_w_m": 1.0, "dist_open_water_m": 10.0, "crms_om_pct": 20.0,
                       "crms_bd_gcm3": 0.3})
    s = VP.study_features(sf)
    assert s.loc["A", "elev_median_m"] == 0.5 and s.loc["B", "elev_median_m"] == 5.0


def test_real_xb1_is_blocked_with_fewer_than_five_located_studies():
    r = VP.run()
    assert r["studies_located"] < VP.MIN_STUDIES and r["result"] == "BLOCKED"
    assert not (VP.OUT / "leaderboard.csv").exists()
