"""Tests for scripts/v8_3_history_features.py (X-LT5 HIST). Synthetic, labelled fixtures only; no network, no outcome data."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v8_3_history_features as H  # noqa: E402


def test_slope_sign_and_units_synthetic_loss():
    # SYNTHETIC: land fraction falls from 0.9 (1985) to 0.5 (2009) linearly = -0.4/24 per year
    yrs = np.array([1985, 1990, 1995, 2000, 2005, 2009])
    f = 0.9 - (yrs - 1985) * 0.4 / 24
    rate = -100 * H.ols_slope(yrs, f[None, :])[0]
    assert rate > 0                                   # loss is positive
    assert rate == pytest.approx(100 * 0.4 / 24)      # percentage points of land per year


def test_slope_gain_negative_and_nan_handling():
    yrs = np.array([1985, 1988, 1990, 1995, 1998, 1999, 2002, 2004])
    gain = 0.2 + 0.01 * (yrs - 1985)
    assert -100 * H.ols_slope(yrs, gain[None]) [0] < 0
    sparse = gain.copy(); sparse[:4] = np.nan         # only 4 valid years < MIN_YEARS
    assert np.isnan(H.ols_slope(yrs, sparse[None])[0])
    part = gain.copy(); part[2] = np.nan              # one missing year still recovers the exact slope
    assert H.ols_slope(yrs, part[None])[0] == pytest.approx(0.01)


def test_pre2010_filter_rejects_2011_scene():
    assert H.check_pre2010(2009, ["20091103", "20091114"])[0]
    ok, why = H.check_pre2010(2011, ["20110101"])
    assert not ok and "2011" in why
    # a nominally pre-2010 period containing one scene dated after the cutoff must also be rejected
    assert not H.check_pre2010(2009, ["20091103", "20100105"])[0]
    assert H.select_pre2010({2008: ["20080929"], 2009: ["20091103"], 2010: ["20100301"], 2011: ["20110207"]}) == [2008, 2009]


def test_scene_dates_parser():
    xml = "<a><caldate>20091103</caldate><x/><caldate>19850119</caldate><caldate>20091103</caldate></a>"
    assert H.scene_dates(xml) == ["19850119", "20091103"]


def test_download_refuses_all_items_post_2009():
    assert max(H.ITEMS) <= 2009


def test_distance_to_loss_toy_grid():
    m = np.zeros((11, 11), dtype=bool); m[5, 5] = True      # SYNTHETIC single loss pixel
    d = H.distance_to_mask_m(m, pixel=30.0, cap=1e6)
    assert d[5, 5] == 0
    assert d[5, 8] == pytest.approx(90.0)
    assert d[2, 9] == pytest.approx(30.0 * np.hypot(3, 4))   # 150 m
    assert H.distance_to_mask_m(np.zeros((4, 4), bool), cap=500.0).max() == 500.0   # empty mask -> censored at cap
    assert H.distance_to_mask_m(m, pixel=30.0, cap=60.0).max() == 60.0


def test_loss_year_confirmation_rules():
    yrs = [1985, 1990, 2000, 2008, 2009]
    s = np.full((5, 1, 5), H.WATER, dtype="uint8")
    s[:, 0, 0] = [1, 1, 1, 2, 2]      # confirmed loss, first water survey 2008
    s[:, 0, 1] = [1, 1, 1, 1, 2]      # water only in last survey -> not confirmed
    s[:, 0, 2] = [2, 2, 2, 2, 2]      # always water -> no loss
    s[:, 0, 3] = [1, 1, 1, 1, 1]      # always land -> no loss
    s[:, 0, 4] = [1, 2, 1, 2, 2]      # flicker then confirmed: loss year 2008
    ly = H.loss_year_stack(s, yrs)[0]
    assert list(ly) == [2008, 0, 0, 0, 2008]


def test_disc_kernel_and_neighbourhood_mean():
    k = H.disc_kernel(250.0)                           # radius 2 cells on the 100 m grid (2.5 -> floor 2)
    assert k.shape == (5, 5) and k[2, 2] == 1 and k[0, 0] == 0
    num = np.zeros((9, 9), dtype="float32"); den = np.ones_like(num); num[4, 4] = 1
    nm = H.neighbourhood_mean(num, den, k, 0.5)
    assert nm[4, 4] == pytest.approx(1 / k.sum())
    assert np.isnan(H.neighbourhood_mean(num, np.zeros_like(den), k, 0.5)[4, 4])


def test_supersample_and_block_reduce_land_fraction():
    # SYNTHETIC 30 m raster: only pixel column 0 (x < 30 m) is land
    left, top = 0.0, 300.0
    cols = H.supersample_index(0.0, 1, 100.0, left, 30.0, None)
    rows = H.supersample_index(100.0, 1, 100.0, top, 30.0, None, flip=True)
    ras = np.zeros((10, 10), dtype=bool); ras[:, :1] = True    # land only for x < 30 m
    lf = H.block_reduce(ras[np.ix_(rows, cols)], 1, 1)[0, 0]
    assert lf == pytest.approx(0.2)                            # samples at 10,30,50,70,90 m -> pixel cols 0,1,1,2,3 -> 1 of 5 on land
    assert 0.0 <= lf <= 1.0
