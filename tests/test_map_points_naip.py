"""V6.1 map points: the second, 1 m NAIP edge-retreat trend at the US external locations (input-uncertainty check)."""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "data" / "external" / "map_points_v6_1_naip"
POINTS = ROOT / "data" / "external" / "map_points_v6_1" / "points_inputs.csv"
US = {"GB-1.0", "INTL-B120-RAMISLAND", "INTL-FLORIDA-WILDHARBOR"}


@pytest.fixture(scope="module")
def trend():
    return pd.read_csv(OUT / "naip_trend.csv", dtype={"point_id": str})


def test_checksums_match_the_committed_files():
    for line in (OUT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ")
        assert hashlib.sha256((OUT / name).read_bytes()).hexdigest() == digest, name


def test_every_us_point_is_listed_once_and_no_other_location(trend):
    pts = pd.read_csv(POINTS, dtype={"point_id": str})
    us = pts[pts.location_id.isin(US)]
    assert set(trend.location_id) == US
    assert trend.point_id.is_unique
    assert set(trend.point_id) == set(us.point_id)


def test_years_follow_the_fixed_rule_and_no_texas_imagery(trend):
    inv = pd.read_csv(OUT / "naip_tile_inventory.csv")
    assert set(inv.state) <= {"ms", "al", "ma"}                       # never Texas
    assert set(zip(inv.state, inv.year)) <= {("ms", 2014), ("ms", 2021), ("al", 2013), ("al", 2021),
                                              ("ma", 2014), ("ma", 2021)}
    ok = trend.dropna(subset=["pre_rate_naip"])
    pairs = set(zip(ok.state, ok.naip_year_A.astype(int), ok.naip_year_B.astype(int)))
    assert pairs <= {("ms", 2014, 2021), ("al", 2013, 2021), ("ma", 2014, 2021)}


def test_rate_formula_and_landsat_value_are_reproduced(trend):
    ok = trend.dropna(subset=["pre_rate_naip"])
    assert len(ok) >= 0.5 * len(trend)
    rate = (ok.land_fraction_A_naip - ok.land_fraction_B_naip) * 100 / (ok.naip_year_B - ok.naip_year_A)
    assert np.allclose(rate, ok.pre_rate_naip, atol=1e-5)
    assert ((ok.valid_A >= 0.9) & (ok.valid_B >= 0.9)).all()
    assert ok.land_fraction_A_naip.between(0, 1).all() and ok.land_fraction_B_naip.between(0, 1).all()
    pts = pd.read_csv(POINTS, dtype={"point_id": str}).set_index("point_id")
    both = trend.dropna(subset=["pre_rate_landsat"])
    assert np.allclose(both.pre_rate_landsat, pts.loc[both.point_id, "pre_rate"].values, atol=1e-5)
    d = trend.dropna(subset=["difference"])
    assert np.allclose(d.difference, d.pre_rate_naip - d.pre_rate_landsat, atol=1e-5)


def test_points_without_a_naip_pair_say_why(trend):
    missing = trend[trend.pre_rate_naip.isna()]
    assert missing.note.fillna("").str.len().gt(0).all()


def test_loader_returns_a_labelled_record_and_none_elsewhere(trend):
    from src.shoreline_remediation import atlas_naip as N
    tm = pd.read_csv(ROOT / "data" / "external" / "map_points_v6_1_tm_naip" / "naip_trend.csv")   # the map's inventory
    assert N.PATH.parent.name == "map_points_v6_1_tm_naip"
    pid = tm.dropna(subset=["pre_rate_naip"]).point_id.iloc[0]
    rec = N.naip_trend(pid)
    assert rec["point_id"] == pid and isinstance(rec["pre_rate_naip"], float)
    assert "public domain" in rec["source"] and "Landsat" in rec["note_text"]
    assert N.naip_trend("GV-1.0:0_0") is None and N.naip_trend("no-such-point") is None
    s = N.location_summary()
    assert set(s.location_id) == US and (s.with_both_trends <= s.points).all()


def test_naip_trend_is_not_read_by_any_forecast_or_model_code():
    src = ROOT / "src" / "shoreline_remediation"
    readers = {p.name for p in src.rglob("*.py")
               if any(k in p.read_text(encoding="utf-8") for k in ("map_points_v6_1_naip", "map_points_v6_1_tm_naip"))}
    assert readers <= {"atlas_naip.py"}
    assert "atlas_naip" not in (src / "point_forecasts.py").read_text(encoding="utf-8")
