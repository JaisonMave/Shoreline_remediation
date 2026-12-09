"""V6.2 habitat definition evidence for the 259 external map points (features only; no classification, no thresholds).

For every point in data/external/map_points_v6_1_tm/points_inputs.csv (Grand Bay GB-1.0, Guadalete GV-1.0, Ram Island,
Wild Harbor, Ile Grande, Taean) this script computes per-point features that an interpretable habitat rule can use. It does
not classify a point, tune a threshold or evaluate anything, and it reads no reference habitat dataset (no NWI, OSM,
CORINE or C-CAP) and no image-check labels.

Cell convention (confirmed against the inventory; see SOURCE.md). A point's 100 m cell is the square
[ix*100, (ix+1)*100) x [iy*100, (iy+1)*100) in the point's UTM crs (scripts/build_map_points.py: CELL = 100, the cell
origin is the lower-left corner, and lat/lon are the WGS84 coordinates of the cell CENTRE (ix*100+50, iy*100+50)). The
cell is read here as exactly 10 x 10 pixels of a 10 m grid whose origin is a multiple of 10 m, so it is aligned to the
cell. build_map_points.py computed tm_share_land on an 8 m grid with a 13 x 13 pixel block (104 m, extending 4 m south
and east of the cell), so gtm_share_land reproduces it closely but not exactly; the maximum difference is reported.

Features (units and exact definitions are in SOURCE.md):
1. ESA WorldCover 2021 v200: water share and land-class shares (land = class != 80 and != 0 as in the build).
2. Global tidal marshes 2020 v2.6 (Zenodo 8420753): share of WorldCover-land pixels and of the cell that are tidal marsh.
3. JRC Global Surface Water v1.3 (occurrence, transitions): occurrence mean, water share (occurrence >= 50), seasonal-type
   share (transitions classes 4, 5, 6, 8, 10) and new-water share (classes 2, 5).
4. Water connectivity in a 2 km x 2 km window centred on the cell (JRC occurrence >= 50, 8-connectivity).
5. Sentinel-2 L2A June-September 2020-2022: SCL-masked NDVI and MNDWI statistics (optional winter NDVI: --winter).
6. Marsh-water contact counts on the 10 m grid inside the cell (4-adjacency).
7. Coverage flags and *_missing_reason codes per source group; a feature is NaN only with a reason.

Reuse: the location list, UTM choice, CELL and the STAC endpoint come from scripts/build_map_points.py, and the Zenodo
download, MD5 check and tile extraction from scripts/check_map_point_habitat.py (both import without side effects; only the
tidal-marsh directory is redirected to this script's raw cache and guarded by a file lock for parallel runs).

Usage: python scripts/build_habitat_evidence_v6_2.py [--only LOCATION_ID ...] [--merge-only] [--winter] [--refresh]
Run one process per location in parallel (--only), then --merge-only. Idempotent through the raw cache
data/raw/map_points_v6_2/ (Git-ignored). Outputs: data/external/map_points_v6_2/.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import planetary_computer as pc
import pystac_client
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from rasterio.warp import transform_bounds
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_map_points as BM  # noqa: E402  (LOCATIONS, CELL, STAC, utm_crs)
import check_map_point_habitat as CH  # noqa: E402  (Zenodo tidal-marsh fetch / tile extraction)

POINTS = ROOT / "data" / "external" / "map_points_v6_1_tm" / "points_inputs.csv"   # read-only
RAW = ROOT / "data" / "raw" / "map_points_v6_2"
OUT = ROOT / "data" / "external" / "map_points_v6_2"
CH.TM_DIR = RAW / "tidal_marsh"

SEED = 20261209                      # no stochastic step exists; kept so that any future one is declared
CELL, RES = BM.CELL, 10.0            # 100 m cell on a 10 m grid
NPX = int(CELL / RES)                # 10 pixels per cell side
WIN_HALF = 1000.0                    # 2 km x 2 km connectivity window centred on the cell centre
PAD = WIN_HALF                       # ancillary frame padding (window reaches 950 m beyond the cell)
S2_MARGIN = 20.0                     # Sentinel-2 box: all point cells + 20 m
WC_WATER, WC_NODATA = 80, 0
WC_LAND_CLASSES = {"wc_tree": 10, "wc_shrub": 20, "wc_grass": 30, "wc_crop": 40, "wc_built": 50, "wc_bare": 60,
                   "wc_wetland": 90, "wc_mangrove": 95}
JRC_WATER, JRC_NODATA_MIN = 50, 101               # occurrence >= 50 is water; values > 100 (255) = no data
# JRC GSW v1.3 'transitions' legend (STAC file:values): 0 not water, 1 Permanent, 2 New permanent, 3 Lost permanent,
# 4 Seasonal, 5 New seasonal, 6 Lost seasonal, 7 Seasonal to permanent, 8 Permanent to seasonal, 9 Ephemeral permanent,
# 10 Ephemeral seasonal. Seasonal-type (the water is seasonal at least in one of the first/last year) = 4, 5, 6, 8, 10.
JRC_SEASONAL, JRC_NEW = (4, 5, 6, 8, 10), (2, 5)
CONN_LARGE_HA, CONN_SMALL_HA = 100.0, 5.0         # 1 km2 = 100 ha; 5 ha
S2_SEASONS = {"summer": [("2020-06-01", "2020-09-30"), ("2021-06-01", "2021-09-30"), ("2022-06-01", "2022-09-30")],
              "winter": [("2020-12-01", "2021-02-28"), ("2021-12-01", "2022-02-28")]}
S2_MONTHS = {"summer": (6, 7, 8, 9), "winter": (12, 1, 2)}
S2_MAX_CLOUD, S2_CAP, S2_MIN_CLEAR = 60.0, 40, 1  # cap = per MGRS tile (see SOURCE.md); pixels need >= 1 clear obs
SCL_KEEP = (4, 5, 6, 7)
NDVI_VEG, WFREQ_WATER, WFREQ_LO, WFREQ_HI = 0.30, 0.5, 0.1, 0.9
S2_BASELINE_OFFSET = -1000.0                      # BOA offset (DN) for processing baseline >= 04.00; scale 1e-4
S2_WORKERS, RETRIES = 3, 4
TM_RECORD_DATE, TM_MAP_YEAR = "2023-10-09", 2020

NAN = float("nan")
GROUPS = ("wc", "gtm", "jrc", "conn", "s2", "contact")


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def retry(fn, what: str):
    for k in range(RETRIES):
        try:
            return fn()
        except Exception as exc:  # transient HTTP / GDAL errors
            if k == RETRIES - 1:
                raise
            log(f"retry {k + 1} {what}: {type(exc).__name__}: {str(exc)[:120]}")
            time.sleep(3 * (k + 1))


def env():
    return rasterio.Env(GDAL_HTTP_MAX_RETRY=5, GDAL_HTTP_RETRY_DELAY=2, GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
                        CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif,.TIF", GDAL_HTTP_MULTIPLEX="NO",
                        GDAL_HTTP_TIMEOUT=120, GDAL_NUM_THREADS="1")


def strip_sas(href: str) -> str:
    return href.split("?")[0]


def catalog():
    return pystac_client.Client.open(BM.STAC)      # unsigned; hrefs are signed at read time


def warp(href, crs, t, w, h, resampling=Resampling.nearest, nodata=0, signed=True):
    def go():
        with env(), rasterio.open(pc.sign(href) if signed else href) as src, \
                WarpedVRT(src, crs=crs, transform=t, width=w, height=h, resampling=resampling, nodata=nodata) as v:
            return v.read(1)
    return retry(go, strip_sas(str(href))[-60:])


def frame(g: pd.DataFrame, pad: float):
    """10 m grid aligned to the 100 m cell lattice: (x0, y1, w, h, transform)."""
    x0, x1 = g.ix.min() * CELL - pad, (g.ix.max() + 1) * CELL + pad
    y0, y1 = g.iy.min() * CELL - pad, (g.iy.max() + 1) * CELL + pad
    w, h = int(round((x1 - x0) / RES)), int(round((y1 - y0) / RES))
    return x0, y1, w, h, from_origin(x0, y1, RES, RES)


def cell_rc(ix, iy, x0, y1):
    """Row/column of the cell's upper-left pixel in a frame with origin (x0, y1)."""
    return int(round((y1 - (iy + 1) * CELL) / RES)), int(round((ix * CELL - x0) / RES))


