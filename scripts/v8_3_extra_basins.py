"""X-LT6 data build: TRAINING-ONLY 100 m cells for additional Louisiana basins (pre-registered X-LT6, decision D13).

Builds, for new CWPPRA basins outside the three DWH basins (Terrebonne, Barataria, Breton) and outside Texas, the T3 target
inputs (NAIP land fractions for 2010, 2013, 2015, 2017, 2019, 2021, 2023, 2025) and the predictors that can be computed
identically to the P-BENCH cells (E0, E2 physical, F1-F3/H process). No model is fitted and no score is computed; the new
basins are never scored. Texas data are not used (the Texas state line is only a boundary mask).

Existing pipelines are reused UNCHANGED (imported, never edited):
  scripts/exposure_metrics.py         2010 land mosaic (16 m), water_250m_2010, fetch_mean_m (monkeypatched only to reuse the cached mosaic)
  scripts/v8_3_naip_lt_extract.py     tile classifiers, QC 0.10/0.20, 2 m blocks (-> naip_edge_extract classification rules)
  scripts/landsat_edge_fraction.py    Landsat epochs A (1998-2000) and B (2007-2009) -> pre_rate (as P-BENCH)
  scripts/v8_3_physical_features.py   wind/fetch/wave/geomorph/storm features (cells and cache path substituted)
  scripts/v8_3_process_features.py    F1 elevation, F2 inundation depth, F3 river distance, H hindcast (cells substituted)
  validation/v8_3_x_lt3.py            T3 definition (t3_table, half_slopes)
Selection differs from P-BENCH (SCAT-surveyed ESI 10A shoreline cells) - see data/external/v8_3_extra_basins/SOURCE.md.

Usage: python scripts/v8_3_extra_basins.py STAGE BASIN
  stages: mosaic, candidates, epoch2010, epochs, exposure, landsat, physical, process, assemble, check   (all resumable)
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "scripts", ROOT, ROOT / "src", ROOT / "validation"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

RAW = ROOT / "data/raw/v8_3_extra_basins"
OUT = ROOT / "data/external/v8_3_extra_basins"
ORIG_CELLS = ROOT / "data/external/p2/la_cells_basins.csv"
PBENCH_PROC = ROOT / "data/external/v8_3_process/cell_process_features.csv"
UTM = "EPSG:32615"
CELL, BLOCK = 100, 1000
EPOCHS = (2010, 2013, 2015, 2017, 2019, 2021, 2023, 2025)

# Selection parameters (all stated in SOURCE.md; fixed before any outcome is computed)
PARAMS = {
    "edge_lf": (0.1, 0.9),            # 2010 land fraction rule, as P-BENCH / X-LT3
    "min_valid": 0.9,                 # valid fraction rule, as P-BENCH / X-LT3
    "open_water_min_km2": 1.0,        # open water = 2010 water component of at least this area (16 m grid, 8-connected) ...
    "open_water_min_width_m": 200.0,  # ... after a morphological opening that removes water narrower than this (ponds, channels)
    "near_open_water_m": 200.0,       # N: cell centre within N m of an open-water pixel
    "prefilter_lf": (0.02, 0.98),     # loose 16 m prefilter before the exact 2 m 2010 rule is applied
    "exclusion_buffer_km": 5.0,       # no new-basin cell within this distance of any original SCAT cell (any original basin)
    "la_buffer_m": 500.0,             # Louisiana state polygon (TIGERweb) buffered by this much (shoreline cells sit at the water edge)
    "elev_max_m": 1.2,                # F1 elev_median_m (NAVD88) upper bound; P-BENCH 99.9th percentile 1.07 m, max 1.65 m
    "max_candidate_cells": 7000,      # block-cluster sampling cap on candidates (whole 1 km blocks, seeded)
    "min_cells_per_block": 3,
    "max_cells_per_block": 30,        # seeded subsample inside a block; P-BENCH has median 9, p95 24, max 56 cells per 1 km block
    "seed": 0,
}
BASINS = {  # priority order; CWPPRA basin polygons (CPRA/CWPPRA public layer) intersected with an optional bbox
    "pontchartrain": {"unit": "Pontchartrain", "bbox": (-89.95, 29.80, -89.20, 30.35),
                      "note": "marsh fringe: Biloxi Marsh / Lake Borgne / eastern Lake Pontchartrain (bbox inside the CWPPRA Pontchartrain polygon)"},
    "teche_vermilion": {"unit": "Teche/Vermilion", "bbox": None, "note": "whole CWPPRA polygon"},
    "mermentau": {"unit": "Mermentau", "bbox": None, "note": "whole CWPPRA polygon (Chenier Plain)"},
    "calcasieu_sabine": {"unit": "Calcasieu/Sabine", "bbox": None, "note": "CWPPRA polygon clipped to Louisiana (Texas excluded)"},
}


def log(msg: str):
    line = f"{time.strftime('%F %T')} {msg}"
    print(line, flush=True)
    RAW.mkdir(parents=True, exist_ok=True)
    with open(RAW / "progress.log", "a") as f:
        f.write(line + "\n")


# ------------------------------------------------------------------------------------------ pure helpers (unit-tested)
def cell_id(ix, iy):
    return f"{int(ix)}_{int(iy)}"


def cell_centre(ix, iy):
    """UTM 15N cell centre (m), as scripts/v8_3_physical_features.load_cells."""
    return np.asarray(ix) * CELL + CELL / 2, np.asarray(iy) * CELL + CELL / 2


def block_of(ix, iy):
    return np.asarray(ix) * CELL // BLOCK, np.asarray(iy) * CELL // BLOCK


def cell_2km_of(ix, iy):
    return (np.asarray(ix) * CELL // 2000).astype(str) + "_" + (np.asarray(iy) * CELL // 2000).astype(str)


def rule_2010(land_fraction, valid_fraction, edge_lf=None, min_valid=None):
    """Cell rule of X-LT3/P-BENCH on the exact 2 m 2010 record: 0.1 <= land fraction <= 0.9 and valid >= 0.9."""
    lo, hi = edge_lf or PARAMS["edge_lf"]
    mv = PARAMS["min_valid"] if min_valid is None else min_valid
    lf, vf = np.asarray(land_fraction, float), np.asarray(valid_fraction, float)
    return np.isfinite(lf) & np.isfinite(vf) & (vf >= mv) & (lf >= lo) & (lf <= hi)


def far_from_original(x, y, ox, oy, buffer_m):
    """True where a point is at least buffer_m from every original-basin cell centre (KD-tree)."""
    from scipy.spatial import cKDTree
    d, _ = cKDTree(np.column_stack([ox, oy])).query(np.column_stack([x, y]), k=1)
    return d >= buffer_m


def inside_polygon(lon, lat, poly):
    import shapely
    return shapely.contains_xy(poly, np.asarray(lon, float), np.asarray(lat, float))


def open_water_mask(land, res_m, min_km2, min_width_m=None):
    """Open water: water (land < 0.5, valid) wider than min_width_m (morphological opening) in 8-connected components >= min_km2."""
    from scipy import ndimage
    w = PARAMS["open_water_min_width_m"] if min_width_m is None else min_width_m
    water = np.isfinite(land) & (np.nan_to_num(land, nan=1.0) < 0.5)
    r = int(round(w / 2 / res_m))
    if r >= 1:
        yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
        water = ndimage.binary_opening(water, structure=(xx ** 2 + yy ** 2 <= r * r))
    lab, n = ndimage.label(water, structure=np.ones((3, 3)))
    if n == 0:
        return np.zeros_like(water)
    sizes = np.bincount(lab.ravel()); sizes[0] = 0
    keep = sizes * (res_m / 1000.0) ** 2 >= min_km2
    return keep[lab]


def pixel_index(x, y, T, shape):
    H, W = shape
    cx = np.floor((np.asarray(x) - T.c) / abs(T.a)).astype(int).clip(0, W - 1)
    cy = np.floor((T.f - np.asarray(y)) / abs(T.e)).astype(int).clip(0, H - 1)
    return cx, cy


def water_fraction_disk(land, T, x, y, radius_m):
    """Open-water share within radius_m of (x, y) from the 16 m 2010 land grid.

    Same quantity as the naip_edge_extract step 2 convolution (disk kernel, zero padding, water / valid pixels), evaluated
    only at the requested points (a full-grid convolution of a basin mosaic is prohibitively slow)."""
    res = abs(T.a)
    r = int(radius_m / res)
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    disk = (xx ** 2 + yy ** 2 <= r * r)
    valid = np.pad(np.isfinite(land), r)
    water = np.pad(np.where(np.isfinite(land), 1.0 - np.nan_to_num(land), 0.0), r)
    cx, cy = pixel_index(x, y, T, land.shape)
    out = np.full(len(cx), np.nan)
    for i, (a, b) in enumerate(zip(cx, cy)):
        win_v = valid[b:b + 2 * r + 1, a:a + 2 * r + 1][disk]
        n = win_v.sum()
        if n > 0:
            out[i] = water[b:b + 2 * r + 1, a:a + 2 * r + 1][disk].sum() / n
    return out


def candidate_cells(land, T, cfg=None, params=None):
    """Lattice cells (ix, iy) whose 16 m 2010 neighbourhood is edge-like and within N m of open water.

    Returns DataFrame ix, iy, lf16, dist_open_water_m. The exact 2 m rule is applied later (rule_2010)."""
    from scipy import ndimage
    p = params or PARAMS
    res = abs(T.a)
    valid = np.isfinite(land); L = np.where(valid, land, 0.0).astype("float32"); V = valid.astype("float32")
    k = max(1, int(round(CELL / res)))
    lf = ndimage.uniform_filter(L, k, mode="constant") / np.maximum(ndimage.uniform_filter(V, k, mode="constant"), 1e-6)
    vv = ndimage.uniform_filter(V, k, mode="constant")
    ow = open_water_mask(land, res, p["open_water_min_km2"])
    dist = ndimage.distance_transform_edt(~ow) * res
    H, W = land.shape
    x0, y1 = T.c, T.f
    ix0, ix1 = int(np.ceil(x0 / CELL)), int(np.floor((x0 + W * res) / CELL)) - 1
    iy0, iy1 = int(np.ceil((y1 - H * res) / CELL)), int(np.floor(y1 / CELL)) - 1
    ix, iy = np.meshgrid(np.arange(ix0, ix1 + 1), np.arange(iy0, iy1 + 1), indexing="ij")
    ix, iy = ix.ravel(), iy.ravel()
    cxm, cym = cell_centre(ix, iy)
    cx, cy = pixel_index(cxm, cym, T, land.shape)
    lo, hi = p["prefilter_lf"]
    ok = (vv[cy, cx] >= 0.8) & (lf[cy, cx] >= lo) & (lf[cy, cx] <= hi) & (dist[cy, cx] <= p["near_open_water_m"])
    return pd.DataFrame({"ix": ix[ok], "iy": iy[ok], "lf16": lf[cy, cx][ok], "dist_open_water_m": dist[cy, cx][ok]})


def sample_blocks(df, max_cells, min_per_block, seed, max_per_block=None):
    """Cluster sample: 1 km blocks (>= min_per_block candidates) drawn in seeded random order until max_cells is reached.

    Inside a block at most max_per_block candidates are kept (seeded random subsample), so that dense fragmented marsh does not
    dominate; P-BENCH has median 9, 95th percentile 24, maximum 56 cells per block."""
    d = df.copy()
    d["bx"], d["by"] = block_of(d.ix, d.iy)
    cap = max_per_block or PARAMS["max_cells_per_block"]
    d = d.sample(frac=1.0, random_state=seed)                  # seeded shuffle, then keep the first `cap` per block
    d = d[d.groupby(["bx", "by"]).cumcount() < cap]
    cnt = d.groupby(["bx", "by"]).size().rename("n").reset_index()
    cnt = cnt[cnt.n >= min_per_block]
    order = cnt.sample(frac=1.0, random_state=seed).reset_index(drop=True)
    order["cum"] = order.n.cumsum()
    take = order[order.cum.shift(fill_value=0) < max_cells]
    return d.merge(take[["bx", "by"]], on=["bx", "by"]).reset_index(drop=True)


def epochs_to_arrays(tables: dict, cells: pd.Index):
    """tables: year -> DataFrame (cell, land_fraction, valid_fraction, flight_date, block_land_fraction) -> n x E arrays."""
    T0 = pd.Timestamp("2010-01-01")
    n, k = len(cells), len(EPOCHS)
    land, valid, t, bs = (np.full((n, k), np.nan) for _ in range(4))
    for j, y in enumerate(EPOCHS):
        e = tables[y].drop_duplicates("cell").set_index("cell").reindex(cells)
        land[:, j] = e.land_fraction.to_numpy(float)
        valid[:, j] = e.valid_fraction.to_numpy(float)
        t[:, j] = ((pd.to_datetime(e.flight_date) - T0).dt.days / 365.25).to_numpy(float)
        bs[:, j] = e.block_land_fraction.to_numpy(float)
    return {"land": land, "valid": valid, "t": t, "bshare": bs}


def t3_from_tables(tables: dict, cells: pd.Index) -> pd.DataFrame:
    """T3 and cohort flags with the X-LT3 definition (validation/v8_3_x_lt3.py, imported unchanged)."""
    import v8_3_x_lt3 as X3
    a = epochs_to_arrays(tables, cells)
    d = X3.t3_table(a["land"], a["valid"], a["t"], a["bshare"])
    d.insert(0, "cell", list(cells))
    for name, sub in (("A", X3.HALF_A), ("B", X3.HALF_B), ("early", X3.EARLY), ("late", X3.LATE)):
        s, _, n = X3.half_slopes(a["land"], a["valid"], a["t"], X3.EPOCHS, sub)
        d[f"slope_{name}"] = -100.0 * s
        d[f"n_valid_{name}"] = n.astype(int)
    for j, y in enumerate(EPOCHS):
        d[f"valid_{y}"] = (a["valid"][:, j] >= X3.MIN_VALID_FRAC) & np.isfinite(a["land"][:, j])
    return d


# ------------------------------------------------------------------------------------------ geometry / config loading
def bdir(basin):
    d = RAW / basin
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_domain(basin):
    """(domain polygon in EPSG:4326, Louisiana polygon buffered, utm bounds). Domain = CWPPRA polygon & bbox & Louisiana."""
    import geopandas as gpd
    from shapely.geometry import box
    cfg = BASINS[basin]
    g = gpd.read_file(RAW / "cwppra_basins.geojson")
    poly = g[g.UNIT == cfg["unit"]].geometry.union_all()
    la = gpd.read_file(RAW / "la_state_tigerweb.geojson").to_crs(UTM)
    la_b = gpd.GeoSeries(la.geometry.buffer(PARAMS["la_buffer_m"]), crs=UTM).to_crs(4326).union_all()
    dom = poly
    if cfg["bbox"]:
        dom = dom.intersection(box(*cfg["bbox"]))
    dom = dom.intersection(la_b)
    return dom, la_b


def domain_utm_bounds(dom):
    import geopandas as gpd
    return tuple(gpd.GeoSeries([dom], crs=4326).to_crs(UTM).total_bounds)


def original_xy():
    o = pd.read_csv(ORIG_CELLS, usecols=["ix", "iy"])
    return cell_centre(o.ix.values, o.iy.values)


def load_land(basin):
    import rasterio
    with rasterio.open(RAW / basin / "land16.tif") as s:
        return s.read(1), s.transform


def to_lonlat(x, y):
    from pyproj import Transformer
    lon, lat = Transformer.from_crs(UTM, 4326, always_xy=True).transform(np.asarray(x), np.asarray(y))
    return np.round(lon, 5), np.round(lat, 5)


def mk_gdf(cells: pd.DataFrame):
    import geopandas as gpd
    from shapely.geometry import box
    g = gpd.GeoDataFrame(cells.copy(), geometry=[box(r.ix * CELL, r.iy * CELL, r.ix * CELL + CELL, r.iy * CELL + CELL)
                                                  for r in cells.itertuples()], crs=32615)
    g["bx"], g["by"] = block_of(g.ix, g.iy)
    return g


# ------------------------------------------------------------------------------------------ stages
def stage_mosaic(basin):
    import rasterio
    import exposure_metrics as em
    p = bdir(basin) / "land16.tif"
    if p.exists():
        log(f"{basin}: mosaic exists"); return
    dom, _ = load_domain(basin)
    x0, y0, x1, y1 = domain_utm_bounds(dom)
    fake = pd.DataFrame({"ix": [int(x0 // CELL), int(x1 // CELL)], "iy": [int(y0 // CELL), int(y1 // CELL)]})
    t0 = time.time()
    land, T, n = em.build_land16(fake)          # unchanged function: 2010 per-tile Otsu NDVI & NIR, 16 m, 12 km margin
    log(f"{basin}: mosaic tiles {n} valid {float(np.isfinite(land).mean()):.3f} shape {land.shape} {time.time() - t0:.0f}s")
    with rasterio.open(p, "w", driver="GTiff", height=land.shape[0], width=land.shape[1], count=1, dtype="float32",
                       crs=UTM, transform=T, nodata=np.nan, compress="deflate") as dst:
        dst.write(land, 1)
    (bdir(basin) / "mosaic_meta.json").write_text(json.dumps({"n_tiles": n, "shape": list(land.shape)}))


def _patch_process(basin):
    """Point scripts/v8_3_process_features at a per-basin cache (symlinks to the existing datums/NHD caches)."""
    import v8_3_process_features as PF
    c = bdir(basin) / "process_cache"
    c.mkdir(exist_ok=True)
    src = ROOT / "data/raw/v8_3_process_cache"
    for nm in ("datums", "nhd_mississippi.geojson", "nhd_atchafalaya.geojson"):
        if (src / nm).exists() and not (c / nm).exists():
            (c / nm).symlink_to(src / nm)
    PF.CACHE = c
    PF.OUT = bdir(basin) / "process_out"
    PF.OUT.mkdir(exist_ok=True)
    return PF


def _cells_frame(df: pd.DataFrame, basin: str) -> pd.DataFrame:
    d = df[["cell", "ix", "iy"]].copy() if "cell" in df else df[["ix", "iy"]].copy()
    d["cell"] = [cell_id(a, b) for a, b in zip(d.ix, d.iy)]
    d["x"], d["y"] = cell_centre(d.ix, d.iy)
    d["lon"], d["lat"] = to_lonlat(d.x, d.y)
    d["basin"] = basin
    d["cell_2km"] = cell_2km_of(d.ix, d.iy)
    return d


def stage_candidates(basin):
    """Prefilter + exclusions + block-cluster sample + F1 elevation filter -> candidates.csv (before the exact 2010 rule)."""
    out = bdir(basin) / "candidates.csv"
    if out.exists():
        log(f"{basin}: candidates exist"); return
    land, T = load_land(basin)
    dom, _ = load_domain(basin)
    c = candidate_cells(land, T)
    n0 = len(c)
    c = _cells_frame(c, basin).merge(c, on=["ix", "iy"])
    c = c[inside_polygon(c.lon, c.lat, dom)]
    n1 = len(c)
    ox, oy = original_xy()
    c = c[far_from_original(c.x.values, c.y.values, ox, oy, PARAMS["exclusion_buffer_km"] * 1000)]
    n2 = len(c)
    s = sample_blocks(c, PARAMS["max_candidate_cells"], PARAMS["min_cells_per_block"], PARAMS["seed"])
    n3 = len(s)
    log(f"{basin}: lattice-prefilter {n0}, in domain {n1}, >= {PARAMS['exclusion_buffer_km']} km from original cells {n2}, "
        f"block sample {n3} cells in {s[['bx', 'by']].drop_duplicates().shape[0]} blocks")
    PF = _patch_process(basin)
    f1 = PF.stage_f1(s)
    s = s.merge(f1, on="cell", how="left")
    s["elev_ok"] = s.elev_median_m.le(PARAMS["elev_max_m"]) & s.elev_valid_frac.ge(0.5)
    n4 = int(s.elev_ok.sum())
    log(f"{basin}: F1 elevation filter (<= {PARAMS['elev_max_m']} m, valid >= 0.5) keeps {n4} of {n3}")
    s[s.elev_ok].drop(columns=["elev_ok"]).to_csv(out, index=False)
    (bdir(basin) / "candidates_counts.json").write_text(json.dumps(
        {"lattice_prefilter": n0, "in_domain": n1, "far_from_original": n2, "block_sample": n3, "elev_ok": n4}))


def _extract(basin, years, cells):
    """v8_3_naip_lt_extract machinery on an arbitrary cell table (same steps as X.main)."""
    import v8_3_naip_lt_extract as X
    (X.CACHE / basin).mkdir(parents=True, exist_ok=True)
    tiles = X.tile_table(basin, cells, sorted(set(years) | {2010}))
    log(f"{basin}: tiles per year {tiles.year.value_counts().sort_index().to_dict()}")
    tc = X.classify_tiles(basin, tiles)
    tiles = X.with_flags(tc, tiles)
    tiles["qc_note"] = [X.reason(r) for r in tiles.itertuples()]
    tiles.drop(columns=["geometry", "coef"]).to_csv(X.CACHE / basin / f"tile_qc_{'_'.join(map(str, years))}.csv", index=False)
    for variant in ("010", "020"):
        if years == [2010] and variant == "020":
            continue
        X.run_blocks(basin, tiles, cells, years, variant)


def _x():
    import v8_3_naip_lt_extract as X
    return X


def _read_blocks(basin, variant, year, blocks, cells_set):
    X = _x()
    d = X.CACHE / basin / f"blocks_{variant}"
    parts = []
    for bx, by in blocks:
        f = d / f"{bx}_{by}_{year}.csv"
        if f.exists():
            t = pd.read_csv(f)
            parts.append(t[t.cell.isin(cells_set)])
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def epoch_table(basin, variant, year, cells):
    """Per-epoch table for the given cells. variant '020': blocks missing from the 020 cache are identical to the 010 ones."""
    cs = set(cells.cell)
    blocks = sorted(set(zip(cells.bx, cells.by)))
    p = _read_blocks(basin, "010", year, blocks, cs)
    if variant == "010":
        return p
    q = _read_blocks(basin, "020", year, blocks, cs)
    if q.empty:
        return p
    return pd.concat([p[~p.block.isin(set(q.block))], q], ignore_index=True)


def stage_epoch2010(basin):
    f = bdir(basin) / "cells_final.csv"
    if f.exists():
        log(f"{basin}: final cells exist"); return
    cand = pd.read_csv(bdir(basin) / "candidates.csv")
    g = mk_gdf(cand)
    _extract(basin, [2010], g)
    t = epoch_table(basin, "010", 2010, g).set_index("cell").reindex(cand.cell)
    keep = rule_2010(t.land_fraction.values, t.valid_fraction.values)
    log(f"{basin}: exact 2 m 2010 rule {int(keep.sum())} of {len(cand)} candidates "
        f"(valid>=0.9: {int((t.valid_fraction.values >= 0.9).sum())}, land fraction in range: "
        f"{int(((t.land_fraction >= 0.1) & (t.land_fraction <= 0.9)).sum())})")
    fin = cand[keep].copy()
    fin["land_fraction_2010"] = t.land_fraction.values[keep]
    fin["valid_fraction_2010"] = t.valid_fraction.values[keep]
    fin.to_csv(f, index=False)


def stage_epochs(basin):
    cand = pd.read_csv(bdir(basin) / "candidates.csv")      # same extent as the 2010 step (same STAC search bbox/order)
    fin = pd.read_csv(bdir(basin) / "cells_final.csv")
    # tile table over the candidate extent (identical STAC search and order as the 2010 step); blocks only for final cells
    import v8_3_naip_lt_extract as X
    (X.CACHE / basin).mkdir(parents=True, exist_ok=True)
    gall, gfin = mk_gdf(cand), mk_gdf(fin)
    tiles = X.tile_table(basin, gall, list(EPOCHS))
    log(f"{basin}: tiles per year {tiles.year.value_counts().sort_index().to_dict()}")
    tc = X.classify_tiles(basin, tiles)
    tiles = X.with_flags(tc, tiles)
    tiles["qc_note"] = [X.reason(r) for r in tiles.itertuples()]
    tiles.drop(columns=["geometry", "coef"]).to_csv(X.CACHE / basin / "tile_qc_all.csv", index=False)
    for variant in ("010", "020"):
        X.run_blocks(basin, tiles, gfin, [y for y in EPOCHS if y != 2010], variant)
    log(f"{basin}: epochs done")


def stage_exposure(basin):
    """water_1km_2010 (naip_edge_extract convolution), water_250m_2010 and fetch_mean_m via exposure_metrics.main."""
    import rasterio
    import exposure_metrics as em
    out = bdir(basin) / "exposure"
    out.mkdir(exist_ok=True)
    if (out / "exposure.csv").exists():
        log(f"{basin}: exposure exists"); return
    fin = pd.read_csv(bdir(basin) / "cells_final.csv")
    land, T = load_land(basin)
    x, y = cell_centre(fin.ix.values, fin.iy.values)
    fin["water_1km_2010"] = water_fraction_disk(land, T, x, y, 1000.0)
    cells_csv = out / "cells_10A.csv"
    fin[["cell", "ix", "iy", "water_1km_2010"]].to_csv(cells_csv, index=False)
    em.build_land16 = lambda cells, year=2010: (land, T, 0)  # reuse the cached mosaic (same function output, larger window)
    em.main(str(cells_csv), str(out))
    log(f"{basin}: exposure done")


def stage_landsat(basin):
    """pre_rate inputs: landsat_edge_fraction.main unchanged (epochs A, B), on a copy of the cached land mosaic."""
    import landsat_edge_fraction as LS
    from concurrent.futures import ThreadPoolExecutor as _TPE
    LS.ThreadPoolExecutor = lambda n: _TPE(min(n, 4))      # the script hard-codes 6 threads; cap at 4 (n_jobs <= 4)
    out = bdir(basin) / "exposure"
    if (out / "landsat_cell_fraction.csv").exists():
        log(f"{basin}: landsat exists"); return
    for k in list(LS.EPOCHS):
        if k not in "AB":
            del LS.EPOCHS[k]
    LS.main(str(out / "cells_10A.csv"), str(out / "naip2010_land16.tif"), str(out))
    log(f"{basin}: landsat done")


def _patch_physical(basin):
    import v8_3_physical_features as P
    c = bdir(basin) / "physical_cache"
    c.mkdir(exist_ok=True)
    src = ROOT / "data/raw/v8_3_physical_cache"
    for p in [src / "wind"] + list(src.glob("hurdat2-1851-*.txt")):
        if not (c / p.name).exists():
            (c / p.name).symlink_to(p)
    lk = c / f"land16_{basin}.tif"
    if not lk.exists():
        lk.symlink_to(bdir(basin) / "land16.tif")
    P.CACHE = c
    P.OUT = bdir(basin) / "physical_out"
    P.OUT.mkdir(exist_ok=True)
    return P


def base_table(basin) -> pd.DataFrame:
    fin = pd.read_csv(bdir(basin) / "cells_final.csv", usecols=["cell", "ix", "iy"])
    d = _cells_frame(fin, basin)
    ex = pd.read_csv(bdir(basin) / "exposure" / "exposure.csv")
    wc = pd.read_csv(bdir(basin) / "exposure" / "cells_10A.csv")[["cell", "water_1km_2010"]]
    d = d.merge(wc, on="cell").merge(ex, on="cell")
    ls = bdir(basin) / "exposure" / "landsat_cell_fraction.csv"
    d["pre_rate"] = np.nan
    if ls.exists():
        L = pd.read_csv(ls)
        lsv = L[L.valid_fraction >= 0.9].pivot(index="cell", columns="epoch", values="land_fraction")
        MID_A, MID_B = 1999.55, 2008.55   # validation.p2_basin_holdout
        pr = (lsv["A"] - lsv["B"]) * 100 / (MID_B - MID_A)
        d["pre_rate"] = d.cell.map(pr)
    d["status"] = "in_scope"
    return d


def stage_physical(basin):
    P = _patch_physical(basin)
    if (P.OUT / "cell_physical_features.csv").exists():
        log(f"{basin}: physical exists"); return
    b = base_table(basin)
    P.load_cells = lambda: b[["cell", "lat", "lon", "basin", "cell_2km", "fetch_mean_m", "water_1km_2010",
                              "water_250m_2010", "pre_rate", "status", "ix", "iy", "x", "y"]].copy()
    P.stage_features()
    log(f"{basin}: physical features done")


def stage_process(basin):
    PF = _patch_process(basin)
    if (PF.OUT / "cell_process_features.csv").exists():
        log(f"{basin}: process exists"); return
    b = base_table(basin)
    cells = b[["cell", "lat", "lon", "basin", "cell_2km", "ix", "iy", "x", "y"]].copy()
    cand = pd.read_csv(bdir(basin) / "candidates.csv")
    f1 = cand[["cell", "elev_median_m", "elev_p10_m", "elev_p90_m", "elev_valid_frac"]]
    f1 = cells[["cell"]].merge(f1, on="cell", how="left")          # F1 already computed by PF.stage_f1 on the candidates
    f2, use = PF.stage_f2(cells, f1.set_index("cell").loc[cells.cell, "elev_median_m"].values)
    f3, (nm, na) = PF.stage_f3(cells)
    # stage_h selects extra hurricane columns from the cell set; evaluate on new cells + P-BENCH cell identities (coordinates only,
    # no outcome columns) so that the hind_* column set is a superset of the P-BENCH set; keep the new cells' rows.
    pb = pd.read_csv(PBENCH_PROC, usecols=["cell", "basin", "ix", "iy", "cell_2km", "lat", "lon"])
    pb["x"], pb["y"] = cell_centre(pb.ix, pb.iy)
    h_all, hinfo = PF.stage_h(pd.concat([cells, pb], ignore_index=True))
    h = h_all.iloc[:len(cells)].reset_index(drop=True)
    assert (h_all.cell.iloc[:len(cells)].values == cells.cell.values).all()
    out = cells[["cell", "basin", "ix", "iy", "cell_2km", "lat", "lon"]].merge(f1, on="cell").merge(f2, on="cell") \
        .merge(f3, on="cell").merge(h, on="cell")
    assert len(out) == len(cells)
    out.to_csv(PF.OUT / "cell_process_features.csv", index=False, float_format="%.6g")
    use.to_csv(PF.OUT / "tide_stations_used.csv", index=False)
    (PF.OUT / "info.json").write_text(json.dumps({"flowlines": [nm, na], "hurdat": hinfo.get("hurdat"),
                                                  "n_hurricanes": hinfo.get("n_hurricanes")}))
    log(f"{basin}: process features done")


def _basin_status(basin, tables):
    """P-BENCH 'status' rule via validation/build_p5 logic (scripts/build_p5_demo.basin_status) on P2-format files."""
    import build_p5_demo as B
    w = bdir(basin) / "p2_format" / basin
    w.mkdir(parents=True, exist_ok=True)
    b = base_table(basin)
    b[["cell", "water_1km_2010"]].to_csv(w / "cells_10A.csv", index=False)
    b[["cell", "water_250m_2010", "fetch_mean_m"]].to_csv(w / "exposure.csv", index=False)
    long = pd.concat([tables[2010].assign(year=2010), tables[2015].assign(year=2015)], ignore_index=True)
    long.to_csv(w / "cell_land_by_year.csv", index=False)
    ls = bdir(basin) / "exposure" / "landsat_cell_fraction.csv"
    if not ls.exists():
        return None
    pd.read_csv(ls).to_csv(w / "landsat_cell_fraction.csv", index=False)
    B.P2 = w.parent
    return B.basin_status(basin)


def stage_assemble(basin):
    """Write data/external/v8_3_extra_basins/<basin>/ (cells, epochs, features, target) from the caches."""
    d = OUT / basin
    d.mkdir(parents=True, exist_ok=True)
    fin = pd.read_csv(bdir(basin) / "cells_final.csv")
    cells = mk_gdf(fin)
    base = base_table(basin)
    cmeta = base[["cell", "ix", "iy", "lat", "lon", "basin", "cell_2km"]].copy()
    cmeta["bx"], cmeta["by"] = block_of(cmeta.ix, cmeta.iy)
    cmeta["block"] = cmeta.bx.astype(str) + "_" + cmeta.by.astype(str)
    cmeta["esi_main"] = "NA"; cmeta["segment"] = ""; cmeta["max_oiling"] = "NOO"; cmeta["rank"] = 0; cmeta["first_oil"] = ""
    cmeta = cmeta.merge(pd.read_csv(bdir(basin) / "candidates.csv")[["cell", "lf16", "dist_open_water_m", "elev_median_m"]],
                        on="cell", how="left")
    tabs = {v: {y: epoch_table(basin, v, y, cells) for y in EPOCHS} for v in ("010", "020")}
    for v, nm in (("010", "cell_land_by_year.csv.gz"), ("020", "cell_land_by_year_qc020.csv.gz")):
        long = pd.concat([tabs[v][y].assign(year=y) for y in EPOCHS], ignore_index=True)
        long = long[["cell", "year", "land_fraction", "valid_fraction", "flight_date", "block", "block_land_fraction"]]
        long.to_csv(d / nm, index=False, float_format="%.5g")
    X = _x()
    tq = pd.read_csv(X.CACHE / basin / "tile_qc_all.csv")
    tq.to_csv(d / "tile_qc_log.csv.gz", index=False)
    # target
    t10 = t3_from_tables(tabs["010"], pd.Index(cmeta.cell))
    t20 = t3_from_tables(tabs["020"], pd.Index(cmeta.cell)).add_suffix("_qc020").rename(columns={"cell_qc020": "cell"})
    t3 = t10.merge(t20, on="cell")
    t3.to_csv(d / "t3_target.csv.gz", index=False, float_format="%.6g")
    # features
    feats = base[["cell", "water_1km_2010", "water_250m_2010", "fetch_mean_m", "pre_rate"]].copy()
    feats["log_fetch"] = np.log(feats.fetch_mean_m + 16.0)   # validation.p2_basin_holdout.load_basin FETCH_OFFSET
    st = None
    try:
        st = _basin_status(basin, tabs["010"])
    except Exception as e:  # noqa: BLE001
        log(f"{basin}: P-BENCH status rule not computed: {e!r}")
    feats["pbench_status_rule"] = feats.cell.map(st.set_index("cell").status) if st is not None else "NA_no_landsat"
    feats.to_csv(d / "cell_e0_features.csv", index=False, float_format="%.6g")
    cmeta.to_csv(d / "cells.csv", index=False, float_format="%.6g")
    for src, nm in ((bdir(basin) / "physical_out" / "cell_physical_features.csv", "cell_physical_features.csv.gz"),
                    (bdir(basin) / "process_out" / "cell_process_features.csv", "cell_process_features.csv.gz")):
        if src.exists():
            pd.read_csv(src).to_csv(d / nm, index=False, float_format="%.6g")
    tide = bdir(basin) / "process_out" / "tide_stations_used.csv"
    if tide.exists():
        pd.read_csv(tide).to_csv(d / "tide_stations_used.csv", index=False)
    log(f"{basin}: assembled {len(cmeta)} cells -> {d}")


def stage_check(basin_or_orig):
    """Regression check of the water_1km convolution against the original P2 values (original basin, cached mosaic)."""
    import rasterio
    b = basin_or_orig
    c = pd.read_csv(ROOT / f"data/external/p2/{b}/cells_10A.csv")
    with rasterio.open(ROOT / f"data/raw/v8_3_physical_cache/land16_{b}.tif") as s:
        land, T = s.read(1), s.transform
    x, y = cell_centre(c.ix.values, c.iy.values)
    w = water_fraction_disk(land, T, x, y, 1000.0)
    dd = np.abs(w - c.water_1km_2010.values)
    print(b, "n", len(c), "water_1km_2010: median |diff|", np.nanmedian(dd), "p95", np.nanquantile(dd, 0.95), "max", np.nanmax(dd))


def coverage_tables(basins):
    """Per-basin tables from the assembled files: cells, per-epoch coverage, cohort, feature availability."""
    rows, cov, na = [], [], []
    for b in basins:
        d = OUT / b
        if not (d / "t3_target.csv.gz").exists():
            continue
        cells = pd.read_csv(d / "cells.csv")
        t3 = pd.read_csv(d / "t3_target.csv.gz")
        n = len(cells)
        counts = json.loads((bdir(b) / "candidates_counts.json").read_text()) if (bdir(b) / "candidates_counts.json").exists() else {}
        rows.append({"basin": b, "cells": n, "blocks_1km": int(cells.block.nunique()), "cells_2km_blocks": int(cells.cell_2km.nunique()),
                     "ok_2010_valid": int(t3.ok_2010_valid.sum()), "edge_0.1_0.9": int(t3["ok_edge_0.1_0.9"].sum()),
                     ">=6 epochs": int(t3.ok_ge6_epochs.sum()), "last>=2023": int(t3.ok_last_ge2023.sum()),
                     "T3 cohort (0.10)": int(t3.in_cohort.sum()), "T3 cohort (0.20)": int(t3.in_cohort_qc020.sum()), **counts})
        for y in EPOCHS:
            cov.append({"basin": b, "epoch": y, "n_cells": n, "valid>=0.9 (QC 0.10)": int(t3[f"valid_{y}"].sum()),
                        "frac (0.10)": round(float(t3[f"valid_{y}"].mean()), 4),
                        "valid>=0.9 (QC 0.20)": int(t3[f"valid_{y}_qc020"].sum()), "frac (0.20)": round(float(t3[f"valid_{y}_qc020"].mean()), 4)})
        for nm in ("cell_e0_features.csv", "cell_physical_features.csv.gz", "cell_process_features.csv.gz"):
            if (d / nm).exists():
                f = pd.read_csv(d / nm)
                allna = [c for c in f.columns if f[c].isna().all()]
                part = {c: int(f[c].isna().sum()) for c in f.columns if 0 < f[c].isna().sum() < len(f)}
                na.append({"basin": b, "file": nm, "columns": f.shape[1], "all_NA_columns": ", ".join(allna) or "none",
                           "partly_NA_columns (n NaN)": ", ".join(f"{k}={v}" for k, v in part.items()) or "none"})
    return pd.DataFrame(rows), pd.DataFrame(cov), pd.DataFrame(na)


def stage_source(_=None):
    """Append machine-generated tables and SHA-256 digests to OUT/SOURCE.md (static text lives in SOURCE_HEAD.md)."""
    import hashlib
    basins = [b for b in BASINS if (OUT / b / "t3_target.csv.gz").exists()]
    a, c, n = coverage_tables(basins)
    def md(df):
        if df.empty:
            return "(none)"
        h = "| " + " | ".join(map(str, df.columns)) + " |\n|" + "---|" * df.shape[1] + "\n"
        return h + "\n".join("| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False))
    head = (OUT / "SOURCE_HEAD.md").read_text() if (OUT / "SOURCE_HEAD.md").exists() else ""
    txt = head + "\n## Generated tables (scripts/v8_3_extra_basins.py source)\n\n### Cells and cohort attrition\n\n" + md(a) + \
        "\n\n### Per-epoch coverage (valid fraction >= 0.9 at the cell)\n\n" + md(c) + \
        "\n\n### Feature availability\n\n" + md(n) + "\n\n## SHA-256\n```\n"
    for f in sorted(OUT.rglob("*")):
        if f.is_file() and f.name not in ("SOURCE.md", "SOURCE_HEAD.md"):
            txt += f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.relative_to(OUT)}\n"
    (OUT / "SOURCE.md").write_text(txt + "```\n")


STAGES = {"mosaic": stage_mosaic, "candidates": stage_candidates, "epoch2010": stage_epoch2010, "epochs": stage_epochs,
          "exposure": stage_exposure, "landsat": stage_landsat, "physical": stage_physical, "process": stage_process,
          "assemble": stage_assemble, "check": stage_check, "source": stage_source}

if __name__ == "__main__":
    STAGES[sys.argv[1]](sys.argv[2])
