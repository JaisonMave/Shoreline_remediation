"""MPX-1.0: external check of map-point retreat forecasts (docs/MAP_POINT_EXTERNAL_CHECK_PROTOCOL.md, pre-registered).

Scores edge_loss_v1 and HT-1.0 rev. 2 (uncalibrated prior; no refit) against no change (0 m/yr) at Grand Bay (GB-1.0),
Guadalete (GV-1.0), Wild Harbor and Ram Island (IV-2 Addendum A), with inputs built only from Landsat 5 TM imagery dated
before each observation window (section 4). Descriptive: nothing here changes any model status.

Stages (one command):
  1. inputs : observation units from the frozen benchmark structure files (which transects have positions at both
              window ends; no rate is computed) and their pre-window Landsat inputs. Cached in
              data/raw/map_point_external_check_v1/ so a failed download can be retried without scoring.
  2. score  : runs ONCE. Observed rates, forecasts, errors, metrics, bootstrap CIs and pass rule; writes
              results/map_point_external_check_v1/. Refuses to run if evaluation_record.json already exists or if the
              protocol digest differs from the committed one.

Run: python -m validation.map_point_external_check [--inputs-only]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts", ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

PROTOCOL = ROOT / "docs" / "MAP_POINT_EXTERNAL_CHECK_PROTOCOL.md"
PROTOCOL_SHA256 = "008d64083728e4da94e08f466d7a79ee9bf8b5c500eb956dd8a4aa5783a329ef"   # committed in 5f0cf58
PROTOCOL_ID = "MPX-1.0"
RAW = ROOT / "data" / "raw" / "map_point_external_check_v1"
OUT = ROOT / "results" / "map_point_external_check_v1"
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"

BLOCK = 300.0                 # unit block size (m)
MIN_TRANSECTS = 3             # per unit
MIN_UNITS = 8                 # per location for a pass/fail verdict
GB_MIN_YEARS = 4.0
MAX_SCENES = 15               # per epoch per location (protocol section 4 step 1)
MAX_CLOUD = 60
N_BOOT, SEED = 2000, 20261208
IMPROVE = 0.90                # MAE(model) <= 0.90 * MAE(no change)
MARGIN = 11000.0              # region margin: 1 km windows and fetch rays capped at 10 km (TXY FETCH_CAP)
CELL, RES16, RES30 = 100.0, 16.0, 30.0

EPOCHS_GULF = {"E1": ("2002-04-01/2004-10-31", 2003.0), "E2": ("2009-04-01/2011-10-31", 2010.0)}
EPOCHS_MA = {"E1": ("1984-04-01/1986-10-31", 1985.0), "E2": ("1991-04-01/1993-10-31", 1992.0)}
LOCATIONS = {
    "GB-1.0": dict(label="Grand Bay, Mississippi", epochs=EPOCHS_GULF, src_crs="EPSG:26916", window="origin survey -> last USED survey (<= 2020-11-13), >= 4.0 yr"),
    "GV-1.0": dict(label="Guadalete estuary, Spain", epochs=EPOCHS_GULF, src_crs="EPSG:25829", window="2013 -> 2022 (year-only, 9.0 yr)"),
    "INTL-FLORIDA-WILDHARBOR": dict(label="Wild Harbor, Massachusetts", epochs=EPOCHS_MA, src_crs="EPSG:26986", site="WILD_HARBOR", window="1994 -> 2009 (year-only, 15.0 yr)"),
    "INTL-B120-RAMISLAND": dict(label="Ram Island, Massachusetts", epochs=EPOCHS_MA, src_crs="EPSG:26986", site="RAM_ISLAND", window="1994 -> 2009 (year-only, 15.0 yr)"),
}
NOT_TESTED = {"INTL-AMOCO-ILEGRANDE": "no observed edge-position series in the repository",
              "INTL-HEBEI-TAEAN": "no observed edge-position series in the repository"}
PROTECTED = ("results/grand_bay_gps", "results/guadalete_gv", "results/intl_validation", "results/projection_baseline",
             "results/f5_process", "results/p2_basin_holdout", "results/pah_decline", "results/v5_p0", "results/v5_beach",
             "models/")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_protocol() -> str:
    d = sha256(PROTOCOL)
    if d != PROTOCOL_SHA256:
        raise SystemExit(f"ABORT: protocol digest {d} differs from the committed {PROTOCOL_SHA256}")
    return d


def safe_out(path: Path) -> Path:
    rel = path.resolve().relative_to(ROOT).as_posix()
    if not rel.startswith("results/map_point_external_check_v1/") or any(rel.startswith(p) for p in PROTECTED):
        raise PermissionError(f"refusing to write outside results/map_point_external_check_v1/: {rel}")
    return path


# ------------------------------------------------------------------ observation transects (structure + values)

def _years(d0, d1) -> float:
    return (pd.Timestamp(d1) - pd.Timestamp(d0)).days / 365.25


def gb_transects() -> pd.DataFrame:
    """GB-1.0: per transect, its site's origin survey to its last USED survey; >= 4.0 years. Offset landward + = retreat."""
    gb = ROOT / "results" / "grand_bay_gps"
    pos = pd.read_csv(gb / "positions.csv")
    tr = pd.read_csv(gb / "transects.csv")
    origin = pd.read_csv(gb / "site_summary.csv").groupby("site").origin.first()
    pos = pos[pos.status == "USED"]
    rows = []
    for tid, g in pos.groupby("transect_id"):
        site = g.site.iloc[0]
        o = origin.get(site)
        start = g[g.date == o]
        if o is None or start.empty:
            continue
        last = g.sort_values("date").iloc[-1]
        yrs = _years(o, last.date)
        if yrs < GB_MIN_YEARS:
            continue
        rows.append({"transect_id": tid, "group": site, "start": o, "end": last.date, "years": yrs,
                     "v_start": float(start.offset_landward_m.iloc[0]), "v_end": float(last.offset_landward_m),
                     "sign": "offset_landward_m: landward +"})
    t = pd.DataFrame(rows).merge(tr[["transect_id", "anchor_x", "anchor_y"]].drop_duplicates("transect_id"), on="transect_id")
    return t