# ----------------------------------------------------------------------------- ancillary rasters
def ancillary(loc_id: str, g: pd.DataFrame, refresh: bool):
    """WorldCover 2021, tidal-marsh 2020, JRC occurrence and transitions on the 10 m frame (cached)."""
    cache, meta = RAW / f"anc_{loc_id}.npz", RAW / f"anc_{loc_id}_items.json"
    if cache.exists() and meta.exists() and not refresh:
        z = np.load(cache)
        return z["wc"], z["gtm"], z["occ"], z["trans"], json.loads(meta.read_text())
    crs = g.crs.iloc[0]
    x0, y1, w, h, t = frame(g, PAD)
    bbox = list(transform_bounds(crs, "EPSG:4326", x0, y1 - h * RES, x0 + w * RES, y1))
    cat, items = catalog(), []
    wc_items = list(retry(lambda: list(cat.search(collections=["esa-worldcover"], bbox=bbox,
                                                  datetime="2021-01-01/2021-12-31").items()), "wc search"))
    wc = np.zeros((h, w), "uint8")
    for it in wc_items:
        wc = np.where(wc == WC_NODATA, warp(it.assets["map"].href, crs, t, w, h, nodata=WC_NODATA), wc)
        items.append(dict(source="ESA WorldCover 2021 v200", item_id=it.id, asset="map",
                          href=strip_sas(it.assets["map"].href), date=str(it.properties.get("start_datetime", ""))[:10]))
    jr = list(retry(lambda: list(cat.search(collections=["jrc-gsw"], bbox=bbox).items()), "jrc search"))
    occ, trans = np.full((h, w), 255, "uint8"), np.full((h, w), 255, "uint8")
    for it in jr:
        for name, arr in (("occurrence", occ), ("transitions", trans)):
            a = warp(it.assets[name].href, crs, t, w, h, nodata=255)
            arr[...] = np.where(arr == 255, a, arr)
            items.append(dict(source="JRC Global Surface Water v1.3", item_id=it.id, asset=name,
                              href=strip_sas(it.assets[name].href), date=str(it.properties.get("end_datetime", ""))[:10]))
    gtm = np.zeros((h, w), "uint8")
    lock = open(RAW / ".tm_lock", "w")
    fcntl.flock(lock, fcntl.LOCK_EX)                  # one process downloads / extracts at a time
    try:
        CH.fetch_tidal_marsh()
        tiles = CH.tm_tiles(bbox)
    finally:
        fcntl.flock(lock, fcntl.LOCK_UN)
    for p in tiles:
        gtm = np.where(gtm == 0, warp(str(p), crs, t, w, h, nodata=0, signed=False), gtm)
        items.append(dict(source="Global tidal marshes 2020 v2.6", item_id=p.name, asset="Final_Rasters/" + p.name,
                          href=f"https://zenodo.org/api/records/{CH.TM_RECORD}/files/tidal_marsh_v2_6.zip/content",
                          date=str(TM_MAP_YEAR)))
    np.savez_compressed(cache, wc=wc, gtm=gtm, occ=occ, trans=trans)
    meta.write_text(json.dumps(items))
    return wc, gtm, occ, trans, items


