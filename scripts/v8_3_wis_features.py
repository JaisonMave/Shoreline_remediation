"""V8.3 WP24 experiment X-LT7: WIS wave-climate features per cell (pre-registered D15; EXPERIMENT_REGISTER.csv row X-LT7).

Source: USACE ERDC Wave Information Studies (WIS) Gulf of Mexico 1980-2025 hindcast, 365 save points, hourly, OPeNDAP
(https://chlthredds.erdc.dren.mil/thredds/dodsC/wis/GulfOfMexico/ST<id>/ST<id>.ncml).  Variables used: time, waveHs,
waveTpPeak, waveMeanDirection (direction the waves come FROM, deg clockwise from true north).

Feature definitions (fixed and written into data/external/v8_3_wis/SOURCE.md BEFORE any model is scored):
  * hour valid  = Hs, Tp and direction all finite and Hs > 0.
  * P (W/m)     = rho g^2 Hs^2 Te / (64 pi), rho = 1025 kg/m3, g = 9.81 m/s2, Te = 0.9 * Tp_peak (JONSWAP-type
                  approximation; WIS provides no Tm-1,0, so Te is an approximation, not a measured energy period).
                  P is the wave energy flux at the WIS save point (not strictly deep water: save points are 5-454 m deep).
  * onshore weight w_c(theta) = max(cos(shore_normal_deg_c - theta), 0).  shore_normal_deg is the existing E2 column
    (scripts/v8_3_physical_features.py): compass bearing of the shore normal pointing toward open water, so w = 1 when
    the waves come straight from the direction the shore faces (same convention as wave_power_onshore_w_m / BEAR).
  * W-pre  (forecast-time): hours with 1980-01-01 <= t < 2010-01-01 (strictly before the first NAIP epoch, 2010).
  * W-hind (hindcast, labelled): 2010-01-01 <= t < 2026-01-01.
  * features per window: log1p(mean P in kW/m); P95 of Hs (m); log1p(mean P*w in kW/m, means over all valid hours,
    onshore projection computed with 1-degree direction bins); storm-onshore hours per year = hours with
    Hs > P95(Hs of the node over W-pre) AND w > 0.  The threshold is always the node's W-pre P95 (a within-window P95
    would make the unconditional storm-hour count constant at 5 percent by construction).
  * interval features (Part 2, hindcast): the same mean-P, mean onshore-P and storm-onshore-hours/yr over
    [flight date of NAIP epoch k, flight date of epoch k+1) per cell.
Nearest valid node: haversine nearest save point with >= 90 percent valid hours over 1980-2025 AND over W-pre.

Usage: python scripts/v8_3_wis_features.py [download|build|all]   (n_jobs <= 2).  Raw per-node downloads go to the
git-ignored data/raw/v8_3_wis/; derived per-cell tables go to data/external/v8_3_wis/.  Requires netCDF4 for `download` only.
Texas data are not used.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "v8_3_wis"
OUT = ROOT / "data" / "external" / "v8_3_wis"
BASE = "https://chlthredds.erdc.dren.mil/thredds"
LOC_URL = BASE + "/fileServer/wis/GulfOfMexico/GulfOfMexico_savepoints.loc"
DODS = BASE + "/dodsC/wis/GulfOfMexico/ST{id}/ST{id}.ncml"
VARS = ("time", "waveHs", "waveTpPeak", "waveMeanDirection")
RHO, G, TE_FACTOR = 1025.0, 9.81, 0.9
T0_EPOCH = pd.Timestamp("1980-01-01")
PRE_END = pd.Timestamp("2010-01-01")
HIND_END = pd.Timestamp("2026-01-01")
MIN_VALID = 0.90
NBIN = 360
EPOCHS = (2010, 2013, 2015, 2017, 2019, 2021, 2023, 2025)
BASINS3 = ("terrebonne", "barataria", "breton")
EXTRA = ("pontchartrain", "teche_vermilion", "mermentau")
PHYS_ORIG = ROOT / "data/external/v8_3_physical/cell_physical_features.csv"
PROC = ROOT / "data/external/v8_3_process/cell_process_features.csv"
EXTRA_DIR = ROOT / "data/external/v8_3_extra_basins"


# ------------------------------------------------------------------------------------------------ pure functions
def to_unix(ts: pd.Timestamp) -> float:
    return float((ts - pd.Timestamp("1970-01-01")).total_seconds())


def wave_power(hs, tp):
    """Wave energy flux P (W/m) = rho g^2 Hs^2 Te / (64 pi), Te = 0.9 Tp."""
    hs, tp = np.asarray(hs, float), np.asarray(tp, float)
    return RHO * G ** 2 * hs ** 2 * (TE_FACTOR * tp) / (64.0 * np.pi)


def onshore_weights(normal_deg, nbin: int = NBIN) -> np.ndarray:
    """(n_cells, nbin) weights max(cos(normal - theta_bin_centre), 0); NaN rows where the normal is NaN."""
    n = np.asarray(normal_deg, float)[:, None]
    th = (np.arange(nbin) + 0.5) * (360.0 / nbin)
    w = np.maximum(np.cos(np.deg2rad(n - th[None, :])), 0.0)
    return np.where(np.isfinite(n), w, np.nan)


def valid_hours(hs, tp, wd):
    hs, tp, wd = (np.asarray(a, float) for a in (hs, tp, wd))
    return np.isfinite(hs) & np.isfinite(tp) & np.isfinite(wd) & (hs > 0) & (tp > 0) & (hs < 50) & (tp < 40)


def time_index(t_unix) -> pd.DatetimeIndex:
    return pd.to_datetime(np.asarray(t_unix, float), unit="s")


def window_mask(tidx: pd.DatetimeIndex, lo: pd.Timestamp, hi: pd.Timestamp) -> np.ndarray:
    """lo <= t < hi (half-open; the stamp 2010-01-01 00:00 belongs to the hindcast, never to W-pre)."""
    return np.asarray((tidx >= lo) & (tidx < hi))


def storm_threshold(hs, ok, pre) -> float:
    s = np.asarray(hs, float)[ok & pre]
    return float(np.quantile(s, 0.95)) if s.size else np.nan


def window_bins(hs, tp, wd, ok, sel, thr):
    """Per-window direction-binned sums for one node: dict(n_valid, sumP, sumP_bins, storm_bins, hs_p95)."""
    m = ok & sel
    P = wave_power(hs[m], tp[m])
    b = np.floor(np.mod(np.asarray(wd, float)[m], 360.0) * (NBIN / 360.0)).astype(int) % NBIN
    sumP_bins = np.bincount(b, weights=P, minlength=NBIN)
    storm = np.asarray(hs, float)[m] > thr
    storm_bins = np.bincount(b[storm], minlength=NBIN).astype(float)
    return {"n_valid": int(m.sum()), "sumP": float(P.sum()), "sumP_bins": sumP_bins, "storm_bins": storm_bins,
            "hs_p95": float(np.quantile(np.asarray(hs, float)[m], 0.95)) if m.any() else np.nan}


def features_from_bins(bins: dict, w: np.ndarray, years: float) -> dict:
    """Per-cell window features from node bins and the cells' onshore weights (n_cells, NBIN)."""
    n = max(bins["n_valid"], 1)
    pon = (w @ bins["sumP_bins"]) / n                                          # W/m, mean over all valid hours
    storm = (w > 0).astype(float) @ bins["storm_bins"] / years                 # onshore storm hours per year
    return {"log_P": np.full(len(w), np.log1p(bins["sumP"] / n / 1000.0)),
            "hs_p95": np.full(len(w), bins["hs_p95"]),
            "log_Ponshore": np.log1p(pon / 1000.0), "storm_onshore_h_yr": storm}


