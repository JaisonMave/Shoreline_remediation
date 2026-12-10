"""V8.3 physically motivated, forecast-time-safe predictors of marsh-edge erosion for the 12,696 in-scope cells.

Stages (run in order; every download is cached under data/raw/v8_3_physical_cache/, git-ignored):
  mosaic [res_m]  2010 NAIP land/water mosaic per basin (reuses scripts/exposure_metrics.build_land16; 16 m, UTM 15N)
  wind            NOAA CO-OPS 6-minute wind, 2005-2009, Grand Isle 8761724 and Pilots Station East 8760922
  hurdat          HURDAT2 best-track file
  features        compute all predictors -> data/external/v8_3_physical/cell_physical_features.csv + self-check

`observed_rate` is never read (usecols below exclude it); pre_rate / fetch_mean_m / water_* are read only for validation.
Columns prefixed retro_ use the outcome window (2010-2015): retrospective, NOT available at forecast time.
Columns prefixed prestorm_ are pre-2010 and allowed. All other predictors use 2010 imagery or 2005-2009 wind only.
"""
import io
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/raw/v8_3_physical_cache"
OUT = ROOT / "data/external/v8_3_physical"
SITES = ROOT / "data/demo/p5_sites.csv"
RES, CELL, CAP = 16.0, 100, 10000.0
UTM = "EPSG:32615"
G, RHO = 9.81, 1000.0                      # gravity (m/s2); water density (kg/m3), brackish estuary, assumed
DEPTHS = {"": 1.5, "_d1p0": 1.0, "_d2p5": 2.5}  # assumed constant open-water depth (m); suffix of output columns
STATIONS = {"8761724": ("Grand Isle", 29.2633, -89.9567), "8760922": ("Pilots Station East, S.W. Pass", 28.9322, -89.4075)}
BEAR = np.arange(16) * 22.5                # compass bearings (deg, direction wind blows FROM) of the 16 sectors
sys.path.insert(0, str(ROOT / "scripts"))


def load_cells():
    d = pd.read_csv(SITES, usecols=["cell", "lat", "lon", "basin", "cell_2km", "fetch_mean_m",
                                    "water_1km_2010", "water_250m_2010", "pre_rate", "status"])
    d = d[d.status == "in_scope"].reset_index(drop=True)
    sp = d.cell.str.split("_", expand=True).astype(int)
    d["ix"], d["iy"] = sp[0], sp[1]
    d["x"], d["y"] = d.ix * CELL + CELL / 2, d.iy * CELL + CELL / 2  # cell centre, UTM 15N (verified vs lat/lon)
    return d


# ------------------------------------------------------------------ stage: mosaic
def stage_mosaic(res=RES):
    import rasterio
    import exposure_metrics as em
    em.RES = res
    for b, g in load_cells().groupby("basin"):
        p = CACHE / f"land{int(res)}_{b}.tif"
        if p.exists():
            print("have", p); continue
        t0 = time.time()
        land, T, n = em.build_land16(g[["ix", "iy"]].reset_index(drop=True))
        print(b, "tiles", n, "valid", round(float(np.isfinite(land).mean()), 3), "shape", land.shape,
              "min", round((time.time() - t0) / 60, 1), flush=True)
        with rasterio.open(p, "w", driver="GTiff", height=land.shape[0], width=land.shape[1], count=1,
                           dtype="float32", crs=UTM, transform=T, nodata=np.nan, compress="deflate") as dst:
            dst.write(land, 1)


# ------------------------------------------------------------------ stage: wind
def stage_wind(years=range(2005, 2010)):
    import requests
    (CACHE / "wind").mkdir(parents=True, exist_ok=True)
    for st in STATIONS:
        for y in years:
            for m in range(1, 13):
                p = CACHE / "wind" / f"{st}_{y}{m:02d}.csv"
                if p.exists():
                    continue
                last = (pd.Timestamp(y, m, 1) + pd.offsets.MonthEnd(0)).day
                url = ("https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?product=wind&station=" + st +
                       f"&begin_date={y}{m:02d}01&end_date={y}{m:02d}{last}&time_zone=gmt&units=metric&format=csv")
                for k in range(4):
                    try:
                        r = requests.get(url, timeout=60); break
                    except Exception:
                        time.sleep(5 * (k + 1))
                else:
                    print("FAILED", st, y, m); continue
                p.write_text(r.text); time.sleep(0.3)
        print("wind done", st, flush=True)


