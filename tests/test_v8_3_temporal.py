"""Unit tests for validation.v8_3_temporal. All data here are SYNTHETIC (generated in-test); they say nothing about the marsh."""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
from validation import v8_3_temporal as T  # noqa: E402


def test_rate_synthetic_known_values():
    # SYNTHETIC: losing 0.10 land fraction over exactly 5 calendar-year-equivalents of days = 2 m/yr
    r = T.rate_m_per_yr([0.6, 0.5], [0.5, 0.5], [5 * 365.25, 2 * 365.25])
    assert np.allclose(r, [2.0, 0.0])
    assert T.rate_m_per_yr(0.4, 0.5, 365.25) < 0  # gain gives negative retreat


def test_rate_two_intervals_consistent_synthetic():
    # SYNTHETIC: day-weighted mean of consecutive-interval rates equals the full-interval rate
    f0, f1, f2, d1, d2 = 0.8, 0.6, 0.5, 1700.0, 860.0
    full = T.rate_m_per_yr(f0, f2, d1 + d2)
    parts = (T.rate_m_per_yr(f0, f1, d1) * d1 + T.rate_m_per_yr(f1, f2, d2) * d2) / (d1 + d2)
    assert np.isclose(full, parts)


def test_block_folds_no_block_in_train_and_test_synthetic():
    rng = np.random.default_rng(1)
    blocks = rng.integers(0, 40, 500).astype(str)  # SYNTHETIC block labels
    folds = T.block_folds(blocks, 5)
    assert len(folds) == 5
    seen = []
    for tr, te in folds:
        assert not set(blocks[tr]) & set(blocks[te])
        assert len(set(tr) & set(te)) == 0
        seen += list(te)
    assert sorted(seen) == list(range(500))


def test_oof_ols_recovers_linear_signal_synthetic():
    rng = np.random.default_rng(2)
    x = rng.normal(size=(600, 1)); blocks = rng.integers(0, 30, 600).astype(str)
    y = 1.0 + 2.0 * x[:, 0] + rng.normal(scale=0.1, size=600)  # SYNTHETIC
    p = T.oof_ols(x, y, blocks)
    assert np.isfinite(p).all() and T._r2(y, p) > 0.95
