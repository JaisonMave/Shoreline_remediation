"""V6.2 input-quality audit: how much do model inputs change between 1 m NAIP and the coarser WorldCover/Landsat inputs?

Subcommands
  external LOCATION_ID   Part 1. Recompute edge_loss_v1 / HT-1.0 inputs at the US external map points from NAIP 2021
                         (same year as WorldCover 2021) with the repository's own functions; writes a per-location raw file.
  merge                  Part 1. Merge locations, write external_us_point_inputs.csv, external_us_comparison.csv,
                         trend_comparison.csv.
  part2                  Part 2 (committed data only, no download): Louisiana and Texas comparisons.
  records                Part 3: source_resolution_dates.csv
  finish                 summary.json, SHA256SUMS.txt

Rules obeyed: no Texas imagery is requested (only committed data/external/txy_marsh_v2 INPUT columns are read, 2012 era);
no NWI, OpenStreetMap, CORINE or V6.1 image-check labels are read; missing data are NaN with a reason.
Existing files are never modified; the WorldCover cache of scripts/build_map_points.py is redirected to data/raw/v6_2_input_quality/.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
OUT = ROOT / "results" / "v6_2_input_quality"
RAW = ROOT / "data" / "raw" / "v6_2_input_quality"
POINTS = ROOT / "data" / "external" / "map_points_v6_1_tm" / "points_inputs.csv"
TREND = ROOT / "data" / "external" / "map_points_v6_1_tm_naip" / "naip_trend.csv"
LOCS = ("GB-1.0", "INTL-B120-RAMISLAND", "INTL-FLORIDA-WILDHARBOR")
CELL, RES8, RES16 = 100, 8.0, 16.0
EDGE_LO, EDGE_HI = 0.15, 0.85


# ----------------------------------------------------------------------------- statistics
def agreement(new: pd.Series, cur: pd.Series) -> dict:
    """new - current agreement statistics on pairs where both are finite."""
    m = new.notna() & cur.notna()
    a, b = new[m].astype(float).to_numpy(), cur[m].astype(float).to_numpy()
    n = int(m.sum())
    if n < 3:
        return dict(n=n, bias=np.nan, mae=np.nan, median_abs_diff=np.nan, spearman_r=np.nan, loa_low=np.nan,
                    loa_high=np.nan, sd_diff=np.nan, mean_new=np.nan, mean_current=np.nan)
    d = a - b
    rho = stats.spearmanr(a, b).statistic if (np.ptp(a) > 0 and np.ptp(b) > 0) else np.nan
    sd = float(d.std(ddof=1))
    return dict(n=n, bias=float(d.mean()), mae=float(np.abs(d).mean()), median_abs_diff=float(np.median(np.abs(d))),
                spearman_r=float(rho), loa_low=float(d.mean() - 1.96 * sd), loa_high=float(d.mean() + 1.96 * sd),
                sd_diff=sd, mean_new=float(a.mean()), mean_current=float(b.mean()))


def edge_flip(new: pd.Series, cur: pd.Series) -> dict:
    m = new.notna() & cur.notna()
    ne = new[m].between(EDGE_LO, EDGE_HI)
    ce = cur[m].between(EDGE_LO, EDGE_HI)
    return dict(edge_n=int(m.sum()), edge_status_changed=int((ne != ce).sum()),
                edge_status_changed_share=float((ne != ce).mean()) if m.sum() else np.nan,
                edge_current_share=float(ce.mean()) if m.sum() else np.nan,
                edge_new_share=float(ne.mean()) if m.sum() else np.nan)


# ----------------------------------------------------------------------------- Part 1: external US points
def external(loc_id: str):
    assert loc_id in LOCS, "only the three US external locations are processed"
    import planetary_computer as pc
    import rasterio
    import build_map_points as BM
    import build_map_points_naip as BN
    import run_txy_edge_v2 as TXY
    from rasterio.transform import from_origin

    t_start = time.time()
    RAW.mkdir(parents=True, exist_ok=True)
    BM.RAW = RAW                                   # redirect the repository's WorldCover cache (no write outside RAW)
    pts = pd.read_csv(POINTS)
    pts = pts[pts.location_id == loc_id].reset_index(drop=True)
    loc = BM.LOCATIONS[loc_id]
    cat = BM.catalog()
    crs, centre, x0, y1, n16 = BM.grid(loc)
    n8 = 2 * n16
    t8, t16 = from_origin(x0, y1, RES8, RES8), from_origin(x0, y1, RES16, RES16)
    assert pts.crs.iloc[0] == crs

    # current (WorldCover 2021) inputs reproduced with the repository code: sanity check of this pipeline
    cls, wc16, _, _, _, _ = BM.worldcover(loc_id, loc, cat)
    wc_cl = TXY.cell_land_fraction(pts, wc16, t16)
    wc_ex = TXY.exposure_features(pts, wc16, t16)
    repro = dict(
        land_fraction_max_abs_diff=float(np.nanmax(np.abs(wc_cl.land_fraction_2012.values - pts.land_fraction_wc2021.values))),
        water_1km_max_abs_diff=float(np.nanmax(np.abs(wc_ex.water_1km_t0.values - pts.water_1km_t0.values))),
        water_250m_max_abs_diff=float(np.nanmax(np.abs(wc_ex.water_250m_t0.values - pts.water_250m_t0.values))),
        fetch_max_abs_diff=float(np.nanmax(np.abs(wc_ex.fetch_mean_m.values - pts.fetch_mean_m.values))))
    print(loc_id, "WorldCover reproduction", repro, flush=True)

    # NAIP tiles (years of build_map_points_naip.YEARS) over the whole 11 km-margin grid
    from pyproj import Transformer
    tr = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    xs = [x0, x0 + n16 * RES16]
    ys = [y1 - n16 * RES16, y1]
    lons, lats = tr.transform([xs[0], xs[1], xs[0], xs[1]], [ys[0], ys[0], ys[1], ys[1]])
    box = pd.DataFrame({"lon": lons, "lat": lats})
    tiles = BN.calibrate(BN.tiles_for(box, crs, cat), crs)
    tiles.drop(columns=["geometry_utm", "href", "coef"]).assign(location_id=loc_id).to_csv(RAW / f"tiles_{loc_id}.csv", index=False)
    print(loc_id, "tiles", tiles.groupby(["state", "year"]).size().to_dict(), "usable",
          tiles.groupby(["state", "year"]).usable.sum().to_dict(), flush=True)

    # 8 m NAIP 2021 land map mosaic on the WorldCover 8 m grid (first valid tile wins, as in the repository)
    land8 = np.full((n8, n8), np.nan, dtype="float32")
    dayidx = np.full((n8, n8), -1, dtype="int16")
    dates = []
    B = tiles[(tiles.epoch == "B") & tiles.usable].sort_values(["date", "item_id"])
    for tile in B.itertuples():
        bx0, by0, bx1, by1 = tile.geometry_utm.bounds
        c0, c1 = max(0, int(np.floor((bx0 - x0) / RES8))), min(n8, int(np.ceil((bx1 - x0) / RES8)))
        r0, r1 = max(0, int(np.floor((y1 - by1) / RES8))), min(n8, int(np.ceil((y1 - by0) / RES8)))
        if c1 <= c0 or r1 <= r0:
            continue
        sub_t = from_origin(x0 + c0 * RES8, y1 - r0 * RES8, RES8, RES8)
        bands = BN.read_on_grid(pc.sign(tile.href), crs, sub_t, c1 - c0, r1 - r0)
        lv = BN.classify(bands, tile)
        win = land8[r0:r1, c0:c1]
        put = np.isfinite(lv) & np.isnan(win)
        win[put] = lv[put]
        if tile.date not in dates:
            dates.append(tile.date)
        dayidx[r0:r1, c0:c1][put] = dates.index(tile.date)
        print(f"  {loc_id} tile {tile.item_id} {tile.date} filled {int(put.sum())}", flush=True)
    blocks = land8.reshape(n16, 2, n16, 2)
    nvalid = np.isfinite(blocks).sum(axis=(1, 3))
    with np.errstate(all="ignore"):
        land16 = np.nanmean(blocks, axis=(1, 3)).astype("float32")
    land16[nvalid < 2] = np.nan                    # at least two of four 8 m pixels classified
    np.savez_compressed(RAW / f"naip8_{loc_id}.npz", land16=land16, dates=np.array(dates))

    # inputs: primary = NaN where NAIP missing (existing functions: water shares exclude NaN; fetch rays treat NaN as water)
    cl = TXY.cell_land_fraction(pts, land16, t16)
    ex = TXY.exposure_features(pts, land16, t16)
    # sensitivity: NAIP gaps filled as open water (the way the WorldCover build treats missing tiles)
    filled = np.where(np.isfinite(land16), land16, 0.0).astype("float32")
    ex_w = TXY.exposure_features(pts, filled, t16)
    cl_w = TXY.cell_land_fraction(pts, filled, t16)

    # coverage diagnostics: share of valid NAIP pixels in the 250 m disk, 1 km disk and along the 16 fetch rays (10 km)
    h, w = land16.shape
    valid = np.isfinite(land16)
    cx = ((pts.ix * CELL + CELL / 2 - x0) / RES16).astype(int).clip(0, w - 1).values
    cy = ((y1 - (pts.iy * CELL + CELL / 2)) / RES16).astype(int).clip(0, h - 1).values

    def disk_cov(radius_m):
        r = int(radius_m / RES16)
        yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
        d = xx * xx + yy * yy <= r * r
        out = []
        for row, col in zip(cy, cx):
            rr, cc = row + yy, col + xx
            ins = d & (rr >= 0) & (rr < h) & (cc >= 0) & (cc < w)
            v = valid[np.clip(rr, 0, h - 1), np.clip(cc, 0, w - 1)]
            out.append(float((v & ins).sum() / d.sum()))
        return np.array(out)
    steps = np.arange(1, int(10000 / RES16) + 1)
    ray = np.zeros(len(pts))
    for ang in np.deg2rad(np.arange(0, 360, 22.5)):
        px = np.rint(cx[:, None] + steps[None, :] * np.cos(ang)).astype(int)
        py = np.rint(cy[:, None] - steps[None, :] * np.sin(ang)).astype(int)
        ins = (px >= 0) & (px < w) & (py >= 0) & (py < h)
        v = np.zeros(px.shape, bool)
        v[ins] = valid[py[ins], px[ins]]
        ray += v.mean(axis=1) / 16
    # WorldCover has no gaps inside its grid; the flight date of the NAIP pixel under the cell centre
    ci = np.clip(((pts.ix * CELL + CELL / 2 - x0) / RES8).astype(int), 0, n8 - 1)
    ri = np.clip(((y1 - (pts.iy * CELL + CELL / 2)) / RES8).astype(int), 0, n8 - 1)
    di = dayidx[ri.values, ci.values]
    cell_date = [dates[i] if i >= 0 else None for i in di]

    df = pd.DataFrame({
        "point_id": pts.point_id, "location_id": loc_id, "cell_id": pts.cell_id, "habitat": pts.habitat,
        "marsh_edge": pts.marsh_edge,
        "naip_flight_date_cell_centre": cell_date,
        "land_fraction_current_wc2021": pts.land_fraction_wc2021,
        "land_fraction_naip2021_8m16m": cl.land_fraction_2012.values,
        "land_fraction_naip_valid_share": cl.land_valid_fraction_2012.values,
        "water_250m_current_wc2021": pts.water_250m_t0, "water_250m_naip2021": ex.water_250m_t0.values,
        "water_1km_current_wc2021": pts.water_1km_t0, "water_1km_naip2021": ex.water_1km_t0.values,
        "fetch_mean_m_current_wc2021": pts.fetch_mean_m, "fetch_mean_m_naip2021": ex.fetch_mean_m.values,
        "naip_valid_share_250m_disk": disk_cov(250), "naip_valid_share_1km_disk": disk_cov(1000),
        "naip_valid_share_fetch_rays_10km": ray,
        "land_fraction_naip2021_gapwater": cl_w.land_fraction_2012.values,
        "water_250m_naip2021_gapwater": ex_w.water_250m_t0.values,
        "water_1km_naip2021_gapwater": ex_w.water_1km_t0.values,
        "fetch_mean_m_naip2021_gapwater": ex_w.fetch_mean_m.values,
    })
    df["note"] = np.where(df.land_fraction_naip2021_8m16m.isna(),
                          "land fraction missing: NAIP valid share of the 100 m cell below 0.90 (no usable 2021 tile or tile dropped by the drift check)", "")
    df.to_csv(RAW / f"point_inputs_{loc_id}.csv", index=False)
    meta = dict(location_id=loc_id, wc_reproduction=repro, naip_dates=sorted(dates), n_tiles_B_usable=int(len(B)),
                n_tiles_B_total=int((tiles.epoch == "B").sum()), n_tiles_B_dropped=int(((tiles.epoch == "B") & ~tiles.usable).sum()),
                grid_valid_share_naip16=float(valid.mean()), seconds=round(time.time() - t_start, 1),
                naip_read_resolution_m=RES8, aggregation="mean of 2x2 8 m pixels (needs >=2 valid) -> 16 m")
    (RAW / f"meta_{loc_id}.json").write_text(json.dumps(meta, indent=1))
    print(loc_id, "done", meta, flush=True)


def merge():
    df = pd.concat([pd.read_csv(RAW / f"point_inputs_{k}.csv") for k in LOCS if (RAW / f"point_inputs_{k}.csv").exists()])
    tr = pd.read_csv(TREND)[["point_id", "land_fraction_B_naip", "valid_B", "flight_date_B", "pre_rate_naip", "pre_rate_landsat",
                             "land_fraction_A_naip", "naip_year_A", "naip_year_B", "flight_date_A", "state"]]
    df = df.merge(tr[["point_id", "land_fraction_B_naip", "flight_date_B"]].rename(
        columns={"land_fraction_B_naip": "land_fraction_naip2021_2m_committed", "flight_date_B": "naip_flight_date_2021_committed_trend"}),
        on="point_id", how="left")
    df.round(6).to_csv(OUT / "external_us_point_inputs.csv", index=False)

    rows = []
    pairs = [("land_fraction", "land_fraction_current_wc2021", "land_fraction_naip2021_8m16m", "fraction"),
             ("water_250m", "water_250m_current_wc2021", "water_250m_naip2021", "fraction"),
             ("water_1km", "water_1km_current_wc2021", "water_1km_naip2021", "fraction"),
             ("fetch_mean_m", "fetch_mean_m_current_wc2021", "fetch_mean_m_naip2021", "m"),
             ("land_fraction [sens: NAIP gaps as water]", "land_fraction_current_wc2021", "land_fraction_naip2021_gapwater", "fraction"),
             ("water_250m [sens: NAIP gaps as water]", "water_250m_current_wc2021", "water_250m_naip2021_gapwater", "fraction"),
             ("water_1km [sens: NAIP gaps as water]", "water_1km_current_wc2021", "water_1km_naip2021_gapwater", "fraction"),
             ("fetch_mean_m [sens: NAIP gaps as water]", "fetch_mean_m_current_wc2021", "fetch_mean_m_naip2021_gapwater", "m"),
             ("land_fraction [sens: NAIP 2 m cell, committed trend build]", "land_fraction_current_wc2021", "land_fraction_naip2021_2m_committed", "fraction")]
    subsets = {"all points": lambda d: d, "marsh-edge points": lambda d: d[d.marsh_edge],
               "fully covered (disk 1 km and rays >=0.90 valid)": lambda d: d[(d.naip_valid_share_1km_disk >= 0.9) & (d.naip_valid_share_fetch_rays_10km >= 0.9)]}
    for loc, sub in list(df.groupby("location_id")) + [("ALL THREE", df)]:
        for sname, f in subsets.items():
            s = f(sub)
            for name, cur, new, unit in pairs:
                r = dict(location_id=loc, subset=sname, input=name, unit=unit, difference="NAIP - current (WorldCover 2021)")
                r.update(agreement(s[new], s[cur]))
                if name.startswith("land_fraction"):
                    r.update(edge_flip(s[new], s[cur]))
                r["n_points_in_subset"] = int(len(s))
                r["mean_valid_share_1km_disk"] = float(s.naip_valid_share_1km_disk.mean()) if len(s) else np.nan
                r["mean_valid_share_fetch_rays"] = float(s.naip_valid_share_fetch_rays_10km.mean()) if len(s) else np.nan
                rows.append(r)
    pd.DataFrame(rows).round(5).to_csv(OUT / "external_us_comparison.csv", index=False)

    # trend: committed NAIP 2014->2021 vs Landsat 8 (not recomputed)
    t = pd.read_csv(TREND).merge(pd.read_csv(POINTS)[["point_id", "marsh_edge"]], on="point_id", how="left")
    t["land_fraction_change_naip"] = t.land_fraction_A_naip - t.land_fraction_B_naip
    rows = []
    for loc, sub in list(t.groupby("location_id")) + [("ALL THREE", t)]:
        for sname, s in (("all points", sub), ("marsh-edge points", sub[sub.marsh_edge == True])):  # noqa: E712
            r = dict(location_id=loc, subset=sname, input="pre_rate (m/yr, retreat > 0)", difference="NAIP - Landsat 8")
            r.update(agreement(s.pre_rate_naip, s.pre_rate_landsat))
            m = s.pre_rate_naip.notna() & s.pre_rate_landsat.notna()
            r["same_sign_share"] = float((np.sign(s.pre_rate_naip[m]) == np.sign(s.pre_rate_landsat[m])).mean()) if m.any() else np.nan
            r["n_points_in_subset"] = int(len(s))
            r["naip_years"] = ";".join(sorted({f"{a:g}->{b:g}" for a, b in zip(s.naip_year_A.dropna(), s.naip_year_B.dropna())}))
            r["landsat_epochs"] = "2013-2015 -> 2020-2022 (Landsat 8, Apr-Oct, cloud<30%), midpoints 2014.0 and 2021.0, interval 7 yr"
            rows.append(r)
    pd.DataFrame(rows).round(5).to_csv(OUT / "trend_comparison.csv", index=False)
    print("merged", len(df))


# ----------------------------------------------------------------------------- Part 2: committed data only
def part2():
    D = ROOT / "data" / "external"
    rows = []
    # (a) Louisiana
    p1 = D / "p1"
    ls1 = pd.read_csv(p1 / "landsat_cell_fraction.csv")
    naip = pd.read_csv(D / "naip_edge" / "cell_land_by_year.csv")
    la = []
    for basin in ("barataria", "breton", "terrebonne"):
        lsb = pd.read_csv(D / "p2" / basin / "landsat_cell_fraction.csv").assign(src="p2/" + basin)
        nb = pd.read_csv(D / "p2" / basin / "cell_land_by_year.csv").assign(src="p2/" + basin)
        la.append((lsb, nb))
    pairs = {  # (NAIP year, Landsat epoch, label)
        ("2010", "B"): "NAIP 2010 (Jul-Aug 2010 flight) vs Landsat 5 epoch B (2007-2009; endmembers calibrated on NAIP 2010, so not independent)",
        ("2015", "C"): "NAIP 2015 vs Landsat 8 epoch C (2014-2016; endmembers calibrated on NAIP 2010, not on 2015)",
        ("2013", "C"): "NAIP 2013 vs Landsat 8 epoch C (2014-2016; 1-3 yr offset)",
    }
    for (ny, le), label in pairs.items():
        frames = []
        sets = [(ls1, naip, "p1+naip_edge")] + [(a, b, a.src.iloc[0]) for a, b in la]
        for ls, nn, src in sets:
            a = ls[ls.epoch == le][["cell", "land_fraction", "valid_fraction"]].rename(
                columns={"land_fraction": "landsat", "valid_fraction": "landsat_valid"})
            b = nn[nn.year == int(ny)][["cell", "land_fraction", "valid_fraction"]].rename(
                columns={"land_fraction": "naip", "valid_fraction": "naip_valid"})
            m = a.merge(b, on="cell")
            if len(m):
                frames.append(m.assign(src=src))
        if not frames:
            rows.append(dict(region="Louisiana", comparison=label, note="no comparable pair in committed data"))
            continue
        d = pd.concat(frames).drop_duplicates("cell")      # p2 basins overlap the p1 cells; keep one record per cell
        d = d[(d.landsat_valid >= 0.9) & (d.naip_valid >= 0.9)]
        for sname, s in (("all cells", d), ("NAIP land fraction within 0.15-0.85", d[d.naip.between(EDGE_LO, EDGE_HI)])):
            r = dict(region="Louisiana (ESI 10A salt-marsh cells)", input="land_fraction (100 m cell)", comparison=label,
                     subset=sname, difference="Landsat - NAIP (reference = NAIP 1-2 m)")
            r.update(agreement(s.landsat, s.naip))
            r.update(edge_flip(s.landsat, s.naip))
            rows.append(r)
    la_pairs = pd.DataFrame(rows)
    # inputs with no Landsat counterpart
    la_note = ("Not comparable: water_250m, water_1km and fetch_mean_m exist only from the NAIP 2010 16 m map (data/external/p1/exposure.csv, "
               "naip_edge/cells_10A.csv); no Landsat-derived exposure inputs exist in committed data. pre_rate is Landsat-only (epochs A->B, "
               "1999-2008); the first NAIP epoch is 2010, so no NAIP pre-spill rate exists, and a NAIP 2010->2015 rate is the 2010-2015 outcome, "
               "which this audit must not use.")
    # (b) Texas (inputs only; 2012-era; committed files only)
    T = D / "txy_marsh_v2"
    nf = pd.read_csv(T / "naip_2012_features.csv")
    lf = pd.read_csv(T / "landsat_prespill_features.csv")
    pf = pd.read_csv(T / "prefeatures.csv", usecols=["cell_id", "prefeature_eligible"])
    d = nf[["cell_id", "land_fraction_2012", "land_valid_fraction_2012"]].merge(
        lf[["cell_id", "land_fraction_A", "valid_fraction_A", "land_fraction_B", "valid_fraction_B"]], on="cell_id").merge(pf, on="cell_id")
    trows = []
    for sname, s in (("all cells with valid land fraction", d), ("prefeature_eligible = True (gate keeps |NAIP2012 - Landsat B| <= 0.4)", d[d.prefeature_eligible == True])):  # noqa: E712
        for le, lab in (("B", "Landsat 5 epoch B (2009-2011) vs NAIP 2012 (22 May-1 Jun 2012)"), ("A", "Landsat 5 epoch A (2000-2002) vs NAIP 2012 (11-yr offset, informational only)")):
            ss = s[(s.land_valid_fraction_2012 >= .9) & (s[f"valid_fraction_{le}"] >= .9)]
            r = dict(region="Texas Upper Coast TXY 10A cells (2012-era inputs only)", input="land_fraction (100 m cell)", comparison=lab,
                     subset=sname, difference="Landsat - NAIP (reference = NAIP)")
            r.update(agreement(ss[f"land_fraction_{le}"], ss.land_fraction_2012))
            r.update(edge_flip(ss[f"land_fraction_{le}"], ss.land_fraction_2012))
            trows.append(r)
    tx = pd.DataFrame(trows)
    tx_note = ("Not comparable for the other inputs: water_250m, water_1km, fetch_mean_m exist only from NAIP 2012 (no Landsat-derived exposure); "
               "pre_rate is Landsat-only (A 2000-2002 -> B 2009-2011) and the sealed rule forbids any NAIP imagery after 2018 and no pre-2012 NAIP "
               "was requested for this audit, so no NAIP trend exists. Landsat endmembers were calibrated on the NAIP 2012 map (not independent). "
               "No outcome or rate column was read.")
    la_pairs.round(5).to_csv(OUT / "louisiana_comparison.csv", index=False)
    (OUT / "louisiana_not_comparable.txt").write_text(la_note + "\n")
    tx.round(5).to_csv(OUT / "texas_comparison.csv", index=False)
    (OUT / "texas_not_comparable.txt").write_text(tx_note + "\n")
    print(la_pairs.drop(columns=["comparison"], errors="ignore").to_string())
    print(tx.drop(columns=["comparison"]).to_string())


def sha():
    names = sorted(p.name for p in OUT.iterdir() if p.is_file() and p.name != "SHA256SUMS.txt")
    (OUT / "SHA256SUMS.txt").write_text("".join(f"{hashlib.sha256((OUT / n).read_bytes()).hexdigest()}  {n}\n" for n in names))


def records():
    na = "not applicable"
    R = []
    def add(**k): R.append(k)
    c = dict(tidal_stage_control="none: acquisition date/time is not matched to tide; no water-level data used")
    for loc, ds in (("GB-1.0 Grand Bay (MS/AL)", "MS 2014-10-15/16 -> 2021-11-13/14; AL 2013-08-05 -> 2021-11-13 (committed trend build); this audit's 2021 map: 2021-11-13, 2021-11-14, 2021-11-19"),
                    ("INTL-B120-RAMISLAND (MA)", "2014-07-18 -> 2021-08-26/2021-09-04 (this audit's 2021 map: 2021-08-26, 2021-09-04)"),
                    ("INTL-FLORIDA-WILDHARBOR (MA)", "2014-07-18 -> 2021-09-04")):
        add(region=loc, input="land_fraction, water_250m, water_1km, fetch_mean_m (current)", sensor="ESA WorldCover 2021 v200 (Sentinel-1/2 based classification)",
            native_pixel_m=10, aggregated_to="8 m class grid (nearest) -> 16 m land fraction (mean of 2x2); cell fraction = 10x10 samples of 16 m map per 100 m cell",
            acquisition="reference year 2021 (composite of 2020-2021 imagery; no per-pixel date)", season="not controlled (annual composite)",
            tidal_stage_control="none (water class 80 is permanent water in the composite)", cloud_handling="product-level (ESA compositing); not re-done",
            missing_data="missing tile = class 0 = open sea (water); no NaN inside the grid", source_script="scripts/build_map_points.py")
        add(region=loc, input="land_fraction, water_250m, water_1km, fetch_mean_m (NAIP, this audit)", sensor="USDA NAIP 4-band (R,G,B,NIR) aerial imagery via Planetary Computer",
            native_pixel_m="0.6 (MS, AL, MA 2021) ; 1.0 for some earlier years", aggregated_to="read at 8 m through COG overview (nominal 4.8 m overview, area-averaged) -> 2x2 mean -> 16 m; same cell/exposure functions as WorldCover",
            acquisition=ds, season="leaf-on flight windows: Jul-Nov depending on state/year (Nov 2021 in MS/AL, Sep 2021 in MA)",
            tidal_stage_control="none", cloud_handling="none needed (NAIP is cloud-free by contract); no cloud mask; haze/turbidity absorbed by per-tile classifier",
            missing_data="NaN where no tile or tile dropped by the 0.10 land-share drift check; cell fraction needs >=90% valid 16 m pixels; water shares exclude NaN; fetch rays treat NaN as water (existing function) and the valid ray share is recorded",
            source_script="scripts/input_quality_v6_2.py using scripts/build_map_points_naip.py, scripts/naip_edge_extract.py, scripts/run_txy_edge_v2.py")
        add(region=loc, input="pre_rate (Landsat 8)", sensor="Landsat 8 OLI C2 L2 SWIR1", native_pixel_m=30, aggregated_to="100 m cell (10x10 samples of the 30 m median map)",
            acquisition="epoch A 2013-04-01..2015-10-31 and epoch B 2020-04-01..2022-10-31 (scene counts in data/external/map_points_v6_1_tm/landsat_scene_inventory.csv)",
            season="April-October", tidal_stage_control="none", cloud_handling="eo:cloud_cover<30 per scene; QA_PIXEL cloud/shadow/snow mask; at most 30 clearest scenes; per-pixel median needs >=5 clear scenes; cell needs >=90% valid",
            missing_data="NaN", source_script="scripts/build_map_points.py")
        add(region=loc, input="pre_rate (NAIP, committed, not recomputed)", sensor="NAIP 4-band", native_pixel_m="0.6-1.0", aggregated_to="2 m grid -> 100 m cell",
            acquisition=ds, season="leaf-on, differs between epochs (e.g. Oct 2014 vs Nov 2021 in MS)", tidal_stage_control="none", cloud_handling="none (NAIP)",
            missing_data="NaN if valid share < 0.90 or tile dropped by drift check; year-B classifier trained on year-A interiors", source_script="scripts/build_map_points_naip.py")
    add(region="Louisiana (ESI 10A, Barataria/Terrebonne/Breton)", input="land_fraction, water_250m, water_1km, fetch_mean_m", sensor="NAIP 4-band (2010; 2013, 2015, 2017 later years)", native_pixel_m="1.0 (2010; 2013-2017 1.0 and 0.6)",
        aggregated_to="2 m grid -> 100 m cell; exposure from 16 m map (2010)", acquisition="2010-05-10..2010-07-31; 2013-09-27..2013-10-07; 2015-04-30..2015-05-03; 2017-09-08..2017-09-12",
        season="varies by year (2010 summer, 2013 autumn, 2015 spring, 2017 autumn)", tidal_stage_control="none", cloud_handling="none (NAIP); 2013-2017 tile-years whose land share moved >0.10 from 2010 dropped",
        missing_data="NaN; cell needs valid fraction recorded", source_script="scripts/naip_edge_extract.py")
    add(region="Louisiana (ESI 10A)", input="land_fraction and pre_rate (Landsat)", sensor="Landsat 5 TM (epochs A, B) and Landsat 8 OLI (epoch C) C2 L2 SWIR1", native_pixel_m=30,
        aggregated_to="100 m cell via 10 m nearest warp", acquisition="A 1998-04-22..2000-10-27; B 2007-04-06..2009-10-29; C 2014-04-09..2016-10-23 (scenes with endmembers, data/external/p1/scene_endmembers.csv)",
        season="April-October", tidal_stage_control="none", cloud_handling="eo:cloud_cover<30; QA_PIXEL mask; per-pixel median needs >=5 clear scenes; cell needs >=90% valid; endmembers from NAIP-2010 interior land/water >60 m from edge",
        missing_data="NaN", source_script="scripts/landsat_edge_fraction.py")
    add(region="Texas Upper Coast TXY (2012-era inputs only)", input="land_fraction_2012, water_250m, water_1km, fetch_mean_m", sensor="NAIP 4-band 2012", native_pixel_m=1.0,
        aggregated_to="16 m land map (Otsu per tile) -> 100 m cell", acquisition="2012-05-22..2012-06-01 (54 tiles)", season="late May / early June (leaf-on)",
        tidal_stage_control="none", cloud_handling="none (NAIP)", missing_data="NaN; valid fraction recorded; rays leaving the mosaic count as open water", source_script="scripts/run_txy_edge_v2.py")
    add(region="Texas Upper Coast TXY (2012-era inputs only)", input="land_fraction_A, land_fraction_B, pre_rate (Landsat)", sensor="Landsat 5 TM C2 L2 SWIR1", native_pixel_m=30, aggregated_to="100 m cell",
        acquisition="A 2000-2002; B 2009-2011 (scene dates in data/external/txy_marsh_v2/landsat_prespill_scene_inventory.csv)", season="April-October", tidal_stage_control="none",
        cloud_handling="eo:cloud_cover<30; QA_PIXEL; per-pixel median needs >=5 clear scenes; endmembers from 2012 NAIP interiors", missing_data="NaN", source_script="scripts/run_txy_edge_v2.py")
    pd.DataFrame(R).to_csv(OUT / "source_resolution_dates.csv", index=False)
    print("records", len(R))


def summary():
    S = {"part1_meta": {k: json.loads((RAW / f"meta_{k}.json").read_text()) for k in LOCS}}
    for name in ("external_us_comparison", "trend_comparison", "louisiana_comparison", "texas_comparison"):
        d = pd.read_csv(OUT / f"{name}.csv")
        if name == "external_us_comparison":
            d = d[(d.subset == "all points") & ~d.input.str.contains("sens")]
        S[name] = json.loads(d.drop(columns=[c for c in ("comparison",) if c in d]).to_json(orient="records"))
    S["generated"] = time.strftime("%Y-%m-%d")
    (OUT / "summary.json").write_text(json.dumps(S, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["external", "merge", "part2", "records", "summary", "sha"])
    ap.add_argument("loc", nargs="?")
    a = ap.parse_args()
    {"external": lambda: external(a.loc), "merge": merge, "part2": part2, "records": records, "summary": summary, "sha": sha}[a.cmd]()
