"""V8.3 X-LT5 pre-2010 land-loss history predictors (HIST) for the 12,696 P-BENCH cells.

FEATURE CONSTRUCTION ONLY. No retreat outcome (observed_rate, T3, LT, pre_rate ...) is read or computed here.

Source: USGS SIM 3381 data release "Land area in coastal Louisiana (1932 to 2016) - land area spatial data -
multi-date composites for specific years" (Couvillion 2018), one 30 m GeoTIFF per circa-year (UTM 15N, EPSG:32615;
1 = land, 2 = water, 0 = outside coverage). Only the per-year items dated <= 2009 are ever downloaded, so the
2010-2016 composites are never touched. Each composite lists its Landsat TM scene dates in its FGDC metadata;
`check_pre2010()` rejects any period whose title year or any scene date falls on/after 2010-01-01
(the 2010 NAIP flight is the forecast origin).

Grid convention (as scripts/v8_3_physical_features.py): 100 m cells in UTM 15N, ix/iy index the 100 m grid,
cell centre = (ix*100+50, iy*100+50). Per-cell land fraction = mean of a 5x5 nearest-neighbour supersample (20 m
spacing) of the 30 m classification inside the 100 m cell. Neighbourhoods are discs on the 100 m grid
(centre-to-centre distance <= radius) and use ALL grid cells of the window, not only P-BENCH cells.

Stages: download | features   (default: both). Cache: data/raw/v8_3_history_cache/ (git-ignored).
"""
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/raw/v8_3_history_cache"
OUT = ROOT / "data/external/v8_3_history"
CELLS = ROOT / "data/external/v8_3_crms_features/cell_crms_features.csv"
CELL, PX = 100.0, 30.0
SUB = 5                                   # supersample per 100 m cell side (20 m spacing)
CUTOFF = pd.Timestamp("2010-01-01")       # nothing on/after this date may be used (2010 NAIP flight)
LAST_YEAR = 2009
LAND, WATER = 1, 2
RADII = {"250m": 250.0, "500m": 500.0, "1km": 1000.0}
DIST_CAP_M = 10000.0                      # distance right-censor (window margin is larger)
MARGIN_PX = int(12000 / PX)               # 30 m window margin around the cells (distance transform)
PAD_CELLS = 15                            # 100 m window margin (>= 10 cells for the 1 km disc)
MIN_YEARS = 6
SOURCE_TAG = "USGS_SIM3381_Couvillion2018_circa_land_water_30m"
SB = "https://www.sciencebase.gov/catalog/item/"
# ScienceBase item ids of the per-year "Circa YYYY Land Area in Coastal Louisiana" items (parent 5be09ce7e4b0b3fc5cf33e55)
ITEMS = {1985: "5be09fc8e4b0b3fc5cf33e7d", 1988: "5be09fdce4b0b3fc5cf33e82", 1990: "5be09fefe4b0b3fc5cf33e85",
         1995: "5be0a00ae4b0b3fc5cf33e87", 1998: "5be0a01fe4b0b3fc5cf33e8a", 1999: "5be0a02fe4b0b3fc5cf33e8d",
         2002: "5be0a049e4b0b3fc5cf33e90", 2004: "5be0a0a2e4b0b3fc5cf33e96", 2006: "5be0a0fce4b0b3fc5cf33e9b",
         2008: "5be0a115e4b0b3fc5cf33e9e", 2009: "5be0a15ee4b0b3fc5cf33ea2"}


# ------------------------------------------------------------------ leakage guard
def scene_dates(xml_text):
    """All <caldate> values (YYYYMMDD) in an FGDC metadata document."""
    return sorted(set(re.findall(r"<caldate>(\d{8})</caldate>", xml_text)))


def check_pre2010(year, caldates):
    """Return (ok, reason). A period is usable only if its nominal year and every scene date precede 2010-01-01."""
    if int(year) > LAST_YEAR:
        return False, f"nominal year {year} > {LAST_YEAR}"
    bad = [d for d in caldates if pd.Timestamp(d) >= CUTOFF]
    if bad:
        return False, f"scene date(s) on/after 2010-01-01: {bad}"
    return True, "ok"


def select_pre2010(periods):
    """periods: {year: [caldate strings]} -> sorted list of usable years (others rejected)."""
    return sorted(y for y, cd in periods.items() if check_pre2010(y, cd)[0])


