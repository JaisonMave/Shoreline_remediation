"""Tests for scripts/v8_3_process_features.py helpers. All fixtures are SYNTHETIC and labelled; no real data are used."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import v8_3_process_features as P  # noqa: E402


def test_idw_weights_sum_to_one_and_order():
    # SYNTHETIC distances (km) for three stations
    d = np.array([[2.0, 5.0, 10.0], [0.0, 3.0, 3.0]])
    w = P.idw_weights(d)
    assert np.allclose(w.sum(axis=1), 1.0)
    assert (w[:, 0] >= w[:, 1]).all() and (w[:, 1] >= w[:, 2]).all()
    assert np.isfinite(w).all()  # zero distance is floored, no division by zero


def test_idw_equal_distances_equal_weights():
    assert np.allclose(P.idw_weights(np.array([4.0, 4.0, 4.0])), 1 / 3)


def test_inundation_sign_convention():
    # SYNTHETIC: MHW at +0.30 m NAVD88; ground at -0.20 m is below MHW -> positive depth; ground at +0.50 m -> negative
    assert np.isclose(P.inundation_depth(0.30, -0.20), 0.50)
    assert P.inundation_depth(0.30, 0.50) < 0
    assert P.inundation_depth(0.30, 0.30) == 0


def test_haversine_known_points():
    # one degree of latitude on the same meridian = 111.195 km for R = 6371.0088 km
    assert np.isclose(P.haversine_km(29.0, -90.0, 30.0, -90.0), 111.195, atol=0.01)
    # one degree of longitude at 60 N is about half of one at the equator
    assert np.isclose(P.haversine_km(60.0, 10.0, 60.0, 11.0), 55.597, atol=0.01)
    assert P.haversine_km(29.3, -89.9, 29.3, -89.9) == 0
    # New Orleans (29.9511, -90.0715) to Houston (29.7604, -95.3698): about 513 km
    assert 505 < P.haversine_km(29.9511, -90.0715, 29.7604, -95.3698) < 520
    # symmetry and broadcasting
    a = P.haversine_km(np.array([[29.0], [30.0]]), np.array([[-90.0], [-90.0]]), np.array([[29.5, 31.0]]), np.array([[-91.0, -90.0]]))
    assert a.shape == (2, 2)


def test_storm_power_index_window_and_floor():
    v = np.array([[100.0, 100.0, 100.0]])        # SYNTHETIC vmax (kt)
    d = np.array([[5.0, 100.0, 250.0]])          # km: floored to 10, inside, outside 200 km
    assert np.isclose(P.storm_power_index(v, d)[0], 100.0 ** 2 / 10 + 100.0 ** 2 / 100)