def haversine_km(lat1, lon1, lat2, lon2):
    p1, p2 = np.deg2rad(lat1), np.deg2rad(lat2)
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(np.deg2rad(lon2 - lon1) / 2) ** 2
    return 2 * 6371.0088 * np.arcsin(np.sqrt(a))


def nearest_valid(cells: pd.DataFrame, nodes: pd.DataFrame, invalid: set) -> pd.DataFrame:
    """Nearest node (haversine) for each cell among nodes not in `invalid`: columns node, dist_km."""
    nd = nodes[~nodes.id.isin(invalid)].reset_index(drop=True)
    d = haversine_km(cells.lat.to_numpy()[:, None], cells.lon.to_numpy()[:, None],
                     nd.lat.to_numpy()[None, :], nd.lon.to_numpy()[None, :])
    j = d.argmin(axis=1)
    return pd.DataFrame({"cell": cells.cell.to_numpy(), "node": nd.id.to_numpy()[j], "dist_km": d[np.arange(len(j)), j]})


# ------------------------------------------------------------------------------------------------ cells
def load_cells() -> pd.DataFrame:
    """All original-panel cells and the three extra basins: cell, basin, lat, lon, shore_normal_deg, group."""
    pr = pd.read_csv(PROC, usecols=["cell", "basin", "lat", "lon"])
    ph = pd.read_csv(PHYS_ORIG, usecols=["cell", "shore_normal_deg"])
    o = pr.merge(ph, on="cell", how="left", validate="1:1").assign(group="original")
    parts = [o]
    for b in EXTRA:
        c = pd.read_csv(EXTRA_DIR / b / "cells.csv", usecols=["cell", "basin", "lat", "lon"])
        p = pd.read_csv(EXTRA_DIR / b / "cell_physical_features.csv.gz", usecols=["cell", "shore_normal_deg"])
        parts.append(c.merge(p, on="cell", how="left", validate="1:1").assign(group="extra"))
    d = pd.concat(parts, ignore_index=True)
    assert d.cell.is_unique
    return d