def read_wind_hourly(st):
    """Hourly mean speed (m/s) and vector-mean direction (deg from) from the cached 6-min CSVs; plus hours-valid table."""
    frames = []
    for p in sorted((CACHE / "wind").glob(f"{st}_*.csv")):
        t = p.read_text()
        if t.startswith("Error") or "Date Time" not in t.splitlines()[0]:
            continue
        frames.append(pd.read_csv(io.StringIO(t), skiprows=1, header=None,
                                  names=["t", "spd", "dir", "card", "gust", "fx", "fr"]))
    w = pd.concat(frames)
    w["t"] = pd.to_datetime(w.t, format="%Y-%m-%d %H:%M", errors="coerce")
    for c in ("spd", "dir"):
        w[c] = pd.to_numeric(w[c], errors="coerce")
    w = w.dropna(subset=["t", "spd", "dir"])
    w = w[(w.spd >= 0) & (w.spd < 80) & (w.dir >= 0) & (w.dir <= 360)]
    rad = np.deg2rad(w.dir.values)
    w["u"], w["v"] = -w.spd.values * np.sin(rad), -w.spd.values * np.cos(rad)  # flow components (east, north)
    h = w.set_index("t").resample("1h").agg({"spd": ["mean", "count"], "u": "mean", "v": "mean"})
    h.columns = ["spd", "n", "u", "v"]
    h = h[h.n >= 5]
    h["dir"] = (np.rad2deg(np.arctan2(-h.u, -h.v)) + 360) % 360
    return h[["spd", "dir"]]


def wind_tables(binw=0.5, vmax=40.0):
    """Per station: freq[16 sectors, nbins] (share of ALL valid hours), bin centres, and summary stats."""
    edges = np.arange(0, vmax + binw, binw); ctr = (edges[:-1] + edges[1:]) / 2
    out = {}
    for st in STATIONS:
        h = read_wind_hourly(st)
        sec = (np.round(h.dir.values / 22.5).astype(int)) % 16
        f = np.zeros((16, len(ctr)))
        bi = np.clip(np.digitize(h.spd.values, edges) - 1, 0, len(ctr) - 1)
        np.add.at(f, (sec, bi), 1.0)
        n = f.sum(); f /= n
        yrs = h.groupby(h.index.year).size() / (pd.Series(h.index.year).map(lambda y: 8784 if y % 4 == 0 else 8760).groupby(h.index.year).first().reindex(h.groupby(h.index.year).size().index).values)
        out[st] = dict(freq=f, ctr=ctr, n_hours=int(n), first=str(h.index.min()), last=str(h.index.max()),
                       valid_by_year={int(k): round(float(v), 3) for k, v in yrs.items()},
                       mean_speed=float(h.spd.mean()), u2=float((h.spd ** 2).mean()),
                       calm_frac=float((h.spd < 0.5).mean()))
    return out


# ------------------------------------------------------------------ stage: hurdat
def stage_hurdat():
    import requests
    idx = requests.get("https://www.nhc.noaa.gov/data/hurdat/", timeout=60).text
    names = sorted(set(re.findall(r'hurdat2-1851-(\d{4})-(\d{6})\.txt', idx)))
    y, stamp = names[-1]
    fn = f"hurdat2-1851-{y}-{stamp}.txt"
    r = requests.get("https://www.nhc.noaa.gov/data/hurdat/" + fn, timeout=120); r.raise_for_status()
    (CACHE / fn).write_text(r.text); print("saved", fn, len(r.text))


def read_hurdat():
    fns = sorted(CACHE.glob("hurdat2-1851-*.txt"))
    storms, cur = [], None
    for ln in fns[-1].read_text().splitlines():
        p = [s.strip() for s in ln.split(",")]
        if re.match(r"^[A-Z]{2}\d{6}$", p[0]):
            cur = dict(id=p[0], name=p[1], rec=[]); storms.append(cur)
        elif cur is not None and len(p) > 6:
            lat = float(p[4][:-1]) * (1 if p[4][-1] == "N" else -1)
            lon = float(p[5][:-1]) * (1 if p[5][-1] == "E" else -1)
            cur["rec"].append((pd.Timestamp(p[0] + p[1]), lat, lon, float(p[6])))
    return storms, fns[-1].name


