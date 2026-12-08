"""HT-1.0 revision-3 candidate covariates: wind-weighted directional fetch and lidar elevation, per edge cell.

Both inputs are fixed before each region's cutoff:
- Louisiana training cells (cutoff 2010): 2010 NAIP land map; Grand Isle wind 2005-2009; Louisiana Statewide Lidar
  (LOSCO / LSU Atlas, first flights 1999, 5 m DEM, NAVD88 GEOID99, feet).
- Texas TXY cells (calibration cutoff 2012): 2012 NAIP land map; Eagle Point wind 2006-2011; 2006 TWDB/USGS Galveston
  lidar DTM (USGS 3DEP, 2 m, NAVD88). The same values are used in Tier 2, so the features keep one definition.
No NAIP image after 2012, no lidar flown after 2006 in Texas or 2000s statewide in Louisiana, and no outcome is read.

Steps (each writes into data/raw/ht_rev3/, which Git ignores, except `assemble`):
  land     2010 (LA basins) and 2012 (TX) 16 m land/water rasters, with scripts/exposure_metrics.build_land16
  fetch    16-direction fetch per cell (same rays, cap and start rule as exposure_metrics.py)
  wind     CO-OPS hourly wind; share of wind energy (speed squared) from each of the 16 compass sectors
  elev     median lidar elevation inside each 100 m cell (NAVD88 m) and its share of valid pixels
  assemble data/external/ht_rev3/cell_covariates.csv, wind_sectors.csv, SHA256SUMS.txt
Elevation is used relative to the median of its own site's cells (a basin in Louisiana, the TXY footprint in Texas):
the two lidar surveys use different geoid models and epochs, and the CO-OPS stations publish no NAVD88 tie, so only
within-site differences are comparable; the site term absorbs the level.
Usage: python scripts/ht_rev3_covariates.py {land,fetch,wind,elev,assemble,all} [--region la|tx|both]
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
RAW = ROOT / "data" / "raw" / "ht_rev3"
OUT = ROOT / "data" / "external" / "ht_rev3"
LA_BASINS = ("barataria", "breton", "terrebonne")
CELL, RES, FETCH_CAP = 100, 16.0, 10000.0
BEARINGS = np.arange(0, 360, 22.5)                       # compass bearing of each ray / wind sector (from-direction)
COOPS = "https://api.tidesandcurrents.noaa.gov"
APP = "shoreline_research"
WIND = {"la": {"station": "8761724", "name": "Grand Isle, LA", "years": range(2005, 2010)},
        "tx": {"station": "8771013", "name": "Eagle Point, Galveston Bay, TX", "years": range(2006, 2012)}}
LSU_DEM = "https://data.ga.lsu.edu/lidar/2000_state/la_lidar_dem/{quad}{qq}_dem.zip"
LSU_QUADS = "https://maps.ga.lsu.edu/data/la_lidar_quads_LSU_2016A.geojson"
TX_LIDAR_PROJECT = "TX_Galveston_2006"
FT = 0.3048


def la_cells(basin: str) -> pd.DataFrame:
    return pd.read_csv(ROOT / "data" / "external" / "p2" / basin / "cells_10A.csv")


def tx_cells() -> pd.DataFrame:
    c = pd.read_csv(ROOT / "data" / "external" / "txy_marsh_v2" / "prefeatures.csv")
    return c.rename(columns={"cell_id": "cell"})


def regions(which: str):
    out = []
    if which in ("la", "both"):
        out += [(b, 2010, la_cells(b)) for b in LA_BASINS]
    if which in ("tx", "both"):
        out += [("texas", 2012, tx_cells())]
    return out


# ---------------------------------------------------------------------------------------------------------------
# land and fetch

def step_land(which: str) -> None:
    import rasterio
    from exposure_metrics import build_land16
    RAW.mkdir(parents=True, exist_ok=True)
    for name, year, cells in regions(which):
        path = RAW / f"land16_{name}_{year}.tif"
        if path.exists():
            print("exists", path.name, flush=True)
            continue
        land, T, n = build_land16(cells, year=year)
        with rasterio.open(path, "w", driver="GTiff", height=land.shape[0], width=land.shape[1], count=1, dtype="float32",
                           crs="EPSG:32615", transform=T, nodata=np.nan, compress="deflate") as dst:
            dst.write(land, 1)
            dst.update_tags(source="USDA NAIP via Planetary Computer", naip_year=str(year), tiles=str(n))
        print(f"{name} {year}: {n} NAIP tiles, valid share {np.isfinite(land).mean():.3f}", flush=True)


def directional_fetch(land: np.ndarray, T, cells: pd.DataFrame) -> np.ndarray:
    """(n_cells, 16) fetch in metres towards each compass bearing; rule of exposure_metrics.py: start after the first
    water pixel along the ray, stop at the next land pixel, cap 10 km, leaving the raster counts as open water."""
    H, W = land.shape
    cx = ((cells.ix * CELL + CELL / 2 - T.c) / RES).astype(int).clip(0, W - 1).values
    cy = ((T.f - (cells.iy * CELL + CELL / 2)) / RES).astype(int).clip(0, H - 1).values
    is_land = np.nan_to_num(land, nan=0.0) >= 0.5
    steps = np.arange(1, int(FETCH_CAP / RES) + 1)
    out = np.zeros((len(cells), len(BEARINGS)))
    for k, b in enumerate(np.deg2rad(BEARINGS)):
        dx, dy = np.sin(b), -np.cos(b)
        px = cx[:, None] + np.outer(np.ones(len(cx)), steps) * dx
        py = cy[:, None] + np.outer(np.ones(len(cy)), steps) * dy
        inside = (px >= 0) & (px < W) & (py >= 0) & (py < H)
        hit = np.zeros(px.shape, dtype=bool)
        hit[inside] = is_land[py[inside].astype(int), px[inside].astype(int)]
        seen_water = np.cumsum(~hit & inside, axis=1) > 0
        blocked = hit & seen_water
        first = np.where(blocked.any(axis=1), blocked.argmax(axis=1), len(steps) - 1)
        start = np.where(seen_water.any(axis=1), seen_water.argmax(axis=1), first)
        out[:, k] = np.clip((first - start) * RES, 0, FETCH_CAP)
    return out


def step_fetch(which: str) -> None:
    import rasterio
    for name, year, cells in regions(which):
        with rasterio.open(RAW / f"land16_{name}_{year}.tif") as src:
            land, T = src.read(1), src.transform
        f = directional_fetch(land, T, cells)
        df = pd.DataFrame(f, columns=[f"fetch_{int(b):03d}" for b in BEARINGS])
        df.insert(0, "cell", cells.cell.astype(str).values)
        df.to_csv(RAW / f"fetch16_{name}.csv", index=False, float_format="%.1f")
        print(name, "mean fetch", round(float(f.mean()), 1), flush=True)


# ---------------------------------------------------------------------------------------------------------------
# wind and datums

def step_wind(which: str) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for reg in (["la", "tx"] if which == "both" else [which]):
        cfg, frames = WIND[reg], []
        for y in cfg["years"]:
            url = (f"{COOPS}/api/prod/datagetter?product=wind&station={cfg['station']}&begin_date={y}0101&end_date={y}1231"
                   f"&interval=h&units=metric&time_zone=gmt&format=csv&application={APP}")
            r = requests.get(url, timeout=300)
            r.raise_for_status()
            frames.append(pd.read_csv(io.StringIO(r.text), skipinitialspace=True))
            print(reg, y, len(frames[-1]), flush=True)
        df = pd.concat(frames, ignore_index=True)
        df.to_csv(RAW / f"wind_{reg}_{cfg['station']}.csv", index=False)


def wind_sectors(reg: str) -> pd.DataFrame:
    cfg = WIND[reg]
    w = pd.read_csv(RAW / f"wind_{reg}_{cfg['station']}.csv")
    w.columns = [c.strip() for c in w.columns]
    spd, dirn = pd.to_numeric(w["Speed"], errors="coerce"), pd.to_numeric(w.iloc[:, 2], errors="coerce")
    ok = spd.notna() & dirn.notna() & (spd > 0)
    sector = ((dirn[ok] + 11.25) // 22.5).astype(int) % 16
    e = (spd[ok] ** 2).groupby(sector).sum().reindex(range(16), fill_value=0.0)
    return pd.DataFrame({"region": reg, "station": cfg["station"], "bearing_from": BEARINGS,
                         "energy_share": (e / e.sum()).values, "hours": sector.value_counts().reindex(range(16), fill_value=0).values,
                         "valid_hours_total": int(ok.sum()), "years": f"{min(cfg['years'])}-{max(cfg['years'])}"})


# ---------------------------------------------------------------------------------------------------------------
# elevation

MIN_GROUND_M2 = 500.0         # a cell needs at least this much non-flattened lidar ground to get an elevation
FLAT_SHARE = 0.05             # an exact value covering more than this share of a survey is hydro-flattened water


def flattened_values(arr: np.ndarray, share: float = FLAT_SHARE) -> np.ndarray:
    """Exact values that blanket more than `share` of the valid pixels: hydro-flattened water surfaces (the 2000
    Louisiana DEM sets water to 0.28 ft). Natural ground almost never repeats one value that often."""
    v = arr[np.isfinite(arr)]
    if v.size == 0:
        return np.array([])
    vals, n = np.unique(v, return_counts=True)
    return vals[n > share * v.size]


def _cell_stats(cells: pd.DataFrame, read_window, pixel_m2: float) -> pd.DataFrame:
    rows = []
    for c in cells.itertuples():
        x0, y0 = c.ix * CELL, c.iy * CELL
        v = read_window(x0, y0, x0 + CELL, y0 + CELL)
        v = v[np.isfinite(v)] if v is not None else np.array([])
        ok = v.size * pixel_m2 >= MIN_GROUND_M2
        rows.append({"cell": str(c.cell), "elev_navd88_m": float(np.median(v)) if ok else np.nan,
                     "elev_ground_m2": float(v.size * pixel_m2)})
    return pd.DataFrame(rows)


def step_elev(which: str) -> None:
    import geopandas as gpd
    import rasterio
    from rasterio.warp import Resampling, reproject
    if which in ("la", "both"):
        q = gpd.read_file(LSU_QUADS)
        d = RAW / "la_lidar2000"
        d.mkdir(parents=True, exist_ok=True)
        for basin in LA_BASINS:
            cells = la_cells(basin)
            pts = gpd.GeoDataFrame(cells, geometry=gpd.points_from_xy(cells.ix * CELL + 50, cells.iy * CELL + 50), crs=32615).to_crs(q.crs)
            hit = q.loc[sorted(gpd.sjoin(pts, q, predicate="within").index_right.unique())]
            srcs = []
            for r in hit.itertuples():
                z = d / f"{r.QUAD}{r.QQ}_dem.zip"
                if not z.exists():
                    resp = requests.get(LSU_DEM.format(quad=r.QUAD, qq=r.QQ), timeout=300)
                    if resp.status_code != 200:
                        print("missing panel", z.name, resp.status_code, flush=True)
                        continue
                    z.write_bytes(resp.content)
                with zipfile.ZipFile(z) as zf:
                    name = next(n for n in zf.namelist() if n.lower().endswith(".dem"))
                    tgt = d / name
                    if not tgt.exists():
                        tgt.write_bytes(zf.read(name))
                srcs.append(rasterio.open(tgt))
            if not srcs:
                pd.DataFrame({"cell": cells.cell.astype(str), "elev_navd88_m": np.nan, "elev_ground_m2": 0.0}).to_csv(
                    RAW / f"elev_{basin}.csv", index=False)
                continue
            x0, y1 = cells.ix.min() * CELL - 200, (cells.iy.max() + 1) * CELL + 200
            x1, y0 = (cells.ix.max() + 1) * CELL + 200, cells.iy.min() * CELL - 200
            W, H = int((x1 - x0) / 5), int((y1 - y0) / 5)
            from rasterio.transform import from_origin
            T = from_origin(x0, y1, 5, 5)
            grid = np.full((H, W), np.nan, dtype="float32")
            removed = []
            for sr in srcs:                            # per panel: the flattened water value differs slightly by panel
                a = sr.read(1).astype("float32")
                a[a <= -32767] = np.nan
                flat = flattened_values(a)
                a[np.isin(a, flat)] = np.nan
                removed += [round(float(v), 4) for v in flat]
                tmp = np.full((H, W), np.nan, dtype="float32")
                reproject(a, tmp, src_transform=sr.transform, src_crs=sr.crs or "EPSG:26915", dst_transform=T,
                          dst_crs="EPSG:32615", resampling=Resampling.nearest, src_nodata=np.nan, dst_nodata=np.nan)
                put = np.isnan(grid) & np.isfinite(tmp)
                grid[put] = tmp[put]
                sr.close()
            print(basin, "flattened values removed (ft), by panel:", sorted(set(removed)), flush=True)
            grid = grid * FT                                   # feet to metres

            def rw(a, b, c, e, grid=grid, T=T):
                cols = slice(int((a - T.c) / 5), int((c - T.c) / 5))
                rows = slice(int((T.f - e) / 5), int((T.f - b) / 5))
                return grid[rows, cols].ravel()
            _cell_stats(cells, rw, 25.0).to_csv(RAW / f"elev_{basin}.csv", index=False)
            print(basin, "panels", len(srcs), flush=True)
    if which in ("tx", "both"):
        import planetary_computer as pc
        cells = tx_cells()
        r = requests.post("https://planetarycomputer.microsoft.com/api/stac/v1/search",
                          json={"collections": ["3dep-lidar-dtm"], "limit": 200,
                                "bbox": [cells.center_lon.min() - .02, cells.center_lat.min() - .02,
                                         cells.center_lon.max() + .02, cells.center_lat.max() + .02]}, timeout=120).json()
        items = [f for f in r["features"] if f["id"].startswith(TX_LIDAR_PROJECT)]
        if any(not f["properties"].get("end_datetime", "9999").startswith("2006") for f in items):
            raise RuntimeError("a Texas lidar item is not from 2006")
        (RAW / "tx_lidar_items.json").write_text(json.dumps([{"id": f["id"], "start": f["properties"].get("start_datetime"),
                                                              "end": f["properties"].get("end_datetime"),
                                                              "href": f["assets"]["data"]["href"]} for f in items], indent=2))
        srcs = [rasterio.open(pc.sign(f["assets"]["data"]["href"])) for f in items]
        flats = []
        for s in srcs:                                 # flattened water values, from a decimated read of each tile
            ov = s.read(1, out_shape=(max(1, s.height // 8), max(1, s.width // 8))).astype("float32")
            if s.nodata is not None:
                ov[ov == s.nodata] = np.nan
            flats.append(flattened_values(ov))
        print("texas flattened values (m):", [f.tolist() for f in flats], flush=True)

        def rw(a, b, c, e):
            vals = []
            for s in srcs:
                from rasterio.warp import transform_bounds
                bb = transform_bounds("EPSG:32615", s.crs, a, b, c, e)
                if bb[2] < s.bounds.left or bb[0] > s.bounds.right or bb[3] < s.bounds.bottom or bb[1] > s.bounds.top:
                    continue
                win = s.window(*bb)
                arr = s.read(1, window=win, boundless=True, fill_value=s.nodata if s.nodata is not None else np.nan).astype("float32")
                if s.nodata is not None:
                    arr[arr == s.nodata] = np.nan
                arr[np.isin(arr, flats[srcs.index(s)])] = np.nan
                vals.append(arr.ravel())
            return np.concatenate(vals) if vals else None
        _cell_stats(cells, rw, abs(srcs[0].res[0] * srcs[0].res[1])).to_csv(RAW / "elev_texas.csv", index=False)
        print("texas lidar items", len(items), "units", srcs[0].units if srcs else None, flush=True)


# ---------------------------------------------------------------------------------------------------------------
# assemble

def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def step_assemble(_which: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    sectors = pd.concat([wind_sectors("la"), wind_sectors("tx")], ignore_index=True)
    sectors.to_csv(OUT / "wind_sectors.csv", index=False, float_format="%.6f")
    frames = []
    for name, _year, cells in regions("both"):
        reg = "tx" if name == "texas" else "la"
        f = pd.read_csv(RAW / f"fetch16_{name}.csv", dtype={"cell": str})
        e = pd.read_csv(RAW / f"elev_{name}.csv", dtype={"cell": str})
        share = sectors[sectors.region == reg].energy_share.to_numpy()
        fc = f[[c for c in f.columns if c.startswith("fetch_")]].to_numpy()
        df = pd.DataFrame({"cell": f.cell, "region": reg, "site": name,
                           "fetch_mean16_m": fc.mean(axis=1), "fetch_wind_weighted_m": fc @ share})
        df = df.merge(e, on="cell", how="left")
        df["elev_rel_site_m"] = df.elev_navd88_m - df.elev_navd88_m.median()
        frames.append(df)
    cov = pd.concat(frames, ignore_index=True)
    cov.to_csv(OUT / "cell_covariates.csv", index=False, float_format="%.4f")
    sums = [f"{sha256(p)}  {p.name}" for p in sorted(OUT.glob("*")) if p.name not in ("SHA256SUMS.txt", "SOURCE.md")]
    (OUT / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    print(cov.groupby("site")[["fetch_mean16_m", "fetch_wind_weighted_m", "elev_navd88_m", "elev_rel_site_m"]].describe().T.round(2).to_string())


STEPS = {"land": step_land, "fetch": step_fetch, "wind": step_wind, "elev": step_elev,
         "assemble": step_assemble}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=[*STEPS, "all"])
    ap.add_argument("--region", choices=["la", "tx", "both"], default="both")
    a = ap.parse_args(argv)
    for name in (STEPS if a.step == "all" else [a.step]):
        if name == "assemble" and a.region != "both":
            continue
        STEPS[name](a.region)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
