"""V8.3 leakage-safe CRMS / SSURGO / SoilGrids predictors for the in-scope marsh-edge cells.

Forecast issue time = 2010-01-01. Uses ONLY: CRMS soil samples dated <= 2009-12-31, CRMS site-years <= 2009,
static soil-survey layers (labelled quasi-static), and `post_` columns that are explicitly NOT forecast-time available.
Never reads observed_rate / lobo_pred / p2_heldout_M1 / pre_rate for feature construction (pre_rate and water_*/fetch
are read only by --check for descriptive correlations among predictors).

Outputs (data/external/v8_3_crms_features/): cell_crms_features.csv, site_summaries_pre2010.csv, ssurgo_cell_mukeys.csv,
ssurgo_horizons_cells.csv, soilgrids_cells_raw.csv (caches; reruns are offline when they exist), SOURCE.md is hand-written.
Run: python scripts/v8_3_crms_cell_features.py [--fetch] [--check]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/external/v8_3_crms_features"
SOIL = ROOT / "data/external/crms_soil/CRMS_Soil_Properties.csv"
SITEYEAR = ROOT / "data/external/crms/crms_marsh_site_year.csv"
CELLS = ROOT / "data/demo/p5_sites.csv"
CUTOFF = pd.Timestamp("2009-12-31")
D0, D1 = 0.0, 24.0
RADIUS_KM, K = 10.0, 3
R_EARTH = 6371.0088
SDA = "https://sdmdataaccess.sc.egov.usda.gov/Tabular/post.rest"

SOIL_COLS = {  # source column -> output stem
    "Bulk Density (g/cm3)": "bulk_density_gcm3",
    "Organic Matter (%)": "organic_matter_pct",
    "Organic Density (g/cm3)": "organic_density_gcm3",
    "Soil Moisture Content (%)": "moisture_pct",
    "Soil Salinity (ppt)": "salinity_ppt",
}
POST_COLS = {
    "Clay (%)": "clay_pct", "Sand (%)": "sand_pct", "Silt (%)": "silt_pct",
    "Belowground Live Biomass (g/m2)": "bg_live_biomass_gm2", "Total Carbon (g/kg)": "total_carbon_gkg",
}
SY_COLS = {"flood_gs_pct": "flood_gs_pct", "wlm_gs_mean": "wlm_gs_mean", "sal_gs_mean": "sal_gs_mean_ppt",
           "ndvi_gs_mean": "ndvi_gs_mean", "cover_total": "cover_total_pct"}


def _xyz(lat, lon):
    la, lo = np.radians(lat), np.radians(lon)
    return np.c_[np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)] * R_EARTH


def _chord(km):  # great-circle km -> 3D chord km
    return 2 * R_EARTH * np.sin(km / (2 * R_EARTH))


def _gc(chord):
    return 2 * R_EARTH * np.arcsin(np.clip(chord / (2 * R_EARTH), 0, 1))


def depth_weighted(df: pd.DataFrame, col: str) -> pd.Series:
    """Per (Station, date) core: mean of `col` weighted by overlap of each interval with 0-24 cm. Needs >=1 valid depth."""
    d = df.dropna(subset=[col]).copy()
    d["w"] = (np.minimum(d.d1, D1) - np.maximum(d.d0, D0)).clip(lower=0)
    d = d[d.w > 0]
    g = d.assign(wx=d.w * d[col]).groupby(["Station ID", "date"])
    return g.wx.sum() / g.w.sum()


def parse_depth(s: str):
    m = re.match(r"\s*(\d+(?:\.\d+)?)\s*to\s*(\d+(?:\.\d+)?)", str(s))
    return (float(m.group(1)), float(m.group(2))) if m else (np.nan, np.nan)


def site_summaries() -> pd.DataFrame:
    s = pd.read_csv(SOIL, encoding="latin-1")
    s["date"] = pd.to_datetime(s["Sample Date (mm/dd/yyyy)"])
    dd = s["Sample Depth (cm)"].map(parse_depth)
    s["d0"], s["d1"] = [x[0] for x in dd], [x[1] for x in dd]
    s["site"] = s["Station ID"].str[:8]
    pos = s.groupby("site")[["Latitude", "Longitude"]].mean().rename(columns={"Latitude": "lat", "Longitude": "lon"})
    out = pos.copy()

    def block(sub, cols, prefix):
        cores = []
        for src, stem in cols.items():
            c = depth_weighted(sub, src).rename(stem)
            cores.append(c)
        cores = pd.concat(cores, axis=1).reset_index()
        cores["site"] = cores["Station ID"].str[:8]
        cores["year"] = cores.date.dt.year
        # station mean over dates, then site mean over stations
        st = cores.groupby(["site", "Station ID"])[list(cols.values())].mean().groupby("site").mean()
        st.columns = [prefix + c for c in st.columns]
        meta = cores.groupby("site").agg(**{prefix + "n_cores": ("date", "size"), prefix + "n_stations": ("Station ID", "nunique"),
                                            prefix + "date_min": ("date", "min"), prefix + "date_max": ("date", "max")})
        return st.join(meta)

    pre = s[s.date <= CUTOFF]
    out = out.join(block(pre, SOIL_COLS, "soil_"))
    post = s[s.date > CUTOFF]
    pb = block(post, POST_COLS, "post_")
    out = out.join(pb)
    # site-year (<= 2009)
    y = pd.read_csv(SITEYEAR)
    y = y[y.year <= 2009]
    g = y.groupby("site")
    sy = g[list(SY_COLS)].mean().rename(columns=SY_COLS).add_prefix("sy_")
    sy["sy_year_min"], sy["sy_year_max"] = g.year.min(), g.year.max()
    sy["sy_n_years"] = g.year.nunique()
    sy["sy_marsh_type_modal"] = g.marsh_type_base.agg(lambda v: v.dropna().mode().iat[0] if v.notna().any() else np.nan)
    sy_pos = g[["lat", "lon"]].mean().rename(columns=lambda c: "sy_" + c)
    out = out.join(sy, how="outer").join(sy_pos)
    out["lat"] = out.lat.fillna(out.sy_lat)
    out["lon"] = out.lon.fillna(out.sy_lon)
    return out.drop(columns=["sy_lat", "sy_lon"]).dropna(subset=["lat", "lon"])


def idw(cells_xyz, sites: pd.DataFrame, cols: list[str], site_basin: np.ndarray, cell_basin: np.ndarray, prefix: str, gate: str):
    """k=3 nearest sites with a valid value (per variable) within 10 km, inverse-distance weights power 2."""
    tree = cKDTree(_xyz(sites.lat.values, sites.lon.values))
    kq = min(60, len(sites))
    dist, idx = tree.query(cells_xyz, k=kq, distance_upper_bound=_chord(RADIUS_KM))
    n = len(cells_xyz)
    res = {}
    for c in cols:
        v = sites[c].values.astype(float)
        num, den, cnt, xb = np.zeros(n), np.zeros(n), np.zeros(n, int), np.zeros(n, int)
        near = np.full(n, np.nan)
        for j in range(kq):
            ok = np.isfinite(dist[:, j])
            ii = np.where(ok, idx[:, j], 0)
            val = v[ii]
            use = ok & np.isfinite(val) & (cnt < K)
            dk = np.maximum(_gc(dist[:, j]), 0.05)
            w = np.where(use, 1 / dk ** 2, 0)
            num += w * np.where(use, val, 0)
            den += w
            near = np.where(use & np.isnan(near), dk, near)
            xb += (use & (site_basin[ii] != cell_basin)).astype(int)
            cnt += use.astype(int)
        res[prefix + c] = np.where(den > 0, num / np.where(den > 0, den, 1), np.nan)
        res[prefix + c + "__n"] = cnt
        res[prefix + c + "__near"] = near
        res[prefix + c + "__xb"] = xb
    return res


# ------------------------------ SSURGO / SoilGrids ------------------------------
def sda(query):
    req = urllib.request.Request(SDA, data=json.dumps({"query": query, "format": "JSON+COLUMNNAME"}).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        txt = r.read().decode()
    return json.loads(txt).get("Table", []) if txt.strip() else []


def fetch_ssurgo(cells: pd.DataFrame, batch=50):
    f1, f2 = OUT / "ssurgo_cell_mukeys.csv", OUT / "ssurgo_horizons_cells.csv"
    if f1.exists() and f2.exists():
        return
    rows = []
    for i in range(0, len(cells), batch):
        b = cells.iloc[i:i + batch]
        q = " UNION ALL ".join(f"SELECT '{r.cell}' AS cell, d.mukey FROM SDA_Get_Mukey_from_intersection_with_WktWgs84("
                               f"'POINT({r.lon:.6f} {r.lat:.6f})') d" for r in b.itertuples())
        for attempt in range(4):
            try:
                t = sda(q)
                break
            except Exception as e:  # noqa: BLE001
                print("retry", i, e)
                time.sleep(5)
        else:
            t = []
        got = {x[0]: x[1] for x in t[1:]}
        rows += [{"cell": r.cell, "mukey": got.get(r.cell, "")} for r in b.itertuples()]
        time.sleep(0.5)
    mk = pd.DataFrame(rows)
    mk.to_csv(f1, index=False)
    mu = sorted(set(mk.mukey[mk.mukey != ""]))
    hz = []
    for i in range(0, len(mu), 40):
        q = ("SELECT mu.mukey, co.cokey, co.compname, co.comppct_r, ch.chkey, ch.hzdept_r, ch.hzdepb_r, ch.om_r, ch.dbthirdbar_r, "
             "ch.ec_r, ch.ph1to1h2o_r FROM mapunit mu INNER JOIN component co ON co.mukey = mu.mukey LEFT JOIN chorizon ch "
             f"ON ch.cokey = co.cokey WHERE mu.mukey IN ({','.join(mu[i:i + 40])}) ORDER BY mu.mukey, co.cokey, ch.hzdept_r")
        t = sda(q)
        if t:
            hz.append(pd.DataFrame(t[1:], columns=t[0]))
        time.sleep(0.5)
    pd.concat(hz).to_csv(f2, index=False)


def repair_ssurgo(cells: pd.DataFrame, batch=10):
    """First pass lost whole 50-point batches to transient HTTP 400s (cells 11650-11949); retry blank cells in batches of 10."""
    f = OUT / "ssurgo_cell_mukeys.csv"
    mk = pd.read_csv(f, dtype={"mukey": str})
    todo = cells[cells.cell.isin(mk.cell[mk.mukey.isna()])]
    if todo.empty:
        return
    got = {}
    for i in range(0, len(todo), batch):
        b = todo.iloc[i:i + batch]
        q = " UNION ALL ".join(f"SELECT '{r.cell}' AS cell, d.mukey FROM SDA_Get_Mukey_from_intersection_with_WktWgs84("
                               f"'POINT({r.lon:.6f} {r.lat:.6f})') d" for r in b.itertuples())
        try:
            got.update({x[0]: x[1] for x in sda(q)[1:]})
        except Exception as e:  # noqa: BLE001
            print("repair failed", i, e)
        time.sleep(0.5)
    mk["mukey"] = [got.get(c, m) if (isinstance(m, float) or m is None) else m for c, m in zip(mk.cell, mk.mukey)]
    mk.to_csv(f, index=False)
    need = sorted(set(mk.mukey.dropna()) - set(pd.read_csv(OUT / "ssurgo_horizons_cells.csv", dtype=str).mukey))
    if need:
        q = ("SELECT mu.mukey, co.cokey, co.compname, co.comppct_r, ch.chkey, ch.hzdept_r, ch.hzdepb_r, ch.om_r, ch.dbthirdbar_r, "
             "ch.ec_r, ch.ph1to1h2o_r FROM mapunit mu INNER JOIN component co ON co.mukey = mu.mukey LEFT JOIN chorizon ch "
             f"ON ch.cokey = co.cokey WHERE mu.mukey IN ({','.join(need)}) ORDER BY mu.mukey, co.cokey, ch.hzdept_r")
        t = sda(q)
        old = pd.read_csv(OUT / "ssurgo_horizons_cells.csv")
        pd.concat([old, pd.DataFrame(t[1:], columns=t[0])]).to_csv(OUT / "ssurgo_horizons_cells.csv", index=False)


def ssurgo_features(cells: pd.DataFrame) -> pd.DataFrame:
    mk = pd.read_csv(OUT / "ssurgo_cell_mukeys.csv", dtype={"mukey": str})
    hz = pd.read_csv(OUT / "ssurgo_horizons_cells.csv", dtype={"mukey": str})
    hz = hz.dropna(subset=["hzdept_r", "hzdepb_r"])
    hz["ov"] = (np.minimum(hz.hzdepb_r, D1) - np.maximum(hz.hzdept_r, D0)).clip(lower=0)
    rec = []
    for mu, g in hz.groupby("mukey"):
        r = {"mukey": mu}
        for src, stem in (("om_r", "ssurgo_om_pct_0_24cm"), ("dbthirdbar_r", "ssurgo_bd_gcm3_0_24cm"), ("ec_r", "ssurgo_ec_dsm_0_24cm")):
            num = den = 0.0
            for _, cg in g.groupby("cokey"):  # horizon-overlap weighted within component, component-% weighted across
                c = cg.dropna(subset=[src])
                c = c[c.ov > 0]
                if c.empty:
                    continue
                v = (c.ov * c[src]).sum() / c.ov.sum()
                p = cg.comppct_r.iloc[0]
                num += p * v
                den += p
            r[stem] = num / den if den > 0 else np.nan
        rec.append(r)
    f = pd.DataFrame(rec)
    out = cells[["cell"]].merge(mk, on="cell", how="left").merge(f, on="mukey", how="left")
    return out.rename(columns={"mukey": "ssurgo_mukey"})


def soilgrids_features(cells: pd.DataFrame) -> pd.DataFrame | None:
    f = OUT / "soilgrids_cells_raw.csv"
    if not f.exists():
        return None
    raw = pd.read_csv(f)
    conv = {"bdod": ("sg_bd_gcm3", 100.0), "soc": ("sg_soc_gkg", 10.0)}
    raw["name"] = raw.apply(lambda r: f"{conv[r['prop']][0]}_{r['depth'].replace('-', '_')}", axis=1)
    raw["val"] = raw.apply(lambda r: r["raw"] / conv[r["prop"]][1], axis=1)
    return cells[["cell"]].merge(raw.pivot(index="cell", columns="name", values="val").reset_index(), on="cell", how="left")


def fetch_soilgrids(cells: pd.DataFrame):
    f = OUT / "soilgrids_cells_raw.csv"
    if f.exists():
        return
    import rasterio
    from pyproj import Transformer
    ca = os.path.expanduser("~/.ccr/ca-bundle.crt")
    if os.path.exists(ca):
        os.environ.setdefault("GDAL_HTTP_CAINFO", ca)
    out = []
    with rasterio.Env(GDAL_HTTP_MAX_RETRY="3", GDAL_HTTP_RETRY_DELAY="2", GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        for prop in ("bdod", "soc"):
            for depth in ("0-5cm", "5-15cm"):
                url = f"/vsicurl/https://files.isric.org/soilgrids/latest/data/{prop}/{prop}_{depth}_mean.vrt"
                with rasterio.open(url) as s:
                    tr = Transformer.from_crs("EPSG:4326", s.crs, always_xy=True)
                    xy = [tr.transform(lo, la) for lo, la in zip(cells.lon, cells.lat)]
                    vals = [v[0] for v in s.sample(xy)]
                    nod = s.nodata
                for c, v in zip(cells.cell, vals):
                    out.append({"cell": c, "prop": prop, "depth": depth, "raw": "" if (nod is not None and v == nod) else int(v)})
                print("soilgrids", prop, depth, flush=True)
    pd.DataFrame(out).to_csv(f, index=False)


def build() -> pd.DataFrame:
    allc = pd.read_csv(CELLS)
    cells = allc[allc.status == "in_scope"][["cell", "lat", "lon", "basin", "cell_2km"]].reset_index(drop=True)
    sites = site_summaries()
    sites.to_csv(OUT / "site_summaries_pre2010.csv", index_label="site")
    # site basin = basin of nearest p5 cell of any status (descriptive, used only to count cross-basin donors)
    t_all = cKDTree(_xyz(allc.lat.values, allc.lon.values))
    _, ii = t_all.query(_xyz(sites.lat.values, sites.lon.values))
    site_basin = allc.basin.values[ii]
    cell_basin = cells.basin.values
    cxyz = _xyz(cells.lat.values, cells.lon.values)
    out = cells.copy()
    groups = {
        "soil": ("soil_", [c for c in sites.columns if c.startswith("soil_") and c.split("soil_")[1] in SOIL_COLS.values()]),
        "hyd": ("sy_", ["sy_flood_gs_pct", "sy_wlm_gs_mean", "sy_sal_gs_mean_ppt"]),
        "veg": ("sy_", ["sy_ndvi_gs_mean", "sy_cover_total_pct"]),
        "post": ("post_", [c for c in sites.columns if c.startswith("post_") and c.split("post_")[1] in POST_COLS.values()]),
    }
    for g, (_, cols) in groups.items():
        r = idw(cxyz, sites, cols, site_basin, cell_basin, "", g)
        for c in cols:
            name = ("crms_" + c) if not c.startswith("post_") else "post_crms_" + c[5:]
            if c.startswith("soil_"):
                name = "crms_" + c
            out[name] = r[c]
        lead = cols[0]
        out[f"crms_{g}_nearest_km"] = r[lead + "__near"]
        out[f"crms_{g}_n_used"] = r[lead + "__n"]
        out[f"crms_{g}_n_other_basin"] = r[lead + "__xb"]
    # units in names
    ren = {"crms_soil_bulk_density_gcm3": "crms_soil_bulk_density_gcm3_0_24cm", "crms_soil_organic_matter_pct": "crms_soil_organic_matter_pct_0_24cm",
           "crms_soil_organic_density_gcm3": "crms_soil_organic_density_gcm3_0_24cm", "crms_soil_moisture_pct": "crms_soil_moisture_pct_0_24cm",
           "crms_soil_salinity_ppt": "crms_soil_salinity_ppt_0_24cm"}
    out = out.rename(columns=ren)
    # modal marsh class of the nearest site (descriptive)
    ok = sites.sy_marsh_type_modal.notna().values
    tr = cKDTree(_xyz(sites.lat.values[ok], sites.lon.values[ok]))
    d, j = tr.query(cxyz, distance_upper_bound=_chord(RADIUS_KM))
    mt = sites.sy_marsh_type_modal.values[ok]
    out["crms_nearest_marsh_type_pre2010"] = [mt[x] if np.isfinite(dd) else np.nan for dd, x in zip(d, j)]
    # date windows (global, constant) recorded in SOURCE.md; also per-cell flag
    out["crms_forecast_time_safe"] = True
    # static layers
    if (OUT / "ssurgo_cell_mukeys.csv").exists():
        out = out.merge(ssurgo_features(cells), on="cell", how="left")
    sg = soilgrids_features(cells)
    if sg is not None:
        out = out.merge(sg, on="cell", how="left")
    return out


def check(out: pd.DataFrame):
    allc = pd.read_csv(CELLS)
    ex = allc[allc.status == "in_scope"][["cell", "water_1km_2010", "water_250m_2010", "fetch_mean_m", "pre_rate"]]
    m = out.merge(ex, on="cell")
    num = [c for c in out.columns if out[c].dtype.kind == "f" and not c.endswith(("_km",)) and "n_used" not in c and "n_other" not in c
           and c not in ("lat", "lon")]
    print("\nCoverage (non-NaN share) per basin:")
    print(out.groupby("basin")[num].agg(lambda s: s.notna().mean()).T.round(3).assign(all=out[num].notna().mean().round(3)).to_string())
    print("\nCells borrowing >=1 donor from another basin (share of cells with >=1 donor), by basin:")
    for g in ("soil", "hyd", "veg", "post"):
        has = out[f"crms_{g}_n_used"] > 0
        print(g, out[has].groupby("basin").apply(lambda d: round((d[f"crms_{g}_n_other_basin"] > 0).mean(), 3)).to_dict(),
              "mean donors from other basin:", round(out.loc[has, f"crms_{g}_n_other_basin"].mean(), 3))
    print("\nNearest-site km (median) by group:", {g: round(out[f"crms_{g}_nearest_km"].median(), 2) for g in ("soil", "hyd", "veg", "post")})
    cols = [c for c in num if not c.startswith("post_")] + ["water_1km_2010", "water_250m_2010", "fetch_mean_m", "pre_rate"]
    print("\nSpearman correlations of new (forecast-time) features with existing predictors (pairwise complete):")
    cm = m[cols].corr(method="spearman")
    print(cm.loc[[c for c in cols if c not in ex.columns], ["water_1km_2010", "water_250m_2010", "fetch_mean_m", "pre_rate"]].round(2).to_string())
    print("\nPairwise Spearman among new features with |rho|>0.7:")
    new = [c for c in cols if c not in ex.columns]
    cn = m[new].corr(method="spearman")
    for i, a in enumerate(new):
        for b in new[i + 1:]:
            if abs(cn.loc[a, b]) > 0.7:
                print(f"  {a} ~ {b}: {cn.loc[a, b]:.2f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true", help="fetch SSURGO/SoilGrids at cell points if cache absent")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    cells = pd.read_csv(CELLS)
    cells = cells[cells.status == "in_scope"].reset_index(drop=True)
    if a.fetch:
        fetch_ssurgo(cells)
        repair_ssurgo(cells)
        try:
            fetch_soilgrids(cells)
        except Exception as e:  # noqa: BLE001
            print("SoilGrids fetch failed:", e)
    out = build()
    assert len(out) == 12696 and out.cell.is_unique
    out.to_csv(OUT / "cell_crms_features.csv", index=False, float_format="%.6g")
    print("wrote", OUT / "cell_crms_features.csv", out.shape, hashlib.sha256((OUT / "cell_crms_features.csv").read_bytes()).hexdigest())
    if a.check:
        check(out)


if __name__ == "__main__":
    main()
