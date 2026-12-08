"""V6.1 map points: independent habitat and shoreline-edge cross-check of the external points.

The 288 external points in data/external/map_points_v6_1/points_inputs.csv were classed from ESA WorldCover 2021:
class 90 (herbaceous wetland) is treated as the salt-marsh edge the retreat models represent. This script checks that
assignment against sources that WorldCover was not built from:

1. NOAA C-CAP land cover, CONUS 2016 (30 m; the latest C-CAP year on Microsoft Planetary Computer), for the three US
   locations (Grand Bay GB-1.0, Wild Harbor, Ram Island / B-120). Class 18 "Estuarine Emergent Wetland" is salt marsh.
   Per point: the majority C-CAP class of the land pixels in the point's 100 m cell (water and aquatic-bed classes
   21-23, background 0 and unclassified 1 are not land). ccap_marsh = that majority class is 18.
2. JRC Global Surface Water v1.3 occurrence (1984-2020, 30 m), for all six locations. Per point: the mean occurrence in
   the 100 m cell, and the water share (occurrence >= 50%) in a 200 m box centred on the cell (the cell plus 50 m).
   gsw_edge = the box holds both land and water (water share between 0.10 and 0.90).

3. Global tidal marshes 2020 v2.6 (Worthington et al.; 10 m; Zenodo record 8420753, CC BY 4.0), for all six
   locations. Per point: the tidal-marsh share of the land pixels in the 100 m cell, land being JRC GSW occurrence < 50%
   on the same 10 m grid. tm_marsh = that share >= 0.5 (the same majority-of-land rule as C-CAP), declared before any
   tidal-marsh value was looked at. The map is 1 = tidal marsh, 0 = anything else or not mapped.

agreement compares the habitat only: agree / disagree where C-CAP covers the point (WorldCover marsh == C-CAP marsh),
no_independent_source elsewhere. tm_agreement does the same with the tidal-marsh map, at every location.
The edge check (gsw_edge) is reported separately. Nothing here changes a point, an input or a forecast.

Outputs: data/external/map_points_v6_1_habitat/habitat_crosscheck.csv, location_summary.csv, SHA256SUMS.txt.
Raw cache: data/raw/map_points_v6_1_habitat/ (Git-ignored); the tidal-marsh archive in its tidal_marsh/ folder.
--inventory tidal_marsh checks the rebuilt inventory (data/external/map_points_v6_1_tm/, marsh from the tidal-marsh
map) into data/external/map_points_v6_1_tm_habitat/: the inventory's marsh flag is `inventory_marsh`, `worldcover_marsh`
(WorldCover class 90) is kept for comparison, and the tidal-marsh agreement is near-circular there by construction.
Usage: python scripts/check_map_point_habitat.py [--refresh] [--inventory worldcover|tidal_marsh]
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from rasterio.warp import transform_bounds

ROOT = Path(__file__).resolve().parents[1]
POINTS = ROOT / "data" / "external" / "map_points_v6_1" / "points_inputs.csv"
RAW = ROOT / "data" / "raw" / "map_points_v6_1_habitat"
OUT = ROOT / "data" / "external" / "map_points_v6_1_habitat"
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"

CELL, RES, PAD, EDGE_BUF = 100.0, 10.0, 150.0, 50.0
CCAP_ITEM = "conus_2016_ccap_landcover_20200311"
CCAP_YEAR = 2016
CCAP_MARSH = 18
CCAP_NOT_LAND = {0, 1, 21, 22, 23}
CCAP_LOCATIONS = {"GB-1.0", "INTL-B120-RAMISLAND", "INTL-FLORIDA-WILDHARBOR"}
GSW_WATER, EDGE_LO, EDGE_HI = 50, 0.10, 0.90
CCAP_NAMES = {0: "Background", 1: "Unclassified", 2: "High Intensity Developed", 3: "Medium Intensity Developed",
              4: "Low Intensity Developed", 5: "Developed Open Space", 6: "Cultivated Crops", 7: "Pasture/Hay",
              8: "Grassland/Herbaceous", 9: "Deciduous Forest", 10: "Evergreen Forest", 11: "Mixed Forest",
              12: "Scrub/Shrub", 13: "Palustrine Forested Wetland", 14: "Palustrine Scrub/Shrub Wetland",
              15: "Palustrine Emergent Wetland", 16: "Estuarine Forested Wetland", 17: "Estuarine Scrub/Shrub Wetland",
              18: "Estuarine Emergent Wetland", 19: "Unconsolidated Shore", 20: "Bare Land", 21: "Open Water",
              22: "Palustrine Aquatic Bed", 23: "Estuarine Aquatic Bed", 24: "Tundra", 25: "Perennial Ice/Snow"}
TM_DIR = RAW / "tidal_marsh"
TM_RECORD = "8420753"            # Worthington et al., Global tidal marshes 2020, v2.6, CC BY 4.0
TM_VERSION, TM_YEAR, TM_MAJORITY = "2.6", 2020, 0.5
TM_FILES = {"tidal_marsh_v2_6.zip": "1bab179f7506b3525d2e9a2c28e27001",
            "TidalMarsh_Exports.shp": "0528baa7c663aee64d2f86e0471cd883",
            "TidalMarsh_Exports.shx": "df991e183154567f9dd2a1cb08b0cd82",
            "TidalMarsh_Exports.dbf": "6796f108da9098b48417947719d1e738",
            "TidalMarsh_Exports.prj": "770edf0b1e8912c4dfe2b5d3a79d8eba",
            "TidalMarsh_Exports.cpg": "ae3b3df9970b49b6523e608759bc957d"}
FLAG, INV_NAME, CACHE_PREFIX = "worldcover_marsh", "WorldCover", ""
COLUMNS = ["point_id", "location_id", "worldcover_marsh", "ccap_class", "ccap_marsh", "gsw_occurrence", "gsw_edge",
           "agreement", "note", "ccap_class_name", "ccap_marsh_share", "gsw_water_share", "ccap_year",
           "tm_marsh", "tm_marsh_share", "tm_agreement"]


def catalog():
    import planetary_computer as pc
    import pystac_client
    return pystac_client.Client.open(STAC, modifier=pc.sign_inplace)


def frame(g: pd.DataFrame):
    """A 10 m grid in the location's UTM CRS that covers every point cell plus PAD."""
    crs = g.crs.iloc[0]
    x0 = g.ix.min() * CELL - PAD
    x1 = (g.ix.max() + 1) * CELL + PAD
    y0 = g.iy.min() * CELL - PAD
    y1 = (g.iy.max() + 1) * CELL + PAD
    w, h = int(round((x1 - x0) / RES)), int(round((y1 - y0) / RES))
    return crs, from_origin(x0, y1, RES, RES), w, h, (x0, y0, x1, y1)