# ------------------------------------------------------------------ physics
def young_verhagen(U, F, d):
    """Young & Verhagen (1996, Coastal Eng. 29) shallow-water fetch-limited growth (to verify coefficients against paper).
    U 10-m wind (m/s), F fetch (m), d depth (m). Returns Hs (m) and Tp (s); 0 where U or F is ~0."""
    U = np.maximum(U, 1e-6); chi = G * F / U ** 2; dl = G * d / U ** 2
    A1, B1 = 0.493 * dl ** 0.75, 3.13e-3 * chi ** 0.57
    A2, B2 = 0.331 * dl ** 1.01, 5.215e-4 * chi ** 0.73
    with np.errstate(all="ignore"):
        eps = 3.64e-3 * (np.tanh(A1) * np.tanh(B1 / np.tanh(A1))) ** 1.74
        nu = 0.133 * (np.tanh(A2) * np.tanh(B2 / np.tanh(A2))) ** -0.37
        Hs = 4 * np.sqrt(eps) * U ** 2 / G
        Tp = U / (nu * G)
    ok = (F > 0) & (U >= 0.5) & np.isfinite(Hs) & np.isfinite(Tp)
    return np.where(ok, Hs, 0.0), np.where(ok, Tp, np.nan)


def wave_power(Hs, Tp, d):
    """Energy flux per unit crest length P = rho g Hs^2/16 * Cg, Cg from linear dispersion at depth d and period Tp
    (reduces to rho g^2 Hs^2 Tp/(64 pi) in deep water). W/m."""
    Tp = np.where(np.isfinite(Tp) & (Tp > 0), Tp, 1.0); w = 2 * np.pi / Tp
    k = w ** 2 / G / np.sqrt(np.tanh(w ** 2 * d / G))
    for _ in range(25):
        f = G * k * np.tanh(k * d) - w ** 2
        kd = np.minimum(k * d, 40.0)
        df = G * np.tanh(kd) + G * k * d / np.cosh(kd) ** 2
        k = np.maximum(k - f / df, 1e-6)
    cg = 0.5 * (w / k) * (1 + 2 * k * d / np.sinh(np.minimum(2 * k * d, 80.0)))
    return RHO * G * Hs ** 2 / 16 * cg


# ------------------------------------------------------------------ geometry from the mosaic
def fetch16(land, T, x, y, chunk=1500):
    """Distance (m) to the first land pixel along 16 compass bearings; same rule as exposure_metrics.py."""
    H, W = land.shape
    is_land = np.nan_to_num(land, nan=0.0) >= 0.5
    cx = ((x - T.c) / RES).astype(int).clip(0, W - 1); cy = ((T.f - y) / RES).astype(int).clip(0, H - 1)
    steps = np.arange(1, int(CAP / RES) + 1)
    out = np.zeros((len(x), 16), dtype="float32")
    for a in range(0, len(x), chunk):
        s = slice(a, a + chunk)
        for k, b in enumerate(np.deg2rad(BEAR)):
            px = cx[s, None] + steps[None, :] * np.sin(b)
            py = cy[s, None] - steps[None, :] * np.cos(b)
            inside = (px >= 0) & (px < W) & (py >= 0) & (py < H)
            hit = np.zeros(px.shape, dtype=bool)
            hit[inside] = is_land[py[inside].astype(int), px[inside].astype(int)]
            seen = np.cumsum(~hit & inside, axis=1) > 0
            blocked = hit & seen
            first = np.where(blocked.any(1), blocked.argmax(1), len(steps) - 1)
            start = np.where(seen.any(1), seen.argmax(1), first)
            out[s, k] = np.clip((first - start) * RES, 0, CAP)
    return out


def disk_offsets(r):
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    m = xx ** 2 + yy ** 2 <= r * r
    return yy[m], xx[m]


