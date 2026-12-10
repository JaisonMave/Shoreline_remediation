"""X-LT1 data extraction: NAIP land fraction per 100 m cell for a new end year, same rules as naip_edge_extract.py.

Reproduces the procedure that produced data/external/p2/<basin>/cell_land_by_year.csv
(scripts/run_p2_measurements.sh -> scripts/naip_edge_extract.py <cells.gpkg> <dir> --years 2010,2015) and reuses its
classification functions unchanged (imported). Differences (all logistical, none change the classification rules):
  * cells come from data/external/p2/<basin>/cells_10A.csv (cell boxes on the 100 m EPSG:32615 grid) and only 1 km
    blocks that contain P-BENCH cells are read;
  * tile classifiers are cached per basin/year; block results are cached per (basin, year, block) so runs resume;
  * tile-year QC is evaluated at 0.10 (primary) and 0.20 (sensitivity); blocks touching a tile-year dropped at 0.10 but
    kept at 0.20 are recomputed for the 0.20 variant, all other blocks are identical in both variants.
Only land fractions, valid fractions and flight dates are produced. No rates or model results.

Usage: python scripts/v8_3_naip_lt_extract.py BASIN YEARS   (YEARS comma list, e.g. 2010,2015,2023)
"""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import planetary_computer as pc
import pystac_client
import rasterio
from rasterio.transform import from_origin
from scipy import ndimage
from shapely.geometry import box, shape
from sklearn.linear_model import LogisticRegression
from rasterio.enums import Resampling

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import naip_edge_extract as N  # noqa: E402

CACHE = ROOT / "data/raw/v8_3_naip_lt_cache"
THREADS = 4
PB = ROOT / "data/raw/v8_3_naip_lt_cache/pbench_cells.csv"


def log(msg):
    line = f"{time.strftime('%F %T')} {msg}"
    print(line, flush=True)
    with open(CACHE / "progress.log", "a") as f:
        f.write(line + "\n")


def tile_table(basin, cells, years):
    f = CACHE / basin / "tiles_all.pkl"
    cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1")
    bbox = list(cells.to_crs(4326).total_bounds)
    items = [i for i in cat.search(collections=["naip"], bbox=bbox).items() if int(i.properties["naip:year"]) in years]
    tiles = gpd.GeoDataFrame({
        "id": [i.id for i in items], "year": [int(i.properties["naip:year"]) for i in items],
        "date": [i.datetime.date().isoformat() for i in items], "href": [i.assets["image"].href for i in items]},
        geometry=[shape(i.geometry) for i in items], crs=4326).to_crs(32615)
    # STAC search order is kept: it reproduces the tile order (hence overlap precedence) of data/external/p2 exactly
    tiles["quad"] = tiles.id.str[:15]
    return tiles