# ----------------------------------------------------------------------------- Sentinel-2
def s2_scenes(loc_id: str, bbox, season: str):
    cat = catalog()
    found = {}
    for a, b in S2_SEASONS[season]:
        for it in retry(lambda: list(cat.search(collections=["sentinel-2-l2a"], bbox=bbox, datetime=f"{a}/{b}",
                                                query={"eo:cloud_cover": {"lte": S2_MAX_CLOUD}}).items()), "s2 search"):
            if it.datetime.month in S2_MONTHS[season]:
                found[it.id] = it
    rows = [dict(location_id=loc_id, season=season, item_id=i.id, datetime=i.datetime.isoformat(),
                 eo_cloud_cover=i.properties.get("eo:cloud_cover"), mgrs_tile=i.properties.get("s2:mgrs_tile"),
                 processing_baseline=i.properties.get("s2:processing_baseline"), used=False, skip_reason="")
            for i in found.values()]
    inv = pd.DataFrame(rows)
    if inv.empty:
        return inv, []
    inv = inv.sort_values(["mgrs_tile", "eo_cloud_cover", "item_id"])
    inv["rank_in_tile"] = inv.groupby("mgrs_tile").cumcount() + 1
    inv.loc[inv.rank_in_tile > S2_CAP, "skip_reason"] = f"beyond cap of {S2_CAP} least-cloudy scenes per MGRS tile"
    sel = inv[inv.rank_in_tile <= S2_CAP].item_id.tolist()
    return inv.reset_index(drop=True), [found[i] for i in sel]


