"""Tests for protocol GB-1.0 (validation/grand_bay_gps_benchmark.py, scripts/fetch_grand_bay_gps.py).

All geometry, positions and dates below are SYNTHETIC test fixtures, not Grand Bay observations. Tests that need the real
raw archives are skipped when data/raw/grand_bay_gps/ is absent (it is gitignored).
"""
from __future__ import annotations

import math
import struct
from collections import Counter

import numpy as np
import pandas as pd
import pytest

from validation import grand_bay_gps_benchmark as G
from validation.external_retreat_benchmark import FROZEN_BJ_RATE, marsh_distance, years_between

# SYNTHETIC: a square "marsh" polygon occupying y > 0 near the origin; water is y < 0.
SYN_MARSH = [{"attributes": {"ATTRIBUTE": "E2EM1P"},
              "rings": [[[-1000.0, 0.0], [1000.0, 0.0], [1000.0, 1000.0], [-1000.0, 1000.0], [-1000.0, 0.0]]]}]
SYN_EDGE = [np.array([[0.0, 0.0], [100.0, 0.0]])]          # SYNTHETIC straight edge along y = 0


# ------------------------------------------------------------------ freeze and constants

def test_protocol_hash_matches_the_freeze_record():
    assert G.protocol_sha256() == G.recorded_freeze_sha256()


def test_frozen_settings_match_the_protocol_text():
    text = G.PROTOCOL_DOC.read_text(encoding="utf-8")
    for needle in ("every 10 m of arc length", "50 m on each side", "probe points 30 m", "within 20 m of an NWI",
                   "1.0 ≤ t − c ≤ 4.0 years", "at least\n  3 such transects", "within 1.0 m of each other",
                   "≤ 100 m and the runner-up site's median is ≥ 200 m", "2.193348 m/yr"):
        assert needle in text, needle
    assert (G.SPACING_M, G.HALF_LENGTH_M, G.PROBE_M, G.HABITAT_TOL_M) == (10.0, 50.0, 30.0, 20.0)
    assert (G.LEAD_MIN, G.LEAD_MAX, G.MIN_UNITS, G.CROSS_TOL_M) == (1.0, 4.0, 3, 1.0)
    assert (G.ASSIGN_MAX_MEDIAN_M, G.ASSIGN_MIN_RUNNER_UP_M) == (100.0, 200.0)


# ------------------------------------------------------------------ geometry

def test_anchors_are_spaced_10_m_with_5_m_end_margins():
    a = G.anchors(SYN_EDGE[0])
    xs = [p[0] for p, _n in a]
    assert xs == pytest.approx([5, 15, 25, 35, 45, 55, 65, 75, 85, 95])
    for _p, n in a:
        assert abs(abs(n[1]) - 1.0) < 1e-12           # normal to a horizontal edge


def test_landward_sign_points_into_the_marsh_and_retreat_is_positive():
    marsh = G.Marsh(SYN_MARSH)
    anchor, normal = G.anchors(SYN_EDGE[0])[0]
    n, why = G.orient(anchor, -normal if normal[1] > 0 else normal, marsh)   # start from the seaward normal on purpose
    assert why == "" and n[1] > 0                                           # flipped to landward (+y)
    retreated = [np.array([[0.0, 3.0], [100.0, 3.0]])]                       # SYNTHETIC edge 3 m into the marsh
    advanced = [np.array([[0.0, -2.0], [100.0, -2.0]])]                      # SYNTHETIC edge 2 m seaward
    assert G.resolve_crossing(G.crossings(anchor, n, retreated))[0] == pytest.approx(3.0)
    assert G.resolve_crossing(G.crossings(anchor, n, advanced))[0] == pytest.approx(-2.0)


def test_orientation_is_ambiguous_when_both_probes_are_marsh():
    marsh = G.Marsh([{"rings": [[[-1000, -1000], [1000, -1000], [1000, 1000], [-1000, 1000], [-1000, -1000]]]}])
    anchor, normal = G.anchors(SYN_EDGE[0])[0]
    assert G.orient(anchor, normal, marsh) == (None, "ORIENTATION_AMBIGUOUS")


