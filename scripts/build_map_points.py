"""V6.1 comprehensive map: shoreline points and forecast inputs around each external study location.

For each study location without NAIP-era inputs in the repository (Grand Bay GB-1.0, Guadalete GV-1.0, Ram Island
(Bouchard B-120), Wild Harbor (barge Florida), Ile Grande (Amoco Cadiz), Taean (Hebei Spirit)), this script:

1. Reads ESA WorldCover 2021 v200 (10 m) through Microsoft Planetary Computer onto a local UTM grid at 8 m, and builds a
   16 m land fraction (land = any class except 80 permanent water; missing tiles are open sea).
2. Picks shoreline points: 100 m cells within the location's radius whose land fraction is 0.15-0.85. The habitat of a
   point is the majority WorldCover class of its land pixels. Only class 90 (herbaceous wetland) is treated as the
   salt-marsh edge the retreat models represent; every other class is kept as a point with no forecast.
   Up to MAX_MARSH marsh points and MAX_OTHER other points per location (seeded, spatially thinned).
3. Computes the edge-loss model inputs with the TXY pipeline's own functions (scripts/run_txy_edge_v2.py):
   water share within 1 km and 250 m, and mean 16-direction fetch, from the 16 m WorldCover land map; and the
   edge-loss trend from Landsat 8 land fraction in two epochs (2013-2015 and 2020-2022, same sensor), with
   endmembers from WorldCover interior land and water: pre_rate = (land_A - land_B) * 100 m / 7 yr.

These inputs differ from the training inputs (NAIP 2010 at 1 m, Landsat 5 1999-2008), so every forecast made from them
is an extrapolation. No observation is read or implied at any point: a point is a derived shoreline location.

Habitat source (--habitat):
- worldcover (the first build, kept as a record): marsh = majority WorldCover class 90 of the cell's land pixels.
  Outputs data/external/map_points_v6_1/.
- tidal_marsh (owner request, 2026-12-08; the comprehensive map uses this build): marsh = the Global tidal marshes 2020
  v2.6 map (Worthington et al., Zenodo 8420753, CC BY 4.0) covers at least half of the cell's WorldCover land pixels
  (the majority-of-land rule of scripts/check_map_point_habitat.py). WorldCover still defines land and water, the edge
  cells, the exposure inputs and the Landsat endmembers; caps, spacing and seed are unchanged.
  Outputs data/external/map_points_v6_1_tm/ (raw cache data/raw/map_points_v6_1_tm/).

Outputs: points_inputs.csv, landsat_scene_inventory.csv, SHA256SUMS.txt in the habitat's output folder.
Raw cache: data/raw/map_points_v6_1/ (WorldCover, shared) and the habitat's raw folder (Git-ignored).
Usage: python scripts/build_map_points.py [--habitat worldcover|tidal_marsh] [--only LOCATION_ID ...] [--merge-only]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import planetary_computer as pc
import pystac_client
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import run_txy_edge_v2 as TXY  # noqa: E402  (exposure_features, cell_land_fraction; CELL = 100, RES16 = 16)

RAW = ROOT / "data" / "raw" / "map_points_v6_1"
OUT = ROOT / "data" / "external" / "map_points_v6_1"
RAW_TM = ROOT / "data" / "raw" / "map_points_v6_1_tm"
OUT_TM = ROOT / "data" / "external" / "map_points_v6_1_tm"
TM_MAJORITY = 0.5
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
CELL, RES16, RES8 = 100, 16.0, 8.0
MARGIN = 11000.0                 # fetch rays reach 10 km beyond a point
MAX_MARSH, MAX_OTHER, MIN_SPACING = 60, 20, 300.0
EDGE_LO, EDGE_HI = 0.15, 0.85
MARSH_CLASS = 90
WC_CLASSES = {10: "tree cover", 20: "shrubland", 30: "grassland", 40: "cropland", 50: "built-up", 60: "bare / sparse",
              70: "snow and ice", 80: "permanent water", 90: "herbaceous wetland", 95: "mangroves", 100: "moss and lichen"}
EPOCHS = {"A": ("2013-04-01/2015-10-31", 2014.0), "B": ("2020-04-01/2022-10-31", 2021.0)}
MAX_SCENES = 30
SEED = 20261208

LOCATIONS = {
    "GB-1.0": dict(label="Grand Bay, Mississippi (GB-1.0)", lat=30.3590, lon=-88.4188, radius_m=5000),
    "GV-1.0": dict(label="Guadalete estuary, Spain (GV-1.0)", lat=36.5987, lon=-6.1844, radius_m=5000),
    "INTL-B120-RAMISLAND": dict(label="Ram Island, Buzzards Bay (Bouchard B-120)", lat=41.618161, lon=-70.802257, radius_m=3000),
    "INTL-FLORIDA-WILDHARBOR": dict(label="Wild Harbor, West Falmouth (barge Florida)", lat=41.634972, lon=-70.644028, radius_m=3000),
    "INTL-AMOCO-ILEGRANDE": dict(label="Ile Grande, Brittany (Amoco Cadiz)", lat=48.8013, lon=-3.575, radius_m=4000),
    "INTL-HEBEI-TAEAN": dict(label="Taean coast, Korea (Hebei Spirit)", lat=36.78306, lon=126.14469, radius_m=10000),
}


def utm_crs(lat: float, lon: float) -> str:
    zone = int((lon + 180) // 6) + 1
    return f"EPSG:{32600 + zone if lat >= 0 else 32700 + zone}"


def catalog():
    return pystac_client.Client.open(STAC, modifier=pc.sign_inplace)


def grid(loc: dict):
    from pyproj import Transformer
    crs = utm_crs(loc["lat"], loc["lon"])
    x, y = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform(loc["lon"], loc["lat"])
    half = loc["radius_m"] + MARGIN
    x0, y1 = np.floor((x - half) / CELL) * CELL, np.ceil((y + half) / CELL) * CELL
    n = int(np.ceil(2 * half / RES16)) + 1
    return crs, (x, y), x0, y1, n


def worldcover(loc_id: str, loc: dict, cat) -> tuple:
    """8 m class map and 16 m land fraction on the location's UTM grid (cached)."""
    crs, centre, x0, y1, n16 = grid(loc)
    cache = RAW / f"wc_{loc_id}.npz"
    if cache.exists():
        z = np.load(cache)
        return z["cls"], z["land16"], crs, centre, from_origin(x0, y1, RES8, RES8), from_origin(x0, y1, RES16, RES16)
    n8 = 2 * n16
    t8 = from_origin(x0, y1, RES8, RES8)
    bounds = (x0, y1 - n8 * RES8, x0 + n8 * RES8, y1)
    bbox = rasterio.warp.transform_bounds(crs, "EPSG:4326", *bounds)
    items = list(cat.search(collections=["esa-worldcover"], bbox=list(bbox), datetime="2021-01-01/2021-12-31").items())
    cls = np.zeros((n8, n8), dtype="uint8")
    for it in items:
        with rasterio.open(it.assets["map"].href) as src, WarpedVRT(src, crs=crs, transform=t8, width=n8, height=n8,
                                                                    resampling=Resampling.nearest, nodata=0) as vrt:
            a = vrt.read(1)
        cls = np.where(cls == 0, a, cls)
    land8 = ((cls != 80) & (cls != 0)).astype("float32")
    land16 = land8.reshape(n16, 2, n16, 2).mean(axis=(1, 3))
    RAW.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, cls=cls, land16=land16, items=np.array([i.id for i in items]))
    return cls, land16, crs, centre, t8, from_origin(x0, y1, RES16, RES16)


