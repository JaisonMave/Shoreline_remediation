"""V8.3 X-LT3 open-data process predictors F1-F3 and H for the 12,696 P-BENCH cells (feature construction only).

No retreat outcome is read here. Cell geometry follows scripts/v8_3_physical_features.py: 100 m cells on the UTM 15N grid
(EPSG:32615), centre x = ix*100+50, y = iy*100+50. Cell identity, basin, ix, iy and cell_2km come from
data/external/v8_3_crms_features/cell_crms_features.csv (same 12,696 cells as the P-BENCH panel; cross-checked against the
in_scope rows of data/demo/p5_sites.csv using only the `cell` column).

Stages (run `python scripts/v8_3_process_features.py [f1|f2|f3|h|all]`; raw responses cached in data/raw/v8_3_process_cache/):
  f1  USGS CoNED NGOM2 1 m topobathy (NAVD88), windowed COG read via /vsicurl/ (HTTP range requests, no full download)
  f2  NOAA CO-OPS mdapi datums (MHW, MN, NAVD88), IDW of the 3 nearest NAVD88-referenced stations; inundation depth
  f3  distance to Mississippi River channels / Atchafalaya + Wax Lake Outlet (USGS NHD large-scale flowlines)
  h   HURDAT2 2010-2025 hindcast storm forcing (prefix hind_; concurrent with the outcome window, NOT a forecast predictor)
Output: data/external/v8_3_process/cell_process_features.csv and SOURCE.md. n_jobs <= 4.
"""
from __future__ import annotations

import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
CACHE = ROOT / "data/raw/v8_3_process_cache"
OUT = ROOT / "data/external/v8_3_process"
CELLS = ROOT / "data/external/v8_3_crms_features/cell_crms_features.csv"
SITES = ROOT / "data/demo/p5_sites.csv"
STATIONS_JSON = ROOT / "data/external/coops_tides/stations_waterlevels.json"
HURDAT_DIR = ROOT / "data/raw/v8_3_physical_cache"
CELL_M, UTM, CONED_CRS = 100, "EPSG:32615", "EPSG:6344"
N_JOBS = 4
SB_ITEM = "61df2301d34ed79294021f13"
CONED_URL = f"https://prod-is-usgs-sb-prod-publish.s3.amazonaws.com/{SB_ITEM}/NGOM2_CoNED_Topobathy_DEM_1m_cog.tif"
MDAPI = "https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations/{id}/datums.json?units=metric"
NHD = "https://hydro.nationalmap.gov/arcgis/rest/services/nhd/MapServer/6/query"
MISS_NAMES = ("Mississippi River", "Southwest Pass", "South Pass", "Pass a Loutre", "Main Pass", "Grand Pass",
              "Northeast Pass", "Octave Pass", "Tiger Pass")
ATCH_NAMES = ("Atchafalaya River", "Wax Lake Outlet", "Lower Atchafalaya River")
NAMED_STORMS = {"isaac2012": "AL092012", "zeta2020": "AL282020", "ida2021": "AL092021", "francine2024": "AL062024"}
IDW_POWER, IDW_K = 2.0, 3
NODATA_LT = -1e30


