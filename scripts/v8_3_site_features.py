"""V8.3 X-C2 / X-B1 site-level process features (feature construction only; no outcome is read).

Sites
  * Chemistry: the 61 C-BENCH stations, positions from `validation/ml_pah_hybrid_benchmark.build_f5_set("core")[0]`
    (columns station, lat, lon; only these three are used here).
  * Vegetation: positions ONLY from documented repository sources (see `veg_site_locations`). A study with no documented
    coordinates is marked BLOCKED; nothing is geocoded from names or memory.

Features at each position (same sources and functions as the cell-level X-LT3 / E-family work)
  F1  USGS CoNED 1 m elevation: median / p10 / p90 over the 100 m x 100 m window centred on the position
      (`v8_3_process_features._f1_group`, windowed /vsicurl/ COG read).
  F2  NOAA CO-OPS MHW (NAVD88), mean range of tide, IDW of 3 nearest NAVD88-referenced stations, inundation depth
      (`v8_3_process_features.stage_f2`; its tide_stations_used.csv output is redirected to this script's output folder).
  F3  NHD distances to Mississippi and Atchafalaya / Wax Lake channels (`stage_f3`).
  P   Fetch (16 bearings, cap 10 km) and wave exposure from the 2010 NAIP land/water mosaic, 2005-2009 wind climatology
      (`v8_3_physical_features.fetch16`, `wave_climate`, `wind_tables`). Cached basin mosaics (barataria / breton /
      terrebonne) are used where they cover a position with valid pixels; otherwise a new 2010 mosaic is built with
      `exposure_metrics.build_land16` and cached in data/raw/v8_3_site_features_cache/.
      `dist_open_water_m` = Euclidean distance (16 m grid) from the position to the nearest 2010 NAIP water pixel
      (any water pixel, including ponds; 0 if the position pixel itself is water).
  C   Nearest CRMS site with a valid value (pre-2010 summaries, `site_summaries_pre2010.csv`): organic matter (%)
      and bulk density (g/cm3), with distance. Nearest-neighbour, not interpolated.

Run: python scripts/v8_3_site_features.py [chem|veg|all]
"""
from __future__ import annotations

import io
import sys
import tarfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "scripts", ROOT / "validation", ROOT / "src"):
    sys.path.insert(0, str(p))
OUT = ROOT / "data/external/v8_3_site_features"
CACHE = ROOT / "data/raw/v8_3_site_features_cache"
PHYS_CACHE = ROOT / "data/raw/v8_3_physical_cache"
CRMS_SUMMARY = ROOT / "data/external/v8_3_crms_features/site_summaries_pre2010.csv"
Z21 = ROOT / "data/external/zengel2021/zengel2021_planting_analysis.xlsx"
Z22E = ROOT / "data/external/zengel2022/zengel2022_griidc_erosion.xlsx"
Z22V = ROOT / "data/external/zengel2022_meta/dataset_compiled_for_GRIIDC.xlsx"
DIVER_TAR = ROOT / "data/external/dwh_treatment/CWV_Feb2011_FieldObservations.tar"
UNITS = ROOT / "results/veg_recovery/units.csv"
UTM = "EPSG:32615"
BASIN_MOSAICS = ("barataria", "breton", "terrebonne")
R_EARTH = 6371.0088


# ------------------------------------------------------------------ pure helpers (unit-tested)
def project_utm(lat, lon):
    from pyproj import Transformer
    x, y = Transformer.from_crs(4326, UTM, always_xy=True).transform(np.asarray(lon, float), np.asarray(lat, float))
    return np.asarray(x), np.asarray(y)


def nearest_valid(sites_lat, sites_lon, ref: pd.DataFrame, col: str):
    """Nearest reference site (great-circle) with a finite `col`. Returns (value, distance_km). No interpolation."""
    from scipy.spatial import cKDTree
    r = ref[np.isfinite(ref[col].to_numpy(float))]
    if r.empty:
        return np.full(len(sites_lat), np.nan), np.full(len(sites_lat), np.nan)

    def xyz(la, lo):
        la, lo = np.radians(np.asarray(la, float)), np.radians(np.asarray(lo, float))
        return np.c_[np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)] * R_EARTH
    d, i = cKDTree(xyz(r.lat.values, r.lon.values)).query(xyz(sites_lat, sites_lon))
    km = 2 * R_EARTH * np.arcsin(np.clip(d / (2 * R_EARTH), 0, 1))
    return r[col].to_numpy(float)[i], km


