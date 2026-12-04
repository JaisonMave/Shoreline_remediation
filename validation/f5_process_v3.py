"""F5 process model v3: engine v1_2 ablations and a leak-free retest against DIVER soil PAH (V6 Session 4).

Plan: docs/CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md, section 2.3 and Session 4. Frozen v2 reference: results/f5_process/,
models/process_model_v2.json (both untouched). The gated run writes results/f5_process_v3/ and models/process_model_v3.json
once; main() refuses to run if results/f5_process_v3/summary.txt exists. Everything below was fixed before the gated run.

Targets
  core (gated): process_uncertainty.load_targets(): DIVER heavy + moderate stations, PAH sum > 0, every cell after the
      station's first campaign at the same depth class; 130 cells in 61 stations, all 0-2 cm. Observation: ln(PAH/PAH_first).
  extended (reported, not gated): the same construction for light + moderate + heavy (88 oiled stations, of which the
      85 with a later campaign give target cells).
  Folds: whole stations, 5-fold, process_uncertainty.station_folds(seed 20261114) over the set's own stations.

Modes (one mechanism added per step; all share the v2 base draws)
  P_v2_repro    engine v1_1 (process_options None), bulk operator: total residual oil / initial (F5 v2 exactly).
  P_v3a_obs     engine v1_2, no mechanism; sampled-horizon operator: mean recalcitrant surface density over the original
                oiled band, read at the station's depth class (0-2 cm: surface recalcitrant; deeper: + subsurface
                recalcitrant), ratio to day 0 floored at 1e-4. The recalcitrant pool carries the PAH: DIVER PAH/hopane in
                heavy marsh shows no decline (k = +0.018/yr, 90% CI -0.047 to +0.077), so PAH loss is physical.
  P_v3b_erosion P_v3a_obs + marsh-edge retreat (calibrated).
  P_v3c_burial  P_v3b_erosion + sediment burial (calibrated) + calendar seasonal temperature forcing (fixed). Gated.
Scenarios: process_uncertainty.marsh_case for heavy and moderate (penetration 2 cm, class thickness). Light (extended only,
  ASSUMED): coverage 20%, thickness 2 mm, otherwise as marsh_case. Day 0 = 2010-04-20 (diver_soil.T0); survey grid 0-1440
  days every 30 days; predictions interpolated in time exactly as F5 v2 (log_relative).

Calibrated parameters and priors
  v2 base (all modes): the four F5 influential parameters with the frozen priors and the frozen unit draws
      (default_rng(20261114).random((1500, 4))): labile_fraction, k_up, v_out_scale, evap.
  retreat_rate_m_per_yr (v3b, v3c): lognormal, median 1.657 m/yr = geometric mean of the Bay Jimmy unoiled reference
      (1.2513 m/yr) and untreated heavy (2.1933 m/yr) mean retreat to 2016-10-05 (Zengel et al. 2022, GRIIDC
      doi:10.7266/VF524143), sigma_ln 0.75, bounds [0.1, 6.0]; unit draws default_rng(20261114 + 101).random(1500).
  burial_rate_cm_per_yr (v3c): lognormal, median 0.95 cm/yr = coastal Louisiana vertical accretion median 9.5 mm/yr
      (Jankowski et al. 2017, Nat Commun 8:14792, doi:10.1038/ncomms14792, n = 274), sigma_ln 0.75, bounds [0.1, 4.0];
      unit draws default_rng(20261114 + 102).random(1500).
  Seasonal forcing (v3c, fixed, ASSUMED): mean = run temperature 22 C, amplitude 8 C, peak day of year 201.
Calibration (as F5 v2): Gaussian error sd 0.75 on log relative PAH; log-likelihood = sum over training stations of the
  station-mean squared standardised error; importance weights over the 1500 prior draws computed on training stations
  only; held-out prediction = weighted median. Prior prediction = equal-weight median. ESS = 1 / sum(w^2).
Baselines
  B_emp_full  published full-sample first-order k by class (results/pah_decline/by_oiling_class.csv); historical, leaks.
  B_emp_fold  validation.pah_decline.fit_m1 refit inside each fold on every DIVER PAH cell except the fold's test
              stations (no test station is ever in its training data); prediction -k[class] x (t - t_first).
Metrics: station MAE = mean over stations of the mean absolute error of the station's cells. Bias = mean over stations of
  mean(pred - obs) (positive = too little decline). Difference vs B_emp_fold: per-station MAE difference, mean, 90%
  bootstrap interval over stations (2000 resamples, seed 20261114).
Gate (P_v3c_burial calibrated, core set), all must hold:
  1. MAE < its own prior MAE;  2. MAE < B_emp_fold MAE;  3. |bias| <= |bias of B_emp_fold| + 0.05;
  4. max relative mass-balance error over every v1_2 run and every stress case < 1e-6.
  The card is always status "experimental", decision_path false. A pass only makes the model eligible for owner review.

Run   : python -m validation.f5_process_v3 [--out DIR --n N --workers W]  (a non-default --out is a smoke run: no card)
Writes: results/f5_process_v3/{ablation_cv.csv, station_predictions.csv, posterior_v3.csv, mass_balance_check.json,
        summary.txt}, models/process_model_v3.json
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from src.shoreline_remediation import process_uncertainty as PU  # noqa: E402
from src.shoreline_remediation.data_model import Scenario  # noqa: E402
from src.shoreline_remediation.shoreline_transport import MODEL_VERSION_V1_2, simulate_transect  # noqa: E402
from validation import pah_decline as PD  # noqa: E402

SEED = PU.SEED
N_DRAWS = PU.N_IMPORTANCE
N_FOLDS = PU.N_FOLDS
N_BOOT = 2000
GRID_DAYS = PU.GRID_DAYS
FLOOR = PU.FRACTION_FLOOR
MB_TOL = 1e-6
BIAS_MARGIN = 0.05
OUT_DIR = ROOT / "results" / "f5_process_v3"
CARD_PATH = ROOT / "models" / "process_model_v3.json"
V2_CARD = ROOT / "models" / "process_model_v2.json"
START_DATE = "2010-04-20"
SEASONAL = {"seasonal_start_date": START_DATE, "seasonal_amplitude_c": 8.0, "seasonal_peak_day_of_year": 201}
MODES = ["P_v2_repro", "P_v3a_obs", "P_v3b_erosion", "P_v3c_burial"]
GATED_MODE = "P_v3c_burial"
CORE_CLASSES = ("heavy", "moderate")
EXT_CLASSES = ("light", "moderate", "heavy")
NEW_PRIORS = pd.DataFrame([
    {"parameter_id": "marsh_edge_retreat_m_per_yr", "override_key": "retreat_rate_m_per_yr", "distribution": "lognormal",
     "median": 1.657, "sigma_ln": 0.75, "low": 0.1, "high": 6.0, "stream": 101,
     "source": "Zengel et al. 2022 Bay Jimmy retreat to 2016-10-05, GRIIDC doi:10.7266/VF524143 (geometric mean of unoiled 1.2513 and untreated heavy 2.1933 m/yr)"},
    {"parameter_id": "vertical_accretion_cm_per_yr", "override_key": "burial_rate_cm_per_yr", "distribution": "lognormal",
     "median": 0.95, "sigma_ln": 0.75, "low": 0.1, "high": 4.0, "stream": 102,
     "source": "Jankowski et al. 2017 Nat Commun 8:14792 doi:10.1038/ncomms14792, coastal Louisiana vertical accretion median 9.5 mm/yr (n = 274)"},
])


# ------------------------------------------------------------------ scenarios and the engine call
def scenario_for(oil_class: str) -> tuple[Scenario, float]:
    if oil_class in CORE_CLASSES:
        return PU.marsh_case(oil_class)
    if oil_class == "light":  # ASSUMED extended-check scenario
        return Scenario("marsh", oil_category="heavy", oil_coverage=20.0, oil_thickness=2.0, wave_exposure="low",
                        tidal_range="low", temperature_c=22.0, substrate_permeability="low"), 2.0
    raise ValueError(oil_class)


def mode_options(mode: str, extra: dict) -> dict | None:
    if mode == "P_v2_repro":
        return None
    if mode == "P_v3a_obs":
        return {}
    if mode == "P_v3b_erosion":
        return {"retreat_rate_m_per_yr": extra["retreat_rate_m_per_yr"]}
    if mode == "P_v3c_burial":
        return {"retreat_rate_m_per_yr": extra["retreat_rate_m_per_yr"],
                "burial_rate_cm_per_yr": extra["burial_rate_cm_per_yr"], **SEASONAL}
    raise ValueError(mode)


def sampled_grid(frame: pd.DataFrame, column: str) -> np.ndarray:
    values = frame[column].to_numpy(float)
    return np.clip(values / values[0], FLOOR, None) if values[0] > 0 else np.full(len(values), FLOOR)


def run_one(task: tuple) -> dict:
    """One engine run on the survey grid. Module-level so that worker processes can import it."""
    mode, oil_class, overrides, extra = task
    if mode == "P_v2_repro" and oil_class in CORE_CLASSES:
        frame = PU._call(oil_class, GRID_DAYS, overrides, None, None)  # the frozen F5 v2 call, verbatim
        return {"bulk": PU.total_fraction_grid(frame)}
    scenario, thickness = scenario_for(oil_class)
    frame = simulate_transect(scenario, "no_cleanup", GRID_DAYS, oil_thickness=thickness, penetration_depth_cm=2.0,
                              parameter_overrides=overrides or None, process_options=mode_options(mode, extra))
    if mode == "P_v2_repro":
        return {"bulk": PU.total_fraction_grid(frame)}
    rel = np.abs(frame.mass_balance_error_kg.to_numpy(float)) / float(frame.initial_oil_kg.iloc[0])
    return {"0-2cm": sampled_grid(frame, "sampled_pah_0_2cm_kg_m2"),
            "deeper": sampled_grid(frame, "sampled_pah_deeper_kg_m2"),
            "mb_rel": float(rel.max())}


# ------------------------------------------------------------------ draws
def base_draws(n: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    priors = PU.load_priors()
    influential = json.loads(V2_CARD.read_text())["influential_parameters"]
    rows = priors.set_index("parameter_id").loc[influential]
    unit = np.random.default_rng(SEED).random((n, len(influential)))
    draws = pd.DataFrame({rows.iloc[i].override_key: PU._unit_to_value(rows.iloc[i], unit[:, i])
                          for i in range(len(influential))})
    return draws, rows.reset_index()


def extra_draws(n: int) -> pd.DataFrame:
    out = {}
    for _, row in NEW_PRIORS.iterrows():
        unit = np.random.default_rng(SEED + int(row.stream)).random(n)
        out[row.override_key] = PU._unit_to_value(row, unit)
    return pd.DataFrame(out)


# ------------------------------------------------------------------ targets and baselines
def load_targets_for(classes) -> pd.DataFrame:
    """process_uncertainty.load_targets generalised to a set of oiling classes (identical for heavy + moderate)."""
    cells = pd.read_csv(PU.PAH_CELLS)
    cells = cells[cells.oil_class.isin(list(classes)) & (cells.pah_sum > 0)].copy()
    cells = cells.sort_values(["station", "depth_class", "t"])
    first = (cells.groupby(["station", "depth_class"], as_index=False).first()
             [["station", "depth_class", "t", "pah_sum"]].rename(columns={"t": "t0", "pah_sum": "pah0"}))
    merged = cells.merge(first, on=["station", "depth_class"])
    merged = merged[merged.t > merged.t0].copy()
    merged["obs"] = np.log(merged.pah_sum / merged.pah0)
    merged = merged.reset_index(drop=True)
    folds = PU.station_folds(merged.station, N_FOLDS, SEED)
    return merged.assign(fold=merged.station.map(folds), code=pd.factorize(merged.station)[0])


def emp_full_k() -> dict[str, float]:
    table = pd.read_csv(PU.PAH_CLASS)
    use = table[(table.outcome == "PAH sum") & (table.stratum_type == "oiling_class")]
    return {row.stratum: float(row.k_per_year) for _, row in use.iterrows()}


def emp_fold_predictions(targets: pd.DataFrame, all_cells: pd.DataFrame) -> tuple[np.ndarray, list[dict]]:
    pred = np.full(len(targets), np.nan)
    record = []
    for fold in range(N_FOLDS):
        test_stations = set(targets.loc[targets.fold == fold, "station"])
        train = all_cells[~all_cells.station.isin(test_stations)]
        assert not (set(train.station) & test_stations), "a test station leaked into B_emp_fold training"
        model = PD.fit_m1(train)
        mask = (targets.fold == fold).to_numpy()
        k = targets.loc[mask, "oil_class"].map(model["k"]).fillna(model["k_pooled"]).to_numpy(float)
        pred[mask] = -k * (targets.loc[mask, "t"].to_numpy(float) - targets.loc[mask, "t0"].to_numpy(float))
        record.append({"fold": fold, "n_test_stations": len(test_stations), "n_train_stations": int(train.station.nunique()),
                       "k_pooled": model["k_pooled"], **{f"k_{c}": model["k"].get(c, np.nan) for c in EXT_CLASSES}})
    return pred, record


# ------------------------------------------------------------------ calibration and metrics
def predictions(grids: dict, targets: pd.DataFrame, mode: str) -> np.ndarray:
    """(n_draws, n_cells) log-relative predictions for one mode."""
    days = np.asarray(GRID_DAYS, float)
    n = next(iter(grids.values())).shape[0]
    pred = np.empty((n, len(targets)))
    for (oil_class, depth), idx in targets.groupby(["oil_class", "depth_class"]).indices.items():
        key = "bulk" if mode == "P_v2_repro" else ("0-2cm" if depth == "0-2cm" else "deeper")
        rows = targets.iloc[idx]
        pred[:, idx] = PU.log_relative(days, grids[(oil_class, key)], rows.t, rows.t0)
    return pred


def calibrate(pred: np.ndarray, targets: pd.DataFrame) -> dict:
    obs = targets.obs.to_numpy(float)
    codes = targets.code.to_numpy()
    n = pred.shape[0]
    prior = PU._weighted_median(pred, np.full(n, 1.0 / n))
    held, lo, hi = (np.empty(len(targets)) for _ in range(3))
    ess = []
    for fold in range(N_FOLDS):
        train = (targets.fold != fold).to_numpy()
        test = ~train
        w = PU._weights(PU._station_loglik(pred, obs, codes, train))
        held[test] = PU._weighted_median(pred[:, test], w)
        for j in np.flatnonzero(test):
            lo[j] = PU._weighted_quantile(pred[:, j], w, 0.05)
            hi[j] = PU._weighted_quantile(pred[:, j], w, 0.95)
        ess.append(float(1.0 / np.sum(w ** 2)))
    full_w = PU._weights(PU._station_loglik(pred, obs, codes, np.ones(len(targets), dtype=bool)))
    return {"prior": prior, "calibrated": held, "p05": lo, "p95": hi, "ess_folds": ess,
            "ess_full": float(1.0 / np.sum(full_w ** 2)), "full_w": full_w}


def station_table(targets: pd.DataFrame, pred: np.ndarray) -> pd.DataFrame:
    frame = targets[["station", "oil_class"]].assign(ae=np.abs(pred - targets.obs.to_numpy(float)),
                                                     err=pred - targets.obs.to_numpy(float))
    return frame.groupby(["station", "oil_class"], as_index=False).agg(mae=("ae", "mean"), bias=("err", "mean"))


def score(targets: pd.DataFrame, pred: np.ndarray, reference: np.ndarray) -> dict:
    tab = station_table(targets, pred)
    ref = station_table(targets, reference)
    diff = tab.mae.to_numpy() - ref.mae.to_numpy()
    rng = np.random.default_rng(SEED)
    boots = np.array([diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(N_BOOT)])
    out = {"n_stations": int(len(tab)), "n_cells": int(len(targets)), "MAE": float(tab.mae.mean()),
           "bias": float(tab.bias.mean()), "diff_vs_B_emp_fold": float(diff.mean()),
           "diff_lo90": float(np.quantile(boots, 0.05)), "diff_hi90": float(np.quantile(boots, 0.95))}
    for cls in EXT_CLASSES:
        sub = tab[tab.oil_class == cls]
        out[f"MAE_{cls}"] = float(sub.mae.mean()) if len(sub) else np.nan
    return out


def posterior_rows(mode: str, draws: pd.DataFrame, ids: dict, weights: np.ndarray, identifiable: dict) -> list[dict]:
    rows = []
    for column in draws.columns:
        sample = draws[column].to_numpy(float)
        prior_q = np.quantile(sample, [0.05, 0.25, 0.50, 0.75, 0.95])
        post_q = [PU._weighted_quantile(sample, weights, q) for q in (0.05, 0.25, 0.50, 0.75, 0.95)]
        width_prior, width_post = prior_q[4] - prior_q[0], post_q[4] - post_q[0]
        shrink = 1.0 - width_post / width_prior if width_prior > 0 else 0.0
        outside = post_q[2] < prior_q[1] or post_q[2] > prior_q[3]
        rows.append({"mode": mode, "parameter_id": ids[column], "override_key": column,
                     "affects_prediction": identifiable[column],
                     **{f"prior_p{q}": v for q, v in zip(("05", "25", "50", "75", "95"), prior_q)},
                     **{f"post_p{q}": v for q, v in zip(("05", "25", "50", "75", "95"), post_q)},
                     "width90_prior": width_prior, "width90_post": width_post, "shrink": shrink,
                     "median_outside_prior_50": bool(outside), "differs": bool(shrink >= 0.30 or outside)})
    return rows


# ------------------------------------------------------------------ mass balance stress cases
def stress_cases(base_rows: pd.DataFrame) -> list[dict]:
    lows = {r.override_key: float(r.low) for _, r in base_rows.iterrows()}
    highs = {r.override_key: float(r.high) for _, r in base_rows.iterrows()}
    heavy, thick = PU.marsh_case("heavy")
    sand = Scenario("sand_beach", oil_category="medium", oil_coverage=50.0, oil_thickness=5.0)
    cases = [
        ("marsh heavy, prior upper bounds, all mechanisms", heavy, "no_cleanup", highs,
         {"retreat_rate_m_per_yr": 6.0, "burial_rate_cm_per_yr": 4.0, **SEASONAL}),
        ("marsh heavy, prior lower bounds, all mechanisms", heavy, "no_cleanup", lows,
         {"retreat_rate_m_per_yr": 0.1, "burial_rate_cm_per_yr": 0.1, **SEASONAL}),
        ("marsh heavy, manual_removal, all mechanisms", heavy, "manual_removal", {},
         {"retreat_rate_m_per_yr": 1.657, "burial_rate_cm_per_yr": 0.95, **SEASONAL}),
        ("sand beach medium, low_pressure_flushing, burial + seasonal", sand, "low_pressure_flushing", {},
         {"burial_rate_cm_per_yr": 2.0, **SEASONAL, "seasonal_amplitude_c": 12.0}),
    ]
    out = []
    for label, scenario, treatment, overrides, options in cases:
        frame = simulate_transect(scenario, treatment, GRID_DAYS, oil_thickness=thick if scenario is heavy else None,
                                  penetration_depth_cm=2.0 if scenario is heavy else None,
                                  parameter_overrides=overrides or None, process_options=options)
        init = float(frame.initial_oil_kg.iloc[0])
        last = frame.iloc[-1]
        out.append({"case": label, "treatment": treatment, "process_options": options,
                    "initial_oil_kg": init, "max_relative_error": float(frame.mass_balance_error_kg.abs().max() / init),
                    "final": {k: float(last[k]) for k in ("surface_oil_mass_kg", "subsurface_oil_mass_kg",
                              "evaporated_oil_kg", "biodegraded_oil_kg", "exported_oil_kg",
                              "treatment_removed_oil_kg", "eroded_oil_kg", "buried_oil_kg")}})
    return out


def all_off_vs_v1_1(base_rows: pd.DataFrame) -> dict:
    medians = {r.override_key: float(r["median"]) for _, r in base_rows.iterrows()}
    out = {}
    for cls in CORE_CLASSES:
        scenario, thick = PU.marsh_case(cls)
        kw = dict(oil_thickness=thick, penetration_depth_cm=2.0, parameter_overrides=medians)
        a = simulate_transect(scenario, "no_cleanup", GRID_DAYS, **kw)
        b = simulate_transect(scenario, "no_cleanup", GRID_DAYS, process_options={}, **kw)
        diff = np.abs(a.residual_oil_kg.to_numpy(float) - b.residual_oil_kg.to_numpy(float))
        out[cls] = {"max_abs_residual_diff_kg": float(diff.max()),
                    "max_rel_residual_diff": float(diff.max() / a.residual_oil_kg.iloc[0])}
    return out


# ------------------------------------------------------------------ main
def run(out_dir: Path = OUT_DIR, n: int = N_DRAWS, workers: int = 8, write_card: bool = True) -> dict:
    if (out_dir / "summary.txt").exists():
        raise SystemExit(f"{out_dir / 'summary.txt'} already exists; the gated run is not repeated.")
    out_dir.mkdir(parents=True, exist_ok=True)
    draws, base_rows = base_draws(n)
    extra = extra_draws(n)
    core = load_targets_for(CORE_CLASSES)
    ext = load_targets_for(EXT_CLASSES)
    ref_core = PU.load_targets()
    assert len(core) == len(ref_core) and core[["station", "t", "obs"]].equals(ref_core[["station", "t", "obs"]])

    tasks, keys = [], []
    for mode in MODES:
        for cls in EXT_CLASSES:
            for i in range(n):
                overrides = {c: float(draws.iloc[i][c]) for c in draws.columns}
                tasks.append((mode, cls, overrides, {c: float(extra.iloc[i][c]) for c in extra.columns}))
                keys.append((mode, cls, i))
    print(f"engine runs: {len(tasks)} on {workers} workers", flush=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(run_one, tasks, chunksize=max(1, len(tasks) // (workers * 40))))
    grids: dict = {mode: {} for mode in MODES}
    mb_runs = []
    for mode in MODES:
        for cls in EXT_CLASSES:
            rs = [results[j] for j, k in enumerate(keys) if k[0] == mode and k[1] == cls]
            for key in rs[0]:
                if key != "mb_rel":
                    grids[mode][(cls, key)] = np.vstack([r[key] for r in rs])
            if mode != "P_v2_repro":
                mb_runs.append({"mode": mode, "oil_class": cls, "n_runs": len(rs),
                                "max_relative_error": max(r["mb_rel"] for r in rs)})

    all_cells = PD.make_cells(pd.read_csv(PU.PAH_CELLS), "pah_sum")
    k_full = PD.fit_m1(all_cells)
    k_pub = emp_full_k()
    ids = {**{r.override_key: r.parameter_id for _, r in base_rows.iterrows()},
           **{r.override_key: r.parameter_id for _, r in NEW_PRIORS.iterrows()}}
    params_by_mode = {"P_v2_repro": list(draws.columns), "P_v3a_obs": list(draws.columns),
                      "P_v3b_erosion": [*draws.columns, "retreat_rate_m_per_yr"],
                      "P_v3c_burial": [*draws.columns, "retreat_rate_m_per_yr", "burial_rate_cm_per_yr"]}
    # Under the recalcitrant operator the surface-recalcitrant trajectory does not depend on the labile pool.
    inert = {"P_v2_repro": set(), "P_v3a_obs": {"labile_fraction", "evap"}, "P_v3b_erosion": {"labile_fraction", "evap"},
             "P_v3c_burial": {"labile_fraction", "evap"}}

    ablation, station_frames, posterior, set_summary = [], [], [], {}
    for set_name, targets in (("core", core), ("extended", ext)):
        emp_full = -targets.oil_class.map(k_pub).to_numpy(float) * (targets.t - targets.t0).to_numpy(float)
        emp_fold, fold_k = emp_fold_predictions(targets, all_cells)
        sp = targets[["station", "oil_class", "state", "fold", "depth_class", "t0", "t", "obs"]].copy()
        sp.insert(0, "set", set_name)
        sp["B_emp_full"], sp["B_emp_fold"] = emp_full, emp_fold
        models = {"B_emp_full": (emp_full, None), "B_emp_fold": (emp_fold, None)}
        cal_by_mode = {}
        for mode in MODES:
            pred = predictions(grids[mode], targets, mode)
            cal = calibrate(pred, targets)
            cal_by_mode[mode] = cal
            sp[f"{mode}_prior"], sp[f"{mode}_calibrated"] = cal["prior"], cal["calibrated"]
            if mode == GATED_MODE:
                sp[f"{mode}_calibrated_p05"], sp[f"{mode}_calibrated_p95"] = cal["p05"], cal["p95"]
            models[f"{mode}_prior"] = (cal["prior"], None)
            models[f"{mode}_calibrated"] = (cal["calibrated"], cal)
            if set_name == "core":
                cols = params_by_mode[mode]
                full = pd.concat([draws, extra], axis=1)[cols]
                posterior += posterior_rows(mode, full, ids, cal["full_w"], {c: c not in inert[mode] for c in cols})
        for name, (pred, cal) in models.items():
            row = {"set": set_name, "model": name, **score(targets, pred, emp_fold)}
            row["ess_full"] = cal["ess_full"] if cal else np.nan
            row["ess_fold_min"] = min(cal["ess_folds"]) if cal else np.nan
            row["ess_fold_mean"] = float(np.mean(cal["ess_folds"])) if cal else np.nan
            row["ess_folds"] = ";".join(f"{e:.1f}" for e in cal["ess_folds"]) if cal else ""
            ablation.append(row)
        station_frames.append(sp)
        set_summary[set_name] = {"fold_k": fold_k}

    ablation = pd.DataFrame(ablation)
    ablation.to_csv(out_dir / "ablation_cv.csv", index=False)
    pd.concat(station_frames, ignore_index=True).to_csv(out_dir / "station_predictions.csv", index=False)
    pd.DataFrame(posterior).to_csv(out_dir / "posterior_v3.csv", index=False)

    stress = stress_cases(base_rows)
    mb_max = max([r["max_relative_error"] for r in mb_runs] + [c["max_relative_error"] for c in stress])
    mass = {"engine": MODEL_VERSION_V1_2, "tolerance_relative": MB_TOL,
            "identity": "surface + subsurface + evaporated + biodegraded + exported + treatment_removed + eroded + buried = initial",
            "calibration_runs": mb_runs, "stress_cases": stress, "v1_2_all_off_vs_v1_1": all_off_vs_v1_1(base_rows),
            "max_relative_error": mb_max, "pass": bool(mb_max < MB_TOL)}
    (out_dir / "mass_balance_check.json").write_text(json.dumps(mass, indent=2) + "\n")

    core_ab = ablation[ablation.set == "core"].set_index("model")
    gated = core_ab.loc[f"{GATED_MODE}_calibrated"]
    emp = core_ab.loc["B_emp_fold"]
    v2_gate = json.loads(V2_CARD.read_text())["gate"]
    checks = {
        "beats_own_prior": bool(gated.MAE < core_ab.loc[f"{GATED_MODE}_prior"].MAE),
        "beats_B_emp_fold": bool(gated.MAE < emp.MAE),
        "bias_within_margin": bool(abs(gated.bias) <= abs(emp.bias) + BIAS_MARGIN),
        "mass_balance": bool(mb_max < MB_TOL),
    }
    summary = {
        "n_draws": n, "core_cells": int(len(core)), "core_stations": int(core.station.nunique()),
        "extended_cells": int(len(ext)), "extended_stations": int(ext.station.nunique()),
        "gate_checks": checks, "gate_pass": all(checks.values()),
        "v2_reproduction": {
            "mae_prior": float(core_ab.loc["P_v2_repro_prior"].MAE), "frozen_mae_prior": v2_gate["mae_prior"],
            "mae_calibrated": float(core_ab.loc["P_v2_repro_calibrated"].MAE),
            "frozen_mae_calibrated": v2_gate["mae_calibrated"],
            "ess_full": float(core_ab.loc["P_v2_repro_calibrated"].ess_full), "frozen_ess_full": v2_gate["ess_full"],
            "mae_B_emp_full": float(core_ab.loc["B_emp_full"].MAE), "frozen_mae_empirical": v2_gate["mae_empirical"]},
        "fit_m1_full_sample_k": {c: k_full["k"].get(c) for c in EXT_CLASSES},
        "published_k": {c: k_pub[c] for c in EXT_CLASSES},
        "fold_k": set_summary,
    }
    if n == N_DRAWS:
        rep = summary["v2_reproduction"]
        summary["v2_reproduced_exactly"] = bool(
            np.isclose(rep["mae_prior"], rep["frozen_mae_prior"], rtol=0, atol=1e-12)
            and np.isclose(rep["mae_calibrated"], rep["frozen_mae_calibrated"], rtol=0, atol=1e-12))
    write_summary(out_dir, ablation, mass, summary)
    if write_card:
        write_model_card(ablation, summary)
    return summary


def write_summary(out_dir: Path, ablation: pd.DataFrame, mass: dict, summary: dict) -> None:
    lines = ["F5 process model v3 (engine adr_shoreline_transport_v1_2), run once. Pre-specification: module docstring of",
             "validation/f5_process_v3.py. Status experimental; decision_path false whatever the gate says.", ""]
    for set_name in ("core", "extended"):
        sub = ablation[ablation.set == set_name]
        first = sub.iloc[0]
        label = "core (gated)" if set_name == "core" else "extended (light + moderate + heavy; not gated)"
        lines.append(f"Held-out station MAE of ln(PAH / first PAH), {label}: {first.n_stations} stations, {first.n_cells} cells.")
        lines.append("  model                      MAE     bias    MAE-B_emp_fold [90% CI]        ESS full / fold min")
        for _, r in sub.iterrows():
            ess = f"{r.ess_full:7.1f} / {r.ess_fold_min:6.1f}" if np.isfinite(r.ess_full) else ""
            lines.append(f"  {r.model:24s} {r.MAE:.4f} {r.bias:+.4f}  {r.diff_vs_B_emp_fold:+.4f} [{r.diff_lo90:+.4f}, {r.diff_hi90:+.4f}]  {ess}")
        lines.append("")
    rep = summary["v2_reproduction"]
    lines.append(f"F5 v2 reproduction: prior {rep['mae_prior']:.10f} (frozen {rep['frozen_mae_prior']:.10f}), calibrated "
                 f"{rep['mae_calibrated']:.10f} (frozen {rep['frozen_mae_calibrated']:.10f}), ESS {rep['ess_full']:.2f} "
                 f"(frozen {rep['frozen_ess_full']:.2f}); historical full-sample empirical {rep['mae_B_emp_full']:.4f} "
                 f"(frozen {rep['frozen_mae_empirical']:.4f}).")
    if "v2_reproduced_exactly" in summary:
        lines.append(f"  reproduced exactly: {summary['v2_reproduced_exactly']}")
    lines.append("fit_m1 full-sample k (published): " + ", ".join(
        f"{c} {summary['fit_m1_full_sample_k'][c]:.6f} ({summary['published_k'][c]:.6f})" for c in EXT_CLASSES))
    lines.append(f"Mass balance: max relative error {mass['max_relative_error']:.3e} over every v1_2 run and stress case "
                 f"(tolerance {MB_TOL:g}); pass {mass['pass']}.")
    lines.append("")
    lines.append(f"Gate ({GATED_MODE} calibrated, core): " + "; ".join(f"{k} {v}" for k, v in summary["gate_checks"].items()))
    if summary["gate_pass"]:
        lines.append("GATE: PASS. Eligible for owner review only; status stays experimental, decision_path false.")
    else:
        lines.append("GATE: FAIL. Process model v3 stays experimental and must not enter the decision path.")
    (out_dir / "summary.txt").write_text("\n".join(lines) + "\n")


def write_model_card(ablation: pd.DataFrame, summary: dict) -> None:
    core = ablation[ablation.set == "core"].set_index("model")
    card = {
        "name": "process-model-v3",
        "model_id": "process_model_v3",
        "status": "experimental",
        "label": "illustrative",
        "decision_path": False,
        "built": date.today().isoformat(),
        "plan": "docs/CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md (section 2.3, Session 4)",
        "validation_script": "validation/f5_process_v3.py",
        "engine": MODEL_VERSION_V1_2,
        "gated_mode": GATED_MODE,
        "process_options": {"retreat_rate_m_per_yr": "calibrated", "burial_rate_cm_per_yr": "calibrated", **SEASONAL},
        "new_priors": NEW_PRIORS.drop(columns="stream").to_dict(orient="records"),
        "observation_operator": "mean surface-recalcitrant density over the original oiled band in the moving-edge frame (0-2 cm)",
        "core_metrics": {m: {"MAE": float(core.loc[m].MAE), "bias": float(core.loc[m].bias)} for m in core.index},
        "gate": {**summary["gate_checks"], "gate_pass": summary["gate_pass"]},
        "v2_reproduction": summary["v2_reproduction"],
        "decision_path_statement": (
            "Experimental. Not wired into decision_pipeline or the registry. A gate pass makes the model eligible for "
            "owner review only."),
        "limits": (
            "Seasonal forcing, light-class scenario and the buried-oil isolation are ASSUMED. Cleanup is unrecorded at the "
            "DIVER stations. Under the recalcitrant operator labile_fraction and evap do not affect the prediction."),
    }
    CARD_PATH.write_text(json.dumps(card, indent=2) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT_DIR)
    parser.add_argument("--n", type=int, default=N_DRAWS)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    gated = args.out.resolve() == OUT_DIR.resolve() and args.n == N_DRAWS
    if args.out.resolve() == OUT_DIR.resolve() and not gated:
        raise SystemExit("a smoke run (--n below 1500) must use a different --out directory")
    summary = run(args.out, args.n, args.workers, write_card=gated)
    print(json.dumps({"gate_checks": summary["gate_checks"], "gate_pass": summary["gate_pass"]}, indent=2))


if __name__ == "__main__":
    main()