# ------------------------------------------------------------------ pure helpers (unit-tested)
def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance in km (mean Earth radius 6371.0088 km); broadcasts over numpy arrays."""
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi, dlam = p2 - p1, np.radians(lon2) - np.radians(lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlam / 2) ** 2
    return 2 * 6371.0088 * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


def idw_weights(dist_km, power=IDW_POWER, eps_km=0.1):
    """Normalised inverse-distance weights (sum to 1). Distances are floored at eps_km to avoid division by zero."""
    d = np.maximum(np.asarray(dist_km, dtype=float), eps_km)
    w = 1.0 / d ** power
    return w / w.sum(axis=-1, keepdims=True)


def inundation_depth(mhw_navd88_m, elev_median_m):
    """Depth of mean-high-water above the ground: positive = ground below MHW (flooded at MHW). Both NAVD88, metres."""
    return mhw_navd88_m - elev_median_m


def storm_power_index(vmax_kt, dist_km, radius_km=200.0):
    """sum over storms within radius_km of vmax^2 / max(dist, 10 km). Arrays are (cells, storms)."""
    v, d = np.asarray(vmax_kt, float), np.asarray(dist_km, float)
    term = np.where(np.isfinite(d) & (d <= radius_km), v ** 2 / np.maximum(d, 10.0), 0.0)
    return term.sum(axis=1)


# ------------------------------------------------------------------ cells
def load_cells() -> pd.DataFrame:
    d = pd.read_csv(CELLS, usecols=["cell", "lat", "lon", "basin", "cell_2km"])
    sp = d.cell.str.split("_", expand=True).astype(int)
    d["ix"], d["iy"] = sp[0], sp[1]
    d["x"], d["y"] = d.ix * CELL_M + CELL_M / 2, d.iy * CELL_M + CELL_M / 2
    assert len(d) == 12696 and d.cell.is_unique
    chk = pd.read_csv(SITES, usecols=["cell", "status"])
    assert set(chk[chk.status == "in_scope"].cell) == set(d.cell), "cell set differs from p5_sites in_scope"
    return d


# ------------------------------------------------------------------ F1
def _f1_group(args):
    import rasterio
    gid, g = args
    from pyproj import Transformer
    tr = Transformer.from_crs(UTM, CONED_CRS, always_xy=True)
    X, Y = tr.transform(g.x.values, g.y.values)
    for attempt in range(4):
        try:
            with rasterio.open("/vsicurl/" + CONED_URL) as s:
                T = s.transform
                col = np.floor((X - T.c) / T.a).astype(int)
                row = np.floor((T.f - Y) / -T.e).astype(int)
                half = CELL_M // 2
                c0, c1 = col.min() - half, col.max() + half
                r0, r1 = row.min() - half, row.max() + half
                from rasterio.windows import Window
                arr = s.read(1, window=Window(c0, r0, c1 - c0, r1 - r0), boundless=True, fill_value=np.nan)
            break
        except Exception as e:  # noqa: BLE001
            if attempt == 3:
                print("F1 FAILED group", gid, repr(e)[:200], flush=True)
                return pd.DataFrame({"cell": g.cell.values, "elev_median_m": np.nan, "elev_p10_m": np.nan,
                                     "elev_p90_m": np.nan, "elev_valid_frac": np.nan, "f1_error": 1})
            time.sleep(5 * (attempt + 1))
    arr = np.where(np.isfinite(arr) & (arr > NODATA_LT) & (arr < 200), arr, np.nan)
    rows = []
    for cell, c, r in zip(g.cell.values, col, row):
        w = arr[r - half - r0: r + half - r0, c - half - c0: c + half - c0]
        v = w[np.isfinite(w)]
        n = w.size
        if v.size == 0:
            rows.append((cell, np.nan, np.nan, np.nan, 0.0, 0))
        else:
            p10, med, p90 = np.percentile(v, [10, 50, 90])
            rows.append((cell, med, p10, p90, v.size / n, 0))
    return pd.DataFrame(rows, columns=["cell", "elev_median_m", "elev_p10_m", "elev_p90_m", "elev_valid_frac", "f1_error"])


def stage_f1(cells):
    cp = CACHE / "f1_cells.csv"
    if cp.exists():
        f1 = pd.read_csv(cp, dtype={"cell": str})
        if len(f1) == len(cells) and not f1.f1_error.any():
            print("F1 cached", cp); return f1.drop(columns="f1_error")
    groups = list(cells.groupby("cell_2km"))
    t0 = time.time(); res = []
    with ThreadPoolExecutor(N_JOBS) as ex:
        for i, df in enumerate(ex.map(_f1_group, groups), 1):
            res.append(df)
            if i % 50 == 0:
                print(f"F1 {i}/{len(groups)} groups, {(time.time() - t0) / 60:.1f} min", flush=True)
    f1 = pd.concat(res, ignore_index=True)
    f1.to_csv(cp, index=False)
    return f1.drop(columns="f1_error")


# ------------------------------------------------------------------ F2
def fetch_datums(station_ids):
    import requests
    (CACHE / "datums").mkdir(parents=True, exist_ok=True)
    out = {}
    for sid in station_ids:
        p = CACHE / "datums" / f"{sid}.json"
        if not p.exists():
            for k in range(4):
                try:
                    r = requests.get(MDAPI.format(id=sid), timeout=60)
                    r.raise_for_status(); p.write_text(r.text); break
                except Exception as e:  # noqa: BLE001
                    print("datums retry", sid, repr(e)[:100]); time.sleep(3 * (k + 1))
            else:
                continue
            time.sleep(0.4)
        out[sid] = json.loads(p.read_text())
    return out


def stage_f2(cells, elev_median):
    st = json.loads(STATIONS_JSON.read_text())["stations"]
    cand = [s for s in st if 28.0 <= s["lat"] <= 31.6 and -92.8 <= s["lng"] <= -88.0]
    dat = fetch_datums([s["id"] for s in cand])
    rows = []
    for s in cand:
        d = dat.get(s["id"])
        if not d or not d.get("datums"):
            rows.append(dict(id=s["id"], name=s["name"], lat=s["lat"], lng=s["lng"], status="no datums returned")); continue
        v = {x["name"]: x["value"] for x in d["datums"]}
        ok = all(k in v and v[k] is not None for k in ("MHW", "NAVD88", "MN"))
        rows.append(dict(id=s["id"], name=s["name"], lat=s["lat"], lng=s["lng"], epoch=d.get("epoch"),
                         datum_ref=d.get("OrthometricDatum"), units=d.get("units"),
                         mhw_navd88_m=(v["MHW"] - v["NAVD88"]) if ok else np.nan, mn_m=v.get("MN") if ok else np.nan,
                         status="ok" if ok else "missing MHW/NAVD88/MN"))
    sd = pd.DataFrame(rows)
    sd.to_csv(OUT / "tide_stations_used.csv", index=False)
    use = sd[sd.status == "ok"].reset_index(drop=True)
    D = haversine_km(cells.lat.values[:, None], cells.lon.values[:, None], use.lat.values[None, :], use.lng.values[None, :])
    nn = np.argsort(D, axis=1)[:, :IDW_K]
    dk = np.take_along_axis(D, nn, 1)
    w = idw_weights(dk)
    mhw = (w * use.mhw_navd88_m.values[nn]).sum(1)
    mn = (w * use.mn_m.values[nn]).sum(1)
    out = pd.DataFrame({"cell": cells.cell.values, "mhw_navd88_m": mhw, "mn_tidal_range_m": mn,
                        "nearest_tide_station_km": dk[:, 0]})
    out["inundation_depth_m"] = inundation_depth(out.mhw_navd88_m, elev_median)
    return out, use


# ------------------------------------------------------------------ F3
def fetch_nhd(names, bbox, tag):
    import requests
    p = CACHE / f"nhd_{tag}.geojson"
    if p.exists():
        return json.loads(p.read_text())["features"]
    where = "gnis_name IN (" + ",".join("'%s'" % n for n in names) + ")"
    feats, off = [], 0
    while True:
        for k in range(4):
            try:
                r = requests.get(NHD, params=dict(where=where, geometry=bbox, geometryType="esriGeometryEnvelope", inSR=4326,
                                                  outSR=4326, outFields="gnis_name,ftype,permanent_identifier", f="geojson",
                                                  resultOffset=off, resultRecordCount=500, orderByFields="objectid"),
                                 timeout=180).json()
                break
            except Exception as e:  # noqa: BLE001
                print("nhd retry", tag, repr(e)[:100]); time.sleep(5 * (k + 1))
        else:
            raise RuntimeError("NHD fetch failed " + tag)
        f = r.get("features", [])
        feats += f; off += len(f)
        if not f or not r.get("exceededTransferLimit", False) and len(f) < 500:
            break
    p.write_text(json.dumps(dict(type="FeatureCollection", features=feats)))
    return feats


def _dist_to_lines(feats, x, y):
    import shapely
    from pyproj import Transformer
    from shapely.geometry import shape
    from shapely.ops import transform
    tr = Transformer.from_crs(4326, UTM, always_xy=True)
    geoms = [transform(tr.transform, shape(f["geometry"])) for f in feats if f.get("geometry")]
    tree = shapely.STRtree(geoms)
    pts = shapely.points(x, y)
    _, d = tree.query_nearest(pts, return_distance=True, all_matches=False)
    return d / 1000.0, len(geoms)


def stage_f3(cells):
    miss = fetch_nhd(MISS_NAMES, "-91.6,28.7,-88.8,30.6", "mississippi")
    atch = fetch_nhd(ATCH_NAMES, "-92.3,29.0,-90.8,30.2", "atchafalaya")
    dm, nm = _dist_to_lines(miss, cells.x.values, cells.y.values)
    da, na = _dist_to_lines(atch, cells.x.values, cells.y.values)
    print("F3 flowline counts", nm, na)
    return pd.DataFrame({"cell": cells.cell.values, "dist_mississippi_channel_km": dm, "dist_atchafalaya_waxlake_km": da}), (nm, na)


# ------------------------------------------------------------------ H
def stage_h(cells):
    import v8_3_physical_features as pf
    from pyproj import Transformer
    storms, fn = pf.read_hurdat()
    tr = Transformer.from_crs(4326, UTM, always_xy=True)
    x, y = cells.x.values, cells.y.values
    res = {}
    for s in storms:
        r = pd.DataFrame(s["rec"], columns=["t", "lat", "lon", "v"]).drop_duplicates("t").sort_values("t")
        if r.empty or not (2010 <= r.t.iloc[0].year <= 2025) or r.v.max() < 34:
            continue
        tt = pd.date_range(r.t.min().floor("h"), r.t.max().ceil("h"), freq="1h")
        ti = (tt - r.t.iloc[0]).total_seconds().values; ts = (r.t - r.t.iloc[0]).dt.total_seconds().values
        lat, lon, v = (np.interp(ti, ts, r[c].values) for c in ("lat", "lon", "v"))
        ok = (lat > 18) & (lat < 38) & (lon > -100) & (lon < -78)
        keep = np.where(ok)[0]
        if len(keep) < 2:
            continue
        px, py = tr.transform(lon, lat)
        best_d, best_v = np.full(len(x), np.inf), np.zeros(len(x))
        for part in np.split(keep, np.where(np.diff(keep) > 1)[0] + 1):
            if len(part) >= 2:
                d, vm, _ = pf.seg_dist(x, y, px[part], py[part], v[part])
                m = d < best_d; best_d = np.where(m, d, best_d); best_v = np.where(m, vm, best_v)
        res[s["id"]] = dict(name=s["name"], year=int(r.t.iloc[0].year), vpeak=float(r.v.max()), d=best_d / 1000.0, v=best_v)
    D = pd.DataFrame({k: r["d"] for k, r in res.items()})
    V = pd.DataFrame({k: r["v"] for k, r in res.items()})
    ids = list(res)
    hur = [k for k in ids if res[k]["vpeak"] >= 64]
    near100 = [k for k in hur if D[k].min() <= 100.0]
    extra = [k for k in near100 if res[k]["year"] >= 2016 and k not in NAMED_STORMS.values()]
    out = pd.DataFrame({"cell": cells.cell.values})
    label = {}
    for nm, sid in NAMED_STORMS.items():
        assert sid in res and res[sid]["name"].lower() == re.sub(r"\d+", "", nm), (sid, res.get(sid, {}).get("name"))
        label[sid] = nm
    for sid in extra:
        label[sid] = f"{res[sid]['name'].lower()}{res[sid]['year']}"
    for sid, nm in label.items():
        out[f"hind_{nm}_min_dist_km"] = D[sid].values
        out[f"hind_{nm}_vmax_kt_at_closest"] = V[sid].values
    out["hind_n_hurricanes_100km_2010_2025"] = ((D[hur] <= 100.0) & (V[hur] >= 64.0)).sum(axis=1).values
    out["hind_storm_power_index"] = storm_power_index(V[ids].values, D[ids].values)
    info = dict(hurdat=fn, n_storms_ts=len(ids), n_hurricanes=len(hur), hurricanes_within_100km=[(k, res[k]["name"], res[k]["year"]) for k in near100],
                extra=[(k, res[k]["name"], res[k]["year"]) for k in extra])
    return out, info


# ------------------------------------------------------------------ assemble
def main(stage="all"):
    OUT.mkdir(parents=True, exist_ok=True); CACHE.mkdir(parents=True, exist_ok=True)
    cells = load_cells()
    f1 = stage_f1(cells)
    f2, use = stage_f2(cells, f1.set_index("cell").loc[cells.cell, "elev_median_m"].values)
    f3, (nm, na) = stage_f3(cells)
    h, hinfo = stage_h(cells)
    out = cells[["cell", "basin", "ix", "iy", "cell_2km", "lat", "lon"]].merge(f1, on="cell").merge(f2, on="cell") \
        .merge(f3, on="cell").merge(h, on="cell")
    assert len(out) == 12696
    out.to_csv(OUT / "cell_process_features.csv", index=False, float_format="%.6g")
    cov = out.drop(columns=["cell", "ix", "iy", "cell_2km"]).groupby("basin").agg(lambda s: s.notna().mean()).T.round(4)
    summ = out.drop(columns=["cell", "ix", "iy", "cell_2km", "lat", "lon"]).groupby("basin").describe().T
    cov.to_csv(OUT / "coverage_by_basin.csv"); summ.to_csv(OUT / "summary_by_basin.csv")
    write_source(use, nm, na, hinfo, cov)
    print(cov.to_string()); print("hurricanes within 100 km", hinfo)


def md_table(df, index=True):
    d = df.reset_index() if index else df
    head = "| " + " | ".join(map(str, d.columns)) + " |\n|" + "---|" * len(d.columns) + "\n"
    return head + "\n".join("| " + " | ".join(map(str, r)) + " |" for r in d.itertuples(index=False))


def write_source(use, nm, na, hinfo, cov):
    ep = md_table(use[["id", "name", "epoch", "mhw_navd88_m", "mn_m"]].round(3), index=False)
    txt = f"""# V8.3 process features F1-F3 and H (experiment X-LT3)