# ------------------------------------------------------------------ numerics
def ols_slope(years, F, min_years=MIN_YEARS):
    """OLS slope of F (..., n_years) against `years` per element, ignoring NaN; NaN if fewer than min_years valid."""
    t = np.asarray(years, dtype="float64")
    F = np.asarray(F, dtype="float64")
    m = np.isfinite(F)
    n = m.sum(-1)
    tm = np.where(m, t, 0.0)
    st = tm.sum(-1)
    Fz = np.where(m, F, 0.0)
    sf = Fz.sum(-1)
    stt = (tm * tm).sum(-1)
    stf = (tm * Fz).sum(-1)
    with np.errstate(invalid="ignore", divide="ignore"):
        den = n * stt - st * st
        sl = (n * stf - st * sf) / den
    return np.where((n >= min_years) & (den > 0), sl, np.nan)


def disc_kernel(radius_m, cell=CELL):
    r = int(np.floor(radius_m / cell))
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    return ((xx ** 2 + yy ** 2) * cell ** 2 <= radius_m ** 2 + 1e-9).astype("float32")


def loss_year_stack(stack, years, min_water_run=2, min_land=2):
    """stack (n_years, H, W) of codes 1 land / 2 water / 0 none. Returns uint16 loss year (0 = no loss).
    A pixel is a CONFIRMED loss if it is water in the last `min_water_run` surveys (trailing water run) and was land in
    at least `min_land` earlier surveys. Loss year = first survey of the trailing water run (an upper bound on the
    conversion year; the real change lies between the previous survey and it). The confirmation rules suppress the
    single-scene water-level/tide flicker typical of marsh-edge Landsat classifications."""
    years = np.asarray(years)
    n = stack.shape[0]
    water = stack == WATER
    run = np.zeros(stack.shape[1:], dtype="int16")
    alive = np.ones(stack.shape[1:], dtype=bool)
    for k in range(n - 1, -1, -1):
        alive &= water[k]
        run += alive
    n_land = (stack == LAND).sum(0)
    ok = (run >= min_water_run) & (n_land >= min_land) & (run < n)
    ly = np.zeros(stack.shape[1:], dtype="uint16")
    ly[ok] = years[(n - run)[ok].astype(int)]
    return ly


def distance_to_mask_m(mask, pixel=PX, cap=DIST_CAP_M):
    """Euclidean distance (m) from every pixel centre to the nearest True pixel centre, capped at `cap`.
    A True pixel has distance 0; if the mask is empty everything is `cap` (right-censored)."""
    from scipy import ndimage
    if not mask.any():
        return np.full(mask.shape, cap, dtype="float32")
    d = ndimage.distance_transform_edt(~mask, sampling=pixel)
    return np.minimum(d, cap).astype("float32")


def supersample_index(origin, n_cells, cell, edge0, pixel, size, flip=False, sub=SUB):
    """1-D raster indices for the sub*n_cells supersample points. origin = coordinate of the first cell's lower edge;
    edge0 = raster coordinate of index 0 (left edge, or top edge when flip=True)."""
    off = (np.arange(sub) + 0.5) * cell / sub
    c = origin + np.arange(n_cells)[:, None] * cell + off[None, :]
    idx = np.floor(((edge0 - c) if flip else (c - edge0)) / pixel).astype(int)
    return idx.ravel()


def block_reduce(a, n_cells, m_cells, sub=SUB, how="mean"):
    r = a.reshape(n_cells, sub, m_cells, sub)
    return r.mean((1, 3)) if how == "mean" else r.max((1, 3))


