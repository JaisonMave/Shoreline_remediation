"""E-V75-3a (preregistered, docs/autonomous/EXPERIMENT_REGISTER.csv): descriptive Landsat 8/9 monitoring pilot.

Per in-scope 100 m NAIP edge cell of six fixed cell_2km blocks, per year 2014-2024 (April-October, cloud < 30 %):
water fraction (share of 30 m pixels whose annual median MNDWI > 0, fixed threshold ASSUMED) and NDVI (mean of pixel
annual medians), with the clear-scene count and the pixel support. QA_PIXEL clear = fill, dilated cloud, cirrus, cloud
and shadow bits unset. A pixel-year needs >= 3 clear scenes. Cell ids are UTM 15N 100 m indices "ix_iy"; a 30 m pixel
belongs to the cell containing its centre.

Indicators only: no forecast, no oil or PAH inference. Tide stage is not controlled (no tide data; the scenes used were acquired
16:25-16:32 UTC, every 16 days per sensor), so water fraction mixes tide and land change.

Run: python validation/v7_5_monitoring_pilot.py   (public data, Microsoft Planetary Computer; no key needed)
"""
from __future__ import annotations

import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

OUT = ROOT / "results/v7_5_monitoring"
BLOCKS = ("405_1631", "406_1624", "415_1633", "417_1630", "351_1616", "365_1619")
YEARS = range(2014, 2025)
RES, CELL, MARGIN, MIN_SCENES, MIN_YEARS = 30.0, 100, 200, 3, 6
UTM = "EPSG:32615"
BANDS = ("green", "red", "nir08", "swir16")
QA_BAD = (1 << 0) | (1 << 1) | (1 << 2) | (1 << 3) | (1 << 4)   # fill, dilated cloud, cirrus, cloud, shadow


def scale(a):
    a = a.astype("float32")
    a[a == 0] = np.nan
    return a * 2.75e-5 - 0.2


def block_grid(cells: pd.DataFrame):
    from rasterio.transform import from_origin
    x0, x1 = cells.ix.min() * CELL - MARGIN, (cells.ix.max() + 1) * CELL + MARGIN
    y0, y1 = cells.iy.min() * CELL - MARGIN, (cells.iy.max() + 1) * CELL + MARGIN
    W, H = int(np.ceil((x1 - x0) / RES)), int(np.ceil((y1 - y0) / RES))
    return from_origin(x0, y1, RES, RES), W, H, (x0, y0, x1, y1)


def ll_bbox(bounds):
    from pyproj import Transformer
    t = Transformer.from_crs(UTM, "EPSG:4326", always_xy=True)
    xs, ys = t.transform([bounds[0], bounds[2], bounds[0], bounds[2]], [bounds[1], bounds[1], bounds[3], bounds[3]])
    return [min(xs), min(ys), max(xs), max(ys)]


def read_scene(item, T, W, H):
    import planetary_computer as pc
    from landsat_edge_fraction import warp
    qa = warp(pc.sign(item.assets["qa_pixel"].href), T, W, H)
    clear = (qa > 0) & ((qa & QA_BAD) == 0)
    if clear.sum() == 0:
        return None
    b = {k: scale(warp(pc.sign(item.assets[k].href), T, W, H)) for k in BANDS}
    with np.errstate(invalid="ignore", divide="ignore"):
        mndwi = (b["green"] - b["swir16"]) / (b["green"] + b["swir16"])
        ndvi = (b["nir08"] - b["red"]) / (b["nir08"] + b["red"])
    mndwi[~clear] = np.nan
    ndvi[~clear] = np.nan
    return mndwi, ndvi


