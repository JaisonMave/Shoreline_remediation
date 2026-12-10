"""Tests for validation/v8_3_chemical_eiv.py (X-C1). All data here are SYNTHETIC, generated in the tests."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src", ROOT / "validation"):
    sys.path.insert(0, str(p))
import v8_3_chemical_eiv as E  # noqa: E402


def synth(n=1500, lam=0.5, beta=-0.3, seed=1):
    """SYNTHETIC: true ln P0 ~ N(7.5, s_true); measured t0 = true + eps (reliability lam); true rate = beta*(true-7.5)-0.4.
    Campaigns at 0.5, 1.0, 1.5 y after t0; later-campaign values carry independent noise."""
    rng = np.random.default_rng(seed)
    s_true = 1.0
    s_eps = s_true * np.sqrt((1 - lam) / lam)
    rows = []
    for st in range(n):
        true0 = rng.normal(7.5, s_true)
        meas0 = true0 + rng.normal(0, s_eps)
        rate = beta * (true0 - 7.5) - 0.4
        ys = [true0 + rate * t + rng.normal(0, 0.15) for t in (0.5, 1.0, 1.5)]
        for t, y in zip((0.5, 1.0, 1.5), ys):
            rows.append({"station": st, "t": t, "elapsed": t, "obs": y - meas0, "ln_pah0": meas0, "heavy": float(st % 2),
                         "est_share0": 0.0, "oil_class": "heavy" if st % 2 else "moderate"})
    return pd.DataFrame(rows)


def test_lambda_estimator_recovers_known_reliability_lamdiff():
    for lam in (0.4, 0.8):
        d = synth(lam=lam)
        est = E.estimate_lambda(d, "lamdiff")["lambda"]
        assert abs(est - lam) < 0.15, (lam, est)      # moment estimator, approximate by construction


def test_lambda_ratio_estimator_ordering_and_clip():
    lo, hi = E.estimate_lambda(synth(lam=0.3), "ratio"), E.estimate_lambda(synth(lam=0.9), "ratio")
    assert 0.0 <= lo["lambda"] < hi["lambda"] <= 1.0
    # no measurement error -> the two slopes agree up to 1/elapsed effects; value stays within [0, 1]
    assert 0.0 <= E.estimate_lambda(synth(lam=0.999), "ratio")["lambda"] <= 1.0


def test_shrink_properties():
    x = np.array([5.0, 7.0, 9.0])
    assert np.allclose(E.shrink(x, 7.0, 1.0), x)
    assert np.allclose(E.shrink(x, 7.0, 0.0), 7.0)
    assert np.allclose(E.shrink(x, 7.0, 0.5), [6.0, 7.0, 8.0])


def test_later_intervals_and_fitters_run_on_synthetic():
    d = synth(n=200, lam=0.5)
    L = E.later_intervals(d.reset_index(drop=True))
    assert len(L) == 200 * 2
    for fit in (E.c1_eiv_fit, E.li_fit):
        g, _ = fit(d, 0.5)
        assert np.isfinite(g(d)).all()


def test_no_heldout_station_in_training_in_run(tmp_path):
    """run() asserts station-disjoint folds; check the frozen folds really are station-disjoint and the output exists."""
    import ml_pah_hybrid_benchmark as BM
    df, _ = BM.build_f5_set("core")
    for f in df.fold.unique():
        assert not set(df[df.fold != f].station) & set(df[df.fold == f].station)
    tab, notes = E.run(n_boot=20, out=tmp_path)
    assert (tmp_path / "leaderboard.csv").exists() and notes["lambda_route"] == "later_vs_anchored_slope_ratio"
    assert all(0 <= r["lambda"] <= 1 for r in notes["lambda_per_fold_ratio_registered"])