def load_nodes() -> pd.DataFrame:
    RAW.mkdir(parents=True, exist_ok=True)
    f = RAW / "GulfOfMexico_savepoints.loc"
    if not f.exists():
        import requests
        r = requests.get(LOC_URL, timeout=120)
        r.raise_for_status()
        f.write_bytes(r.content)
    return pd.read_csv(f, sep=r"\s+", header=None, names=["id", "lat", "lon", "depth_m"])


# ------------------------------------------------------------------------------------------------ download / read
def node_file(i: int) -> Path:
    return RAW / f"ST{i}.npz"


def download_node(i: int, retries: int = 4) -> Path:
    import netCDF4 as nc
    f = node_file(i)
    if f.exists():
        return f
    for k in range(retries):
        try:
            d = nc.Dataset(DODS.format(id=i))
            arr = {}
            for v in VARS:
                x = d.variables[v][:]
                arr[v] = (np.ma.filled(x.astype("float64"), np.nan) if v != "time" else np.asarray(x, "float64"))
            d.close()
            for v in ("waveHs", "waveTpPeak", "waveMeanDirection"):
                a = arr[v]
                a[(a <= -900)] = np.nan
                arr[v] = a.astype("float32")
            np.savez_compressed(f, **arr)
            return f
        except Exception as e:                                  # server-side 502s were seen earlier (D13)
            print(f"node {i}: attempt {k + 1} failed: {e!r}", flush=True)
            time.sleep(5 * (k + 1))
    raise RuntimeError(f"WIS node {i} could not be downloaded")


def read_node(i: int) -> dict:
    z = np.load(node_file(i))
    return {k: z[k] for k in VARS}


def node_valid_stats(a: dict) -> dict:
    t = time_index(a["time"])
    ok = valid_hours(a["waveHs"], a["waveTpPeak"], a["waveMeanDirection"])
    pre = window_mask(t, T0_EPOCH, PRE_END)
    hind = window_mask(t, PRE_END, HIND_END)
    return {"first": str(t[0])[:10], "last": str(t[-1])[:10], "n_hours": int(len(t)),
            "valid_frac_all": float(ok[pre | hind].mean()), "valid_frac_pre": float(ok[pre].mean()) if pre.any() else 0.0,
            "valid_frac_hind": float(ok[hind].mean()) if hind.any() else 0.0,
            "years_pre": float(pre.sum() / 8766.0), "years_hind": float(hind.sum() / 8766.0)}


def node_ok(st: dict) -> bool:
    return st["valid_frac_all"] >= MIN_VALID and st["valid_frac_pre"] >= MIN_VALID and st["years_pre"] > 0


