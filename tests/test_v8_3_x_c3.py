"""Tests for validation/v8_3_x_c3.py (X-C3). All fixtures marked SYNTHETIC are generated here (software-only checks);
they are not observations and carry no scientific meaning."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src", ROOT / "validation"):
    sys.path.insert(0, str(p))
import v8_3_x_c3 as X3  # noqa: E402


def synthetic_df(n_st=25, seed=1):
    """SYNTHETIC cohort in the build_f5_set layout (software-only)."""
    rng = np.random.default_rng(seed)
    rows = []
    for s in range(n_st):
        a = 6 + rng.normal(0, 1)
        t0 = 1.0
        for k, e in enumerate(sorted(rng.uniform(0.4, 3, size=rng.integers(1, 4)))):
            y = a - 0.4 * e + rng.normal(0, 0.3)
            rows.append({"station": f"s{s}", "fold": s % 5, "t": t0 + e, "elapsed": e, "obs": y - a, "ln_pah0": a})
    df = pd.DataFrame(rows)
    X = pd.DataFrame({"f1": rng.normal(size=len(df)), "f2": rng.normal(size=len(df))})
    X = X.groupby(df.station.to_numpy()).transform("first")   # static per station
    return df.reset_index(drop=True), X


def test_future_observations_cannot_affect_prediction():
    df, X = synthetic_df()
    sec, ints, _ = X3.cross_validate_hier(df, X, arms=("H1",))
    df2 = df.copy()
    te_idx = df.index[df.fold == 0]
    # change the LAST (target) observation of every fold-0 station with >=3 post-t0 samples: the held-out station's own
    # later samples must not change any of its predictions (its fit is unaffected because it is not a training station)
    changed = set()
    for s, g in df.loc[te_idx].groupby("station"):
        if len(g) >= 3:
            df2.loc[g.index[-1], "obs"] += 5.0
            changed.add(s)
    assert changed
    sec2, ints2, _ = X3.cross_validate_hier(df2, X, arms=("H1",))
    mg = ints.merge(ints2, on=["station", "t_i", "t_j"], suffixes=("", "_2"))
    assert len(mg) == len(ints) > 0
    m0 = mg[mg.station.isin(set(df.station[df.fold == 0]))]
    assert len(m0) > 0 and m0.station.isin(changed).any()
    assert np.allclose(m0.pred, m0.pred_2)                       # fold-0 predictions identical
    # secondary change-scale prediction conditions on t0 only -> unaffected for fold-0 rows
    assert np.allclose(sec["H1"][te_idx], sec2["H1"][te_idx])
    # a perturbation of a sample at or before t_i must change the prediction (the history is actually used)
    df3 = df.copy()
    g = df[df.station.isin(changed)].sort_values("t").groupby("station").head(1).index
    df3.loc[g, "obs"] += 2.0
    _, ints3, _ = X3.cross_validate_hier(df3, X, arms=("H1",))
    m3 = ints.merge(ints3, on=["station", "t_i", "t_j"], suffixes=("", "_3"))
    m3 = m3[m3.station.isin(changed)]
    assert not np.allclose(m3.pred, m3.pred_3)


def test_fit_uses_training_stations_only_and_no_overlap():
    df, X = synthetic_df()
    _, _, info = X3.cross_validate_hier(df, X, arms=("H0",))
    df2 = df.copy()
    te = df.fold == 0
    df2.loc[te, "obs"] += 3.0                              # changes only the held-out stations of fold 0
    _, _, info2 = X3.cross_validate_hier(df2, X, arms=("H0",))
    f0, f0b = info["H0"][0], info2["H0"][0]
    assert f0["fold"] == 0 and f0["coef"] == f0b["coef"] and f0["sigma2"] == f0b["sigma2"]   # fold-0 fit unaffected
    assert f0["n_train_stations"] == df[~te].station.nunique()
    assert f0["n_train_obs"] == int((~te).sum() + df[~te].station.nunique())                  # + one t0 sample each
    # fold-1 fit DOES see the changed fold-0 stations (they are training stations there)
    assert info["H0"][1]["coef"] != info2["H0"][1]["coef"]


def test_posterior_mean_shrinks_to_history():
    # SYNTHETIC: no noise limit -> posterior mean of the target is the exact line through two points
    fit = X3.HierFit(True, False, False, np.array([5.0, -0.4]), 1.0, 1.0, 1e-8, {})
    e, y = np.array([0.0, 1.0]), np.array([6.0, 5.0])      # line y = 6 - 1*e
    assert fit.posterior_mean(np.zeros(0), e, y, 2.0) == pytest.approx(4.0, abs=1e-4)


def test_sign_constraints_translate_and_unknown_raises():
    names = ["elev_median_m", "inundation_depth_m", "log1p(fetch_mean16_m)", "log1p(wave_power_mean_w_m)", "x"]
    lo, hi = X3.beta_bounds(names, False, True, "K2")
    cn = X3.coef_names(names, False, True)
    assert lo[cn.index("slope:elev_median_m")] == 0 and np.isinf(hi[cn.index("slope:elev_median_m")])
    assert hi[cn.index("slope:inundation_depth_m")] == 0 and hi[cn.index("slope:log1p(wave_power_mean_w_m)")] == 0
    assert np.isinf(lo[cn.index("slope:x")]) and np.isinf(hi[cn.index("slope:x")])
    with pytest.raises(ValueError):
        X3.beta_bounds(["a", "b"], False, True, "K2")


def test_constrained_fit_respects_bounds():
    df, X = synthetic_df()
    X = X.rename(columns={"f1": "elev_median_m", "f2": "inundation_depth_m"})
    # SYNTHETIC: build a fit with only two of the K2 names present -> must raise (silent ignore is forbidden)
    with pytest.raises(ValueError):
        X3.cross_validate_hier(df, X, arms=("H1_sign",))


def test_saved_results_cohort_and_comparators():
    out = X3.OUT
    if not (out / "summary.json").exists():
        pytest.skip("results not generated")
    s = json.loads((out / "summary.json").read_text())
    assert (s["n_stations"], s["n_cells"], s["n_later_intervals"]) == (61, 130, 69)
    assert s["later_interval_set_identical_to_X_C2"] is True
    assert max(s["comparator_recheck_max_abs_diff_vs_X_C2_saved"].values()) < 1e-6
    rc = json.loads((out / "recompute_sklearn.json").read_text())
    assert rc["max_abs_diff_r2_all"] < 1e-5
    assert s["compound_ratio_secondary"].startswith("not run")