def dist_to_water_m(land, valid_cells_x, valid_cells_y, res):
    """Distance (m) from each (col,row) pixel index to the nearest water pixel (valid and land < 0.5)."""
    from scipy import ndimage
    water = np.isfinite(land) & (land < 0.5)
    if not water.any():
        return np.full(len(valid_cells_x), np.nan)
    d = ndimage.distance_transform_edt(~water) * res
    return d[valid_cells_y, valid_cells_x]


def station_positions():
    import ml_pah_hybrid_benchmark as BM
    df = BM.build_f5_set("core")[0]
    s = df.drop_duplicates("station")[["station", "lat", "lon"]].reset_index(drop=True)
    s["station"] = s.station.astype(str)
    assert len(s) == 61 and s.station.is_unique
    return s


# ------------------------------------------------------------------ vegetation site locations (documented only)
def veg_site_locations():
    """Return (sites, study_status). Positions come only from files in the repository:
      Zengel (B): the Bay Jimmy plots. SiteIDs in the compiled vegetation workbook (3..28) are matched by label to the
        plot IDs of the Zengel 2021 workbook sheet 'site coordinates' (documented in data/external/zengel2021/SOURCE.md
        as the same Bay Jimmy plot network) and, for plots absent there, to the mean of the Zengel 2022 erosion GPS
        points (docs/V6_2_TREATMENT_SOURCE_INVENTORY.md DG-02: label match only).
      Zengel (A): the oiled plot labels (B-06 ... I-04) equal the 'siteid' of the DIVER CWV February 2011 site-visit
        file (data/external/dwh_treatment/SOURCE.md) that carries shoreline lat/long. LABEL MATCH ONLY, not documented
        in the repository as the same plots: status 'label_match_unverified'.
      All other studies: no coordinates in any repository source -> BLOCKED.
    """
    veg = pd.read_excel(Z22V, sheet_name="Dataset")
    units = pd.read_csv(UNITS)
    studies = sorted(units.study.unique())
    rows = []
    # --- Zengel (B)
    b_ids = veg[veg.Source == "Zengel (B)"]["Site ID"].astype(str)
    b_oiled = sorted({s for s in b_ids if s.isdigit()}, key=int)
    z21 = pd.read_excel(Z21, sheet_name="site coordinates")
    z21["SiteID"] = z21.SiteID.astype(str)
    ero = pd.read_excel(Z22E, sheet_name="GIS field erosion points")
    ero["PLOT_ID"] = ero.PLOT_ID.astype(str)
    ero_mean = ero.groupby("PLOT_ID")[["LAT_DD", "LON_DD"]].mean()
    for sid in b_oiled:
        if sid in set(z21.SiteID):
            r = z21[z21.SiteID == sid].iloc[0]
            rows.append(("Zengel (B)", sid, float(r.Lat_DD), float(r.Lon_DD),
                         "data/external/zengel2021 'site coordinates'", "documented_label_match"))
        elif sid in ero_mean.index:
            r = ero_mean.loc[sid]
            rows.append(("Zengel (B)", sid, float(r.LAT_DD), float(r.LON_DD),
                         "data/external/zengel2022 'GIS field erosion points' (mean of points)", "documented_label_match"))
    # --- Zengel (A)
    a_ids = set(veg[veg.Source == "Zengel (A)"]["Site ID"].astype(str))
    with tarfile.open(DIVER_TAR) as t:
        m = [x for x in t.getmembers() if x.name.endswith("sitevisit.csv")][0]
        sv = pd.read_csv(io.BytesIO(t.extractfile(m).read()))
    sv = sv[sv.siteid.astype(str).isin(a_ids)].dropna(subset=["lat_converted_to_numeric", "long_converted_to_numeric"])
    g = sv.groupby("siteid")[["lat_converted_to_numeric", "long_converted_to_numeric"]].median()
    for sid, r in g.iterrows():
        rows.append(("Zengel (A)", str(sid), float(r.lat_converted_to_numeric), float(r.long_converted_to_numeric),
                     "data/external/dwh_treatment CWV Feb 2011 site-visit CSV (median shoreline waypoint)",
                     "label_match_unverified"))
    sites = pd.DataFrame(rows, columns=["study", "site", "lat", "lon", "coord_source", "coord_status"])
    status = []
    for s in studies:
        g = sites[sites.study == s]
        n_units = int((units[units.subset == "all"].study == s).sum())
        if g.empty:
            status.append((s, n_units, 0, "BLOCKED", "no coordinates in any repository source (not geocoded)"))
        else:
            status.append((s, n_units, len(g), "located", "; ".join(sorted(set(g.coord_status)))))
    return sites, pd.DataFrame(status, columns=["study", "n_units", "n_sites_located", "status", "note"])