def read_scene(it, crs, t, w, h):
    """NDVI (float32, NaN where not clear) and water flag (0/1/255 not clear) for one scene on the frame."""
    base = float(str(it.properties.get("s2:processing_baseline", "0")).split(".")[0] or 0)
    off = S2_BASELINE_OFFSET if base >= 4 else 0.0
    rd = lambda k, rs: warp(it.assets[k].href, crs, t, w, h, rs, 0)            # noqa: E731
    scl = rd("SCL", Resampling.nearest)
    clear = np.isin(scl, SCL_KEEP)
    if not clear.any():
        return None
    b4, b8 = rd("B04", Resampling.nearest), rd("B08", Resampling.nearest)
    b3, b11 = rd("B03", Resampling.nearest), rd("B11", Resampling.bilinear)
    clear &= (b4 > 0) & (b8 > 0) & (b3 > 0) & (b11 > 0)
    f = lambda a: np.maximum(a.astype("float32") + off, 0.0) * 1e-4              # noqa: E731
    r4, r8, r3, r11 = f(b4), f(b8), f(b3), f(b11)
    with np.errstate(all="ignore"):
        ndvi = (r8 - r4) / (r8 + r4)
        mndwi = (r3 - r11) / (r3 + r11)
    ok = clear & np.isfinite(ndvi) & np.isfinite(mndwi)
    ndvi[~ok] = np.nan
    water = np.where(ok, (mndwi > 0).astype("uint8"), 255).astype("uint8")
    return ndvi.astype("float32"), water


def s2_products(loc_id: str, g: pd.DataFrame, season: str, refresh: bool):
    """Per-pixel median NDVI, water frequency and clear count on the full ancillary frame (NaN outside the S2 box)."""
    cache, invf = RAW / f"s2_{season}_{loc_id}.npz", RAW / f"s2inv_{season}_{loc_id}.csv"
    if cache.exists() and invf.exists() and not refresh:
        z = np.load(cache)
        return {k: z[k] for k in ("ndvi", "wfreq", "ncl")}, pd.read_csv(invf), ""
    crs = g.crs.iloc[0]
    ax0, ay1, aw, ah, _ = frame(g, PAD)
    sx0, sy1, sw, sh, st = frame(g, S2_MARGIN)
    bbox = list(transform_bounds(crs, "EPSG:4326", sx0, sy1 - sh * RES, sx0 + sw * RES, sy1))
    inv, items = s2_scenes(loc_id, bbox, season)
    reason = ""
    prods = None
    if not items:
        reason = "no_s2_scenes"
    else:
        log(loc_id, season, f"{len(items)} scenes, frame {sw}x{sh}")
        stack = np.full((len(items), sh, sw), np.nan, "float32")
        wsum, ncl = np.zeros((sh, sw), "int16"), np.zeros((sh, sw), "int16")
        used = []

        def job(k):
            try:
                return k, read_scene(items[k], crs, st, sw, sh), ""
            except Exception as exc:
                return k, None, f"read failed: {type(exc).__name__}: {str(exc)[:100]}"
        with ThreadPoolExecutor(S2_WORKERS) as ex:
            for n, (k, res, err) in enumerate(ex.map(job, range(len(items)))):
                idx = inv.index[inv.item_id == items[k].id][0]
                if res is None:
                    inv.loc[idx, "skip_reason"] = err or "no clear pixel in the box"
                    continue
                nd, wt = res
                stack[k] = nd
                m = wt != 255
                ncl += m
                wsum += (wt == 1)
                inv.loc[idx, "used"] = True
                used.append(k)
                if (n + 1) % 10 == 0:
                    log(loc_id, season, f"scene {n + 1}/{len(items)}")
        if used:
            med = np.full((sh, sw), np.nan, "float32")
            for r in range(0, sh, 200):
                with np.errstate(all="ignore"):
                    blk = stack[:, r:r + 200]
                    med[r:r + 200] = np.nanmedian(blk, axis=0)
            del stack
            with np.errstate(all="ignore"):
                wf = np.where(ncl > 0, wsum / np.maximum(ncl, 1), np.nan).astype("float32")
            med[ncl < S2_MIN_CLEAR] = np.nan
            wf[ncl < S2_MIN_CLEAR] = np.nan
            r0, c0 = int(round((ay1 - sy1) / RES)), int(round((sx0 - ax0) / RES))
            prods = {k: np.full((ah, aw), np.nan if k != "ncl" else 0, "float32" if k != "ncl" else "int16")
                     for k in ("ndvi", "wfreq", "ncl")}
            prods["ndvi"][r0:r0 + sh, c0:c0 + sw] = med
            prods["wfreq"][r0:r0 + sh, c0:c0 + sw] = wf
            prods["ncl"][r0:r0 + sh, c0:c0 + sw] = ncl
        else:
            reason = "s2_read_failed"
    RAW.mkdir(parents=True, exist_ok=True)
    inv.to_csv(invf, index=False)
    if prods is not None:
        np.savez_compressed(cache, **prods)
    return prods, inv, reason