def tidal_marsh8(loc_id: str, loc: dict) -> np.ndarray:
    """Global tidal marshes 2020 v2.6 on the location's 8 m grid (1 = tidal marsh, 0 = anything else), cached."""
    import check_map_point_habitat as CH          # Zenodo download, MD5 check and tile extraction
    cache = RAW_TM / f"tm8_{loc_id}.npz"
    if cache.exists():
        return np.load(cache)["tm"]
    crs, _, x0, y1, n16 = grid(loc)
    n8 = 2 * n16
    t8 = from_origin(x0, y1, RES8, RES8)
    bbox = rasterio.warp.transform_bounds(crs, "EPSG:4326", x0, y1 - n8 * RES8, x0 + n8 * RES8, y1)
    CH.fetch_tidal_marsh()
    tiles = CH.tm_tiles(bbox)
    tm = np.zeros((n8, n8), dtype="uint8")
    for path in tiles:
        with rasterio.open(path) as src, WarpedVRT(src, crs=crs, transform=t8, width=n8, height=n8,
                                                   resampling=Resampling.nearest, nodata=0) as vrt:
            a = vrt.read(1)
        tm = np.where(tm == 0, a, tm)
    RAW_TM.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, tm=tm, tiles=np.array([p.name for p in tiles]))
    return tm


