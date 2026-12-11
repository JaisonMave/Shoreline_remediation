"""V8.3 X-PM4 (pre-registered D18): the coupled mechanistic marsh simulator with physically consistent, local inputs and parameters.

NOTHING IS FITTED to any benchmark outcome (D17, D18).  Same simulator, couplings and comparison rows as X-PM1 (erosion) and X-PM3
(vegetation, B-BENCH, C-BENCH).  PM-L = the frozen X-PM1/X-PM3 configuration (reproduced here and asserted equal to the saved files).
PM-L2 = all changes together.  Each change is also run alone on top of PM-L (descriptive one-at-a-time attribution).

Changes (definitions are written to summary.json BEFORE any comparison; see DEVIATIONS and
data/external/v8_3_pm4_inputs/SOURCE.md):
  ELEV   land-only platform elevation (CoNED pixels that are land in the 2010 NAIP mosaic; median)
  HYD    CRMS relative depth from the site's own year-t observed hydrology (wlm_gs_mean; flood_gs_pct inversion as alternative)
  GATE   tide-gated onshore wave power (Marani et al. 2011 definition, CO-OPS hourly water level + CO-OPS hourly wind + fetch)
  MEM    ONE shared MEM parameterisation for erosion and vegetation (S.apply_shared_mem)
  LOC-*  local verified parameters from data/external/v8_3_pm4_params/parameters.csv (frozen sha256), applied by groups
Usage: OMP_NUM_THREADS=1 python validation/v8_3_x_pm4.py [--dev]     Outputs: results/v8_3_experiments/x_pm4/ (--dev: scratch dir).
No Texas data, EVTHD or Refugio.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT, ROOT / "src", ROOT / "validation", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
from shoreline_remediation import v8_3_marsh_simulator as S  # noqa: E402
import v8_3_x_pm1 as X1  # noqa: E402
import v8_3_x_pm2 as X2  # noqa: E402
import v8_3_x_pm3 as X3  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "x_pm4"
IN4 = ROOT / "data" / "external" / "v8_3_pm4_inputs"
PAR4_SHA = "ff883cb465a2eb96da0f415ee9a65070ef0a67460bf9c58dcb27ff93d36a44cc"
PM_L2_DEF = ("PM-L2 = ELEV (land-only elevation) + MEM (shared Alizad MEM) + ERO-CPRA (CPRA 2017 pooled R = a + b P with the un-gated "
             "Young-Verhagen power) + SED + DOSE for erosion; HYD (fallback ELEV) + VEG-ICM + SED for vegetation; PAH + DOSE + SED for B-BENCH/C-BENCH. "
             "GATE is NOT part of PM-L2 because the chosen erosion law is defined with un-gated P (see DEVIATIONS D11).")
PAR4 = ROOT / "data" / "external" / "v8_3_pm4_params" / "parameters.csv"
EXP = ROOT / "results" / "v8_3_experiments"
N_BOOT, SEED = 2000, 0
MEM_KEYS = ("mem_a", "mem_b", "mem_c", "mem_Bmax", "mem_D_zero_biomass_high", "regrowth_rate_logistic_spartina_alterniflora")
WINDOW_OF = {"LANDSAT": "w2010_2014", "HIST": "w2010_2014"}      # all other erosion datasets: w2010_2025
VAL_ALPHA0 = {"barataria": 0.364, "breton": 0.364, "terrebonne": 0.539, "_other": (0.364 + 0.539) / 2}   # filled/overwritten from the table
EROSION_DATASETS = ("PBENCH", "LT", "T3cell", "T3km", "EXTRA", "LANDSAT", "HIST")

DEVIATIONS = [
    "D1 (no fitting; D17/D18): no parameter, threshold or definition below is chosen by looking at a benchmark score.  PM-L is the "
    "frozen X-PM1 (erosion) and X-PM3 (vegetation, B-BENCH, C-BENCH) configuration; its numbers are reproduced here and asserted equal "
    "to the saved files.  Trained comparators are loaded from saved held-out predictions (context only).",
    "D2 ELEV (land-only platform elevation): z = median of the CoNED NGOM2 1 m pixels (NAVD88) of the 100 m x 100 m window that are LAND in "
    "the 2010 NAIP 16 m land/water mosaic (land = mosaic value >= 0.5; mosaic-unknown pixels excluded).  Used where >= 100 valid land "
    "pixels exist (1% of the window); otherwise the PM-L proxy (CoNED p90 for erosion cells, CoNED window median for CRMS sites) is used and "
    "the row is flagged (coverage reported).  CoNED remains a mixed-epoch (2002-2020) lidar composite, biased high under dense marsh "
    "vegetation (decimetres, uncorrected), and the 1 m window is registered to the mosaic by metre offsets from the cell centre (the 1-2 m "
    "datum difference is ignored).",
    "D3 HYD (CRMS relative depth from observed hydrology): for each X-B2 pair the site's own year-t growing-season mean water level relative "
    "to the marsh surface (wlm_gs_mean, m, positive = above the marsh surface; Dristi CRMS hydrographic derivative) gives the platform depth "
    "below MHW D = wlm_gs_mean + TR/2 (MSL is wlm above the platform, MHW = MSL + TR/2; TR = IDW mean tidal range of the existing X-B2 "
    "environment table).  If wlm is missing, the flooding-duration inversion D = (TR/2)(1 - cos(pi p)), p = flood_gs_pct/100 (sinusoidal "
    "tide, the simulator's own flood_stats inverted) is used; if both are missing, the ELEV value, then the PM-L proxy; if all fail, the "
    "PM-L no-change rule.  Year t only: no t+1 quantity is read.  The flooding-duration form is also reported on its own (HYDF).",
    "D4 GATE (tide-gated incident wave power, Marani et al. 2011 definition: an hour contributes only while the water level is above the "
    "marsh platform): P_gated = (1/H) sum_h P_onshore(wind class_h, cell) * 1[WL_h > zr], H = hours with BOTH a valid wind record and a valid "
    "water level; P_onshore is the PM-L fetch-limited power (Young & Verhagen 1996, 16 fetch sectors, constant open-water depth 1.5 m, "
    "onshore cos projection) of the hourly NOAA CO-OPS wind class (16 sectors x 0.5 m/s bins) at the cell's wind station (the existing "
    "wind_station column).  WL_h = NOAA CO-OPS verified hourly water level, datum MSL, of the nearest usable gauge among Grand Isle, Port "
    "Fourchon, Eugene Island, Shell Beach, LAWMA Amerada Pass, Pilottown and Pilots Station East (>= 90% valid hours in the window).  "
    "zr = z_land-only - (MHW_navd88 - TR/2) (MSL taken as MHW - TR/2 as elsewhere in the simulator; the gauge MSL is assumed equal to "
    "the cell MSL; tidal epochs are not harmonised).  The wave-generation depth stays constant (1.5 m); it is not made water-level "
    "dependent.  Window: 2010-2025 for all erosion datasets except LANDSAT (1999-2008) and HIST (1985-2009), whose outcome periods precede "
    "the hourly record: they use the earliest 5 available years 2010-2014 (FLAGGED, a stationarity assumption).  PM-L ungated power uses the "
    "2005-2009 wind climatology; the diagnostic variant WIND (same hourly wind 2010-2025, NO gate) separates the effect of the changed wind "
    "period from the effect of the gate.",
    "D5 MEM (one shared parameterisation): S.apply_shared_mem(P, 'alizad') sets the Alizad et al. 2016 relative-depth parabola (a, b, c; "
    "North Inlet SC, the only fully verified set), its Bmax = 1.088 kg m-2, the zero-biomass lower limit Dr = 0.675 as drowning depth, "
    "logistic regrowth r = 1.25 yr-1 (Zengel 2022) and the shared organic accretion share 0.4 for the erosion run too.  This is exactly the "
    "PM-L vegetation/PAH parameterisation, so MEM changes erosion only; for vegetation, B-BENCH and C-BENCH it is identical to PM-L by "
    "construction (stated, not re-run as a different variant).",
    "D6 LOC (local verified parameters): read ONLY from data/external/v8_3_pm4_params/parameters.csv (written by another agent; sha256 "
    "ff883cb465a2eb96da0f415ee9a65070ef0a67460bf9c58dcb27ff93d36a44cc pinned in summary.json before any comparison; never edited here) - "
    "verified values or its labelled assumptions with their ranges; see the 'local_parameter_mapping' block of summary.json for exactly which "
    "table rows were applied to which simulator parameter and which were not applied.",
    "D7 PM-L2 = ELEV + MEM + ERO-CPRA + SED + DOSE (erosion); HYD (fallback ELEV) + VEG-ICM + SED (vegetation); PAH + DOSE + SED (B-BENCH, "
    "C-BENCH).  GATE is not in PM-L2 (D11).  PM-L2-inputs = ELEV + GATE + MEM (erosion) and HYD (vegetation) without LOC.  One-at-a-time "
    "variants apply each change alone on top of PM-L; their dR2 versus PM-L is descriptive attribution, not a test.",
    "D8 Scoring: sklearn R2, RMSE, MAE, bias (pred - obs), scipy Spearman; 90% 2 km-block (erosion), site-cluster (vegetation), study-"
    "cluster (B-BENCH) and station-cluster (C-BENCH) bootstrap with 2000 draws, seed 0, as in X-PM1/X-PM2; an independent recompute from "
    "the saved prediction files is written.  Negative R2 is reported as is.  Gates are unchanged; nothing is promoted.",
    "D9 Rows are exactly those of X-PM1 (7 erosion datasets) and X-PM3 (6,011 X-B2 pairs, 37 B-BENCH units, 69 C-BENCH later intervals).  "
    "B-BENCH and C-BENCH use generic scenario units / station initial conditions, so ELEV, HYD, GATE and MEM cannot change them; only LOC "
    "can.",
    "D11 (erosion law, fixed before comparison, on physical and definition grounds, not on scores): three local laws exist and each is valid "
    "only with its own wave-power definition.  PM-L2 uses the CPRA 2017 coast-wide regression R = a + b P with a, b the n-weighted pool of "
    "the four marsh classes (saline 579, brackish 344, intermediate 76, fresh 64; no marsh-type map exists for the cells) and P = the "
    "un-gated annual-mean fetch-limited Young-Verhagen onshore power (the PM-L 'e2' column, 1.5 m depth, 2005-2009 wind).  Reasons: (i) its "
    "P definition (annual un-gated Young-Verhagen) is the one our un-gated power implements; (ii) it is the only law derived coast-wide, "
    "across classes and basins; (iii) Valentine 2021 needs P at 0.8 m depth with basin- and class-specific alpha0 calibrated to a "
    "probabilistic-cell overlap metric (saline class would have to be assumed for every cell) and (iv) Everett 2019 is one bay (Terrebonne) "
    "with P = rho g Hs^2 Cg/8 inside an MLW-Hs..MHW+Hs window, which our water-above-platform gate does not reproduce.  Because the CPRA P is "
    "un-gated, GATE is not in PM-L2 (pairing a gated P with an un-gated-P coefficient would be a definition mismatch); the erodibility "
    "multiplier (vegetation coupling) is kept on top of the law.  The intercept (about 2.3 m/yr) acts at every cell including zero power.  "
    "Valentine (alpha0 saline, 0.8 m, un-gated, hourly 2010-2025 wind; saline assumed for all cells; extra basins use the mean of the two "
    "basins) and Everett (R = 1.58 + 0.0767 x 2 P_gated; 1.58 is the derived value of the table SOURCE.md) are reported as one-at-a-time "
    "variants and as PM-L2 alternatives.  OVERLAP: erosion results using these coefficients are 'coefficient derived from overlapping-region "
    "2004-2012 retreat' (Barataria and Terrebonne are inside the derivation region); Breton and the three extra basins (Pontchartrain, "
    "Teche-Vermilion, Mermentau) are the least-overlapping checks and are in erosion_per_basin.csv.",
    "D12 (vegetation overlap): every vegetation result that uses the CPRA ICM depth limit (LOC-VEG-ICM, PM-L2) is 'parameter derived from "
    "overlapping CRMS data (2010-2017)' (the limit was derived from CRMS station-years 2010-2017, which overlap the X-B2 validation pairs).  "
    "Vegetation scores are reported separately for pairs with t+1 >= 2018 (no overlap) and t+1 <= 2017 (veg_xb2_split_by_t1_2017.csv).  The "
    "limit is applied as a boundary only: equilibrium biomass = 0 where the site's own year-t growing-season mean water level relative to the "
    "marsh surface >= DL(S) = mu + 2.576 sigma with S = growing-season mean salinity (the report uses annual means); the Alizad shape inside "
    "is kept.  No Louisiana parabola exists, so the North Inlet MEM remains.  Not applied: Stagg 2016 NAPP, Tobias-Nyman S. patens pots.",
    "D13 (PAH): the hopane-normalised biodegradation rate 1.0 yr-1 (range 0.3-3.0) is a LABELLED ASSUMPTION (not verified); it replaces the "
    "all-process Mahmoudi/Turner rates in B-BENCH and C-BENCH, with burial dilution kept separate (accretion / mixing depth).",
    "D14 (dose): SCAT-class peak reductions Heavy 0.88, Moderate 0.30, Light 0.10, Very_Light 0.03, Trace 0 (Moderate and lighter are "
    "labelled assumptions); toxicity factor = 1 - reduction x C/C_ref relaxes as the oil decays.  B-BENCH 'oiled_all' uses 0.20 (table row "
    "zengel2022_all_oiled_min_max_reduction_range, the minimum), C-BENCH heavy/moderate use the class values.  CRMS pairs carry no oil, so the "
    "dose is inert there.  SED: SSC 17.2 mg/L (Wang 1993, one site), dry bulk density 270 kg m-3 (Valentine 2021 saline; marsh class assumed), "
    "settling velocity unchanged (assumption).",
    "D10 Mermentau RSLR uses the Sabine Pass gauge (as in X-PM1 D7); extra basins use wind from the Grand Isle station (as in X-LT6); no "
    "Texas outcome data (TXY), EVTHD or Refugio data were read.",
]


# ------------------------------------------------------------------ metrics
def stats(y, p) -> dict:
    y, p = np.asarray(y, float), np.asarray(p, float)
    return {"n": int(len(y)), "R2": float(r2_score(y, p)), "RMSE": float(np.sqrt(mean_squared_error(y, p))),
            "MAE": float(mean_absolute_error(y, p)), "bias": float(np.mean(p - y)),
            "spearman": float(spearmanr(y, p)[0]) if np.std(p) > 0 else float("nan")}


def block_boot_r2(y, p, grp, n_boot=N_BOOT, seed=SEED):
    """90% cluster-bootstrap CI of R2 (clusters = 2 km blocks)."""
    y, p = np.asarray(y, float), np.asarray(p, float)
    codes, uniq = pd.factorize(pd.Series(grp))
    g = len(uniq)
    cnt = np.bincount(codes, minlength=g).astype(float)
    sy, syy, e = np.bincount(codes, y, g), np.bincount(codes, y * y, g), np.bincount(codes, (y - p) ** 2, g)
    rng = np.random.default_rng(seed)
    out = np.empty(n_boot)
    for i in range(n_boot):
        w = np.bincount(rng.integers(0, g, g), minlength=g).astype(float)
        n, s, ss = w @ cnt, w @ sy, w @ syy
        out[i] = 1.0 - (w @ e) / (ss - s * s / n)
    return tuple(float(v) for v in np.percentile(out, [5, 95]))


# ------------------------------------------------------------------ data attach
def load_pm4_tables() -> dict:
    cell = pd.read_csv(IN4 / "cell_land_elevation.csv.gz", dtype={"cell": str})
    sel_z, flag = X_select(cell.elev_land_median_m.to_numpy(), cell.n_land_px.to_numpy(), None)
    gate = pd.read_csv(IN4 / "cell_gated_wave_power.csv.gz", dtype={"cell": str})
    site = pd.read_csv(IN4 / "site_land_elevation.csv.gz")
    return {"cell": cell, "gate": gate, "site": site}


def X_select(land_median, n_land, proxy):
    import v8_3_pm4_inputs as I4
    if proxy is None:
        proxy = np.full(len(land_median), np.nan)
    return I4.select_platform_elevation(land_median, n_land, proxy)


def attach_cells(df: pd.DataFrame, tab: dict, window: str) -> pd.DataFrame:
    """Add elev_land_used_m (land-only or proxy fallback), elev_flag, p_gated, p_ungated_hourly, flooded frac to a frame with cell, basin."""
    import v8_3_pm4_inputs as I4
    e = tab["cell"][["cell", "basin", "elev_land_median_m", "n_land_px"]]
    g = tab["gate"][tab["gate"].window == window][["cell", "basin", "p_onshore_gated_w_m", "p_onshore_ungated_hourly_w_m", "p_onshore_ungated_d08_w_m", "flooded_hours_frac",
                                                    "gauge", "zr_msl_m"]]
    out = df.merge(e, on=["cell", "basin"], how="left", validate="m:1").merge(g, on=["cell", "basin"], how="left", validate="m:1")
    out["elev_land_used_m"], out["elev_flag"] = I4.select_platform_elevation(out.elev_land_median_m.to_numpy(), out.n_land_px.to_numpy(),
                                                                              out.elev_p90_m.to_numpy())
    assert out.p_onshore_gated_w_m.notna().all() and out.elev_land_used_m.notna().all()
    return out


# ------------------------------------------------------------------ erosion
def build_erosion_specs():
    """Rows identical to X-PM1.  Returns {name: dict(df, f0, years, shift, y, grp, basin, window)} and the T3km aggregation info."""
    d = X1.load_original()
    obs5 = pd.read_csv(EXP / "x_lt5" / "observed.csv.gz")
    dd = d.set_index("cell")
    specs = {}
    n_pb = np.maximum(1, np.round(d.years.to_numpy(float))).astype(int)
    specs["PBENCH"] = dict(df=d.copy(), f0=d.land_fraction_2010.to_numpy(float), years=n_pb, shift=0.0, y=d.rate.to_numpy(float),
                           basin=d.basin.to_numpy(), grp=d.block.to_numpy(), unit=d.cell.to_numpy())
    for name, key, yrs in (("LT", "LT-cell|E6cohort", 13), ("T3cell", "T3-cell|common", 15)):
        o = obs5[obs5.set == key].drop_duplicates("unit")
        sub = dd.loc[o.unit].reset_index()
        specs[name] = dict(df=sub, f0=sub.land_fraction_2010.to_numpy(float), years=yrs, shift=0.0, y=o.y.to_numpy(float),
                           basin=o.basin.to_numpy(), grp=o.grp.to_numpy(), unit=o.unit.to_numpy())
    ex = X1.load_extra_cohort()
    specs["EXTRA"] = dict(df=ex.reset_index(drop=True), f0=ex.land_2010.to_numpy(float), years=15, shift=0.0, y=ex.t3.to_numpy(float),
                          basin=ex.basin.to_numpy(), grp=ex.block.to_numpy(), unit=ex.cell.to_numpy())
    for name, fcol, ycol in (("LANDSAT", "hist_land_frac_1999", "pre_rate"), ("HIST", "hist_land_frac_1985", "hist_loss_rate_cell")):
        m = d[fcol].notna() & d[ycol].notna()
        sub = d[m].reset_index(drop=True)
        specs[name] = dict(df=sub, f0=sub[fcol].to_numpy(float), years=X1.YEARS[name], shift=X1.ELAPSED[name], y=sub[ycol].to_numpy(float),
                           basin=sub.basin.to_numpy(), grp=sub.block.to_numpy(), unit=sub.cell.to_numpy())
    # 1 km units of T3km
    t3 = specs["T3cell"]
    t3c = pd.DataFrame({"unit": t3["unit"], "basin": t3["basin"]}).merge(d[["cell", "ix", "iy"]], left_on="unit", right_on="cell")
    t3c["u1"] = t3c.basin + "|" + (t3c.ix // 10).astype(int).astype(str) + "_" + (t3c.iy // 10).astype(int).astype(str)
    o1 = obs5[obs5.set == "T3-1km|common"].drop_duplicates("unit")
    assert len(o1) == 696 and set(o1.unit) <= set(t3c.u1)
    assert (t3c.unit.to_numpy() == t3["unit"]).all()
    specs["T3km"] = dict(df=None, y=o1.y.to_numpy(float), basin=o1.basin.to_numpy(), grp=o1.grp.to_numpy(), unit=o1.unit.to_numpy(),
                         u1_cells=t3c.u1.to_numpy(), parent="T3cell")
    return specs


def attach_all(specs, tab):
    for name, s in specs.items():
        if s["df"] is None:
            continue
        s["df"] = attach_cells(s["df"], tab, WINDOW_OF.get(name, "w2010_2025"))
        s["coverage"] = {"n": int(len(s["df"])), "land_only_elevation": int((s["df"].elev_flag == 0).sum()),
                         "proxy_fallback": int((s["df"].elev_flag == 1).sum())}


def erosion_predict(spec, cfg, P):
    """Predicted retreat (m/yr) for one dataset.  cfg: elev in {proxy, land}, power in {e2, gated, hourly}; P (already MEM-selected / local)."""
    df = spec["df"]
    z = df.elev_land_used_m if cfg["elev"] == "land" else df.elev_p90_m
    alpha0 = df.basin.map(VAL_ALPHA0).fillna(VAL_ALPHA0["_other"]) if cfg["power"] == "valentine" else None
    pw = {"e2": lambda: df.wave_power_onshore_w_m, "gated": lambda: df.p_onshore_gated_w_m,
          "hourly": lambda: df.p_onshore_ungated_hourly_w_m,
          "valentine": lambda: alpha0 * df.p_onshore_ungated_d08_w_m,          # alpha0 (m/yr per W/m) x P(0.8 m, un-gated): own definition
          "everett": lambda: 2.0 * df.p_onshore_gated_w_m}[cfg["power"]]()     # rho g Hs^2 Cg / 8 = 2 x (rho g Hs^2 Cg / 16)
    rslr = X1.nearest_gauge_rslr(df.lat.to_numpy(float), df.lon.to_numpy(float), X1.GAUGES)
    D0 = df.mhw_navd88_m.to_numpy(float) - z.to_numpy(float) - spec["shift"] * rslr / 1000.0
    tr = df.mn_tidal_range_m.to_numpy(float)
    C0 = X1.c0_from_oil(df.max_oiling, P) if cfg.get("oil", True) else 0.0
    st0 = S.init_state(D0, spec["f0"], C0, tidal_range_m=tr, P=P)
    fo = {"rslr_mm_yr": rslr, "tidal_range_m": tr, "power_onshore_w_m": pw.to_numpy(float)}
    if "forcing_fn" in cfg:
        fo.update(cfg["forcing_fn"](df))
    n_arr = np.broadcast_to(np.asarray(spec["years"]), (len(df),))
    pred = np.full(len(df), np.nan)
    for n in np.unique(n_arr):
        m = n_arr == n
        sub = {k: v[m] for k, v in st0.items()}
        fe = {k: (v[m] if np.ndim(v) else v) for k, v in fo.items()}
        st, _ = S.simulate(sub, fe, P, int(n), cfg.get("flags"))
        pred[m] = S.predicted_rate_m_yr(sub["f"], st["f"], n)
    return pred


def run_erosion(specs, cfg, P):
    out = {}
    for name in ("PBENCH", "LT", "T3cell", "EXTRA", "LANDSAT", "HIST"):
        out[name] = erosion_predict(specs[name], cfg, P)
    s = pd.DataFrame({"u1": specs["T3km"]["u1_cells"], "p": out["T3cell"]}).groupby("u1").p.mean()
    out["T3km"] = s.loc[specs["T3km"]["unit"]].to_numpy()
    return out


# ------------------------------------------------------------------ vegetation (X-B2 pairs)
def veg_depth(inp: pd.DataFrame, site_elev: pd.DataFrame, dmode: str):
    """Platform depth below MHW (m) per pair and the source label.  dmode: proxy | land | hyd | hydf."""
    tr = inp.mn_tidal_range_m.to_numpy(float)
    mhw = inp.mhw_navd88_m.to_numpy(float)
    D_proxy = mhw - inp.elev_median_m.to_numpy(float)
    se = inp[["site"]].merge(site_elev, on="site", how="left")
    import v8_3_pm4_inputs as I4
    zl, fl = I4.select_platform_elevation(se.elev_land_median_m.to_numpy(float), se.n_land_px.fillna(0).to_numpy(float), np.full(len(se), np.nan))
    D_land = np.where(fl == 0, mhw - zl, np.nan)
    wlm = inp.wlm_gs_mean_t.to_numpy(float)
    p = inp.flood_gs_pct_t.to_numpy(float) / 100.0
    D_wl = wlm + tr / 2.0
    D_fl = (tr / 2.0) * (1.0 - np.cos(np.pi * np.clip(p, 0.0, 1.0)))
    src = np.full(len(inp), "none", dtype=object)
    D = np.full(len(inp), np.nan)
    order = {"proxy": [("proxy", D_proxy)], "land": [("land", D_land), ("proxy", D_proxy)],
             "hyd": [("wlm", D_wl), ("flood", D_fl), ("land", D_land), ("proxy", D_proxy)],
             "hydf": [("flood", D_fl), ("land", D_land), ("proxy", D_proxy)]}[dmode]
    for label, arr in order:
        m = ~np.isfinite(D) & np.isfinite(arr) & np.isfinite(tr)
        D[m] = arr[m]
        src[m] = label
    return D, src


def icm_depth_limit(sal_ppt, P) -> np.ndarray:
    """CPRA ICM 2020 (App. A s.5, Eq. A1-A3) depth limit DL(S) = mu + Z sigma (m of annual mean water depth over the marsh surface)."""
    S_ = np.asarray(sal_ppt, float)
    mu = P["icm_depthlimit_beta0"] + P["icm_depthlimit_beta1"] * S_
    sig = P["icm_depthlimit_beta2"] + P["icm_depthlimit_beta3"] * np.exp(P["icm_depthlimit_beta4"] * S_)
    return mu + P["icm_depthlimit_Z_995"] * sig


def simulate_veg4(inp, site_elev, P, dmode, flags=None, icm=None):
    n = len(inp)
    bref = P["mem_bmax_kg_m2"]
    tr = inp.mn_tidal_range_m.to_numpy(float)
    D, src = veg_depth(inp, site_elev, dmode)
    bad = ~np.isfinite(D) | ~np.isfinite(tr) | (tr <= 0)
    D = np.where(bad, 0.0, D)
    tr = np.where(bad, 0.3, tr)
    B0 = np.maximum(inp.cover_t.to_numpy(float) / 100.0, X3.SEED_FRAC) * bref
    st = S.init_state(D, np.ones(n), 0.0, B0=B0, tidal_range_m=tr, P=P)
    fo = {"rslr_mm_yr": np.zeros(n), "tidal_range_m": tr, "power_onshore_w_m": np.zeros(n),
          "salinity_factor": X3.salinity_factor(inp.sal_gs_mean_t, inp.marsh_type_base, P)}
    n_icm = 0
    if icm is not None:      # zero-cover boundary: equilibrium biomass 0 where the site's own year-t depth >= DL(S_t) (both observed)
        dl = icm_depth_limit(inp.sal_gs_mean_t.to_numpy(float), icm)
        depth = inp.wlm_gs_mean_t.to_numpy(float)
        over = np.isfinite(dl) & np.isfinite(depth) & (depth >= dl)
        fo["beq_multiplier"] = np.where(over, 0.0, 1.0)
        n_icm = int(over.sum())
    new, _ = S.step(st, fo, P, flags, 1.0)
    cover1 = 100.0 * np.minimum(1.0, new["B"] / bref)
    cover1 = np.where(bad, inp.cover_t.to_numpy(float), cover1)
    out = pd.DataFrame({"site": inp.site.to_numpy(), "year_t": inp.year_t.to_numpy(), "pred_cover_t1": np.clip(cover1, 0, 100)})
    cnt = {k: int(v) for k, v in pd.Series(np.where(bad, "no_change_fallback", src)).value_counts().items()}
    if icm is not None:
        cnt["rows_beyond_ICM_depth_limit"] = n_icm
    return out, cnt


# ------------------------------------------------------------------ comparators (saved predictions; nothing refit)
def load_comparators(specs) -> dict:
    comp = {}
    xp0 = pd.read_csv(EXP / "physical" / "heldout_predictions.csv")
    xp0 = xp0[xp0.provenance.eq("X-P0 common cohort")] if "provenance" in xp0 else xp0
    for mid in ("E0:OLS", "E2:OLS"):
        comp[("PBENCH", f"X-P0 {mid}")] = xp0[xp0.model_id == mid].drop_duplicates("observation_id").set_index("observation_id").predicted
    p5, p6 = EXP / "x_lt5" / "heldout_predictions.csv.gz", EXP / "x_lt6" / "heldout_predictions.csv.gz"
    for name, key in (("LT", "LT-cell|E6cohort"), ("T3cell", "T3-cell|common"), ("T3km", "T3-1km|common")):
        comp[(name, "X-LT5 E0:OLS")] = X1.saved_preds(p5, "E0:OLS", key, "LOBO")
        comp[(name, "X-LT5 E8_nooil:STACK")] = X1.saved_preds(p5, "E8_nooil:STACK", key, "LOBO")
        if name != "LT":
            comp[(name, "X-LT6 EPH:HGBR_L1_Mono (b)")] = X1.saved_preds(p6, "EPH:HGBR_L1_Mono", key, tset="b")
    return comp


def erosion_tables(specs, preds: dict, comp: dict, pml_key="PM-L"):
    """preds[variant][dataset] -> array.  Returns (leaderboard, per_basin, long predictions)."""
    rows, pbs, longs = [], [], []
    for ds in EROSION_DATASETS:
        sp = specs[ds]
        y, grp, basin, unit = sp["y"], sp["grp"], sp["basin"], sp["unit"]
        base = preds[pml_key][ds]
        for var, pr in preds.items():
            p = pr[ds]
            assert np.isfinite(p).all(), (ds, var)
            lo, hi = block_boot_r2(y, p, grp)
            r = {"dataset": ds, "variant": var, "comparator": "", **stats(y, p), "R2_lo90": lo, "R2_hi90": hi}
            if var != pml_key:
                d, dlo, dhi = X1.block_boot_dr2(y, p, base, grp)
                r.update(dR2_vs_PML=d, dR2_vs_PML_lo90=dlo, dR2_vs_PML_hi90=dhi)
            rows.append(r)
            for b in np.unique(basin):
                m = basin == b
                pbs.append({"dataset": ds, "variant": var, "basin": b, **stats(y[m], p[m])})
            longs.append(pd.DataFrame({"dataset": ds, "variant": var, "unit": unit, "y": y, "pred": p}))
        for (dn, cname), cp in comp.items():
            if dn != ds:
                continue
            ix = pd.Series(unit).isin(cp.index).to_numpy()
            cpv = cp.loc[unit[ix]].to_numpy()
            rows.append({"dataset": ds, "variant": "COMPARATOR (trained, saved): " + cname, "comparator": cname, **stats(y[ix], cpv)})
            for var in ("PM-L", "PM-L2") if "PM-L2" in preds else ("PM-L",):
                d, dlo, dhi = X1.block_boot_dr2(y[ix], preds[var][ds][ix], cpv, grp[ix])
                rows.append({"dataset": ds, "variant": f"{var} (same rows as comparator)", "comparator": cname, **stats(y[ix], preds[var][ds][ix]),
                             "dR2_vs_comparator": d, "dR2_vs_comparator_lo90": dlo, "dR2_vs_comparator_hi90": dhi})
    return pd.DataFrame(rows), pd.DataFrame(pbs), pd.concat(longs, ignore_index=True)


# ------------------------------------------------------------------ local parameters (read-only table of the verification agent)
OIL_RED = {"Heavy": "oil_vegetation_peak_reduction_heavy", "Moderate": "oil_vegetation_peak_reduction_moderate",
           "Light": "oil_vegetation_peak_reduction_light", "Very_Light": "oil_vegetation_peak_reduction_very_light",
           "Trace": "oil_vegetation_peak_reduction_trace"}
CPRA_N = {"saline": 579, "brackish": 344, "intermediate": 76, "fresh": 64}
LOC_GROUPS = ("ERO-CPRA", "ERO-VAL", "ERO-EVT", "SED", "PAH", "DOSE", "VEG-ICM")


def table_values(tbl: pd.DataFrame) -> dict:
    t = tbl.copy()
    t["value"] = pd.to_numeric(t["value"], errors="coerce")
    return {r.name: float(r.value) for r in t[t.value.notna()].itertuples()}


def local_params(tbl: pd.DataFrame) -> tuple[dict, dict]:
    """Return (values dict, mapping report).  Verified rows are used as verified; the labelled assumptions used are listed."""
    v = table_values(tbl)
    ver = dict(zip(tbl.name, tbl.verified.astype(str)))
    cpra_a = sum(CPRA_N[k] * v[f"cpra2017_retreat_regression_{k}_intercept"] for k in CPRA_N) / sum(CPRA_N.values())
    cpra_b = sum(CPRA_N[k] * v[f"cpra2017_retreat_regression_{k}_slope"] for k in CPRA_N) / sum(CPRA_N.values())
    VAL_ALPHA0.update({"barataria": v["valentine2021_alpha0_saline_Barataria"], "breton": v["valentine2021_alpha0_saline_Barataria"],
                       "terrebonne": v["valentine2021_alpha0_saline_Terrebonne"],
                       "_other": 0.5 * (v["valentine2021_alpha0_saline_Barataria"] + v["valentine2021_alpha0_saline_Terrebonne"])})
    mapping = {
        "ERO-CPRA (PM-L2 erosion law)": {"R = a + b P (m/yr)": {"a_pooled": cpra_a, "b_pooled": cpra_b}, "source_rows": "cpra2017_retreat_regression_<type>_{intercept,slope}",
                    "pooling": "n-weighted over saline 579, brackish 344, intermediate 76, fresh 64 (cells and extra basins carry no marsh-type map)",
                    "P": "un-gated annual-mean Young-Verhagen onshore power = the PM-L e2 column (constant 1.5 m depth, 2005-2009 wind)",
                    "verified": all(ver[f"cpra2017_retreat_regression_{k}_{q}"] == "yes" for k in CPRA_N for q in ("intercept", "slope")),
                    "overlap_flag": "coefficient derived from overlapping-region 2004-2012 retreat"},
        "ERO-VAL": {"alpha0 saline (m/yr per W/m)": dict(VAL_ALPHA0), "P": "(1/16) rho g Hs^2 cg at 0.8 m depth, un-gated, hourly 2010-2025 wind, onshore cos projection",
                    "assumption": "marsh class taken as saline for every cell (no marsh-type map); extra basins use the mean of the two basin values; intercept 0",
                    "overlap_flag": "coefficient derived from overlapping-region 2004-2012 retreat"},
        "ERO-EVT": {"R = a + b P": {"a": 1.58, "b": v["everett2019_dimensional_slope_derived"]}, "P": "2 x (my gated P) to match rho g Hs^2 Cg / 8; my gate (water above platform) differs from Everett's MLW-Hs..MHW+Hs window",
                    "valid_basin": "Terrebonne Bay only (applied to all cells, read the per-basin table)", "derived_intercept": "1.58 is the derived value stated in the table SOURCE.md (4.4 - 0.0767 x 36.7); not a table row"},
        "SED": {"ssc_mg_l": v["ssc_marsh_inorganic_flood_tide"], "dry_bulk_density_kg_m3": 1000.0 * v["valentine2021_soil_bulk_density_saline"],
                "note": "Wang 1993 flood-tide inorganic SSC mean (one site); Valentine 2021 saline bulk density 0.27 g cm-3 (marsh class assumed saline); settling velocity stays the PM-L assumption 0.2 mm/s",
                "accretion": "Jankowski 2017 VA 9.5 mm/yr = the PM2 accretion_louisiana_median already used in PM-L (no change)"},
        "PAH": {"pah_k_override_per_yr": v["pah_k_biodeg_hopane_normalised"], "verified": ver["pah_k_biodeg_hopane_normalised"],
                "label": "ASSUMPTION (hopane-normalised rate not verified; range 0.3-3.0 yr-1); replaces the all-process Mahmoudi/Turner rates; burial dilution is separate (accretion / mixing depth)"},
        "DOSE": {"peak_reduction_by_SCAT_class": {k: v[n] for k, n in OIL_RED.items()}, "verified": {k: ver[n] for k, n in OIL_RED.items()},
                 "form": "toxicity factor = 1 - reduction_class x C/C_ref (relaxes as the oil decays), replacing the PAH-EC50 Hill factor",
                 "B-BENCH oiled_all class": v["zengel2022_all_oiled_min_max_reduction_range"], "note": "Moderate, Light, Very_Light, Trace reductions are labelled assumptions"},
        "VEG-ICM": {"depth_limit": "DL(S) = mu + Z sigma, Z = 2.576 (99.5th, the report's recommendation)", "depth": "site's year-t growing-season mean water level relative to the marsh surface (wlm_gs_mean_t)",
                    "S": "growing-season mean salinity sal_gs_mean_t (the report uses annual means: deviation)", "use": "equilibrium biomass 0 where depth >= DL (boundary only; the Alizad shape inside is kept)",
                    "overlap_flag": "parameter derived from overlapping CRMS data (2010-2017)"},
        "not_applied": {"stagg2016_NAPP, tobias_nyman_AGB": "flooding effect not significant / S. patens pot study: not a MEM", "louisiana_scarp_height": "no verified value",
                        "jankowski RSLR 10.7": "gauge trends stay (verified, site-specific)", "marsh type": "no marsh-type map for cells"}}
    return v, mapping


def local_groups(tbl: pd.DataFrame, P1: dict, Pveg: dict) -> tuple[dict, dict]:
    """Per group: erosion cfg override (P, power, forcing_fn), veg P / icm flag, B-BENCH and C-BENCH P (incl. dose class hooks)."""
    v, mapping = local_params(tbl)
    a, b = mapping["ERO-CPRA (PM-L2 erosion law)"]["R = a + b P (m/yr)"].values()
    red = {k: v[n] for k, n in OIL_RED.items()}

    def dose_forcing(df):
        r = df.max_oiling.astype(str).map(red).fillna(0.0).to_numpy(float)
        return {"oil_peak_reduction": r, "oil_c_ref": np.maximum(X1.c0_from_oil(df.max_oiling, P1), 1e-12)}
    g = {
        "ERO-CPRA": {"power": "e2", "P": lambda P: {**P, "alpha_marani_m2_yr_per_w_m": b, "scarp_height_m": 1.0, "edge_intercept_m_yr": a}},
        "ERO-VAL": {"power": "valentine", "P": lambda P: {**P, "alpha_marani_m2_yr_per_w_m": 1.0, "scarp_height_m": 1.0, "edge_intercept_m_yr": 0.0}},
        "ERO-EVT": {"power": "everett", "P": lambda P: {**P, "alpha_marani_m2_yr_per_w_m": v["everett2019_dimensional_slope_derived"], "scarp_height_m": 1.0,
                                                         "edge_intercept_m_yr": 1.58}},
        "SED": {"P": lambda P: {**P, "ssc_mg_l": v["ssc_marsh_inorganic_flood_tide"], "dry_bulk_density_kg_m3": 1000.0 * v["valentine2021_soil_bulk_density_saline"]}},
        "PAH": {"P": lambda P: {**P, "pah_k_override": v["pah_k_biodeg_hopane_normalised"]}, "pah": True},
        "DOSE": {"forcing_fn": dose_forcing, "dose": True},
        "VEG-ICM": {"icm": {k: v[k] for k in v if k.startswith("icm_depthlimit_beta") or k == "icm_depthlimit_Z_995"}},
    }
    return g, mapping


# --------------------------------------------------------- PAH runs with the X-PM4 hooks (copies of the X-PM3 functions, hooks only)
def pah_trajectory4(C0, tau0, tau_end, P, flags=None, bref_state=None, red=None):
    tr = 0.3
    dopt = P["mem_Dopt"] * tr
    st = S.init_state(np.array([dopt]), np.array([1.0]), np.array([C0]), tidal_range_m=tr, P=P)
    beq_ref = float(S.mem_alizad(dopt, tr, P))
    st["B"] = np.array([beq_ref if bref_state is None else bref_state])
    taus, Cs, Bs = [tau0], [st["C"][0]], [st["B"][0]]
    tau = tau0
    for _ in range(int(round((tau_end - tau0) / X3.DT))):
        k = np.array([P["pah_k_override"]]) if "pah_k_override" in P else X3.k_pah(tau + X3.DT / 2, P)
        fo = {"rslr_mm_yr": np.zeros(1), "tidal_range_m": np.array([tr]), "power_onshore_w_m": np.zeros(1),
              "accretion_ref_m_yr": np.array([P["accretion_louisiana_median"] / 100.0]), "pah_k_bio_per_yr": k}
        if red is not None:
            fo.update(oil_peak_reduction=np.array([red]), oil_c_ref=np.array([max(C0, 1e-12)]))
        st, _ = S.step(st, fo, P, flags, X3.DT)
        st["D"] = np.array([dopt])
        tau += X3.DT
        taus.append(tau)
        Cs.append(st["C"][0])
        Bs.append(st["B"][0])
    return np.array(taus), np.array(Cs), np.array(Bs), beq_ref


def simulate_bbench4(inp, Pc, P, dose: dict | None, flags=None):
    tmax = float(inp.t.max())
    cache, bref, c0s = {}, P["mem_bmax_kg_m2"], {}
    for cls in inp.oil_class.unique():
        c0 = X3.first_sample_mg_kg(Pc, "heavy" if cls == "heavy" else None)
        beq_ref = float(S.mem_alizad(P["mem_Dopt"] * 0.3, 0.3, P))
        red = None if dose is None else (dose["Heavy"] if cls == "heavy" else dose["oiled_all"])
        taus, Cs, Bs, _ = pah_trajectory4(c0, 0.0, tmax + X3.DT, P, flags, bref_state=beq_ref, red=red)
        cache[cls] = (taus, Bs, beq_ref)
        c0s[cls] = c0
    out = []
    for r in inp.itertuples():
        taus, Bs, beq_ref = cache[r.oil_class]
        i = int(np.argmin(np.abs(taus - r.t)))
        cov_o, cov_r = 100.0 * min(1.0, Bs[i] / bref), 100.0 * min(1.0, beq_ref / bref)
        out.append({"subset": r.subset, "unit": r.unit, "pred_lnRR": float(np.log((cov_o + 1.0) / (cov_r + 1.0)))})
    return pd.DataFrame(out), c0s


def simulate_cbench4(inp, P, dose: dict | None, flags=None):
    rows = []
    for r in inp.itertuples():
        c0 = float(np.exp(r.ln_pah0) / 1000.0)
        red = None if dose is None else dose["Heavy" if r.oil_class == "heavy" else "Moderate"]
        taus, Cs, _, _ = pah_trajectory4(c0, r.t0, r.t, P, flags, red=red)
        rows.append({"station": r.station, "t": r.t, "pred_change": float(np.log(max(Cs[-1], 1e-300) / c0))})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ main
def veg_score_rows(d, sim, ctx, label, n_boot):
    """Leaderboard row of the simulator on a (sub)set of X-B2 pairs; returns (row dict, scored frame)."""
    sc = X2.score_veg(d, sim, name="SIM", n_boot=n_boot, context=ctx)
    lb = sc["leaderboard"]
    r = lb[lb.model == "SIM"].iloc[0].to_dict()
    pa = sc["paired_dR2_vs_A1"]
    pa = pa[pa.model == "SIM"].iloc[0]
    r.update(variant=label, dR2_vs_A1=pa.dR2_vs_A1, dR2_vs_A1_lo90=pa.ci90_lo, dR2_vs_A1_hi90=pa.ci90_hi)
    return r, sc


def main(dev: bool = False) -> None:
    t_start = time.time()
    out_dir = (ROOT / "results" / "v8_3_experiments" / "x_pm4_dev") if dev else OUT
    out_dir.mkdir(parents=True, exist_ok=True)
    # ---- frozen parameters (hashes pinned before any comparison)
    P1, RNG, shas = S.load_params([X1.PM / "parameters.csv"], X1.FROZEN_SHA)
    gsha = S.sha256_file(X1.PM / "gauge_rslr_trends.csv")
    assert gsha == X1.FROZEN_SHA["gauge_rslr_trends.csv"]
    P2, _, sh2 = S.load_params([X3.PM2])
    assert sh2["parameters.csv"] == X3.FROZEN["parameters.csv@pm2"]
    Pveg, _ = X3.build_params()
    P_shared = S.apply_shared_mem({**P1, **{k: P2[k] for k in MEM_KEYS}}, "alizad")
    assert PAR4.exists() and (PAR4.parent / "SOURCE.md").exists(), "local parameter table missing"
    assert S.sha256_file(PAR4) == PAR4_SHA, "local parameter table changed"
    hashes = {"v8_3_pm_params/parameters.csv": shas["parameters.csv"], "v8_3_pm_params/gauge_rslr_trends.csv": gsha,
              "v8_3_pm2_params/parameters.csv": sh2["parameters.csv"], "v8_3_pm4_params/parameters.csv": S.sha256_file(PAR4)}
    tbl = pd.read_csv(PAR4)
    G, mapping = local_groups(tbl, P1, Pveg)
    summary = {"experiment": "X-PM4", "decisions": ["D17", "D18"], "DEVIATIONS": DEVIATIONS, "param_sha256": hashes,
               "local_parameter_mapping": mapping, "PM_L2_definition": PM_L2_DEF, "stage": "pre-comparison",
               "written_utc": time.strftime("%FT%TZ", time.gmtime())}
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=1, default=float))

    # ---- erosion (X-PM1 rows)
    tab = load_pm4_tables()
    specs = build_erosion_specs()
    attach_all(specs, tab)
    ero = lambda g: G[g]["P"]                                                                       # noqa: E731
    cfgs = {"PM-L": dict(elev="proxy", power="e2", P=P1),
            "ELEV (land-only elevation)": dict(elev="land", power="e2", P=P1),
            "GATE (tide-gated wave power, Marani alpha)": dict(elev="proxy", power="gated", P=P1),
            "MEM (shared MEM)": dict(elev="proxy", power="e2", P=P_shared),
            "WIND (diagnostic: hourly 2010-25 wind, no gate)": dict(elev="proxy", power="hourly", P=P1),
            "PM-L2-inputs (ELEV+GATE+MEM)": dict(elev="land", power="gated", P=P_shared),
            "LOC-ERO-CPRA (un-gated YV, a+bP)": dict(elev="proxy", power="e2", P=ero("ERO-CPRA")(P1)),
            "LOC-ERO-VAL (Valentine alpha0, 0.8 m un-gated)": dict(elev="proxy", power="valentine", P=ero("ERO-VAL")(P1)),
            "LOC-ERO-EVT (Everett gated, a+bP)": dict(elev="proxy", power="everett", P=ero("ERO-EVT")(P1)),
            "LOC-SED (SSC, bulk density)": dict(elev="proxy", power="e2", P=ero("SED")(P1)),
            "LOC-DOSE (SCAT-class dose)": dict(elev="proxy", power="e2", P=P1, forcing_fn=G["DOSE"]["forcing_fn"])}
    PL2 = ero("SED")(ero("ERO-CPRA")(P_shared))
    cfgs["PM-L2"] = dict(elev="land", power="e2", P=PL2, forcing_fn=G["DOSE"]["forcing_fn"])
    cfgs["PM-L2 [alt erosion law: Valentine]"] = dict(elev="land", power="valentine", P=ero("SED")(ero("ERO-VAL")(P_shared)), forcing_fn=G["DOSE"]["forcing_fn"])
    cfgs["PM-L2 [alt erosion law: Everett, gated]"] = dict(elev="land", power="everett", P=ero("SED")(ero("ERO-EVT")(P_shared)), forcing_fn=G["DOSE"]["forcing_fn"])
    preds = {}
    for var, c in cfgs.items():
        preds[var] = run_erosion(specs, c, c["P"])
        print("erosion", var, {k: round(float(np.mean(v)), 3) for k, v in preds[var].items()}, flush=True)
    saved = pd.read_csv(ROOT / "results/v8_3_experiments/x_pm1/predictions_pml.csv.gz")
    repro = {}
    for ds in EROSION_DATASETS:
        g = saved[saved.dataset == ds].set_index("unit").pred
        mine = pd.Series(preds["PM-L"][ds], index=specs[ds]["unit"])
        j = pd.concat([g.rename("saved"), mine.rename("mine")], axis=1, join="inner")
        repro[ds] = {"n": int(len(j)), "max_abs_diff": float((j.saved - j.mine).abs().max())}
        assert len(j) == len(g) and repro[ds]["max_abs_diff"] < 1e-4, (ds, repro[ds])
    comp = load_comparators(specs)
    lead, pbasin, longp = erosion_tables(specs, preds, comp)
    lead.to_csv(out_dir / "erosion_leaderboard.csv", index=False, float_format="%.6g")
    pbasin.to_csv(out_dir / "erosion_per_basin.csv", index=False, float_format="%.6g")
    longp.to_csv(out_dir / "erosion_predictions_all_variants.csv.gz", index=False, float_format="%.6g")
    cov = {k: v["coverage"] for k, v in specs.items() if "coverage" in v}
    (out_dir / "erosion_input_coverage.json").write_text(json.dumps(cov, indent=1))

    # ---- vegetation (X-B2 pairs)
    d = X2.load_veg_pairs()
    inp = X2.veg_sim_inputs(d)
    ctx = X2.load_veg_context(d)
    icm = G["VEG-ICM"]["icm"]
    Pv_loc = ero("SED")(Pveg)
    vcfg = {"PM-L": ("proxy", Pveg, None), "ELEV (land-only elevation)": ("land", Pveg, None),
            "HYD (observed hydrology, wlm)": ("hyd", Pveg, None), "HYDF (observed hydrology, flood duration)": ("hydf", Pveg, None),
            "PM-L2-inputs (HYD, fallback ELEV)": ("hyd", Pveg, None),
            "LOC-VEG-ICM (depth limit boundary)": ("proxy", Pveg, icm), "PM-L2": ("hyd", Pv_loc, icm),
            "PM-L2 [ICM boundary off = PM-L2-inputs + SED]": ("hyd", Pv_loc, None)}
    veg_rows, veg_src, veg_preds, split_rows = [], {}, {}, []
    pre_m = (d.year_t1 <= 2017).to_numpy()
    for var, (dm, Pv, ic) in vcfg.items():
        sim, srcs = simulate_veg4(inp, tab["site"], Pv, dm, icm=ic)
        r, sc = veg_score_rows(d, sim, ctx, var, N_BOOT)
        veg_rows.append(r)
        veg_src[var] = srcs
        veg_preds[var] = sc["predictions"][["site", "year_t", "cover_t", "dcover", "SIM"]].rename(columns={"SIM": "pred_dcover"}).assign(variant=var)
        for lab, m in (("t+1 <= 2017 (overlaps ICM derivation 2010-2017)", pre_m), ("t+1 >= 2018 (no overlap)", ~pre_m)):
            ds_ = d[m].reset_index(drop=True)
            r2, _ = veg_score_rows(ds_, sim.set_index(["site", "year_t"]).loc[list(zip(ds_.site, ds_.year_t))].reset_index(), ctx.set_index(["site", "year_t"]).loc[list(zip(ds_.site, ds_.year_t))].reset_index(), var, N_BOOT // 2)
            r2["subset"] = lab
            split_rows.append(r2)
        if var == "PM-L":
            ctx_rows = sc["leaderboard"][sc["leaderboard"].model != "SIM"].assign(variant="COMPARATOR (trained, X-B2 LOBO)")
    base = veg_preds["PM-L"]
    sv = pd.read_csv(ROOT / "results/v8_3_experiments/x_pm3/veg_xb2_predictions.csv.gz")
    j = base.merge(sv[["site", "year_t", "PM3"]], on=["site", "year_t"])
    assert len(j) == 6011 and float((j.pred_dcover - j.PM3).abs().max()) < 1e-4, "vegetation PM-L does not reproduce X-PM3"
    repro["veg_xb2"] = {"n": int(len(j)), "max_abs_diff": float((j.pred_dcover - j.PM3).abs().max())}
    pd.concat([pd.DataFrame(veg_rows), ctx_rows], ignore_index=True).to_csv(out_dir / "veg_xb2_leaderboard.csv", index=False, float_format="%.6g")
    pd.DataFrame(split_rows).to_csv(out_dir / "veg_xb2_split_by_t1_2017.csv", index=False, float_format="%.6g")
    pd.concat(veg_preds.values()).to_csv(out_dir / "veg_xb2_predictions_all_variants.csv.gz", index=False, float_format="%.6g")
    (out_dir / "veg_input_source_counts.json").write_text(json.dumps(veg_src, indent=1))

    # ---- B-BENCH and C-BENCH (scenario / initial-condition runs: ELEV, HYD, GATE, MEM cannot act; only PAH, DOSE, SED can)
    units = X2.load_bbench()
    Pc = X2.load_cbench()
    r_ = mapping["DOSE"]["peak_reduction_by_SCAT_class"]
    dose = {**r_, "oiled_all": mapping["DOSE"]["B-BENCH oiled_all class"]}
    bc = {"PM-L": (Pveg, None), "LOC-PAH (hopane-normalised k)": (ero("PAH")(Pveg), None), "LOC-DOSE (SCAT-class dose)": (Pveg, dose),
          "LOC-SED (SSC, bulk density)": (Pv_loc, None), "PM-L2": (ero("PAH")(Pv_loc), dose)}
    blead, bgates = [], []
    for var, (Pv, ds_) in bc.items():
        bsim, c0s = simulate_bbench4(X2.bbench_sim_inputs(units), Pc, Pv, ds_)
        bb = X2.score_bbench(units, bsim, name=var, n_boot=N_BOOT)
        blead.append(bb["leaderboard"].assign(variant=var))
        bgates.append(bb["gates"].assign(variant=var))
        if var == "PM-L":
            ref, _ = X3.simulate_bbench(X2.bbench_sim_inputs(units), Pc, Pveg)
            assert np.allclose(ref.pred_lnRR.to_numpy(), bsim.pred_lnRR.to_numpy()), "B-BENCH PM-L not reproduced"
    pd.concat(blead).to_csv(out_dir / "bbench_leaderboard.csv", index=False, float_format="%.6g")
    pd.concat(bgates).to_csv(out_dir / "bbench_gates.csv", index=False, float_format="%.6g")
    sims = {var: simulate_cbench4(X2.cbench_sim_inputs(Pc), Pv, ds_) for var, (Pv, ds_) in bc.items()}
    cb = X2.score_cbench(Pc, sims, n_boot=N_BOOT)
    cb["primary_later_interval"].to_csv(out_dir / "cbench_primary_later_interval.csv", index=False, float_format="%.6g")
    cb["secondary_change_scale"].to_csv(out_dir / "cbench_secondary_change_scale.csv", index=False, float_format="%.6g")
    cl = cb["later_intervals"]
    cl.to_csv(out_dir / "cbench_later_interval_predictions.csv", index=False, float_format="%.8g")
    sc3 = pd.read_csv(ROOT / "results/v8_3_experiments/x_pm3/cbench_later_interval_predictions.csv")
    assert len(cl) == len(sc3) and float(np.abs(cl["PM-L"].to_numpy() - sc3["PM3"].to_numpy()).max()) < 1e-6, "C-BENCH PM-L not reproduced"
    repro["cbench_primary"] = {"n": int(len(cl)), "max_abs_diff": float(np.abs(cl["PM-L"].to_numpy() - sc3["PM3"].to_numpy()).max())}

    # ---- independent recompute (sklearn from the saved prediction files)
    rec = []
    for (ds, var), g in pd.read_csv(out_dir / "erosion_predictions_all_variants.csv.gz").groupby(["dataset", "variant"]):
        rec.append({"endpoint": "erosion:" + ds, "variant": var, "n": len(g), "R2": r2_score(g.y, g.pred),
                    "RMSE": float(np.sqrt(mean_squared_error(g.y, g.pred))), "MAE": mean_absolute_error(g.y, g.pred)})
    vp = pd.read_csv(out_dir / "veg_xb2_predictions_all_variants.csv.gz")
    for var, g in vp.groupby("variant"):
        rec.append({"endpoint": "veg_xb2", "variant": var, "n": len(g), "R2": r2_score(g.dcover, g.pred_dcover),
                    "RMSE": float(np.sqrt(mean_squared_error(g.dcover, g.pred_dcover))), "MAE": mean_absolute_error(g.dcover, g.pred_dcover)})
    for var in bc:
        rec.append({"endpoint": "cbench_primary", "variant": var, "n": len(cl), "R2": r2_score(cl.obs, cl[var]),
                    "RMSE": float(np.sqrt(mean_squared_error(cl.obs, cl[var]))), "MAE": mean_absolute_error(cl.obs, cl[var])})
    pd.DataFrame(rec).to_csv(out_dir / "independent_recompute.csv", index=False, float_format="%.6g")
    att = lead[(lead.comparator == "") & (lead.variant != "PM-L")][["dataset", "variant", "R2", "dR2_vs_PML", "dR2_vs_PML_lo90", "dR2_vs_PML_hi90", "bias", "spearman"]]
    att.to_csv(out_dir / "attribution_erosion.csv", index=False, float_format="%.6g")
    summary.update(stage="complete", reproduction_of_PM_L=repro, input_coverage=cov, runtime_s=round(time.time() - t_start, 1),
                   texas_evthd_refugio_used=False, note="No model is promoted; gates unchanged; not wired into dashboard or run_decision().")
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    pd.set_option("display.width", 250)
    print(lead[lead.comparator == ""].round(4).to_string())
    print(pd.DataFrame(veg_rows).round(4).to_string())


if __name__ == "__main__":
    main(dev="--dev" in sys.argv)
