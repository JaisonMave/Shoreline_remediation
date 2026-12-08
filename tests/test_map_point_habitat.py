"""V6.1 map points: independent habitat / edge check (scripts/check_map_point_habitat.py, atlas_habitat)."""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.shoreline_remediation import atlas_habitat as AH  # noqa: E402

DIR = ROOT / "data" / "external" / "map_points_v6_1_habitat"
POINTS = ROOT / "data" / "external" / "map_points_v6_1" / "points_inputs.csv"
US = {"GB-1.0", "INTL-B120-RAMISLAND", "INTL-FLORIDA-WILDHARBOR"}


def test_files_present_and_checksums_match():
    for name in ("habitat_crosscheck.csv", "location_summary.csv", "SOURCE.md", "SHA256SUMS.txt"):
        assert (DIR / name).exists(), name
    lines = (DIR / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    for line in lines:
        digest, name = line.split()
        assert hashlib.sha256((DIR / name).read_bytes()).hexdigest() == digest, name


def test_one_row_per_external_point_and_values_valid():
    pts = pd.read_csv(POINTS)
    d = pd.read_csv(DIR / "habitat_crosscheck.csv", keep_default_na=False)
    assert len(d) == len(pts) == 288 and d.point_id.is_unique
    assert set(d.point_id) == set(pts.point_id)
    assert set(d.agreement) <= {"agree", "disagree", "no_independent_source"}
    # C-CAP only covers the US locations; elsewhere there is no independent habitat source
    assert set(d[d.agreement != "no_independent_source"].location_id) == US
    assert (d[~d.location_id.isin(US)].agreement == "no_independent_source").all()
    assert set(d.gsw_edge.astype(str)) <= {"True", "False", ""}
    occ = pd.to_numeric(d.gsw_occurrence, errors="coerce").dropna()
    assert occ.between(0, 100).all()
    # WorldCover column mirrors the point file exactly
    m = pts.set_index("point_id").marsh_edge
    assert (d.set_index("point_id").worldcover_marsh.astype(str) == m.reindex(d.point_id).astype(str).values).all()
    # agreement is consistent with the two habitat columns
    us = d[d.location_id.isin(US)]
    same = us.worldcover_marsh.astype(str) == us.ccap_marsh.astype(str)
    assert ((us.agreement == "agree") == same).all()


def test_loader_and_summary():
    us_pt = pd.read_csv(DIR / "habitat_crosscheck.csv").query("location_id == 'GB-1.0'").point_id.iloc[0]
    r = AH.habitat_check(us_pt)
    assert r and r["agreement"] in ("agree", "disagree") and r["summary"]
    assert isinstance(r["worldcover_marsh"], bool)
    gv = AH.habitat_check(pd.read_csv(POINTS).query("location_id == 'GV-1.0'").point_id.iloc[0])
    assert gv["agreement"] == "no_independent_source" and "unchecked" in gv["summary"]
    assert AH.habitat_check("louisiana:barataria:no-such-cell") is None
    s = AH.location_agreement()
    assert len(s) == 6 and s.n_points.astype(int).sum() == 288
    gb = s.set_index("location_id").loc["GB-1.0"]
    assert int(gb.n_worldcover_marsh_confirmed_by_ccap) <= int(gb.n_worldcover_marsh)
