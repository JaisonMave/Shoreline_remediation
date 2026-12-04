"""V6 Session 5: multi-model ML and GP benchmark, part A.

ML-T1, marsh-edge loss (primary)
--------------------------------
Data: the 12,696 NAIP 2010-to-recent cells, built with `validation.p2_basin_holdout.load_basin` (the same panel as
edge_loss_v1 and P2). Target `rate` (m/yr). Features are the four edge_loss_v1 exposure terms. Inner groups are
2 km blocks (`basin|cell_2km`); conformal classes are `max_oiling` classes.

Outer validation:
  * Leave-one-basin-out (LOBO) over Terrebonne, Barataria and Breton. Every model is fitted on two basins and
    predicts the held-out basin with the target removed.
  * The gated subset is the Barataria and Breton folds of the same LOBO run. Their training sets match P2
    (P2 reference: M1 1.3297 pooled, 1.3065 Barataria, 1.3687 Breton).
  * A quarantined within-basin diagnostic uses GroupKFold(5) over 2 km blocks inside each basin. It measures
    spatial interpolation, never cross-basin transfer, and no verdict uses it.

Models (settings ASSUMED, fixed before the run):
  M0 training mean; OLS_M1 (edge_loss_v1); Ridge and Huber (penalty tuned by inner grouped CV); Quantile_L1
  (q=0.5 plus native q=0.05/0.95); Spline_GAM_{L1,Huber,Ridge} (cubic B-splines, 5 quantile knots, penalty tuned
  by inner CV); HGBR_{L1,Quantile}_Mono and XGB_{L1,Quantile}_Mono (depth 3, min leaf / child weight 50, L2 1,
  learning rate 0.05, 300 rounds, monotone + on log_fetch and pre_rate, as in the OLS signs); RandomForest and
  ExtraTrees (depth 6, min leaf 50); GP_Block_Exact (exact Matern-3/2 ARD GP on 2 km block means, with blocks of
  at least 5 training cells, never a cell-level dense kernel); GP_Nystroem (400 RBF landmarks plus ridge, an
  approximate GP mean); Hybrid_OLS_Plus_BlockGP and Hybrid_OLS_Plus_HGBR_Mono (residual learner fitted on inner
  out-of-fold OLS residuals); and Convex_Stack, (1 - w) * OLS_M1 + w * candidate, with w in {0, 0.05, ..., 1} and
  the candidate chosen by inner grouped-CV MAE.

Intervals (90%):
  * Cross-conformal: leave-one-training-basin-out residuals.
  * Split-conformal: 25% of training blocks held out.
  * Both use per-class offsets with the finite-sample rank correction, falling back to all classes when a class
    has fewer than 100 calibration cells. This is the V5 Phase 0.2 rule; OLS_M1 under cross-conformal reproduces
    V5 P0.
  * Native intervals are reported where a model has them: quantile models and the block-GP predictive variance
    plus within-block cell variance.

Verdict, pre-specified. The registry is never changed by this script. A model is
`candidate_for_owner_promotion_review` only if all of these hold:
  (a) point accuracy, either
      - MAE below OLS_M1 in both gated folds, or
      - pooled 3-basin MAE below OLS_M1, at least 2 of 3 basins better, and worst-basin MAE no worse;
      and the 90% paired 2 km-block bootstrap interval of the pooled 3-basin MAE difference against OLS_M1
      lies wholly below 0;
  (b) |heavy-cell bias| <= |OLS_M1 heavy-cell bias| + 0.10 m/yr (ASSUMED tolerance);
  (c) pooled cross-conformal Winkler score <= OLS_M1's;
  (d) every basin-by-class group with n >= 100 has cross-conformal coverage in [0.80, 0.97].
Verdict labels:
  * `point_gain_fails_gates`: (a) holds but another criterion fails;
  * `not_better_than_OLS_M1`: (a) fails;
  * `reference`: OLS_M1 and M0.

ML-T3, sand-beach persistence (secondary diagnostic)
-----------------------------------------------------
Data: the 1,007 V5 SCAT series (`validation.v5_beach_sand.load`). Outer leave-one-state-out; inner GroupKFold(5)
by county inside the training states.

Learners:
  * Baseline_Turnbull_4cat, PE_Survival and XGB_AFT_secondary, reproduced from V5;
  * PE_Ridge_CountyTuned, with the ridge penalty lambda chosen from {0.01, 0.1, 1, 10, 100, 1000};
  * Convex_Baseline_PE, (1 - w) * baseline + w * PE;
  * Logistic_Horizon_CountyTuned, L2 logistic regression per horizon with C chosen from {0.001, 0.01, 0.1, 1, 10}, then a
    cumulative minimum over horizons;
  * HGBC_Mono_Horizon, a per-horizon monotone + classifier on sodistro and log_tb (ASSUMED direction), depth 2,
    min leaf 50, iterations chosen from {50, 150}.
Scores are the Integrated Brier Score (mean over 90/180/365/730 d, known-status rows only) and 365-d calibration
(mean prediction against the Turnbull observation, plus the quintile-bin calibration MAE). ML-T3 is a diagnostic
and promotes nothing.

Outputs go to results/ml_benchmarks/ only. Partial runs (--models) must use another --out.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from shoreline_remediation import beach_model as bm  # noqa: E402
from shoreline_remediation import ml_benchmark as mb  # noqa: E402
from validation import v5_beach_sand as vb  # noqa: E402
from validation.p2_basin_holdout import BASINS, EXPOSURE, load_basin  # noqa: E402

OUT = ROOT / "results" / "ml_benchmarks"
DATA = ROOT / "data" / "external" / "p2"
CARD = ROOT / "models" / "p5_edge_loss_v1.json"
SEED = mb.DEFAULT_SEED
GATED = ("barataria", "breton")
CLASSES = ("NOO", "Very_Light", "Light", "Moderate", "Heavy")
HEAVY_BIAS_TOL = 0.10  # ASSUMED
BAND = (0.80, 0.97)
N_BOOT = 2000
WITHIN_LABEL = "WITHIN-BASIN INTERPOLATION DIAGNOSTIC - NOT CROSS-BASIN TRANSFER"
P2_REF = {"pooled_gated": 1.3297, "barataria": 1.3065, "breton": 1.3687}
V5P0_REF = {"coverage": 0.901, "mean_width": 6.33, "winkler": 11.30}
BEACH_REF = {"Baseline_Turnbull_4cat": 0.2156, "PE_Survival": 0.2837, "XGB_AFT_secondary": 0.3174}

SPEC = mb.TaskSpec(features=tuple(EXPOSURE), target="rate", block_col="block", class_col="max_oiling",
                   monotone={"log_fetch": 1, "pre_rate": 1}, inner_splits=5, seed=SEED)
SPL = {"n_knots": 5, "degree": 3}


# ---------------------------------------------------------------------------------------------------------------
# ML-T1 model zoo

def _ols():
    return mb.OLSModel()


def _hgbr():
    return mb.HGBRModel()


def _block_gp():
    return mb.BlockGP()


def _hyb_gp():
    return mb.ResidualHybrid(_ols, _block_gp)


def _hyb_hgbr():
    return mb.ResidualHybrid(_ols, _hgbr)


def _stack_pool():
    return {"Quantile_L1": lambda: mb.QuantileLinear(),
            "Huber": lambda: mb.LinearModel("huber", grid=(1e-4, 1e-2, 1, 100, 1e4)),
            "Spline_GAM_Huber": lambda: mb.LinearModel("huber", spline=SPL, grid=(1e-2, 1, 100)),
            "HGBR_L1_Mono": _hgbr,
            "XGB_L1_Mono": lambda: mb.XGBModel(),
            "GP_Block_Exact": _block_gp,
            "Hybrid_OLS_Plus_BlockGP": _hyb_gp,
            "Hybrid_OLS_Plus_HGBR_Mono": _hyb_hgbr}


MODELS = {
    "M0": mb.MeanModel,
    "OLS_M1": _ols,
    "Ridge": lambda: mb.LinearModel("ridge", grid=(0.1, 1, 10, 100, 1e3, 1e4, 1e5)),
    "Huber": lambda: mb.LinearModel("huber", grid=(1e-4, 1e-2, 1, 100, 1e4)),
    "Quantile_L1": lambda: mb.QuantileLinear(intervals=True),
    "Spline_GAM_L1": lambda: mb.QuantileLinear(spline=SPL, alpha_grid=(1e-4, 1e-3, 1e-2)),
    "Spline_GAM_Huber": lambda: mb.LinearModel("huber", spline=SPL, grid=(1e-2, 1, 100)),
    "Spline_GAM_Ridge": lambda: mb.LinearModel("ridge", spline=SPL, grid=(0.1, 10, 1e3, 1e5)),
    "HGBR_L1_Mono": _hgbr,
    "HGBR_Quantile_Mono": lambda: mb.HGBRModel(intervals=True),
    "XGB_L1_Mono": lambda: mb.XGBModel(),
    "XGB_Quantile_Mono": lambda: mb.XGBModel(intervals=True),
    "RandomForest": lambda: mb.ForestModel("rf"),
    "ExtraTrees": lambda: mb.ForestModel("et"),
    "GP_Block_Exact": _block_gp,
    "GP_Nystroem": lambda: mb.NystroemGP(alphas=(0.1, 1, 10, 100, 1e3, 1e4)),
    "Hybrid_OLS_Plus_BlockGP": _hyb_gp,
    "Hybrid_OLS_Plus_HGBR_Mono": _hyb_hgbr,
    "Convex_Stack": lambda: mb.ConvexStack(_ols, _stack_pool()),
}
FAMILY = {"M0": "null", "OLS_M1": "linear", "Ridge": "linear", "Huber": "robust_linear", "Quantile_L1": "quantile",
          "Spline_GAM_L1": "spline_gam", "Spline_GAM_Huber": "spline_gam", "Spline_GAM_Ridge": "spline_gam",
          "HGBR_L1_Mono": "boosting", "HGBR_Quantile_Mono": "boosting", "XGB_L1_Mono": "boosting",
          "XGB_Quantile_Mono": "boosting", "RandomForest": "forest", "ExtraTrees": "forest",
          "GP_Block_Exact": "gaussian_process", "GP_Nystroem": "gaussian_process",
          "Hybrid_OLS_Plus_BlockGP": "hybrid", "Hybrid_OLS_Plus_HGBR_Mono": "hybrid", "Convex_Stack": "stack",
          "GP_Block_Spatial": "gaussian_process", "Hybrid_OLS_Plus_SpatialBlockGP": "hybrid"}

WITHIN_MODELS = ("M0", "OLS_M1", "Huber", "Quantile_L1", "Spline_GAM_Huber", "HGBR_L1_Mono", "XGB_L1_Mono",
                 "RandomForest", "GP_Block_Exact", "GP_Nystroem", "Hybrid_OLS_Plus_BlockGP",
                 "Hybrid_OLS_Plus_HGBR_Mono", "GP_Block_Spatial", "Hybrid_OLS_Plus_SpatialBlockGP")
SPATIAL = {"GP_Block_Spatial": lambda: mb.BlockGP(features=("ix", "iy")),
           "Hybrid_OLS_Plus_SpatialBlockGP": lambda: mb.ResidualHybrid(_ols, lambda: mb.BlockGP(features=("ix", "iy")))}


def load_panel() -> pd.DataFrame:
    d = pd.concat([load_basin(DATA / b, b) for b in BASINS], ignore_index=True)
    d["block"] = d["basin"] + "|" + d["cell_2km"].astype(str)
    d["heavy"] = d["max_oiling"].eq("Heavy")
    d["ix"] = d["ix"].astype(float)
    d["iy"] = d["iy"].astype(float)
    return d


def _r(x, nd=6):
    if isinstance(x, (float, np.floating)):
        return float(round(float(x), nd)) if np.isfinite(x) else float(x)
    return x


def _round(df: pd.DataFrame, nd=6) -> pd.DataFrame:
    out = df.copy()
    for c in out.columns:
        if pd.api.types.is_float_dtype(out[c]):
            out[c] = out[c].round(nd)
    return out


def _describe(results, model) -> str:
    parts = []
    for r in results:
        if r.model == model and r.info:
            kv = ",".join(f"{k}={_fmt(v)}" for k, v in r.info.items() if k != "kernel")
            parts.append(f"{r.fold}:{kv}")
    return "; ".join(parts)


def _fmt(v):
    if isinstance(v, (float, np.floating)):
        return f"{float(v):.4g}"
    return str(v)


# ---------------------------------------------------------------------------------------------------------------
# ML-T1 evaluation tables

def _scope_rows(P: pd.DataFrame, d: pd.DataFrame, models):
    """Per model x scope point and interval metrics (P is the long prediction table)."""
    P = P.merge(d[["basin", "block", "heavy"]], left_on="row", right_index=True)
    scopes = [("pooled_3basin", None)] + [("gated_pooled", GATED)] + [(b, (b,)) for b in BASINS]
    rows, irows = [], []
    for m in models:
        g = P[P.model == m]
        for scope, basins in scopes:
            s = g if basins is None else g[g.basin.isin(basins)]
            rec = {"model": m, "scope": scope, **mb.point_metrics(s.rate, s.pred, s.heavy)}
            for it, (lo, hi) in {"cross_conformal": ("cross_lo", "cross_hi"),
                                 "split_conformal": ("split_lo", "split_hi"),
                                 "native": ("native_lo", "native_hi")}.items():
                if lo not in s or s[lo].isna().all():
                    continue
                im = mb.interval_metrics(s.rate, s[lo], s[hi])
                rec.update({f"{it}_coverage": im["coverage"], f"{it}_width": im["mean_width"],
                            f"{it}_winkler": im["winkler"]})
                irows.append({"model": m, "interval_type": it, "scope": scope, "basin": "all", "class": "all",
                              **im, "gated_group": True, "in_band": BAND[0] <= im["coverage"] <= BAND[1]})
            rows.append(rec)
        for it, (lo, hi) in {"cross_conformal": ("cross_lo", "cross_hi"), "split_conformal": ("split_lo", "split_hi"),
                             "native": ("native_lo", "native_hi")}.items():
            if lo not in g or g[lo].isna().all():
                continue
            gc = mb.group_coverage(g, "rate", lo, hi, ["basin", "max_oiling"], min_n=100, band=BAND)
            for _, x in gc.iterrows():
                irows.append({"model": m, "interval_type": it, "scope": "basin_x_class", "basin": x.basin,
                              "class": x.max_oiling, "n": x.n, "coverage": x.coverage, "mean_width": x.mean_width,
                              "winkler": x.winkler, "gated_group": bool(x.gated_group), "in_band": bool(x.in_band)})
    return pd.DataFrame(rows), pd.DataFrame(irows), P


def _bootstrap(P: pd.DataFrame, models, ref="OLS_M1"):
    w = P.assign(ae=(P.pred - P.rate).abs()).pivot_table(index="row", columns="model", values="ae")
    meta = P.drop_duplicates("row").set_index("row").loc[w.index, ["basin", "block"]]
    out = {}
    for m in models:
        rec = {}
        for scope, sel in (("pooled", np.ones(len(w), bool)), ("gated", meta.basin.isin(GATED).to_numpy())):
            pt, lo, hi = mb.block_bootstrap_mae_diff(w[m].to_numpy()[sel], w[ref].to_numpy()[sel],
                                                     meta.basin.to_numpy()[sel], meta.block.to_numpy()[sel],
                                                     N_BOOT, SEED)
            rec.update({f"{scope}_mae_diff_vs_OLS": pt, f"{scope}_diff_lo90": lo, f"{scope}_diff_hi90": hi})
        out[m] = rec
    return out


def leaderboard(per: pd.DataFrame, intervals: pd.DataFrame, boot: dict, results, models) -> pd.DataFrame:
    ref = per[per.model == "OLS_M1"].set_index("scope")
    rows = []
    for m in models:
        s = per[per.model == m].set_index("scope")
        basin_mae = {b: s.loc[b, "MAE"] for b in BASINS}
        ref_basin = {b: ref.loc[b, "MAE"] for b in BASINS}
        grp = intervals[(intervals.model == m) & (intervals.interval_type == "cross_conformal")
                        & (intervals.scope == "basin_x_class") & intervals.gated_group]
        rec = {"model": m, "family": FAMILY[m],
               "mae_pooled_3basin": s.loc["pooled_3basin", "MAE"], "rmse_pooled_3basin": s.loc["pooled_3basin", "RMSE"],
               "median_ae_pooled_3basin": s.loc["pooled_3basin", "median_AE"],
               "bias_pooled_3basin": s.loc["pooled_3basin", "bias"],
               "heavy_mae": s.loc["pooled_3basin", "heavy_MAE"], "heavy_bias": s.loc["pooled_3basin", "heavy_bias"],
               "mae_gated_pooled": s.loc["gated_pooled", "MAE"],
               **{f"mae_{b}": basin_mae[b] for b in BASINS},
               "worst_basin_mae": max(basin_mae.values()),
               "n_basins_better_than_OLS": int(sum(basin_mae[b] < ref_basin[b] for b in BASINS)),
               **boot[m]}
        for it in ("cross_conformal", "split_conformal", "native"):
            for k in ("coverage", "width", "winkler"):
                col = f"{it}_{k}"
                rec[col] = s.loc["pooled_3basin", col] if col in s.columns else np.nan
        rec["cross_conformal_groups_n100"] = int(len(grp))
        rec["cross_conformal_groups_in_band"] = int(grp.in_band.sum())
        rec["tuned"] = _describe(results, m)
        rows.append(rec)
    lb = pd.DataFrame(rows)
    o = lb.set_index("model").loc["OLS_M1"]
    verdicts, reasons = [], []
    for _, r in lb.iterrows():
        if r.model in ("OLS_M1", "M0"):
            verdicts.append("reference"); reasons.append("reference model")
            continue
        gated_win = all(r[f"mae_{b}"] < o[f"mae_{b}"] for b in GATED)
        pooled_win = (r.mae_pooled_3basin < o.mae_pooled_3basin and r.n_basins_better_than_OLS >= 2
                      and r.worst_basin_mae <= o.worst_basin_mae)
        a = (gated_win or pooled_win) and r.pooled_diff_hi90 < 0
        b = abs(r.heavy_bias) <= abs(o.heavy_bias) + HEAVY_BIAS_TOL
        c = r.cross_conformal_winkler <= o.cross_conformal_winkler
        dd = r.cross_conformal_groups_in_band == r.cross_conformal_groups_n100
        fails = [k for k, ok in (("a_point", a), ("b_heavy_bias", b), ("c_winkler", c), ("d_group_coverage", dd))
                 if not ok]
        if a and b and c and dd:
            verdicts.append("candidate_for_owner_promotion_review")
        elif a:
            verdicts.append("point_gain_fails_gates")
        else:
            verdicts.append("not_better_than_OLS_M1")
        reasons.append("all pass" if not fails else "fails " + ",".join(fails))
    lb["verdict"], lb["verdict_reason"] = verdicts, reasons
    lb = lb.sort_values(["mae_pooled_3basin", "model"]).reset_index(drop=True)
    lb.insert(0, "rank_pooled_mae", np.arange(1, len(lb) + 1))
    return lb


def run_edge_loss(d, models, n_jobs):
    factories = {m: MODELS[m] for m in models}
    res = mb.run_outer_cv(d, SPEC, factories, "basin", folds=list(BASINS), conformal_schemes=("cross", "split"),
                          calib_col="basin", class_levels=CLASSES, n_jobs=n_jobs)
    P = mb.collect_predictions(res, d, SPEC)
    per, intervals, P = _scope_rows(P, d, models)
    boot = _bootstrap(P, models) if "OLS_M1" in models else {m: {} for m in models}
    lb = leaderboard(per, intervals, boot, res, models) if "OLS_M1" in models else None
    return lb, per, intervals, P, res


def run_within(d, models, n_jobs):
    rows = []
    allP = []
    for b in BASINS:
        s = d[d.basin == b].copy()
        fold = np.empty(len(s), dtype=int)
        for k, (_, va) in enumerate(mb.grouped_folds(s["block"], 5)):
            fold[va] = k
        s["wfold"] = fold
        fac = {m: (SPATIAL.get(m) or MODELS[m]) for m in models}
        res = mb.run_outer_cv(s, SPEC, fac, "wfold", folds=list(range(5)), conformal_schemes=(), n_jobs=n_jobs)
        P = mb.collect_predictions(res, s, SPEC).merge(s[["basin", "heavy"]], left_on="row", right_index=True)
        allP.append(P)
    P = pd.concat(allP, ignore_index=True)
    for m in models:
        g = P[P.model == m]
        for scope, sel in [("pooled_3basin", g)] + [(b, g[g.basin == b]) for b in BASINS]:
            rows.append({"diagnostic": WITHIN_LABEL, "model": m, "family": FAMILY[m], "scope": scope,
                         **mb.point_metrics(sel.rate, sel.pred, sel.heavy)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------------------------------------------
# ML-T3 sand-beach learners

H = vb.H
COUNTY_SPLITS = 5


def _ibs(pred, y):
    per_h, _ = vb.brier(pred, y)
    return float(np.nanmean(per_h)), per_h


def fit_pe_ridge(train, lam):
    from scipy.optimize import minimize
    X, m, s = vb.design(train)
    L, R = train["L"].to_numpy(), train["R"].to_numpy()
    interval = np.isfinite(R)
    EL, ER = bm.exposure(L), bm.exposure(np.where(interval, R, 0.0))
    p = len(bm.CUTS)
    extra = lam - bm.RIDGE

    def f(theta):
        v, g = bm._nll(theta, X, EL, ER, interval)
        b = theta[p:]
        g = g.copy()
        g[p:] += 2 * extra * b
        return v + extra * (b @ b), g

    th0 = np.concatenate([np.full(p, math.log(1 / 200.0)), np.zeros(X.shape[1])])
    res = minimize(f, th0, jac=True, method="L-BFGS-B", options={"maxiter": 2000, "gtol": 1e-7})
    return {"theta": res.x, "mean": m, "sd": s}


def _county_folds(train):
    return mb.grouped_folds(train["county_key"], COUNTY_SPLITS)


def _inner_ibs(train, fit_predict):
    folds = _county_folds(train)
    pred = np.full((len(train), len(H)), np.nan)
    for tr, va in folds:
        pred[va] = fit_predict(train.iloc[tr], train.iloc[va])
    return _ibs(pred, vb.known_status(train))[0]


def _tune(train, grid, make):
    scores = {g: _inner_ibs(train, make(g)) for g in grid}
    best = min(scores, key=lambda g: (scores[g], list(grid).index(g)))
    return best, scores


def _pe_ridge_fp(lam):
    return lambda tr, te: vb.predict_model(fit_pe_ridge(tr, lam), te)


def _baseline_fp(tr, te):
    return vb.predict_baseline(vb.fit_baseline(tr), te)


def _pe_fp(tr, te):
    return vb.predict_model(vb.fit_model(tr), te)


def _convex_fp(w):
    def fp(tr, te):
        return (1 - w) * _baseline_fp(tr, te) + w * _pe_fp(tr, te)
    return fp


def _horizon_fp(make_clf):
    def fp(tr, te):
        Xtr, m, s = vb.design(tr)
        Xte, _, _ = vb.design(te, m, s)
        y = vb.known_status(tr)
        out = np.empty((len(te), len(H)))
        for j in range(len(H)):
            ok = ~np.isnan(y[:, j])
            yj = y[ok, j]
            if len(np.unique(yj)) < 2:
                out[:, j] = yj.mean() if len(yj) else 0.5
                continue
            out[:, j] = make_clf().fit(Xtr[ok], yj.astype(int)).predict_proba(Xte)[:, 1]
        return np.minimum.accumulate(out, axis=1)
    return fp


def _logit(C):
    from sklearn.linear_model import LogisticRegression
    return _horizon_fp(lambda: LogisticRegression(C=C, max_iter=5000))


def _hgbc(n_iter):
    from sklearn.ensemble import HistGradientBoostingClassifier
    k = len(bm.TERMS)
    cst = [0] * k
    cst[bm.TERMS.index("sodistro")] = 1
    cst[bm.TERMS.index("log_tb")] = 1
    return _horizon_fp(lambda: HistGradientBoostingClassifier(
        max_depth=2, min_samples_leaf=50, l2_regularization=1.0, learning_rate=0.05, max_iter=n_iter,
        monotonic_cst=cst, early_stopping=False, random_state=SEED))


BEACH_GRIDS = {"PE_Ridge_CountyTuned": ((0.01, 0.1, 1.0, 10.0, 100.0, 1000.0), _pe_ridge_fp),
               "Convex_Baseline_PE": (tuple(np.round(np.linspace(0, 1, 11), 2)), _convex_fp),
               "Logistic_Horizon_CountyTuned": ((0.001, 0.01, 0.1, 1.0, 10.0), _logit),
               "HGBC_Mono_Horizon": ((50, 150), _hgbc)}
BEACH_MODELS = ("Baseline_Turnbull_4cat", "PE_Survival", "XGB_AFT_secondary") + tuple(BEACH_GRIDS)


def _beach_state(train, test):
    preds, tuned = {}, {}
    preds["Baseline_Turnbull_4cat"] = _baseline_fp(train, test)
    preds["PE_Survival"] = _pe_fp(train, test)
    preds["XGB_AFT_secondary"] = vb.xgb_predict(train, test)
    for name, (grid, make) in BEACH_GRIDS.items():
        best, _ = _tune(train, grid, make)
        tuned[name] = best
        preds[name] = make(best)(train, test)
    return preds, tuned


def _calib_mae_365(pred365, test):
    q = pd.qcut(pd.Series(pred365).rank(method="first"), 5, labels=False).to_numpy()
    errs = []
    for b in range(5):
        t = test[q == b]
        obs = bm.turnbull_surv(bm.turnbull(t["L"], t["R"]), [365])[0]
        errs.append(abs(pred365[q == b].mean() - obs))
    return float(np.mean(errs))


def run_beach(n_jobs):
    from joblib import Parallel, delayed
    d = vb.load()
    j365 = list(H).index(365.0)
    outs = Parallel(n_jobs=min(n_jobs, 3), backend="loky")(
        delayed(_beach_state)(d[d.state != s], d[d.state == s]) for s in vb.STATES)
    rows, stacked = [], {m: [] for m in BEACH_MODELS}
    ys = []
    for s, (preds, tuned) in zip(vb.STATES, outs):
        test = d[d.state == s]
        y = vb.known_status(test)
        ys.append(y)
        obs365 = bm.turnbull_surv(bm.turnbull(test["L"], test["R"]), [365])[0]
        for m in BEACH_MODELS:
            p = preds[m]
            stacked[m].append(p)
            ibs, per_h = _ibs(p, y)
            rows.append({"model": m, "holdout": s, "n_series": len(test), "ibs": ibs,
                         **{f"brier_{int(h)}": per_h[j] for j, h in enumerate(H)},
                         "pred_365": float(p[:, j365].mean()), "obs_turnbull_365": float(obs365),
                         "abs_diff_365_pp": 100 * abs(float(p[:, j365].mean()) - obs365),
                         "calib_mae_365_pp": 100 * _calib_mae_365(p[:, j365], test),
                         "tuned": _fmt(tuned[m]) if m in tuned else ""})
    Y = np.vstack(ys)
    per = pd.DataFrame(rows)
    for m in BEACH_MODELS:
        ibs, per_h = _ibs(np.vstack(stacked[m]), Y)
        st = per[per.model == m]
        rows.append({"model": m, "holdout": "pooled", "n_series": len(Y), "ibs": ibs,
                     **{f"brier_{int(h)}": per_h[j] for j, h in enumerate(H)},
                     "pred_365": np.nan, "obs_turnbull_365": np.nan,
                     "abs_diff_365_pp": float(st.abs_diff_365_pp.mean()),
                     "calib_mae_365_pp": float(st.calib_mae_365_pp.mean()),
                     "tuned": "; ".join(f"{a}:{b}" for a, b in zip(st.holdout, st.tuned) if b)})
    out = pd.DataFrame(rows)
    base = out[out.model == "Baseline_Turnbull_4cat"].set_index("holdout").ibs
    out["ibs_minus_baseline"] = out.ibs - out.holdout.map(base)
    verdict = {}
    for m in BEACH_MODELS:
        if m == "Baseline_Turnbull_4cat":
            verdict[m] = "reference"
            continue
        s = out[out.model == m].set_index("holdout")
        wins = int(sum(s.loc[st, "ibs"] < base[st] for st in vb.STATES))
        pooled = s.loc["pooled", "ibs"] < base["pooled"]
        verdict[m] = ("diagnostic_beats_baseline_pooled_and_all_states" if pooled and wins == 3 else
                      "diagnostic_beats_baseline_pooled_only" if pooled else
                      f"diagnostic_not_better_than_baseline ({wins}/3 states)")
    out["diagnostic_verdict"] = out.model.map(verdict)
    out.insert(0, "task", "ML-T3")
    return out


# ---------------------------------------------------------------------------------------------------------------
# Summary

def _table(df, cols, fmt="{:.4f}"):
    lines = [" | ".join(cols)]
    for _, r in df.iterrows():
        lines.append(" | ".join(fmt.format(r[c]) if isinstance(r[c], (float, np.floating)) else str(r[c])
                                for c in cols))
    return "\n".join("  " + x for x in lines)


def write_summary(path, lb, per, intervals, within, beach, checks):
    L = ["V6 Session 5 - Multi-model ML and GP benchmark, part A (ML-T1 marsh-edge loss, ML-T3 sand beach)",
         "Research artefact only: registry, decision pipeline and all frozen cards untouched. Design and verdict "
         "rules pre-specified in validation/ml_edge_loss_benchmark.py.", "",
         "Reproduction checks:"]
    L += [f"  {k}: {v}" for k, v in checks.items()]
    L += ["", "ML-T1 leaderboard (outer leave-one-basin-out, 12,696 cells; MAE m/yr; cross-conformal 90%):"]
    L.append(_table(lb, ["rank_pooled_mae", "model", "mae_pooled_3basin", "mae_gated_pooled", "mae_barataria",
                         "mae_breton", "mae_terrebonne", "heavy_bias", "pooled_mae_diff_vs_OLS", "pooled_diff_lo90",
                         "pooled_diff_hi90", "cross_conformal_coverage", "cross_conformal_winkler",
                         "cross_conformal_groups_in_band", "cross_conformal_groups_n100", "verdict"]))
    L += ["", "ML-T1 native and split-conformal intervals (pooled 3-basin):"]
    L.append(_table(lb, ["model", "split_conformal_coverage", "split_conformal_width", "split_conformal_winkler",
                         "native_coverage", "native_width", "native_winkler"]))
    bad = intervals[(intervals.scope == "basin_x_class") & intervals.gated_group & ~intervals.in_band
                    & (intervals.interval_type == "cross_conformal")]
    L += ["", "Cross-conformal basin x class groups (n >= 100) outside [0.80, 0.97]:"]
    for m, g in bad.groupby("model", sort=False):
        L.append(f"  {m}: " + "; ".join(f"{r.basin}/{r['class']} {r.coverage:.3f}" for _, r in g.iterrows()))
    cands = lb[lb.verdict == "candidate_for_owner_promotion_review"].model.tolist()
    L += ["", f"Candidates for owner promotion review: {cands if cands else 'none'}", "",
          WITHIN_LABEL + " (GroupKFold(5) by 2 km block inside each basin; never cross-basin evidence):"]
    w = within[within.scope == "pooled_3basin"].sort_values("MAE")
    L.append(_table(w, ["model", "MAE", "RMSE", "bias", "heavy_bias"]))
    L += ["", "ML-T3 sand-beach leave-one-state-out diagnostic (IBS; lower is better):"]
    piv = beach.pivot_table(index="model", columns="holdout", values="ibs").reindex(list(BEACH_MODELS))
    piv = piv[["AL", "MS", "FL", "pooled"]].reset_index()
    L.append(_table(piv, ["model", "AL", "MS", "FL", "pooled"]))
    b2 = beach[beach.holdout == "pooled"][["model", "abs_diff_365_pp", "calib_mae_365_pp", "diagnostic_verdict"]]
    L += ["", "ML-T3 365-day calibration (mean over states, percentage points) and diagnostic verdicts:"]
    L.append(_table(b2, ["model", "abs_diff_365_pp", "calib_mae_365_pp", "diagnostic_verdict"], "{:.2f}"))
    Path(path).write_text("\n".join(L) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--models", default=None, help="comma-separated ML-T1 subset (requires --out)")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--n-jobs", type=int, default=-1)
    ap.add_argument("--skip-within", action="store_true")
    ap.add_argument("--skip-beach", action="store_true")
    a = ap.parse_args(argv)
    out = Path(a.out)
    partial = a.models is not None or a.skip_within or a.skip_beach
    if partial and out.resolve() == OUT.resolve():
        raise SystemExit("partial runs must not write to results/ml_benchmarks; pass --out")
    models = list(MODELS) if a.models is None else [m.strip() for m in a.models.split(",")]
    if "OLS_M1" not in models:
        models = ["OLS_M1"] + models
    out.mkdir(parents=True, exist_ok=True)
    d = load_panel()
    lb, per, intervals, P, _ = run_edge_loss(d, models, a.n_jobs)
    import json
    card = json.loads(CARD.read_text(encoding="utf-8"))
    ols = per[(per.model == "OLS_M1")].set_index("scope")
    checks = {"OLS_M1 LOBO MAE": f"{ols.loc['pooled_3basin', 'MAE']:.13f} vs card {card['lobo_mae']:.13f}",
              "P2 gated M1 pooled/barataria/breton": f"{ols.loc['gated_pooled', 'MAE']:.4f}/"
                                                     f"{ols.loc['barataria', 'MAE']:.4f}/{ols.loc['breton', 'MAE']:.4f}"
                                                     f" vs {P2_REF['pooled_gated']}/{P2_REF['barataria']}/"
                                                     f"{P2_REF['breton']}",
              "OLS_M1 cross-conformal cov/width/Winkler": f"{ols.loc['pooled_3basin', 'cross_conformal_coverage']:.3f}/"
                                                          f"{ols.loc['pooled_3basin', 'cross_conformal_width']:.2f}/"
                                                          f"{ols.loc['pooled_3basin', 'cross_conformal_winkler']:.2f}"
                                                          f" vs V5 P0 {V5P0_REF['coverage']}/"
                                                          f"{V5P0_REF['mean_width']}/{V5P0_REF['winkler']}"}
    if "M0" in models:
        checks["M0 LOBO MAE"] = (f"{per[(per.model == 'M0') & (per.scope == 'pooled_3basin')].MAE.iloc[0]:.13f}"
                                 f" vs card {card['lobo_mae_no_predictor']:.13f}")
    _round(lb).to_csv(out / "edge_loss_leaderboard.csv", index=False, lineterminator="\n")
    _round(per).to_csv(out / "edge_loss_per_basin.csv", index=False, lineterminator="\n")
    _round(intervals).to_csv(out / "edge_loss_intervals.csv", index=False, lineterminator="\n")
    within = pd.DataFrame()
    if not a.skip_within:
        wm = [m for m in WITHIN_MODELS if m in models or m in SPATIAL]
        within = run_within(d, wm, a.n_jobs)
        _round(within).to_csv(out / "edge_loss_within_basin_diagnostic.csv", index=False, lineterminator="\n")
    beach = pd.DataFrame()
    if not a.skip_beach:
        beach = run_beach(a.n_jobs)
        pooled = beach[beach.holdout == "pooled"].set_index("model").ibs
        for m, ref in BEACH_REF.items():
            checks[f"ML-T3 {m} pooled IBS"] = f"{pooled[m]:.4f} vs V5 {ref}"
        _round(beach).to_csv(out / "beach_loso_diagnostic.csv", index=False, lineterminator="\n")
    if not within.empty and not beach.empty:
        write_summary(out / "edge_loss_summary.txt", lb, per, intervals, within, beach, checks)
    for k, v in checks.items():
        print(f"{k}: {v}")
    print(_round(lb)[["rank_pooled_mae", "model", "mae_pooled_3basin", "mae_gated_pooled", "heavy_bias",
                      "cross_conformal_winkler", "verdict"]].to_string(index=False))
    return lb


if __name__ == "__main__":
    main()
