"""Tests for scripts/v8_3_crms_b2.py and validation/v8_3_x_b2.py (X-B2).  Fixtures are SYNTHETIC (generated here, software-only):
they check pairing, leakage, imputation inside folds, fold structure and metric recompute, not scientific validity.
Checks on the built outputs run only if results/v8_3_experiments/x_b2/ exists."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT, ROOT / "src", ROOT / "validation", ROOT / "scripts"):
    sys.path.insert(0, str(_p))
import v8_3_x_b2 as B  # noqa: E402
import v8_3_crms_b2 as D  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "x_b2"
B2 = ROOT / "data" / "external" / "v8_3_crms_b2"


def synth_panel(n_sites=6, years=range(2008, 2014), seed=0):
    """SYNTHETIC site-year panel with the CRMS column names used by build_pairs."""
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n_sites):
        for y in years:
            if i == 0 and y == 2010:
                continue                                    # gap year: no pair across it
            rows.append(dict(site=f"S{i}", year=y, cover_total=float(rng.uniform(40, 90)),
                             marsh_type_base=["Brackish", "Saline", "Freshwater"][i % 3],
                             storm_name="X" if y == 2012 else np.nan, storm_min_dist_km=50.0 if y == 2012 else np.nan,
                             storm_wind_proxy_kt=60.0 if y == 2012 else np.nan, storm_before_survey=True if y == 2012 else np.nan,
                             **{c: float(rng.normal()) for c in B.WEATHER}))
    return pd.DataFrame(rows)


def synth_sites(n=6):
    return pd.DataFrame({"site": [f"S{i}" for i in range(n)], "basin": [f"B{i % 3}" for i in range(n)],
                         "dwh_oiling_stratum": "no_SCAT_within_500m"})


def synth_env(n=6):
    return pd.DataFrame({"site": [f"S{i}" for i in range(n)], "elev_median_m": np.linspace(0.1, 0.5, n), "mn_tidal_range_m": 0.3})


def test_pairs_are_consecutive_and_target_is_difference():
    p = synth_panel()
    d = B.build_pairs(p, synth_sites(), synth_env())
    assert (d.year_t1 == d.year_t + 1).all()
    assert not ((d.site == "S0") & d.year_t.isin([2009, 2010])).any()          # pairs touching the 2010 gap are absent
    row = d.iloc[3]
    c = p.set_index(["site", "year"]).cover_total
    assert row.dcover == pytest.approx(c[(row.site, row.year_t1)] - c[(row.site, row.year_t)])


def test_forecast_family_has_no_t_plus_1_values():
    """Leakage check: F columns carry no t+1 information, and altering every t+1 value leaves F unchanged."""
    fam = B.families()
    assert not [c for c in fam["F"] if c.endswith("_t1") or "storm" in c or c in ("dcover", "cover_t1")]
    assert set(fam["F"]) < set(fam["H"]) and set(fam["H"]) - set(fam["F"]) == set(B.H_EXTRA)
    assert all(c.endswith("_t1") for c in B.H_EXTRA)
    p = synth_panel()
    d0 = B.build_pairs(p, synth_sites(), synth_env())
    q = p.copy()
    late = q.year >= 2009                                   # perturb the values that serve as t+1 in some pair
    q.loc[late, ["pdsi_gs_mean", "precip_gs_in", "storm_wind_proxy_kt"]] += 5.0
    d1 = B.build_pairs(q, synth_sites(), synth_env())
    # F columns of year t are changed only where the row at year t itself was changed (year >= 2009), never by year t+1
    first = d0.year_t == 2008
    for c in B.F_COLS:
        np.testing.assert_allclose(d0.loc[first, c].to_numpy(), d1.loc[first, c].to_numpy())


def test_storm_missing_means_no_storm_and_h_columns_come_from_t_plus_1():
    d = B.build_pairs(synth_panel(), synth_sites(), synth_env())
    s = d[d.year_t1 == 2012]
    assert (s.storm_any_t1 == 1).all() and (s.storm_wind_proxy_kt_t1 == 60).all() and (s.storm_before_survey_t1 == 1).all()
    o = d[d.year_t1 != 2012]
    assert (o.storm_any_t1 == 0).all() and (o.storm_wind_proxy_kt_t1 == 0).all() and o.storm_min_dist_km_t1.isna().all()


def test_impute_wrap_uses_training_fold_only():
    rng = np.random.default_rng(1)
    tr = pd.DataFrame({"a": rng.normal(size=60), "b": rng.normal(size=60)}); tr["y"] = tr.a
    tr.loc[:9, "b"] = np.nan
    te = pd.DataFrame({"a": [0.0, 1.0], "b": [np.nan, 1000.0]})        # test values must not influence the medians
    spec = B.mb.TaskSpec(features=("a", "b"), target="y", block_col="g")
    m = B.ImputeWrap(B.mb.OLSModel).fit(tr, spec)
    assert m.med_["b"] == pytest.approx(tr.b.median()) and m.ind_ == ["b"]
    assert np.isfinite(m.predict(te)).all()
    full = B.ImputeWrap(B.mb.OLSModel).fit(tr.assign(b=tr.b.fillna(0.0)), spec)
    assert full.ind_ == []                                              # no indicator when the training fold has no missing value


def test_folds_hold_out_whole_groups():
    d = B.build_pairs(synth_panel(years=range(2012, 2021)), synth_sites(), synth_env())
    for tr, te in B.make_folds(d, "LOBO"):
        assert not set(d.basin.iloc[tr]) & set(d.basin.iloc[te])
    for tr, te in B.make_folds(d, "GroupKFold5"):
        assert not set(d.site.iloc[tr]) & set(d.site.iloc[te])
    (tr, te), = B.make_folds(d, "temporal")
    assert d.year_t1.iloc[tr].max() <= B.TEMPORAL_SPLIT and d.year_t1.iloc[te].min() >= B.TEMPORAL_SPLIT + 1


def test_fit_predict_runs_all_arms_and_matches_sklearn_metrics():
    rng = np.random.default_rng(2)
    n = 300
    d = pd.DataFrame({"site": [f"S{i // 5}" for i in range(n)], "basin": [f"B{i // 100}" for i in range(n)],
                      "cover_t": rng.uniform(30, 90, n), "x": rng.normal(size=n)})
    d.loc[::7, "x"] = np.nan
    d["dcover"] = -0.3 * d.cover_t + 2 * d.x.fillna(0) + rng.normal(size=n)
    folds = B.make_folds(d, "LOBO")
    for name, fac in B.arm_factories().items():
        p = B.fit_predict(d, folds, ["cover_t", "x"], fac)
        assert np.isfinite(p).all(), name
        a, b = B.pooled_metrics(d.dcover, p), B.sklearn_recompute(d.dcover, p)
        assert all(a[k] == pytest.approx(b[k], rel=1e-9, abs=1e-9) for k in ("r2", "rmse", "mae", "bias"))


def test_et_params_equal_x_p1_params():
    import v8_3_long_term as L
    assert B.ET_PARAMS == L.ET_PARAMS


def test_assign_basin_inside_nearest_and_dropped():
    from shapely.geometry import box
    polys = {"A": box(-90.0, 29.0, -89.5, 29.5)}
    b, m, _ = D.assign_basin([-89.75, -89.49, -88.0], [29.25, 29.25, 29.25], polys)   # inside, ~0.5 km east, far
    assert (b[0], m[0]) == ("A", "inside") and (b[1], m[1]) == ("A", "nearest<=2km") and b[2] is None and m[2] == "dropped"


def test_scat_stratum_descriptive_rule():
    s = D.scat_stratum(pd.DataFrame({"site": ["a", "b"], "d_surveyed_m": [100.0, 900.0], "nearest_max_oiling": ["Light", "Heavy"]}))
    assert s.dwh_oiling_stratum.tolist() == ["Light", "no_SCAT_within_500m"]


def test_split_half_reliability_high_when_signal_dominates():
    """SYNTHETIC plots: a large site-level change with small plot noise gives reliability near 1."""
    rng = np.random.default_rng(3)
    rows = []
    for s in range(40):
        eff = rng.normal(0, 10)
        for pid in range(10):
            for y, base in ((2010, 50.0), (2011, 50.0 + eff)):
                rows.append((f"S{s}", f"S{s}-V{pid}", y, base + rng.normal(0, 1)))
    plots = pd.DataFrame(rows, columns=["site", "plot_id", "year", "cover"])
    pairs = pd.DataFrame({"site": [f"S{s}" for s in range(40)], "year_t": 2010})
    r = B.split_half_reliability(plots, pairs, n_splits=5)
    assert r["reliability_spearman_brown_median"] > 0.9 and r["n_pairs_used"] == 40


# ------------------------------------------------------------------------------------------ built outputs
built = pytest.mark.skipif(not (OUT / "summary.json").exists(), reason="X-B2 outputs not built")


@built
def test_built_summary_and_recompute():
    s = json.loads((OUT / "summary.json").read_text())
    assert s["no_winner_selected"] and s["sklearn_recompute_all_match"] and s["DEVIATIONS"]
    assert s["deviations_written_before_scoring"] and (OUT / "deviations_prescoring.json").exists()
    assert (pd.read_csv(OUT / "sklearn_recompute.csv").match).all()


@built
def test_built_leaderboard_complete_and_no_t1_in_forecast_family():
    lb = pd.read_csv(OUT / "leaderboard.csv")
    assert set(lb.protocol) == {"LOBO", "GroupKFold5", "temporal"}
    assert len(lb) == 3 * 7 and set(lb.arm) == {"A1", "OLS", "HGBR_L1", "ExtraTrees"}
    s = json.loads((OUT / "summary.json").read_text())
    assert not [c for c in s["families"]["F"] if c.endswith("_t1")]
    n = lb[lb.protocol != "temporal"].n.unique()
    assert len(n) == 1                                                       # same held-out rows for every arm in LOBO / GroupKFold5


@built
def test_built_lobo_holds_out_every_basin_and_pairs_are_consecutive():
    d = pd.read_csv(OUT / "pairs.csv")
    assert (d.year_t1 == d.year_t + 1).all() and d.basin.notna().all()
    pb = pd.read_csv(OUT / "per_basin_metrics.csv")
    assert set(pb[pb.protocol == "LOBO"].basin) == set(d.basin)
    assert pb[(pb.protocol == "LOBO") & (pb.arm == "A1")].n.sum() == len(d)


@built
def test_built_site_data_cover_all_sites():
    t = pd.read_csv(B2 / "site_table.csv")
    assert len(t) == 341 and t.basin.notna().all()
    e = pd.read_csv(B2 / "site_env_features.csv")
    assert len(e) == 341 and e[["elev_median_m", "mn_tidal_range_m"]].notna().all().all()