# ------------------------------------------------------------------------------------------------ node selection
def select_nodes(cells: pd.DataFrame, nodes: pd.DataFrame, n_jobs: int = 2):
    """Iterate: nearest non-invalid node, download missing, drop nodes failing the validity rule, repeat."""
    from joblib import Parallel, delayed
    invalid, stats = set(), {}
    for _ in range(10):
        asg = nearest_valid(cells, nodes, invalid)
        need = sorted(set(asg.node) - set(stats))
        if need:
            Parallel(n_jobs=min(n_jobs, 2), backend="loky")(delayed(download_node)(int(i)) for i in need)
            for i in need:
                stats[i] = node_valid_stats(read_node(int(i)))
        bad = {i for i in set(asg.node) if not node_ok(stats[i])}
        print("assigned nodes", asg.node.nunique(), "invalid among them", len(bad), flush=True)
        if not bad:
            return asg, stats, invalid
        invalid |= bad
    raise RuntimeError("node selection did not converge")


# ------------------------------------------------------------------------------------------------ interval dates
def interval_days(cells_orig: pd.DataFrame):
    """Per original cell: flight dates of the 8 NAIP epochs (days since 1980-01-01) and validity (>= 0.9).
    Reuses v8_3_x_lt3.epoch_arrays (the QC 0.10 files)."""
    sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(ROOT / "validation")]
    import v8_3_x_lt3 as T
    a = T.epoch_arrays("qc010", pd.Index(cells_orig.cell))
    days = (T.T0 - T0_EPOCH).days + np.rint(a["t"] * 365.25)          # t in years since 2010-01-01
    valid = (a["valid"] >= T.MIN_VALID_FRAC) & np.isfinite(a["land"]) & np.isfinite(a["t"])
    return days, valid


def cum_arrays(a: dict, thr: float):
    """Cumulative per-day, per-direction-bin sums: cumP (nday+1, NBIN), cumStorm, cumN (hours) at day boundaries."""
    t = time_index(a["time"])
    day = ((t - T0_EPOCH) / pd.Timedelta(days=1)).to_numpy().astype(float)
    day = np.floor(day + 1e-9).astype(int)
    nd = int(day.max()) + 2
    ok = valid_hours(a["waveHs"], a["waveTpPeak"], a["waveMeanDirection"])
    hs, tp, wd = (a[k].astype(float) for k in ("waveHs", "waveTpPeak", "waveMeanDirection"))
    d, b = day[ok], np.floor(np.mod(wd[ok], 360.0)).astype(int) % NBIN
    key = d * NBIN + b
    P = wave_power(hs[ok], tp[ok])
    sP = np.bincount(key, weights=P, minlength=nd * NBIN).reshape(nd, NBIN)
    st = np.bincount(key[hs[ok] > thr], minlength=nd * NBIN).reshape(nd, NBIN).astype(float)
    n = np.bincount(d, minlength=nd).astype(float)
    z = np.zeros((1, NBIN))
    return (np.vstack([z, np.cumsum(sP, axis=0)]), np.vstack([z, np.cumsum(st, axis=0)]),
            np.concatenate([[0.0], np.cumsum(n)]))


def interval_features(cum, w, d0, d1):
    """Features for intervals [d0, d1) (day indices) for cells with onshore weights w (n, NBIN); NaN if window invalid."""
    cP, cS, cN = cum
    nd = len(cN) - 1
    ok = np.isfinite(d0) & np.isfinite(d1) & (d1 > d0) & (d0 >= 0) & (d1 <= nd)
    i0 = np.where(ok, d0, 0).astype(int)
    i1 = np.where(ok, d1, 0).astype(int)
    sP, sS, n = cP[i1] - cP[i0], cS[i1] - cS[i0], cN[i1] - cN[i0]
    nn = np.maximum(n, 1.0)
    out = {"log_P": np.log1p(sP.sum(1) / nn / 1000.0),
           "log_Ponshore": np.log1p((w * sP).sum(1) / nn / 1000.0),
           "storm_onshore_h_yr": ((w > 0) * sS).sum(1) / ((d1 - d0) / 365.25),
           "valid_hours_frac": n / np.maximum((d1 - d0) * 24.0, 1.0)}
    return {k: np.where(ok, v, np.nan) for k, v in out.items()}