# ------------------------------------------------------------------ features
def _f1(sites):
    import v8_3_process_features as pf
    blocks = sites.groupby([(sites.x // 2000).astype(int), (sites.y // 2000).astype(int)])
    groups = [(k, g[["cell", "x", "y"]]) for k, g in blocks]
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(pf._f1_group, groups))
    f1 = pd.concat(res, ignore_index=True)
    assert not f1.f1_error.any(), "CoNED read failed for some sites"
    return f1.drop(columns="f1_error")


def _tide_river(sites, elev_median):
    import v8_3_process_features as pf
    OUT.mkdir(parents=True, exist_ok=True)
    pf.OUT = OUT                                     # redirect tide_stations_used.csv away from data/external/v8_3_process
    pf.CACHE.mkdir(parents=True, exist_ok=True)
    f2, use = pf.stage_f2(sites[["cell", "lat", "lon"]], elev_median)
    f3, _ = pf.stage_f3(sites[["cell", "x", "y"]])
    return f2, f3, use


def _mosaic_arrays(sites):
    """Yield (mask, land, T) groups: cached basin mosaics first, then newly built mosaics for the remainder."""
    import rasterio
    import v8_3_physical_features as phys
    left = np.ones(len(sites), bool)
    groups = []
    for b in BASIN_MOSAICS:
        with rasterio.open(PHYS_CACHE / f"land16_{b}.tif") as src:
            land, T, bd = src.read(1), src.transform, src.bounds
        H, W = land.shape
        inb = (sites.x.values > bd.left) & (sites.x.values < bd.right) & (sites.y.values > bd.bottom) & (sites.y.values < bd.top)
        cx = ((sites.x.values - T.c) / phys.RES).astype(int).clip(0, W - 1)
        cy = ((T.f - sites.y.values) / phys.RES).astype(int).clip(0, H - 1)
        ok = inb & left & np.isfinite(land[cy, cx])
        # require a 500 m neighbourhood that is mostly valid so fetch is not computed against a mosaic edge
        r = int(500 / phys.RES)
        for i in np.flatnonzero(ok):
            win = land[max(cy[i] - r, 0):cy[i] + r + 1, max(cx[i] - r, 0):cx[i] + r + 1]
            if np.isfinite(win).mean() < 0.9 or cx[i] < r or cy[i] < r or cx[i] > W - r or cy[i] > H - r:
                ok[i] = False
        if ok.any():
            groups.append((b, ok.copy(), land, T))
            left &= ~ok
    if left.any():
        from scipy.cluster.hierarchy import fcluster, linkage
        import exposure_metrics as em
        idx = np.flatnonzero(left)
        lab = fcluster(linkage(np.c_[sites.x.values[idx], sites.y.values[idx]], "single"), 25000, "distance") \
            if len(idx) > 1 else np.array([1])
        CACHE.mkdir(parents=True, exist_ok=True)
        for k in np.unique(lab):
            sel = idx[lab == k]
            p = CACHE / f"land16_extra_{int(sites.x.values[sel].min())}_{int(sites.y.values[sel].min())}.tif"
            if p.exists():
                with rasterio.open(p) as src:
                    land, T = src.read(1), src.transform
            else:
                cells = pd.DataFrame({"ix": (sites.x.values[sel] // 100).astype(int), "iy": (sites.y.values[sel] // 100).astype(int)})
                land, T, n = em.build_land16(cells)
                print("built extra 2010 NAIP mosaic, tiles", n, "shape", land.shape, flush=True)
                with rasterio.open(p, "w", driver="GTiff", height=land.shape[0], width=land.shape[1], count=1,
                                   dtype="float32", crs=UTM, transform=T, nodata=np.nan, compress="deflate") as dst:
                    dst.write(land, 1)
            m = np.zeros(len(sites), bool)
            m[sel] = True
            groups.append((p.stem, m, land, T))
    return groups


def _physical(sites):
    import v8_3_physical_features as phys
    wt = phys.wind_tables()
    ids = list(phys.STATIONS)
    from pyproj import Transformer
    tr = Transformer.from_crs(4326, UTM, always_xy=True)
    sx = {s: tr.transform(phys.STATIONS[s][2], phys.STATIONS[s][1]) for s in ids}
    dist = np.vstack([np.hypot(sites.x.values - sx[s][0], sites.y.values - sx[s][1]) for s in ids]).T / 1000
    wst = np.array(ids)[dist.argmin(1)]
    cols = {k: np.full(len(sites), np.nan) for k in (
        "fetch_mean16_m", "fetch_max_m", "wave_power_mean_w_m", "wave_power_p90_w_m", "wave_height_mean_m",
        "exposure_dir_weighted_fetch_m", "dist_open_water_m", "land_frac_250m")}
    src_name = np.array([""] * len(sites), dtype=object)
    for name, mask, land, T in _mosaic_arrays(sites):
        x, y = sites.x.values[mask], sites.y.values[mask]
        H, W = land.shape
        F = phys.fetch16(land, T, x, y)
        cx = ((x - T.c) / phys.RES).astype(int).clip(0, W - 1)
        cy = ((T.f - y) / phys.RES).astype(int).clip(0, H - 1)
        cols["fetch_mean16_m"][mask] = F.mean(1)
        cols["fetch_max_m"][mask] = F.max(1)
        cols["dist_open_water_m"][mask] = dist_to_water_m(land, cx, cy, phys.RES)
        dy, dx = phys.disk_offsets(15)
        lf = []
        for r0, c0 in zip(cy, cx):
            v = land[np.clip(r0 + dy, 0, H - 1), np.clip(c0 + dx, 0, W - 1)]
            lf.append(np.nanmean(v) if np.isfinite(v).any() else np.nan)
        cols["land_frac_250m"][mask] = lf
        for st in ids:
            m2 = wst[mask] == st
            if not m2.any():
                continue
            wc = phys.wave_climate(F[m2], wt[st]["freq"], wt[st]["ctr"])
            wc.pop("_Pdir")
            sel = np.flatnonzero(mask)[m2]
            for k in ("wave_power_mean_w_m", "wave_power_p90_w_m", "wave_height_mean_m"):
                cols[k][sel] = wc[k]
            u2 = (wt[st]["freq"] * wt[st]["ctr"][None, :] ** 2).sum(1)
            cols["exposure_dir_weighted_fetch_m"][sel] = (F[m2] * u2[None, :]).sum(1) / u2.sum()
        src_name[mask] = name
    out = pd.DataFrame(cols)
    out["wind_station"] = wst
    out["wind_station_dist_km"] = dist.min(1)
    out["mosaic_source"] = src_name
    return out


def _crms(sites):
    ref = pd.read_csv(CRMS_SUMMARY)
    out = {}
    for col, name in (("soil_organic_matter_pct", "crms_om_pct"), ("soil_bulk_density_gcm3", "crms_bd_gcm3")):
        v, d = nearest_valid(sites.lat.values, sites.lon.values, ref, col)
        out[name], out[name + "_nearest_km"] = v, d
    return pd.DataFrame(out)


def compute_features(sites: pd.DataFrame) -> pd.DataFrame:
    """sites: columns id (unique str), lat, lon. Returns one row per site with all feature columns."""
    s = sites.copy().reset_index(drop=True)
    s["cell"] = s["id"].astype(str)
    s["x"], s["y"] = project_utm(s.lat, s.lon)
    f1 = _f1(s).set_index("cell").loc[s.cell].reset_index()
    f2, f3, use = _tide_river(s, f1.elev_median_m.values)
    phys = _physical(s)
    crms = _crms(s)
    out = pd.concat([s[["id", "lat", "lon"]], f1.drop(columns="cell"), f2.drop(columns="cell"), f3.drop(columns="cell"),
                     phys, crms], axis=1)
    return out


def write_source(chem, veg_loc, veg_feat, status):
    cov = lambda d: ", ".join(f"{c} {d[c].notna().mean():.2f}" for c in d.columns if c not in ("id", "lat", "lon", "wind_station", "mosaic_source"))
    txt = f"""# V8.3 site-level features for X-C2 (PAH stations) and X-B1 (vegetation sites)

Generated by `scripts/v8_3_site_features.py`. Feature construction only: no PAH or vegetation outcome is read.
Method, columns and source functions are in the module docstring; they reuse `scripts/v8_3_process_features.py`
(CoNED F1, CO-OPS datums F2, NHD F3) and `scripts/v8_3_physical_features.py` (fetch, wave climate from 2005-2009 wind,
2010 NAIP mosaic). All the caveats in `data/external/v8_3_process/SOURCE.md` and `data/external/v8_3_physical/SOURCE.md`
apply (CoNED is a mixed-epoch DEM and is biased high over vegetation; tide levels are interpolated from coastal gauges;
open-water distance is to the nearest 2010 NAIP water pixel of any size).

## Files
* `chem_station_features.csv` - 61 C-BENCH stations (positions from `build_f5_set("core")`). Non-null share per column:
  {cov(chem)}.
* `veg_site_locations.csv` - every located vegetation site with its coordinate source and status.
* `veg_study_status.csv` - the 9 B-BENCH studies with LOCATED or BLOCKED status.
* `veg_site_features.csv` - features at the located vegetation sites.
* `tide_stations_used.csv` - CO-OPS stations used for MHW and tidal range.
* CRMS: nearest pre-2010 CRMS site with a valid value, from `data/external/v8_3_crms_features/site_summaries_pre2010.csv`
  (CRMS0xxx 0-24 cm summaries; distance in `*_nearest_km`); not interpolated.

## Vegetation coordinates: sources and limits
The Zengel 2022 compiled workbook (`dataset_compiled_for_GRIIDC.xlsx`) has no coordinates (its SOURCE.md says so).
* Zengel (B): SiteIDs 3-28 matched by label to Bay Jimmy plot IDs: `zengel2021` workbook sheet "site coordinates"
  (20 plots) and, for plots not there, the mean of the `zengel2022` erosion GPS points. `docs/V6_2_TREATMENT_SOURCE_INVENTORY.md`
  DG-02 records this as a label match only. Ranged IDs ("1-2", "7-8", ...) are not located.
* Zengel (A): oiled plot labels (B-06 ... I-04) equal the `siteid` values in the DIVER CWV February 2011 site-visit file
  (median shoreline waypoint). The repository does not state that these are the same plots: label_match_unverified.
  Reference plots (numeric IDs) have no coordinates.
* The other seven studies (Cebrian, Hester, Hughes, McClenahan, Rabalais, Silliman, Willis) have NO documented
  coordinates in the repository and are BLOCKED. Nothing was geocoded from names or memory.

Located studies: {int((status.status == 'located').sum())} of {len(status)}.
"""
    (OUT / "SOURCE.md").write_text(txt, encoding="utf-8")


def main(which="all"):
    OUT.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    if which in ("chem", "all"):
        st = station_positions()
        chem = compute_features(st.rename(columns={"station": "id"}))
        chem = chem.rename(columns={"id": "station"})
        chem.to_csv(OUT / "chem_station_features.csv", index=False, float_format="%.6g")
        print(chem.describe().T.round(3).to_string())
    if which in ("veg", "all"):
        loc, status = veg_site_locations()
        loc["id"] = loc.study + "|" + loc.site
        loc.to_csv(OUT / "veg_site_locations.csv", index=False)
        status.to_csv(OUT / "veg_study_status.csv", index=False)
        feat = compute_features(loc[["id", "lat", "lon"]])
        feat = loc[["study", "site", "id", "coord_status"]].merge(feat.drop(columns=["lat", "lon"]), on="id")
        feat.to_csv(OUT / "veg_site_features.csv", index=False, float_format="%.6g")
        print(status.to_string(index=False))
    if (OUT / "chem_station_features.csv").exists() and (OUT / "veg_site_features.csv").exists():
        write_source(pd.read_csv(OUT / "chem_station_features.csv"), pd.read_csv(OUT / "veg_site_locations.csv"),
                     pd.read_csv(OUT / "veg_site_features.csv"), pd.read_csv(OUT / "veg_study_status.csv"))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "all")