def warp(hrefs, crs, t, w, h, nodata):
    out = np.full((h, w), nodata, dtype="int32")
    for href in hrefs:
        with rasterio.open(href) as src, WarpedVRT(src, crs=crs, transform=t, width=w, height=h,
                                                    resampling=Resampling.nearest, nodata=nodata) as vrt:
            a = vrt.read(1).astype("int32")
        out = np.where(out == nodata, a, out)
    return out


def rasters(loc_id: str, g: pd.DataFrame, cat, refresh: bool):
    cache = RAW / f"{CACHE_PREFIX}habitat_{loc_id}.npz"
    if cache.exists() and not refresh:
        z = np.load(cache)
        return z["ccap"] if z["ccap"].size else None, z["gsw"]
    crs, t, w, h, bounds = frame(g)
    bbox = list(transform_bounds(crs, "EPSG:4326", *bounds))
    gsw_items = list(cat.search(collections=["jrc-gsw"], bbox=bbox).items())
    gsw = warp([i.assets["occurrence"].href for i in gsw_items], crs, t, w, h, 255)
    ccap, ids = np.zeros((0, 0), dtype="int32"), [i.id for i in gsw_items]
    if loc_id in CCAP_LOCATIONS:
        items = [i for i in cat.search(collections=["noaa-c-cap"], bbox=bbox).items() if i.id == CCAP_ITEM]
        if items:
            ccap = warp([items[0].assets["data"].href], crs, t, w, h, 0)
            ids.append(items[0].id)
    RAW.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, ccap=ccap, gsw=gsw, items=np.array(ids))
    return (ccap if ccap.size else None), gsw


def _md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def fetch_tidal_marsh() -> None:
    """Download the tidal-marsh archive and tile index from Zenodo once, and check the published MD5 of each file."""
    TM_DIR.mkdir(parents=True, exist_ok=True)
    for name, md5 in TM_FILES.items():
        path = TM_DIR / name
        if not path.exists():
            urllib.request.urlretrieve(f"https://zenodo.org/api/records/{TM_RECORD}/files/{name}/content", path)
        if _md5(path) != md5:
            raise SystemExit(f"{name}: MD5 differs from Zenodo record {TM_RECORD}")