def classify_tiles(basin, tiles):
    """Per-tile classifiers exactly as naip_edge_extract.main (steps 1a, 1b). Cached as CSV."""
    cache = CACHE / basin / "tile_classifiers_raw.csv"
    if cache.exists():
        old = pd.read_csv(cache)
        have = set(old.id)
    else:
        old, have = None, set()
    todo = tiles[~tiles.id.isin(have)].copy()
    new = []
    if len(todo):
        def threshold(row):
            with rasterio.open(pc.sign(row.href)) as src:
                f = max(1, int(N.COARSE / abs(src.transform.a)))
                red, nir = src.read([1, 4], out_shape=(2, src.height // f, src.width // f), resampling=Resampling.average)
            v = N.ndvi_of(red, nir); ok = np.isfinite(v)
            return N.otsu(v[ok]), N.otsu(nir[ok].astype("float32"), value_range=(0, 256))
        t10 = todo[todo.year == 2010]
        with ThreadPoolExecutor(THREADS) as ex:
            res = list(ex.map(threshold, t10.itertuples()))
        todo["t_ndvi"] = np.nan; todo["t_nir"] = np.nan
        todo.loc[t10.index, "t_ndvi"] = [r[0] for r in res]; todo.loc[t10.index, "t_nir"] = [r[1] for r in res]
        log(f"{basin}: 2010 thresholds for {len(t10)} tiles")
    # 2010 thresholds for all 2010 tiles are needed by later-year training (read from cache or todo)
    all10 = pd.concat([x for x in (old, todo) if x is not None])
    t10_all = all10[all10.year == 2010].drop_duplicates("id")

    def train(row):
        base = t10_all[t10_all.quad == row.quad]
        if base.empty:
            return None
        b10 = base.iloc[0]
        x0, y0, x1, y1 = row.geometry.bounds
        T8 = from_origin(x0, y1, 8.0, 8.0); w, h = int((x1 - x0) / 8), int((y1 - y0) / 8)
        # 2010 base tile geometry is the later tile's footprint grid (as in the original script)
        land10 = N.land_of(*N.read_on_grid(pc.sign(b10.href), T8, w, h, bands=(1, 4)), b10.t_ndvi, b10.t_nir)
        later = N.read_on_grid(pc.sign(row.href), T8, w, h)
        X = N.features(later); ok = np.isfinite(X).all(axis=-1) & (later.sum(axis=0) > 0) & np.isfinite(land10)
        inner_land = ndimage.binary_erosion(land10 == 1, iterations=4) & ok
        inner_water = ndimage.binary_erosion(land10 == 0, iterations=4) & ok
        rng = np.random.default_rng(0)
        pick = lambda m: rng.permutation(np.flatnonzero(m))[:20000]  # noqa: E731
        il, iw = pick(inner_land.ravel()), pick(inner_water.ravel())
        if len(il) < 200 or len(iw) < 200:
            return None
        Xs = np.vstack([X.reshape(-1, 5)[il], X.reshape(-1, 5)[iw]]); ys = np.r_[np.ones(len(il)), np.zeros(len(iw))]
        mu, sd = Xs.mean(0), Xs.std(0) + 1e-6
        half = rng.random(len(ys)) < 0.5
        m = LogisticRegression(class_weight="balanced", max_iter=1000).fit((Xs[half] - mu) / sd, ys[half])
        acc = float(m.score((Xs[~half] - mu) / sd, ys[~half]))
        coef = m.coef_[0] / sd; intercept = float(m.intercept_[0] - (m.coef_[0] * mu / sd).sum())
        land = (X @ coef + intercept >= 0).astype("float32"); land[~ok] = np.nan
        return list(coef), intercept, acc, float(np.nanmean(land)), float(np.nanmean(land10))
    later = todo[todo.year != 2010].copy()
    for c in ("coef", "intercept", "train_accuracy", "land_share", "land_share_2010"):
        todo[c] = np.nan if c != "coef" else None
    todo["coef"] = todo["coef"].astype(object)
    with ThreadPoolExecutor(THREADS) as ex:
        res = list(ex.map(train, later.itertuples()))
    for idx, r in zip(later.index, res):
        if r is not None:
            todo.at[idx, "coef"] = json.dumps([float(x) for x in r[0]]); todo.at[idx, "intercept"] = r[1]
            todo.at[idx, "train_accuracy"] = r[2]; todo.at[idx, "land_share"] = r[3]; todo.at[idx, "land_share_2010"] = r[4]
    out = pd.concat([x for x in (old, todo.drop(columns="geometry")) if x is not None], ignore_index=True)
    out.to_csv(cache, index=False)
    return out


def with_flags(tc, tiles):
    t = tiles.merge(tc.drop(columns=[c for c in ("year", "date", "href", "quad") if c in tc.columns]), on="id", how="left")
    t = gpd.GeoDataFrame(t, geometry=tiles.set_index("id").loc[t.id].geometry.values, crs=tiles.crs)
    dev = (t.land_share - t.land_share_2010).abs()
    has = t.coef.notna()
    t["usable_010"] = (t.year == 2010) | (has & (dev <= 0.10))
    t["usable_020"] = (t.year == 2010) | (has & (dev <= 0.20))
    t["dev"] = dev
    t["coef"] = t.coef.map(lambda s: json.loads(s) if isinstance(s, str) else None)
    return t


def reason(r):
    if r.year == 2010:
        return "used (2010 reference)"
    if not isinstance(r.coef, list):
        return "dropped: no 2010 base tile for quarter-quad or <200 interior land/water training pixels"
    if r.usable_010:
        return "used"
    return "dropped_010: land-share shift %.3f > 0.10" % r.dev + ("; kept at 0.20" if r.usable_020 else "; dropped at 0.20")


def run_blocks(basin, tiles, cells, years, variant):
    col = {"010": "usable_010", "020": "usable_020"}[variant]
    sel = tiles[tiles[col]]
    n = int(N.BLOCK / N.RES); k = int(N.CELL / N.RES)
    bl = cells[["bx", "by"]].drop_duplicates()
    # variant 020 only needs blocks touched by tiles that differ between variants
    diff = tiles[(tiles.usable_020) & (~tiles.usable_010)]
    if variant == "020":
        keep = [b for b in bl.itertuples(index=False)
                if diff.intersects(box(b.bx * N.BLOCK, b.by * N.BLOCK, (b.bx + 1) * N.BLOCK, (b.by + 1) * N.BLOCK)).any()]
        blist = keep
    else:
        blist = list(bl.itertuples(index=False))
    ddir = CACHE / basin / f"blocks_{variant}"; ddir.mkdir(parents=True, exist_ok=True)

    def do_block(b):
        bx, by = b
        T = from_origin(bx * N.BLOCK, (by + 1) * N.BLOCK, N.RES, N.RES)
        geom = box(bx * N.BLOCK, by * N.BLOCK, (bx + 1) * N.BLOCK, (by + 1) * N.BLOCK)
        cs = cells[(cells.bx == bx) & (cells.by == by)]
        for year in years:
            f = ddir / f"{bx}_{by}_{year}.csv"
            if f.exists():
                continue
            land = np.full((n, n), np.nan, dtype="float32"); date = np.full((n, n), "", dtype=object)
            used = []
            for t in sel[(sel.year == year) & sel.intersects(geom)].itertuples():
                lv = N.classify(N.read_on_grid(pc.sign(t.href), T, n, n), t)
                ok = np.isfinite(lv) & np.isnan(land)
                land[ok] = lv[ok]; date[ok] = t.date; used.append(t.id)
            block_land = float(np.nanmean(land)) if np.isfinite(land).any() else np.nan
            rows = []
            for c in cs.itertuples():
                i0 = int((c.ix * N.CELL - bx * N.BLOCK) / N.RES); j0 = int(((by + 1) * N.BLOCK - (c.iy + 1) * N.CELL) / N.RES)
                sub = land[j0:j0 + k, i0:i0 + k]; ds = date[j0:j0 + k, i0:i0 + k]
                good = np.isfinite(sub); d = pd.Series(ds[good]).mode()
                rows.append({"cell": c.cell, "year": year, "land_fraction": float(np.nanmean(sub)) if good.any() else np.nan,
                             "valid_fraction": float(good.mean()), "flight_date": d.iloc[0] if len(d) else None,
                             "block": f"{bx}_{by}", "block_land_fraction": block_land})
            pd.DataFrame(rows).to_csv(f, index=False)
    t0 = time.time()
    with ThreadPoolExecutor(THREADS) as ex:
        for i, _ in enumerate(ex.map(do_block, blist)):
            if i % 50 == 0:
                log(f"{basin} {variant} years={years} block {i}/{len(blist)} ({time.time()-t0:.0f}s)")
    return blist


def assemble(basin, variant, years, blist):
    ddir = CACHE / basin / f"blocks_{variant}"
    parts = [pd.read_csv(ddir / f"{b.bx}_{b.by}_{y}.csv") for b in blist for y in years]
    return pd.concat(parts, ignore_index=True)


def main(basin, years):
    (CACHE / basin).mkdir(parents=True, exist_ok=True)
    allc = pd.read_csv(ROOT / f"data/external/p2/{basin}/cells_10A.csv")
    cells = gpd.GeoDataFrame(allc, geometry=[box(r.ix * 100, r.iy * 100, r.ix * 100 + 100, r.iy * 100 + 100) for r in allc.itertuples()],
                             crs=32615)
    cells["bx"] = (cells.ix * N.CELL // N.BLOCK).astype(int); cells["by"] = (cells.iy * N.CELL // N.BLOCK).astype(int)
    pbench = set(pd.read_csv(PB).query("basin == @basin").cell)
    pcells = cells[cells.cell.isin(pbench)].copy()
    log(f"{basin}: {len(allc)} 10A cells, {len(pcells)} P-BENCH cells, {pcells[['bx','by']].drop_duplicates().shape[0]} blocks")
    allyears = sorted(set(years) | {2010})
    tiles = tile_table(basin, cells, allyears)
    log(f"{basin}: tiles per year {tiles.year.value_counts().sort_index().to_dict()}")
    tc = classify_tiles(basin, tiles)
    tiles = with_flags(tc, tiles)
    tiles["qc_note"] = [reason(r) for r in tiles.itertuples()]
    tiles.drop(columns="geometry").drop(columns="coef").to_csv(CACHE / basin / f"tile_qc_{'_'.join(map(str, years))}.csv", index=False)
    for variant in ("010", "020"):
        blist = run_blocks(basin, tiles, pcells, years, variant)
    log(f"{basin}: years {years} done")


if __name__ == "__main__":
    main(sys.argv[1], [int(y) for y in sys.argv[2].split(",")])
