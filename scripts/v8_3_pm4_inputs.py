"""V8.3 X-PM4 input derivation (feature construction only; NO outcome is read, nothing is fitted).

Stages (python scripts/v8_3_pm4_inputs.py [elev|wave|all]):
  elev  LAND-ONLY platform elevation: for every 100 m erosion cell (12,696 original + 17,409 extra-basin cells) and every CRMS
        site (341), the median of the USGS CoNED NGOM2 1 m pixels (NAVD88) that are LAND in the 2010 NAIP land/water mosaic
        (16 m, scripts/v8_3_physical_features / exposure_metrics.build_land16; land = mosaic value >= 0.5).  CoNED is read
        exactly as scripts/v8_3_process_features._f1_group does (windowed /vsicurl/ COG read, 100 m x 100 m window centred on the
        cell/site; the 1 m window is geo-registered to the 16 m mosaic by metre offsets from the cell centre, the 1-2 m
        NAD83(2011)/WGS84 difference is ignored).  Writes data/external/v8_3_pm4_inputs/{cell,site}_land_elevation.csv.gz.
  wave  tide-gated incident wave power (definition in data/external/v8_3_pm4_inputs/SOURCE.md): see gated_power().
n_jobs <= 2.  Raw/cached files: data/raw/v8_3_pm4_cache/ (git-ignored).  No Texas data, EVTHD or Refugio.
"""
from __future__ import annotations

import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
CACHE = ROOT / "data/raw/v8_3_pm4_cache"
OUT = ROOT / "data/external/v8_3_pm4_inputs"
CELL_M, UTM, CONED_CRS = 100, "EPSG:32615", "EPSG:6344"
N_JOBS = 2
MIN_LAND_PX = 100          # >= 1% of the 100 m x 100 m window must be valid CoNED land pixels, else fall back (flagged)
ORIG = ("terrebonne", "barataria", "breton")
EXTRA = ("pontchartrain", "teche_vermilion", "mermentau")
NODATA_LT = -1e30


def mosaic_path(basin: str) -> Path:
    if basin in ORIG:
        return ROOT / f"data/raw/v8_3_physical_cache/land16_{basin}.tif"
    return ROOT / f"data/raw/v8_3_extra_basins/{basin}/land16.tif"


def land_median(window: np.ndarray, land_mask: np.ndarray, known_mask: np.ndarray) -> tuple[float, int, int, int]:
    """Median of the finite elevation pixels that are land; returns (median or nan, n_land_valid, n_valid, n_mask_known)."""
    fin = np.isfinite(window)
    sel = fin & land_mask & known_mask
    n = int(sel.sum())
    return (float(np.median(window[sel])) if n else float("nan")), n, int(fin.sum()), int((fin & known_mask).sum())


def mosaic_land_mask(land: np.ndarray, T, x, y, res=16.0):
    """(land_mask, known_mask) of a mosaic at UTM coordinates x, y (broadcastable arrays)."""
    H, W = land.shape
    ci = np.floor((x - T.c) / res).astype(int)
    ri = np.floor((T.f - y) / res).astype(int)
    ok = (ci >= 0) & (ci < W) & (ri >= 0) & (ri < H)
    v = np.full(np.broadcast(x, y).shape, np.nan)
    v[ok] = land[ri[ok], ci[ok]]
    known = np.isfinite(v)
    return known & (np.nan_to_num(v, nan=0.0) >= 0.5), known


def _group(args):
    import rasterio
    from pyproj import Transformer
    from rasterio.windows import Window
    import v8_3_process_features as pf
    gid, g, land, T = args
    tr = Transformer.from_crs(UTM, CONED_CRS, always_xy=True)
    X, Y = tr.transform(g.x.values, g.y.values)
    arr = None
    for attempt in range(4):
        try:
            with rasterio.open("/vsicurl/" + pf.CONED_URL) as s:
                T6 = s.transform
                col = np.floor((X - T6.c) / T6.a).astype(int)
                row = np.floor((T6.f - Y) / -T6.e).astype(int)
                half = CELL_M // 2
                c0, c1, r0, r1 = col.min() - half, col.max() + half, row.min() - half, row.max() + half
                arr = s.read(1, window=Window(c0, r0, c1 - c0, r1 - r0), boundless=True, fill_value=np.nan)
            break
        except Exception as e:  # noqa: BLE001
            if attempt == 3:
                print("FAILED group", gid, repr(e)[:150], flush=True)
            time.sleep(5 * (attempt + 1))
    if arr is None:
        return pd.DataFrame({"key": g.key.values, "elev_land_median_m": np.nan, "n_land_px": 0, "n_valid_px": 0, "n_mask_known_px": 0, "read_error": 1})
    arr = np.where(np.isfinite(arr) & (arr > NODATA_LT) & (arr < 200), arr, np.nan)
    off = np.arange(CELL_M) - (CELL_M - 1) / 2.0
    rows = []
    for key, cx, cy, c, r in zip(g.key.values, g.x.values, g.y.values, col, row):
        w = arr[r - half - r0: r + half - r0, c - half - c0: c + half - c0]
        xs = cx + off[None, :] * np.ones((CELL_M, 1))
        ys = cy - off[:, None] * np.ones((1, CELL_M))
        lm, km = mosaic_land_mask(land, T, xs, ys)
        med, nl, nv, nk = land_median(w, lm, km)
        rows.append((key, med, nl, nv, nk, 0))
    return pd.DataFrame(rows, columns=["key", "elev_land_median_m", "n_land_px", "n_valid_px", "n_mask_known_px", "read_error"])


