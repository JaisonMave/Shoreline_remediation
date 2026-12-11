"""V8.3 X-PM5 (pre-registered D19, D20): calibration of the coupled mechanistic marsh simulator on independent periods / training groups.

The simulator STRUCTURE is the X-PM4 one (nothing is added to it here; all hooks are options that default to the old behaviour).
A small number of parameters (<= 4 per endpoint) is fitted by bounded deterministic least squares (scipy.optimize.least_squares,
method 'trf', a fixed list of starts that includes the frozen value, the start with the lowest CALIBRATION loss is kept) and then
evaluated on rows the optimiser never saw.  Calibration rows are always disjoint from validation rows (time, basin, study or station).

Bases (D20): PRIMARY = PM-L2 (X-PM4); SECONDARY, post-selection (labelled): PM-L (the X-PM1/X-PM3 configuration) and PM-L2 with the
Valentine erosion law (erosion only; for vegetation / B-BENCH / C-BENCH the Valentine base is identical to PM-L2 and is not re-run).
Every base and endpoint is reported; no winner is selected; nothing is promoted; not wired into the dashboard or run_decision().

Usage: OMP_NUM_THREADS=1 python validation/v8_3_x_pm5.py [--dev]       Outputs: results/v8_3_experiments/x_pm5/ (--dev: x_pm5_dev).
No Texas data (TXY), EVTHD or Refugio data are read.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import least_squares
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT, ROOT / "src", ROOT / "validation", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
from shoreline_remediation import v8_3_marsh_simulator as S  # noqa: E402
import v8_3_x_pm1 as X1  # noqa: E402
import v8_3_x_pm2 as X2  # noqa: E402
import v8_3_x_pm3 as X3  # noqa: E402
import v8_3_x_pm4 as X4  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "x_pm5"
EXP = ROOT / "results" / "v8_3_experiments"
N_BOOT, SEED = 2000, 0
ORIG = X1.ORIG                                   # ("terrebonne", "barataria", "breton")
MAX_NFEV = 40
ERO_NAMES = ("edge", "gamma", "drown", "ssc")
ERO_KEYS = {"edge": "alpha_marani_m2_yr_per_w_m", "gamma": "erodibility_gamma", "drown": "drown_rate_per_yr", "ssc": "ssc_mg_l"}
VEG_SETS = {"VA": ("r", "sshift", "dopt", "w"), "VB": ("r", "cscale", "sshift", "dopt")}
VEG_BOUNDS = {"r": (0.88, 1.46), "sshift": (2.0 / 3.0, 4.0 / 3.0), "dopt": (0.0, 0.5), "w": (0.1, 1.0), "cscale": (0.5, 1.4)}
PAH_NAMES = ("k_early", "k_late", "mix_depth")
MIX_BOUNDS = (0.01, 0.05)                        # m (PM2 table: sediment_mixing_depth 2 cm, range 1-5 cm)
BASES = ("PM-L2", "PM-L", "PM-L2 [Valentine]")
PRIMARY = "PM-L2"
CAL_SHA = {}                                     # filled by main (pinned hashes)

DEVIATIONS = [
    "D1 (what is fitted, what is not): per endpoint at most 4 parameters; everything else stays at its X-PM4 / X-PM3 value.  Calibration "
    "rows are ALWAYS disjoint from validation rows (time period, basin, study or station); the optimiser and the start choice see only "
    "calibration rows.  No hyper-parameter, bound, start or row definition below was chosen by looking at a validation score.  Every base "
    "and endpoint is reported; negative R2 is reported as is.  Nothing is promoted; gates unchanged; not wired into the dashboard.",
    "D2 (optimiser, identical everywhere): scipy.optimize.least_squares, method 'trf', bounds, parameters rescaled to the unit box "
    "u in [0,1] between their bounds, diff_step 2e-3, max_nfev 40, ftol 1e-8, xtol 1e-6; residual = prediction - calibration target; a fixed "
    "list of 5 starts in the unit box: the FROZEN value, then (0.15,...), (0.5,...), (0.85,...) and the alternating (0.85, 0.15, 0.85, 0.15); "
    "the fit with the LOWEST CALIBRATION loss (MSE; study-weighted MSE for B-BENCH) is kept, ties (within 1e-6 relative) resolved by list order (frozen first).  "
    "Parameters at a bound (within 1e-4 of the unit box edge) are flagged and reported.",
    "D3 (bases): primary PM-L2 (X-PM4 all changes: ELEV, shared Alizad MEM, CPRA 2017 pooled retreat law R = a + b P, SED, DOSE, HYD, VEG-ICM, "
    "PAH hopane k, SCAT dose).  Secondary (post-selection, labelled as such): PM-L (X-PM1/X-PM3 frozen configuration, proxy elevation, "
    "window MEM for erosion, Alizad MEM for vegetation) and PM-L2 [Valentine] (erosion only; for vegetation, B-BENCH and C-BENCH the "
    "Valentine base IS PM-L2 and is not re-run).  The CPRA intercept (a, about 2.3 m/yr) is NOT calibrated (D20); with the CPRA law "
    "the calibrated model therefore cannot remove the intercept.",
    "D4 (EROSION parameters, 4): (1) edge coefficient of the base's law: PM-L alpha (m2 yr-1 per W m-1), PM-L2 CPRA slope b (m yr-1 per W m-1), "
    "PM-L2 [Valentine] a dimensionless scale on the verified basin alpha0 values; (2) erodibility_gamma (vegetation-erosion coupling); "
    "(3) drown_rate_per_yr (drowning conversion rate); (4) ssc_mg_l (mineral suspended-sediment scale).  Bounds (fixed before fitting): "
    "PM-L alpha 0.0182-0.0546 (frozen PM table low/high); CPRA b 0.02-0.05 (min and max of the four verified class slopes); Valentine scale "
    "0.5-2.0 (LABELLED ASSUMPTION: a factor-two envelope; the table gives no range for alpha0); gamma 0-2 and drown 0.005-0.1 (frozen PM table "
    "low/high); ssc 10-100 for PM-L (frozen PM table) and 5.6-42.4 for the PM-L2 bases (the table low/high of ssc_marsh_inorganic_flood_tide).",
    "D5 (EROSION protocols and rows): HIST = USGS 1985-2009 cell loss rate (start land fraction hist_land_frac_1985, 24 steps, elevation "
    "shifted back by RSLR x 25 yr, power window 2010-2014 as in X-PM4); LANDSAT = Landsat 1999-2008 pre_rate (start hist_land_frac_1999, 9 steps).  "
    "(A) calibrate on HIST over ALL original-basin cells (12,696) plus ALL extra-basin cohort cells (Pontchartrain, Teche-Vermilion, Mermentau) with "
    "finite HIST start and target; validate on P-BENCH 2010-2015, LT 2010-2023, T3-cell, T3-1km and extra-basin T3 (the identical X-PM1/X-PM4 rows, "
    "asserted against the saved X-PM4 predictions).  (B, PRIMARY for comparison with the ML LOBO) for each held-out original basin: calibrate on HIST "
    "in the other two original basins + all extra-basin HIST cells and predict the held-out basin's post-2010 datasets (P-BENCH, LT, T3-cell, T3-1km), "
    "pooled over the three folds; (C, sensitivity) as (A) but calibrated on Landsat 1999-2008 instead of HIST (original + extra cells with finite "
    "start and target).  In (A) and (C) the calibration cells coincide spatially with the validation cells but never in time; the trained "
    "comparators are LOBO (spatially held out), so (A) vs comparators is NOT like-for-like; (B) is.",
    "D6 (VEGETATION parameters): CRMS X-B2 pairs, PM-L2 vegetation configuration (observed hydrology with fallbacks, ICM depth-limit boundary; "
    "PM-L = proxy depth, no boundary).  Free set VA (4): (1) logistic regrowth rate r (bounds 0.88-1.46, table low/high), (2) salinity-stress "
    "S50 shift = one multiplier on all four class S50 values (bounds 2/3-4/3, the widest range keeping every class S50 inside its table low/high), "
    "(3) MEM optimum Dopt and (4) MEM half-width w of the symmetric Alizad parabola in relative depth (B = Bmax (1 - ((Dr - Dopt)/w)^2), Bmax fixed; the "
    "frozen a,b,c are reproduced exactly at Dopt = 0.13448, w = 0.54101); a pair counts as 2 so the cover scale is NOT fitted in VA.  Bounds: "
    "Dopt 0-0.5 (optimum not above MHW and not above MSL), w 0.1-1.0 (declared physical limits, not table values) AND, per row, the zero-biomass depth "
    "Dopt + w may not exceed the CPRA ICM 99.5th-percentile depth limit at the site salinity (DL(S)/TR + 0.5 in relative depth below MHW; rows without "
    "salinity are not capped) and is never above MHW (Dopt >= 0).  Sensitivity set VB (4, PM-L2 temporal only): r, cover scale (bounds 0.5-1.4 = PM table "
    "low/high of mem_bmax_kg_m2 around its 1.0), sshift, Dopt with w frozen.  Objective: MSE of the cover change dcover = cover(t+1) - cover(t).",
    "D7 (VEGETATION protocols): temporal: calibrate on pairs with year_t1 <= 2017 and validate on year_t1 >= 2018 (the identical 2,599 rows of the "
    "X-B2 temporal protocol, asserted against results/v8_3_experiments/x_b2/heldout_predictions.csv; comparators A1 (R2 0.005) and F:HGBR_L1 (0.111) "
    "from that file on identical rows).  LOBO variant: for each CPRA basin calibrate on the other nine basins' pairs (all years) and predict the "
    "held-out basin; scored on all 6,011 pairs against the X-B2 LOBO A1 / F:HGBR_L1 / F:ExtraTrees.  OVERLAP FLAGS: the ICM depth limit was derived "
    "from CRMS 2010-2017, which overlaps the temporal calibration rows and (for PM-L2) every LOBO row; the temporal validation rows (>= 2018) do not "
    "overlap it.",
    "D8 (B-BENCH): leave-one-study-out (LOSO) separately for each subset ('all': 9 studies, 'heavy': 4 studies), study-weighted MSE of lnRR on the "
    "training studies; free parameters (2): regrowth rate r (0.88-1.46) and the oil-dose scale: for PM-L2 the SCAT peak reduction of the subset's class "
    "(heavy 0.69-1.0, oiled_all 0.2-1.0, the table low/high), for PM-L the PAH EC50 (10-200 mg/kg, PM2 low/high).  Scored exactly as X-PM2/X-PM4 "
    "(study-weighted metrics versus M0, GB1-GB4 descriptive).",
    "D9 (C-BENCH PAH): per frozen whole-station fold (5 folds), calibrate on the cells of the other four folds' stations (target: observed ln PAH "
    "change from t0, 'obs'), predict the held-out fold's cells; scored as X-C3 / X-PM4 on the 69 later intervals (primary) and the change scale "
    "(secondary), comparators C0, C1 (B_emp_fold), H0r unchanged, GC1-GC3 unchanged.  Free parameters (3): k_bio early (tau < 1.5 yr after the spill), k_bio "
    "late, and the mixing depth (burial dilution = accretion / depth; the 'burial scale').  The PM-L2 base uses ONE hopane-normalised rate (1.0 yr-1) "
    "in X-PM4; here it is split into two rates that both START at 1.0 (this reproduces PM-L2 exactly at the frozen start, asserted).  Bounds: k 0.3-3.0 "
    "(table range of the hopane-normalised rate) for PM-L2 and for PM-L late; PM-L early 2.78-4.58 (PM2 table low/high); mixing depth 0.01-0.05 m (PM2 "
    "table 1-5 cm).  Station-fold leakage: no cell of a held-out station enters its own fold's calibration.",
    "D10 (statistics): sklearn R2/RMSE/MAE, bias (pred - obs), scipy Spearman; 90% cluster bootstrap (2000 draws, seed 0) with clusters = 2 km block "
    "(erosion), site (vegetation), study (B-BENCH) and station (C-BENCH); dR2 versus the uncalibrated base and versus the trained comparators on "
    "identical rows; gate analogues are descriptive only; an independent sklearn recompute from the saved prediction files is written.",
    "D11 (comparators, nothing refit): erosion X-P0 E0/E2 OLS, X-LT5 E0 OLS and E8_nooil STACK, X-LT6 EPH HGBR_L1_Mono (training set b); vegetation X-B2 "
    "A1 and F HGBR_L1 / ExtraTrees (temporal and LOBO); B-BENCH M0; C-BENCH C0, C1, H0r.  No Texas outcome data (TXY), EVTHD or Refugio data were read.",
]


# =================================================================== optimiser
def calibrate(resid_fn, names, lo, hi, p_frozen, starts_u=None, max_nfev=MAX_NFEV):
    """Bounded least squares in the unit box.  resid_fn(p) -> residual vector (prediction - target, possibly weighted).  Returns a dict."""
    lo, hi, p0 = (np.asarray(v, float) for v in (lo, hi, p_frozen))
    assert (hi > lo).all() and ((p0 >= lo - 1e-12) & (p0 <= hi + 1e-12)).all(), "frozen value outside its bounds"
    k = len(names)
    to_p = lambda u: lo + np.clip(u, 0.0, 1.0) * (hi - lo)                       # noqa: E731
    u0 = (np.clip(p0, lo, hi) - lo) / (hi - lo)
    if starts_u is None:
        alt = np.where(np.arange(k) % 2 == 0, 0.85, 0.15)
        starts_u = [u0, np.full(k, 0.15), np.full(k, 0.5), np.full(k, 0.85), alt]
    fits, nfev = [], 0
    for s in starts_u:
        r = least_squares(lambda u: resid_fn(to_p(u)), np.asarray(s, float), bounds=(0.0, 1.0), method="trf", diff_step=2e-3,
                          ftol=1e-8, xtol=1e-6, max_nfev=max_nfev)
        loss = float(np.mean(np.asarray(resid_fn(to_p(r.x))) ** 2))
        fits.append((loss, r.x, r.status))
        nfev += int(r.nfev)
    loss0 = float(np.mean(np.asarray(resid_fn(p0)) ** 2))
    ls = np.array([f[0] for f in fits])
    best = int(np.flatnonzero(ls <= ls.min() * (1.0 + 1e-6) + 1e-12)[0])          # first start within 1e-6 (relative) of the minimum: frozen wins ties
    u = fits[best][1]
    p = to_p(u)
    at = ["lower" if x <= 1e-4 else "upper" if x >= 1 - 1e-4 else "" for x in u]
    return {"names": list(names), "p": p, "p_frozen": p0, "lo": lo, "hi": hi, "loss_calibrated": fits[best][0], "loss_frozen": loss0,
            "start_chosen": best, "start_losses": [f[0] for f in fits], "at_bound": at, "nfev": nfev, "status": int(fits[best][2])}


def cal_rows(endpoint, base, protocol, fold, res, n_rows, target):
    out = []
    for i, nm in enumerate(res["names"]):
        out.append({"endpoint": endpoint, "base": base, "protocol": protocol, "fold": fold, "param": nm, "frozen": res["p_frozen"][i],
                    "lower": res["lo"][i], "upper": res["hi"][i], "calibrated": res["p"][i], "at_bound": res["at_bound"][i],
                    "calibration_MSE_frozen": res["loss_frozen"], "calibration_MSE_calibrated": res["loss_calibrated"],
                    "start_chosen": res["start_chosen"], "n_calibration_rows": n_rows, "calibration_target": target, "nfev_total": res["nfev"]})
    return out


# =================================================================== row definitions (calibration vs validation)
def temporal_split_masks(year_t1, cut=2017):
    """CRMS pairs: calibration t+1 <= cut, validation t+1 > cut (X-B2 temporal protocol).  The two masks are disjoint and exhaustive."""
    t1 = np.asarray(year_t1)
    cal, val = t1 <= cut, t1 > cut
    assert not (cal & val).any() and (cal | val).all()
    return cal, val


def heldout_masks(group, held):
    """Leave-one-group-out: (calibration rows = every other group, held-out rows); disjoint and exhaustive."""
    g = np.asarray(group)
    cal, te = g != held, g == held
    assert not (cal & te).any() and (cal | te).all()
    return cal, te


# =================================================================== metrics helpers
def stats(y, p):
    return X4.stats(y, p)


def boot_r2(y, p, grp):
    return X4.block_boot_r2(y, p, grp)


def boot_dr2(y, pa, pb, grp):
    return X1.block_boot_dr2(y, pa, pb, grp)


# =================================================================== erosion
def make_ero_predictor(spec, cfg, mask=None):
    """Closure P -> predicted retreat (m/yr) for the rows of `spec` (optionally a boolean row mask); identical numerics to
    X4.erosion_predict, but the inputs are prepared once.  Calibrated parameters enter only through P."""
    df0 = spec["df"]
    mask = np.ones(len(df0), bool) if mask is None else np.asarray(mask, bool)
    df = df0[mask].reset_index(drop=True)
    P0 = cfg["P"]
    z = df.elev_land_used_m if cfg["elev"] == "land" else df.elev_p90_m
    alpha0 = df.basin.map(X4.VAL_ALPHA0).fillna(X4.VAL_ALPHA0["_other"]) if cfg["power"] == "valentine" else None
    pw = {"e2": lambda: df.wave_power_onshore_w_m, "gated": lambda: df.p_onshore_gated_w_m, "hourly": lambda: df.p_onshore_ungated_hourly_w_m,
          "valentine": lambda: alpha0 * df.p_onshore_ungated_d08_w_m, "everett": lambda: 2.0 * df.p_onshore_gated_w_m}[cfg["power"]]()
    rslr = X1.nearest_gauge_rslr(df.lat.to_numpy(float), df.lon.to_numpy(float), X1.GAUGES)
    D0 = df.mhw_navd88_m.to_numpy(float) - z.to_numpy(float) - spec["shift"] * rslr / 1000.0
    tr = df.mn_tidal_range_m.to_numpy(float)
    C0 = X1.c0_from_oil(df.max_oiling, P0)
    f0 = np.asarray(spec["f0"], float)[mask]
    st0 = S.init_state(D0, f0, C0, tidal_range_m=tr, P=P0)
    fo = {"rslr_mm_yr": rslr, "tidal_range_m": tr, "power_onshore_w_m": pw.to_numpy(float)}
    if "forcing_fn" in cfg:
        fo.update(cfg["forcing_fn"](df))
    yrs = spec["years"]
    n_arr = np.broadcast_to(np.asarray(yrs)[mask] if np.ndim(yrs) else np.asarray(yrs), (len(df),))
    flags = cfg.get("flags")

    def predict(P):
        pred = np.full(len(df), np.nan)
        for n in np.unique(n_arr):
            m = n_arr == n
            sub = {k: v[m] for k, v in st0.items()}
            fe = {k: (v[m] if np.ndim(v) else v) for k, v in fo.items()}
            st, _ = S.simulate(sub, fe, P, int(n), flags)
            pred[m] = S.predicted_rate_m_yr(sub["f"], st["f"], n)
        return pred
    return predict


def with_theta(P, theta: dict) -> dict:
    out = dict(P)
    for nm, v in theta.items():
        out[ERO_KEYS[nm]] = float(v)
    return out


def extra_specs(specs, ex, tab):
    """HIST / LANDSAT calibration specs for the extra-basin cohort cells (same row rules as the original-basin HIST / LANDSAT specs)."""
    h = pd.concat([pd.read_csv(X1.EXTRA / b / "cell_history_features.csv")[["cell", "hist_land_frac_1985", "hist_land_frac_1999"]] for b in X1.EXTRA_BASINS])
    e = ex.reset_index(drop=True).merge(h, on="cell", how="left", validate="1:1")
    out = {}
    for name, fcol, ycol in (("HIST_X", "hist_land_frac_1985", "hist_loss_rate_cell"), ("LANDSAT_X", "hist_land_frac_1999", "pre_rate")):
        key = "HIST" if name == "HIST_X" else "LANDSAT"
        sub = e[e[fcol].notna() & e[ycol].notna()].reset_index(drop=True)
        sub = X4.attach_cells(sub, tab, X4.WINDOW_OF[key])
        out[name] = dict(df=sub, f0=sub[fcol].to_numpy(float), years=X1.YEARS[key], shift=X1.ELAPSED[key], y=sub[ycol].to_numpy(float),
                         basin=sub.basin.to_numpy(), grp=sub.block.to_numpy(), unit=sub.cell.to_numpy())
    return out


def erosion_bases(P1, P_shared, G, tbl_ssc, v):
    """cfg and bounds of the three erosion bases."""
    ero = lambda g: G[g]["P"]                                                    # noqa: E731
    dose = G["DOSE"]["forcing_fn"]
    cpra = [v[f"cpra2017_retreat_regression_{k}_slope"] for k in ("saline", "brackish", "intermediate", "fresh")]
    _, RNG, _ = S.load_params([X1.PM / "parameters.csv"], X1.FROZEN_SHA)
    gam, drn, ssc_l = RNG["erodibility_gamma"], RNG["drown_rate_per_yr"], RNG["ssc_mg_l"]
    ssc_m = (float(tbl_ssc.low), float(tbl_ssc.high))
    cfg = {"PM-L2": dict(elev="land", power="e2", P=ero("SED")(ero("ERO-CPRA")(P_shared)), forcing_fn=dose),
           "PM-L": dict(elev="proxy", power="e2", P=P1),
           "PM-L2 [Valentine]": dict(elev="land", power="valentine", P=ero("SED")(ero("ERO-VAL")(P_shared)), forcing_fn=dose)}
    bounds = {"PM-L2": {"edge": (min(cpra), max(cpra)), "gamma": gam, "drown": drn, "ssc": ssc_m},
              "PM-L": {"edge": RNG["alpha_marani_m2_yr_per_w_m"], "gamma": gam, "drown": drn, "ssc": ssc_l},
              "PM-L2 [Valentine]": {"edge": (0.5, 2.0), "gamma": gam, "drown": drn, "ssc": ssc_m}}
    return cfg, bounds


def fit_erosion(base_cfg, bnd, cal_specs, mask_fns=None):
    """Calibrate the 4 erosion parameters on a list of (spec, mask) calibration sets.  Returns (result dict, n rows, predictors)."""
    preds, ys = [], []
    for sp, mk in cal_specs:
        preds.append(make_ero_predictor(sp, base_cfg, mk))
        ys.append(np.asarray(sp["y"], float)[np.ones(len(sp["y"]), bool) if mk is None else np.asarray(mk, bool)])
    y = np.concatenate(ys)
    P0 = base_cfg["P"]

    def resid(p):
        P = with_theta(P0, dict(zip(ERO_NAMES, p)))
        r = np.concatenate([f(P) for f in preds]) - y
        assert np.isfinite(r).all()
        return r
    lo = [bnd[n][0] for n in ERO_NAMES]
    hi = [bnd[n][1] for n in ERO_NAMES]
    p0 = [P0[ERO_KEYS[n]] for n in ERO_NAMES]
    return calibrate(resid, ERO_NAMES, lo, hi, p0), len(y)


def erosion_table(specs, preds, comp, unc_key, datasets, protocol, base):
    """Leaderboard rows: every variant in preds (dict variant -> dataset -> array) on the datasets, dR2 versus the uncalibrated variant
    and, for every saved trained comparator, dR2 on the identical rows."""
    rows, pbs, longs = [], [], []
    for ds in datasets:
        sp = specs[ds]
        y, grp, basin, unit = sp["y"], sp["grp"], sp["basin"], sp["unit"]
        for var, pr in preds.items():
            p = pr[ds]
            assert np.isfinite(p).all(), (ds, var)
            lo, hi = boot_r2(y, p, grp)
            r = {"protocol": protocol, "base": base, "dataset": ds, "variant": var, "comparator": "", **stats(y, p), "R2_lo90": lo, "R2_hi90": hi}
            if var != unc_key:
                d, dlo, dhi = boot_dr2(y, p, preds[unc_key][ds], grp)
                r.update(dR2_vs_uncalibrated=d, dR2_vs_uncalibrated_lo90=dlo, dR2_vs_uncalibrated_hi90=dhi)
            rows.append(r)
            for b in np.unique(basin):
                m = basin == b
                pbs.append({"protocol": protocol, "base": base, "dataset": ds, "variant": var, "basin": b, **stats(y[m], p[m])})
            longs.append(pd.DataFrame({"protocol": protocol, "base": base, "dataset": ds, "variant": var, "unit": unit, "y": y, "pred": p}))
        for (dn, cname), cp in comp.items():
            if dn != ds:
                continue
            ix = pd.Series(unit).isin(cp.index).to_numpy()
            cpv = cp.loc[unit[ix]].to_numpy()
            rows.append({"protocol": protocol, "base": base, "dataset": ds, "variant": "COMPARATOR (trained, saved): " + cname, "comparator": cname, **stats(y[ix], cpv)})
            for var, pr in preds.items():
                d, dlo, dhi = boot_dr2(y[ix], pr[ds][ix], cpv, grp[ix])
                rows.append({"protocol": protocol, "base": base, "dataset": ds, "variant": f"{var} (same rows as comparator)", "comparator": cname,
                             **stats(y[ix], pr[ds][ix]), "dR2_vs_comparator": d, "dR2_vs_comparator_lo90": dlo, "dR2_vs_comparator_hi90": dhi})
    return pd.DataFrame(rows), pd.DataFrame(pbs), pd.concat(longs, ignore_index=True)


# =================================================================== vegetation
class VegModel:
    """Single annual step of the simulator on the X-B2 pairs with the X-PM4 inputs; parameters via theta (dict)."""

    def __init__(self, inp, site_elev, Pv, dmode, icm):
        self.P, self.n = dict(Pv), len(inp)
        tr = inp.mn_tidal_range_m.to_numpy(float)
        D, self.src = X4.veg_depth(inp, site_elev, dmode)
        self.bad = ~np.isfinite(D) | ~np.isfinite(tr) | (tr <= 0)
        self.D = np.where(self.bad, 0.0, D)
        self.tr = np.where(self.bad, 0.3, tr)
        self.cover_t = inp.cover_t.to_numpy(float)
        s50 = np.array([Pv[f"salinity_stress_S50_{X3.S50_KEY[m]}"] for m in inp.marsh_type_base])
        self.s50, self.sal = s50, np.nan_to_num(inp.sal_gs_mean_t.to_numpy(float), nan=0.0)
        self.beq_mult = None
        if icm is not None:
            dl = X4.icm_depth_limit(inp.sal_gs_mean_t.to_numpy(float), icm)
            depth = inp.wlm_gs_mean_t.to_numpy(float)
            self.beq_mult = np.where(np.isfinite(dl) & np.isfinite(depth) & (depth >= dl), 0.0, 1.0)
        self.cap = None
        self._sal_raw = inp.sal_gs_mean_t.to_numpy(float)
        a, b, c = Pv["mem_a"], Pv["mem_b"], Pv["mem_c"]
        self.dopt0, self.bm, self.w0 = -a / (2 * b), c - a * a / (4 * b), float(np.sqrt((c - a * a / (4 * b)) / (-b)))
        self.p_frozen = {"r": Pv["regrowth_rate_logistic_spartina_alterniflora"], "sshift": 1.0, "dopt": self.dopt0, "w": self.w0, "cscale": 1.0}

    def set_cap(self, icm_all):
        """ICM 99.5th-percentile depth limit as an upper bound of the zero-biomass depth (relative depth below MHW); no limit without salinity."""
        dl = X4.icm_depth_limit(self._sal_raw, icm_all)
        cap = dl / self.tr + 0.5
        self.cap = np.where(np.isfinite(cap), cap, np.inf)

    def predict(self, theta: dict) -> np.ndarray:
        P = dict(self.P)
        th = {**self.p_frozen, **theta}
        cap = np.inf if self.cap is None else self.cap
        w = np.maximum(np.minimum(th["w"], cap - th["dopt"]), 1e-3) * np.ones(self.n)
        bm, dopt = self.bm, th["dopt"]
        P["mem_a"], P["mem_b"], P["mem_c"] = 2 * bm * dopt / w ** 2, -bm / w ** 2, bm * (1.0 - dopt ** 2 / w ** 2)
        P["mem_D_zero_biomass_high"] = dopt + w
        P["regrowth_rate_logistic_spartina_alterniflora"] = th["r"]
        bref = P["mem_bmax_kg_m2"] * th["cscale"]
        P["mem_bmax_kg_m2"] = bref
        B0 = np.maximum(self.cover_t / 100.0, X3.SEED_FRAC) * bref
        st = S.init_state(self.D, np.ones(self.n), 0.0, B0=B0, tidal_range_m=self.tr, P=P)
        sf = 1.0 / (1.0 + (self.sal / (self.s50 * th["sshift"])) ** P["salinity_stress_exponent_n"])
        fo = {"rslr_mm_yr": np.zeros(self.n), "tidal_range_m": self.tr, "power_onshore_w_m": np.zeros(self.n), "salinity_factor": sf}
        if self.beq_mult is not None:
            fo["beq_multiplier"] = self.beq_mult
        new, _ = S.step(st, fo, P, None, 1.0)
        cover1 = 100.0 * np.minimum(1.0, new["B"] / bref)
        return np.clip(np.where(self.bad, self.cover_t, cover1), 0, 100)


def fit_veg(model: VegModel, y_dcover, rows_mask, names):
    m = np.asarray(rows_mask, bool)
    y = np.asarray(y_dcover, float)[m]

    def resid(p):
        r = (model.predict(dict(zip(names, p))) - model.cover_t)[m] - y
        assert np.isfinite(r).all()
        return r
    return calibrate(resid, names, [VEG_BOUNDS[n][0] for n in names], [VEG_BOUNDS[n][1] for n in names], [model.p_frozen[n] for n in names]), int(m.sum())


# =================================================================== B-BENCH
def bbench_theta_to_inputs(base, subset, Pv, dose, theta):
    """Return (P, dose) for a (r, dose-scale) theta."""
    P = dict(Pv)
    P["regrowth_rate_logistic_spartina_alterniflora"] = float(theta[0])
    if dose is None:
        P["oil_ec50_mg_kg"] = float(theta[1])
        return P, None
    d = dict(dose)
    d["Heavy" if subset == "heavy" else "oiled_all"] = float(theta[1])
    return P, d


def bbench_dose_bounds(base_has_dose, subset, dose_tbl):
    if not base_has_dose:
        return (10.0, 200.0)                                    # PM2 table low/high of oil_mortality_dose_response_PAH_C50
    return (0.69, 1.0) if subset == "heavy" else (0.2, 1.0)     # table low/high: heavy edge peak reduction / all-oiled range


def bbench_loso(units, Pc, Pv, dose, name, base_label, n_boot):
    """Leave-one-study-out calibrated B-BENCH predictions (subset, unit, pred_lnRR) plus the parameter rows."""
    preds, cal = [], []
    for subset in ("all", "heavy"):
        u = units[units.subset == subset].reset_index(drop=True)
        studies = sorted(u.study.unique())
        theta0 = (Pv["regrowth_rate_logistic_spartina_alterniflora"],
                  Pv["oil_ec50_mg_kg"] if dose is None else (dose["Heavy"] if subset == "heavy" else dose["oiled_all"]))
        lo = [VEG_BOUNDS["r"][0], bbench_dose_bounds(dose is not None, subset, None)[0]]
        hi = [VEG_BOUNDS["r"][1], bbench_dose_bounds(dose is not None, subset, None)[1]]
        for st in studies:
            tr_ = u[u.study != st]
            te = u[u.study == st]
            w = 1.0 / tr_.groupby("study").unit.transform("size").to_numpy(float)
            inp_tr = X2.bbench_sim_inputs(tr_)

            def resid(p, inp_tr=inp_tr, tr_=tr_, w=w):
                P, d = bbench_theta_to_inputs(base_label, subset, Pv, dose, p)
                sim, _ = X4.simulate_bbench4(inp_tr, Pc, P, d)
                return (sim.pred_lnRR.to_numpy() - tr_.lnRR.to_numpy(float)) * np.sqrt(w)
            res = calibrate(resid, ("r", "dose_scale"), lo, hi, theta0)
            P, d = bbench_theta_to_inputs(base_label, subset, Pv, dose, res["p"])
            sim, _ = X4.simulate_bbench4(X2.bbench_sim_inputs(te), Pc, P, d)
            preds.append(sim.assign(subset=subset))
            cal += cal_rows("bbench", base_label, "LOSO", f"{subset}|{st}", res, len(tr_), "lnRR (study-weighted MSE)")
    return pd.concat(preds, ignore_index=True), cal


# =================================================================== C-BENCH
def cbench_vec(rows, P, dose):
    """Vectorised copy of X4.pah_trajectory4 + simulate_cbench4 for many cells at once (identical numerics; asserted in main)."""
    n = len(rows)
    tr = 0.3
    dopt = P["mem_Dopt"] * tr
    t0, t = rows.t0.to_numpy(float), rows.t.to_numpy(float)
    c0 = np.exp(rows.ln_pah0.to_numpy(float)) / 1000.0
    st = S.init_state(np.full(n, dopt), np.ones(n), c0, tidal_range_m=tr, P=P)
    st["B"] = np.full(n, float(S.mem_alizad(dopt, tr, P)))
    nst = np.array([int(round((b - a) / X3.DT)) for a, b in zip(t0, t)])
    tau = t0.copy()
    red = None if dose is None else np.where(rows.oil_class.to_numpy() == "heavy", dose["Heavy"], dose["Moderate"]).astype(float)
    base = {"rslr_mm_yr": np.zeros(n), "tidal_range_m": np.full(n, tr), "power_onshore_w_m": np.zeros(n),
            "accretion_ref_m_yr": np.full(n, P["accretion_louisiana_median"] / 100.0)}
    if red is not None:
        base.update(oil_peak_reduction=red, oil_c_ref=np.maximum(c0, 1e-12))
    for j in range(int(nst.max()) if n else 0):
        act = j < nst
        k = np.full(n, P["pah_k_override"]) if "pah_k_override" in P else X3.k_pah(tau + X3.DT / 2, P)
        new, _ = S.step(st, {**base, "pah_k_bio_per_yr": k}, P, None, X3.DT)
        new["D"] = np.full(n, dopt)
        st = {key: np.where(act, new[key], st[key]) for key in st}
        tau = np.where(act, tau + X3.DT, tau)
    return np.log(np.maximum(st["C"], 1e-300) / c0)


def cbench_P(Pv, theta):
    P = dict(Pv)
    P.pop("pah_k_override", None)
    P["pah_loss_rate_early_surface"], P["pah_loss_rate_long_term_marsh"], P["pah_mix_depth_m"] = (float(x) for x in theta)
    return P


def cbench_loso_folds(Pc, Pv, dose, base_label, k_early_bounds, p0):
    """Station-fold calibration; returns (long sim table (station, t, pred_change), parameter rows)."""
    sims, cal = [], []
    for f in sorted(Pc.fold.unique()):
        tr_ = Pc[Pc.fold != f].reset_index(drop=True)
        te = Pc[Pc.fold == f].reset_index(drop=True)
        assert not set(tr_.station) & set(te.station), "station leakage between calibration and held-out folds"
        y = tr_.obs.to_numpy(float)

        def resid(p, tr_=tr_, y=y):
            r = cbench_vec(tr_, cbench_P(Pv, p), dose) - y
            assert np.isfinite(r).all()
            return r
        res = calibrate(resid, PAH_NAMES, [k_early_bounds[0], 0.3, MIX_BOUNDS[0]], [k_early_bounds[1], 3.0, MIX_BOUNDS[1]], p0)
        sim = X4.simulate_cbench4(X2.cbench_sim_inputs(te), cbench_P(Pv, res["p"]), dose)
        sims.append(sim)
        cal += cal_rows("cbench", base_label, "station-fold", f"fold{f}", res, len(tr_), "ln PAH change from t0 (obs)")
    return pd.concat(sims, ignore_index=True), cal


# =================================================================== main
def sk_recompute(df, y, p, **keys):
    return {**keys, "n": len(df), "R2": r2_score(df[y], df[p]), "RMSE": float(np.sqrt(mean_squared_error(df[y], df[p]))), "MAE": mean_absolute_error(df[y], df[p])}


def main(dev: bool = False) -> None:
    t_start = time.time()
    out_dir = (ROOT / "results" / "v8_3_experiments" / "x_pm5_dev") if dev else OUT
    out_dir.mkdir(parents=True, exist_ok=True)
    # ---- frozen inputs (hashes pinned; X-PM4 context rebuilt exactly as X-PM4 main)
    P1, RNG, shas = S.load_params([X1.PM / "parameters.csv"], X1.FROZEN_SHA)
    P2, _, sh2 = S.load_params([X3.PM2])
    assert sh2["parameters.csv"] == X3.FROZEN["parameters.csv@pm2"]
    Pveg, _ = X3.build_params()
    P_shared = S.apply_shared_mem({**P1, **{k: P2[k] for k in X4.MEM_KEYS}}, "alizad")
    assert S.sha256_file(X4.PAR4) == X4.PAR4_SHA
    tbl = pd.read_csv(X4.PAR4)
    G, mapping = X4.local_groups(tbl, P1, Pveg)
    v = X4.table_values(tbl)
    ssc_row = tbl[tbl.name == "ssc_marsh_inorganic_flood_tide"].iloc[0]
    ero_cfg, ero_bnd = erosion_bases(P1, P_shared, G, ssc_row, v)
    tab = X4.load_pm4_tables()
    specs = X4.build_erosion_specs()
    X4.attach_all(specs, tab)
    ex = X1.load_extra_cohort()
    specs.update(extra_specs(specs, ex, tab))
    Pv_loc = G["SED"]["P"](Pveg)
    icm = G["VEG-ICM"]["icm"]
    d = X2.load_veg_pairs()
    inp = X2.veg_sim_inputs(d)
    t1 = d.year_t1.to_numpy() if "year_t1" in d else None
    assert t1 is not None
    cal_mask_T, _val_T = temporal_split_masks(t1)
    # ---- row definitions (counts only; no outcome) written BEFORE any calibration
    orig_basins = specs["HIST"]["basin"]
    rowdef = {"erosion_calibration_HIST_original": int(len(specs["HIST"]["y"])), "erosion_calibration_HIST_extra": int(len(specs["HIST_X"]["y"])),
              "erosion_calibration_LANDSAT_original": int(len(specs["LANDSAT"]["y"])), "erosion_calibration_LANDSAT_extra": int(len(specs["LANDSAT_X"]["y"])),
              "erosion_LOBO_calibration_HIST_original_by_heldout": {b: int((orig_basins != b).sum()) for b in ORIG},
              "erosion_validation": {k: int(len(specs[k]["y"])) for k in ("PBENCH", "LT", "T3cell", "T3km", "EXTRA")},
              "veg_temporal_calibration_pairs_t1_le_2017": int(cal_mask_T.sum()), "veg_temporal_validation_pairs_t1_ge_2018": int((~cal_mask_T).sum()),
              "veg_LOBO_pairs_by_basin": {k: int(x) for k, x in d.basin.value_counts().items()},
              "bbench_units": {s: int((X2.load_bbench().subset == s).sum()) for s in ("all", "heavy")},
              "cbench_cells": int(len(X2.load_cbench())), "cbench_later_intervals": 69}
    bounds_rep = {"erosion": {b: {n: list(map(float, x)) for n, x in ero_bnd[b].items()} for b in ero_bnd},
                  "veg": {k: list(map(float, x)) for k, x in VEG_BOUNDS.items()}, "veg_sets": {k: list(x) for k, x in VEG_SETS.items()},
                  "pah": {"k_early_PM-L2": [0.3, 3.0], "k_early_PM-L": [2.78, 4.58], "k_late": [0.3, 3.0], "mix_depth_m": list(MIX_BOUNDS)},
                  "bbench": {"r": list(VEG_BOUNDS["r"]), "dose_PM-L2_heavy": [0.69, 1.0], "dose_PM-L2_all": [0.2, 1.0], "dose_PM-L_EC50": [10.0, 200.0]}}
    summary = {"experiment": "X-PM5", "decisions": ["D19", "D20"], "stage": "pre-calibration", "DEVIATIONS": DEVIATIONS,
               "bases": {"primary": PRIMARY, "secondary_post_selection": ["PM-L", "PM-L2 [Valentine] (erosion only)"]},
               "calibrated_parameters_per_endpoint": {"erosion": list(ERO_NAMES), "vegetation_primary_VA": list(VEG_SETS["VA"]),
                                                      "vegetation_sensitivity_VB": list(VEG_SETS["VB"]), "bbench": ["r", "dose_scale"], "cbench": list(PAH_NAMES)},
               "bounds": bounds_rep, "objective": "MSE of the endpoint's own calibration target (study-weighted for B-BENCH)",
               "optimiser": "scipy.optimize.least_squares method='trf' bounded; starts = frozen + 4 fixed unit-box starts; lowest calibration loss kept",
               "row_definitions": rowdef, "param_sha256": {"v8_3_pm4_params/parameters.csv": X4.PAR4_SHA, "v8_3_pm_params/parameters.csv": shas["parameters.csv"],
                                                              "v8_3_pm2_params/parameters.csv": sh2["parameters.csv"]},
               "written_utc": time.strftime("%FT%TZ", time.gmtime())}
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    print("pre-calibration summary written", flush=True)

    cal_all = []
    # =============================================================== EROSION
    pm4_pred = pd.read_csv(EXP / "x_pm4" / "erosion_predictions_all_variants.csv.gz")
    comp = X4.load_comparators(specs)
    VAL_DS = ("PBENCH", "LT", "T3cell", "T3km", "EXTRA")
    B_DS = ("PBENCH", "LT", "T3cell", "T3km")
    base_to_x4 = {"PM-L2": "PM-L2", "PM-L": "PM-L", "PM-L2 [Valentine]": "PM-L2 [alt erosion law: Valentine]"}
    tabs, pbs_all, longs_all, fit_rows = [], [], [], []
    for base in BASES:
        cfg, bnd = ero_cfg[base], ero_bnd[base]
        P0 = cfg["P"]
        # uncalibrated predictions through the closure; assert identity with the saved X-PM4 predictions (identical rows, identical numerics)
        unc = {}
        for ds in ("PBENCH", "LT", "T3cell", "EXTRA", "HIST", "LANDSAT"):
            unc[ds] = make_ero_predictor(specs[ds], cfg)(P0)
        s_ = pd.DataFrame({"u1": specs["T3km"]["u1_cells"], "p": unc["T3cell"]}).groupby("u1").p.mean()
        unc["T3km"] = s_.loc[specs["T3km"]["unit"]].to_numpy()
        sv = pm4_pred[pm4_pred.variant == base_to_x4[base]]
        for ds in VAL_DS + ("HIST", "LANDSAT"):
            g = sv[sv.dataset == ds].set_index("unit")
            assert len(g) == len(specs[ds]["unit"]) and (g.index.to_numpy() == specs[ds]["unit"]).all(), (base, ds, "rows differ from X-PM4")
            assert float(np.abs(g.pred.to_numpy() - unc[ds]).max()) < 1e-4 and np.allclose(g.y.to_numpy(), specs[ds]["y"], atol=1e-4), (base, ds)
        print("erosion", base, "uncalibrated reproduces X-PM4", flush=True)
        nm_unc = f"{base} uncalibrated"
        # ---- (A) HIST all basins; (C) Landsat
        for proto, (s1, s2), lab in (("A", ("HIST", "HIST_X"), "USGS HIST 1985-2009 (all original + extra-basin cells)"),
                                     ("C", ("LANDSAT", "LANDSAT_X"), "Landsat 1999-2008 (all original + extra-basin cells)")):
            res, n_ = fit_erosion(cfg, bnd, [(specs[s1], None), (specs[s2], None)])
            cal_all += cal_rows("erosion", base, proto, "all", res, n_, lab)
            Pc = with_theta(P0, dict(zip(ERO_NAMES, res["p"])))
            cp = {ds: make_ero_predictor(specs[ds], cfg)(Pc) for ds in ("PBENCH", "LT", "T3cell", "EXTRA")}
            s_ = pd.DataFrame({"u1": specs["T3km"]["u1_cells"], "p": cp["T3cell"]}).groupby("u1").p.mean()
            cp["T3km"] = s_.loc[specs["T3km"]["unit"]].to_numpy()
            nm = f"{base} calibrated ({proto})"
            t_, p_, l_ = erosion_table(specs, {nm_unc: {k: unc[k] for k in VAL_DS}, nm: cp}, comp, nm_unc, VAL_DS, proto, base)
            tabs.append(t_); pbs_all.append(p_); longs_all.append(l_)
            # in-sample calibration-period fit (descriptive, NOT validation)
            for ds_cal in (s1, s2):
                pf = make_ero_predictor(specs[ds_cal], cfg)
                fit_rows.append({"protocol": proto, "base": base, "calibration_set": ds_cal, "variant": nm_unc, **stats(specs[ds_cal]["y"], pf(P0))})
                fit_rows.append({"protocol": proto, "base": base, "calibration_set": ds_cal, "variant": nm, **stats(specs[ds_cal]["y"], pf(Pc))})
            print("erosion", base, proto, dict(zip(ERO_NAMES, np.round(res["p"], 4))), res["at_bound"], f"MSE {res['loss_frozen']:.3f}->{res['loss_calibrated']:.3f}", flush=True)
        # ---- (B) LOBO on the original basins
        cpB = {ds: np.full(len(specs[ds]["y"]), np.nan) for ds in B_DS if ds != "T3km"}
        for hb in ORIG:
            cmask, _ = heldout_masks(specs["HIST"]["basin"], hb)
            sets = [(specs["HIST"], cmask), (specs["HIST_X"], None)]
            res, n_ = fit_erosion(cfg, bnd, sets)
            cal_all += cal_rows("erosion", base, "B", f"heldout={hb}", res, n_, "USGS HIST 1985-2009 in the two other original basins + extra basins")
            Pc = with_theta(P0, dict(zip(ERO_NAMES, res["p"])))
            for ds in cpB:
                m = specs[ds]["basin"] == hb
                cpB[ds][m] = make_ero_predictor(specs[ds], cfg, m)(Pc)
            print("erosion", base, "B", hb, dict(zip(ERO_NAMES, np.round(res["p"], 4))), res["at_bound"], f"MSE {res['loss_frozen']:.3f}->{res['loss_calibrated']:.3f}", flush=True)
        s_ = pd.DataFrame({"u1": specs["T3km"]["u1_cells"], "p": cpB["T3cell"]}).groupby("u1").p.mean()
        cpB["T3km"] = s_.loc[specs["T3km"]["unit"]].to_numpy()
        t_, p_, l_ = erosion_table(specs, {nm_unc: {k: unc[k] for k in B_DS}, f"{base} calibrated (B, LOBO)": cpB}, comp, nm_unc, B_DS, "B", base)
        tabs.append(t_); pbs_all.append(p_); longs_all.append(l_)
    ero_lead = pd.concat(tabs, ignore_index=True)
    ero_lead.to_csv(out_dir / "erosion_leaderboard.csv", index=False, float_format="%.6g")
    pd.concat(pbs_all).to_csv(out_dir / "erosion_per_basin.csv", index=False, float_format="%.6g")
    ero_long = pd.concat(longs_all, ignore_index=True)
    ero_long.to_csv(out_dir / "erosion_predictions.csv.gz", index=False, float_format="%.6g")
    pd.DataFrame(fit_rows).to_csv(out_dir / "erosion_calibration_period_fit_insample.csv", index=False, float_format="%.6g")
    pd.DataFrame(cal_all).to_csv(out_dir / "calibrated_parameters.csv", index=False, float_format="%.8g")

    # =============================================================== VEGETATION
    veg_cfg = {"PM-L2": ("hyd", Pv_loc, icm), "PM-L": ("proxy", Pveg, None)}
    ctx = X2.load_veg_context(d)
    xb2 = pd.read_csv(EXP / "x_b2" / "heldout_predictions.csv")
    xt = xb2[xb2.protocol == "temporal"][["site", "year_t", "year_t1", "obs", "pred_A1", "pred_F:HGBR_L1"]]
    val_idx = np.flatnonzero(~cal_mask_T)
    dv = d.iloc[val_idx][["site", "year_t", "year_t1", "dcover", "basin", "cover_t"]].reset_index(drop=True)
    jt = dv.merge(xt, on=["site", "year_t", "year_t1"], how="left", validate="1:1")
    assert len(jt) == 2599 and jt.obs.notna().all() and np.allclose(jt.obs, jt.dcover), "temporal validation rows differ from X-B2"
    veg_rows, veg_pred, veg_cal = [], [], []
    saved_pm4 = pd.read_csv(EXP / "x_pm4" / "veg_xb2_predictions_all_variants.csv.gz")
    for base, (dm, Pv, ic) in veg_cfg.items():
        mdl = VegModel(inp, tab["site"], Pv, dm, ic)
        mdl.set_cap(icm)
        unc_cover = mdl.predict({})
        sv = saved_pm4[saved_pm4.variant == base].set_index(["site", "year_t"]).loc[list(zip(d.site, d.year_t))]
        assert float(np.abs((unc_cover - mdl.cover_t) - sv.pred_dcover.to_numpy()).max()) < 1e-3, f"{base} vegetation not reproduced"
        unc_d = unc_cover - mdl.cover_t
        sets = [("VA", VEG_SETS["VA"])] + ([("VB", VEG_SETS["VB"])] if base == "PM-L2" else [])
        for sname, names in sets:
            res, n_ = fit_veg(mdl, d.dcover.to_numpy(), cal_mask_T, names)
            veg_cal += cal_rows("vegetation", base, f"temporal ({sname})", "all", res, n_, "dcover, pairs with t+1 <= 2017")
            pc = mdl.predict(dict(zip(names, res["p"]))) - mdl.cover_t
            vm = ~cal_mask_T
            y, grp = d.dcover.to_numpy()[vm], d.site.to_numpy()[vm]
            for var, pr in ((f"{base} uncalibrated", unc_d[vm]), (f"{base} calibrated ({sname}, temporal)", pc[vm])):
                lo, hi = boot_r2(y, pr, grp)
                row = {"protocol": "temporal", "base": base, "set": sname, "variant": var, **stats(y, pr), "R2_lo90": lo, "R2_hi90": hi, "comparator": ""}
                if "calibrated" in var and "uncal" not in var:
                    dd, dl, dh = boot_dr2(y, pr, unc_d[vm], grp)
                    row.update(dR2_vs_uncalibrated=dd, dR2_vs_uncalibrated_lo90=dl, dR2_vs_uncalibrated_hi90=dh)
                    for cn, cc in (("X-B2 A1 (temporal)", jt["pred_A1"].to_numpy()), ("X-B2 F:HGBR_L1 (temporal)", jt["pred_F:HGBR_L1"].to_numpy())):
                        dd, dl, dh = boot_dr2(y, pr, cc, grp)
                        row.update({f"dR2_vs_{cn}": dd, f"dR2_vs_{cn}_lo90": dl, f"dR2_vs_{cn}_hi90": dh})
                veg_rows.append(row)
            veg_pred.append(pd.DataFrame({"protocol": "temporal", "base": base, "set": sname, "site": d.site.to_numpy()[vm], "year_t": d.year_t.to_numpy()[vm], "obs": y,
                                          "pred_uncalibrated": unc_d[vm], "pred_calibrated": pc[vm]}))
            print("veg temporal", base, sname, dict(zip(names, np.round(res["p"], 4))), res["at_bound"], f"MSE {res['loss_frozen']:.1f}->{res['loss_calibrated']:.1f}", flush=True)
        for var, cc in (("X-B2 A1 (temporal)", jt["pred_A1"]), ("X-B2 F:HGBR_L1 (temporal)", jt["pred_F:HGBR_L1"])):
            if base == PRIMARY:
                veg_rows.append({"protocol": "temporal", "base": "(trained)", "set": "", "variant": "COMPARATOR (trained, saved): " + var, "comparator": var, **stats(jt.obs, cc)})
        # LOBO variant (VA)
        names = VEG_SETS["VA"]
        pl = np.full(len(d), np.nan)
        for hb in sorted(d.basin.unique()):
            cm_, hm = heldout_masks(d.basin.to_numpy(), hb)
            res, n_ = fit_veg(mdl, d.dcover.to_numpy(), cm_, names)
            veg_cal += cal_rows("vegetation", base, "LOBO (VA)", f"heldout={hb}", res, n_, "dcover, all years, other nine basins")
            pl[hm] = (mdl.predict(dict(zip(names, res["p"]))) - mdl.cover_t)[hm]
            print("veg LOBO", base, hb, dict(zip(names, np.round(res["p"], 3))), res["at_bound"], flush=True)
        y, grp = d.dcover.to_numpy(), d.site.to_numpy()
        for var, pr in ((f"{base} uncalibrated", unc_d), (f"{base} calibrated (VA, LOBO)", pl)):
            lo, hi = boot_r2(y, pr, grp)
            row = {"protocol": "LOBO", "base": base, "set": "VA", "variant": var, **stats(y, pr), "R2_lo90": lo, "R2_hi90": hi, "comparator": ""}
            if "uncal" not in var:
                dd, dl, dh = boot_dr2(y, pr, unc_d, grp)
                row.update(dR2_vs_uncalibrated=dd, dR2_vs_uncalibrated_lo90=dl, dR2_vs_uncalibrated_hi90=dh)
                for cn, cc in (("X-B2 A1 (LOBO)", ctx["pred_A1"].to_numpy()), ("X-B2 F:HGBR_L1 (LOBO)", ctx["pred_F:HGBR_L1"].to_numpy()), ("X-B2 F:ExtraTrees (LOBO)", ctx["pred_F:ExtraTrees"].to_numpy())):
                    dd, dl, dh = boot_dr2(y, pr, cc, grp)
                    row.update({f"dR2_vs_{cn}": dd, f"dR2_vs_{cn}_lo90": dl, f"dR2_vs_{cn}_hi90": dh})
            veg_rows.append(row)
        veg_pred.append(pd.DataFrame({"protocol": "LOBO", "base": base, "set": "VA", "site": d.site, "year_t": d.year_t, "obs": y, "pred_uncalibrated": unc_d, "pred_calibrated": pl}))
        if base == PRIMARY:
            for cn in ("pred_A1", "pred_F:HGBR_L1", "pred_F:ExtraTrees"):
                veg_rows.append({"protocol": "LOBO", "base": "(trained)", "set": "", "variant": "COMPARATOR (trained, saved): X-B2 " + cn[5:] + " (LOBO)", "comparator": cn, **stats(y, ctx[cn])})
    pd.DataFrame(veg_rows).to_csv(out_dir / "veg_leaderboard.csv", index=False, float_format="%.6g")
    pd.concat(veg_pred, ignore_index=True).to_csv(out_dir / "veg_predictions.csv.gz", index=False, float_format="%.6g")
    cal_all += veg_cal

    # =============================================================== B-BENCH
    units = X2.load_bbench()
    Pc = X2.load_cbench()
    r_ = mapping["DOSE"]["peak_reduction_by_SCAT_class"]
    dose = {**r_, "oiled_all": mapping["DOSE"]["B-BENCH oiled_all class"]}
    Pl2_pah = G["PAH"]["P"](Pv_loc)
    bb_cfg = {"PM-L2": (Pl2_pah, dose), "PM-L": (Pveg, None)}
    blead, bgates, bpred = [], [], []
    for base, (Pv, ds_) in bb_cfg.items():
        unc_sim, _ = X4.simulate_bbench4(X2.bbench_sim_inputs(units), Pc, Pv, ds_)
        cal_sim, rows = bbench_loso(units, Pc, Pv, ds_, base, base, N_BOOT)
        cal_all += rows
        for nm, sim in ((f"{base} uncalibrated", unc_sim), (f"{base} calibrated (LOSO)", cal_sim)):
            sim = sim.sort_values(["subset", "unit"]).reset_index(drop=True)
            sc = X2.score_bbench(units, sim, name=nm, n_boot=N_BOOT)
            blead.append(sc["leaderboard"].assign(base=base, variant=nm))
            bgates.append(sc["gates"].assign(base=base, variant=nm))
            bpred.append(sim.assign(base=base, variant=nm))
        print("bbench", base, "done", flush=True)
    pd.concat(blead).to_csv(out_dir / "bbench_leaderboard.csv", index=False, float_format="%.6g")
    pd.concat(bgates).to_csv(out_dir / "bbench_gates.csv", index=False, float_format="%.6g")
    pd.concat(bpred).to_csv(out_dir / "bbench_predictions.csv", index=False, float_format="%.6g")

    # =============================================================== C-BENCH
    cb_cfg = {"PM-L2": (Pl2_pah, dose, (0.3, 3.0), [1.0, 1.0, Pl2_pah["pah_mix_depth_m"]]),
              "PM-L": (Pveg, None, (2.78, 4.58), [Pveg["pah_loss_rate_early_surface"], Pveg["pah_loss_rate_long_term_marsh"], Pveg["pah_mix_depth_m"]])}
    sims = {}
    for base, (Pv, ds_, kb, p0) in cb_cfg.items():
        unc = X4.simulate_cbench4(X2.cbench_sim_inputs(Pc), Pv, ds_)
        # vectorised copy == scalar copy (calibration code path check) at the frozen start (two-rate form for PM-L2 reproduces its single rate)
        chk = cbench_vec(Pc, cbench_P(Pv, p0), ds_)
        unc_aligned = X2._cbench_join(Pc, unc, "pred_change", "u")["u"].to_numpy()
        assert float(np.abs(chk - unc_aligned).max()) < 1e-6, (base, float(np.abs(chk - unc_aligned).max()))
        calsim, rows = cbench_loso_folds(Pc, Pv, ds_, base, kb, p0)
        cal_all += rows
        sims[f"{base} uncalibrated"] = unc
        sims[f"{base} calibrated (station-fold)"] = calsim
        print("cbench", base, "done", flush=True)
    cb = X2.score_cbench(Pc, sims, n_boot=N_BOOT)
    cb["primary_later_interval"].to_csv(out_dir / "cbench_primary_later_interval.csv", index=False, float_format="%.6g")
    cb["secondary_change_scale"].to_csv(out_dir / "cbench_secondary_change_scale.csv", index=False, float_format="%.6g")
    cl = cb["later_intervals"]
    cl.to_csv(out_dir / "cbench_later_interval_predictions.csv", index=False, float_format="%.8g")
    sc4 = pd.read_csv(EXP / "x_pm4" / "cbench_later_interval_predictions.csv")
    assert len(cl) == len(sc4) == 69 and float(np.abs(cl["PM-L2 uncalibrated"].to_numpy() - sc4["PM-L2"].to_numpy()).max()) < 1e-6, "C-BENCH PM-L2 not reproduced"
    assert float(np.abs(cl["PM-L uncalibrated"].to_numpy() - sc4["PM-L"].to_numpy()).max()) < 1e-6

    # =============================================================== outputs
    cal_df = pd.DataFrame(cal_all)
    cal_df.to_csv(out_dir / "calibrated_parameters.csv", index=False, float_format="%.8g")
    # gate analogues (descriptive)
    ga = []
    for r in ero_lead[(ero_lead.comparator == "") & ero_lead.variant.str.contains("calibrated \\(") & ~ero_lead.variant.str.contains("uncal")].itertuples():
        ga.append({"endpoint": "erosion", "protocol": r.protocol, "base": r.base, "dataset": r.dataset, "R2": r.R2,
                   "analogue_R2_positive": bool(r.R2 > 0), "analogue_dR2_vs_uncalibrated_lo90_positive": bool(r.dR2_vs_uncalibrated_lo90 > 0)})
    pd.DataFrame(ga).to_csv(out_dir / "gate_analogues_descriptive.csv", index=False)
    # independent recompute (sklearn only, from the saved files)
    rec = []
    el = pd.read_csv(out_dir / "erosion_predictions.csv.gz")
    for (pr_, b_, ds, var), g in el.groupby(["protocol", "base", "dataset", "variant"]):
        rec.append(sk_recompute(g, "y", "pred", endpoint="erosion", protocol=pr_, base=b_, dataset=ds, variant=var))
    vp = pd.read_csv(out_dir / "veg_predictions.csv.gz")
    for (pr_, b_, s_), g in vp.groupby(["protocol", "base", "set"]):
        for col in ("pred_uncalibrated", "pred_calibrated"):
            rec.append(sk_recompute(g, "obs", col, endpoint="veg", protocol=pr_, base=b_, dataset=s_, variant=col))
    for var in sims:
        rec.append(sk_recompute(cl, "obs", var, endpoint="cbench_primary", protocol="station-fold", base="", dataset="69 intervals", variant=var))
    rc = pd.DataFrame(rec)
    rc.to_csv(out_dir / "independent_recompute.csv", index=False, float_format="%.6g")
    chk_e = ero_lead[(ero_lead.comparator == "") & ~ero_lead.variant.str.startswith("COMPARATOR")].merge(
        rc[rc.endpoint == "erosion"], on=["protocol", "base", "dataset", "variant"], suffixes=("", "_rc"))
    assert len(chk_e) == len(ero_lead[(ero_lead.comparator == "") & ~ero_lead.variant.str.startswith("COMPARATOR")]) and float((chk_e.R2 - chk_e.R2_rc).abs().max()) < 1e-5
    n_at = cal_df.groupby(["endpoint", "base", "protocol"]).apply(lambda g: int((g.at_bound != "").sum()), include_groups=False).reset_index(name="n_params_at_bound")
    summary.update(stage="complete", runtime_s=round(time.time() - t_start, 1), texas_evthd_refugio_used=False,
                   params_at_bound_by_group=n_at.to_dict("records"), independent_recompute_max_abs_R2_diff_erosion=float((chk_e.R2 - chk_e.R2_rc).abs().max()),
                   note="No model is promoted; gates unchanged; not wired into dashboard or run_decision().")
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    pd.set_option("display.width", 250, "display.max_columns", 40)
    print(ero_lead[(ero_lead.comparator == "")][["protocol", "base", "dataset", "variant", "R2", "RMSE", "bias", "spearman"]].round(3).to_string())
    print(pd.DataFrame(veg_rows)[["protocol", "base", "set", "variant", "n", "R2", "RMSE", "bias"]].round(3).to_string())
    print(cb["primary_later_interval"][["model", "n", "r2", "rmse", "bias", "GC1", "GC2", "GC3"]].round(3).to_string())
    print("runtime_s", round(time.time() - t_start, 1))


if __name__ == "__main__":
    main(dev="--dev" in sys.argv)
