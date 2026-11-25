"""Tests for protocol GV-1.0 (validation/guadalete_gv_benchmark.py). Every polygon, position and date below is a
SYNTHETIC fixture, not a Guadalete observation."""
from __future__ import annotations

import math
import struct

import numpy as np
import pandas as pd
import pytest

from validation import guadalete_gv_benchmark as G
from validation.external_retreat_benchmark import FROZEN_BJ_RATE


def rect(x0, y0, x1, y1):
    return [np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]], float)]


def layer(edge_y=0.0, extra=()):
    """SYNTHETIC: medium marsh above edge_y (landward = +y), bare mudflat below it."""
    return G.Layer([("Marisma.media", rect(-200, edge_y, 300, 200)), ("Suelo.desnudo", rect(-200, -120, 300, edge_y)),
                    *extra])


ANCHOR, LANDWARD = np.array([50.0, 0.0]), np.array([0.0, 1.0])


def pos(lay):
    return G.edge_position(lay.classify(G.transect_points(ANCHOR, LANDWARD)))


# ------------------------------------------------------------------ freeze and constants

def test_protocol_hash_matches_the_freeze_record():
    assert G.protocol_sha256(G.PROTOCOL_DOC) == G.recorded_freeze_sha256(G.FREEZE)


def test_frozen_settings_match_the_protocol_text():
    text = G.PROTOCOL_DOC.read_text(encoding="utf-8")
    for needle in ("every 0.25 m", "shorter than 1.0 m", "every 10 m of arc length", "50 m landward and 50 m seaward",
                   "at least **5** transects", "within 2 m of the edge", "2008→2010, 2010→2013, 2013→2016, 2016→2019, 2019→2022",
                   "2.193348 m/yr", "1 July"):
        assert needle in text, needle
    assert G.PAIRS == ((2008, 2010), (2010, 2013), (2013, 2016), (2016, 2019), (2019, 2022))
    assert (G.STEP_M, G.HALF_M, G.SEAM_M, G.MIN_UNITS) == (0.25, 50.0, 1.0, 5)


# ------------------------------------------------------------------ feature measurement

def test_landward_sign_retreat_positive_advance_negative():
    assert pos(layer(0.0))[0] == pytest.approx(0.0, abs=0.13)
    assert pos(layer(3.0))[0] == pytest.approx(3.0, abs=0.13)          # edge moved 3 m into the marsh: retreat +3
    assert pos(layer(-2.0))[0] == pytest.approx(-2.0, abs=0.13)        # seaward advance kept as negative


def test_internal_low_medium_reclassification_does_not_move_the_edge():
    split = G.Layer([("Marisma.baja", rect(-200, 0, 300, 40)), ("Marisma.media", rect(-200, 40, 300, 200)),
                     ("Suelo.desnudo", rect(-200, -120, 300, 0))])
    assert pos(split) == pos(layer(0.0))
    # the low/medium boundary is an internal boundary, never a transect anchor
    tr = G.build_transects(split, "syn")
    internal = [t for t in tr if abs(t["anchor_y"] - 40) < 1e-6 and -150 < t["anchor_x"] < 250]
    assert internal and {t["status"] for t in internal} == {"INTERNAL_BOUNDARY"}


def test_interior_creek_is_ambiguous_but_a_map_seam_is_smoothed():
    creek = G.Layer([("Marisma.media", rect(-200, 0, 300, 10)), ("Cauce.natural", rect(-200, 10, 300, 14)),
                     ("Marisma.media", rect(-200, 14, 300, 200)), ("Suelo.desnudo", rect(-200, -120, 300, 0))])
    assert pos(creek) == (None, "AMBIGUOUS_CROSSING")
    seam = G.Layer([("Marisma.media", rect(-200, 0, 300, 10)), ("Marisma.media", rect(-200, 10.5, 300, 200)),
                    ("Suelo.desnudo", rect(-200, -120, 300, 0))])
    assert pos(seam)[0] == pytest.approx(0.0, abs=0.13)


def test_unmapped_seaward_side_is_clip_or_unmapped_and_conflict_is_flagged():
    clip = G.Layer([("Marisma.media", rect(-200, 0, 300, 200))])
    assert pos(clip) == (None, "CLIP_OR_UNMAPPED")
    overlap = G.Layer([("Marisma.media", rect(-200, 0, 300, 200)), ("Suelo.desnudo", rect(-200, -120, 300, 1.0))])
    assert pos(overlap)[1] in ("TOPOLOGY_CONFLICT", "CLIP_OR_UNMAPPED")
    assert pos(G.Layer([("Suelo.desnudo", rect(-200, -120, 300, 200))])) == (None, "NO_MARSH")
    assert pos(layer(-60.0)) == (None, "EDGE_BEYOND_SEAWARD_END")