# ----------------------------------------------------------------------------- features
def conn_features(water: np.ndarray, r0: int, c0: int) -> dict:
    """Connectivity of the cell's JRC water in the 2 km window (200 x 200 px), 8-connectivity."""
    half = int(WIN_HALF / RES) - NPX // 2                                          # 95 px beyond the cell on each side
    win = water[r0 - half:r0 + NPX + half, c0 - half:c0 + NPX + half]
    lab, n = ndimage.label(win, structure=np.ones((3, 3), int))
    cell = lab[half:half + NPX, half:half + NPX]
    ids = cell[cell > 0]
    if ids.size == 0:
        return {}
    area_ha = np.bincount(lab.ravel(), minlength=n + 1) * RES * RES / 1e4
    border = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    touches = np.isin(np.arange(n + 1), border[border > 0])
    open_c = touches | (area_ha >= CONN_LARGE_HA)
    small = (area_ha < CONN_SMALL_HA) & ~touches
    return {"water_open_connected_share": float(open_c[ids].mean()), "water_small_isolated_share": float(small[ids].mean()),
            "water_component_max_ha": float(area_ha[np.unique(ids)].max())}


def features(g, x0, y1, wc, gtm, occ, trans, anc_items, s2, s2_inv, s2_reason, wint, wint_reason):
    land_all = (wc != WC_WATER) & (wc != WC_NODATA)
    jvalid = occ < JRC_NODATA_MIN
    jwater = jvalid & (occ >= JRC_WATER)
    cross = ndimage.generate_binary_structure(2, 1)
    jwater_adj = ndimage.binary_dilation(jwater, structure=cross)
    gtm_marsh = gtm == 1
    gtm_ok = any(i["source"].startswith("Global tidal") for i in anc_items)
    s2w = None
    if s2 is not None:
        s2w = np.nan_to_num(s2["wfreq"], nan=-1.0) >= WFREQ_WATER
        s2w_adj = ndimage.binary_dilation(s2w, structure=cross)
    used = s2_inv[s2_inv.used == True] if s2_inv is not None and len(s2_inv) else None   # noqa: E712
    rows = []
    for p in g.itertuples():
        r0, c0 = cell_rc(int(p.ix), int(p.iy), x0, y1)
        sl = (slice(r0, r0 + NPX), slice(c0, c0 + NPX))
        d = {"point_id": p.point_id, "location_id": p.location_id, "cell_id": p.cell_id, "lat": p.lat, "lon": p.lon,
             "crs": p.crs}
        why = {k: [] for k in GROUPS}
        wcc, lnd = wc[sl], land_all[sl]
        # 1. WorldCover
        d["wc_valid_share"] = float((wcc != WC_NODATA).mean())
        d["wc_water_share"] = float((wcc == WC_WATER).mean())
        for k, cl in WC_LAND_CLASSES.items():
            d[k] = float((wcc[lnd] == cl).mean()) if lnd.any() else NAN
        if d["wc_valid_share"] == 0:
            why["wc"].append("wc_nodata")
        if not lnd.any():
            why["wc"].append("no_wc_land_pixels")
        # 2. tidal marsh
        if gtm_ok:
            d["gtm_share_cell"] = float(gtm_marsh[sl].mean())
            d["gtm_share_land"] = float(gtm_marsh[sl][lnd].mean()) if lnd.any() else NAN
            if not lnd.any():
                why["gtm"].append("no_wc_land_pixels")
        else:
            d["gtm_share_cell"] = d["gtm_share_land"] = NAN
            why["gtm"].append("gtm_tile_missing")
        # 3. JRC
        jv = jvalid[sl]
        d["jrc_valid_share"] = float(jv.mean())
        if jv.mean() >= 0.5:
            o, tr = occ[sl][jv], trans[sl][jv]
            d["jrc_occ_mean"] = float(o.mean())
            d["jrc_water_share"] = float((o >= JRC_WATER).mean())
            d["jrc_seasonal_share"] = float(np.isin(tr, JRC_SEASONAL).mean())
            d["jrc_new_water_share"] = float(np.isin(tr, JRC_NEW).mean())
        else:
            for k in ("jrc_occ_mean", "jrc_water_share", "jrc_seasonal_share", "jrc_new_water_share"):
                d[k] = NAN
            why["jrc"].append("jrc_nodata")
        # 4. connectivity
        cf = {}
        if jv.mean() >= 0.5:
            cf = conn_features(jwater, r0, c0)
            if not cf:
                why["conn"].append("no_jrc_water_in_cell")
        else:
            why["conn"].append("jrc_nodata")
        for k in ("water_open_connected_share", "water_small_isolated_share", "water_component_max_ha"):
            d[k] = cf.get(k, NAN)
        # 5. Sentinel-2
        s2f = s2_features(s2, sl, lnd, gtm_marsh[sl], s2_reason, why["s2"], "s2")
        d.update(s2f)
        d["s2_n_scenes"] = int(len(used)) if used is not None else 0
        d["s2_date_first"] = str(used.datetime.min())[:10] if used is not None and len(used) else ""
        d["s2_date_last"] = str(used.datetime.max())[:10] if used is not None and len(used) else ""
        # optional winter amplitude
        if wint is not None or wint_reason != "not_requested":
            wf = s2_features(wint, sl, lnd, gtm_marsh[sl], wint_reason, [], "w")
            d["s2_ndvi_winter_land_median"] = wf["w_ndvi_land_median"]
            d["s2_ndvi_amplitude"] = d["s2_ndvi_land_median"] - wf["w_ndvi_land_median"]
            amp_nan = not np.isfinite(d["s2_ndvi_amplitude"])
            d["s2_amplitude_missing_reason"] = (wint_reason or "no_winter_clear_obs") if amp_nan else ""
        else:
            d["s2_ndvi_winter_land_median"] = d["s2_ndvi_amplitude"] = NAN
            d["s2_amplitude_missing_reason"] = "winter_not_computed"
        # 6. contact (cell pixels; neighbours may lie outside the cell)
        nj = ~jwater[sl]
        if jv.mean() >= 0.5:
            d["land_water_contact_px"] = float((jwater_adj[sl] & lnd & nj).sum())
            if gtm_ok:
                d["marsh_water_contact_px"] = float((jwater_adj[sl] & gtm_marsh[sl] & nj).sum())
            else:
                d["marsh_water_contact_px"] = NAN
                why["contact"].append("gtm_tile_missing")
        else:
            d["land_water_contact_px"] = d["marsh_water_contact_px"] = NAN
            why["contact"].append("jrc_nodata")
        if s2 is not None and gtm_ok:
            d["marsh_s2water_contact_px"] = float((s2w_adj[sl] & gtm_marsh[sl] & ~s2w[sl]).sum())
        else:
            d["marsh_s2water_contact_px"] = NAN
            why["contact"].append(s2_reason or "no_s2_clear_obs" if s2 is None else "gtm_tile_missing")
        for k in GROUPS:
            d[f"{k}_missing_reason"] = ";".join(dict.fromkeys(why[k]))
        d["wc_covered"] = d["wc_valid_share"] > 0
        d["gtm_covered"] = gtm_ok
        d["jrc_covered"] = bool(jv.mean() >= 0.5)
        d["s2_covered"] = bool(np.isfinite(d["s2_ndvi_land_median"]) or np.isfinite(d["s2_water_freq_mean"]))
        rows.append(d)
    return pd.DataFrame(rows)


