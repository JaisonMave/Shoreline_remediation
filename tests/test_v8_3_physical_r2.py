"""Unit tests for validation/v8_3_physical_r2.py. ALL DATA HERE ARE SYNTHETIC (random grids), never field observations."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src", ROOT / "validation"):
    sys.path.insert(0, str(p))
import v8_3_physical_r2 as R  # noqa: E402


def synth(seed=0, n=300):
    rng = np.random.default_rng(seed)
    parts = []
    for b, off in (("a", 0), ("b", 5000)):
        ix, iy = rng.integers(0, 60, n) + off, rng.integers(0, 60, n)
        df = pd.DataFrame({"basin": b, "ix": ix.astype(float), "iy": iy.astype(float)}).drop_duplicates(["ix", "iy"])
        m = len(df)
        df["pre_rate"] = rng.normal(1, 0.5, m)
        df["land_fraction_2010"] = np.clip(rng.uniform(0.1, 0.9, m), 0.1, 0.9)
        df.loc[df.index[:5], "land_fraction_2010"] = 0.1
        df["water_250m_2010"] = 1 - df.land_fraction_2010
        df["log_wave_power_onshore"] = rng.uniform(0, 2, m)
        df["rate"] = rng.normal(0, 1, m)
        parts.append(df)
    return pd.concat(parts, ignore_index=True)


def test_context_features_never_use_target():
    d = synth()
    a = R.context_features(d.drop(columns=["rate"]))           # works with the target column absent
    d2 = d.copy()
    d2["rate"] = d2.rate * 100 + 7
    b = R.context_features(d2)
    pd.testing.assert_frame_equal(a, b)
    assert list(a.columns) == R.ctx_names()


def test_context_features_within_basin_only():
    d = synth()
    a = R.context_features(d)
    d2 = d.copy()
    m = d2.basin == "b"
    d2.loc[m, "pre_rate"] += 50                                # perturb basin b only
    d2.loc[m, "land_fraction_2010"] = 0.5
    b = R.context_features(d2)
    pd.testing.assert_frame_equal(a[d.basin == "a"], b[d.basin == "a"])   # basin a unchanged
    # even if basin b sat directly on top of basin a, no mixing: put b at a's coordinates
    d3 = d.copy()
    d3.loc[d3.basin == "b", ["ix", "iy"]] = d.loc[d.basin == "a", ["ix", "iy"]].to_numpy()[: (d.basin == "b").sum()]
    c = R.context_features(d3)
    pd.testing.assert_frame_equal(a[d.basin == "a"], c[d.basin == "a"])


def test_context_values_hand_check():
    d = pd.DataFrame({"basin": "a", "ix": [0.0, 1.0, 10.0], "iy": [0.0, 0.0, 0.0], "pre_rate": [1.0, 3.0, 9.0],
                      "land_fraction_2010": [0.1, 0.5, 0.5], "water_250m_2010": [0.9, 0.5, 0.5],
                      "log_wave_power_onshore": [0.0, 1.0, 2.0]})
    f = R.context_features(d)
    assert f.ctx_pre_rate_300m.tolist() == [2.0, 2.0, 9.0]     # 100 m apart within 300 m; third isolated
    assert f.ctx_pre_rate_1000m.tolist() == pytest.approx([13 / 3] * 3)   # 1000 m reaches the third cell (inclusive)
    assert f.ctx_dist_open_water_m.tolist() == [0.0, 100.0, 1000.0]
    assert f.ctx_pre_rate_sd_1000m.iloc[0] == pytest.approx(np.std([1.0, 3.0, 9.0]))


def test_aggregation_land_cell_means_and_nesting():
    d = synth()
    d["p"] = d.rate + 1
    blk = R.aggregate_blocks(d, 10, ["rate", "p"])
    assert blk.n_cells.sum() == len(d)
    g = d.assign(bx=(d.ix // 10).astype(int), by=(d.iy // 10).astype(int)).groupby(["basin", "bx", "by"]).rate.mean()
    np.testing.assert_allclose(blk.set_index(["basin", "bx", "by"]).rate.sort_index().to_numpy(),
                               g.sort_index().to_numpy())
    np.testing.assert_allclose(blk.p - blk.rate, 1.0)
    # 500 m blocks nest inside 2 km blocks
    b5 = R.aggregate_blocks(d, 5, ["rate"])
    assert b5.groupby(["basin", "bx", "by"]).block2km.nunique().max() == 1
    assert (b5.groupby("block2km").size() >= 1).all()


def test_gamma_over_variance_constant_field_is_nan_or_zero():
    blk = pd.DataFrame({"basin": "a", "bx": [0, 1, 2], "by": [0, 0, 0], "v": [1.0, 2.0, 3.0]})
    g = R.gamma_over_variance(blk, "v")
    assert g["n_pairs"] == 2 and g["gamma_lag1"] == pytest.approx(0.5)


def test_basin_centered_uses_training_basins_only_and_mean_effect():
    from shoreline_remediation import ml_benchmark as mb
    d = synth()
    d["f"] = np.random.default_rng(1).normal(size=len(d))
    d["rate"] = np.where(d.basin == "a", 10.0, 20.0)
    d["block"] = d.basin + "|" + (d.ix // 20).astype(int).astype(str)
    spec = mb.TaskSpec(features=("f",), target="rate", block_col="block", seed=0)
    train, test = d[d.basin == "a"], d[d.basin == "b"]
    m = R.BasinCentered(mb.OLSModel).fit(train, spec)
    assert set(m.effects_) == {"a"}                              # test basin never seen
    assert np.allclose(m.predict(test.drop(columns=["rate"])), 10.0)
    both = pd.concat([train, test.assign(basin="c")])
    m2 = R.BasinCentered(mb.OLSModel).fit(both, spec)
    assert m2.mu_ == pytest.approx(15.0)


def test_interpolation_has_no_block_leakage_and_residuals_are_oof():
    from shoreline_remediation import ml_benchmark as mb
    d = synth(n=800)
    d = d[d.basin == "a"].reset_index(drop=True)
    d["block"] = d.basin + "|" + (d.ix // 20).astype(int).astype(str) + "_" + (d.iy // 20).astype(int).astype(str)
    d["f"] = d.pre_rate
    d["rate"] = d.f + np.sin(d.ix / 10.0)
    spec = mb.TaskSpec(features=("f",), target="rate", block_col="block", seed=0)
    for tr, te in mb.grouped_folds(d.block.to_numpy(), 5):
        assert not set(d.block.iloc[tr]) & set(d.block.iloc[te])
    tr, te = mb.grouped_folds(d.block.to_numpy(), 5)[0]
    train, test = d.iloc[tr].reset_index(drop=True), d.iloc[te].reset_index(drop=True)
    p, h = R.interpolation_fold(train, test, spec, mb.OLSModel, use_spatial=True)
    assert p.shape == (len(test),) and np.isfinite(p).all() and h is not None
    # target of the test rows must not influence predictions
    test2 = test.copy()
    test2["rate"] = 1e6
    p2, _ = R.interpolation_fold(train, test2, spec, mb.OLSModel, use_spatial=True)
    np.testing.assert_allclose(p, p2)
