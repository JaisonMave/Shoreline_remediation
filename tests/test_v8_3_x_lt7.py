"""Tests for scripts/v8_3_wis_features.py and validation/v8_3_x_lt7.py (X-LT7).  Fixtures are SYNTHETIC (generated here,
labelled); they check software behaviour only (wave-power formula, onshore projection, window leakage, interval sums,
arm composition, within-cell decomposition), not scientific validity.  Checks on the built outputs run only if
results/v8_3_experiments/x_lt7/ and data/external/v8_3_wis/ exist."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT, ROOT / "src", ROOT / "validation", ROOT / "scripts"):
    sys.path.insert(0, str(_p))
import v8_3_wis_features as WF  # noqa: E402
import v8_3_x_lt7 as X7  # noqa: E402
import v8_3_x_lt5 as V  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "x_lt7"
WIS = ROOT / "data" / "external" / "v8_3_wis"


def synth_node(seed=0, years=("1980-01-01 01:00", "2026-01-01 00:00")):
    """SYNTHETIC hourly node series 1980-2025 (not WIS data)."""
    t = pd.date_range(years[0], years[1], freq="h")
    rng = np.random.default_rng(seed)
    n = len(t)
    return {"time": ((t - pd.Timestamp("1970-01-01")).total_seconds()).to_numpy(), "waveHs": rng.gamma(2.0, 0.4, n),
            "waveTpPeak": rng.uniform(4, 10, n), "waveMeanDirection": rng.uniform(0, 360, n)}, t


def test_wave_power_formula():
    p = WF.wave_power(2.0, 10.0)
    assert p == pytest.approx(1025 * 9.81 ** 2 * 4.0 * 9.0 / (64 * np.pi))
    assert WF.wave_power(0.0, 8.0) == 0.0


def test_onshore_weights_convention():
    w = WF.onshore_weights([0.0, 90.0, np.nan])
    th = (np.arange(360) + 0.5)
    assert w[0, 0] == pytest.approx(np.cos(np.deg2rad(0.5)))            # waves from the direction the shore faces
    assert w[0, 180] == 0.0 and w[0, 90] == pytest.approx(0.0, abs=0.02)  # from behind / sideways
    assert w[1, 89] == pytest.approx(np.cos(np.deg2rad(0.5))) and w.shape == (3, 360)
    assert np.isnan(w[2]).all() and (w[:2] >= 0).all() and th[0] == 0.5


def test_binned_projection_matches_exact():
    rng = np.random.default_rng(1)
    th, P = rng.uniform(0, 360, 5000), rng.gamma(2, 1, 5000)
    normal = np.array([37.3, 211.9])
    exact = (P[None, :] * np.maximum(np.cos(np.deg2rad(normal[:, None] - th[None, :])), 0)).sum(1)
    b = np.floor(th).astype(int)
    binned = WF.onshore_weights(normal) @ np.bincount(b, weights=P, minlength=360)
    assert np.allclose(binned, exact, rtol=0.01)


def test_window_boundary_and_pre_leakage():
    a, t = synth_node(0)
    pre = WF.window_mask(t, WF.T0_EPOCH, WF.PRE_END)
    hind = WF.window_mask(t, WF.PRE_END, WF.HIND_END)
    assert t[pre].max() < pd.Timestamp("2010-01-01") <= t[hind].min()      # 2010-01-01 00:00 stamp is hindcast
    assert not (pre & hind).any() and t[hind].max() < pd.Timestamp("2026-01-01")
    ok = WF.valid_hours(a["waveHs"], a["waveTpPeak"], a["waveMeanDirection"])
    thr = WF.storm_threshold(a["waveHs"], ok, pre)
    w = WF.onshore_weights([100.0])
    f1 = WF.features_from_bins(WF.window_bins(a["waveHs"], a["waveTpPeak"], a["waveMeanDirection"], ok, pre, thr), w, 30.0)
    # change EVERY post-2009 value drastically: W-pre features and the threshold must not change
    a2 = {k: v.copy() for k, v in a.items()}
    post = t >= pd.Timestamp("2010-01-01")
    a2["waveHs"][post] *= 7.0
    a2["waveMeanDirection"][post] = 100.0
    ok2 = WF.valid_hours(a2["waveHs"], a2["waveTpPeak"], a2["waveMeanDirection"])
    thr2 = WF.storm_threshold(a2["waveHs"], ok2, pre)
    f2 = WF.features_from_bins(WF.window_bins(a2["waveHs"], a2["waveTpPeak"], a2["waveMeanDirection"], ok2, pre, thr2), w, 30.0)
    assert thr == thr2
    for k in f1:
        assert np.allclose(f1[k], f2[k]), f"W-pre feature {k} depends on post-2009 data"
    # the hindcast does change
    fh1 = WF.features_from_bins(WF.window_bins(a["waveHs"], a["waveTpPeak"], a["waveMeanDirection"], ok, hind, thr), w, 16.0)
    fh2 = WF.features_from_bins(WF.window_bins(a2["waveHs"], a2["waveTpPeak"], a2["waveMeanDirection"], ok2, hind, thr), w, 16.0)
    assert fh2["log_P"][0] > fh1["log_P"][0]


def test_storm_threshold_counts_only_onshore_hours():
    hs = np.array([1.0] * 95 + [5.0] * 5)
    tp = np.full(100, 8.0)
    wd = np.array([0.0] * 97 + [180.0] * 3)          # last 3 storm hours come from behind the shore
    ok = np.ones(100, bool)
    thr = 1.0 + 1e-9
    b = WF.window_bins(hs, tp, wd, ok, ok, thr)
    f = WF.features_from_bins(b, WF.onshore_weights([0.0]), 1.0)
    assert f["storm_onshore_h_yr"][0] == 2.0           # 5 storm hours, 3 offshore-directed -> 2 onshore


def test_interval_features_match_bruteforce():
    a, t = synth_node(2, ("1990-01-01 01:00", "2000-01-01 00:00"))
    ok = WF.valid_hours(a["waveHs"], a["waveTpPeak"], a["waveMeanDirection"])
    thr = float(np.quantile(a["waveHs"], 0.9))
    # day index is relative to 1980-01-01, so shift the synthetic series to start there
    a2 = {k: v.copy() for k, v in a.items()}
    cum = WF.cum_arrays(a2, thr)
    w = WF.onshore_weights([45.0, 300.0])
    d0 = np.array([(pd.Timestamp("1992-03-01") - WF.T0_EPOCH).days] * 2, float)
    d1 = np.array([(pd.Timestamp("1994-03-01") - WF.T0_EPOCH).days] * 2, float)
    r = WF.interval_features(cum, w, d0, d1)
    sel = (t >= pd.Timestamp("1992-03-01")) & (t < pd.Timestamp("1994-03-01")) & ok
    P = WF.wave_power(a["waveHs"][sel], a["waveTpPeak"][sel])
    th = a["waveMeanDirection"][sel]
    cosp = np.maximum(np.cos(np.deg2rad(np.array([45.0, 300.0])[:, None] - (np.floor(th) + 0.5)[None, :])), 0)
    assert np.allclose(r["log_P"], np.log1p(P.mean() / 1000.0), rtol=1e-6)
    assert np.allclose(r["log_Ponshore"], np.log1p((cosp * P).sum(1) / sel.sum() / 1000.0), rtol=1e-6)
    storm = a["waveHs"][sel] > thr
    assert np.allclose(r["storm_onshore_h_yr"], ((cosp > 0) & storm).sum(1) / (d1[0] - d0[0]) * 365.25)
    bad = WF.interval_features(cum, w, np.array([5.0, np.nan]), np.array([3.0, 10.0]))   # reversed / missing windows
    assert np.isnan(bad["log_P"]).all()


def test_nearest_valid_skips_invalid_nodes():
    nodes = pd.DataFrame({"id": [1, 2, 3], "lat": [29.0, 29.5, 30.0], "lon": [-90.0, -90.0, -90.0], "depth_m": [-5, -5, -5]})
    cells = pd.DataFrame({"cell": ["a", "b"], "lat": [29.01, 29.9], "lon": [-90.0, -90.0]})
    a = WF.nearest_valid(cells, nodes, set())
    assert list(a.node) == [1, 3] and (a.dist_km > 0).all()
    assert list(WF.nearest_valid(cells, nodes, {1}).node) == [2, 3]


# ------------------------------------------------------------------------------------------------ validation script
def test_feature_sets_and_monotone():
    arms = X7.make_arms()
    assert len(arms) == 12
    assert len(X7.WIS_PRE) == len(X7.WIS_HIND) == 4
    for n, a in arms.items():
        mono = a["spec"].monotone
        wis_m = {k for k in mono if k.startswith("wis_")}
        if a["wis"] == "none":
            assert not wis_m and not any(c.startswith("wis_") for c in a["feats"])
        else:
            tag = a["wis"]
            assert wis_m == {f"wis_{tag}_log_Ponshore"} and mono[f"wis_{tag}_log_Ponshore"] == 1
            assert sum(c.startswith(f"wis_{tag}_") for c in a["feats"]) == 4
            base = arms[a["base"] if a["base"] in arms else n.replace("+Wpre", "").replace("+Whind", "")]
            assert set(a["feats"]) == set(base["feats"]) | set(X7.WIS_PRE if tag == "pre" else X7.WIS_HIND)
    assert {a["tset"] for a in arms.values() if a["lineage"] == "X6"} == {"b"}
    assert {a["tset"] for a in arms.values() if a["lineage"] == "X5"} == {"a"}
    # outcome-period name check: pre and no-WIS arms pass, hindcast names are flagged by the X-LT5 name check
    for a in arms.values():
        bad = V.leakage_violations(a["feats"])
        assert (not bad) if a["wis"] != "hind" else bool(bad)


def test_within_cell_decomposition_synthetic():
    rng = np.random.default_rng(0)
    cells = np.repeat([f"c{i}" for i in range(30)], 5)
    cm = np.repeat(rng.normal(size=30), 5)
    an = rng.normal(size=150)
    s = pd.DataFrame({"cell": cells, "y": cm + an})
    s["pred"] = cm + an                                        # perfect
    d = X7.within_cell_decomposition(s)
    assert d["r2_within_cell"] == pytest.approx(1.0) and d["r2_cell_mean"] == pytest.approx(1.0)
    s["pred"] = s.groupby("cell").y.transform("mean")            # cell mean only
    d = X7.within_cell_decomposition(s)
    assert d["r2_within_cell"] == pytest.approx(0.0, abs=1e-9) and d["r2_cell_mean"] == pytest.approx(1.0)
    assert 0 < d["var_share_within"] < 1
    one = s.iloc[::5]                                            # one interval per cell -> nothing to decompose
    assert X7.within_cell_decomposition(one)["n_cells"] == 0


def test_paired_table_pairs_each_wis_arm_with_its_comparator():
    rng = np.random.default_rng(3)
    n = 120
    y = rng.normal(size=n)
    basin = np.array(["terrebonne", "barataria", "breton"])[np.arange(n) % 3]
    grp = np.array([f"{b}|{i // 6}" for i, b in enumerate(basin)])
    arms = {"A": dict(wis="none", base="A", lineage="L", family="F", kind="HGBR"),
            "A+Wpre": dict(wis="pre", base="A", lineage="L", family="F", kind="HGBR")}
    rows = []
    for name, noise in (("A", 1.0), ("A+Wpre", 0.5)):
        rows.append(pd.DataFrame({"row": np.arange(n), "model": name, "y": y, "pred": y + rng.normal(scale=noise, size=n),
                                  "basin": basin, "grp": grp}))
    pt = X7.paired_table(pd.concat(rows), arms, {"set": "SYNTH"})
    assert set(pt.arm) == {"A+Wpre"} and set(pt.scope) == {"pooled", *X7.BASINS}
    assert (pt[pt.scope == "pooled"].dR2 > 0).all()


# ------------------------------------------------------------------------------------------------ built outputs
@pytest.mark.skipif(not (WIS / "cell_wis_features.csv.gz").exists(), reason="WIS features not built")
def test_built_wis_features():
    f = pd.read_csv(WIS / "cell_wis_features.csv.gz")
    nodes = pd.read_csv(WIS / "wis_nodes.csv")
    assert f.cell.is_unique and set(f.group) == {"original", "extra"}
    nn = f.shore_normal_deg.notna()                                  # NaN shore normal -> NaN onshore features only
    assert f.loc[nn, X7.WIS_ALL].notna().all().all() and f[[c for c in X7.WIS_ALL if "Ponshore" not in c]].notna().all().all()
    assert f.loc[~nn, [c for c in X7.WIS_ALL if "Ponshore" in c]].isna().all().all()
    assert set(f.wis_node) <= set(nodes.id) and (nodes.years_pre > 29.9).all() and (nodes.valid_frac_pre >= 0.9).all()
    assert (f.wis_dist_km > 0).all()
    for tag in ("pre", "hind"):
        assert (f[f"wis_{tag}_log_Ponshore"].dropna() <= f[f"wis_{tag}_log_P"][f[f"wis_{tag}_log_Ponshore"].notna()] + 1e-9).all()      # projection never exceeds total
        assert (f[f"wis_{tag}_storm_onshore_h_yr"] >= 0).all()
    iv = pd.read_csv(WIS / "cell_interval_wis.csv.gz")
    assert set(iv.k) == set(range(7)) and iv.cell.isin(f.cell).all()
    b = iv[iv.both_epochs_valid]
    assert (b.d1 > b.d0).all() and b[[c for c in iv if c.startswith('wis_int_')]].notna().all().all()


@pytest.mark.skipif(not ((WIS / "cell_wis_features.csv.gz").exists() and any((WF.RAW).glob("ST*.npz"))),
                    reason="raw WIS node files absent")
def test_built_pre_features_recomputed_from_raw_use_only_pre2010():
    f = pd.read_csv(WIS / "cell_wis_features.csv.gz")
    nid = int(f.wis_node.iloc[0])
    if not WF.node_file(nid).exists():
        pytest.skip("node file absent")
    a = WF.read_node(nid)
    a = {k: v.astype(float) for k, v in a.items()}
    t = WF.time_index(a["time"])
    keep = t < pd.Timestamp("2010-01-01")
    trunc = {k: v[keep] for k, v in a.items()}                    # series physically cut at 2009-12-31
    ok = WF.valid_hours(trunc["waveHs"], trunc["waveTpPeak"], trunc["waveMeanDirection"])
    pre = WF.window_mask(WF.time_index(trunc["time"]), WF.T0_EPOCH, WF.PRE_END)
    thr = WF.storm_threshold(trunc["waveHs"], ok, pre)
    g = f[f.wis_node == nid]
    w = WF.onshore_weights(g.shore_normal_deg.to_numpy())
    fb = WF.features_from_bins(WF.window_bins(trunc["waveHs"], trunc["waveTpPeak"], trunc["waveMeanDirection"], ok, pre, thr),
                               w, (WF.PRE_END - WF.T0_EPOCH).days / 365.25)
    assert np.allclose(g.wis_pre_log_Ponshore, fb["log_Ponshore"], rtol=1e-4, atol=1e-5, equal_nan=True)
    assert np.allclose(g.wis_pre_log_P, fb["log_P"], rtol=1e-4, atol=1e-5, equal_nan=True)
    assert np.allclose(g.wis_pre_storm_onshore_h_yr, fb["storm_onshore_h_yr"], rtol=1e-4, atol=1e-3, equal_nan=True)


@pytest.mark.skipif(not (OUT / "leaderboard.csv").exists(), reason="X-LT7 outputs not built")
def test_built_outputs_consistent():
    lb = pd.read_csv(OUT / "leaderboard.csv")
    pd_ = pd.read_csv(OUT / "paired.csv")
    ir = pd.read_csv(OUT / "independent_recompute.csv")
    assert (ir.n == ir.n_leaderboard).all() and ir.r2_abs_diff.max() < 1e-4
    assert (lb.groupby("set").arm.nunique() == 12).all()
    assert (lb.groupby("set").n.nunique() == 1).all()                      # identical scored rows for every arm
    assert set(pd_.wis) == {"pre", "hind"} and (pd_.groupby(["set", "arm"]).size() == 4).all()
    x6 = pd.read_csv(ROOT / "results/v8_3_experiments/x_lt6/observed.csv.gz")
    ob = pd.read_csv(OUT / "observed.csv.gz")
    for k in X7.KEYS:
        assert list(ob[ob.set == k].unit) == list(x6[x6.set == k].unit)
    assert set(ob.basin) == set(X7.BASINS)
    sm = pd.read_json(OUT / "summary.json", typ="series")
    assert "hindcast" in sm["label"].lower() and sm["independent_recompute_max_abs_diff"]["n_equal"]
    assert lb[lb.wis == "hind"].wis_label.str.contains("HINDCAST").all()
    p2 = pd.read_csv(OUT / "part2_leaderboard.csv")
    assert set(p2.arm) == {"P2:static", "P2:static+Wint", "P2:Wint-only"} and p2.n.nunique() == 1
    wc = pd.read_csv(OUT / "part2_within_cell.csv")
    assert set(wc.arm) == set(p2.arm) and (wc.r2_within_cell.dropna() <= 1.0).all()
