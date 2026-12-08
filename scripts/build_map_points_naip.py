"""V6.1 comprehensive map: a second, 1 m NAIP edge-retreat trend at the US external map points.

The Landsat trend in data/external/map_points_v6_1/points_inputs.csv (pre_rate, from 30 m Landsat 8 land fractions in
2013-2015 and 2020-2022) is coarse for a marsh edge. Where 1 m NAIP four-band imagery exists for both epochs, this script
computes the same quantity from NAIP, on the same 100 m point cells, so the two estimates can be compared and their
spread shown as input uncertainty. It never changes points_inputs.csv and feeds no model fit.

Locations: Grand Bay (GB-1.0; Mississippi and Alabama NAIP), Ram Island (INTL-B120-RAMISLAND) and Wild Harbor
(INTL-FLORIDA-WILDHARBOR) (Massachusetts NAIP). No Texas imagery is requested.

Year choice (fixed before any comparison): for each state, the NAIP year nearest each Landsat epoch midpoint
(A 2014.0 within 2013-2015, B 2021.0 within 2020-2022); a tie goes to the earlier year (the longer interval).
  Mississippi 2014 -> 2021, Alabama 2013 -> 2021, Massachusetts 2014 -> 2021.

Land classification reuses scripts/naip_edge_extract.py:
  Year A: land = NDVI and near-infrared both at or above per-tile Otsu thresholds (16 m overview) (the 2010 method).
  Year B: a logistic-regression classifier per tile on red, green, blue, near-infrared and NDVI, trained on pixels deep
          inside year-A land or water of the same quarter-quad (8 m grid) (the later-year method). A year-B tile whose
          land share moves more than 0.10 from year A is dropped as a failure.
Point cells: the 100 m cells of points_inputs.csv (cell ix, iy on the location's UTM grid), read on a 2 m grid.
A cell's land fraction needs at least 90% valid pixels.
  pre_rate_naip = (land_fraction_A_naip - land_fraction_B_naip) * 100 m / (year_B - year_A)   [m/yr, retreat > 0]

Outputs: data/external/map_points_v6_1_naip/naip_trend.csv, naip_tile_inventory.csv, SHA256SUMS.txt.
Raw cache: data/raw/map_points_v6_1_naip/ (Git-ignored).
Usage: python scripts/build_map_points_naip.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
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
import shapely
from shapely.geometry import Point, shape
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from naip_edge_extract import features, land_of, ndvi_of, otsu  # noqa: E402

POINTS = ROOT / "data" / "external" / "map_points_v6_1" / "points_inputs.csv"
RAW = ROOT / "data" / "raw" / "map_points_v6_1_naip"
OUT = ROOT / "data" / "external" / "map_points_v6_1_naip"
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
CELL, RES, TRAIN_RES, COARSE = 100, 2.0, 8.0, 16.0
MIN_VALID, MAX_DRIFT = 0.90, 0.10
LOCATIONS = ("GB-1.0", "INTL-B120-RAMISLAND", "INTL-FLORIDA-WILDHARBOR")
YEARS = {"ms": (2014, 2021), "al": (2013, 2021), "ma": (2014, 2021)}       # fixed by the rule in the docstring
STATE_ORDER = {"GB-1.0": ("ms", "al"), "INTL-B120-RAMISLAND": ("ma",), "INTL-FLORIDA-WILDHARBOR": ("ma",)}
COLUMNS = ["point_id", "location_id", "state", "naip_year_A", "naip_year_B", "flight_date_A", "flight_date_B",
           "land_fraction_A_naip", "land_fraction_B_naip", "valid_A", "valid_B", "pre_rate_naip", "pre_rate_landsat",
           "difference", "note"]


def read_on_grid(href, crs, transform, width, height, bands=(1, 2, 3, 4)):
    """scripts/naip_edge_extract.read_on_grid with the target CRS as a parameter (that function fixes UTM 15N)."""
    target = abs(transform.a)
    err = None
    for _ in range(4):
        try:
            with rasterio.open(href) as probe:
                native = abs(probe.transform.a)
                n_ovr = len(probe.overviews(1))
            level = min(int(np.floor(np.log2(target / native + 1e-9))) - 1, n_ovr - 1)
            kwargs = {"overview_level": level} if level >= 0 else {}
            with rasterio.open(href, **kwargs) as src, WarpedVRT(src, crs=crs, transform=transform, width=width,
                                                               height=height, resampling=Resampling.average,
                                                               nodata=0) as v:
                return v.read(list(bands))
        except Exception as e:  # transient network errors
            err = e
    raise err


def tiles_for(points: pd.DataFrame, crs: str, cat) -> pd.DataFrame:
    """NAIP tiles of the chosen years that intersect the points' extent (no other year is opened)."""
    from pyproj import Transformer
    bbox = [points.lon.min() - 0.003, points.lat.min() - 0.003, points.lon.max() + 0.003, points.lat.max() + 0.003]
    tr = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    to_utm = lambda c: np.column_stack(tr.transform(c[:, 0], c[:, 1]))  # noqa: E731
    rows = []
    for state, years in YEARS.items():
        for year in years:
            for it in cat.search(collections=["naip"], bbox=bbox, datetime=f"{year}-01-01/{year}-12-31").items():
                if it.properties.get("naip:state") != state or int(it.properties["naip:year"]) != year:
                    continue
                rows.append({"item_id": it.id, "state": state, "year": year, "date": it.datetime.date().isoformat(),
                             "gsd": it.properties.get("gsd"), "quad": it.id[:15], "href": it.assets["image"].href,
                             "geometry_utm": shapely.transform(shape(it.geometry), to_utm)})
    return pd.DataFrame(rows)