def gv_transects() -> pd.DataFrame:
    gv = ROOT / "results" / "guadalete_gv"
    pos = pd.read_csv(gv / "positions.csv")
    tr = pd.read_csv(gv / "transects.csv")
    q = pos[(pos.pair == "2019-2022") & (pos.status == "VALID") & pos.year.isin([2013, 2022])]
    w = q.pivot_table(index="transect_id", columns="year", values="offset_landward_m", aggfunc="first").dropna()
    t = pd.DataFrame({"transect_id": w.index, "group": "GV", "start": "2013-07-01", "end": "2022-07-01", "years": 9.0,
                      "v_start": w[2013].to_numpy(), "v_end": w[2022].to_numpy(), "sign": "offset_landward_m: landward +"})
    a = tr[tr.pair == "2019-2022"][["transect_id", "anchor_x", "anchor_y"]].drop_duplicates("transect_id")
    return t.merge(a, on="transect_id")


def ma_transects(site: str) -> pd.DataFrame:
    from validation import external_retreat_benchmark as EX
    d = EX.load_intersects()
    mem = EX.membership(d)
    marsh = set(mem[(mem.site == site) & mem.salt_marsh].transect_id)
    s = d[(d.site == site) & d.transect_id.isin(marsh)]
    rows = []
    for tid, g in s.groupby("transect_id"):
        g = g.set_index(g.date.str[:4])
        if "1994" not in g.index or "2009" not in g.index:
            continue
        a, b = g.loc["1994"], g.loc["2009"]
        rows.append({"transect_id": tid, "group": site, "start": a.date, "end": b.date, "years": EX.years_between(a.date, b.date),
                     "v_start": 0.0, "v_end": float(EX.retreat_from_distance([b.distance_m_original], a.distance_m_original)[0]),
                     "sign": "-(Distance_2009 - Distance_1994): landward +", "anchor_x": float(a.intersect_x),
                     "anchor_y": float(a.intersect_y)})
    return pd.DataFrame(rows)


