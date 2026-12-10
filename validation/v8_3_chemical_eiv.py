"""V8.3 experiment X-C1 (pre-registered in docs/autonomous_v8_3/EXPERIMENT_REGISTER.csv before this script ran).

Question: does modelling the t0 measurement error of ln PAH recover genuine PAH decline skill?
Data: C-BENCH core set (61 stations, 130 cells, 0-2 cm), frozen precomputed whole-station 5 folds; later-interval
targets are the 69 changes between consecutive post-t0 campaigns (40 stations). Everything is fitted inside the
training folds; held-out stations never enter any fit (asserted).

Reliability lambda = 1 - sigma2_m / var(ln PAH0).
  Route 1 (replicates): not available. Each station-campaign cell is the MEDIAN of n_samples >= 1 replicate cores
  (results/pah_decline/station_campaign.csv), but the sample-level table is built from raw DIVER files
  (data/external/diver_dwh, not in the repository) and only the medians are stored. sigma2_m therefore cannot be
  estimated from replicates here. The route was chosen from data availability, before any model was scored.
  Route 2 (registered fallback): lambda = clip(s_later / s_anchored, 0, 1), s = slope of the decline rate on ln PAH0
  (controlling heavy and est_share0), s_anchored from intervals starting at t0, s_later from consecutive post-t0
  intervals (exactly the quantities of rtm_diagnostic, recomputed on training stations only).

Models (all fitted on training stations):
  C3_EIV   C3 (environment-dependent first-order) with ln PAH0* = m + lambda (ln PAH0 - m), m = training mean.
  C1_EIV   first-order k by class fitted to the de-biased target obs + (1-lambda)(ln PAH0 - m); prediction on the
           anchored target = -k_class elapsed - (1-lambda)(ln PAH0 - m).
  LI_EIV   later-interval model: change = -exp(b0 + b1 (ln PAH0* - 7.5) + b2 heavy) * dt, fitted to later intervals
           only (est_share0 omitted: unidentified in C3, at its bound in every fold; disclosed deviation, D1).
  Ablation LI_raw: the same with raw ln PAH0 (lambda = 1) to separate the effect of the shrinkage.
  Post hoc sensitivity (not registered, labelled): *_lamdiff use a moment estimator
  lambda = 1 - (s_later - s_anchored) / mean(1/elapsed), which accounts for the 1/elapsed scaling of the t0 error in
  the rate; the registered ratio estimator ignores that scaling.
Reference: B_emp_fold (existing first-order reference). Primary metric: later-interval R2.
Outputs: results/v8_3_experiments/chemical_eiv/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src", ROOT / "validation"):
    sys.path.insert(0, str(p))
import ml_pah_hybrid_benchmark as BM  # noqa: E402
import v8_3_chemical_experiments as X0  # noqa: E402
from shoreline_remediation import v8_3_metrics as M  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "chemical_eiv"
PRED0 = ROOT / "results" / "v8_3_experiments" / "chemical" / "heldout_predictions_core.csv"
REPLICATES = ROOT / "data" / "external" / "diver_dwh" / "extracted_csv"   # raw sample level; absent from the repository
N_BOOT = 2000
REF = "B_emp_fold"


# ------------------------------------------------------------------ reliability
def replicate_route_available() -> tuple[bool, str]:
    """Sample-level (replicate) ln PAH values exist only in the raw DIVER files; check availability."""
    if REPLICATES.exists() and any(REPLICATES.iterdir()):
        return True, f"raw DIVER sample files present at {REPLICATES}"
    return False, (f"raw DIVER sample files absent ({REPLICATES.relative_to(ROOT)} not in the repository); "
                   "results/pah_decline/station_campaign.csv stores only per-cell medians of n_samples cores")


def estimate_lambda(tr: pd.DataFrame, method: str = "ratio") -> dict:
    """Reliability of ln PAH0 from training rows only (columns station,t,obs,elapsed,ln_pah0,heavy,est_share0).

    ratio   : lambda = s_later / s_anchored (registered fallback), clipped to [0, 1]
    lamdiff : lambda = 1 - (s_later - s_anchored) / mean(1/elapsed), clipped (post hoc sensitivity)
    """
    r = X0.rtm_diagnostic(tr.reset_index(drop=True), n_boot=2, seed=0)   # n_boot=2: only the point slopes are used
    s_a = r["intervals_from_t0"]["slope_rate_per_ln_pah0"]
    s_l = r["later_intervals_without_t0"]["slope_rate_per_ln_pah0"]
    if method == "ratio":
        raw = s_l / s_a if abs(s_a) > 1e-12 else float("nan")
    elif method == "lamdiff":
        raw = 1.0 - (s_l - s_a) / float(np.mean(1.0 / tr.elapsed.to_numpy(float)))
    else:
        raise ValueError(method)
    lam = float(np.clip(raw, 0.0, 1.0)) if np.isfinite(raw) else 1.0
    return {"lambda": lam, "lambda_unclipped": float(raw), "slope_anchored": s_a, "slope_later": s_l,
            "n_anchored": r["intervals_from_t0"]["n_intervals"], "n_later": r["later_intervals_without_t0"]["n_intervals"],
            "method": method}


def shrink(ln_pah0, m: float, lam: float):
    return m + lam * (np.asarray(ln_pah0, float) - m)


# ------------------------------------------------------------------ later intervals
def later_intervals(df: pd.DataFrame) -> pd.DataFrame:
    """Consecutive post-t0 campaign pairs per station: dy, dt and the station's t0 covariates, plus row indices."""
    rows = []
    for st, g in df.sort_values("t").groupby("station"):
        for i in range(len(g) - 1):
            a, b = g.iloc[i], g.iloc[i + 1]
            rows.append({"station": st, "i": g.index[i], "j": g.index[i + 1], "dt": b.t - a.t, "dy": b.obs - a.obs,
                         "ln_pah0": a.ln_pah0, "heavy": a.heavy, "est_share0": a.est_share0})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ fitters (train -> predict function)