def calibrate(tiles: pd.DataFrame, crs: str) -> pd.DataFrame:
    """Year-A Otsu thresholds per tile; year-B logistic classifier per tile trained on year-A interiors."""
    tiles = tiles.copy()
    for col in ("t_ndvi", "t_nir", "intercept", "train_accuracy", "land_share", "land_share_A"):
        tiles[col] = np.nan
    tiles["coef"] = None
    is_a = tiles.apply(lambda r: r.year == YEARS[r.state][0], axis=1)
    tiles["epoch"] = np.where(is_a, "A", "B")

    def threshold(row):
        with rasterio.open(pc.sign(row.href)) as src:
            f = max(1, int(COARSE / abs(src.transform.a)))
            red, nir = src.read([1, 4], out_shape=(2, src.height // f, src.width // f), resampling=Resampling.average)
        v = ndvi_of(red, nir)
        ok = np.isfinite(v)
        return otsu(v[ok]), otsu(nir[ok].astype("float32"), value_range=(0, 256))

    a = tiles[tiles.epoch == "A"]
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(threshold, a.itertuples()))
    tiles.loc[a.index, "t_ndvi"] = [r[0] for r in res]
    tiles.loc[a.index, "t_nir"] = [r[1] for r in res]

    def train(row):
        base = tiles[(tiles.epoch == "A") & (tiles.quad == row.quad) & (tiles.state == row.state)]
        if base.empty:
            return None
        b = base.iloc[0]
        x0, y0, x1, y1 = row.geometry_utm.bounds
        t8 = from_origin(x0, y1, TRAIN_RES, TRAIN_RES)
        w, h = int((x1 - x0) / TRAIN_RES), int((y1 - y0) / TRAIN_RES)
        ra = read_on_grid(pc.sign(b.href), crs, t8, w, h, bands=(1, 4))
        land_a = land_of(ra[0], ra[1], b.t_ndvi, b.t_nir)
        later = read_on_grid(pc.sign(row.href), crs, t8, w, h)
        X = features(later)
        ok = np.isfinite(X).all(axis=-1) & (later.sum(axis=0) > 0) & np.isfinite(land_a)
        inner_land = ndimage.binary_erosion(land_a == 1, iterations=4) & ok
        inner_water = ndimage.binary_erosion(land_a == 0, iterations=4) & ok
        rng = np.random.default_rng(0)
        il = rng.permutation(np.flatnonzero(inner_land.ravel()))[:20000]
        iw = rng.permutation(np.flatnonzero(inner_water.ravel()))[:20000]
        if len(il) < 200 or len(iw) < 200:
            return None
        Xs = np.vstack([X.reshape(-1, 5)[il], X.reshape(-1, 5)[iw]])
        ys = np.r_[np.ones(len(il)), np.zeros(len(iw))]
        mu, sd = Xs.mean(0), Xs.std(0) + 1e-6
        half = rng.random(len(ys)) < 0.5
        m = LogisticRegression(class_weight="balanced", max_iter=1000).fit((Xs[half] - mu) / sd, ys[half])
        acc = float(m.score((Xs[~half] - mu) / sd, ys[~half]))
        coef = m.coef_[0] / sd
        intercept = float(m.intercept_[0] - (m.coef_[0] * mu / sd).sum())
        land = (X @ coef + intercept >= 0).astype("float32")
        land[~ok] = np.nan
        both = ok & np.isfinite(land_a)
        return list(coef), intercept, acc, float(np.nanmean(land[both])), float(np.nanmean(land_a[both]))

    b = tiles[tiles.epoch == "B"]
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(train, b.itertuples()))
    for idx, r in zip(b.index, res):
        if r is not None:
            tiles.at[idx, "coef"] = r[0]
            tiles.at[idx, "intercept"], tiles.at[idx, "train_accuracy"] = r[1], r[2]
            tiles.at[idx, "land_share"], tiles.at[idx, "land_share_A"] = r[3], r[4]
    tiles["usable"] = (tiles.epoch == "A") | (tiles.coef.notna() & ((tiles.land_share - tiles.land_share_A).abs() <= MAX_DRIFT))
    return tiles