def tm_tiles(bbox) -> list[Path]:
    """The 10-degree tiles that intersect a lon/lat box, extracted from the archive on first use."""
    import geopandas as gpd
    from shapely.geometry import box
    idx = gpd.read_file(TM_DIR / "TidalMarsh_Exports.shp")
    names = sorted(idx[idx.intersects(box(*bbox))].Name)
    out = TM_DIR / "tiles"
    out.mkdir(exist_ok=True)
    paths = []
    with zipfile.ZipFile(TM_DIR / "tidal_marsh_v2_6.zip") as z:
        members = set(z.namelist())
        for n in names:
            member = f"Final_Rasters/{n}.tif"
            if member not in members:
                continue
            t = out / f"{n}.tif"
            if not t.exists():
                t.write_bytes(z.read(member))
            paths.append(t)
    return paths


def tidal_marsh(loc_id: str, g: pd.DataFrame, refresh: bool) -> np.ndarray:
    cache = RAW / f"{CACHE_PREFIX}tidal_marsh_{loc_id}.npz"
    if cache.exists() and not refresh:
        return np.load(cache)["tm"]
    fetch_tidal_marsh()
    crs, t, w, h, bounds = frame(g)
    tiles = tm_tiles(transform_bounds(crs, "EPSG:4326", *bounds))
    tm = warp([str(p) for p in tiles], crs, t, w, h, 0)
    np.savez_compressed(cache, tm=tm, tiles=np.array([p.name for p in tiles]))
    return tm


def window(a: np.ndarray, g0, ix: int, iy: int, buf: float) -> np.ndarray:
    x0, y1 = g0
    c0 = int(round((ix * CELL - buf - x0) / RES))
    r0 = int(round((y1 - (iy + 1) * CELL - buf) / RES))
    n = int(round((CELL + 2 * buf) / RES))
    return a[r0:r0 + n, c0:c0 + n]


def use_inventory(name: str) -> None:
    """Point the module at an inventory: worldcover (the first build) or tidal_marsh (the rebuilt one)."""
    global POINTS, OUT, FLAG, INV_NAME, CACHE_PREFIX, COLUMNS
    if name == "tidal_marsh":
        POINTS = ROOT / "data" / "external" / "map_points_v6_1_tm" / "points_inputs.csv"
        OUT = ROOT / "data" / "external" / "map_points_v6_1_tm_habitat"
        FLAG, INV_NAME, CACHE_PREFIX = "inventory_marsh", "Inventory (tidal-marsh map)", "tm_inventory_"
        COLUMNS = [FLAG if c == "worldcover_marsh" else c for c in COLUMNS] + ["worldcover_marsh"]


def check_location(loc_id: str, g: pd.DataFrame, cat, refresh: bool) -> list[dict]:
    ccap, gsw = rasters(loc_id, g, cat, refresh)
    tm = tidal_marsh(loc_id, g, refresh)
    _, t, _, _, _ = frame(g)
    g0 = (t.c, t.f)
    rows = []
    for p in g.itertuples():
        wc_marsh = bool(p.marsh_edge)
        r = {"point_id": p.point_id, "location_id": loc_id, FLAG: wc_marsh, "ccap_class": "",
             "ccap_marsh": "", "ccap_class_name": "", "ccap_marsh_share": "", "ccap_year": ""}
        notes = []
        # C-CAP habitat
        if ccap is not None:
            c = window(ccap, g0, int(p.ix), int(p.iy), 0.0).ravel()
            land = c[~np.isin(c, list(CCAP_NOT_LAND))]
            r["ccap_year"] = CCAP_YEAR
            if land.size:
                maj = int(np.bincount(land).argmax())
                r.update(ccap_class=maj, ccap_marsh=maj == CCAP_MARSH, ccap_class_name=CCAP_NAMES.get(maj, "?"),
                         ccap_marsh_share=round(float((land == CCAP_MARSH).mean()), 3))
            else:
                r.update(ccap_class=int(np.bincount(c).argmax()) if c.size else "", ccap_marsh=False,
                         ccap_class_name="no C-CAP land in the cell", ccap_marsh_share=0.0)
                notes.append("C-CAP shows no land in the 100 m cell")
        # GSW edge
        o = window(gsw, g0, int(p.ix), int(p.iy), 0.0).ravel()
        ob = window(gsw, g0, int(p.ix), int(p.iy), EDGE_BUF).ravel()
        ov, obv = o[o <= 100], ob[ob <= 100]
        r["gsw_occurrence"] = round(float(ov.mean()), 1) if ov.size else ""
        if obv.size >= 0.5 * ob.size and obv.size:
            ws = float((obv >= GSW_WATER).mean())
            r["gsw_water_share"] = round(ws, 3)
            r["gsw_edge"] = bool(EDGE_LO <= ws <= EDGE_HI)
        else:
            r["gsw_water_share"], r["gsw_edge"] = "", ""
            notes.append("GSW has no data for most of the 200 m box (outside its mapped area)")
        # tidal-marsh map habitat: majority of the cell's land pixels (GSW occurrence < 50%)
        land = (o <= 100) & (o < GSW_WATER)
        tmc = window(tm, g0, int(p.ix), int(p.iy), 0.0).ravel()
        if land.any():
            share = float((tmc[land] == 1).mean())
            r["tm_marsh_share"], r["tm_marsh"] = round(share, 3), bool(share >= TM_MAJORITY)
        else:
            r["tm_marsh_share"], r["tm_marsh"] = "", False
            notes.append("GSW shows no land in the 100 m cell, so the tidal-marsh share is undefined")
        r["tm_agreement"] = "agree" if wc_marsh == r["tm_marsh"] else "disagree"
        if r["tm_agreement"] == "disagree":
            notes.append(f"{INV_NAME} {'marsh' if wc_marsh else 'not marsh'}; tidal-marsh map {TM_YEAR} "
                         f"{'marsh' if r['tm_marsh'] else 'not marsh'}")
        # habitat agreement
        if r["ccap_marsh"] == "":
            r["agreement"] = "no_independent_source"
            notes.append("no C-CAP for this location")
        else:
            r["agreement"] = "agree" if wc_marsh == r["ccap_marsh"] else "disagree"
            if r["agreement"] == "disagree":
                notes.append(f"{INV_NAME} {'marsh' if wc_marsh else 'not marsh'}; C-CAP {CCAP_YEAR} majority land class "
                             f"is {r['ccap_class_name']}")
        if r["gsw_edge"] is False:
            notes.append("GSW 1984-2020 shows no land/water edge in the 200 m box")
        r["note"] = "; ".join(notes)
        if FLAG != "worldcover_marsh":
            r["worldcover_marsh"] = bool(int(p.wc_class) == 90)
        rows.append(r)
    return rows


