"""V8.3 X-B2 data build: site table for the CRMS cover-change benchmark (pre-registered X-B2, decision D15).

Feature/site construction only: no outcome (cover change) is read, no model is fitted, no score is computed.
Texas data are not used. Existing code is reused unchanged:
  scripts/v8_3_extra_basins.py          the public CPRA/CWPPRA ArcGIS basin layer (``cwppra_basins``; cached geojson
                                        data/raw/v8_3_extra_basins/cwppra_basins.geojson, re-read here)
  scripts/v8_3_process_features.py      F1 CoNED 1 m elevation (100 m window median), F2 CO-OPS MHW / mean tide range (IDW)
  data/external/scat_dwh/crms_scat_match.csv   nearest SCAT segment max oiling (descriptive stratum only)

Outputs (data/external/v8_3_crms_b2/): site_table.csv, basin_assignment_counts.json, site_env_status.json, site_env_features.csv,
plot_cover.csv, plot_cover_status.json.
Usage: python scripts/v8_3_crms_b2.py [basins|env|plots|all]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "scripts", ROOT, ROOT / "src", ROOT / "validation"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

SITEYEAR = ROOT / "data/external/crms/crms_marsh_site_year.csv"
BASIN_GEOJSON = ROOT / "data/raw/v8_3_crms_b2/cwppra_basins.geojson"   # raw ArcGIS download copy (git-ignored data/raw/); identical to data/raw/v8_3_extra_basins/
RAW = ROOT / "data/raw/v8_3_crms_b2"
OUT = ROOT / "data/external/v8_3_crms_b2"
SCAT = ROOT / "data/external/scat_dwh/crms_scat_match.csv"
UTM = "EPSG:32615"
NEAREST_MAX_M = 2000.0
SCAT_MAX_M = 500.0
BASIN_URL_NOTE = "CPRA/CWPPRA basin polygons, layer 'cwppra_basins' (same cached download as scripts/v8_3_extra_basins.py)"


# ------------------------------------------------------------------ pure helpers (unit-tested)
def site_coordinates(panel: pd.DataFrame) -> pd.DataFrame:
    """One row per site: median lat/lon over years (4 sites carry several coordinate values), marsh_type_base (mode)."""
    g = panel.groupby("site")
    out = g[["lat", "lon"]].median()
    out["marsh_type_base"] = g.marsh_type_base.agg(lambda s: s.mode().iat[0])
    out["n_coord_values"] = g[["lat", "lon"]].nunique().max(axis=1)
    return out.reset_index()


def assign_basin(lon, lat, polys: dict, nearest_max_m: float = NEAREST_MAX_M):
    """Basin per point: containing polygon, else nearest polygon within nearest_max_m (metres, UTM 15N), else None.

    polys: {name: shapely geometry in EPSG:4326}. Returns (basin list, method list, distance-to-polygon (m) list)."""
    import geopandas as gpd
    import shapely
    lon, lat = np.asarray(lon, float), np.asarray(lat, float)
    names = list(polys)
    pts = gpd.GeoSeries(gpd.points_from_xy(lon, lat), crs=4326).to_crs(UTM)
    pg = [gpd.GeoSeries([polys[n]], crs=4326).to_crs(UTM).iloc[0] for n in names]
    basin, method, dist = [], [], []
    for p in pts:
        d = np.array([shapely.distance(p, g) for g in pg])
        k = int(np.argmin(d))
        if d[k] == 0.0:
            basin.append(names[k]); method.append("inside"); dist.append(0.0)
        elif d[k] <= nearest_max_m:
            basin.append(names[k]); method.append("nearest<=2km"); dist.append(float(d[k]))
        else:
            basin.append(None); method.append("dropped"); dist.append(float(d[k]))
    return basin, method, dist


def scat_stratum(match: pd.DataFrame, max_m: float = SCAT_MAX_M) -> pd.DataFrame:
    """Descriptive DWH oiling stratum: nearest SCAT segment max oiling if the surveyed shoreline is within max_m, else none."""
    s = match[["site", "d_surveyed_m", "nearest_max_oiling"]].copy()
    ok = s.d_surveyed_m.le(max_m)
    s["dwh_oiling_stratum"] = np.where(ok, s.nearest_max_oiling.astype(str), "no_SCAT_within_500m")
    return s[["site", "d_surveyed_m", "dwh_oiling_stratum"]].rename(columns={"d_surveyed_m": "scat_dist_m"})


# ------------------------------------------------------------------ stages
def stage_basins():
    import geopandas as gpd
    OUT.mkdir(parents=True, exist_ok=True)
    panel = pd.read_csv(SITEYEAR, usecols=["site", "year", "lat", "lon", "marsh_type_base"])
    sites = site_coordinates(panel)
    g = gpd.read_file(BASIN_GEOJSON)
    polys = {u: geom for u, geom in g.dissolve(by="UNIT").geometry.items()}
    b, m, d = assign_basin(sites.lon, sites.lat, polys)
    sites["basin"], sites["basin_method"], sites["dist_to_basin_m"] = b, m, np.round(d, 1)
    match = pd.read_csv(SCAT)
    sites = sites.merge(scat_stratum(match), on="site", how="left")
    sites["dwh_oiling_stratum"] = sites.dwh_oiling_stratum.fillna("no_SCAT_match_record")
    sites.to_csv(OUT / "site_table.csv", index=False)
    counts = {"n_sites": int(len(sites)), "method": sites.basin_method.value_counts().to_dict(),
              "per_basin": sites.basin.fillna("DROPPED").value_counts().to_dict(),
              "dropped_sites": sites[sites.basin.isna()].site.tolist(), "source": BASIN_URL_NOTE}
    (OUT / "basin_assignment_counts.json").write_text(json.dumps(counts, indent=1))
    print(json.dumps(counts, indent=1))


def stage_env():
    """CoNED elevation (F1) and CO-OPS tidal range (F2) for every site, reusing v8_3_process_features unchanged."""
    import v8_3_process_features as pf
    from v8_3_site_features import project_utm
    t = pd.read_csv(OUT / "site_table.csv")
    t["cell"] = t.site
    t["x"], t["y"] = project_utm(t.lat, t.lon)
    pf.OUT = RAW; pf.CACHE = RAW
    RAW.mkdir(parents=True, exist_ok=True)
    groups = [(k, g[["cell", "x", "y"]]) for k, g in t.groupby([(t.x // 2000).astype(int), (t.y // 2000).astype(int)])]
    res = [pf._f1_group(a) for a in groups]
    f1 = pd.concat(res, ignore_index=True)
    status = {"n_sites": int(len(t)), "n_f1_error": int(f1.f1_error.sum()),
              "n_elev_missing": int(f1.elev_median_m.isna().sum())}
    if status["n_f1_error"] == 0 and status["n_elev_missing"] == 0:
        f1 = f1.set_index("cell").loc[t.cell].reset_index()
        f2, _ = pf.stage_f2(t[["cell", "lat", "lon"]], f1.elev_median_m.values)
        status["n_tide_missing"] = int(f2.mn_tidal_range_m.isna().sum())
        status["max_nearest_tide_station_km"] = float(f2.nearest_tide_station_km.max())
        out = pd.concat([t[["site"]], f1[["elev_median_m", "elev_valid_frac"]],
                         f2[["mhw_navd88_m", "mn_tidal_range_m", "nearest_tide_station_km"]]], axis=1)
        out.to_csv(OUT / "site_env_features.csv", index=False)
        status["decision"] = "built"
    else:
        status["decision"] = "omitted: CoNED not computable identically for every site"
    (OUT / "site_env_status.json").write_text(json.dumps(status, indent=1))
    print(json.dumps(status, indent=1))


VEG_URL = "https://cims.coastal.louisiana.gov/RequestedDownloads/ZippedFiles/CRMS_Marsh_Vegetation.zip"
VEG_RAW = RAW / "veg_dl" / "CRMS_Marsh_Vegetation.csv"   # public CPRA CIMS bulk file (listed on https://cims.coastal.louisiana.gov/FullTableExports.aspx)


def plot_cover_from_raw(raw_csv: Path) -> pd.DataFrame:
    """Plot-level total % cover per (plot, survey date) from the CIMS species-row file (cover is repeated on every species row)."""
    d = pd.read_csv(raw_csv, encoding="latin-1", dtype=str, low_memory=False,
                    usecols=["Station ID", "Collection Date (mm/dd/yyyy)", "% Cover Total"])
    d.columns = ["plot_id", "date", "cover"]
    d = d.drop_duplicates()
    d["site"] = d.plot_id.str.split("-").str[0]
    d["date"] = pd.to_datetime(d.date, format="%m/%d/%Y")
    d["year"] = d.date.dt.year
    d["cover"] = pd.to_numeric(d.cover, errors="coerce")
    return d.dropna(subset=["cover"])[["site", "plot_id", "year", "date", "cover"]].sort_values(["site", "plot_id", "date"])


def stage_plots():
    """Reduce the public plot-level file to the 341 panel sites (one row per plot-survey) for the reliability ceiling."""
    import urllib.request
    import zipfile
    if not VEG_RAW.exists():
        VEG_RAW.parent.mkdir(parents=True, exist_ok=True)
        z = VEG_RAW.parent / "CRMS_Marsh_Vegetation.zip"
        urllib.request.urlretrieve(VEG_URL, z)
        with zipfile.ZipFile(z) as f:
            f.extract("CRMS_Marsh_Vegetation.csv", VEG_RAW.parent)
    d = plot_cover_from_raw(VEG_RAW)
    panel = pd.read_csv(SITEYEAR, usecols=["site", "survey_date", "cover_total", "n_plots"], parse_dates=["survey_date"])
    d = d[d.site.isin(set(panel.site))]
    chk = d.groupby(["site", "date"]).agg(c=("cover", "mean"), n=("plot_id", "nunique")).reset_index().merge(
        panel, left_on=["site", "date"], right_on=["site", "survey_date"])
    diff = (chk.c - chk.cover_total).abs()
    status = {"plot_rows": int(len(d)), "panel_site_years": int(len(panel)), "site_years_matched_on_survey_date": int(len(chk)),
              "share_equal_within_0.06": float((diff <= 0.06).mean()), "median_abs_diff": float(diff.median()),
              "max_abs_diff": float(diff.max()), "share_n_plots_equal": float((chk.n == chk.n_plots).mean()),
              "note": "plot means reproduce the panel cover_total for most site-years; differences come from plot sets (e.g. extra plots, NaN cover)",
              "source": VEG_URL}
    d.to_csv(OUT / "plot_cover.csv", index=False)
    (OUT / "plot_cover_status.json").write_text(json.dumps(status, indent=1))
    print(json.dumps(status, indent=1))


def main(which="all"):
    if which in ("basins", "all"):
        stage_basins()
    if which in ("env", "all"):
        stage_env()
    if which in ("plots", "all"):
        stage_plots()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "all")