def classify(bands, tile):
    if tile.epoch == "A":
        return land_of(bands[0], bands[3], tile.t_ndvi, tile.t_nir)
    X = features(bands)
    ok = np.isfinite(X).all(axis=-1) & (bands.sum(axis=0) > 0)
    land = (X @ np.asarray(tile.coef) + tile.intercept >= 0).astype("float32")
    land[~ok] = np.nan
    return land


def cell_fraction(point, tiles: pd.DataFrame, crs: str, state: str, epoch: str):
    """Land fraction of one 100 m cell on a 2 m grid from the state's tiles of that epoch (first valid tile wins)."""
    n = int(CELL / RES)
    t = from_origin(point.ix * CELL, (point.iy + 1) * CELL, RES, RES)
    centre = Point(point.ix * CELL + CELL / 2, point.iy * CELL + CELL / 2)
    land = np.full((n, n), np.nan, dtype="float32")
    dates = []
    for tile in tiles[(tiles.state == state) & (tiles.epoch == epoch) & tiles.usable].itertuples():
        if not tile.geometry_utm.buffer(CELL).contains(centre):
            continue
        lv = classify(read_on_grid(pc.sign(tile.href), crs, t, n, n), tile)
        put = np.isfinite(lv) & np.isnan(land)
        if put.any():
            land[put] = lv[put]
            dates.append(tile.date)
        if np.isfinite(land).mean() >= MIN_VALID:
            break
    valid = float(np.isfinite(land).mean())
    frac = float(np.nanmean(land)) if valid >= MIN_VALID else np.nan
    return frac, valid, (dates[0] if dates else None)


def build(loc_id: str, points: pd.DataFrame, cat) -> tuple[pd.DataFrame, pd.DataFrame]:
    crs = points.crs.iloc[0]
    tiles = calibrate(tiles_for(points, crs, cat), crs)
    print(f"{loc_id}: tiles {tiles.groupby(['state', 'year']).size().to_dict()}, usable "
          f"{tiles.groupby(['state', 'year']).usable.sum().to_dict()}", flush=True)

    def one(p):
        out = {"point_id": p.point_id, "location_id": loc_id, "pre_rate_landsat": p.pre_rate}
        notes = []
        for state in STATE_ORDER[loc_id]:
            fa, va, da = cell_fraction(p, tiles, crs, state, "A")
            fb, vb, db = cell_fraction(p, tiles, crs, state, "B")
            if np.isfinite(fa) and np.isfinite(fb):
                ya, yb = YEARS[state]
                out.update(state=state, naip_year_A=ya, naip_year_B=yb, flight_date_A=da, flight_date_B=db,
                           land_fraction_A_naip=fa, land_fraction_B_naip=fb, valid_A=va, valid_B=vb,
                           pre_rate_naip=(fa - fb) * CELL / (yb - ya))
                break
            notes.append(f"{state}: valid share A {va:.2f}, B {vb:.2f}")
        else:
            out["note"] = "no usable NAIP pair (" + "; ".join(notes) + ")"
        return out

    with ThreadPoolExecutor(12) as ex:
        rows = list(ex.map(one, points.itertuples(index=False)))
    df = pd.DataFrame(rows).reindex(columns=COLUMNS)
    df["note"] = df["note"].astype(object)
    df["difference"] = df.pre_rate_naip - df.pre_rate_landsat
    df.loc[df.pre_rate_naip.notna() & df.pre_rate_landsat.isna(), "note"] = "no Landsat trend at this point"
    inv = tiles.drop(columns=["geometry_utm", "href", "coef"]).assign(location_id=loc_id)
    return df, inv


def main() -> int:
    global POINTS, RAW, OUT
    if "--inventory" in sys.argv and sys.argv[sys.argv.index("--inventory") + 1] == "tidal_marsh":
        # the rebuilt inventory (marsh from the tidal-marsh map), into its own folders
        POINTS = ROOT / "data" / "external" / "map_points_v6_1_tm" / "points_inputs.csv"
        RAW = ROOT / "data" / "raw" / "map_points_v6_1_tm_naip"
        OUT = ROOT / "data" / "external" / "map_points_v6_1_tm_naip"
    RAW.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    pts = pd.read_csv(POINTS)
    cat = pystac_client.Client.open(STAC, modifier=pc.sign_inplace)
    frames, invs = [], []
    for loc_id in LOCATIONS:
        df, inv = build(loc_id, pts[pts.location_id == loc_id], cat)
        df.to_csv(RAW / f"naip_trend_{loc_id}.csv", index=False)
        frames.append(df)
        invs.append(inv)
    pd.concat(frames).round(6).to_csv(OUT / "naip_trend.csv", index=False)
    pd.concat(invs).round(6).to_csv(OUT / "naip_tile_inventory.csv", index=False)
    sums = [f"{hashlib.sha256((OUT / n).read_bytes()).hexdigest()}  {n}" for n in ("naip_trend.csv", "naip_tile_inventory.csv")]
    (OUT / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    out = pd.concat(frames)
    print(json.dumps({"points": int(len(out)), "with_naip_trend": int(out.pre_rate_naip.notna().sum())}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