def test_marsh_class_agrees_with_the_iv2_marsh_distance():
    m = G.Marsh(SYN_MARSH)
    for x, y in ((0, 5), (0, -7), (1005, 500), (-1003, -4)):
        assert m.distance(x, y) == pytest.approx(marsh_distance(x, y, SYN_MARSH))


def test_crossings_rules_missing_single_tolerant_and_ambiguous():
    anchor, normal = np.array([50.0, 0.0]), np.array([0.0, 1.0])
    assert G.resolve_crossing(G.crossings(anchor, normal, [np.array([[0, 80.0], [100, 80.0]])])) == (None, "MISSING_CROSSING")
    two_close = [np.array([[0, 4.0], [100, 4.0]]), np.array([[0, 4.6], [100, 4.6]])]
    assert G.resolve_crossing(G.crossings(anchor, normal, two_close))[0] == pytest.approx(4.3)
    two_far = [np.array([[0, 4.0], [100, 4.0]]), np.array([[0, 12.0], [100, 12.0]])]
    assert G.resolve_crossing(G.crossings(anchor, normal, two_far)) == (None, "AMBIGUOUS_CROSSING")


def test_read_polylines_parses_a_synthetic_shapefile():
    pts = [(0.0, 0.0), (10.0, 0.0), (10.0, 5.0)]
    content = struct.pack("<i4d2i", 3, 0, 0, 10, 5, 2, 3) + struct.pack("<2i", 0, 2) + \
        b"".join(struct.pack("<2d", *p) for p in pts)
    rec = struct.pack(">2i", 1, len(content) // 2) + content
    shp = b"\0" * 100 + rec
    parts = G.read_polylines(shp)[0]
    assert len(parts) == 2 and parts[0].tolist() == [[0, 0], [10, 0]] and parts[1].tolist() == [[10, 5]]


def test_read_points_parses_a_synthetic_point_shapefile():
    recs = b"".join(struct.pack(">2i", k + 1, 10) + struct.pack("<i2d", 1, x, y)
                    for k, (x, y) in enumerate([(361000.5, 3358000.25), (362000.0, 3359000.0)]))
    xy = G.read_points(b"\0" * 100 + recs)
    assert xy.tolist() == [[361000.5, 3358000.25], [362000.0, 3359000.0]]


# ------------------------------------------------------------------ site assignment and duplicates

def _points():
    # SYNTHETIC labelled points: site P around x=0, site Q 1 km away
    return pd.DataFrame({"site": ["P"] * 3 + ["Q"] * 3, "date": ["2015-01-01"] * 6,
                         "x": [0, 50, 100, 1000, 1050, 1100], "y": [0.0] * 6})


def test_line_is_assigned_to_the_nearest_site_only_when_unambiguous():
    pts = {s: g[["x", "y"]].to_numpy() for s, g in _points().groupby("site")}
    assert G.assign_line(np.array([[0, 1.0], [100, 1.0]]), pts)[0] == "P"
    assert G.assign_line(np.array([[550, 0.0], [560, 0.0]]), pts)[2] == "SITE_UNRESOLVED"


def test_duplicate_records_and_other_sources_are_not_merged_into_surveys():
    line = [np.array([[0.0, 0.0], [100.0, 0.0]])]
    lines = [{"record_index": i, "date": d, "Source": s}
             for i, (d, s) in enumerate([("2015-01-01", "GBNERR"), ("2015-01-01", "GBNERR"), ("2015-01-01", "USGS")])]
    table, surveys, chk = G.build_surveys(lines, [line, line, line], _points())
    assert list(table.status) == ["USED", "DUPLICATE_RECORD", "SOURCE_DIFFERENT"]
    assert len(surveys[("P", "2015-01-01")]) == 1
    assert chk["share_within_tol"] == pytest.approx(1.0)       # both vertices coincide with labelled points


# ------------------------------------------------------------------ pairs, leakage, empty sets, scoring

def _frame(values: dict, origin: str) -> pd.DataFrame:
    return G.site_frame(values, origin)


def test_lead_window_is_inclusive_and_short_or_long_pairs_are_dropped():
    # SYNTHETIC dates. 2014-01-01 -> 2018-01-01 is 1,461 days = exactly 4.0 yr (kept); one more day is 4.0027 (dropped).
    o, d1, d2, d3 = "2014-01-01", "2015-01-02", "2018-01-01", "2018-01-02"
    assert years_between(o, d2) == 4.0 and years_between(o, d3) > 4.0 and years_between(o, d1) > 1.0
    vals = {f"u{k}": {d: 0.0 for d in (o, d1, d2, d3)} for k in range(3)}
    rows, lost = G.site_pairs("S", _frame(vals, o), [o, d1, d2, d3], o, FROZEN_BJ_RATE, fit_local=lambda s, c: 0.0)
    assert sorted((r["cutoff"], r["target"]) for r in rows) == [(o, d1), (o, d2), (d1, d2), (d1, d3)]
    assert lost == Counter({"LEAD_OUTSIDE_1_4": 2})                  # (o, d3) too long, (d2, d3) too short


def test_empty_eligible_set_produces_no_rows_and_a_zero_report():
    o = "2014-01-01"
    dates = [o, "2014-03-01", "2014-09-01"]
    vals = {f"u{k}": {d: 0.0 for d in dates} for k in range(3)}
    rows, lost = G.site_pairs("S", _frame(vals, o), dates, o, FROZEN_BJ_RATE)
    assert rows == [] and lost == Counter({"LEAD_OUTSIDE_1_4": 3})
    rec = {"protocol": "x", "protocol_sha256": "x", "bay_jimmy_rate_m_per_yr": FROZEN_BJ_RATE, "claim_class": "x",
           "operational_tolerance": "x", "assignment_check": {}, "pairs": [],
           "counts": {"line_records": 0, "line_status": {}, "surveys_used": 0, "transects_used": 0, "transects_cast": 0,
                      "sites_scored": 0, "sites_labelled": 0, "pairs_identical": 0, "pairs_two_survey": 0}}
    assert "ZERO eligible pairs" in G.summary_text(rec)


def test_too_few_units_drops_the_pair():
    o, c = "2014-01-01", "2015-06-01"
    vals = {"u1": {o: 0.0, c: 1.0}, "u2": {o: 0.0, c: 2.0}, "u3": {o: 0.0}}
    rows, lost = G.site_pairs("S", _frame(vals, o), [o, c], o, FROZEN_BJ_RATE)
    assert rows == [] and lost["TOO_FEW_UNITS"] == 1


def test_local_fit_never_sees_data_after_the_cutoff():
    o, c, mid, t = "2014-01-01", "2015-06-01", "2016-01-01", "2017-01-01"
    vals = {f"u{k}": {o: 0.0, c: 1.0 + k, mid: 50.0, t: 99.0} for k in range(3)}   # SYNTHETIC: huge later values
    seen = []

    def spy(sub, cutoff):
        seen.append((cutoff, sub.d.max()))
        return 1.0
    G.site_pairs("S", _frame(vals, o), [o, c, mid, t], o, FROZEN_BJ_RATE, fit_local=spy)
    assert seen and all(mx <= cut for cut, mx in seen)


def test_cutoff_at_origin_goes_to_the_two_survey_set_and_unfit_c_is_labelled():
    o, t1, t2 = "2014-01-01", "2015-06-01", "2016-06-01"
    vals = {f"u{k}": {o: 0.0, t1: 1.0, t2: 2.0} for k in range(3)}
    rows, _ = G.site_pairs("S", _frame(vals, o), [o, t1, t2], o, FROZEN_BJ_RATE, fit_local=lambda s, c: None)
    assert {(r["cutoff"], r["set"], r["set_reason"]) for r in rows} == {(o, "two_survey", "C_ORIGIN_CUTOFF"),
                                                                        (t1, "two_survey", "C_UNFIT")}
    assert all("C" not in r["predictions"] for r in rows)


def test_hand_calculated_scoring_example():
    """SYNTHETIC. Origin 2013-01-01; cutoff c = 2014-01-01; target t = 2016-01-01 (730 days, lead 730/365.25 yr).
    Unit displacements since origin (m): at c 1.0, 2.0, 0.5; at t 3.0, 3.0, 2.5.
    Observed group-mean increment = mean(2.0, 1.0, 2.0) = 5/3 m.
    A = 0  -> error -5/3.
    B = 2.193348... x lead.
    C = 0.8 m/yr (stub) x lead."""
    o, c, t = "2013-01-01", "2014-01-01", "2016-01-01"
    vals = {"u1": {o: 0.0, c: 1.0, t: 3.0}, "u2": {o: 0.0, c: 2.0, t: 3.0}, "u3": {o: 0.0, c: 0.5, t: 2.5}}
    rows, _ = G.site_pairs("S", _frame(vals, o), [o, c, t], o, FROZEN_BJ_RATE, fit_local=lambda s, cut: 0.8)
    r = next(x for x in rows if (x["cutoff"], x["target"]) == (c, t))
    lead = 730 / 365.25
    obs = 5 / 3
    assert r["set"] == "identical" and r["n_units"] == 3
    assert r["lead_years"] == pytest.approx(lead)
    assert r["observed_m"] == pytest.approx(obs)
    assert r["errors"]["A"] == pytest.approx(-obs)
    assert r["errors"]["B"] == pytest.approx(FROZEN_BJ_RATE * lead - obs)
    assert r["errors"]["C"] == pytest.approx(0.8 * lead - obs)
    # lead 1.998631 yr; B forecast 2.193348 x 1.998631 = 4.38369 m; |eB| = 2.71703 vs |eA| = 1.66667
    # -> B worse by 1.05036 m; reversal shift |5/3 - 4.38369/2| = 0.52518 m
    assert r["predictions"]["B"] == pytest.approx(4.38369, abs=1e-4)
    vp = r["versus_persistence"]["B"]
    assert vp["abs_error_change_m"] == pytest.approx(1.05036, abs=1e-4)
    assert vp["reversal_shift_m"] == pytest.approx(0.52518, abs=1e-4)
    assert vp["change_uncertainty_indep_m"] == pytest.approx(math.hypot(5, 5))
    # per-unit MAE of persistence = mean(|0-2|, |0-1|, |0-2|) = 5/3
    assert r["unit_mae_m"]["A"] == pytest.approx(5 / 3)


def test_uniform_reversal_shift_hand_example():
    # SYNTHETIC: one pair, observed 2, A forecasts 0, R forecasts 6 -> tie when obs+delta = 3, so delta = +1.00
    assert G.reversal_uniform_shift(np.array([2.0]), np.array([6.0]), np.array([0.0])) == pytest.approx(1.0, abs=0.011)
    assert G.reversal_uniform_shift(np.array([2.0]), np.array([2.0]), np.array([2.0])) == 0.0


def test_site_balanced_gives_each_site_equal_weight():
    per = {"S1": {"scores": {"A": {"mae": 1.0, "bias": -1.0}}}, "S2": {"scores": {"A": {"mae": 3.0, "bias": 1.0}}},
           "S3": {}}
    g = G.site_balanced(per, ("A",), ["S1", "S2", "S3"])
    assert g["n_sites"] == 2 and g["A"]["mae"] == 2.0 and g["A"]["bias"] == 0.0


# ------------------------------------------------------------------ real archive (skipped without the raw files)

needs_raw = pytest.mark.skipif(not (G.RAW / "Shorelines_GPS_2013_2020.zip").exists(),
                               reason="raw Grand Bay archive not present (gitignored)")


@needs_raw
def test_raw_archives_verify_and_metadata_extract_is_reproducible():
    from scripts import fetch_grand_bay_gps as F
    recs = F.line_records(F.fetch("Shorelines_GPS_2013_2020.zip"))
    assert len(recs) == 289
    assert Counter(r["Source"] for r in recs) == Counter({"GBNERR": 276, "USGS": 13})
    assert len({r["date"] for r in recs}) == 35
    pts = F.point_site_dates(F.fetch("GPS_pts_with_near_dist_2013_2020.zip"))
    assert len({p["site"] for p in pts}) == 11
