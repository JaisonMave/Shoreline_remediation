"""Tests for scripts/v8_3_site_features.py. Fixtures marked SYNTHETIC are invented arrays, not observations."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "scripts", ROOT / "validation", ROOT / "src"):
    sys.path.insert(0, str(p))
import v8_3_site_features as SF  # noqa: E402


def test_project_utm_roundtrip_scale():
    # SYNTHETIC points: 0.001 deg of latitude is about 111 m
    x, y = SF.project_utm([29.0, 29.001], [-90.0, -90.0])
    assert abs((y[1] - y[0]) - 110.7) < 2.0 and abs(x[1] - x[0]) < 5.0   # grid convergence shifts easting by a few metres


def test_nearest_valid_skips_missing_and_does_not_interpolate():
    # SYNTHETIC reference sites on a line: nearest has NaN, so the next valid one must be used
    ref = pd.DataFrame({"lat": [29.0, 29.1, 29.5], "lon": [-90.0, -90.0, -90.0], "v": [np.nan, 5.0, 9.0]})
    v, km = SF.nearest_valid([29.02], [-90.0], ref, "v")
    assert v[0] == 5.0 and 8 < km[0] < 10.5


def test_nearest_valid_all_missing_gives_nan():
    ref = pd.DataFrame({"lat": [29.0], "lon": [-90.0], "v": [np.nan]})
    v, km = SF.nearest_valid([29.0], [-90.0], ref, "v")
    assert np.isnan(v[0]) and np.isnan(km[0])


def test_dist_to_water_on_synthetic_raster():
    land = np.ones((20, 20), "float32")        # SYNTHETIC all land
    land[:, 15:] = 0.0                          # water columns 15..19
    land[0, 0] = np.nan                         # missing pixel is not water
    d = SF.dist_to_water_m(land, np.array([10, 17, 0]), np.array([5, 5, 0]), res=16.0)
    assert d[0] == pytest.approx(5 * 16.0) and d[1] == 0.0 and d[2] > 0


def test_dist_to_water_no_water_returns_nan():
    land = np.ones((5, 5), "float32")
    assert np.isnan(SF.dist_to_water_m(land, np.array([2]), np.array([2]), 16.0)).all()


def test_veg_locations_only_from_documented_sources():
    loc, status = SF.veg_site_locations()
    st = status.set_index("study")
    assert len(st) == 9
    blocked = st[st.status == "BLOCKED"].index
    assert {"Hester", "Silliman", "Willis", "McClenahan", "Rabalais", "Hughes", "Cebrian"} <= set(blocked)
    assert set(loc.study) <= {"Zengel (A)", "Zengel (B)"}          # no invented coordinates for any other study
    assert not set(loc.study) & set(blocked)
    assert loc.coord_status.isin(["documented_label_match", "label_match_unverified"]).all()
    assert loc.lat.between(29.3, 29.6).all() and loc.lon.between(-90.1, -89.7).all()   # Bay Jimmy, Barataria Bay
    assert loc[loc.study == "Zengel (A)"].coord_status.eq("label_match_unverified").all()


def test_station_positions_are_the_61_cbench_stations():
    s = SF.station_positions()
    assert len(s) == 61 and s.station.is_unique and s[["lat", "lon"]].notna().all().all()
