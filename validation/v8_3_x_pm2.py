"""V8.3 X-PM2: evaluation harnesses for the coupled mechanistic simulator (vegetation and PAH), plus the frozen
process_model_v3 as a read-only reference comparator.

Pre-registered in docs/autonomous_v8_3/EXPERIMENT_REGISTER.csv (row X-PM2) and decisions D16 and D17 (owner redesign:
one coupled mechanistic simulation, no learner trained on outcomes). THIS FILE CONTAINS NO SIMULATOR AND FITS NOTHING.
VEG-C is dropped and was never run. No simulator output has been compared with an observation by this module.

A simulator author plugs in by returning a pandas table (or a callable that maps the input table below to such a table).
Observations may be used by the simulator ONLY as initial conditions (first CRMS cover, first DIVER PAH sample, 2010 NAIP
land, CoNED elevation, SCAT class) and as forcing (waves, tides, RSLR, salinity, flooding); never as a fitted target.
Parameters must come from data/external/v8_3_pm2_params/parameters.csv (hashed in the summary).

------------------------------------------------------------------------------------------------------------------------
HARNESS (a)  X-B2 CRMS pairs                                       score_veg(), load_veg_pairs(), veg_sim_inputs()
  Rows: the 6,011 site-year pairs of X-B2 (335 sites, 10 CPRA/CWPPRA basins), built by v8_3_x_b2.build_pairs.
  Input table (veg_sim_inputs): one row per pair, columns
      site (str), basin (str), year_t (int, survey year t), marsh_type_base (Brackish|Freshwater|Intermediate|Saline),
      cover_t (percent, 0-100, total vegetation cover at t = initial condition),
      forcing at year t only: sal_gs_mean_t, sal_gs_p95_t (ppt), flood_gs_pct_t (percent of growing-season hours flooded),
      wlm_gs_mean_t (m, growing-season mean water level), ndvi_gs_mean_t (-), pdsi_gs_mean_t (-), precip_gs_in_t (inches),
      elev_median_m (m NAVD88, CoNED 1 m, 100 m window median, site constant), mn_tidal_range_m (m), mhw_navd88_m (m NAVD88).
      Some forcing values are missing (NaN); a simulator must say how it treats them.
      NO year t+1 column, no dcover and no cover_t1 is passed (enforced by veg_sim_inputs).
  Output table: columns site, year_t, pred_cover_t1 (percent, finite, one row per input row, no duplicates).
      Predicted change = pred_cover_t1 - cover_t.
  Scoring: target dcover = cover_t1 - cover_t (percentage points). R2 (pooled held-out mean), RMSE, MAE, bias (pred - obs),
      Spearman, sign accuracy (sign of dcover on rows with dcover != 0), all via sklearn/scipy; 90% site-cluster bootstrap
      (2,000 draws, seed 0); dR2 vs A1 (OLS on cover_t + marsh type, LOBO) with the same paired bootstrap; per basin and per
      marsh type tables. Context comparators on identical rows (never selected as winners): A1, F:HGBR_L1, F:ExtraTrees from
      results/v8_3_experiments/x_b2/heldout_predictions.csv (protocol LOBO, trained). A mechanistic simulator is not trained,
      so LOBO is only a stratification (same basins, same rows). Bound check: pred_cover_t1 within [0, 100].

HARNESS (b)  B-BENCH oiled-recovery trajectories, scenario mode      score_bbench(), load_bbench()
  Rows: results/veg_recovery/units.csv (37 units, 9 studies; subset 'all' = all oiled sites, 22 units / 4 studies subset
      'heavy' = heavy-oiling sites). No coordinates exist (X-B1 blocked), so the simulator runs a SCENARIO: it must declare
      its assumptions (initial oiling, PAH, marsh type, forcing) explicitly in its own output notes.
  Input table (bbench_sim_inputs): unit (int row id within subset), subset ('all'|'heavy'), study, zone (marsh zone code as
      in the Zengel et al. 2022 compiled dataset), year, t (years since 2010, +0.5 assumed late growing season; t=0 means
      the 2010 spill), oil_class ('heavy' when subset=='heavy' else 'oiled_all'). No observed cover is passed.
  Output table: columns subset, unit, pred_lnRR (ln((oiled cover + 1)/(reference cover + 1)); 0 = recovered; <= 0 expected
      but not enforced; finite).
  Scoring as B-BENCH defines it (docs/autonomous_v8_3/ACCEPTANCE_GATES.md section 3): study-weighted RMSE/R2 (each study has
      equal weight; v8_3_metrics.group_weighted), observation-weighted R2/RMSE/MAE/bias, Spearman, sign accuracy, GB1 (paired
      study-bootstrap RMSE difference vs M0 with 90% upper bound < 0), GB2 (heavy subset: point difference <= 0 and upper bound
      < +0.05), GB3 (<= 3 of 9 studies worse than M0), GB4 (finite predictions). M0 = leave-one-study-out training mean (the
      B-BENCH reference). Gates are reported descriptively for a scenario simulator; no model is promoted.

HARNESS (c)  C-BENCH PAH station series                              load_cbench(), score_cbench()
  Rows: build_f5_set('core'): 61 DIVER stations, 130 post-initial observations (cells), frozen whole-station folds.
  Input table (cbench_sim_inputs): station (str), oil_class (heavy|moderate), t0 (years since 2010-04-20 of the station's
      first sample = initial condition), t (years since 2010-04-20 of the target sample), elapsed (= t - t0), ln_pah0
      (ln of the first sample's PAH sum; initial condition), lat, lon, depth_class (0-2cm). No observed later PAH is passed.
  Output table: columns station, t, pred_change (ln PAH(t) - ln PAH(t0), natural log, finite), one row per input row.
  Scoring exactly as X-C2/X-C3: primary = later-interval change (69 intervals, 40 stations, prediction(t_j) - prediction(t_i)
      of consecutive post-t0 campaigns of one station); secondary = change scale (130 cells; contaminated by regression to
      the mean, D5). R2/RMSE/MAE/bias, Spearman and sign accuracy; 90% station-cluster bootstrap; dR2 vs C1 (B_emp_fold);
      GC1 (dR2 vs C1 lower bound > 0), GC2 (RMSE below C0), GC3 (no oil class RMSE more than 10% worse than C1) evaluated as
      X-C2 did (gates unchanged). Comparators on the same intervals: C0, C1 = B_emp_fold, X-C3 H0r (mixed model with own past,
      labelled as using the station's own earlier observations) loaded from saved predictions.

HARNESS (d)  frozen process_model_v3 reference (read only)         regenerate_v3(), check_v3_reproduction()
  models/process_model_v3.json (engine adr_shoreline_transport_v1_2, gated mode P_v3c_burial) is not modified and not
  refitted. Predictions are regenerated deterministically with validation/f5_process_v3 (same draws, same engine, same
  survey grid, same time interpolation). The protocol is the frozen one: 1,500 prior draws; the calibrated prediction of a
  held-out station is the weighted median with importance weights computed on the TRAINING stations of its fold (frozen
  whole-station 5 folds; this per-fold weighting plays the role of the per-fold empirical k and is labelled as such). The
  regenerated MAE and bias are compared with models/process_model_v3.json core_metrics and with
  results/f5_process_v3/station_predictions.csv.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT, ROOT / "src", ROOT / "validation", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import ml_pah_hybrid_benchmark as BM  # noqa: E402
import v8_3_x_b2 as XB2  # noqa: E402
import v8_3_chem_process as XC2  # noqa: E402
import veg_recovery_curve as VR  # noqa: E402
from shoreline_remediation import ml_benchmark as mb  # noqa: E402
from shoreline_remediation import v8_3_metrics as M  # noqa: E402

PARAMS_CSV = ROOT / "data/external/v8_3_pm2_params/parameters.csv"
OUT = ROOT / "results/v8_3_experiments/x_pm2"
XB2_PRED = ROOT / "results/v8_3_experiments/x_b2/heldout_predictions.csv"
XC3_LATER = ROOT / "results/v8_3_experiments/x_c3/heldout_predictions_later_interval.csv"
XC3_CHANGE = ROOT / "results/v8_3_experiments/x_c3/heldout_predictions_change.csv"
UNITS_CSV = ROOT / "results/veg_recovery/units.csv"
V3_CARD = ROOT / "models/process_model_v3.json"
V3_FROZEN_PRED = ROOT / "results/f5_process_v3/station_predictions.csv"
N_BOOT, SEED, LEVEL = 2000, 0, 0.90
N_PAIRS = 6011
VEG_FORCING = ["sal_gs_mean_t", "sal_gs_p95_t", "flood_gs_pct_t", "wlm_gs_mean_t", "ndvi_gs_mean_t", "pdsi_gs_mean_t", "precip_gs_in_t"]
VEG_INPUT_COLS = ["site", "basin", "year_t", "marsh_type_base", "cover_t", *VEG_FORCING, "elev_median_m", "mn_tidal_range_m",
                  "mhw_navd88_m"]
VEG_CONTEXT = {"A1": "pred_A1", "F:HGBR_L1": "pred_F:HGBR_L1", "F:ExtraTrees": "pred_F:ExtraTrees"}
BBENCH_INPUT_COLS = ["subset", "unit", "study", "zone", "year", "t", "oil_class"]
CBENCH_INPUT_COLS = ["station", "oil_class", "t0", "t", "elapsed", "ln_pah0", "lat", "lon", "depth_class"]

DEVIATIONS = [
    "D1 Scope change D17 (owner, before any simulator output was compared with observations): VEG-C and PM-C/PM-H are dropped and "
    "never run; nothing is trained. This module is an evaluation harness; it contains no simulator. No simulator output was "
    "compared with observations when this file was written.",
    "D2 Parameter table: data/external/v8_3_pm2_params/parameters.csv, sources verified by web search/fetch in this session where "
    "marked 'yes'; everything else is a labelled assumption with a range. The sha256 of the file is recorded before any comparison.",
    "D3 MEM Louisiana/Gulf parameterisation by marsh type: not found in verified sources. The only verified a,b,c are North Inlet SC "
    "Spartina alterniflora (as printed in Alizad et al. 2016). Salinity class limits and salinity-stress parameters could not be "
    "verified (publisher pages returned 403) and are labelled assumptions.",
    "D4 B-BENCH is run in scenario mode (no coordinates; X-B1 blocked). Gates GB1-GB4 are computed descriptively against the LOSO M0 "
    "reference; a scenario simulator is not leave-one-study-out trained, so the bootstrap is over studies of the fixed scenario output.",
    "D5 C-BENCH: the frozen v3 per-fold fold handling is whole-station 5 folds (identical to the build_f5_set fold column; asserted). "
    "Its calibrated prediction uses importance weights fitted on training stations only (labelled: per-fold calibration).",
    "D6 Context comparators (A1, X-B2 F HGBR_L1/ExtraTrees, M0, C0, C1, H0r) are loaded from saved outputs or are the existing "
    "baselines; none is re-tuned.",
    "D7 Time conventions: B-BENCH t = year - 2010 + 0.5 (ASSUMED, as in veg_recovery_curve); C-BENCH t in years since 2010-04-20.",
    "D9 H0r later-interval predictions are the saved X-C3 later-interval values (own history to t_i), joined on station, t_i, t_j; its "
    "change-scale predictions are the saved X-C3 change-scale values.",
    "D8 The v3 regeneration runs 3,000 engine calls (heavy, moderate x 1,500 draws) serially (n_jobs 1, OMP_NUM_THREADS=1).",
]


# ---------------------------------------------------------------------------------------------- shared metrics
def sha256_file(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sign_accuracy(y, p) -> float:
    y, p = np.asarray(y, float), np.asarray(p, float)
    nz = y != 0
    return float(np.mean(np.sign(p[nz]) == np.sign(y[nz]))) if nz.any() else float("nan")


def sk_metrics(y, p) -> dict:
    """R2, RMSE, MAE, bias (pred - obs), Spearman, sign accuracy: sklearn/scipy only (independent of v8_3_metrics)."""
    from scipy.stats import spearmanr
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
    y, p = np.asarray(y, float), np.asarray(p, float)
    if len(y) < 2:
        return {"n": int(len(y)), "r2": float("nan"), "rmse": float("nan"), "mae": float("nan"), "bias": float("nan"),
                "spearman": float("nan"), "sign_accuracy": float("nan")}
    sp = spearmanr(y, p)[0] if np.std(p) > 0 and np.std(y) > 0 else float("nan")
    return {"n": int(len(y)), "r2": float(r2_score(y, p)), "rmse": float(np.sqrt(mean_squared_error(y, p))),
            "mae": float(mean_absolute_error(y, p)), "bias": float(np.mean(p - y)), "spearman": float(sp),
            "sign_accuracy": sign_accuracy(y, p)}


def _check_pred_table(sim: pd.DataFrame, keys: list[str], col: str, n_expected: int) -> pd.DataFrame:
    missing = [c for c in [*keys, col] if c not in sim.columns]
    if missing:
        raise ValueError(f"simulator output lacks columns {missing}")
    if sim.duplicated(keys).any():
        raise ValueError("simulator output has duplicate keys")
    if len(sim) != n_expected:
        raise ValueError(f"simulator output has {len(sim)} rows, expected {n_expected}")
    if not np.isfinite(sim[col].to_numpy(float)).all():
        raise ValueError(f"simulator output column {col} has non-finite values (no number is better than an invented number)")
    return sim[[*keys, col]].copy()


def _metrics_row(frame: pd.DataFrame, obs: str, pred: str, group: str, n_boot: int) -> dict:
    row = sk_metrics(frame[obs], frame[pred])
    for met in ("r2", "rmse", "mae", "bias"):
        lo, hi, _ = M.bootstrap_ci(frame, obs, pred, met, group=group, n_boot=n_boot, seed=SEED, level=LEVEL)
        row.update({f"{met}_lo90": lo, f"{met}_hi90": hi})
    return row


# ---------------------------------------------------------------------------------------------- (a) CRMS pairs
def load_veg_pairs() -> pd.DataFrame:
    """The 6,011 X-B2 pairs (same builder and inputs), with the site MHW added from the X-B2 environment table."""
    panel, sites, env = XB2.load_inputs()
    d = XB2.build_pairs(panel, sites, env)
    if len(d) != N_PAIRS:
        raise AssertionError(f"expected {N_PAIRS} X-B2 pairs, got {len(d)}")
    return d.merge(env[["site", "mhw_navd88_m"]], on="site", how="left").reset_index(drop=True)


def veg_sim_inputs(d: pd.DataFrame) -> pd.DataFrame:
    """The only columns a simulator may see (no t+1 values, no target)."""
    return d[VEG_INPUT_COLS].copy()


def load_veg_context(d: pd.DataFrame) -> pd.DataFrame:
    """A1, F HGBR_L1, F ExtraTrees LOBO predictions of X-B2 joined on (site, year_t); identical rows asserted."""
    p = pd.read_csv(XB2_PRED)
    p = p[p.protocol == "LOBO"]
    cols = ["site", "year_t", "obs", *VEG_CONTEXT.values()]
    j = d[["site", "year_t", "basin", "dcover"]].merge(p[cols], on=["site", "year_t"], how="left", validate="one_to_one")
    if j[VEG_CONTEXT["A1"]].isna().any() or not np.allclose(j.obs, j.dcover):
        raise AssertionError("X-B2 context predictions do not cover the identical 6,011 rows")
    return j.drop(columns=["obs"])


def score_veg(d: pd.DataFrame, sim: pd.DataFrame, name: str = "SIM", n_boot: int = N_BOOT, context: pd.DataFrame | None = None) -> dict:
    """Score a simulator's pred_cover_t1 against the X-B2 pairs. Returns {'leaderboard','paired_dR2_vs_A1','per_basin','per_marsh_type',
    'predictions','bounds'}. `context` defaults to the saved X-B2 predictions (pass None-equivalent test fixtures for software tests)."""
    s = _check_pred_table(sim, ["site", "year_t"], "pred_cover_t1", len(d))
    f = d[["site", "basin", "year_t", "marsh_type_base", "cover_t", "dcover"]].merge(s, on=["site", "year_t"], how="left", validate="one_to_one")
    if f.pred_cover_t1.isna().any():
        raise ValueError("simulator output does not cover every input row")
    f[name] = f.pred_cover_t1 - f.cover_t
    ctx = load_veg_context(d) if context is None else context
    ctx_cols = [c for c in VEG_CONTEXT.values() if c in ctx.columns]
    f = f.merge(ctx[["site", "year_t", *ctx_cols]], on=["site", "year_t"], how="left", validate="one_to_one") if ctx_cols else f
    models = {name: name, **{k: v for k, v in VEG_CONTEXT.items() if v in f.columns}}
    rows, paired = [], []
    for label, col in models.items():
        r = _metrics_row(f, "dcover", col, "site", n_boot)
        r.update({"model": label, "role": "simulator" if label == name else "context (trained, X-B2 LOBO)"})
        rows.append(r)
        if label != "A1" and "pred_A1" in f.columns:
            lo, hi, pt = M.paired_diff_ci(f, "dcover", col, "pred_A1", "r2", group="site", n_boot=n_boot, seed=SEED, level=LEVEL)
            paired.append({"model": label, "dR2_vs_A1": pt, "ci90_lo": lo, "ci90_hi": hi, "n_site_clusters": int(f.site.nunique())})
    per_basin = pd.DataFrame([{"basin": b, "n_sites": int(g.site.nunique()), "model": lab, **sk_metrics(g.dcover, g[col])}
                              for b, g in f.groupby("basin") for lab, col in models.items()])
    per_mt = pd.DataFrame([{"marsh_type": b, "n_sites": int(g.site.nunique()), "model": lab, **sk_metrics(g.dcover, g[col])}
                           for b, g in f.groupby("marsh_type_base") for lab, col in models.items()])
    bounds = {"pred_cover_t1_min": float(f.pred_cover_t1.min()), "pred_cover_t1_max": float(f.pred_cover_t1.max()),
              "within_0_100": bool(f.pred_cover_t1.between(0, 100).all())}
    cols = ["model", "role", "n", "r2", "r2_lo90", "r2_hi90", "rmse", "rmse_lo90", "rmse_hi90", "mae", "mae_lo90", "mae_hi90", "bias", "bias_lo90",
            "bias_hi90", "spearman", "sign_accuracy"]
    return {"leaderboard": pd.DataFrame(rows)[cols], "paired_dR2_vs_A1": pd.DataFrame(paired), "per_basin": per_basin,
            "per_marsh_type": per_mt, "predictions": f, "bounds": bounds}


# ---------------------------------------------------------------------------------------------- (b) B-BENCH
def load_bbench() -> pd.DataFrame:
    u = pd.read_csv(UNITS_CSV)
    out = []
    for subset in ("all", "heavy"):
        s = u[u.subset == subset].reset_index(drop=True).copy()
        s["unit"] = np.arange(len(s))
        s["oil_class"] = "heavy" if subset == "heavy" else "oiled_all"
        out.append(s)
    return pd.concat(out, ignore_index=True)


def bbench_sim_inputs(units: pd.DataFrame) -> pd.DataFrame:
    return units[BBENCH_INPUT_COLS].copy()


def _bbench_m0(u: pd.DataFrame) -> pd.DataFrame:
    """Leave-one-study-out M0 (training mean) for one subset, via the frozen veg_recovery_curve code."""
    p = VR.loso(u.reset_index(drop=True), {"M0": VR.fit_m0})
    return p[["unit", "study", "obs", "M0"]]


def score_bbench(units: pd.DataFrame, sim: pd.DataFrame, name: str = "SIM", n_boot: int = N_BOOT) -> dict:
    s = _check_pred_table(sim, ["subset", "unit"], "pred_lnRR", len(units))
    tabs, gates, studies = [], [], []
    for subset in ("all", "heavy"):
        u = units[units.subset == subset].reset_index(drop=True)
        p = _bbench_m0(u)
        p = p.merge(s[s.subset == subset][["unit", "pred_lnRR"]], on="unit", how="left", validate="one_to_one")
        if p.pred_lnRR.isna().any():
            raise ValueError("simulator output does not cover every B-BENCH unit")
        p[name] = p.pred_lnRR
        p["t"] = u.t.to_numpy()[p.unit.to_numpy()]
        for m in ("M0", name):
            g = M.group_weighted(p, "obs", m, "study")
            sk = sk_metrics(p.obs, p[m])
            worse = int((p.assign(e=(p[m] - p.obs).abs(), e0=(p.M0 - p.obs).abs()).groupby("study")[["e", "e0"]].mean()
                         .pipe(lambda x: (x.e > x.e0).sum()))) if m != "M0" else 0
            tabs.append({"subset": subset, "model": m, "n_units": sk["n"], "n_studies": int(p.study.nunique()), **{f"{k}_obs": v for k, v in sk.items() if k != "n"},
                         "r2_study": g["r2"], "rmse_study": g["rmse"], "mae_study": g["mae"], "studies_worse_than_M0": worse})
        # per-study table (context for GB3)
        for st, g in p.groupby("study"):
            studies.append({"subset": subset, "study": st, "n": len(g), "mae_M0": float((g.M0 - g.obs).abs().mean()),
                            f"mae_{name}": float((g[name] - g.obs).abs().mean())})
        pt, lo, hi = _study_rmse_diff(p, name, n_boot)
        finite = bool(np.isfinite(p[name]).all())
        worse_n = int(tabs[-1]["studies_worse_than_M0"])
        gb2 = bool(pt <= 0 and hi < 0.05) if subset == "heavy" else None
        gates.append({"subset": subset, "rmse_study_minus_M0": pt, "lo90": lo, "hi90": hi, "GB1": bool(hi < 0), "GB2_heavy": gb2,
                      "GB3_studies_worse": worse_n, "GB3": bool(worse_n <= 3), "GB4_finite": finite,
                      "note": "descriptive for a scenario simulator; no model is promoted"})
    return {"leaderboard": pd.DataFrame(tabs), "gates": pd.DataFrame(gates), "per_study": pd.DataFrame(studies)}


def _study_rmse_diff(pred: pd.DataFrame, m: str, n_boot: int):
    """Paired study-cluster bootstrap of the study-weighted RMSE difference (model - M0) (as v8_3_biological_experiments)."""
    rng = np.random.default_rng(SEED)
    studies = pred.study.unique()
    by = {s: g for s, g in pred.groupby("study")}

    def rm(df, col):
        w = 1.0 / df.groupby("_b").obs.transform("size")
        return float(np.sqrt(np.average((df[col] - df.obs) ** 2, weights=w)))
    pt = rm(pred.assign(_b=pred.study), m) - rm(pred.assign(_b=pred.study), "M0")
    out = []
    for _ in range(n_boot):
        pick = rng.choice(studies, len(studies), replace=True)
        b = pd.concat([by[s].assign(_b=i) for i, s in enumerate(pick)])
        out.append(rm(b, m) - rm(b, "M0"))
    return pt, float(np.quantile(out, 0.05)), float(np.quantile(out, 0.95))


# ---------------------------------------------------------------------------------------------- (c) C-BENCH
def load_cbench() -> pd.DataFrame:
    """130 cells with frozen folds and the saved comparators C0, B_emp_fold (C1), H0r (X-C3, change scale)."""
    df, _ = BM.build_f5_set("core")
    df = df.reset_index(drop=True)
    df["station"] = df.station.astype(str)
    P = df[["station", "oil_class", "fold", "depth_class", "t0", "t", "elapsed", "ln_pah0", "lat", "lon", "obs"]].copy()
    P["C0"] = 0.0
    P["B_emp_fold"] = XC2.comparator_c1(df, P)
    ch = pd.read_csv(XC3_CHANGE, dtype={"station": str})
    if len(ch) != len(P) or not (ch.station.to_numpy() == P.station.to_numpy()).all() or not np.allclose(ch.obs, P.obs, atol=1e-6):
        raise AssertionError("X-C3 change-scale rows do not align with the C-BENCH cells")
    P["H0r"] = ch.H0r.to_numpy(float)
    if not np.allclose(ch.B_emp_fold, P.B_emp_fold, atol=1e-6):
        raise AssertionError("C1 differs from the X-C3 saved comparator")
    return P


def cbench_sim_inputs(P: pd.DataFrame) -> pd.DataFrame:
    return P[CBENCH_INPUT_COLS].copy()


def _cbench_join(P: pd.DataFrame, sim: pd.DataFrame, col: str, name: str) -> pd.DataFrame:
    s = _check_pred_table(sim.assign(station=sim.station.astype(str), t=sim.t.round(5)), ["station", "t"], col, len(P))
    key = P.assign(_t=P.t.round(5))
    m = key.merge(s.rename(columns={"t": "_t", col: name}), left_on=["station", "_t"], right_on=["station", "_t"], how="left", validate="one_to_one")
    if m[name].isna().any():
        raise ValueError("simulator output does not cover every C-BENCH cell")
    return m.drop(columns="_t").reset_index(drop=True)


def score_cbench(P: pd.DataFrame, sims: dict[str, pd.DataFrame], n_boot: int = N_BOOT, col: str = "pred_change") -> dict:
    """sims: {model name: table (station, t, pred_change)}. Comparators C0, B_emp_fold (C1), H0r are taken from P."""
    Q = P.copy()
    for nm, tab in sims.items():
        Q[nm] = _cbench_join(P, tab, col, nm)[nm].to_numpy()
    models = ["C0", *sims, "B_emp_fold", "H0r"]
    L = XC2.interval_frame(Q, Q.t.to_numpy(), [m for m in models if m != "H0r"])
    # H0r on the later-interval target is the X-C3 saved later-interval prediction (it uses the station's own past up to t_i),
    # not the difference of its change-scale predictions
    h = pd.read_csv(XC3_LATER, dtype={"station": str})[["station", "t_i", "t_j", "obs", "H0r"]]
    key = lambda x: x.assign(_i=x.t_i.round(5), _j=x.t_j.round(5))  # noqa: E731
    L = key(L).merge(key(h)[["station", "_i", "_j", "H0r", "obs"]].rename(columns={"obs": "obs_x3"}), on=["station", "_i", "_j"], how="left",
                     validate="one_to_one").drop(columns=["_i", "_j"])
    if L.H0r.isna().any() or not np.allclose(L.obs, L.obs_x3, atol=1e-6):
        raise AssertionError("X-C3 later-interval rows do not align with the C-BENCH intervals")
    L = L.drop(columns="obs_x3")
    primary = XC2.score_table(L, models, n_boot=n_boot)
    primary = _add_rank_cols(primary, L, models)
    secondary = XC2.score_table(Q, models, n_boot=n_boot)
    secondary = _add_rank_cols(secondary, Q, models)
    return {"primary_later_interval": primary, "secondary_change_scale": secondary, "later_intervals": L, "cells": Q}


def _add_rank_cols(tab: pd.DataFrame, frame: pd.DataFrame, models) -> pd.DataFrame:
    extra = {m: sk_metrics(frame.obs, frame[m]) for m in models}
    tab = tab.copy()
    tab["spearman"] = tab.model.map({m: v["spearman"] for m, v in extra.items()})
    tab["sign_accuracy"] = tab.model.map({m: v["sign_accuracy"] for m, v in extra.items()})
    return tab


# ---------------------------------------------------------------------------------------------- (d) frozen v3
def regenerate_v3(n: int | None = None, progress: bool = False) -> pd.DataFrame:
    """Deterministic regeneration of the P_v3c_burial prior and per-fold calibrated predictions for the 130 core cells.
    Serial (n_jobs 1). Uses only validation/f5_process_v3 code and the frozen draws; reads, never writes, models/ and results/."""
    from validation import f5_process_v3 as F
    n = F.N_DRAWS if n is None else n
    draws, _ = F.base_draws(n)
    extra = F.extra_draws(n)
    core = F.load_targets_for(F.CORE_CLASSES).reset_index(drop=True)
    grids = {}
    for cls in F.CORE_CLASSES:
        res = []
        for i in range(n):
            ov = {c: float(draws.iloc[i][c]) for c in draws.columns}
            ex = {c: float(extra.iloc[i][c]) for c in extra.columns}
            res.append(F.run_one((F.GATED_MODE, cls, ov, ex)))
            if progress and i % 250 == 0:
                print(cls, i, flush=True)
        for key in ("0-2cm", "deeper"):
            grids[(cls, key)] = np.vstack([r[key] for r in res])
        grids[(cls, "mb_rel")] = max(r["mb_rel"] for r in res)
    pred = F.predictions({k: v for k, v in grids.items() if k[1] != "mb_rel"}, core, F.GATED_MODE)
    cal = F.calibrate(pred, core)
    out = core[["station", "oil_class", "fold", "depth_class", "t0", "t", "obs"]].copy()
    out["station"] = out.station.astype(str)
    out["P_v3c_burial_prior"] = cal["prior"]
    out["P_v3c_burial_calibrated"] = cal["calibrated"]
    out["P_v3c_burial_calibrated_p05"] = cal["p05"]
    out["P_v3c_burial_calibrated_p95"] = cal["p95"]
    out.attrs["ess_full"] = cal["ess_full"]
    out.attrs["max_mass_balance_rel"] = max(v for k, v in grids.items() if k[1] == "mb_rel")
    out.attrs["n_draws"] = n
    return out


def _v3_station_mae_bias(core: pd.DataFrame, pred) -> dict:
    from validation import f5_process_v3 as F
    tab = F.station_table(core, np.asarray(pred, float))
    return {"MAE": float(tab.mae.mean()), "bias": float(tab.bias.mean()), "n_stations": int(len(tab)), "n_cells": int(len(core))}


def check_v3_reproduction(regen: pd.DataFrame, tol: float = 1e-9) -> dict:
    """Compare the regenerated predictions with the frozen card core_metrics and the frozen station_predictions.csv."""
    card = json.loads(V3_CARD.read_text())["core_metrics"]
    frozen = pd.read_csv(V3_FROZEN_PRED, dtype={"station": str})
    frozen = frozen[frozen.set == "core"].reset_index(drop=True)
    same_rows = bool(len(frozen) == len(regen) and (frozen.station.to_numpy() == regen.station.to_numpy()).all()
                     and np.allclose(frozen.t, regen.t) and np.allclose(frozen.obs, regen.obs))
    res = {"n_draws": int(regen.attrs.get("n_draws", -1)), "rows_identical_to_frozen_station_predictions": same_rows, "tolerance": tol}
    for kind in ("prior", "calibrated"):
        col = f"P_v3c_burial_{kind}"
        m = _v3_station_mae_bias(regen.rename(columns={}), regen[col])
        frozen_m = card[f"{col}"]
        res[col] = {"regenerated_MAE": m["MAE"], "regenerated_bias": m["bias"], "card_MAE": frozen_m["MAE"], "card_bias": frozen_m["bias"],
                    "abs_diff_MAE": abs(m["MAE"] - frozen_m["MAE"]), "abs_diff_bias": abs(m["bias"] - frozen_m["bias"]),
                    "max_abs_diff_vs_frozen_station_predictions": float(np.abs(frozen[col].to_numpy(float) - regen[col].to_numpy(float)).max())
                    if same_rows else None}
        res[col]["reproduces"] = bool(res[col]["abs_diff_MAE"] <= tol and res[col]["abs_diff_bias"] <= tol
                                      and (res[col]["max_abs_diff_vs_frozen_station_predictions"] or 1) <= max(tol, 1e-9))
    res["reproduces_core_metrics"] = bool(same_rows and all(res[f"P_v3c_burial_{k}"]["reproduces"] for k in ("prior", "calibrated")))
    res["max_mass_balance_rel"] = regen.attrs.get("max_mass_balance_rel")
    res["ess_full"] = regen.attrs.get("ess_full")
    return res


def v3_as_sim(regen: pd.DataFrame, kind: str = "calibrated") -> pd.DataFrame:
    """v3 predictions in the C-BENCH simulator output format (station, t, pred_change)."""
    return pd.DataFrame({"station": regen.station.astype(str), "t": regen.t.to_numpy(), "pred_change": regen[f"P_v3c_burial_{kind}"].to_numpy()})


# ---------------------------------------------------------------------------------------------- orchestration
def pre() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    info = {"stage": "pre-comparison (written before any comparison)", "written_utc": time.strftime("%FT%TZ", time.gmtime()),
            "parameters_csv": str(PARAMS_CSV.relative_to(ROOT)), "parameters_csv_sha256": sha256_file(PARAMS_CSV),
            "n_parameters": int(len(pd.read_csv(PARAMS_CSV))), "DEVIATIONS": DEVIATIONS,
            "simulator_present": False, "veg_c": "dropped (D17), never run", "b_bench": "scenario mode only; no simulator yet",
            "v3_card_sha256": sha256_file(V3_CARD)}
    (OUT / "deviations_prescoring.json").write_text(json.dumps(info, indent=1))
    return info


def run(regen_path: Path | None = None, n_boot: int = N_BOOT) -> dict:
    """Build-and-write of everything that exists without a simulator: context leaderboards, v3 reference, reproduction check."""
    info = pre()
    OUT.mkdir(parents=True, exist_ok=True)
    # v3 regeneration (cached to the output directory so a re-run does not repeat 3,000 engine calls)
    rp = OUT / "v3_regenerated_cells.csv"
    if rp.exists():
        regen = pd.read_csv(rp, dtype={"station": str})
        regen.attrs.update(json.loads((OUT / "v3_regeneration_attrs.json").read_text()))
    else:
        t0 = time.time()
        regen = regenerate_v3(progress=True)
        regen.to_csv(rp, index=False, lineterminator="\n", float_format="%.10g")
        (OUT / "v3_regeneration_attrs.json").write_text(json.dumps({k: float(v) for k, v in regen.attrs.items()}))
        print(f"v3 regeneration {time.time() - t0:.0f}s", flush=True)
    repro = check_v3_reproduction(regen)
    (OUT / "v3_reproduction_check.json").write_text(json.dumps(repro, indent=1))
    # C-BENCH: comparators + frozen v3 as a reference model (C-BENCH rows identical to v3 core rows asserted)
    P = load_cbench()
    assert (P.station.to_numpy() == regen.station.to_numpy()).all() and np.allclose(P.t, regen.t) and np.allclose(P.obs, regen.obs, atol=1e-6)
    v3 = {"P_v3c_burial_calibrated": v3_as_sim(regen, "calibrated"), "P_v3c_burial_prior": v3_as_sim(regen, "prior")}
    cb = score_cbench(P, v3, n_boot=n_boot)
    cb["primary_later_interval"].to_csv(OUT / "leaderboard_cbench_primary_later_interval.csv", index=False, lineterminator="\n", float_format="%.6g")
    cb["secondary_change_scale"].to_csv(OUT / "leaderboard_cbench_secondary_change_scale.csv", index=False, lineterminator="\n", float_format="%.6g")
    cb["later_intervals"].to_csv(OUT / "predictions_cbench_later_interval.csv", index=False, lineterminator="\n", float_format="%.8g")
    cb["cells"].to_csv(OUT / "predictions_cbench_change_scale.csv", index=False, lineterminator="\n", float_format="%.8g")
    # independent sklearn recompute on the saved prediction files
    rec = {}
    for k, f in (("primary_later_interval", "predictions_cbench_later_interval.csv"), ("secondary_change_scale", "predictions_cbench_change_scale.csv")):
        d = pd.read_csv(OUT / f)
        lb = pd.read_csv(OUT / ("leaderboard_cbench_primary_later_interval.csv" if k.startswith("primary") else
                                "leaderboard_cbench_secondary_change_scale.csv")).set_index("model")
        rec[k] = {m: {**sk_metrics(d.obs, d[m]), "max_abs_diff_r2_vs_leaderboard": abs(sk_metrics(d.obs, d[m])["r2"] - float(lb.loc[m, "r2"]))}
                  for m in ["C0", "P_v3c_burial_calibrated", "P_v3c_burial_prior", "B_emp_fold", "H0r"]}
    (OUT / "recompute_sklearn_cbench.json").write_text(json.dumps(rec, indent=1))
    # context-only leaderboards for the vegetation benchmarks (existing baselines; no simulator)
    d = load_veg_pairs()
    ctx = load_veg_context(d)
    rows = [{"model": k, **sk_metrics(d.dcover, ctx[v])} for k, v in VEG_CONTEXT.items()]
    pd.DataFrame(rows).to_csv(OUT / "context_xb2_lobo_leaderboard.csv", index=False, lineterminator="\n", float_format="%.6g")
    units = load_bbench()
    m0 = []
    for subset in ("all", "heavy"):
        p = _bbench_m0(units[units.subset == subset].reset_index(drop=True))
        g = M.group_weighted(p, "obs", "M0", "study")
        m0.append({"subset": subset, "model": "M0 (LOSO training mean)", "n_units": len(p), "n_studies": int(p.study.nunique()),
                   **sk_metrics(p.obs, p.M0), "r2_study": g["r2"], "rmse_study": g["rmse"]})
    pd.DataFrame(m0).to_csv(OUT / "context_bbench_m0.csv", index=False, lineterminator="\n", float_format="%.6g")
    summary = {"experiment": "X-PM2", "decision": ["D16", "D17"], "stage": "harnesses + frozen v3 reference; no simulator",
               "vegetation_simulator_compared": False, "veg_c": "dropped, never run", "b_bench": "not run (no simulator; no coordinates; X-B1 blocked)",
               "parameters_csv_sha256": info["parameters_csv_sha256"], "v3_card_sha256": info["v3_card_sha256"],
               "v3_reproduction": repro, "n_xb2_pairs": int(len(d)), "n_cbench_cells": int(len(P)),
               "n_later_intervals": int(len(cb["later_intervals"])), "DEVIATIONS": DEVIATIONS,
               "deviations_written_before_comparison": info["written_utc"],
               "texas_evthd_refugio_used": False, "frozen_assets_modified": False,
               "note": "No model is promoted. Gates unchanged. v3 is a read-only reference comparator."}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    return summary


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    stage = sys.argv[1] if len(sys.argv) > 1 else "run"
    if stage == "pre":
        print(json.dumps({k: v for k, v in pre().items() if k != "DEVIATIONS"}, indent=1))
    else:
        s = run()
        print(json.dumps({k: v for k, v in s.items() if k != "DEVIATIONS"}, indent=1, default=float))