def s2_features(s2, sl, lnd, marsh, reason, why, pre):
    keys = ["ndvi_land_median", "ndvi_marsh_median", "veg_share_land", "water_freq_mean", "water_share",
            "intertidal_share", "nclear_median"]
    names = {k: (f"s2_{k}" if pre == "s2" else f"{pre}_{k}") for k in keys}
    out = {names[k]: NAN for k in keys}
    if s2 is None:
        why.append(reason or "no_s2_clear_obs")
        return out
    nd, wf, nc = s2["ndvi"][sl], s2["wfreq"][sl], s2["ncl"][sl]
    vw = np.isfinite(wf)
    if vw.any():
        out[names["water_freq_mean"]] = float(wf[vw].mean())
        out[names["water_share"]] = float((wf[vw] >= WFREQ_WATER).mean())
        out[names["intertidal_share"]] = float(((wf[vw] >= WFREQ_LO) & (wf[vw] <= WFREQ_HI)).mean())
        out[names["nclear_median"]] = float(np.median(nc))
    vl = lnd & np.isfinite(nd)
    if vl.any():
        out[names["ndvi_land_median"]] = float(np.median(nd[vl]))
        out[names["veg_share_land"]] = float((nd[vl] >= NDVI_VEG).mean())
    vm = vl & marsh
    if vm.any():
        out[names["ndvi_marsh_median"]] = float(np.median(nd[vm]))
    elif vl.any():
        why.append("no_gtm_marsh_land_pixels_with_s2")
    if not vw.any():
        why.append("no_s2_clear_obs")
    elif not lnd.any():
        why.append("no_wc_land_pixels")
    elif not vl.any():
        why.append("no_s2_clear_obs_on_land")
    return out