def cell_table() -> pd.DataFrame:
    o = pd.read_csv(ROOT / "data/external/v8_3_process/cell_process_features.csv", usecols=["cell", "basin", "ix", "iy", "cell_2km"])
    parts = [o]
    for b in EXTRA:
        c = pd.read_csv(ROOT / f"data/external/v8_3_extra_basins/{b}/cells.csv", usecols=["cell", "basin", "ix", "iy", "cell_2km"])
        parts.append(c)
    d = pd.concat(parts, ignore_index=True)
    d["x"], d["y"] = d.ix * CELL_M + CELL_M / 2, d.iy * CELL_M + CELL_M / 2
    d["key"] = d.basin + "|" + d.cell
    assert d.key.is_unique
    return d


def site_table() -> pd.DataFrame:
    from pyproj import Transformer
    t = pd.read_csv(ROOT / "data/external/v8_3_crms_b2/site_table.csv", usecols=["site", "lat", "lon"])
    x, y = Transformer.from_crs(4326, UTM, always_xy=True).transform(t.lon.values, t.lat.values)
    t["x"], t["y"] = x, y
    t["key"] = t.site
    return t


def run_groups(groups):
    res = []
    t0 = time.time()
    with ThreadPoolExecutor(N_JOBS) as ex:
        for i, df in enumerate(ex.map(_group, groups), 1):
            res.append(df)
            if i % 50 == 0:
                print(f"  {i}/{len(groups)} groups {(time.time() - t0) / 60:.1f} min", flush=True)
    return pd.concat(res, ignore_index=True)