def neighbourhood_mean(num, den, kernel, min_cover):
    """sum(num)/sum(den) over the kernel; NaN when sum(den) < min_cover * kernel.sum()."""
    from scipy import ndimage
    n = ndimage.correlate(num.astype("float32"), kernel, mode="constant", cval=0.0)
    d = ndimage.correlate(den.astype("float32"), kernel, mode="constant", cval=0.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        out = np.where(d >= min_cover * kernel.sum(), n / d, np.nan)
    return out.astype("float32")


# ------------------------------------------------------------------ cells
def load_cells():
    d = pd.read_csv(CELLS, usecols=["cell", "basin", "cell_2km", "lat", "lon"])
    sp = d.cell.str.split("_", expand=True).astype(int)
    d["ix"], d["iy"] = sp[0], sp[1]
    return d[["cell", "basin", "ix", "iy", "cell_2km", "lat", "lon"]]


# ------------------------------------------------------------------ stage: download
def stage_download():
    import requests
    CACHE.mkdir(parents=True, exist_ok=True)
    man = {}
    for y, i in sorted(ITEMS.items()):
        if y > LAST_YEAR:
            raise RuntimeError("refusing to download a post-2009 period")
        meta = requests.get(f"{SB}{i}?format=json", timeout=60).json()
        assert str(y) in meta["title"], meta["title"]
        files = {f["name"]: f for f in meta["facets"][0]["files"]}
        tif = next(f for n, f in files.items() if n.endswith(".tif"))
        xml = next(f for n, f in files.items() if n.endswith(".tif.xml"))
        px = CACHE / f"{y}_lw.xml"
        if not px.exists():
            px.write_bytes(requests.get(xml["url"], timeout=120).content)
        ok, why = check_pre2010(y, scene_dates(px.read_text(errors="ignore")))
        if not ok:
            raise RuntimeError(f"{y}: {why}")
        pt = CACHE / f"{y}_lw.tif"
        if not pt.exists():
            pt.write_bytes(requests.get(tif["url"], timeout=600).content)
        man[y] = dict(item=i, url=SB + i, title=meta["title"], tif=tif["name"], bytes=tif["size"],
                      scene_dates=scene_dates(px.read_text(errors="ignore")), citation=meta.get("citation"))
        print("have", y, man[y]["scene_dates"], flush=True)
    (CACHE / "manifest.json").write_text(json.dumps(man, indent=1))


# ------------------------------------------------------------------ stage: features
def stage_features():
    import rasterio
    t0 = time.time()
    cells = load_cells()
    periods = {}
    for y in ITEMS:
        periods[y] = scene_dates((CACHE / f"{y}_lw.xml").read_text(errors="ignore"))
    years = select_pre2010(periods)
    assert years == sorted(ITEMS), f"period rejected by the pre-2010 filter: {set(ITEMS) - set(years)}"
    print("years used:", years)

    ix0, ix1 = int(cells.ix.min()) - PAD_CELLS, int(cells.ix.max()) + PAD_CELLS
    iy0, iy1 = int(cells.iy.min()) - PAD_CELLS, int(cells.iy.max()) + PAD_CELLS
    NX, NY = ix1 - ix0 + 1, iy1 - iy0 + 1
    # 30 m window with margin
    with rasterio.open(CACHE / f"{years[0]}_lw.tif") as r0:
        T = r0.transform
        left, top, H0, W0 = T.c, T.f, r0.height, r0.width
        assert abs(T.a - PX) < 1e-6 and abs(T.e + PX) < 1e-6
    xmin, xmax = ix0 * CELL, (ix1 + 1) * CELL
    ymin, ymax = iy0 * CELL, (iy1 + 1) * CELL
    c0 = max(int(np.floor((xmin - left) / PX)) - MARGIN_PX, 0)
    c1 = min(int(np.ceil((xmax - left) / PX)) + MARGIN_PX, W0)
    r0_ = max(int(np.floor((top - ymax) / PX)) - MARGIN_PX, 0)
    r1_ = min(int(np.ceil((top - ymin) / PX)) + MARGIN_PX, H0)
    win = rasterio.windows.Window(c0, r0_, c1 - c0, r1_ - r0_)
    stack = np.zeros((len(years), r1_ - r0_, c1 - c0), dtype="uint8")
    for k, y in enumerate(years):
        with rasterio.open(CACHE / f"{y}_lw.tif") as r:
            assert r.transform.c == left and r.transform.f == top
            stack[k] = r.read(1, window=win)
    print("30 m window", stack.shape, "cells window", NY, NX, flush=True)
    wl, wt = left + c0 * PX, top - r0_ * PX             # window origin (left, top) in UTM

    # supersample indices into the window
    cols = supersample_index(ix0 * CELL, NX, CELL, wl, PX, None)
    rows = supersample_index(iy0 * CELL, NY, CELL, wt, PX, None, flip=True)
    assert cols.min() >= 0 and rows.min() >= 0 and cols.max() < stack.shape[2] and rows.max() < stack.shape[1]
    # rows increase northwards in the 100 m window (row j = iy - iy0) -> supersample order is south->north
    L = np.zeros((len(years), NY, NX), dtype="float32")     # land share of each 100 m cell
    V = np.zeros_like(L)                                    # valid (land or water) share
    for k in range(len(years)):
        s = stack[k][np.ix_(rows, cols)]
        L[k] = block_reduce(s == LAND, NY, NX)
        V[k] = block_reduce((s == LAND) | (s == WATER), NY, NX)
        del s
    # cell land fraction series (NaN when < half of the cell footprint is classified)
    with np.errstate(invalid="ignore", divide="ignore"):
        LF = np.where(V >= 0.5, L / V, np.nan).astype("float32")

    out = cells[["cell", "basin", "ix", "iy", "cell_2km", "lat", "lon"]].copy()
    j, i = (cells.iy.values - iy0), (cells.ix.values - ix0)
    for k, y in enumerate(years):
        out[f"hist_land_frac_{y}"] = LF[k][j, i]
    yr = np.array(years, dtype="float64")
    slope_c = ols_slope(yr, np.moveaxis(LF, 0, -1))
    out["hist_n_years_cell"] = np.isfinite(LF[:, j, i]).sum(0)
    out["hist_loss_rate_cell"] = (-100.0 * slope_c)[j, i]

    # neighbourhood series -> slope
    kern = {n: disc_kernel(r) for n, r in RADII.items()}
    for n, kk in kern.items():
        NB = np.stack([neighbourhood_mean(L[k], V[k], kk, 0.5) for k in range(len(years))], -1)
        out[f"hist_loss_rate_{n}"] = (-100.0 * ols_slope(yr, NB))[j, i]
        del NB

    # converted land -> water (earliest vs last survey), 30 m -> 100 m shares
    land0 = stack[0] == LAND
    both = (stack[0] != 0) & (stack[-1] != 0)
    conv30 = land0 & (stack[-1] == WATER)
    den30 = land0 & both
    cshare = block_reduce(conv30[np.ix_(rows, cols)], NY, NX)
    dshare = block_reduce(den30[np.ix_(rows, cols)], NY, NX)
    for n, kk in kern.items():
        out[f"hist_frac_converted_{n}"] = neighbourhood_mean(cshare, dshare, kk, 0.25 / kk.sum())[j, i]
    del land0, both, den30

    # loss year (30 m), distance to nearest loss pixel, years since last loss
    ly30 = loss_year_stack(stack, years)
    loss30 = ly30 > 0
    del stack
    from scipy import ndimage
    dist = distance_to_mask_m(loss30)
    cx = np.floor((cells.ix.values * CELL + CELL / 2 - wl) / PX).astype(int)
    cy = np.floor((wt - (cells.iy.values * CELL + CELL / 2)) / PX).astype(int)
    out["hist_dist_to_pre2010_loss_m"] = dist[cy, cx]
    out["hist_dist_censored"] = (dist[cy, cx] >= DIST_CAP_M).astype(int)
    lyc = block_reduce(ly30[np.ix_(rows, cols)].astype("float32"), NY, NX, how="max")
    out["hist_years_since_last_loss_cell"] = np.where(lyc > 0, LAST_YEAR - lyc, np.nan)[j, i]
    foot = disc_kernel(RADII["250m"]).astype(bool)
    ly250 = ndimage.maximum_filter(lyc, footprint=foot, mode="constant", cval=0.0)
    out["hist_years_since_last_loss"] = np.where(ly250 > 0, LAST_YEAR - ly250, np.nan)[j, i]
    out["hist_any_loss_250m"] = (ly250[j, i] > 0).astype(int)
    out["hist_source"] = SOURCE_TAG
    OUT.mkdir(parents=True, exist_ok=True)
    out = out.round({c: 5 for c in out.columns if out[c].dtype.kind == "f" and c not in ("lat", "lon")})
    out.to_csv(OUT / "cell_history_features.csv", index=False)
    print("wrote", OUT / "cell_history_features.csv", out.shape, "min", round((time.time() - t0) / 60, 1))


if __name__ == "__main__":
    st = sys.argv[1:] or ["download", "features"]
    if "download" in st:
        stage_download()
    if "features" in st:
        stage_features()