def test_smoothing_order_and_threshold():
    m = np.array([1, 1, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1], bool)          # 0.75 m gap filled; 1.0 m gap kept
    assert G.smooth(m).tolist() == [1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 1]


def test_transects_use_the_cutoff_layer_only_and_orient_landward():
    cut = G.Layer([("Marisma.media", rect(0, 0, 100, 100)), ("Suelo.desnudo", rect(-100, -100, 200, 0))])
    tr = G.build_transects(cut, "syn")
    used = [t for t in tr if t["status"] == "USED"]
    assert used and all(abs(t["anchor_y"]) < 1e-6 and t["landward_dy"] > 0.99 for t in used)
    assert {t["status"] for t in tr if t["anchor_y"] > 1} <= {"CLIP_OR_UNMAPPED"}
    import inspect
    assert list(inspect.signature(G.build_transects).parameters) == ["cutoff_layer", "pair"]


def test_segment_filter_is_equivalent_to_full_ring_parity():
    rng = np.random.default_rng(7)                                   # SYNTHETIC star polygon with a hole
    ang = np.linspace(0, 2 * np.pi, 401)
    rad = 40 + 15 * np.sin(7 * ang)
    outer = np.column_stack([rad * np.cos(ang), rad * np.sin(ang)])
    hole = np.column_stack([8 * np.cos(ang[::-1]), 8 * np.sin(ang[::-1])])
    lay = G.Layer([("Marisma.media", [outer, hole])])
    for _ in range(20):
        a, d = rng.uniform(-60, 60, 2), rng.normal(size=2)
        pts = G.transect_points(a, d / np.linalg.norm(d))
        naive = G._inside_ring(pts, outer) ^ G._inside_ring(pts, hole)
        assert ((lay.classify(pts) == "M") == naive).all()


def test_wkb_polygon_parse():
    ring = [(0, 0), (1, 0), (1, 1), (0, 0)]
    wkb = struct.pack("<BII", 1, 3, 1) + struct.pack("<I", len(ring)) + b"".join(struct.pack("<2d", *p) for p in ring)
    blob = b"GP" + bytes([0, 0b0001]) + struct.pack("<i", 25829) + wkb        # no envelope, little-endian header
    polys = G.parse_gpkg_geometry(blob)
    assert len(polys) == 1 and polys[0][0].tolist() == [list(map(float, p)) for p in ring]


# ------------------------------------------------------------------ pairs, dates, scoring

def _positions(deltas, cutoff=2010, target=2013, history=None):
    out = {}
    for i, d in enumerate(deltas):
        out[f"u{i}"] = {cutoff: 0.0, target: float(d), **({y: v for y, v in (history or {}).items()})}
    return out


def test_hand_calculated_displacement_and_forecast_error():
    """SYNTHETIC: five transects at offset 0 in 2010 and 1, 2, 3, 4, 5 m landward in 2013.
    Observed mean = 3.0 m. Nominal lead 2010-07-01 -> 2013-07-01 = 1,096 days = 3.000684 yr.
    B = 2.193348 x 3.000684 = 6.58155 m; B error +3.58155; A error -3.0; B worse by 0.58155 m;
    reversal shift |3 - 6.58155/2| = 0.29078 m."""
    p = G.score_pair(_positions([1, 2, 3, 4, 5]), 2010, 2013, FROZEN_BJ_RATE)
    ab = p["AB"]
    assert p["lead_nominal"] == pytest.approx(1096 / 365.25)
    assert ab["observed_m"] == pytest.approx(3.0)
    assert ab["predictions_m"]["B"] == pytest.approx(6.58155, abs=1e-4)
    assert ab["errors_m"]["B"] == pytest.approx(3.58155, abs=1e-4) and ab["errors_m"]["A"] == pytest.approx(-3.0)
    assert ab["abs_error_change_vs_A_m"]["B"] == pytest.approx(0.58155, abs=1e-4)
    assert ab["reversal_shift_m"]["B"] == pytest.approx(0.29078, abs=1e-4)
    assert ab["unit_mae_m"]["A"] == pytest.approx(3.0)