def stage_elev():
    import rasterio
    CACHE.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    if not (OUT / "cell_land_elevation.csv.gz").exists():
        cells = cell_table()
        mos = {}
        for b in ORIG + EXTRA:
            with rasterio.open(mosaic_path(b)) as s:
                mos[b] = (s.read(1), s.transform)
        groups = [((b, k), g, *mos[b]) for (b, k), g in cells.groupby(["basin", "cell_2km"])]
        print("cells", len(cells), "groups", len(groups), flush=True)
        r = run_groups(groups)
        out = cells[["key", "cell", "basin"]].merge(r, on="key", validate="1:1")
        out = out.drop(columns="key")
        out.to_csv(OUT / "cell_land_elevation.csv.gz", index=False, float_format="%.5g")
        print("cells with land median", out.elev_land_median_m.notna().sum(), "with >= MIN_LAND_PX", (out.n_land_px >= MIN_LAND_PX).sum(), flush=True)

    sites = site_table()
    tifs = [mosaic_path(b) for b in ORIG + EXTRA] + sorted((ROOT / "data/raw/v8_3_site_features_cache").glob("land16_extra_*.tif"))
    sgroups, assigned = [], np.zeros(len(sites), bool)
    for p in tifs:
        with rasterio.open(p) as s:
            land, T, bd = s.read(1), s.transform, s.bounds
        # accept a mosaic when the whole 100 m window lies inside it and the site pixel is known
        inb = (sites.x > bd.left + 100) & (sites.x < bd.right - 100) & (sites.y > bd.bottom + 100) & (sites.y < bd.top - 100)
        lm, km = mosaic_land_mask(land, T, sites.x.values, sites.y.values)
        sel = inb.values & km & ~assigned
        if sel.any():
            ss = sites[sel].copy()
            ss["blk"] = (ss.x // 2000).astype(int).astype(str) + "_" + (ss.y // 2000).astype(int).astype(str)   # one small CoNED window per 2 km block
            for k, gg in ss.groupby("blk"):
                sgroups.append(((p.name, k), gg, land, T))
            assigned |= sel
    print("sites", len(sites), "with a NAIP 2010 mosaic", int(assigned.sum()), flush=True)
    rs = run_groups(sgroups)
    so = sites[["site", "lat", "lon"]].merge(rs.rename(columns={"key": "site"}), on="site", how="left")
    so["mask_available"] = so.site.isin(rs.key).astype(int)
    so.to_csv(OUT / "site_land_elevation.csv.gz", index=False, float_format="%.5g")
    print("sites with land median", so.elev_land_median_m.notna().sum(), "with >= MIN_LAND_PX", (so.n_land_px.fillna(0) >= MIN_LAND_PX).sum())


# ------------------------------------------------------------------ wave: tide-gated incident power
BINW, VMAX = 0.5, 40.0
NBIN = int(VMAX / BINW)
WINDOWS = {"w2010_2025": (2010, 2025), "w2010_2014": (2010, 2014)}   # LANDSAT / HIST rows use the earliest 5 available years (flagged)
GATE_DEPTH_M = 1.5          # open-water depth of the fetch-limited wave generation: identical to the PM-L ungated E2 power (DEPTHS[''])
MIN_VALID_FRAC = 0.90


def read_wl_hourly(gauge: str, years) -> pd.Series:
    """Hourly verified water level (m, datum MSL, GMT) of one gauge from the cached annual CSVs; NaN where missing."""
    parts = []
    for y in years:
        p = CACHE / "wl" / f"{gauge}_{y}.csv"
        if not p.exists():
            continue
        t = p.read_text()
        if t.startswith("Error") or "Date Time" not in t.splitlines()[0] or len(t.splitlines()) < 3:
            continue
        import io
        d = pd.read_csv(io.StringIO(t))
        d.columns = [c.strip() for c in d.columns]
        d["t"] = pd.to_datetime(d["Date Time"], format="%Y-%m-%d %H:%M", errors="coerce")
        d["wl"] = pd.to_numeric(d["Water Level"], errors="coerce")
        parts.append(d.dropna(subset=["t"]).set_index("t").wl)
    if not parts:
        return pd.Series(dtype=float)
    s = pd.concat(parts)
    return s[~s.index.duplicated()].sort_index()


def read_wind_hourly_pm4(station: str, years) -> pd.DataFrame:
    """Hourly mean speed (m/s) and vector-mean direction (deg from) from cached 6-min CSVs (same rules as
    v8_3_physical_features.read_wind_hourly: >= 5 valid 6-min records per hour)."""
    import io
    frames = []
    for y in years:
        for m in range(1, 13):
            p = CACHE / "wind" / f"{station}_{y}{m:02d}.csv"
            if not p.exists():
                continue
            t = p.read_text()
            if t.startswith("Error") or "Date Time" not in t.splitlines()[0]:
                continue
            frames.append(pd.read_csv(io.StringIO(t), skiprows=1, header=None, names=["t", "spd", "dir", "card", "gust", "fx", "fr"]))
    w = pd.concat(frames)
    w["t"] = pd.to_datetime(w.t, format="%Y-%m-%d %H:%M", errors="coerce")
    for c in ("spd", "dir"):
        w[c] = pd.to_numeric(w[c], errors="coerce")
    w = w.dropna(subset=["t", "spd", "dir"])
    w = w[(w.spd >= 0) & (w.spd < 80) & (w.dir >= 0) & (w.dir <= 360)]
    rad = np.deg2rad(w.dir.values)
    w["u"], w["v"] = -w.spd.values * np.sin(rad), -w.spd.values * np.cos(rad)
    h = w.set_index("t").resample("1h").agg({"spd": ["mean", "count"], "u": "mean", "v": "mean"})
    h.columns = ["spd", "n", "u", "v"]
    h = h[h.n >= 5]
    h["dir"] = (np.rad2deg(np.arctan2(-h.u, -h.v)) + 360) % 360
    return h[["spd", "dir"]]


def wind_class(spd, direction) -> np.ndarray:
    """Class index 0..16*NBIN-1 = sector*NBIN + speed bin (16 compass sectors, 0.5 m/s bins, identical to wind_tables)."""
    sec = (np.round(np.asarray(direction, float) / 22.5).astype(int)) % 16
    edges = np.arange(0, VMAX + BINW, BINW)
    b = np.clip(np.digitize(np.asarray(spd, float), edges) - 1, 0, NBIN - 1)
    return sec * NBIN + b


def class_onshore_power(fetch16: np.ndarray, normal_deg: np.ndarray, depth: float = GATE_DEPTH_M) -> np.ndarray:
    """(n, 16*NBIN) onshore-projected fetch-limited wave power (W/m) for each wind class at depth `depth`: Young & Verhagen (1996)
    Hs/Tp from the sector fetch, linear-theory energy flux, times max(cos(shore normal - wave source bearing), 0) (the E2 definition)."""
    import v8_3_physical_features as pf
    n = len(fetch16)
    ctr = (np.arange(0, VMAX, BINW) + BINW / 2)
    out = np.zeros((n, 16, NBIN))
    for s in range(16):
        F = fetch16[:, s][:, None] * np.ones((1, NBIN))
        U = np.ones((n, 1)) * ctr[None, :]
        Hs, Tp = pf.young_verhagen(U, F, depth)
        P = np.where(Hs > 0, pf.wave_power(Hs, Tp, depth), 0.0)
        w = np.maximum(np.cos(np.deg2rad(normal_deg - pf.BEAR[s])), 0.0)
        out[:, s, :] = P * w[:, None]
    return out.reshape(n, 16 * NBIN)


def gated_power(P_class: np.ndarray, zr_msl: np.ndarray, cls: np.ndarray, wl: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Tide-gated and ungated time-mean onshore wave power over the joint-valid hours.

    P_class (n, 16*NBIN); zr_msl (n,) platform elevation relative to MSL (m); cls (H,) wind class of each hour; wl (H,) water level
    relative to MSL (m) of the same hours.  Marani et al. (2011) power: an hour contributes only while wl > zr (water above the
    platform).  gated = sum_h P_class[cls_h] 1[wl_h > zr] / H;  ungated = sum_h P_class[cls_h] / H;  flooded fraction = mean 1[wl > zr]."""
    H = len(cls)
    gated = np.zeros(len(zr_msl))
    ung = np.zeros(len(zr_msl))
    order = np.argsort(cls, kind="stable")
    cs, ws = cls[order], wl[order]
    bounds = np.searchsorted(cs, np.arange(P_class.shape[1] + 1))
    for k in range(P_class.shape[1]):
        a, b = bounds[k], bounds[k + 1]
        if b == a:
            continue
        sw = np.sort(ws[a:b])
        n_gt = (b - a) - np.searchsorted(sw, zr_msl, side="right")
        gated += P_class[:, k] * n_gt
        ung += P_class[:, k] * (b - a)
    frac = (H - np.searchsorted(np.sort(wl), zr_msl, side="right")) / H
    return gated / H, ung / H, frac


def load_wave_cells() -> pd.DataFrame:
    """All erosion cells with fetch (16 sectors), shore normal, wind station, MHW, tidal range, lat/lon and the land-only elevation."""
    fcols = [f"fetch_{int(b * 10):04d}_m" for b in np.arange(16) * 22.5]
    parts = []
    ph = pd.read_csv(ROOT / "data/external/v8_3_physical/cell_physical_features.csv", usecols=["cell", "basin", "wind_station", "shore_normal_deg", *fcols])
    pr = pd.read_csv(ROOT / "data/external/v8_3_process/cell_process_features.csv", usecols=["cell", "lat", "lon", "elev_p90_m", "mhw_navd88_m", "mn_tidal_range_m"])
    parts.append(ph.merge(pr, on="cell", validate="1:1"))
    for b in EXTRA:
        ph = pd.read_csv(ROOT / f"data/external/v8_3_extra_basins/{b}/cell_physical_features.csv.gz", usecols=["cell", "basin", "wind_station", "shore_normal_deg", *fcols])
        pr = pd.read_csv(ROOT / f"data/external/v8_3_extra_basins/{b}/cell_process_features.csv.gz", usecols=["cell", "lat", "lon", "elev_p90_m", "mhw_navd88_m", "mn_tidal_range_m"])
        parts.append(ph.merge(pr, on="cell", validate="1:1"))
    d = pd.concat(parts, ignore_index=True)
    d["wind_station"] = d.wind_station.astype(str)
    el = pd.read_csv(OUT / "cell_land_elevation.csv.gz", dtype={"cell": str})
    d = d.merge(el[["cell", "basin", "elev_land_median_m", "n_land_px"]], on=["cell", "basin"], how="left", validate="1:1")
    d["elev_landonly_used_m"], d["elev_flag"] = select_platform_elevation(d.elev_land_median_m.to_numpy(), d.n_land_px.to_numpy(), d.elev_p90_m.to_numpy())
    return d


def select_platform_elevation(land_median, n_land, proxy):
    """Land-only platform elevation where >= MIN_LAND_PX valid land pixels exist, else the PM-L proxy; flag 0 = land-only, 1 = proxy fallback."""
    ok = np.isfinite(land_median) & (np.asarray(n_land, float) >= MIN_LAND_PX)
    return np.where(ok, land_median, proxy), np.where(ok, 0, 1)


def stage_wave():
    import json
    import v8_3_process_features as pf
    cells = load_wave_cells()
    st = json.loads(pf.STATIONS_JSON.read_text())["stations"]
    gauges = {s["id"]: (s["lat"], s["lng"]) for s in st if s["id"] in ("8761724", "8762075", "8764314", "8761305", "8764227", "8760721", "8760922")}
    fcols = [f"fetch_{int(b * 10):04d}_m" for b in np.arange(16) * 22.5]
    cells["zr_msl_m"] = cells.elev_landonly_used_m - (cells.mhw_navd88_m - cells.mn_tidal_range_m / 2.0)
    rows, diag = [], []
    for wname, (y0, y1) in WINDOWS.items():
        years = range(y0, y1 + 1)
        winds = {s: read_wind_hourly_pm4(s, years) for s in ("8761724", "8760922")}
        wls = {g: read_wl_hourly(g, years) for g in gauges}
        valid = {}
        nh = sum(366 * 24 if y % 4 == 0 else 365 * 24 for y in years)
        for g, s in wls.items():
            valid[g] = float(s.notna().sum()) / nh if len(s) else 0.0
        ok_g = [g for g in gauges if valid[g] >= MIN_VALID_FRAC]
        print(wname, "gauge valid fractions", {g: round(v, 3) for g, v in valid.items()}, "usable:", ok_g, flush=True)
        D = pf.haversine_km(cells.lat.values[:, None], cells.lon.values[:, None], np.array([gauges[g][0] for g in ok_g])[None, :], np.array([gauges[g][1] for g in ok_g])[None, :])
        cells["gauge"] = np.array(ok_g)[D.argmin(1)]
        cells["gauge_km"] = D.min(1)
        for (ws, g), sub in cells.groupby(["wind_station", "gauge"]):
            w = winds[ws].join(wls[g].rename("wl"), how="inner").dropna()
            cls = wind_class(w.spd.values, w.dir.values)
            for a in range(0, len(sub), 1500):
                ch = sub.iloc[a:a + 1500]
                Pc = class_onshore_power(ch[fcols].to_numpy(float), ch.shore_normal_deg.to_numpy(float))
                gp, up, fr = gated_power(Pc, ch.zr_msl_m.to_numpy(float), cls, w.wl.to_numpy(float))
                Pc8 = class_onshore_power(ch[fcols].to_numpy(float), ch.shore_normal_deg.to_numpy(float), depth=0.8)
                up8 = Pc8 @ (np.bincount(cls, minlength=Pc8.shape[1]) / len(cls))
                rows.append(pd.DataFrame({"cell": ch.cell.values, "basin": ch.basin.values, "window": wname, "wind_station": ws, "gauge": g,
                                          "gauge_km": ch.gauge_km.values, "zr_msl_m": ch.zr_msl_m.values, "elev_flag": ch.elev_flag.values,
                                          "p_onshore_ungated_hourly_w_m": up, "p_onshore_ungated_d08_w_m": up8, "p_onshore_gated_w_m": gp, "flooded_hours_frac": fr,
                                          "n_joint_hours": len(w)}))
            diag.append({"window": wname, "wind_station": ws, "gauge": g, "n_cells": len(sub), "n_joint_hours": len(w)})
            print("  ", wname, ws, g, len(sub), "cells", len(w), "joint hours", flush=True)
    out = pd.concat(rows, ignore_index=True)
    out.to_csv(OUT / "cell_gated_wave_power.csv.gz", index=False, float_format="%.6g")
    pd.DataFrame(diag).to_csv(OUT / "gated_wave_groups.csv", index=False)
    print(out.groupby("window")[["p_onshore_ungated_hourly_w_m", "p_onshore_gated_w_m", "flooded_hours_frac"]].describe().T.to_string())


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("elev", "all"):
        stage_elev()
    if which in ("wave", "all"):
        stage_wave()