Generated by `scripts/v8_3_process_features.py` on {pd.Timestamp.now('UTC'):%Y-%m-%d}. 12,696 P-BENCH cells, one row each.
No retreat outcome was read. Cell centres: UTM 15N (EPSG:32615) x = ix*100+50, y = iy*100+50 (convention of
`scripts/v8_3_physical_features.py`); 100 m x 100 m footprint around the centre.

## F1 elevation: USGS CoNED NGOM2 (1 m topobathymetric DEM, NAVD88)
* ScienceBase item {SB_ITEM} (https://www.sciencebase.gov/catalog/item/{SB_ITEM}?format=json). The `files[].url` of the COG
  returns an HTML page; the `publishedS3Uri` in the item JSON supports HTTP range requests and was read via GDAL /vsicurl/:
  {CONED_URL}. Not downloaded (about 491 GB); only the windows covering the 2 km blocks (`cell_2km`) were read, at full 1 m
  resolution, CRS {CONED_CRS} (NAD83(2011) / UTM 15N; the 100 m cell grid is WGS84 UTM 15N, differing by about 1 m, ignored).
* Columns: elev_median_m, elev_p10_m, elev_p90_m (percentiles of valid 1 m pixels in the 100 m cell, metres NAVD88, negative
  = below datum), elev_valid_frac (valid pixels / 10,000; nodata -3.4e38 and values >= 200 m excluded).
* Vintage caveats: the DEM is a mixed-epoch composite (topography surveys 2002-2020, bathymetry 1885-2021 per the item
  metadata; docs/V8_3_DATA_ACQUISITION_R2.md section 3), published 2022. Per-tile vintage was NOT extracted (UNVERIFIED;
  would need the 523 MB spatial-metadata gpkg). It is therefore not the 2010 baseline surface and may include post-2010
  topography (and post-2010 land loss as open-water bathymetry). Elevation over marsh from lidar is biased high by dense
  vegetation (typically decimetres) and is uncorrected. Licence text: UNVERIFIED (none found in the record).

## F2 tides: NOAA CO-OPS datums API
* Station list: data/external/coops_tides/stations_waterlevels.json (CO-OPS mdapi stations.json, type=waterlevels).
  Candidate stations within lat 28.0-31.6, lon -92.8 to -88.0. Datums per station: {MDAPI.format(id='<id>')}.
* mhw_navd88_m = MHW - NAVD88 (both given relative to the station datum in the API), metres. mn_tidal_range_m = MN (mean
  range of tide). Both inverse-distance weighted (power {IDW_POWER:g}, haversine distance) over the {IDW_K} nearest stations that
  report MHW, MN and NAVD88; nearest_tide_station_km = distance to the nearest such station.
  inundation_depth_m = mhw_navd88_m - elev_median_m (positive = ground below MHW).
* Stations used and tidal epochs (NAVD88 and MHW are tied to the epoch listed):

{ep}

* BLOCKED (no NAVD88 relation available): stations whose datums.json lists no NAVD88 entry (status `missing MHW/NAVD88/MN`
  in tide_stations_used.csv) cannot be tied to NAVD88 from this API and were excluded, notably the Louisiana coastal gauges
  Grand Isle 8761724, Port Fourchon 8762075, Pilots Station East 8760922, Pilottown 8760721, West Bank 1 8762482, Eugene
  Island 8764314 and Carrollton 8761955. Nearest usable stations are therefore farther (see nearest_tide_station_km), which
  degrades the MHW / tidal-range interpolation especially for Terrebonne. The datums `datum=` query parameter did not
  change the reference; the benchmarks endpoint was not used (no NAVD88 elevations returned).
* Caveat: interpolating a tide level across estuaries and lakes is coarse; water level inside marshes is damped relative to
  the open coast stations. Station tidal-datum epochs are not harmonised to a single epoch and are not matched to the DEM
  vintage. Full per-station detail: `tide_stations_used.csv`.

## F3 sediment-supply proxies: distance to river channels
* Source: USGS National Hydrography Dataset (NHD) large-scale flowlines, The National Map ArcGIS service
  {NHD} (layer 6), queried by `gnis_name`.
  Mississippi set (lower river and birdfoot passes): {', '.join(MISS_NAMES)}; {nm} flowline segments (bbox -91.6,28.7,-88.8,30.6).
  Atchafalaya set: {', '.join(ATCH_NAMES)}; {na} segments (bbox -92.3,29.0,-90.8,30.2).
* dist_mississippi_channel_km, dist_atchafalaya_waxlake_km = planar UTM 15N distance (km) from the cell centre to the
  nearest flowline. These are channel-centreline (NHD artificial path) distances; a coarse proxy for fluvial sediment
  supply, not a sediment flux, and it ignores diversions, distributaries not named above, and sediment routing.

## H hindcast storms 2010-2025 (NOAA NHC HURDAT2)
* File: {hinfo['hurdat']} (best track, from https://www.nhc.noaa.gov/data/hurdat/, cached by scripts/v8_3_physical_features.py
  stage `hurdat`; parsed with its `read_hurdat`, hourly linear interpolation, `seg_dist` closest approach in UTM 15N).
* **These are HINDCAST forcing: concurrent with the 2010-2025 outcome window. They must never be used as forecast
  predictors; experiment family E7 only, reported separately from E0-E6.**
* Columns (all prefixed `hind_`): `<storm>_min_dist_km` and `<storm>_vmax_kt_at_closest` (interpolated best-track wind at the
  closest approach) for Isaac 2012, Zeta 2020, Ida 2021, Francine 2024 and any other 2016-2025 hurricane with closest
  approach <= 100 km to some cell: {hinfo['extra']}. `hind_n_hurricanes_100km_2010_2025` counts storms with peak best-track
  intensity >= 64 kt whose closest approach to the cell was <= 100 km AND whose interpolated wind at that closest approach was
  >= 64 kt (hurricane strength at passage; the extra-storm columns above are chosen by peak intensity, a superset). `hind_storm_power_index` = sum over
  tropical-storm-or-stronger systems (peak >= 34 kt) with first record in 2010-2025 and closest approach <= 200 km of
  vmax^2 / max(dist_km, 10). Storms whose first record is in 2010-2025 only (no spill-over from 2009).
* Hurricanes within 100 km of any cell, 2010-2025: {hinfo['hurricanes_within_100km']}.

## Coverage (non-null share) by basin

{md_table(cov, index=True)}
"""
    (OUT / "SOURCE.md").write_text(txt)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "all")
