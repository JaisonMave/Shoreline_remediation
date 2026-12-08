"""Track A / Wave 1 pre-freeze TXY cohort and pre-spill features."""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import planetary_computer as pc
import pystac_client
import rasterio
import rasterio.warp
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from scipy import ndimage
from shapely.geometry import box, shape


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "txy_v2"
OUT = ROOT / "data" / "external" / "txy_marsh_v2"
ESIL = RAW / "esil" / "esil.shp"
LAND16 = RAW / "land16.tif"
CRS = "EPSG:32615"
CELL = 100
RES16 = 16.0
NAIP_WINDOW = "2012-01-01T00:00:00Z/2012-12-31T23:59:59Z"
EPOCHS = {
    "A": ("2000-01-01T00:00:00Z/2002-12-31T23:59:59Z", "landsat-5"),
    "B": ("2009-01-01T00:00:00Z/2011-12-31T23:59:59Z", "landsat-5"),
}
MID_A, MID_B = 2001.0, 2010.0
MIN_SCENES, MIN_ENDMEMBER, MAX_DISAGREEMENT = 5, 500, 0.4
LANDSAT_RES = 30.0
FETCH_CAP = 10000.0
MARGIN = 12000.0

sys.path.insert(0, str(ROOT / "scripts"))
from naip_edge_extract import land_of, ndvi_of, otsu, read_on_grid  # noqa: E402


def ensure_paths():
    OUT.mkdir(parents=True, exist_ok=True)


