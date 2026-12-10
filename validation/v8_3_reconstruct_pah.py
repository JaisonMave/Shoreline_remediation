"""V8.3 WP3 (chemical pillar): prediction-level held-out metrics for the PAH hybrid benchmark.

Reconstructs, WITHOUT changing any protocol, the held-out predictions of validation/ml_pah_hybrid_benchmark.py
(ML-T2, whole-station 5-fold, F5/v3 precomputed folds; core = heavy+moderate 61 stations/130 cells, extended = +light
85 stations/188 cells) by calling that module's functions in-process, and re-scores them with the V8.3 metrics module.

Target (exactly as in the benchmark): obs = ln(PAH_sum(t) / PAH_sum(t0)), 0-2 cm, t0 = the station's first positive
campaign; every model predicts this ln ratio. Initial log concentration C0 = ln_pah0 = ln PAH_sum(t0) (ppb, as in the
source table).
  absolute log scale  : observed = obs + ln_pah0, predicted = pred + ln_pah0 (anchor-inflated R^2)
  change scale        : observed = obs, predicted = pred  (= prediction minus measured initial log concentration)
  baseline (no change): predicted ln ratio 0, i.e. absolute prediction C0.
Nothing is written to results/ml_benchmarks; outputs go to results/v8_3_validation/pah/.

Acceptance check: the reconstructed station-weighted MAE of every model must equal the frozen
results/ml_benchmarks/pah_hybrid_leaderboard.csv MAE to 1e-6 (the leaderboard is rounded to 6 decimals).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, ROOT.as_posix())

from src.shoreline_remediation import ml_benchmark as MB  # noqa: E402
from src.shoreline_remediation import v8_3_metrics as VM  # noqa: E402
from validation import f5_process_v3 as F  # noqa: E402
from validation import ml_pah_hybrid_benchmark as B  # noqa: E402
from validation import pah_decline as PD  # noqa: E402

OUT = ROOT / "results" / "v8_3_validation" / "pah"
FROZEN = ROOT / "results" / "ml_benchmarks" / "pah_hybrid_leaderboard.csv"
PROTOCOL = "station_grouped_5fold_F5v3_precomputed"
TARGET = "ln_pah_sum_ratio_to_first_campaign"
N_BOOT = 2000
BOOT_SEED = 0
TOL = 1e-6
GRID_DIFF: dict = {}   # max |regenerated P_v3c_burial_calibrated - F5/v3 column| per set


def collect_set(name: str, grids: dict, cells: pd.DataFrame, models, n_jobs: int, cache_dir: str | None):
    """Replicates B.run_f5_set but keeps and returns the held-out prediction table (B.run_f5_set discards it)."""
    df, f5 = B.build_f5_set(name)
    pred_mat = F.predictions(grids, df, B.GATED_MODE)
    cal = F.calibrate(pred_mat, df)
    for col, arr in (("P_v3c_burial_calibrated", cal["calibrated"]),):
        diff = float(np.max(np.abs(arr - f5[col].to_numpy(float))))
        GRID_DIFF[name] = diff          # recorded, not asserted: the MAE check at 1e-6 is the acceptance test
        if diff > 1e-9:
            print(f"WARNING {name}: regenerated {col} differs from F5/v3 by {diff:.3e} (benchmark asserts 1e-9)", flush=True)
    spec = B.make_spec(loso=False)
    fac = B.factories(spec, cells, set(df.station), pred_mat, df.code.to_numpy(), cache_dir, models)
    t0 = time.time()
    res = MB.run_outer_cv(df, spec, fac, "fold", conformal_schemes=("cross",), alpha=B.ALPHA, n_jobs=n_jobs)
    print(f"{name}: {len(res)} fold fits in {time.time() - t0:.0f} s", flush=True)
    lb, _iv, preds = B.score_set(name, df, res, spec, list(fac))
    return df, preds, lb


def long_frame(name: str, df: pd.DataFrame, preds: pd.DataFrame) -> pd.DataFrame:
    """One row per (model, held-out cell) with absolute/change scale columns."""
    p = preds.rename(columns={"pred": "pred_ratio"}).copy()
    d = df.reset_index().rename(columns={"index": "row"})
    d = d[["row", "station", "state", "oil_class", "t", "t0", "ln_pah0", "obs", "fold", "depth_class"]]
    m = p.drop(columns=["fold", "obs"], errors="ignore").merge(d, on="row", how="left", validate="m:1")
    m["set"] = name
    m["initial_log"] = m.ln_pah0
    m["obs_abs"] = m.obs + m.ln_pah0
    m["pred_abs"] = m.pred_ratio + m.ln_pah0
    m["obs_chg"] = m.obs
    m["pred_chg"] = m.pred_ratio
    m["observation_id"] = (m.station.astype(str) + "|" + m.depth_class.astype(str) + "|"
                           + m.t.round(6).astype(str))
    return m


DECLINE_SUMMARY = ROOT / "results" / "pah_decline" / "summary.csv"


def collect_decline() -> pd.DataFrame:
    """Held-out predictions of pah_decline_v1 (M1) and its M0 no-change baseline, regenerated with the frozen protocol
    (validation.pah_decline.cross_validate: whole-station grouped 5-fold, seed 20261112, ln PAH sum, all oiling classes,
    all depth classes). Same set of 196 stations / 482 cells as results/pah_decline/summary.csv. No interval export."""
    cells = PD.make_cells(pd.read_csv(B.PU.PAH_CELLS), "pah_sum")
    pr = PD.cross_validate(cells)
    parts = []
    for mid, col in (("pah_decline_v1_M1", "pred_m1"), ("pah_decline_v1_M0_nochange", "pred_m0")):
        d = pd.DataFrame({"row": np.arange(len(pr)), "model": mid, "fold": pr.fold.to_numpy(),
                          "pred_ratio": pr[col].to_numpy(float) - pr.a_y.to_numpy(float),
                          "station": pr.station.to_numpy(), "state": pr.state.to_numpy(),
                          "oil_class": pr.oil_class.to_numpy(), "t": pr.t.to_numpy(float), "t0": pr.a_t.to_numpy(float),
                          "ln_pah0": pr.a_y.to_numpy(float), "obs": (pr.y - pr.a_y).to_numpy(float),
                          "depth_class": pr.depth_class.to_numpy(), "cross_lo": np.nan, "cross_hi": np.nan})
        d["set"] = "decline_v1"
        d["initial_log"] = d.ln_pah0
        d["obs_abs"], d["pred_abs"] = d.obs + d.ln_pah0, d.pred_ratio + d.ln_pah0
        d["obs_chg"], d["pred_chg"] = d.obs, d.pred_ratio
        d["observation_id"] = (d.station.astype(str) + "|" + d.depth_class.astype(str) + "|" + d.t.round(6).astype(str))
        parts.append(d)
    return pd.concat(parts, ignore_index=True)


def decline_reproduction(long: pd.DataFrame) -> pd.DataFrame:
    fz = pd.read_csv(DECLINE_SUMMARY)
    fz = fz[fz.outcome == "PAH sum"].iloc[0]
    rows = []
    for m, col in (("pah_decline_v1_M1", "MAE_M1"), ("pah_decline_v1_M0_nochange", "MAE_M0")):
        got = station_weighted_mae(long[long.model == m])
        rows.append({"set": "decline_v1", "model": m, "recon_MAE": got, "frozen_MAE": float(fz[col]),
                     "abs_diff": abs(got - float(fz[col])), "pass": abs(got - float(fz[col])) <= TOL})
    return pd.DataFrame(rows)


def station_weighted_mae(sub: pd.DataFrame) -> float:
    e = (sub.pred_chg - sub.obs_chg).abs()
    return float(e.groupby(sub.station).mean().mean())


def reproduction_check(long: pd.DataFrame, frozen: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (s, m), sub in long.groupby(["set", "model"]):
        fz = frozen[(frozen.set == s) & (frozen.model == m)]
        got = station_weighted_mae(sub)
        ref = float(fz.MAE.iloc[0]) if len(fz) else np.nan
        rows.append({"set": s, "model": m, "recon_MAE": got, "frozen_MAE": ref,
                     "abs_diff": abs(got - ref) if len(fz) else np.nan,
                     "pass": bool(len(fz) and abs(got - ref) <= TOL)})
    return pd.DataFrame(rows)


def _flat(prefix: str, m: dict, keep) -> dict:
    return {f"{prefix}{k}": m.get(k) for k in keep}


KEEP = ("r2", "rmse", "mae", "bias", "skill_rmse", "skill_mae", "nrmse_sd", "obs_sd", "pearson_r")


def metrics_rows(long: pd.DataFrame, do_boot: bool = True) -> pd.DataFrame:
    rows = []
    for (s, m), sub in long.groupby(["set", "model"], sort=False):
        sub = sub.reset_index(drop=True)
        sub["base_abs"] = sub.initial_log
        sub["base_chg"] = 0.0
        for cls in ["all", *sorted(sub.oil_class.unique())]:
            q = sub if cls == "all" else sub[sub.oil_class == cls].reset_index(drop=True)
            if len(q) < 3:
                continue
            base = {"set": s, "model": m, "oil_class": cls, "n_cells": len(q), "n_stations": int(q.station.nunique())}
            obsw = VM.log_change_metrics(q.obs_abs, q.pred_abs, q.initial_log, baseline=q.base_abs)
            stw_a = VM.group_weighted(q, "obs_abs", "pred_abs", "station", baseline="base_abs")
            stw_c = VM.group_weighted(q, "obs_chg", "pred_chg", "station", baseline="base_chg")
            row = {**base,
                   **_flat("abs_obsw_", obsw["absolute"], KEEP), **_flat("chg_obsw_", obsw["change"], KEEP),
                   **_flat("abs_stw_", stw_a, KEEP), **_flat("chg_stw_", stw_c, KEEP)}
            if do_boot and q.station.nunique() >= 5:
                for scale, (o, p, b) in {"abs": ("obs_abs", "pred_abs", "base_abs"),
                                         "chg": ("obs_chg", "pred_chg", "base_chg")}.items():
                    lo, hi, pt = VM.bootstrap_ci(q, o, p, metric="r2", group="station", n_boot=N_BOOT,
                                                 seed=BOOT_SEED, level=0.90, baseline=b)
                    row[f"{scale}_obsw_r2_boot90_lo"], row[f"{scale}_obsw_r2_boot90_hi"] = lo, hi
            # original (ppb) scale: C = exp(C0 + ln ratio); point back-transform, NO smearing (median-type
            # predictions; exp of the predicted log is the median estimate, not the mean). Heavy-tailed: dominated
            # by a few high-concentration cells -> descriptive only.
            c_obs, c_pred, c0 = np.exp(q.obs_abs), np.exp(q.pred_abs), np.exp(q.initial_log)
            ro = VM.regression_metrics(c_obs, c_pred, baseline=c0)
            row.update({"ppb_rmse": ro["rmse"], "ppb_mae": ro["mae"], "ppb_skill_rmse_vs_C0": ro["skill_rmse"],
                        "ppb_obs_sd": ro["obs_sd"]})
            rr = VM.regression_metrics(np.exp(q.obs_chg), np.exp(q.pred_chg), baseline=np.ones(len(q)))
            row.update({"ratio_rmse": rr["rmse"], "ratio_mae": rr["mae"], "ratio_skill_rmse_vs_nochange": rr["skill_rmse"]})
            rows.append(row)
    return pd.DataFrame(rows)


def export_predictions(long: pd.DataFrame, lbmap: dict):
    """lbmap: {(set, model): bool} whether the frozen leaderboard MAE was reproduced to 1e-6."""
    frames = []
    for (s, m), sub in long.groupby(["set", "model"], sort=False):
        lo, hi = sub.get("cross_lo"), sub.get("cross_hi")
        ok = lo is not None and np.isfinite(lo).all() and np.isfinite(hi).all()
        frames.append(VM.make_prediction_frame(
            observation_id=sub.observation_id.tolist(), model_id=f"{m}", model_version=f"ml_pah_hybrid_benchmark/{s}",
            pillar="chemical", target=TARGET + "_absolute_log_ppb", units="ln(ppb), PAH sum 0-2 cm",
            transform="natural log; predicted = predicted ln ratio + ln C0",
            observed=sub.obs_abs.tolist(), predicted=sub.pred_abs.tolist(), baseline=sub.initial_log.tolist(),
            lower=(sub.cross_lo + sub.initial_log).tolist() if ok else None,
            upper=(sub.cross_hi + sub.initial_log).tolist() if ok else None,
            interval_method="cross_conformal_90_station_inner_GroupKFold4" if ok else None,
            fold=sub.fold.astype(int).astype(str).tolist(), protocol=f"{PROTOCOL}/{s}",
            group_type="station", group_id=sub.station.astype(str).tolist(), study="DWH_SCAT_PAH_LA",
            station=sub.station.astype(str).tolist(), spill="Deepwater Horizon",
            oiling_severity=sub.oil_class.tolist(), time=sub.t.tolist(),
            provenance="reconstructed in-process from validation/ml_pah_hybrid_benchmark.py (frozen protocol); "
                       "absolute scale = ln ratio + ln C0; baseline = C0 (no change); "
                       f"reproduces_frozen_MAE_1e-6={lbmap.get((s, m))}"))
    return pd.concat(frames, ignore_index=True)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sets", default="core,extended")
    ap.add_argument("--models", default=None)
    ap.add_argument("--n-jobs", type=int, default=-1)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--cache-dir", default=str(Path(tempfile.gettempdir()) / "ml_pah_hybrid_cache"))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--no-boot", action="store_true")
    a = ap.parse_args(argv)
    out = Path(a.out)
    if "ml_benchmarks" in out.as_posix():
        raise SystemExit("refusing to write into protected results/ml_benchmarks")
    os.environ.setdefault("PYTHONWARNINGS", "ignore")
    Path(a.cache_dir).mkdir(parents=True, exist_ok=True)
    models = list(B.MODELS) if a.models is None else [m.strip() for m in a.models.split(",")]
    if "B_emp_fold" not in models:
        models = ["B_emp_fold"] + models
    t_start = time.time()
    cells = B.all_cells()
    grids = B.process_grids(F.N_DRAWS, a.workers, a.cache_dir)
    longs, runtimes = [], {}
    for name in a.sets.split(","):
        t1 = time.time()
        df, preds, lb = collect_set(name, grids, cells, models, a.n_jobs, a.cache_dir)
        longs.append(long_frame(name, df, preds))
        runtimes[name] = time.time() - t1
    dec = collect_decline()
    longs.append(dec)
    long = pd.concat(longs, ignore_index=True)
    frozen = pd.read_csv(FROZEN)
    rep = pd.concat([reproduction_check(long[long.set != "decline_v1"], frozen), decline_reproduction(dec)],
                    ignore_index=True)
    out.mkdir(parents=True, exist_ok=True)
    rep.to_csv(out / "pah_reproduction_check.csv", index=False, lineterminator="\n")
    print(rep.to_string(index=False))
    met = metrics_rows(long, do_boot=not a.no_boot)
    met = met.merge(rep.rename(columns={"recon_MAE": "recon_station_MAE", "abs_diff": "repro_abs_diff_MAE",
                                        "pass": "reproduces_frozen_MAE_1e-6"}),
                    on=["set", "model"], how="left")
    met = met.round(8)
    met.to_csv(out / "pah_metrics.csv", index=False, lineterminator="\n")
    pf = export_predictions(long, {(r.set, r.model): bool(r['pass']) for _, r in rep.iterrows()})
    config = {"script": "validation/v8_3_reconstruct_pah.py", "frozen_leaderboard": FROZEN.relative_to(ROOT).as_posix(),
              "protocol": PROTOCOL, "target": TARGET, "sets": a.sets + ",decline_v1", "n_boot": N_BOOT, "boot_seed": BOOT_SEED,
              "boot_unit": "station cluster", "ci_level": 0.90, "reproduction_tol": TOL,
              "reproduction_all_pass": bool(rep["pass"].all()), "reproduction_max_abs_diff": float(rep.abs_diff.max()),
              "n_models": int(rep.model.nunique()), "runtime_s": runtimes, "total_runtime_s": time.time() - t_start,
              "n_draws": int(F.N_DRAWS), "regenerated_process_vs_f5v3_max_abs_diff": GRID_DIFF,
              "original_scale_note": "ppb = exp(ln C0 + ln ratio), point back-transform without Duan smearing"}
    VM.write_predictions(pf, out / "pah_hybrid_predictions", config)
    (out / "pah_manifest.json").write_text(json.dumps(config, indent=2, sort_keys=True, default=str) + "\n")
    print("reproduction all pass:", config["reproduction_all_pass"], "max diff", config["reproduction_max_abs_diff"])
    return rep, met


if __name__ == "__main__":
    main()