def test_year_only_timing_and_date_sensitivity_ordering():
    p = G.score_pair(_positions([4.0] * 5, 2008, 2010), 2008, 2010, FROZEN_BJ_RATE)
    assert p["flags"] == "YEAR_ONLY" and p["lead_min"] == pytest.approx(1.002, abs=1e-3) and p["lead_max"] == pytest.approx(2.998, abs=1e-3)
    s = p["AB"]["date_sensitivity"]["B"]
    # obs 4.0: B at min lead 2.198 (|e| 1.80 < 4: B closer), nominal 4.38 (|e| 0.38), max 6.58 (|e| 2.58 < 4)
    assert s["ordering"] == {"nominal": "R_closer", "min_lead": "R_closer", "max_lead": "R_closer"} and not s["changes_with_date"]
    # obs 2.0: min lead |2.198-2| = 0.20 < 2 (B closer); nominal |4.384-2| = 2.38 > 2 (A closer): the ordering flips
    p2 = G.score_pair(_positions([2.0] * 5, 2008, 2010), 2008, 2010, FROZEN_BJ_RATE)
    o = p2["AB"]["date_sensitivity"]["B"]["ordering"]
    assert o == {"nominal": "A_closer", "min_lead": "R_closer", "max_lead": "A_closer"}
    assert p2["AB"]["date_sensitivity"]["B"]["changes_with_date"]


def test_cutoff_leakage_rule_c_sees_only_years_up_to_the_cutoff():
    seen = []

    def spy(sub, cutoff):
        seen.append((cutoff, sub.d.max(), sorted(set(sub.d))))
        return 1.0
    hist = {2004: -3.0, 2008: -1.0}
    p = G.score_pair(_positions([2.0] * 5, 2010, 2013, hist), 2010, 2013, FROZEN_BJ_RATE, fit_local=spy)
    assert seen and all(mx <= cut for cut, mx, _ in seen) and "2013-07-01" not in seen[0][2]
    assert p["n_units_C"] == 5 and p["ABC"]["predictions_m"]["C"] == pytest.approx(1.0 * 1096 / 365.25)
    assert G.pair_frame({"u": {2010: 0.0, 2013: 9.0}}, 2010).d.tolist() == ["2010-07-01"]


def test_insufficient_history_keeps_the_pair_visible_with_ab_only():
    p = G.score_pair(_positions([2.0] * 5), 2010, 2013, FROZEN_BJ_RATE)
    assert "AB" in p and "ABC" not in p and p["C_status"] == "C_INSUFFICIENT_HISTORY"


def test_empty_eligible_set_scores_nothing():
    p = G.score_pair(_positions([1.0] * 4), 2010, 2013, FROZEN_BJ_RATE)
    assert p["status"] == "TOO_FEW_UNITS" and "AB" not in p
    rec = {"protocol": "x", "protocol_sha256": "x", "bay_jimmy_rate_m_per_yr": FROZEN_BJ_RATE, "claim_class": "x",
           "operational_tolerance": "x", "category_labels_ok": {}, "pairs": [p], "n_scored_pairs": 0,
           "pooled_AB_equal_pair_weight": {}, "combined_date_sensitivity": pd.DataFrame()}
    assert "ZERO usable pairs" in G.summary_text(rec)
    assert G.combined_date_sensitivity([p], FROZEN_BJ_RATE).empty


def test_displacement_distribution_counts_unchanged_edges():
    rows = []                                                     # SYNTHETIC: 3 transects unchanged, 1 moved 2 m
    for i, d in enumerate([0.0, 0.0, 0.1, 2.0]):
        rows += [{"pair": "2010-2013", "transect_id": f"u{i}", "year": 2010, "offset_landward_m": 0.0, "status": "VALID"},
                 {"pair": "2010-2013", "transect_id": f"u{i}", "year": 2013, "offset_landward_m": d, "status": "VALID"}]
    r = G.displacement_distribution(pd.DataFrame(rows)).iloc[0]
    assert r.n_units == 4 and r["share_unchanged_le_0.25m"] == 0.75 and r.max_abs_m == 2.0


def test_uncertainty_note_keeps_2008_2019_unknown():
    assert G.uncertainty_note(2013, 2016)["lower_bound_m"] is None
    n = G.uncertainty_note(2019, 2022)
    assert n["lower_bound_m"] == pytest.approx(5.03) and n["combined_m"] is None


def test_combined_date_sensitivity_uses_one_date_per_shared_year():
    pairs = [G.score_pair(_positions([3.0] * 5, c, t), c, t, FROZEN_BJ_RATE) for c, t in ((2008, 2010), (2010, 2013))]
    cd = G.combined_date_sensitivity(pairs, FROZEN_BJ_RATE)
    assert len(cd) == 2 ** 3                                   # three distinct survey years, shared 2010 counted once
    assert all(d.count("2010:") == 1 for d in cd.dates)