def cohort():
    if not ESIL.exists():
        raise FileNotFoundError(f"Expected NOAA ESIL shoreline lines: {ESIL}")
    lines = gpd.read_file(ESIL)
    if "ESI" not in lines:
        raise ValueError("NOAA ESIL layer has no ESI field")
    lines = lines[lines["ESI"].astype(str).str.contains("10A", regex=False, na=False)].to_crs(CRS)
    roi_ll = box(-94.96, 29.28, -94.68, 29.52)
    roi = gpd.GeoSeries([roi_ll], crs="EPSG:4326").to_crs(CRS).iloc[0]
    lines = lines[lines.geometry.intersects(roi)].copy()
    lines.geometry = lines.geometry.intersection(roi)
    lines = lines[~lines.geometry.is_empty]
    if lines.empty:
        raise RuntimeError("No ESIL line record containing 10A intersects the requested area")

    minx, miny, maxx, maxy = lines.total_bounds
    ix0, iy0 = math.floor(minx / CELL), math.floor(miny / CELL)
    ix1, iy1 = math.floor(maxx / CELL), math.floor(maxy / CELL)
    grid = gpd.GeoDataFrame(
        [
            {
                "ix": ix,
                "iy": iy,
                "cell_id": f"{ix}_{iy}",
                "geometry": box(ix * CELL, iy * CELL, (ix + 1) * CELL, (iy + 1) * CELL),
            }
            for ix in range(ix0, ix1 + 1)
            for iy in range(iy0, iy1 + 1)
        ],
        crs=CRS,
    )
    hits = gpd.sjoin(grid, lines[["geometry"]], how="inner", predicate="intersects")
    hits = hits.drop_duplicates("cell_id").drop(columns=["index_right"])
    centers = gpd.GeoSeries(hits.geometry.centroid, crs=CRS).to_crs("EPSG:4326")
    hits["center_lon"], hits["center_lat"] = centers.x.to_numpy(), centers.y.to_numpy()
    hits = hits[
        hits.center_lon.between(-94.96, -94.68)
        & hits.center_lat.between(29.28, 29.52)
    ].sort_values(["ix", "iy"], kind="mergesort").reset_index(drop=True)
    if hits.empty:
        raise RuntimeError("No line-intersecting cells remain inside the requested geographic bounds")

    candidates = hits[["cell_id", "ix", "iy", "center_lon", "center_lat"]]
    candidates.to_csv(OUT / "candidate_cells_all.csv", index=False)
    count = len(candidates)
    if count > 400:
        selected = hits.iloc[np.rint(np.linspace(0, count - 1, 350)).astype(int)].copy()
        sampling = "350 rank-spaced records from sorted (ix,iy), indices round(linspace(0,N-1,350))"
    elif count >= 300:
        selected = hits.copy()
        sampling = "all records, already within 300-400"
    else:
        summary = {
            "status": "BLOCKED_BEFORE_IMAGERY",
            "candidate_count_before_sampling": count,
            "reason": "Corrected ESIL line cohort has fewer than 300 cells; no imagery was queried.",
            "geometry_source": "NOAA ESIL shoreline line layer",
            "sampling_sort": ["ix", "iy"],
        }
        (OUT / "cohort_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        raise RuntimeError(summary["reason"])
    if not 300 <= len(selected) <= 400:
        raise RuntimeError(f"Selected {len(selected)} cells; required 300-400")
    selected[["cell_id", "ix", "iy", "center_lon", "center_lat"]].to_csv(
        OUT / "cohort_cells.csv", index=False
    )
    summary = {
        "status": "CORRECTED_COHORT",
        "bounds_lon_lat": [-94.96, 29.28, -94.68, 29.52],
        "geometry_source": "NOAA ESIL shoreline lines; ESI field contains literal 10A",
        "grid_crs": CRS,
        "cell_size_m": CELL,
        "grid_origin_convention": "ix=floor(x/100), iy=floor(y/100); square=[ix*100,(ix+1)*100] x [iy*100,(iy+1)*100]",
        "cell_rule": "line geometry intersects 100 m cell; cell centroid is within requested lon/lat bounds",
        "candidate_count_before_sampling": count,
        "retained_count": len(selected),
        "sampling": sampling,
        "sampling_sort": ["ix", "iy"],
        "imagery_accessed_before_sampling": False,
    }
    (OUT / "cohort_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


def client():
    return pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1")


def selected_cells():
    p = OUT / "cohort_cells.csv"
    if not p.exists():
        raise FileNotFoundError("Run --cohort-only before image access")
    cells = pd.read_csv(p)
    if not 300 <= len(cells) <= 400 or cells.cell_id.nunique() != len(cells):
        raise RuntimeError("Selected cohort is not a unique 300-400 cell sample")
    return cells


def build_land16(cells, catalog):
    x0 = cells.ix.min() * CELL - MARGIN
    x1 = (cells.ix.max() + 1) * CELL + MARGIN
    y0 = cells.iy.min() * CELL - MARGIN
    y1 = (cells.iy.max() + 1) * CELL + MARGIN
    width, height = int((x1 - x0) / RES16), int((y1 - y0) / RES16)
    transform = from_origin(x0, y1, RES16, RES16)
    bbox_ll = rasterio.warp.transform_bounds(CRS, "EPSG:4326", x0, y0, x1, y1)
    extent = box(x0, y0, x1, y1)
    items = list(catalog.search(
        collections=["naip"], bbox=list(bbox_ll), datetime=NAIP_WINDOW
    ).items())
    items = [
        item for item in items
        if item.datetime is not None
        and item.datetime.year == 2012
        and int(item.properties.get("naip:year", 2012)) == 2012
        and item.geometry is not None
        and gpd.GeoSeries([shape(item.geometry)], crs="EPSG:4326").to_crs(CRS).iloc[0].intersects(extent)
    ]
    if not items:
        raise RuntimeError("No 2012-only NAIP assets cover the land16 grid")

    land = np.full((height, width), np.nan, dtype="float32")
    inventory = []
    for i, item in enumerate(items, start=1):
        href = item.assets["image"].href
        try:
            with rasterio.open(pc.sign(href)) as src:
                factor = max(1, int(RES16 / abs(src.transform.a)))
                red, nir = src.read(
                    [1, 4],
                    out_shape=(2, src.height // factor, src.width // factor),
                    resampling=Resampling.average,
                )
            ndvi = ndvi_of(red, nir)
            valid = np.isfinite(ndvi)
            if not valid.any():
                raise ValueError("no valid pixels for Otsu thresholds")
            t_ndvi = otsu(ndvi[valid])
            t_nir = otsu(nir[valid].astype("float32"), value_range=(0, 256))
            bands = read_on_grid(pc.sign(href), transform, width, height, bands=(1, 4))
            classified = land_of(bands[0], bands[1], t_ndvi, t_nir)
            put = np.isfinite(classified) & np.isnan(land)
            land[put] = classified[put]
            inventory.append({
                "item_id": item.id,
                "date": item.datetime.date().isoformat(),
                "year": 2012,
                "asset": "image",
                "opened": True,
                "t_ndvi": t_ndvi,
                "t_nir": t_nir,
                "filled_pixels": int(put.sum()),
            })
        except Exception as exc:
            inventory.append({
                "item_id": item.id,
                "date": item.datetime.date().isoformat(),
                "year": 2012,
                "asset": "image",
                "opened": True,
                "error": f"{type(exc).__name__}: {exc}",
            })
        print(f"2012 NAIP {i}/{len(items)} {item.id}", flush=True)

    with rasterio.open(
        LAND16,
        "w",
        driver="GTiff",
        height=height,
        width=width,
        count=1,
        dtype="float32",
        crs=CRS,
        transform=transform,
        nodata=np.nan,
        compress="deflate",
    ) as dst:
        dst.write(land, 1)
        dst.update_tags(
            source="USDA NAIP",
            naip_year="2012",
            classification="NDVI and NIR each >= per-tile Otsu threshold",
            grid_resolution_m="16",
            margin_m=str(int(MARGIN)),
        )
    pd.DataFrame(inventory).to_csv(OUT / "naip_2012_scene_inventory.csv", index=False)
    print(f"land16.tif: {width} x {height}; valid share={np.isfinite(land).mean():.3f}")


def load_land16():
    if not LAND16.exists():
        raise FileNotFoundError("2012 land16.tif has not been built")
    with rasterio.open(LAND16) as src:
        tags = src.tags()
        if tags.get("naip_year") != "2012":
            raise RuntimeError("Cached land16.tif is not explicitly tagged as 2012 NAIP")
        return src.read(1), src.transform, src.crs


def cell_land_fraction(cells, land, transform):
    rows = []
    height, width = land.shape
    for cell in cells.itertuples(index=False):
        xs = cell.ix * CELL + (np.arange(10) + 0.5) * 10
        ys = cell.iy * CELL + (np.arange(10) + 0.5) * 10
        cols = np.clip(((xs - transform.c) / RES16).astype(int), 0, width - 1)
        row_ix = np.clip(((transform.f - ys) / RES16).astype(int), 0, height - 1)
        values = land[np.ix_(row_ix, cols)]
        valid = np.isfinite(values)
        vf = float(valid.mean())
        frac = float(np.nanmean(values)) if vf >= 0.90 else np.nan
        rows.append({
            "cell_id": cell.cell_id,
            "land_fraction_2012": frac,
            "land_valid_fraction_2012": vf,
        })
    return pd.DataFrame(rows)


def circular_water_fraction(cells, land, transform, radius_m):
    height, width = land.shape
    radius = int(radius_m / RES16)
    yy, xx = np.mgrid[-radius:radius + 1, -radius:radius + 1]
    disk = xx * xx + yy * yy <= radius * radius
    cx = ((cells.ix * CELL + CELL / 2 - transform.c) / RES16).astype(int).clip(0, width - 1).values
    cy = ((transform.f - (cells.iy * CELL + CELL / 2)) / RES16).astype(int).clip(0, height - 1).values
    fractions = []
    for row, col in zip(cy, cx):
        rows, cols = row + yy, col + xx
        inside = disk & (rows >= 0) & (rows < height) & (cols >= 0) & (cols < width)
        values = land[np.clip(rows, 0, height - 1), np.clip(cols, 0, width - 1)]
        valid = inside & np.isfinite(values)
        valid_count = int(valid.sum())
        fractions.append(
            float(np.sum(1.0 - values[valid].astype("float64")) / valid_count)
            if valid_count else np.nan
        )
    return np.asarray(fractions, dtype="float64")


def exposure_features(cells, land, transform):
    height, width = land.shape
    valid = np.isfinite(land).astype(float)
    water = np.where(valid > 0, 1 - np.nan_to_num(land), 0)
    radius = int(250 / RES16)
    yy, xx = np.mgrid[-radius:radius + 1, -radius:radius + 1]
    disk = (xx ** 2 + yy ** 2 <= radius * radius).astype(float)
    water250 = ndimage.convolve(water, disk, mode="constant") / np.maximum(
        ndimage.convolve(valid, disk, mode="constant"), 1
    )
    cx = ((cells.ix * CELL + CELL / 2 - transform.c) / RES16).astype(int).clip(0, width - 1).values
    cy = ((transform.f - (cells.iy * CELL + CELL / 2)) / RES16).astype(int).clip(0, height - 1).values
    water1000 = circular_water_fraction(cells, land, transform, 1000)
    is_land = np.nan_to_num(land, nan=0.0) >= 0.5
    steps = np.arange(1, int(FETCH_CAP / RES16) + 1)
    fetch = np.zeros(len(cells), dtype="float64")
    for angle in np.deg2rad(np.arange(0, 360, 22.5)):
        dx, dy = np.cos(angle), -np.sin(angle)
        px = cx[:, None] + np.outer(np.ones(len(cx)), steps) * dx
        py = cy[:, None] + np.outer(np.ones(len(cy)), steps) * dy
        inside = (px >= 0) & (px < width) & (py >= 0) & (py < height)
        hit = np.zeros(px.shape, dtype=bool)
        hit[inside] = is_land[py[inside].astype(int), px[inside].astype(int)]
        seen_water = np.cumsum(~hit & inside, axis=1) > 0
        blocked = hit & seen_water
        first = np.where(blocked.any(axis=1), blocked.argmax(axis=1), len(steps) - 1)
        start = np.where(seen_water.any(axis=1), seen_water.argmax(axis=1), first)
        fetch += np.clip((first - start) * RES16, 0, FETCH_CAP)
    return pd.DataFrame({
        "cell_id": cells.cell_id,
        "water_1km_t0": water1000,
        "water_250m_t0": water250[cy, cx],
        "fetch_mean_m": fetch / 16,
        "log_fetch": np.log(fetch / 16 + RES16),
    })


def landsat_grid(cells):
    x0 = cells.ix.min() * CELL - 300
    x1 = (cells.ix.max() + 1) * CELL + 300
    y0 = cells.iy.min() * CELL - 300
    y1 = (cells.iy.max() + 1) * CELL + 300
    width = int(np.ceil((x1 - x0) / LANDSAT_RES))
    height = int(np.ceil((y1 - y0) / LANDSAT_RES))
    return from_origin(x0, y1, LANDSAT_RES, LANDSAT_RES), width, height, (x0, y0, x1, y1)


def warp_asset(href, transform, width, height, resampling=Resampling.nearest, nodata=None):
    source = pc.sign(href) if str(href).startswith(("http://", "https://")) else str(href)
    with rasterio.open(source) as src:
        fill = nodata if nodata is not None else src.nodata
        with WarpedVRT(
            src,
            crs=CRS,
            transform=transform,
            width=width,
            height=height,
            resampling=resampling,
            nodata=fill,
        ) as vrt:
            return vrt.read(1)


def landsat_epoch(cells, epoch, date_window, platform, land16, land16_transform, catalog):
    transform, width, height, bounds = landsat_grid(cells)
    land30 = warp_asset(str(LAND16), transform, width, height, Resampling.average, np.nan)
    inner_land = ndimage.binary_erosion(land30 >= 0.999, iterations=2)
    inner_water = ndimage.binary_erosion(land30 <= 0.001, iterations=2)
    bbox_ll = rasterio.warp.transform_bounds(CRS, "EPSG:4326", *bounds)
    items = list(catalog.search(
        collections=["landsat-c2-l2"],
        bbox=list(bbox_ll),
        datetime=date_window,
        query={"eo:cloud_cover": {"lt": 30}, "platform": {"eq": platform}},
    ).items())
    items = [i for i in items if i.datetime and 4 <= i.datetime.month <= 10]
    if not items:
        raise RuntimeError(f"No {epoch} Landsat scenes passed cloud, platform, date, and month filters")

    fractions, inventory = [], []
    mask_bits = 0b111010
    for number, item in enumerate(items, start=1):
        record = {
            "item_id": item.id,
            "epoch": epoch,
            "date": item.datetime.date().isoformat(),
            "platform": item.properties.get("platform"),
            "eo_cloud_cover": item.properties.get("eo:cloud_cover"),
            "asset_names": ",".join(item.assets.keys()),
            "used": False,
        }
        try:
            swir = warp_asset(item.assets["swir16"].href, transform, width, height).astype("float32")
            qa = warp_asset(item.assets["qa_pixel"].href, transform, width, height)
            clear = (swir > 0) & (qa > 1) & ((qa & mask_bits) == 0)
            reflectance = swir * 2.75e-5 - 0.2
            land_pixels = inner_land & clear
            water_pixels = inner_water & clear
            record["clear_land_interior_pixels"] = int(land_pixels.sum())
            record["clear_water_interior_pixels"] = int(water_pixels.sum())
            if land_pixels.sum() < MIN_ENDMEMBER or water_pixels.sum() < MIN_ENDMEMBER:
                record["skip_reason"] = "fewer than 500 clear pixels in a 2012 NAIP interior class"
            else:
                land_value = float(np.median(reflectance[land_pixels]))
                water_value = float(np.median(reflectance[water_pixels]))
                record["land_endmember"] = land_value
                record["water_endmember"] = water_value
                if land_value - water_value < 0.02:
                    record["skip_reason"] = "land-water endmember contrast below 0.02"
                else:
                    fraction = np.clip(
                        (reflectance - water_value) / (land_value - water_value), 0, 1
                    ).astype("float32")
                    fraction[~clear] = np.nan
                    fractions.append(fraction)
                    record["used"] = True
                    record["clear_share"] = float(clear.mean())
        except Exception as exc:
            record["skip_reason"] = f"{type(exc).__name__}: {exc}"
        inventory.append(record)
        if number % 10 == 0 or number == len(items):
            print(f"Landsat {epoch} scene {number}/{len(items)}", flush=True)

    stack = [f for f in fractions if f is not None]
    if not stack:
        raise RuntimeError(f"No {epoch} Landsat scenes passed the exact endmember procedure")
    n = np.isfinite(stack).sum(axis=0)
    with np.errstate(all="ignore"):
        median = np.nanmedian(np.stack(stack), axis=0)
    median[n < MIN_SCENES] = np.nan
    x0, y1 = transform.c, transform.f
    rows = []
    for cell in cells.itertuples(index=False):
        xs = cell.ix * CELL + (np.arange(10) + 0.5) * 10
        ys = cell.iy * CELL + (np.arange(10) + 0.5) * 10
        cols = np.clip(((xs - x0) / LANDSAT_RES).astype(int), 0, width - 1)
        row_ix = np.clip(((y1 - ys) / LANDSAT_RES).astype(int), 0, height - 1)
        sub = median[np.ix_(row_ix, cols)]
        good = np.isfinite(sub)
        vf = float(good.mean())
        rows.append({
            "cell_id": cell.cell_id,
            f"land_fraction_{epoch}": float(np.nanmean(sub)) if vf >= 0.90 else np.nan,
            f"valid_fraction_{epoch}": vf,
            f"n_scenes_median_{epoch}": float(np.median(n[np.ix_(row_ix, cols)])),
        })
    return pd.DataFrame(rows), inventory


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def write_report(cells, naip_inventory, landsat_inventory, merged, eligible, naip_metrics):
    old_dir = OUT / "superseded_first_attempt"
    old_files = {
        p.name: sha256(p) for p in sorted(old_dir.glob("*")) if p.is_file()
    }
    old_naip_inventory = pd.read_csv(old_dir / "naip_2012_scene_inventory.csv")
    old_landsat_inventory = pd.read_csv(old_dir / "landsat_prespill_scene_inventory.csv")
    landsat = pd.DataFrame(landsat_inventory)
    raw_files = [
        RAW / "TX_UpperCoast_2013_Metadata.zip",
        RAW / "TX_UpperCoast_2013_Shapefiles.zip",
        RAW / "esil" / "esil.shp",
        RAW / "esil" / "esil.dbf",
        RAW / "esil" / "esil.shx",
        RAW / "esil" / "esil.prj",
        LAND16,
    ]
    raw_hashes = {str(p.relative_to(ROOT)): sha256(p) for p in raw_files if p.exists()}
    naip_dates = [r["date"] for r in naip_inventory]
    with rasterio.open(LAND16) as source:
        land16 = source.read(1)
        land16_shape = [source.height, source.width]
        land16_valid_share = float(np.isfinite(land16).mean())
    report = {
        "report_id": "TXY-A-W1-pre-freeze",
        "status": "CORRECTED OUTPUTS CURRENT; NOT FROZEN",
        "protocol_frozen": False,
        "outcome_accessed": False,
        "outcome_metrics_computed": False,
        "access_boundary": {
            "naip_years_requested_or_read": [2012],
            "naip_2014_or_later_requested_or_read": False,
            "post_spill_outcomes_requested_or_read": False,
            "statement": "No post-2012 imagery was requested/read. STAC NAIP searches were date-bounded to calendar year 2012, and only 2012 NAIP items were opened.",
            "previously_disclosed_filesystem_listing": "A broad initial inventory enumerated filenames/sizes under existing raw and V1-result directories; it did not open file contents or request image assets.",
        },
        "superseded_first_attempt": {
            "status": "SUPERSEDED; NOT CURRENT",
            "artifacts_directory": str(old_dir.relative_to(ROOT)),
            "former_geometry": "ESIP polygons selected by exact ESI=10A; not a shoreline edge cohort",
            "former_cohort_count": 5031,
            "former_retained_count": 350,
            "former_naip_method": "MNDWI threshold 0 on 10 m data; 250 m and 1 km water fractions; 16 rays capped at 1 km",
            "former_pre_rate": "water-fraction difference converted to m/year; not the approved land-fraction procedure",
            "superseded_script_sha256": "EC6A96932E1008B318258C0697D7C3BD295B408C3AEC35042F8EA6BF2051D282",
            "accessed_pre_spill_item_ids": {
                "2012_NAIP": old_naip_inventory.item_id.tolist(),
                "Landsat_pre_spill": old_landsat_inventory.item_id.tolist(),
            },
            "no_post_2012_or_outcome_access": True,
            "sha256": old_files,
        },
        "execution_corrections": [
            "The first corrected-pipeline attempt queried 2012 NAIP metadata only, then stopped at a CRS mismatch before opening imagery; the CRS transform was fixed.",
            "Final corrected run opened only 2012 NAIP items and pre-spill Landsat A/B items listed in the current inventories.",
        ],
        "corrected_cohort": {
            "candidate_count_before_sampling": int(len(pd.read_csv(OUT / "candidate_cells_all.csv"))),
            "retained_count": int(len(cells)),
            "geometry_source": "NOAA ESIL shoreline line layer; ESI field contains literal 10A",
            "bounds_lon_lat": [-94.96, 29.28, -94.68, 29.52],
            "grid_crs": CRS,
            "cell_size_m": CELL,
            "cell_rule": "line intersects 100 m cell; centroid inside requested lon/lat bounds",
            "sampling": json.loads((OUT / "cohort_summary.json").read_text(encoding="utf-8"))["sampling"],
        },
        "corrected_naip": {
            "year": 2012,
            "items_opened": len(naip_inventory),
            "item_dates": [min(naip_dates), max(naip_dates)] if naip_dates else [],
            "raw_raster": str(LAND16.relative_to(ROOT)),
            "raw_raster_resolution_m": 16,
            "raw_raster_shape_rows_cols": land16_shape,
            "raw_raster_valid_pixel_share_in_full_margin": land16_valid_share,
            "mask": "existing naip_edge_extract.py: per-tile Otsu NDVI and NIR thresholds; land=NDVI>=threshold AND NIR>=threshold",
            "exposure_conventions": "naip_edge_extract.py: circular water disks on 16 m land16 grid, radius=int(radius_m/16); water fraction is water pixels / valid land16 pixels. Includes 1 km and 250 m disks. exposure_metrics.py: 16 compass rays; 10 km fetch cap; 12 km mosaic margin; log_fetch=log(fetch_mean_m+16).",
            "features": ["land_fraction_2012", "water_1km_t0", "water_250m_t0", "fetch_mean_m", "log_fetch"],
            "rows_with_water_1km": int(naip_metrics["water_1km_t0"].notna().sum()),
            "rows_with_water_250m": int(naip_metrics["water_250m_t0"].notna().sum()),
            "rows_with_fetch": int(naip_metrics["fetch_mean_m"].notna().sum()),
        },
        "corrected_landsat": {
            "source": "Landsat 5 Collection 2 Level-2",
            "epoch_A": EPOCHS["A"][0],
            "epoch_B": EPOCHS["B"][0],
            "cloud_filter": "eo:cloud_cover < 30",
            "months": "April through October inclusive",
            "scenes_in_inventory": landsat.groupby("epoch").size().to_dict(),
            "scenes_used_after_endmember_gates": landsat[landsat.used].groupby("epoch").size().to_dict(),
            "method": "2012 land16 warped to 30 m; 2-pixel binary erosion for pure land (>=0.999) and water (<=0.001) interiors; per-scene clear SWIR1 medians; >=500 clear pixels per endmember; contrast >=0.02; land fraction clipped to [0,1]; epoch pixel median with >=5 clear scenes; nearest 10x10 cell samples and valid_fraction>=0.90",
            "pre_rate": "(land_fraction_A - land_fraction_B) * 100 / (2010 - 2001), in m/year-equivalent land-loss units",
            "agreement_gate": "retain only if valid_fraction_A>=0.90, valid_fraction_B>=0.90, land_valid_fraction_2012>=0.90, and abs(land_fraction_2012-land_fraction_B)<=0.4",
            "item_inventory": str((OUT / "landsat_prespill_scene_inventory.csv").relative_to(ROOT)),
        },
        "current_prefeatures": {
            "cohort_rows": int(len(merged)),
            "eligible_rows_after_predeclared_gates": int(len(eligible)),
            "excluded_rows_by_predeclared_gate": int(len(merged) - len(eligible)),
            "eligibility_reason": "Predeclared valid-feature subset; exclusions failed the coverage/agreement gate.",
            "feature_columns": ["land_fraction_2012", "water_1km_t0", "water_250m_t0", "fetch_mean_m", "log_fetch", "land_fraction_A", "land_fraction_B", "pre_rate"],
            "has_water_1km_t0": True,
            "no_mndwi_feature": True,
        },
        "study_scope": {
            "scope_frozen": True,
            "transfer": "Physical ESI=10A marsh-retreat transfer; target is shoreline land-loss/retreat, not an oil-effect estimate.",
            "causal_oil_effect_claim": False,
            "incident_proximity": "Exploratory only; not a cohort-inclusion or prefeature-eligibility gate.",
            "limitation": "Observed marsh retreat may reflect multiple physical and environmental drivers; no causal oil effect is inferred.",
        },
        "accessed_assets": {
            "NOAA_sources": [
                "data/raw/txy_v2/TX_UpperCoast_2013_Metadata.zip",
                "data/raw/txy_v2/TX_UpperCoast_2013_Shapefiles.zip",
                "data/raw/txy_v2/esil/esil.shp and sidecars",
            ],
            "NAIP_item_ids": [r["item_id"] for r in naip_inventory],
            "Landsat_item_ids_by_epoch": {
                epoch: landsat.loc[landsat.epoch == epoch, "item_id"].tolist()
                for epoch in ("A", "B")
            },
            "cached_image_rasters": [str(LAND16.relative_to(ROOT))],
            "raw_satellite_cogs_saved": False,
        },
        "attribution_and_rights": {
            "NOAA": "NOAA OR&R, Texas Upper Coast 2013 ESI; InPort layer 40833/40834. Acknowledge source; not for navigation.",
            "NAIP": "USDA FSA / FPAC-BC GEO Branch, National Agriculture Imagery Program (2012); public-domain ruling accepted as directed.",
            "Landsat": "USGS/NASA Landsat Collection 2 Level-2; USGS requests source citation; public-domain ruling accepted as directed.",
            "planetary_computer_wrapper": "The user’s public-domain ruling resolves the collection-level proprietary wrapper for these USDA/USGS sources; it is not treated as a blocking gate.",
            "citations": [
                "https://www.fisheries.noaa.gov/inport/item/40833",
                "https://www.fisheries.noaa.gov/inport/item/40834",
                "https://catalog.data.gov/dataset/national-agriculture-imagery-program-naip-imagery",
                "https://www.usgs.gov/faqs/are-there-any-restrictions-use-or-redistribution-landsat-data",
            ],
        },
        "stop_conditions": [
            "This run is pre-spill feature extraction only; no outcomes were accessed and no scoring was performed.",
            "No causal oil effect is claimed; incident proximity is exploratory and does not determine cohort or feature eligibility.",
            "The 10 km fetch is capped; as in exposure_metrics.py, leaving the 12 km mosaic is treated as open water.",
        ],
        "sha256": {
            "raw_inputs_and_raster": raw_hashes,
            "v2_script": {
                str((ROOT / "scripts" / "run_txy_edge_v2.py").relative_to(ROOT)):
                    sha256(ROOT / "scripts" / "run_txy_edge_v2.py")
            },
            "report_self_hash_excluded": True,
        },
    }
    (OUT / "prefeature_summary.json").write_text(
        json.dumps(report["current_prefeatures"], indent=2), encoding="utf-8"
    )
    current_files = [
        p for p in sorted(OUT.iterdir())
        if p.is_file() and p.name not in {"prefreeze_report.json", "SHA256SUMS.txt"}
    ]
    report["sha256"]["current_outputs_except_this_report"] = {
        str(p.relative_to(ROOT)): sha256(p) for p in current_files
    }
    (OUT / "prefreeze_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report["current_prefeatures"], indent=2))


def features():
    cells = selected_cells()
    cat = client()
    if not LAND16.exists():
        build_land16(cells, cat)
    land, transform, source_crs = load_land16()
    if str(source_crs) != CRS:
        raise RuntimeError(f"land16 CRS is {source_crs}, expected {CRS}")
    naip_land = cell_land_fraction(cells, land, transform)
    exposure = exposure_features(cells, land, transform)
    naip_metrics = naip_land.merge(exposure, on="cell_id", how="inner")
    naip_metrics.to_csv(OUT / "naip_2012_features.csv", index=False)

    early, inv_a = landsat_epoch(
        cells, "A", EPOCHS["A"][0], EPOCHS["A"][1], land, transform, cat
    )
    late, inv_b = landsat_epoch(
        cells, "B", EPOCHS["B"][0], EPOCHS["B"][1], land, transform, cat
    )
    ls = early.merge(late, on="cell_id", how="outer")
    ls["pre_rate"] = (
        (ls["land_fraction_A"] - ls["land_fraction_B"]) * CELL / (MID_B - MID_A)
    )
    ls.to_csv(OUT / "landsat_prespill_features.csv", index=False)
    inventory = inv_a + inv_b
    pd.DataFrame(inventory).to_csv(OUT / "landsat_prespill_scene_inventory.csv", index=False)

    merged = (
        cells.merge(naip_metrics, on="cell_id", how="left")
        .merge(ls, on="cell_id", how="left")
    )
    merged, gates = apply_prefeature_gates(merged)
    merged.to_csv(OUT / "prefeatures.csv", index=False)
    eligible = merged[gates].copy()
    eligible.to_csv(OUT / "eligible_prefeatures.csv", index=False)
    pd.DataFrame(inventory).to_csv(OUT / "landsat_prespill_scene_inventory.csv", index=False)
    write_report(cells, pd.read_csv(OUT / "naip_2012_scene_inventory.csv").to_dict("records"),
                 inventory, merged, eligible, naip_metrics)


def apply_prefeature_gates(merged):
    gates = (
        (merged.valid_fraction_A >= 0.90)
        & (merged.valid_fraction_B >= 0.90)
        & (merged.land_valid_fraction_2012 >= 0.90)
        & ((merged.land_fraction_2012 - merged.land_fraction_B).abs() <= MAX_DISAGREEMENT)
    )
    merged["prefeature_eligible"] = gates
    merged["eligibility_reason"] = np.where(
        gates, "eligible", "failed predeclared coverage/agreement gate"
    )
    return merged, gates


def refresh_prefeatures_from_cache():
    cells = selected_cells()
    land, transform, source_crs = load_land16()
    if str(source_crs) != CRS:
        raise RuntimeError(f"land16 CRS is {source_crs}, expected {CRS}")
    naip_land = pd.read_csv(OUT / "naip_2012_features.csv")[
        ["cell_id", "land_fraction_2012", "land_valid_fraction_2012"]
    ]
    naip_metrics = naip_land.merge(
        exposure_features(cells, land, transform), on="cell_id", how="inner"
    )
    naip_metrics.to_csv(OUT / "naip_2012_features.csv", index=False)
    landsat_features = pd.read_csv(OUT / "landsat_prespill_features.csv")
    merged = (
        cells.merge(naip_metrics, on="cell_id", how="left")
        .merge(landsat_features, on="cell_id", how="left")
    )
    merged, gates = apply_prefeature_gates(merged)
    merged.to_csv(OUT / "prefeatures.csv", index=False)
    eligible = merged[gates].copy()
    eligible.to_csv(OUT / "eligible_prefeatures.csv", index=False)
    write_report(
        cells,
        pd.read_csv(OUT / "naip_2012_scene_inventory.csv").to_dict("records"),
        pd.read_csv(OUT / "landsat_prespill_scene_inventory.csv").to_dict("records"),
        merged,
        eligible,
        naip_metrics,
    )


def refresh_report():
    cells = selected_cells()
    naip_inventory = pd.read_csv(OUT / "naip_2012_scene_inventory.csv").to_dict("records")
    landsat_inventory = pd.read_csv(OUT / "landsat_prespill_scene_inventory.csv").to_dict("records")
    merged = pd.read_csv(OUT / "prefeatures.csv")
    eligible = pd.read_csv(OUT / "eligible_prefeatures.csv")
    naip_metrics = pd.read_csv(OUT / "naip_2012_features.csv")
    write_report(cells, naip_inventory, landsat_inventory, merged, eligible, naip_metrics)


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--cohort-only", action="store_true")
    group.add_argument("--features", action="store_true")
    group.add_argument("--refresh-prefeatures-from-cache", action="store_true")
    group.add_argument("--refresh-report", action="store_true")
    args = parser.parse_args()
    ensure_paths()
    if args.cohort_only:
        cohort()
    elif args.features:
        features()
    elif args.refresh_prefeatures_from_cache:
        refresh_prefeatures_from_cache()
    else:
        refresh_report()


if __name__ == "__main__":
    main()