def summarise(d: pd.DataFrame) -> pd.DataFrame:
    out = []
    for loc_id, g in d.groupby("location_id", sort=False):
        m = g[g[FLAG].astype(bool)]
        has_ccap = (g.agreement != "no_independent_source").any()
        decided = g[g.agreement.isin(["agree", "disagree"])]
        edge = g[g.gsw_edge.isin([True, False])]
        out.append({
            "location_id": loc_id, "n_points": len(g), f"n_{FLAG}": len(m),
            "n_ccap_checked": int(has_ccap and len(decided)),
            f"n_{FLAG}_confirmed_by_ccap": int((m.ccap_marsh == True).sum()) if has_ccap else "",  # noqa: E712
            f"n_ccap_marsh_not_{FLAG}": int((g[~g[FLAG].astype(bool)].ccap_marsh == True).sum()) if has_ccap else "",  # noqa: E712
            "habitat_agreement_rate": round(float((decided.agreement == "agree").mean()), 3) if len(decided) else "",
            "n_gsw_checked": len(edge), "n_on_gsw_edge": int((edge.gsw_edge == True).sum()),  # noqa: E712
            f"n_{FLAG}_on_gsw_edge": int((m.gsw_edge == True).sum()),  # noqa: E712
            f"n_{FLAG}_confirmed_by_tidal_marsh": int((m.tm_marsh == True).sum()),  # noqa: E712
            f"n_tidal_marsh_not_{FLAG}": int((g[~g[FLAG].astype(bool)].tm_marsh == True).sum()),  # noqa: E712
            "tidal_marsh_agreement_rate": round(float((g.tm_agreement == "agree").mean()), 3),
            "independent_habitat_source": (f"NOAA C-CAP {CCAP_YEAR}; " if has_ccap else "")
                                          + f"Global tidal marshes {TM_YEAR} v{TM_VERSION}",
        })
    return pd.DataFrame(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="re-download instead of using the raw cache")
    ap.add_argument("--inventory", choices=("worldcover", "tidal_marsh"), default="worldcover")
    a = ap.parse_args(argv)
    use_inventory(a.inventory)
    pts = pd.read_csv(POINTS)
    cat = catalog()
    rows = []
    for loc_id, g in pts.groupby("location_id", sort=False):
        rows += check_location(loc_id, g, cat, a.refresh)
        print(loc_id, len(g), flush=True)
    d = pd.DataFrame(rows)[COLUMNS]
    OUT.mkdir(parents=True, exist_ok=True)
    d.to_csv(OUT / "habitat_crosscheck.csv", index=False, lineterminator="\n")
    s = summarise(d)
    s.to_csv(OUT / "location_summary.csv", index=False, lineterminator="\n")
    sums = [f"{hashlib.sha256((OUT / n).read_bytes()).hexdigest()}  {n}"
            for n in ("habitat_crosscheck.csv", "location_summary.csv")]
    (OUT / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    print(s.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