def transects(loc_id: str) -> pd.DataFrame:
    if loc_id == "GB-1.0":
        return gb_transects()
    if loc_id == "GV-1.0":
        return gv_transects()
    return ma_transects(LOCATIONS[loc_id]["site"])


def centre_crs(loc_id: str) -> str:
    import build_map_points as BMP
    L = BMP.LOCATIONS[loc_id]
    return BMP.utm_crs(L["lat"], L["lon"])


def units(loc_id: str, t: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """300 m blocks of the location UTM grid; >= 3 transects; point = medoid anchor. No rate is computed here."""
    from pyproj import Transformer
    crs = centre_crs(loc_id)
    tf = Transformer.from_crs(LOCATIONS[loc_id]["src_crs"], crs, always_xy=True)
    x, y = tf.transform(t.anchor_x.to_numpy(), t.anchor_y.to_numpy())
    t = t.assign(x=x, y=y, bx=np.floor(x / BLOCK).astype(int), by=np.floor(y / BLOCK).astype(int))
    t["unit_id"] = loc_id + ":" + t.bx.astype(str) + "_" + t.by.astype(str)
    rows = []
    for uid, g in t.groupby("unit_id"):
        mx, my = np.median(g.x), np.median(g.y)
        k = int(np.argmin(np.hypot(g.x - mx, g.y - my)))
        rows.append({"unit_id": uid, "location_id": loc_id, "n_transects": len(g), "x": float(g.x.iloc[k]),
                     "y": float(g.y.iloc[k]), "crs": crs, "eligible": len(g) >= MIN_TRANSECTS})
    u = pd.DataFrame(rows)
    to_ll = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    u["lon"], u["lat"] = to_ll.transform(u.x.to_numpy(), u.y.to_numpy())
    return u, t


# ------------------------------------------------------------------ pre-window Landsat 5 inputs

def _region(u: pd.DataFrame):
    from rasterio.transform import from_origin
    x0 = np.floor((u.x.min() - MARGIN) / CELL) * CELL
    x1 = np.ceil((u.x.max() + MARGIN) / CELL) * CELL
    y0 = np.floor((u.y.min() - MARGIN) / CELL) * CELL
    y1 = np.ceil((u.y.max() + MARGIN) / CELL) * CELL
    w30, h30 = int(np.ceil((x1 - x0) / RES30)), int(np.ceil((y1 - y0) / RES30))
    w16, h16 = int(np.ceil((x1 - x0) / RES16)), int(np.ceil((y1 - y0) / RES16))
    return (x0, y0, x1, y1), from_origin(x0, y1, RES30, RES30), (w30, h30), from_origin(x0, y1, RES16, RES16), (w16, h16)


def search(cat, bounds, crs, window) -> list:
    import rasterio.warp
    bbox = rasterio.warp.transform_bounds(crs, "EPSG:4326", *bounds)
    items = [i for i in cat.search(collections=["landsat-c2-l2"], bbox=list(bbox), datetime=window,
                                   query={"eo:cloud_cover": {"lte": MAX_CLOUD}, "platform": {"eq": "landsat-5"}}).items()
             if 4 <= i.datetime.month <= 10]
    items.sort(key=lambda i: (i.properties.get("eo:cloud_cover", 100), i.datetime))
    return items[:MAX_SCENES]


def read_scene(it, crs, t30, wh, bands):
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.vrt import WarpedVRT
    out = {}
    for b in bands:
        with rasterio.open(it.assets[b].href) as src, WarpedVRT(src, crs=crs, transform=t30, width=wh[0], height=wh[1],
                                                                resampling=Resampling.nearest) as vrt:
            out[b] = vrt.read(1)
    return out


def _clear(swir, qa):
    return (swir > 0) & (qa > 1) & ((qa & 0b111010) == 0)          # build_map_points.landsat_epoch masking


def build_inputs(loc_id: str, u: pd.DataFrame, cat) -> tuple[pd.DataFrame, list, dict]:
    """Section 4: E2 MNDWI land/water map -> TXY exposure inputs; endmember land fraction in E1 and E2 -> pre_rate."""
    import run_txy_edge_v2 as TXY
    from scipy import ndimage
    crs = u.crs.iloc[0]
    epochs = LOCATIONS[loc_id]["epochs"]
    bounds, t30, wh30, t16, wh16 = _region(u)
    inv, scenes = [], {}
    for ep, (window, _) in epochs.items():
        items = search(cat, bounds, crs, window)
        bands = ("green", "swir16", "qa_pixel") if ep == "E2" else ("swir16", "qa_pixel")

        def get(it, bands=bands, ep=ep):
            rec = {"location_id": loc_id, "epoch": ep, "item_id": it.id, "date": it.datetime.date().isoformat(),
                   "eo_cloud_cover": it.properties.get("eo:cloud_cover"), "read": False}
            try:
                arr = read_scene(it, crs, t30, wh30, bands)
                rec["read"] = True
                return rec, arr
            except Exception as exc:  # recorded, scene skipped
                rec["skip_reason"] = f"{type(exc).__name__}: {exc}"[:200]
                return rec, None
        with ThreadPoolExecutor(8) as ex:
            res = list(ex.map(get, items))
        inv += [r for r, _ in res]
        scenes[ep] = [(r, a) for r, a in res if a is not None]
    info = {"n_scenes_" + ep: len(scenes[ep]) for ep in epochs}
    if not scenes["E2"] or not scenes["E1"]:
        u = u.assign(reason="NO_PRE_WINDOW_IMAGERY")
        return u, inv, info
    # E2 land/water map (30 m): per-pixel median MNDWI over clear E2 observations
    mndwi = []
    for _, a in scenes["E2"]:
        g = a["green"].astype("float32") * 2.75e-5 - 0.2
        s = a["swir16"].astype("float32") * 2.75e-5 - 0.2
        m = _clear(a["swir16"], a["qa_pixel"]) & (a["green"] > 0)
        with np.errstate(all="ignore"):
            v = (g - s) / (g + s)
        v[~m] = np.nan
        mndwi.append(v)
    with np.errstate(all="ignore"):
        med = np.nanmedian(np.stack(mndwi), axis=0)
    land30 = np.where(np.isfinite(med), (med <= 0).astype("float32"), np.nan).astype("float32")
    # nearest resample onto the 16 m grid used by the TXY exposure functions
    xs16 = t16.c + (np.arange(wh16[0]) + 0.5) * RES16
    ys16 = t16.f - (np.arange(wh16[1]) + 0.5) * RES16
    ci = np.clip(((xs16 - t30.c) / RES30).astype(int), 0, wh30[0] - 1)
    ri = np.clip(((t30.f - ys16) / RES30).astype(int), 0, wh30[1] - 1)
    land16 = land30[np.ix_(ri, ci)]
    cells = pd.DataFrame({"cell_id": u.unit_id, "ix": (u.x - CELL / 2) / CELL, "iy": (u.y - CELL / 2) / CELL})
    expo = TXY.exposure_features(cells, land16, t16)
    # 1 km no-data share in the E2 map
    nod = TXY.circular_water_fraction(cells, np.where(np.isfinite(land16), 1.0, 0.0).astype("float32"), t16, 1000)
    # endmember land fraction per epoch (SWIR1 unmixing between interior land and water of the E2 map, eroded 2 px)
    inner_land = ndimage.binary_erosion(land30 == 1, iterations=2)
    inner_water = ndimage.binary_erosion(land30 == 0, iterations=2)
    lf = {}
    for ep in epochs:
        fr = []
        for rec, a in scenes[ep]:
            swir = a["swir16"].astype("float32")
            clear = _clear(a["swir16"], a["qa_pixel"])
            refl = swir * 2.75e-5 - 0.2
            lp, wp = inner_land & clear, inner_water & clear
            if lp.sum() < 200 or wp.sum() < 200:
                rec["endmember_skip"] = "fewer than 200 clear interior land or water pixels"
                continue
            lv, wv = float(np.median(refl[lp])), float(np.median(refl[wp]))
            if lv - wv < 0.02:
                rec["endmember_skip"] = "land-water endmember contrast below 0.02"
                continue
            f = np.clip((refl - wv) / (lv - wv), 0, 1).astype("float32")
            f[~clear] = np.nan
            fr.append(f)
            rec.update(used=True, land_endmember=lv, water_endmember=wv)
        info[f"n_used_{ep}"] = len(fr)
        vals = []
        if fr:
            st = np.stack(fr)
            n = np.isfinite(st).sum(axis=0)
            with np.errstate(all="ignore"):
                m = np.nanmedian(st, axis=0)
            m[n < 5] = np.nan
        for c in cells.itertuples(index=False):
            if not fr:
                vals.append(np.nan)
                continue
            xs = c.ix * CELL + (np.arange(10) + 0.5) * 10
            ys = c.iy * CELL + (np.arange(10) + 0.5) * 10
            cols = np.clip(((xs - t30.c) / RES30).astype(int), 0, wh30[0] - 1)
            rws = np.clip(((t30.f - ys) / RES30).astype(int), 0, wh30[1] - 1)
            sub = m[np.ix_(rws, cols)]
            vals.append(float(np.nanmean(sub)) if np.isfinite(sub).mean() >= 0.9 else np.nan)
        lf[ep] = np.array(vals)
    t1, t2 = epochs["E1"][1], epochs["E2"][1]
    u = u.copy()
    u["water_1km"] = expo.water_1km_t0.to_numpy()
    u["water_250m"] = expo.water_250m_t0.to_numpy()
    u["fetch_mean_m"] = expo.fetch_mean_m.to_numpy()
    u["nodata_1km_E2"] = np.asarray(nod)          # share of (1 - finite indicator) = no-data share within 1 km
    u["land_fraction_E1"], u["land_fraction_E2"] = lf["E1"], lf["E2"]
    u["pre_rate"] = (u.land_fraction_E1 - u.land_fraction_E2) * CELL / (t2 - t1)
    from shoreline_remediation import point_forecasts as PF
    reasons = []
    for r in u.itertuples():
        if not np.isfinite(r.land_fraction_E1) or not np.isfinite(r.land_fraction_E2):
            reasons.append("CELL_VALID_LT_90PCT")
        elif r.nodata_1km_E2 > 0.10:
            reasons.append("NODATA_1KM_GT_10PCT")
        else:
            p = PF.input_problems({k: getattr(r, k) for k in PF.INPUTS})
            reasons.append("INPUT_PROBLEM: " + "; ".join(p) if p else "")
    u["reason"] = reasons
    return u, inv, info


def inputs_stage(only=None) -> dict:
    import planetary_computer as pc
    import pystac_client
    RAW.mkdir(parents=True, exist_ok=True)
    cat = pystac_client.Client.open(STAC, modifier=pc.sign_inplace)
    done = {}
    for loc_id in LOCATIONS:
        if only and loc_id not in only:
            continue
        f = RAW / f"inputs_{loc_id}.csv"
        if f.exists():
            done[loc_id] = "cached"
            continue
        t = transects(loc_id)
        u, tt = units(loc_id, t)
        tt[["transect_id", "group", "unit_id", "x", "y"]].to_csv(RAW / f"transect_units_{loc_id}.csv", index=False)
        el = u[u.eligible].reset_index(drop=True)
        if el.empty:                                   # no unit with >= 3 transects: nothing to build
            u.assign(reason="FEWER_THAN_3_TRANSECTS").to_csv(f, index=False)
            pd.DataFrame([]).to_csv(RAW / f"scenes_{loc_id}.csv", index=False)
            done[loc_id] = "no eligible unit"
            print(loc_id, "units", len(u), "eligible 0", flush=True)
            continue
        try:
            ui, inv, info = build_inputs(loc_id, el, cat)
        except Exception as exc:
            print(f"{loc_id}: input build failed: {type(exc).__name__}: {exc}", flush=True)
            raise
        out = pd.concat([ui, u[~u.eligible].assign(reason="FEWER_THAN_3_TRANSECTS")], ignore_index=True)
        out.to_csv(f, index=False)
        pd.DataFrame(inv).to_csv(RAW / f"scenes_{loc_id}.csv", index=False)
        (RAW / f"info_{loc_id}.json").write_text(json.dumps(info, indent=2))
        done[loc_id] = info
        print(loc_id, "units", len(u), "eligible", int(u.eligible.sum()), info, flush=True)
    return done


# ------------------------------------------------------------------ scoring (once)

def location_metrics(e: pd.DataFrame, rng) -> dict:
    """e: identical-set rows with observed, edge_loss_v1, ht (+ lo/hi). Paired bootstrap over whole units."""
    n = len(e)
    obs = e.observed.to_numpy()
    out = {"n_units": n}
    idx = rng.integers(0, n, size=(N_BOOT, n)) if n else np.zeros((N_BOOT, 0), int)
    ae_nc = np.abs(0.0 - obs)
    out["no_change"] = {"mae": float(ae_nc.mean()) if n else None, "median_signed_error": float(np.median(-obs)) if n else None}
    boots = {}
    for m in ("edge_loss_v1", "ht_rev2"):
        f = e[m].to_numpy()
        err = f - obs
        cov = ((obs >= e[m + "_lo"].to_numpy()) & (obs <= e[m + "_hi"].to_numpy())).mean() if n else None
        d = (np.abs(err)[idx].mean(axis=1) - ae_nc[idx].mean(axis=1)) if n else np.array([])
        boots[m] = d
        out[m] = {"mae": float(np.abs(err).mean()) if n else None, "median_signed_error": float(np.median(err)) if n else None,
                  "coverage_90": float(cov) if n else None,
                  "mae_diff_vs_no_change": float(np.abs(err).mean() - ae_nc.mean()) if n else None,
                  "ci90_mae_diff": [float(np.percentile(d, 5)), float(np.percentile(d, 95))] if n else None}
    return out, boots


def verdict(mae_m, mae_nc, ci_hi, n) -> str:
    if n < MIN_UNITS:
        return "not assessed (n < 8)"
    if mae_m is None or mae_nc is None:
        return "not assessed"
    return "beats no change" if (mae_m <= IMPROVE * mae_nc and ci_hi < 0) else "does not beat no change"


def score() -> dict:
    digest = check_protocol()
    rec_path = OUT / "evaluation_record.json"
    if rec_path.exists():
        raise SystemExit("ABORT: MPX-1.0 has already been scored (evaluation_record.json exists); a rerun is a new protocol")
    from shoreline_remediation import point_forecasts as PF
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    all_units, attr, per_loc, boots_all, scenes = [], [], {}, {}, []
    for loc_id in LOCATIONS:
        f = RAW / f"inputs_{loc_id}.csv"
        if not f.exists():
            attr.append({"location_id": loc_id, "step": "inputs", "n": 0, "reason": "INPUTS_NOT_BUILT_IN_TIME"})
            per_loc[loc_id] = {"verdict": "excluded (inputs not built)"}
            continue
        u = pd.read_csv(f, keep_default_na=False, na_values=[""])
        u["reason"] = u.reason.fillna("")
        for k in ("water_1km", "water_250m", "fetch_mean_m", "pre_rate"):
            if k not in u:
                u[k] = np.nan
        sc = RAW / f"scenes_{loc_id}.csv"
        if sc.exists() and sc.stat().st_size > 2:
            scenes.append(pd.read_csv(sc))
        t = transects(loc_id)
        tu = pd.read_csv(RAW / f"transect_units_{loc_id}.csv", dtype={"transect_id": str})
        t = t.assign(transect_id=t.transect_id.astype(str)).merge(tu[["transect_id", "unit_id"]], on="transect_id")
        t["rate"] = (t.v_end - t.v_start) / t.years
        obs = t.groupby("unit_id").rate.median()
        t.assign(location_id=loc_id).to_csv(safe_out(OUT / f"transect_rates_{loc_id}.csv"), index=False)
        u["observed"] = u.unit_id.map(obs)
        attr.append({"location_id": loc_id, "step": "transects with both window ends", "n": len(t), "reason": ""})
        attr.append({"location_id": loc_id, "step": "300 m units", "n": len(u), "reason": ""})
        for reason, g in u[u.reason != ""].groupby("reason"):
            attr.append({"location_id": loc_id, "step": "unit excluded", "n": len(g), "reason": reason})
        rows = []
        for r in u.itertuples():
            row = {"unit_id": r.unit_id, "location_id": loc_id, "lat": r.lat, "lon": r.lon, "n_transects": r.n_transects,
                   "observed": r.observed, "reason": r.reason}
            for k in ("water_1km", "water_250m", "fetch_mean_m", "pre_rate"):
                row[k] = getattr(r, k, np.nan)
            if r.reason == "":
                vals = {k: row[k] for k in PF.INPUTS}
                el = PF.edge_loss_forecast(vals, status="external_point", marsh=True, lat=r.lat, lon=r.lon)
                row.update(edge_loss_v1=el["rate"], edge_loss_v1_lo=el["lo"], edge_loss_v1_hi=el["hi"],
                           edge_loss_v1_grade=el["grade"])
                try:
                    ht = PF.ht_forecast(vals, None)
                    row.update(ht_rev2=ht["rate"], ht_rev2_lo=ht["lo"], ht_rev2_hi=ht["hi"], ht_calibration=ht["calibration"])
                except ValueError as exc:
                    row.update(ht_rev2=None, ht_note=str(exc))
            rows.append(row)
        fr = pd.DataFrame(rows)
        for m in ("edge_loss_v1", "ht_rev2"):
            for c in (m, m + "_lo", m + "_hi"):
                if c not in fr:
                    fr[c] = np.nan
        ok = (fr.reason == "") & fr.observed.notna() & fr.edge_loss_v1.notna() & fr.ht_rev2.notna()
        fr["identical_set"] = ok
        nonum = {m: int(((fr.reason == "") & fr[m].isna()).sum()) for m in ("edge_loss_v1", "ht_rev2")}
        for m, k in nonum.items():
            if k:
                attr.append({"location_id": loc_id, "step": f"{m} gave no number", "n": k, "reason": "MODEL_NO_NUMBER"})
        attr.append({"location_id": loc_id, "step": "identical set", "n": int(ok.sum()), "reason": ""})
        for m in ("edge_loss_v1", "ht_rev2"):
            fr[m + "_error"] = fr[m] - fr.observed
        fr["no_change_error"] = 0.0 - fr.observed
        all_units.append(fr)
        e = fr[ok].astype({c: float for c in ("observed", "edge_loss_v1", "ht_rev2", "edge_loss_v1_lo", "edge_loss_v1_hi",
                                              "ht_rev2_lo", "ht_rev2_hi")})
        met, boots = location_metrics(e, rng)
        met["model_no_number"] = nonum
        for m in ("edge_loss_v1", "ht_rev2"):
            ci = met[m]["ci90_mae_diff"]
            met[m]["verdict"] = verdict(met[m]["mae"], met["no_change"]["mae"], ci[1] if ci else np.inf, met["n_units"])
        met["assessed"] = met["n_units"] >= MIN_UNITS
        per_loc[loc_id] = met
        if met["assessed"]:
            boots_all[loc_id] = boots
    # pooled: equal-weight mean over assessed locations; replicate b uses each location's own b-th resample
    assessed = [k for k in boots_all]
    pooled = {"locations": assessed}
    if assessed:
        for m in ("edge_loss_v1", "ht_rev2"):
            mae_m = float(np.mean([per_loc[k][m]["mae"] for k in assessed]))
            mae_nc = float(np.mean([per_loc[k]["no_change"]["mae"] for k in assessed]))
            d = np.mean(np.stack([boots_all[k][m] for k in assessed]), axis=0)
            ci = [float(np.percentile(d, 5)), float(np.percentile(d, 95))]
            pooled[m] = {"mae": mae_m, "median_signed_error": float(np.mean([per_loc[k][m]["median_signed_error"] for k in assessed])),
                         "coverage_90": float(np.mean([per_loc[k][m]["coverage_90"] for k in assessed])),
                         "mae_diff_vs_no_change": mae_m - mae_nc, "ci90_mae_diff": ci,
                         "verdict_descriptive": "beats no change" if (mae_m <= IMPROVE * mae_nc and ci[1] < 0) else "does not beat no change"}
        pooled["no_change"] = {"mae": float(np.mean([per_loc[k]["no_change"]["mae"] for k in assessed])),
                               "median_signed_error": float(np.mean([per_loc[k]["no_change"]["median_signed_error"] for k in assessed]))}
    units_df = pd.concat(all_units, ignore_index=True) if all_units else pd.DataFrame()
    units_df.to_csv(safe_out(OUT / "unit_forecasts.csv"), index=False)
    pd.DataFrame(attr).to_csv(safe_out(OUT / "attrition.csv"), index=False)
    if scenes:
        pd.concat(scenes, ignore_index=True).to_csv(safe_out(OUT / "landsat_scene_inventory.csv"), index=False)
    mrows = []
    for loc_id, met in per_loc.items():
        if "n_units" not in met:
            mrows.append({"location_id": loc_id, "model": "all", "verdict": met["verdict"]})
            continue
        mrows.append({"location_id": loc_id, "model": "no_change", "n_units": met["n_units"], **met["no_change"]})
        for m in ("edge_loss_v1", "ht_rev2"):
            x = dict(met[m])
            ci = x.pop("ci90_mae_diff") or [None, None]
            mrows.append({"location_id": loc_id, "model": m, "n_units": met["n_units"], **x,
                          "ci90_lo": ci[0], "ci90_hi": ci[1]})
    pd.DataFrame(mrows).to_csv(safe_out(OUT / "location_metrics.csv"), index=False)
    import importlib.metadata as md
    rec = {"protocol_id": PROTOCOL_ID, "protocol_path": "docs/MAP_POINT_EXTERNAL_CHECK_PROTOCOL.md",
           "protocol_sha256": digest, "protocol_commit": "5f0cf58",
           "scorer_sha256": sha256(Path(__file__)), "hier_transfer_card_sha256": sha256(ROOT / "models" / "hier_transfer_v1.json"),
           "edge_loss_card_sha256": sha256(ROOT / "models" / "p5_edge_loss_v1.json") if (ROOT / "models" / "p5_edge_loss_v1.json").exists() else None,
           "seed": SEED, "n_boot": N_BOOT, "block_m": BLOCK, "min_units": MIN_UNITS, "improve_factor": IMPROVE,
           "locations": {k: {"label": v["label"], "window": v["window"], "epochs": v["epochs"]} for k, v in LOCATIONS.items()},
           "not_tested": NOT_TESTED, "per_location": per_loc, "pooled": pooled,
           "python": platform.python_version(),
           "packages": {p: md.version(p) for p in ("numpy", "pandas", "rasterio", "pystac-client", "planetary-computer", "scipy")},
           "note": "Descriptive external check. Not a promotion test; no registry or decision-path change."}
    safe_out(rec_path).write_text(json.dumps(rec, indent=2, default=float), encoding="utf-8")
    return rec


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs-only", action="store_true")
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args(argv)
    check_protocol()
    inputs_stage(a.only)
    if a.inputs_only:
        return 0
    rec = score()
    for k, v in rec["per_location"].items():
        print(k, json.dumps(v, default=float)[:600])
    print("pooled", json.dumps(rec["pooled"], default=float)[:800])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