def c3_eiv_fit(tr, lam):
    m = float(tr.ln_pah0.mean())
    f, info = X0.c3_fit(tr.assign(ln_pah0=shrink(tr.ln_pah0, m, lam)))
    return (lambda d: f(d.assign(ln_pah0=shrink(d.ln_pah0, m, lam)))), {**info, "m": m, "lambda": lam}


def c1_eiv_fit(tr, lam):
    m = float(tr.ln_pah0.mean())
    adj = tr.obs.to_numpy(float) + (1 - lam) * (tr.ln_pah0.to_numpy(float) - m)    # remove E[-eps0 | ln PAH0]
    t = tr.elapsed.to_numpy(float)
    k = {}
    for c in tr.oil_class.unique():
        s = (tr.oil_class == c).to_numpy()
        k[c] = float(-(t[s] @ adj[s]) / (t[s] @ t[s]))
    return (lambda d: -d.oil_class.map(k).to_numpy(float) * d.elapsed.to_numpy(float)
            - (1 - lam) * (d.ln_pah0.to_numpy(float) - m)), {"k": k, "m": m, "lambda": lam}


def _li_z(b, x, heavy):
    return b[0] + b[1] * (x - 7.5) + b[2] * heavy


def li_fit(tr, lam):
    """Fitted to later intervals of the training stations only; x = ln PAH0* (lam=1 -> raw ln PAH0)."""
    m = float(tr.ln_pah0.mean())
    L = later_intervals(tr.reset_index(drop=True))
    x = shrink(L.ln_pah0, m, lam)
    h = L.heavy.to_numpy(float)
    r = least_squares(lambda b: -np.exp(_li_z(b, x, h)) * L.dt.to_numpy(float) - L.dy.to_numpy(float),
                      x0=[np.log(0.4), 0, 0], bounds=([-6, -2, -3], [3, 2, 3]))
    b = r.x

    def rate(d):
        return np.exp(_li_z(b, shrink(d.ln_pah0, m, lam), d.heavy.to_numpy(float)))

    # anchored change = rate * elapsed (no RTM term; the model is fitted to targets without t0 error)
    return (lambda d: -rate(d) * d.elapsed.to_numpy(float)), {"b": b.tolist(), "m": m, "lambda": lam,
                                                              "n_intervals_fit": int(len(L)), "success": bool(r.success),
                                                              "_rate": rate}


# ------------------------------------------------------------------ run
SPECS = [  # (model name, fitter, lambda method or None for 1.0)
    ("C3_EIV", c3_eiv_fit, "ratio"), ("C1_EIV", c1_eiv_fit, "ratio"), ("LI_EIV", li_fit, "ratio"),
    ("LI_raw", li_fit, None),
    ("C3_EIV_lamdiff", c3_eiv_fit, "lamdiff"), ("C1_EIV_lamdiff", c1_eiv_fit, "lamdiff"),
    ("LI_EIV_lamdiff", li_fit, "lamdiff"),
]