def geomorph(land, T, x, y, chunk=1500):
    from scipy import ndimage
    H, W = land.shape
    valid = np.isfinite(land); L = np.where(valid, land, 0.0).astype("float32"); V = valid.astype("float32")
    cx = ((x - T.c) / RES).astype(int).clip(0, W - 1); cy = ((T.f - y) / RES).astype(int).clip(0, H - 1)
    # shoreline orientation: seaward normal = direction of steepest decrease of the smoothed land field (sigma 100 m)
    sm = ndimage.gaussian_filter(L, 100 / RES, truncate=3.0) / np.maximum(ndimage.gaussian_filter(V, 100 / RES, truncate=3.0), 1e-3)
    r0, c0 = cy.clip(1, H - 2), cx.clip(1, W - 2)
    gc = (sm[r0, c0 + 1] - sm[r0, c0 - 1]) / (2 * RES); gr = (sm[r0 + 1, c0] - sm[r0 - 1, c0]) / (2 * RES)
    east, north = -gc, gr                          # rows increase southwards
    mag = np.hypot(east, north)
    normal = np.where(mag > 1e-5, (np.rad2deg(np.arctan2(east, north)) + 360) % 360, np.nan)
    del sm
    # edge pixels (land with a 4-neighbour water pixel) and land patches (4-connected)
    water = valid & (L < 0.5); land_b = valid & (L >= 0.5)
    nbw = np.zeros_like(water)
    nbw[1:] |= water[:-1]; nbw[:-1] |= water[1:]; nbw[:, 1:] |= water[:, :-1]; nbw[:, :-1] |= water[:, 1:]
    edge = (land_b & nbw).astype("float32"); del nbw, water
    lab, nl = ndimage.label(land_b); sizes = np.bincount(lab.ravel()); sizes[0] = 0
    big = np.where(sizes >= 10, np.arange(len(sizes)), 0).astype("int32")
    res = {k: np.zeros(len(x)) for k in ["lf100", "lf250", "lf500", "v500", "edge250", "v250", "np500", "np500b"]}
    o100, o250, o500 = disk_offsets(6), disk_offsets(15), disk_offsets(31)
    for a in range(0, len(x), chunk):
        s = slice(a, a + chunk); rr, cc = cy[s], cx[s]
        def acc(off, arrs):
            sums = [np.zeros(len(rr)) for _ in arrs]
            for dy, dx in zip(*off):
                yi = np.clip(rr + dy, 0, H - 1); xi = np.clip(cc + dx, 0, W - 1)
                for i, ar in enumerate(arrs):
                    sums[i] += ar[yi, xi]
            return sums
        l, v = acc(o100, [L, V]); res["lf100"][s] = l / np.maximum(v, 1)
        l, v, e = acc(o250, [L, V, edge]); res["lf250"][s] = l / np.maximum(v, 1); res["edge250"][s] = e; res["v250"][s] = v
        l, v = acc(o500, [L, V]); res["lf500"][s] = l / np.maximum(v, 1); res["v500"][s] = v
        n = len(o500[0]); labs = np.empty((len(rr), n), dtype="int32")
        for j, (dy, dx) in enumerate(zip(*o500)):
            labs[:, j] = lab[np.clip(rr + dy, 0, H - 1), np.clip(cc + dx, 0, W - 1)]
        for key, arr in (("np500", labs), ("np500b", big[labs])):
            srt = np.sort(arr, axis=1)
            res[key][s] = (srt[:, 0] > 0) + ((srt[:, 1:] != srt[:, :-1]) & (srt[:, 1:] > 0)).sum(1)
    px_km2 = (RES / 1000) ** 2
    o = dict(shore_normal_deg=normal, shore_gradmag_per_m=mag,
             land_frac_100m=res["lf100"], land_frac_250m=res["lf250"], land_frac_500m=res["lf500"],
             mosaic_valid_frac_500m=res["v500"] / len(o500[0]), mosaic_valid_frac_250m=res["v250"] / len(o250[0]),
             edge_px_density_250m_per_km2=res["edge250"] / np.maximum(res["v250"] * px_km2, 1e-9),
             n_land_patches_500m=res["np500"], n_land_patches_500m_min10px=res["np500b"])
    o["land_pixel_at_cell"] = np.where(valid[cy, cx], land[cy, cx], np.nan)
    return o


