"""V8.3 WP6 experiment X-B0 (pre-registered in docs/autonomous_v8_3/EXPERIMENT_REGISTER.csv before this script ran).

Vegetation recovery on the frozen 37-unit / 9-study panel (results/veg_recovery/units.csv; heavy subset 22 / 4),
leave-one-study-out (LOSO), target lnRR = ln(oiled cover / reference cover):

  B0  M0 baseline (training mean; validation/veg_recovery_curve.py)
  B1  existing empirical M1 and M2 (M2: lnRR = -A exp(-t/tau), complete recovery)
  B2  asymptotic with incomplete recovery: lnRR(t) = Vinf - (Vinf - V0) exp(-k t); for each k on a grid (Vinf, V0) is a
      bounded linear least-squares problem (Vinf in [-3, 0.5], V0 in [-5, 0.5]); fitted on training studies only
  B3  B2 with partial pooling by study: each training study has equal total weight (shrinks large studies)
  B5  penalised spline in log t (natural cubic basis, 3 interior knots, ridge penalty chosen by inner LOSO)
  B6  B2 anchored on the held-out study's own first measured damage (V0 = mean lnRR at its first survey time):
      a forecast issued after the first survey. Scored only on later units, against B0/B2 on the same units (a
      different cohort: never compared with the B-BENCH gate).
  B4 (Bayesian hierarchical) and B7 (process ML): NO-GO for sample size (9 studies, 37 units; ACCEPTANCE_GATES §3).

Outputs results/v8_3_experiments/biological/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import lsq_linear

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "validation"))
import veg_recovery_curve as V  # noqa: E402
from shoreline_remediation import v8_3_metrics as M  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "biological"
K_GRID = np.geomspace(0.05, 5.0, 60)
BOUNDS = ([-3.0, -5.0], [0.5, 0.5])          # (Vinf, V0)


def _b2(t, y, w):
    best = None
    sw = np.sqrt(w)
    for k in K_GRID:
        e = np.exp(-k * t)
        A = np.column_stack([1 - e, e]) * sw[:, None]
        r = lsq_linear(A, y * sw, bounds=BOUNDS)
        sse = float(((A @ r.x - y * sw) ** 2).sum())
        if best is None or sse < best[0]:
            best = (sse, k, r.x)
    return best[1], best[2]


def fit_b2(train, equal_study=False):
    t, y = train.t.to_numpy(float), train.lnRR.to_numpy(float)
    w = (1.0 / train.groupby("study").study.transform("size").to_numpy(float)) if equal_study else np.ones(len(t))
    k, (vinf, v0) = _b2(t, y, w)
    return lambda d: vinf - (vinf - v0) * np.exp(-k * d.t.to_numpy(float))


def fit_b3(train):
    return fit_b2(train, equal_study=True)


def _ns_basis(x, knots, lo, hi):
    """Natural cubic spline basis (truncated power form, linear beyond the boundary knots)."""
    def d(k):
        return (np.clip(x - k, 0, None) ** 3 - np.clip(x - hi, 0, None) ** 3) / (hi - k)
    cols = [np.ones_like(x), x]
    for k in knots:
        cols.append(d(k) - d(knots[-1]) if k != knots[-1] else np.zeros_like(x))
    return np.column_stack(cols[:-1] if len(knots) > 1 else cols)


def _ridge_spline(train, lam):
    x = np.log(train.t.to_numpy(float))
    lo, hi = x.min(), x.max()
    knots = np.quantile(x, [0.25, 0.5, 0.75]) if len(np.unique(x)) > 4 else np.array([np.median(x)])
    B = _ns_basis(x, knots, lo, hi)
    P = np.eye(B.shape[1])
    P[0, 0] = 0.0
    c = np.linalg.solve(B.T @ B + lam * P, B.T @ train.lnRR.to_numpy(float))
    return lambda d: _ns_basis(np.clip(np.log(d.t.to_numpy(float)), lo, hi), knots, lo, hi) @ c


def fit_b5(train):
    lams = (0.01, 0.1, 1.0, 10.0, 100.0)
    studies = train.study.unique()
    if len(studies) < 3:
        return _ridge_spline(train, 1.0)
    score = {}
    for lam in lams:                                       # inner leave-one-training-study-out
        err = []
        for s in studies:
            tr, te = train[train.study != s], train[train.study == s]
            err.append(np.mean((_ridge_spline(tr, lam)(te) - te.lnRR.to_numpy()) ** 2))
        score[lam] = float(np.mean(err))
    return _ridge_spline(train, min(score, key=score.get))


FITTERS = {"M0": V.fit_m0, "M1": V.fit_m1, "M2": V.fit_m2, "B2": fit_b2, "B3": fit_b3, "B5": fit_b5}


def _score(pred, models, subset):
    rows, diffs = [], []
    for m in models:
        r = M.regression_metrics(pred.obs, pred[m], baseline=pred.M0, units="ln ratio", transform="lnRR",
                                 target="vegetation lnRR")
        g = M.group_weighted(pred, "obs", m, "study")
        worse = int((pred.assign(e=(pred[m] - pred.obs).abs(), e0=(pred.M0 - pred.obs).abs())
                     .groupby("study")[["e", "e0"]].mean().pipe(lambda x: (x.e > x.e0).sum())))
        rows.append({"subset": subset, "model": m, "n": r["n"], "n_studies": int(pred.study.nunique()),
                     "r2_obs": r["r2"], "rmse_obs": r["rmse"], "mae_obs": r["mae"], "bias": r["bias"],
                     "r2_study": g["r2"], "rmse_study": g["rmse"], "mae_study": g["mae"],
                     "studies_worse_than_M0": worse,
                     "pred_min": float(pred[m].min()), "pred_max": float(pred[m].max())})
        if m != "M0":
            w = 1.0 / pred.groupby("study").study.transform("size")
            j = pred.assign(w=w)
            lo, hi, pt = M.paired_diff_ci(j, "obs", m, "M0", "rmse", "study", n_boot=2000, seed=0)
            diffs.append({"subset": subset, "model": m, "rmse_obs_minus_M0": pt, "lo90": lo, "hi90": hi})
    return pd.DataFrame(rows), pd.DataFrame(diffs)


def _study_weighted_rmse_diff(pred, m, n_boot=2000, seed=0):
    """Paired study-cluster bootstrap of the study-weighted RMSE difference (model - M0)."""
    rng = np.random.default_rng(seed)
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


def anchored(units):
    """B6 cohort: studies with >= 2 survey times; predict units after the first survey using that survey's mean."""
    rows = []
    for s in sorted(units.study.unique()):
        te = units[units.study == s]
        t0 = te.t.min()
        later = te[te.t > t0]
        if later.empty:
            continue
        train = units[units.study != s]
        v0_obs = float(te[te.t == t0].lnRR.mean())
        # population B2 recovery rate and asymptote from training studies, anchored at the measured first survey
        t, y = train.t.to_numpy(float), train.lnRR.to_numpy(float)
        k, (vinf, _) = _b2(t, y, np.ones(len(t)))
        dt = later.t.to_numpy(float) - t0
        rows.append(pd.DataFrame({"study": s, "obs": later.lnRR.to_numpy(), "t": later.t.to_numpy(),
                                  "M0": V.fit_m0(train)(later), "B2": fit_b2(train)(later),
                                  "B6": vinf - (vinf - v0_obs) * np.exp(-k * dt),
                                  "persist": v0_obs}))                      # persistence of first survey
    return pd.concat(rows, ignore_index=True)


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    allp, tabs, dfs, sw = [], [], [], []
    for subset in ("all", "heavy"):
        u = pd.read_csv(ROOT / "results/veg_recovery/units.csv")
        u = u[u.subset == subset].reset_index(drop=True)
        pred = V.loso(u, FITTERS)
        pred["t"] = u.t.to_numpy()[pred.unit.to_numpy()]
        t, d = _score(pred, list(FITTERS), subset)
        tabs.append(t)
        dfs.append(d)
        for m in FITTERS:
            if m != "M0":
                pt, lo, hi = _study_weighted_rmse_diff(pred, m)
                sw.append({"subset": subset, "model": m, "rmse_study_minus_M0": pt, "lo90": lo, "hi90": hi})
        allp.append(pred.assign(subset=subset))
        a = anchored(u)
        at, _ = _score(a, ["M0", "B2", "B6", "persist"], subset + ":anchored_later_units")
        tabs.append(at)
        allp.append(a.assign(subset=subset + ":anchored"))
    tab = pd.concat(tabs, ignore_index=True)
    tab.to_csv(OUT / "leaderboard.csv", index=False, lineterminator="\n", float_format="%.6g")
    pd.concat(dfs).to_csv(OUT / "rmse_obs_diff_vs_M0.csv", index=False, lineterminator="\n", float_format="%.6g")
    pd.DataFrame(sw).to_csv(OUT / "rmse_study_diff_vs_M0.csv", index=False, lineterminator="\n", float_format="%.6g")
    pd.concat(allp, ignore_index=True).to_csv(OUT / "heldout_predictions_veg.csv", index=False, lineterminator="\n",
                                              float_format="%.6g")
    (OUT / "notes.json").write_text(json.dumps({
        "experiment": "X-B0", "B4": "NO-GO: 9 studies cannot identify study-level variance of three curve parameters",
        "B7": "NO-GO: process ML on 37 units", "K_GRID": [float(K_GRID[0]), float(K_GRID[-1]), len(K_GRID)],
        "bounds_Vinf_V0": BOUNDS}, indent=2) + "\n", encoding="utf-8")
    return tab


if __name__ == "__main__":
    pd.set_option("display.width", 200)
    t = run()
    print(t.round(4).to_string(index=False))
    print(pd.read_csv(OUT / "rmse_study_diff_vs_M0.csv").round(4).to_string(index=False))