def run(n_boot: int = N_BOOT, out: Path = OUT):
    df, _ = BM.build_f5_set("core")
    df = df.reset_index(drop=True)
    P0 = pd.read_csv(PRED0)
    assert len(P0) == len(df) and (P0.station.astype(str).to_numpy() == df.station.astype(str).to_numpy()).all() \
        and np.allclose(P0.obs, df.obs, atol=1e-5) and (P0.fold.to_numpy() == df.fold.to_numpy()).all()
    avail, why = replicate_route_available()
    route = "replicates" if avail else "later_vs_anchored_slope_ratio"
    if avail:
        raise NotImplementedError("replicate route not implemented: sample-level data are not in the repository")
    P = P0[["station", "oil_class", "fold", "obs", "ln_pah0", "elapsed", "C0", "C3", REF]].copy()
    pred = {n: np.full(len(df), np.nan) for n, _, _ in SPECS}
    li_direct = np.full(len(df), np.nan)                      # LI_EIV later-interval change predicted directly
    notes_folds, intervals = [], later_intervals(df)
    li_pred_pair = {n: np.full(len(intervals), np.nan) for n in ("LI_EIV", "LI_raw")}
    for f in sorted(df.fold.unique()):
        te = (df.fold == f).to_numpy()
        tr, d = df[~te], df[te]
        assert not set(tr.station) & set(d.station)
        lam_info = {m: estimate_lambda(tr, m) for m in ("ratio", "lamdiff")}
        fold_note = {"fold": int(f), "n_train_stations": int(tr.station.nunique()), "n_test_stations": int(d.station.nunique()),
                     "lambda_ratio": lam_info["ratio"], "lambda_lamdiff": lam_info["lamdiff"], "fits": {}}
        for name, fit, meth in SPECS:
            lam = 1.0 if meth is None else lam_info[meth]["lambda"]
            g, info = fit(tr, lam)
            pred[name][te] = g(d)
            rate = info.pop("_rate", None)
            fold_note["fits"][name] = info
            if name in li_pred_pair and rate is not None:     # direct later-interval prediction: -rate * dt
                s = intervals.station.isin(d.station).to_numpy()
                li_pred_pair[name][s] = -rate(df.loc[intervals.i[s]]) * intervals.dt[s].to_numpy()
        # the C3 refit here must reproduce the stored X-C0 predictions (identity check, lambda = 1)
        g3, _ = X0.c3_fit(tr)
        assert np.allclose(g3(d), P0.C3.to_numpy()[te], atol=1e-4)
        notes_folds.append(fold_note)
    for n, _, _ in SPECS:
        P[n] = pred[n]
    models = ["C0", "C3", "C3_EIV", "C1_EIV", "LI_EIV", "LI_raw", "C3_EIV_lamdiff", "C1_EIV_lamdiff", "LI_EIV_lamdiff", REF]

    # direct vs difference-of-anchored later-interval predictions for the later-interval fitted models
    Q = P.assign(t=df.t.to_numpy())
    diff_check = {}
    for n in ("LI_EIV", "LI_raw"):
        dd = (Q.loc[intervals.j, n].to_numpy() - Q.loc[intervals.i, n].to_numpy())
        diff_check[n] = float(np.max(np.abs(dd - li_pred_pair[n])))
        assert diff_check[n] < 1e-8, (n, diff_check[n])

    # ---- change-scale scores
    rows = []
    for m in models:
        r = M.regression_metrics(P.obs, P[m])
        lo, hi, _ = M.bootstrap_ci(P, "obs", m, "r2", group="station", n_boot=n_boot, seed=0)
        rlo, rhi, _ = M.bootstrap_ci(P, "obs", m, "rmse", group="station", n_boot=n_boot, seed=0)
        row = {"model": m, "post_hoc_sensitivity": m.endswith("lamdiff"), "is_reference": m == REF,
               "n_cells": len(P), "n_stations": int(P.station.nunique()), "r2_change": r["r2"], "r2_change_lo90": lo,
               "r2_change_hi90": hi, "rmse_change": r["rmse"], "rmse_change_lo90": rlo, "rmse_change_hi90": rhi,
               "bias_change": r["bias"]}
        if m != REF:
            dl, dh, dp = M.paired_diff_ci(P, "obs", m, REF, "r2", "station", n_boot=n_boot, seed=0)
            row.update({"r2_change_minus_ref": dp, "r2_change_diff_lo90": dl, "r2_change_diff_hi90": dh})
        rows.append(row)
    tab = pd.DataFrame(rows)

    # ---- later-interval scores (PRIMARY)
    lis = X0.later_interval_scores(P, df.t.to_numpy(), models, n_boot=n_boot).rename(columns={
        c: f"li_{c}" for c in ("r2", "r2_lo90", "r2_hi90", "rmse", "mae", "bias", "n_intervals", "n_stations")})
    # paired differences on the same later-interval frame (own frame; R2 reproduced from later_interval_scores below)
    L = pd.DataFrame({"station": intervals.station, "obs": Q.loc[intervals.j, "obs"].to_numpy() - Q.loc[intervals.i, "obs"].to_numpy(),
                      **{m: Q.loc[intervals.j, m].to_numpy() - Q.loc[intervals.i, m].to_numpy() for m in models}})
    for m in models:
        assert abs(M.regression_metrics(L.obs, L[m])["r2"] - float(lis.set_index("model").loc[m, "li_r2"])) < 1e-9
    prow = []
    for m in models:
        if m == REF:
            prow.append({"model": m})
            continue
        dl, dh, dp = M.paired_diff_ci(L, "obs", m, REF, "r2", "station", n_boot=n_boot, seed=0)
        rl, rh, rp = M.paired_diff_ci(L, "obs", m, REF, "rmse", "station", n_boot=n_boot, seed=0)
        rlo, rhi, _ = M.bootstrap_ci(L, "obs", m, "rmse", group="station", n_boot=n_boot, seed=0)
        prow.append({"model": m, "li_r2_minus_ref": dp, "li_r2_diff_lo90": dl, "li_r2_diff_hi90": dh,
                     "li_rmse_minus_ref": rp, "li_rmse_diff_lo90": rl, "li_rmse_diff_hi90": rh})
    pl = pd.DataFrame(prow)
    rm = pd.DataFrame([{"model": m, **dict(zip(("li_rmse_lo90", "li_rmse_hi90"),
                       M.bootstrap_ci(L, "obs", m, "rmse", group="station", n_boot=n_boot, seed=0)[:2]))} for m in models])
    tab = tab.merge(lis, on="model").merge(pl, on="model").merge(rm, on="model")
    ref_r2 = float(tab.set_index("model").loc[REF, "li_r2"])
    tab["xc1_later_r2_beats_ref_ci_excludes_0"] = tab.li_r2_diff_lo90 > 0
    out.mkdir(parents=True, exist_ok=True)
    tab.to_csv(out / "leaderboard.csv", index=False, lineterminator="\n", float_format="%.6g")
    P.to_csv(out / "heldout_predictions_core.csv", index=False, lineterminator="\n", float_format="%.6g")
    notes = {"experiment": "X-C1", "registered": "2026-12-10T20:00Z", "lambda_route": route, "route_reason": why,
             "route_decided_from": "data availability (before any model was scored)",
             "lambda_per_fold_ratio_registered": [{"fold": f["fold"], **f["lambda_ratio"]} for f in notes_folds],
             "lambda_per_fold_lamdiff_post_hoc": [{"fold": f["fold"], **f["lambda_lamdiff"]} for f in notes_folds],
             "folds": notes_folds, "later_interval_direct_vs_difference_max_abs_diff": diff_check,
             "reference_later_interval_r2": ref_r2, "n_boot": n_boot,
             "synthetic_data_used": False}
    (out / "notes.json").write_text(json.dumps(notes, indent=1, default=float) + "\n", encoding="utf-8")
    return tab, notes


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    t, n = run()
    cols = ["model", "r2_change", "r2_change_lo90", "r2_change_hi90", "rmse_change", "li_r2", "li_r2_lo90", "li_r2_hi90",
            "li_rmse", "li_r2_minus_ref", "li_r2_diff_lo90", "li_r2_diff_hi90"]
    print(t[cols].round(3).to_string(index=False))
    for f in n["lambda_per_fold_ratio_registered"]:
        print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in f.items()})
    print(n["lambda_route"], "-", n["route_reason"])