def run_block(block: str, cells: pd.DataFrame, cat) -> tuple[list, list]:
    T, W, H, bounds = block_grid(cells)
    bbox = ll_bbox(bounds)
    px = (np.arange(W) + 0.5) * RES + bounds[0]
    py = bounds[3] - (np.arange(H) + 0.5) * RES
    cx, cy = np.meshgrid(np.floor(px / CELL).astype(int), np.floor(py / CELL).astype(int))
    cell_of = np.char.add(np.char.add(cx.astype(str), "_"), cy.astype(str))
    wanted = set(cells.cell)
    rows, scenes = [], []
    for year in YEARS:
        items = list(cat.search(collections=["landsat-c2-l2"], bbox=bbox, datetime=f"{year}-04-01/{year}-10-31",
                                query={"eo:cloud_cover": {"lt": 30},
                                       "platform": {"in": ["landsat-8", "landsat-9"]}}).items())
        with ThreadPoolExecutor(6) as ex:
            res = list(ex.map(lambda it: read_scene(it, T, W, H), items))
        good = [(it, r) for it, r in zip(items, res) if r is not None]
        for it, _ in good:
            scenes.append({"block": block, "year": year, "scene": it.id, "datetime": it.properties.get("datetime"),
                           "platform": it.properties.get("platform"), "cloud_cover": it.properties.get("eo:cloud_cover")})
        if not good:
            continue
        m = np.stack([r[0] for _, r in good])
        v = np.stack([r[1] for _, r in good])
        n = np.sum(~np.isnan(m), axis=0)
        with np.errstate(all="ignore"):
            mm, vm = np.nanmedian(m, axis=0), np.nanmedian(v, axis=0)
        ok = n >= MIN_SCENES
        df = pd.DataFrame({"cell": cell_of[ok], "water": (mm[ok] > 0).astype(float), "ndvi": vm[ok], "n": n[ok]})
        df = df[df.cell.isin(wanted)]
        for cell, g in df.groupby("cell"):
            rows.append({"block": block, "cell": cell, "year": year, "water_fraction": round(float(g.water.mean()), 4),
                         "ndvi": round(float(g.ndvi.mean()), 4), "n_pixels": int(len(g)),
                         "median_clear_scenes": float(g.n.median()), "n_scenes_searched": len(items)})
    return rows, scenes


def theil_sen(years, values):
    s = [(values[j] - values[i]) / (years[j] - years[i]) for i in range(len(years)) for j in range(i + 1, len(years))]
    return float(np.median(s))


def main() -> dict:
    import planetary_computer as pc
    import pystac_client
    from scipy.stats import spearmanr

    sites = pd.read_csv(ROOT / "data/demo/p5_sites.csv", dtype={"cell": str, "cell_2km": str})
    sites = sites[(sites.status == "in_scope") & sites.cell_2km.isin(BLOCKS)].copy()
    ij = sites.cell.str.split("_", expand=True).astype(int)
    sites["ix"], sites["iy"] = ij[0], ij[1]
    cat = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1", modifier=pc.sign_inplace)
    rows, scenes = [], []
    for b in BLOCKS:
        r, s = run_block(b, sites[sites.cell_2km == b], cat)
        rows += r
        scenes += s
        print(b, len(r), "cell-years", len(s), "clear scenes", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    cy = pd.DataFrame(rows).sort_values(["block", "cell", "year"])
    cy.to_csv(OUT / "cell_year_indicators.csv", index=False)
    pd.DataFrame(scenes).sort_values(["block", "year", "scene"]).to_csv(OUT / "scenes_used.csv", index=False)

    trends = []
    for cell, g in cy.groupby("cell"):
        if g.year.nunique() >= MIN_YEARS:
            trends.append({"cell": cell, "block": g.block.iloc[0], "n_years": int(g.year.nunique()),
                           "water_fraction_trend_per_yr": theil_sen(list(g.year), list(g.water_fraction)),
                           "ndvi_trend_per_yr": theil_sen(list(g.year), list(g.ndvi))})
    tr = pd.DataFrame(trends).merge(sites[["cell", "basin", "observed_rate", "pre_rate"]], on="cell", how="left")
    tr.to_csv(OUT / "cell_trends.csv", index=False)
    rho = spearmanr(tr.water_fraction_trend_per_yr, tr.observed_rate, nan_policy="omit") if len(tr) > 5 else None
    summary = {
        "experiment_id": "E-V75-3a", "status": "DESCRIPTIVE",
        "n_cells_in_blocks": int(len(sites)), "n_cell_years": int(len(cy)), "n_cells_with_trend": int(len(tr)),
        "n_clear_scene_block_years": int(len(scenes)),
        "median_pixels_per_cell": float(cy.n_pixels.median()) if len(cy) else None,
        "median_clear_scenes_per_pixel_year": float(cy.median_clear_scenes.median()) if len(cy) else None,
        "spearman_water_trend_vs_observed_rate_2010s": None if rho is None else
            {"rho": round(float(rho.statistic), 3), "p": float(rho.pvalue), "n": int(tr.observed_rate.notna().sum())},
        "interpretation": ("Descriptive only. observed_rate is the 2010-era NAIP/Landsat edge-loss rate; a positive rho means "
                           "cells that lost more edge then also gained water fraction in 2014-2024. Tide stage is not "
                           "controlled. No forecast is updated and nothing is inferred about oil or PAH."),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    files = ("cell_year_indicators.csv", "scenes_used.csv", "cell_trends.csv", "summary.json")
    (OUT / "SHA256SUMS.txt").write_text("".join(f"{hashlib.sha256((OUT / f).read_bytes()).hexdigest()}  {f}\n"
                                                for f in files), encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