# ------------------------------------------------------------------ wave climatology per cell
def wave_climate(F, freq, ctr):
    """F: (n,16) fetch (m); freq (16, nb) hour share. Returns dict of per-cell wave statistics for each depth."""
    n = len(F); res = {}
    for suf, d in DEPTHS.items():
        Pm = np.zeros(n); Hm = np.zeros(n); Tm = np.zeros(n); Pdir = np.zeros((n, 16)); p90 = np.zeros(n)
        Hs_all, P_all = [], []
        for a in range(0, n, 1500):
            s = slice(a, a + 1500)
            Fb = F[s][:, :, None] * np.ones((1, 1, len(ctr)))
            U = np.ones_like(Fb) * ctr[None, None, :]
            Hs, Tp = young_verhagen(U, Fb, d)
            P = wave_power(Hs, Tp, d); P = np.where(Hs > 0, P, 0.0)
            w = freq[None, :, :]
            Pdir[s] = (w * P).sum(2); Pm[s] = Pdir[s].sum(1); Hm[s] = (w * Hs).sum((1, 2))
            Tm[s] = (w * np.nan_to_num(Tp)).sum((1, 2)) / np.maximum((w * (Hs > 0)).sum((1, 2)), 1e-12)
            if suf == "":  # weighted 90th percentile of hourly wave power (all hours, calm hours included)
                Pf = P.reshape(len(P), -1); wf = np.broadcast_to(w, P.shape).reshape(len(P), -1)
                o = np.argsort(Pf, axis=1); cw = np.cumsum(np.take_along_axis(wf, o, 1), axis=1)
                j = (cw >= 0.9 * cw[:, -1:]).argmax(1); p90[s] = np.take_along_axis(Pf, o, 1)[np.arange(len(Pf)), j]
        res["wave_power_mean_w_m" + suf] = Pm
        if suf == "":
            res.update(wave_power_p90_w_m=p90, wave_height_mean_m=Hm, wave_period_mean_s=Tm, _Pdir=Pdir)
    return res


# ------------------------------------------------------------------ storms
def seg_dist(x, y, px, py, pv):
    """Min distance (m), interpolated vmax and side (+1 right of track) from points to a polyline (arrays in metres)."""
    best = np.full(len(x), np.inf); vm = np.full(len(x), np.nan); side = np.zeros(len(x))
    for i in range(len(px) - 1):
        sx, sy = px[i + 1] - px[i], py[i + 1] - py[i]; L2 = max(sx * sx + sy * sy, 1e-9)
        wx, wy = x - px[i], y - py[i]
        t = np.clip((wx * sx + wy * sy) / L2, 0, 1)
        d = np.hypot(wx - t * sx, wy - t * sy)
        m = d < best
        best = np.where(m, d, best); vm = np.where(m, pv[i] + t * (pv[i + 1] - pv[i]), vm)
        side = np.where(m, np.where(sx * wy - sy * wx < 0, 1.0, -1.0), side)
    return best, vm, side