def run_location(loc_id: str, pts: pd.DataFrame, winter: bool, refresh: bool):
    g = pts[pts.location_id == loc_id].reset_index(drop=True)
    log(loc_id, len(g), "points")
    wc, gtm, occ, trans, items = ancillary(loc_id, g, refresh)
    x0, y1, _, _, _ = frame(g, PAD)
    s2, inv, s2r = None, None, ""
    try:
        s2, inv, s2r = s2_products(loc_id, g, "summer", refresh)
    except Exception as exc:                                   # record NaN + reason and continue
        s2r = f"s2_failed:{type(exc).__name__}"
        log(loc_id, "S2 failed", exc)
    wi, wr = None, "not_requested"
    if winter and s2 is not None:
        try:
            wi, _, wr = s2_products(loc_id, g, "winter", refresh)
            wr = wr or ""
        except Exception as exc:
            wr = f"s2_winter_failed:{type(exc).__name__}"
    df = features(g, x0, y1, wc, gtm, occ, trans, items, s2, inv, s2r, wi, wr)
    RAW.mkdir(parents=True, exist_ok=True)
    df.to_csv(RAW / f"features_{loc_id}.csv", index=False)
    if inv is None:
        inv = pd.DataFrame()
    pd.DataFrame(items).assign(location_id=loc_id).to_csv(RAW / f"items_{loc_id}.csv", index=False)
    log(loc_id, "done")