# ------------------------------------------------------------------------------------------------ build
def build(n_jobs: int = 2) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    cells = load_cells()
    nodes = load_nodes()
    asg, stats, invalid = select_nodes(cells, nodes, n_jobs)
    cells = cells.merge(asg, on="cell", validate="1:1")
    rows, interval_rows = [], []
    orig = cells[cells.group == "original"].reset_index(drop=True)
    days, valid = interval_days(orig)
    yrs_pre = (PRE_END - T0_EPOCH).days / 365.25
    yrs_hind = (HIND_END - PRE_END).days / 365.25
    feats = []
    for nid, g in cells.groupby("node"):
        a = read_node(int(nid))
        t = time_index(a["time"])
        ok = valid_hours(a["waveHs"], a["waveTpPeak"], a["waveMeanDirection"])
        pre = window_mask(t, T0_EPOCH, PRE_END)
        hind = window_mask(t, PRE_END, HIND_END)
        thr = storm_threshold(a["waveHs"], ok, pre)
        hs, tp, wd = (a[k].astype(float) for k in ("waveHs", "waveTpPeak", "waveMeanDirection"))
        w = onshore_weights(g.shore_normal_deg.to_numpy())
        f = {}
        for tag, sel, yrs in (("pre", pre, yrs_pre), ("hind", hind, yrs_hind)):
            fb = features_from_bins(window_bins(hs, tp, wd, ok, sel, thr), w, yrs)
            f.update({f"wis_{tag}_{k}": v for k, v in fb.items()})
        f = pd.DataFrame(f, index=g.index)
        f["wis_storm_threshold_hs_m"] = thr
        feats.append(pd.concat([g[["cell"]], f], axis=1))
        go = g[g.group == "original"]
        if len(go):
            cum = cum_arrays(a, thr)
            idx = orig.index[orig.cell.isin(go.cell)]
            wo = onshore_weights(orig.loc[idx, "shore_normal_deg"].to_numpy())
            for k in range(len(EPOCHS) - 1):
                r = interval_features(cum, wo, days[idx, k], days[idx, k + 1])
                both = valid[idx, k] & valid[idx, k + 1]
                df = pd.DataFrame({"cell": orig.loc[idx, "cell"].to_numpy(), "interval": f"{EPOCHS[k]}-{EPOCHS[k + 1]}",
                                   "k": k, "d0": days[idx, k], "d1": days[idx, k + 1], "both_epochs_valid": both,
                                   **{f"wis_int_{n}": v for n, v in r.items()}})
                interval_rows.append(df)
        print("node", nid, "cells", len(g), round(time.time() - t0), "s", flush=True)
    F = pd.concat(feats).sort_index()
    cellf = cells[["cell", "basin", "group", "lat", "lon", "shore_normal_deg", "node", "dist_km"]].merge(
        F, on="cell", validate="1:1").rename(columns={"node": "wis_node", "dist_km": "wis_dist_km"})
    cellf.to_csv(OUT / "cell_wis_features.csv.gz", index=False, float_format="%.6g", lineterminator="\n")
    I = pd.concat(interval_rows, ignore_index=True)
    I.to_csv(OUT / "cell_interval_wis.csv.gz", index=False, float_format="%.6g", lineterminator="\n")
    nt = nodes[nodes.id.isin(cells.node.unique())].copy()
    st = pd.DataFrame.from_dict({int(k): v for k, v in stats.items()}, orient="index").rename_axis("id").reset_index()
    nt = nt.merge(st, on="id").merge(cells.groupby("node").agg(n_cells=("cell", "size"),
                                                               dist_km_min=("dist_km", "min"), dist_km_max=("dist_km", "max")
                                                               ).reset_index().rename(columns={"node": "id"}), on="id")
    nt["basins"] = nt.id.map(cells.groupby("node").basin.agg(lambda s: ",".join(sorted(set(s)))))
    nt.to_csv(OUT / "wis_nodes.csv", index=False, float_format="%.6g", lineterminator="\n")
    pd.DataFrame({"node": sorted(invalid)}).to_csv(OUT / "wis_nodes_rejected_invalid.csv", index=False, lineterminator="\n")
    print("built", len(cellf), "cells,", len(nt), "nodes,", len(I), "interval rows", round(time.time() - t0), "s")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    nj = min(int(sys.argv[2]) if len(sys.argv) > 2 else 2, 2)
    if mode in ("download", "build", "all"):
        build(nj)