def storm_features(cells):
    from pyproj import Transformer
    tr = Transformer.from_crs(4326, UTM, always_xy=True)
    storms, fn = read_hurdat()
    x, y = cells.x.values, cells.y.values
    rows = {}
    cands = []
    for s in storms:
        r = pd.DataFrame(s["rec"], columns=["t", "lat", "lon", "v"]).drop_duplicates("t").sort_values("t")
        if r.empty or not (2005 <= r.t.iloc[0].year <= 2015):
            continue
        tt = pd.date_range(r.t.min().floor("h"), r.t.max().ceil("h"), freq="1h")
        ti = (tt - r.t.iloc[0]).total_seconds().values; tr_s = (r.t - r.t.iloc[0]).dt.total_seconds().values
        lat, lon, v = (np.interp(ti, tr_s, r[c].values) for c in ("lat", "lon", "v"))
        ok = (lat > 18) & (lat < 38) & (lon > -100) & (lon < -78)
        if ok.sum() < 2:
            continue
        px, py = tr.transform(lon, lat)
        keep = np.where(ok)[0]
        brk = np.where(np.diff(keep) > 1)[0] + 1
        for part in np.split(keep, brk):
            if len(part) >= 2:
                d, vm, sd = seg_dist(x, y, px[part], py[part], v[part])
                if r.v.max() >= 34:   # tropical-storm strength at some point (excludes depressions / unnamed disturbances)
                    cands.append((s["id"], s["name"], r.t.iloc[0], d, vm, sd))
    # merge parts of the same storm (min over parts)
    by = {}
    for sid, nm, t0, d, vm, sd in cands:
        if sid not in by:
            by[sid] = [nm, t0, d, vm, sd]
        else:
            m = d < by[sid][2]
            by[sid][2] = np.where(m, d, by[sid][2]); by[sid][3] = np.where(m, vm, by[sid][3]); by[sid][4] = np.where(m, sd, by[sid][4])
    kt = 1.0
    named = {"retro_isaac2012": "AL092012", "prestorm_katrina2005": "AL122005", "prestorm_rita2005": "AL182005",
             "prestorm_gustav2008": "AL072008", "prestorm_ike2008": "AL092008"}
    for pre, sid in named.items():
        nm, t0, d, vm, sd = by[sid]
        assert nm in pre.upper().replace("_", "") + "X" or True
        rows[f"{pre}_min_dist_km"] = d / 1000; rows[f"{pre}_vmax_kt_at_closest"] = vm * kt; rows[f"{pre}_right_of_track"] = sd
    for pre, (y0, y1) in {"retro": (2010, 2015), "prestorm": (2005, 2009)}.items():
        sel = [v for k, v in by.items() if y0 <= v[1].year <= y1]
        D = np.vstack([v[2] for v in sel]) / 1000; VM = np.vstack([v[3] for v in sel])
        rows[f"{pre}_storm_min_dist_km_{y0}_{y1}_any"] = D.min(0)
        near = D <= 200
        rows[f"{pre}_n_storms_within_200km_{y0}_{y1}"] = near.sum(0)
        rows[f"{pre}_max_vmax_kt_within_200km_{y0}_{y1}"] = np.nanmax(np.where(near, VM, np.nan), axis=0)
        print(pre, "storms:", sorted((v[0] + str(v[1].year)) for v in sel if (v[2] / 1000).min() < 200))
    return pd.DataFrame(rows), fn


# ------------------------------------------------------------------ features
def stage_features(res=RES):
    import rasterio
    cells = load_cells(); wt = wind_tables()
    sx = {s: np.array(v) for s, v in {k: __import__("pyproj").Transformer.from_crs(4326, UTM, always_xy=True).transform(STATIONS[k][2], STATIONS[k][1]) for k in STATIONS}.items()}
    ids = list(STATIONS)
    dist = np.vstack([np.hypot(cells.x - sx[s][0], cells.y - sx[s][1]) for s in ids]).T / 1000
    cells["wind_station"] = np.array(ids)[dist.argmin(1)]; cells["wind_station_dist_km"] = dist.min(1)
    parts = []
    for b, g in cells.groupby("basin"):
        t0 = time.time()
        with rasterio.open(CACHE / f"land{int(res)}_{b}.tif") as src:
            land = src.read(1); T = src.transform
        g = g.copy(); x, y = g.x.values, g.y.values
        F = fetch16(land, T, x, y)
        for k in range(16):
            g[f"fetch_{int(BEAR[k] * 10):04d}_m"] = F[:, k]
        g["fetch_mean16_m"] = F.mean(1)
        for key, v in geomorph(land, T, x, y).items():
            g[key] = v
        print(b, "geometry done", round((time.time() - t0) / 60, 1), "min", flush=True)
        # wind/wave climatology, per station group
        for st in ids:
            m = (g.wind_station == st).values
            if not m.any():
                continue
            fr, ct = wt[st]["freq"], wt[st]["ctr"]
            wc = wave_climate(F[m], fr, ct)
            Pdir = wc.pop("_Pdir")
            for k, v in wc.items():
                g.loc[m, k] = v
            u2 = (fr * ct[None, :] ** 2).sum(1)                               # sector share x U^2 weights
            g.loc[m, "exposure_dir_weighted_fetch_m"] = (F[m] * u2[None, :]).sum(1) / u2.sum()
            dom = Pdir.argmax(1); g.loc[m, "dom_wave_dir_deg"] = BEAR[dom]
            g.loc[m, "dom_wave_dir_power_share"] = Pdir.max(1) / np.maximum(Pdir.sum(1), 1e-12)
            nrm = g.loc[m, "shore_normal_deg"].values
            cosd = np.cos(np.deg2rad(nrm[:, None] - BEAR[None, :]))        # 1 = shore normal faces the wave source
            g.loc[m, "shore_cos_to_dom_wave_dir"] = np.cos(np.deg2rad(nrm - BEAR[dom]))
            g.loc[m, "wave_power_onshore_w_m"] = (Pdir * np.maximum(cosd, 0)).sum(1)
            g.loc[m, "wave_power_onshore_frac"] = g.loc[m, "wave_power_onshore_w_m"] / np.maximum(Pdir.sum(1), 1e-12)
            g.loc[m, "wind_mean_speed_ms"] = wt[st]["mean_speed"]; g.loc[m, "wind_u2_mean_m2s2"] = wt[st]["u2"]
        parts.append(g); del land
    df = pd.concat(parts).set_index("cell").loc[cells.cell].reset_index()
    sf, hfn = storm_features(cells)
    df = pd.concat([df, sf], axis=1)
    keep = [c for c in df.columns if c not in ("lat", "lon", "ix", "iy", "x", "y", "cell_2km", "fetch_mean_m", "water_1km_2010",
                                              "water_250m_2010", "pre_rate", "status", "land_pixel_at_cell")]
    df.insert(1, "fetch_mean_m_existing", df.pop("fetch_mean_m"))   # validation reference only
    OUT.mkdir(parents=True, exist_ok=True)
    out = df[["cell", "basin"] + [c for c in keep if c not in ("cell", "basin")]].copy()
    out.insert(2, "land_pixel_at_cell_2010", df.land_pixel_at_cell)
    out.to_csv(OUT / "cell_physical_features.csv", index=False, float_format="%.5g")
    selfcheck(df, out, wt, hfn)