def pick_points(loc_id: str, loc: dict, cls, land16, centre, t8, t16, tm8=None) -> pd.DataFrame:
    cx, cy = centre
    r = loc["radius_m"]
    ix = np.arange(int((cx - r) // CELL), int((cx + r) // CELL) + 1)
    iy = np.arange(int((cy - r) // CELL), int((cy + r) // CELL) + 1)
    IX, IY = np.meshgrid(ix, iy)
    d = np.hypot(IX * CELL + CELL / 2 - cx, IY * CELL + CELL / 2 - cy)
    cand = pd.DataFrame({"ix": IX[d <= r], "iy": IY[d <= r]})
    cand["cell_id"] = cand.ix.astype(str) + "_" + cand.iy.astype(str)
    lf = TXY.cell_land_fraction(cand, land16, t16).rename(columns={"land_fraction_2012": "land_fraction_wc2021",
                                                                    "land_valid_fraction_2012": "land_valid_wc2021"})
    cand = cand.merge(lf, on="cell_id")
    cand = cand[(cand.land_fraction_wc2021 >= EDGE_LO) & (cand.land_fraction_wc2021 <= EDGE_HI)].copy()
    hab, tms = [], []
    for c in cand.itertuples():
        c0 = int((c.ix * CELL - t8.c) / RES8)
        r0 = int((t8.f - (c.iy + 1) * CELL) / RES8)
        sl = (slice(r0, r0 + int(CELL / RES8) + 1), slice(c0, c0 + int(CELL / RES8) + 1))
        block = cls[sl].ravel()
        land = (block != 80) & (block != 0)
        hab.append(int(np.bincount(block[land]).argmax()) if land.any() else 0)
        if tm8 is not None:
            tms.append(float((tm8[sl].ravel()[land] == 1).mean()) if land.any() else 0.0)
    cand["wc_class"] = hab
    if tm8 is not None:
        cand["tm_share_land"] = tms
        cand["marsh"] = cand.tm_share_land >= TM_MAJORITY
    else:
        cand["marsh"] = cand.wc_class == MARSH_CLASS
    rng = np.random.default_rng(SEED)
    out = []
    for marsh, cap in ((True, MAX_MARSH), (False, MAX_OTHER)):
        pool = cand[cand.marsh == marsh].sample(frac=1.0, random_state=int(rng.integers(1e9)))
        kept = []
        for c in pool.itertuples():
            p = np.array([c.ix, c.iy]) * CELL
            if all(np.hypot(*(p - q)) >= MIN_SPACING for q in kept):
                kept.append(p)
                out.append(c._asdict())
            if len(kept) >= cap:
                break
    pts = pd.DataFrame(out).drop(columns=["Index"], errors="ignore")
    pts["location_id"] = loc_id
    return pts.reset_index(drop=True)


def landsat_epoch(cells, crs, cls, t8, epoch, cat):
    """TXY-3.0 endmember procedure (scripts/run_txy_edge_v2.landsat_epoch), generalised to any UTM grid and to
    WorldCover interiors. Landsat 8 only, April-October, cloud < 30%, at most MAX_SCENES clearest scenes."""
    window, _ = EPOCHS[epoch]
    x0 = cells.ix.min() * CELL - 300
    x1 = (cells.ix.max() + 1) * CELL + 300
    y0 = cells.iy.min() * CELL - 300
    y1 = (cells.iy.max() + 1) * CELL + 300
    w, h = int(np.ceil((x1 - x0) / 30)), int(np.ceil((y1 - y0) / 30))
    t30 = from_origin(x0, y1, 30, 30)
    land8 = ((cls != 80) & (cls != 0)).astype("float32")
    with rasterio.io.MemoryFile() as mem:
        with mem.open(driver="GTiff", width=land8.shape[1], height=land8.shape[0], count=1, dtype="float32", crs=crs,
                      transform=t8) as ds:
            ds.write(land8, 1)
        with mem.open() as src, WarpedVRT(src, crs=crs, transform=t30, width=w, height=h,
                                          resampling=Resampling.average) as vrt:
            land30 = vrt.read(1)
    inner_land = ndimage.binary_erosion(land30 >= 0.999, iterations=2)
    inner_water = ndimage.binary_erosion(land30 <= 0.001, iterations=2)
    bbox = rasterio.warp.transform_bounds(crs, "EPSG:4326", x0, y0, x1, y1)
    items = [i for i in cat.search(collections=["landsat-c2-l2"], bbox=list(bbox), datetime=window,
                                   query={"eo:cloud_cover": {"lt": 30}, "platform": {"eq": "landsat-8"}}).items()
             if 4 <= i.datetime.month <= 10]
    items = sorted(items, key=lambda i: i.properties.get("eo:cloud_cover", 100))[:MAX_SCENES]
    fractions, inventory = [], []
    for it in items:
        rec = {"item_id": it.id, "epoch": epoch, "date": it.datetime.date().isoformat(),
               "eo_cloud_cover": it.properties.get("eo:cloud_cover"), "used": False}
        try:
            def warp(href):
                with rasterio.open(href) as src, WarpedVRT(src, crs=crs, transform=t30, width=w, height=h,
                                                           resampling=Resampling.nearest) as vrt:
                    return vrt.read(1)
            swir = warp(it.assets["swir16"].href).astype("float32")
            qa = warp(it.assets["qa_pixel"].href)
            clear = (swir > 0) & (qa > 1) & ((qa & 0b111010) == 0)
            refl = swir * 2.75e-5 - 0.2
            lp, wp = inner_land & clear, inner_water & clear
            if lp.sum() < 200 or wp.sum() < 200:
                rec["skip_reason"] = "fewer than 200 clear interior land or water pixels"
            else:
                lv, wv = float(np.median(refl[lp])), float(np.median(refl[wp]))
                if lv - wv < 0.02:
                    rec["skip_reason"] = "land-water endmember contrast below 0.02"
                else:
                    f = np.clip((refl - wv) / (lv - wv), 0, 1).astype("float32")
                    f[~clear] = np.nan
                    fractions.append(f)
                    rec.update(used=True, land_endmember=lv, water_endmember=wv)
        except Exception as exc:  # a failed scene is recorded and skipped
            rec["skip_reason"] = f"{type(exc).__name__}: {exc}"
        inventory.append(rec)
    rows = []
    if fractions:
        stack = np.stack(fractions)
        n = np.isfinite(stack).sum(axis=0)
        with np.errstate(all="ignore"):
            med = np.nanmedian(stack, axis=0)
        med[n < 5] = np.nan
    for c in cells.itertuples(index=False):
        if not fractions:
            rows.append({"cell_id": c.cell_id, f"land_fraction_{epoch}": np.nan, f"n_scenes_{epoch}": 0})
            continue
        xs = c.ix * CELL + (np.arange(10) + 0.5) * 10
        ys = c.iy * CELL + (np.arange(10) + 0.5) * 10
        cols = np.clip(((xs - x0) / 30).astype(int), 0, w - 1)
        rws = np.clip(((y1 - ys) / 30).astype(int), 0, h - 1)
        sub = med[np.ix_(rws, cols)]
        vf = float(np.isfinite(sub).mean())
        rows.append({"cell_id": c.cell_id, f"land_fraction_{epoch}": float(np.nanmean(sub)) if vf >= 0.9 else np.nan,
                     f"n_scenes_{epoch}": float(np.median(n[np.ix_(rws, cols)]))})
    return pd.DataFrame(rows), inventory


def build(loc_id: str, cat, habitat: str = "worldcover") -> tuple[pd.DataFrame, list]:
    from pyproj import Transformer
    loc = LOCATIONS[loc_id]
    cls, land16, crs, centre, t8, t16 = worldcover(loc_id, loc, cat)
    tm8 = tidal_marsh8(loc_id, loc) if habitat == "tidal_marsh" else None
    pts = pick_points(loc_id, loc, cls, land16, centre, t8, t16, tm8)
    pts["crs"] = crs
    expo = TXY.exposure_features(pts, land16, t16)
    pts = pts.merge(expo, on="cell_id")
    inv = []
    for ep in ("A", "B"):
        ls, i = landsat_epoch(pts, crs, cls, t8, ep, cat)
        pts = pts.merge(ls, on="cell_id", how="left")
        inv += [dict(r, location_id=loc_id) for r in i]
    pts["pre_rate"] = (pts.land_fraction_A - pts.land_fraction_B) * CELL / (EPOCHS["B"][1] - EPOCHS["A"][1])
    lon, lat = Transformer.from_crs(crs, "EPSG:4326", always_xy=True).transform(
        (pts.ix * CELL + CELL / 2).values, (pts.iy * CELL + CELL / 2).values)
    pts["lat"], pts["lon"] = lat, lon
    pts["habitat"] = pts.wc_class.map(WC_CLASSES).fillna("unclassified")
    pts["marsh_edge"] = pts.marsh.astype(bool)
    if habitat == "tidal_marsh":
        pts.loc[pts.marsh_edge, "habitat"] = "tidal marsh"
    pts["location_label"] = loc["label"]
    pts["point_id"] = loc_id + ":" + pts.cell_id
    print(f"{loc_id}: {len(pts)} points ({int(pts.marsh_edge.sum())} marsh edge), trend available for "
          f"{int(pts.pre_rate.notna().sum())}; scenes used A {sum(r['used'] for r in inv if r['epoch'] == 'A')}, "
          f"B {sum(r['used'] for r in inv if r['epoch'] == 'B')}", flush=True)
    return pts, inv


COLUMNS = ["point_id", "location_id", "location_label", "cell_id", "lat", "lon", "crs", "ix", "iy", "habitat", "wc_class",
           "marsh_edge", "land_fraction_wc2021", "water_1km_t0", "water_250m_t0", "fetch_mean_m", "land_fraction_A",
           "land_fraction_B", "n_scenes_A", "n_scenes_B", "pre_rate"]
COLUMNS_TM = COLUMNS + ["tm_share_land"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--habitat", choices=("worldcover", "tidal_marsh"), default="worldcover")
    ap.add_argument("--merge-only", action="store_true", help="only merge the per-location raw files")
    a = ap.parse_args(argv)
    raw, out = (RAW_TM, OUT_TM) if a.habitat == "tidal_marsh" else (RAW, OUT)
    cols = COLUMNS_TM if a.habitat == "tidal_marsh" else COLUMNS
    RAW.mkdir(parents=True, exist_ok=True)
    raw.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    if not a.merge_only:
        cat = catalog()
        for loc_id in (a.only or list(LOCATIONS)):
            pts, inv = build(loc_id, cat, a.habitat)
            pts[cols].to_csv(raw / f"points_{loc_id}.csv", index=False)
            pd.DataFrame(inv).to_csv(raw / f"scenes_{loc_id}.csv", index=False)
    OUT_ = out
    frames = [pd.read_csv(raw / f"points_{k}.csv") for k in LOCATIONS if (raw / f"points_{k}.csv").exists()]
    scenes = [pd.read_csv(raw / f"scenes_{k}.csv") for k in LOCATIONS if (raw / f"scenes_{k}.csv").exists()]
    pd.concat(frames).round(6).to_csv(OUT_ / "points_inputs.csv", index=False)
    pd.concat(scenes).to_csv(OUT_ / "landsat_scene_inventory.csv", index=False)
    sums = [f"{hashlib.sha256((OUT_ / n).read_bytes()).hexdigest()}  {n}" for n in ("points_inputs.csv", "landsat_scene_inventory.csv")]
    (OUT_ / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    print(json.dumps({"points": int(sum(len(f) for f in frames))}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
