"""Tests for validation/v8_3_x_lt3.py (X-LT3). ALL data here are SYNTHETIC test fixtures, not observations."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src", ROOT / "validation"):
    sys.path.insert(0, str(p))
import v8_3_x_lt3 as T  # noqa: E402
import v8_3_long_term as L  # noqa: E402
from shoreline_remediation import ml_benchmark as mb  # noqa: E402

EP = np.array(T.EPOCHS)
YEARS = np.array([2010.5, 2013.7, 2015.6, 2017.7, 2019.6, 2021.9, 2023.3, 2025.5]) - 2010.0


def synth_epochs(n=6, slope_per_yr=-0.01, noise=0.0, seed=0):
    """SYNTHETIC land fractions: land = 0.5 + slope * t + noise (same flight dates for all cells)."""
    rng = np.random.default_rng(seed)
    t = np.tile(YEARS, (n, 1))
    land = 0.5 + slope_per_yr * t + noise * rng.standard_normal(t.shape)
    return land, np.ones_like(land), t, np.full_like(land, 0.4)


def test_slope_target_and_se_match_scipy():
    from scipy.stats import linregress
    land, valid, t, bs = synth_epochs(n=5, slope_per_yr=-0.012, noise=0.02, seed=3)
    d = T.t3_table(land, valid, t, bs)
    for i in range(5):
        r = linregress(t[i], land[i])
        assert d.t3[i] == pytest.approx(-100 * r.slope)
        assert d.t3_se[i] == pytest.approx(100 * r.stderr)


def test_t3_sign_and_units_exact_line():
    land, valid, t, bs = synth_epochs(n=2, slope_per_yr=-0.01)       # loses 0.01 land fraction/yr = 1 m/yr
    d = T.t3_table(land, valid, t, bs)
    assert d.t3.iloc[0] == pytest.approx(1.0) and d.t3_se.iloc[0] == pytest.approx(0.0, abs=1e-9)
    land2, valid2, t2, bs2 = synth_epochs(n=1, slope_per_yr=+0.02)   # gain -> negative T3
    assert T.t3_table(land2, valid2, t2, bs2).t3.iloc[0] == pytest.approx(-2.0)


def test_cohort_filters_and_masking():
    land, valid, t, bs = synth_epochs(n=6, slope_per_yr=-0.01)
    valid[1, [1, 2, 3]] = 0.5                      # only 5 valid epochs -> fails >= 6
    valid[2, 0] = 0.5                              # 2010 invalid -> fails
    valid[3, 6:] = 0.0                             # last valid epoch 2021 -> fails
    bs[4, 7] = 0.4 + 0.2                           # block share jump 0.2 > 0.15 -> fails
    land[5, 0] = 0.95                              # land_2010 outside [0.1, 0.9] -> fails
    d = T.t3_table(land, valid, t, bs)
    assert d.in_cohort.tolist() == [True, False, False, False, False, False]
    assert d.n_valid_epochs[1] == 5 and d.last_valid_year[3] == 2021
    # invalid epochs must not influence the slope: corrupt a masked epoch
    land[0, 3] = 99.0
    valid[0, 3] = 0.1
    assert T.t3_table(land, valid, t, bs).t3[0] == pytest.approx(1.0)


def test_split_half_and_spearman_brown():
    assert T.sb_rho(0.5) == pytest.approx(2 * 0.5 / 1.5)
    assert T.sb_rho(0.0) == 0.0 and np.isnan(T.sb_rho(-1.0))
    rng = np.random.default_rng(1)
    truth = rng.standard_normal(4000)
    a, b = truth + 0.7 * rng.standard_normal(4000), truth + 0.7 * rng.standard_normal(4000)
    s = T.corr_stats(a, b)
    r_expected = 1 / (1 + 0.49)                    # var(truth) / (var(truth) + noise var)
    assert s["pearson_r"] == pytest.approx(r_expected, abs=0.03)
    assert s["sb_rho"] == pytest.approx(2 * s["pearson_r"] / (1 + s["pearson_r"]))
    assert 0 < s["spearman_rank_r"] < 1


def test_half_slopes_require_three_valid_epochs():
    land, valid, t, bs = synth_epochs(n=2, slope_per_yr=-0.01)
    valid[1, [0, 2]] = 0.0                         # half A = {2010, 2015, 2019, 2025}: only 2 valid left
    sa, _, na = T.half_slopes(land, valid, t, T.EPOCHS, T.HALF_A)
    sb, _, nb = T.half_slopes(land, valid, t, T.EPOCHS, T.HALF_B)
    assert np.isfinite(sa[0]) and np.isnan(sa[1]) and na[1] == 2
    assert np.isfinite(sb[1]) and nb[1] == 4
    assert set(T.HALF_A).isdisjoint(T.HALF_B) and set(T.HALF_A) | set(T.HALF_B) == set(T.EPOCHS)


def test_domain_assignment_threshold():
    d = pd.DataFrame({T.FETCH_COL: [999.99, 1000.0, 1000.01, 23.0, 8219.0]})
    assert T.add_domain(d).domain.tolist() == ["INTERIOR", "EDGE", "EDGE", "INTERIOR", "EDGE"]


def synth_frame(n_per_basin=240, seed=0):
    """SYNTHETIC modelling frame: EDGE loss rises with onshore power; INTERIOR loss rises with inundation depth."""
    rng = np.random.default_rng(seed)
    rows = []
    for bi, b in enumerate(T.BASINS):
        n = n_per_basin
        fetch = rng.choice([300.0, 2000.0], n)
        P = rng.uniform(1, 50, n)
        inund = rng.uniform(-0.5, 1.5, n)
        flood = rng.uniform(0, 30, n)
        om = rng.uniform(5, 60, n)
        tr = rng.uniform(0.2, 0.5, n)
        edge = fetch >= 1000
        y = np.where(edge, 0.05 * P ** 1.0, 0.5 * inund + 0.02 * flood) + 0.05 * rng.standard_normal(n)
        blk = [f"{b}|{i % 12}" for i in range(n)]
        rows.append(pd.DataFrame({
            "unit": [f"{b}{i}" for i in range(n)], "basin": b, "grp": blk, "oil_mode": "None", "n_cells": 1,
            "y": y, T.FETCH_COL: fetch, T.P_COL: P, "inundation_depth_m": inund, "crms_sy_flood_gs_pct": flood,
            "crms_soil_organic_matter_pct_0_24cm": om, "mn_tidal_range_m": tr, "log_fetch": np.log(fetch),
            "pre_rate": rng.standard_normal(n), "log_wave_power_onshore": np.log1p(P)}))
    return T.add_domain(pd.concat(rows, ignore_index=True))


FEATS = ["inundation_depth_m", "crms_sy_flood_gs_pct", "crms_soil_organic_matter_pct_0_24cm", "mn_tidal_range_m",
         "log_fetch", "pre_rate", "log_wave_power_onshore"]


def test_pmd_routes_by_domain_and_fits_both_laws():
    df = synth_frame()
    spec = T.make_spec(FEATS)
    m = T.PMD().fit(df, spec)
    p = m.predict(df.drop(columns=["y"]))
    edge = (df.domain == "EDGE").to_numpy()
    assert np.corrcoef(p[edge], df.y[edge])[0, 1] > 0.9 and np.corrcoef(p[~edge], df.y[~edge])[0, 1] > 0.9
    mm = m.parts_["EDGE"][0].theta_[1]
    assert 0.5 <= mm <= 2.0 and mm == pytest.approx(1.0, abs=0.3)


def _grid_preds(m, base, df, col, n=25):
    grid = np.linspace(df[col].min(), df[col].max(), n)
    return np.vstack([m.predict(base.assign(**{col: g})) for g in grid])


def test_monotone_direction_inundation_flood_power():
    """The constraint wiring is verified with squared-error HGBR (strictly monotone). The registered HGBR_L1_Mono arm
    (absolute_error) refits leaf medians after tree growth, so scikit-learn enforces the constraint only approximately:
    there the test requires a positive net effect and small reversals (documented limitation, DEVIATIONS D12)."""
    df = synth_frame(seed=1)
    spec = T.make_spec(FEATS)
    base = df.drop(columns=["y"]).iloc[:60].copy()
    strict = mb.HGBRModel(loss="squared_error").fit(df, spec)
    l1 = mb.HGBRModel().fit(df, spec)
    for col in ("inundation_depth_m", "crms_sy_flood_gs_pct", "log_wave_power_onshore"):
        assert (np.diff(_grid_preds(strict, base, df, col), axis=0) >= -1e-9).all(), f"strict: decreases with {col}"
        pl = _grid_preds(l1, base, df, col)
        assert (pl[-1] - pl[0]).mean() > 0, f"L1: no net increase with {col}"
        assert np.diff(pl, axis=0).min() > -0.15 * (pl.max() - pl.min())
    # unconstrained feature (organic matter) is not forced
    assert T.MONO["inundation_depth_m"] == 1 and T.INTERIOR_MONO == {"inundation_depth_m": 1, "crms_sy_flood_gs_pct": 1}
    # PM-D interior base uses the same direction on its own feature set
    interior = T.PMD().fit(df, spec).parts_["INTERIOR"][0]
    pr = _grid_preds(interior, base, df, "inundation_depth_m")
    assert (pr[-1] - pr[0]).mean() > 0


def test_no_basin_overlap_in_lobo_and_interp_folds():
    df = synth_frame()
    for b, train, test in T.make_folds(df, "LOBO"):
        assert set(train.basin).isdisjoint(set(test.basin)) and set(test.basin) == {b}
    for _, train, test in T.make_folds(df, "interp"):
        assert set(train.grp).isdisjoint(set(test.grp)) and set(train.basin) == set(test.basin)
    with pytest.raises(AssertionError):
        L.assert_disjoint(df, df)


def test_lobo_predictions_cover_every_row_once():
    df = synth_frame(n_per_basin=120)
    arms = {k: v for k, v in T.arm_table().items() if k in ("E0:OLS", "E6:PM-D")}
    arms = {"E0:OLS": (FEATS[4:6], arms["E0:OLS"][1], "E0", "OLS", False),
            "E6:PM-D": (FEATS, arms["E6:PM-D"][1], "E6", "PM-D", False)}
    P = T.run_protocol(df, arms, "LOBO", n_jobs=1)
    assert len(P) == 2 * len(df) and P.groupby("model").row.nunique().eq(len(df)).all()
    for (m, b), g in P.groupby(["model", "basin"]):
        assert g.fold.eq(b).all()          # each row is predicted by the model that held out its own basin


def test_weighted_ols_matches_manual():
    df = synth_frame(n_per_basin=60)
    df["w"] = np.linspace(0.5, 2.0, len(df))
    spec = T.make_spec(FEATS[4:6])
    m = T.WOLS().fit(df, spec)
    A = np.column_stack([np.ones(len(df)), df[FEATS[4:6]].to_numpy()])
    W = np.diag(df.w)
    beta = np.linalg.solve(A.T @ W @ A, A.T @ W @ df.y.to_numpy())
    assert m.beta_ == pytest.approx(beta, rel=1e-6)


def test_hindcast_columns_are_flagged_and_excluded_from_forecast_families():
    fams = T.make_families()
    h = set(T.hindcast_columns())
    assert h and all(c.startswith("hind_") for c in h)
    assert not (h & set(fams["E6"])) and h <= set(fams["E7"])
    arms = T.arm_table()
    assert all(a[4] == (a[2] == "E7") for a in arms.values())


def test_aggregate_units_min_cells_and_attrition_table():
    cells = pd.DataFrame({
        "basin": ["terrebonne"] * 7, "segment": ["S1"] * 5 + ["S2"] * 2, "ix": range(7), "iy": [0] * 7,
        "block": ["b"] * 7, "max_oiling": ["Heavy"] * 7, "t3": np.arange(7.0), "x": 1.0})
    u = L.aggregate_units(cells, "seg", "t3", ["x"])
    assert len(u) == 1 and u.n_cells.iloc[0] == 5 and u.y.iloc[0] == pytest.approx(2.0)