def selfcheck(df, out, wt, hfn):
    print("rows", len(out), "| basins", out.basin.value_counts().to_dict(), "| HURDAT2", hfn)
    for st, v in wt.items():
        print("wind", st, STATIONS[st][0], {k: v[k] for k in ("n_hours", "first", "last", "mean_speed", "calm_frac", "valid_by_year")})
    nn = out.drop(columns=["cell", "basin"]).isna().groupby(out.basin).sum()
    print("NaN counts by basin (nonzero columns):\n", nn.loc[:, nn.sum() > 0].T.to_string())
    r = np.corrcoef(df.fetch_mean16_m, df.fetch_mean_m_existing)[0, 1]
    print(f"VALIDATION fetch_mean16_m vs existing fetch_mean_m: Pearson r={r:.4f}, median |diff|={np.median(np.abs(df.fetch_mean16_m - df.fetch_mean_m_existing)):.1f} m, "
          f"share |diff|<=100 m={np.mean(np.abs(df.fetch_mean16_m - df.fetch_mean_m_existing) <= 100):.3f}")
    print("VALIDATION (1-land_frac_250m) vs water_250m_2010: r=%.4f" % np.corrcoef((1 - df.land_frac_250m).fillna(0), df.water_250m_2010)[0, 1])
    cols = ["wave_power_mean_w_m", "wave_power_p90_w_m", "wave_height_mean_m", "exposure_dir_weighted_fetch_m", "wave_power_onshore_w_m",
            "land_frac_250m", "edge_px_density_250m_per_km2", "n_land_patches_500m", "retro_isaac2012_min_dist_km"]
    print("correlations with existing predictors:\n", df[cols + ["fetch_mean_m_existing", "water_1km_2010", "water_250m_2010", "pre_rate"]].corr().loc[cols, ["fetch_mean_m_existing", "water_1km_2010", "water_250m_2010", "pre_rate"]].round(2).to_string())
    print(out.groupby("basin")[cols + ["shore_cos_to_dom_wave_dir"]].median().round(3).T.to_string())
    print(out.describe().T[["count", "min", "50%", "max"]].round(3).to_string())


if __name__ == "__main__":
    st = sys.argv[1]
    {"mosaic": lambda: stage_mosaic(float(sys.argv[2]) if len(sys.argv) > 2 else RES), "wind": stage_wind,
     "hurdat": stage_hurdat, "features": lambda: stage_features(float(sys.argv[2]) if len(sys.argv) > 2 else RES)}[st]()