# ----------------------------------------------------------------------------- merge and checks
def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def merge(pts: pd.DataFrame):
    OUT.mkdir(parents=True, exist_ok=True)
    locs = [k for k in BM.LOCATIONS if (RAW / f"features_{k}.csv").exists()]
    feat = pd.concat([pd.read_csv(RAW / f"features_{k}.csv", keep_default_na=False, na_values=[""]) for k in locs])
    feat = feat.round(6)
    for c in [f"{k}_missing_reason" for k in GROUPS] + ["s2_amplitude_missing_reason", "s2_date_first", "s2_date_last"]:
        feat[c] = feat[c].fillna("")
    feat.to_csv(OUT / "habitat_evidence.csv", index=False, lineterminator="\n")
    inv = pd.concat([pd.read_csv(RAW / f"s2inv_summer_{k}.csv") for k in locs if (RAW / f"s2inv_summer_{k}.csv").exists()],
                    ignore_index=True)
    inv = inv.rename(columns={"location_id": "location", "eo_cloud_cover": "eo:cloud_cover"})
    inv.to_csv(OUT / "s2_scene_inventory.csv", index=False, lineterminator="\n")
    src = []
    for k in locs:
        src.append(pd.read_csv(RAW / f"items_{k}.csv"))
        u = inv[(inv.location == k) & (inv.used == True)]                              # noqa: E712
        src.append(pd.DataFrame({"source": "Sentinel-2 L2A (sentinel-2-l2a)", "location_id": k, "item_id": u.item_id,
                                 "asset": "B03,B04,B08,B11,SCL", "href": "https://planetarycomputer.microsoft.com/api/stac/v1/collections/sentinel-2-l2a/items/" + u.item_id,
                                 "date": u.datetime.str[:10]}))
    src = pd.concat(src, ignore_index=True)
    src = pd.concat([pd.DataFrame([{"source": "Global tidal marshes 2020 v2.6 (archive)", "location_id": "all",
                                    "item_id": "tidal_marsh_v2_6.zip", "asset": "zip",
                                    "href": f"https://zenodo.org/api/records/{CH.TM_RECORD}/files/tidal_marsh_v2_6.zip/content",
                                    "date": TM_RECORD_DATE}]), src], ignore_index=True)
    src = src[["source", "location_id", "item_id", "asset", "href", "date"]]
    src.to_csv(OUT / "source_items.csv", index=False, lineterminator="\n")
    # checks
    chk = feat.merge(pts[["point_id", "tm_share_land", "lat", "lon"]], on="point_id", suffixes=("", "_inv"))
    diff = (chk.gtm_share_land - chk.tm_share_land).abs()
    print("rows", len(feat), "of", len(pts))
    print("gtm_share_land vs tm_share_land: max abs diff %.4f, mean %.4f, n>0.05: %d, n>0.10: %d, NaN: %d" % (
        diff.max(), diff.mean(), (diff > 0.05).sum(), (diff > 0.10).sum(), int(diff.isna().sum())))
    print("max |lat/lon - inventory| (deg): %.2e %.2e" % ((chk.lat - chk.lat_inv).abs().max(), (chk.lon - chk.lon_inv).abs().max()))
    feat_cols = [c for c in feat.columns if c not in ("point_id", "location_id", "cell_id", "lat", "lon", "crs")
                 and not c.endswith("_reason") and not c.startswith("s2_date")]
    groups = {"wc": [c for c in feat_cols if c.startswith("wc_")], "gtm": [c for c in feat_cols if c.startswith("gtm_")],
              "jrc": [c for c in feat_cols if c.startswith("jrc_")],
              "conn": [c for c in feat_cols if c.startswith("water_")],
              "s2": [c for c in feat_cols if c.startswith("s2_") and "amplitude" not in c and "winter" not in c],
              "contact": [c for c in feat_cols if c.endswith("_contact_px")]}
    bad = 0
    for k, cols in groups.items():
        nanrow = feat[cols].isna().any(axis=1)
        bad += int((nanrow & (feat[f"{k}_missing_reason"] == "")).sum())
    amp = feat[["s2_ndvi_amplitude", "s2_ndvi_winter_land_median"]].isna().any(axis=1) & (feat.s2_amplitude_missing_reason == "")
    print("rows with a NaN feature and no reason:", bad + int(amp.sum()))
    summ = feat.groupby("location_id", sort=False).agg(
        n=("point_id", "size"), wc_ok=("wc_covered", "sum"), gtm_ok=("gtm_covered", "sum"), jrc_ok=("jrc_covered", "sum"),
        s2_ok=("s2_covered", "sum"), s2_scenes=("s2_n_scenes", "max"), first=("s2_date_first", "min"),
        last=("s2_date_last", "max"), no_conn=("conn_missing_reason", lambda s: int((s != "").sum())),
        no_marsh_ndvi=("s2_ndvi_marsh_median", lambda s: int(s.isna().sum())))
    print(summ.to_string())
    for k in GROUPS:
        print(k, feat[f"{k}_missing_reason"].replace("", np.nan).dropna().value_counts().to_dict())
    names = ["habitat_evidence.csv", "s2_scene_inventory.csv", "source_items.csv"]
    if (OUT / "SOURCE.md").exists():
        names.append("SOURCE.md")
    (OUT / "SHA256SUMS.txt").write_text("".join(f"{sha256(OUT / n)}  {n}\n" for n in names), encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--merge-only", action="store_true")
    ap.add_argument("--winter", action="store_true", help="also compute winter (Dec-Feb) NDVI for s2_ndvi_amplitude")
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args(argv)
    RAW.mkdir(parents=True, exist_ok=True)
    pts = pd.read_csv(POINTS)
    pts = pts[pts.location_id.isin(BM.LOCATIONS)]
    if not a.merge_only:
        for loc_id in a.only or list(BM.LOCATIONS):
            run_location(loc_id, pts, a.winter, a.refresh)
    if a.only is None or a.merge_only:
        merge(pts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
