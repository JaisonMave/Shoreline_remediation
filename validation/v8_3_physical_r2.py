"""V8.3 experiments X-P1, X-S1, X-I1 (pre-registered in docs/autonomous_v8_3/EXPERIMENT_REGISTER.csv, 2026-12-10T20:00Z).

X-P1  multiscale spatial-context predictors (forecast-time) under frozen LOBO (ML-T1) folds: P1 = E2 + context.
X-S1  dependence of held-out R2 on spatial support (block-scale target; never gated against cell-scale gates).
X-I1  QUARANTINED within-basin interpolation (grouped 5-fold by 2 km block). NOT transfer; never compared to gates.

Deviations from the registration are listed in DEVIATIONS (written to summary.json) and were decided BEFORE any
model was scored. Outputs: results/v8_3_experiments/physical_r2/.

Usage: python validation/v8_3_physical_r2.py [xp1|xs1|xi1|all] [n_jobs]
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src", ROOT / "validation"):
    sys.path.insert(0, str(p))
from shoreline_remediation import ml_benchmark as mb  # noqa: E402
from shoreline_remediation import v8_3_metrics as M  # noqa: E402
import v8_3_physical_experiments as X  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "physical_r2"
SEED, N_BOOT = mb.DEFAULT_SEED, 2000
BASINS = X.BASINS
CELL_M = 100.0
RADII_M = (300.0, 1000.0, 2000.0)
CTX_VARS = ("pre_rate", "land_fraction_2010", "water_250m_2010", "log_wave_power_onshore")
OPEN_WATER_LF = 0.1          # registration: land_fraction_2010 < 0.1 (see DEVIATIONS[0])
OPEN_WATER_TOL = 1e-6
ET_PARAMS = dict(n_estimators=300, max_depth=6, min_samples_leaf=50, n_jobs=1, max_features=1.0)

DEVIATIONS = [
    "D1 (decided before running, after inspecting the predictor grid only): the P-BENCH panel contains no cell with "
    "land_fraction_2010 < 0.1 (panel minimum is exactly 0.1, the panel is a marsh-edge sample), so the registered "
    "'distance to nearest cell with land_fraction_2010 < 0.1' is undefined. Implemented closest version: distance to "
    "the nearest panel cell with land_fraction_2010 <= 0.1 (+1e-6), i.e. the lowest-land-fraction plateau (own distance 0 "
    "for such cells). Distances use only panel cells, not the full raster, so they are upper bounds on true "
    "open-water distance.",
    "D2: context neighbourhoods are computed from the panel cells only (the 12,696 sampled cells of the basin), not "
    "from the complete NAIP raster, because the raster is not in the repository; disc means therefore average over "
    "sampled edge cells within the radius (self included).",
    "D3: P1-BC is implemented uniformly for all four learners as target-centering: the basin effect is the training-basin "
    "mean of the target, the learner is fitted on the basin-centred target with unchanged features, and the prediction "
    "adds the UNWEIGHTED mean of the training-basin effects. It is not a dummy-variable regression.",
    "D4: ExtraTrees uses mb.ForestModel('et') with n_estimators=300, max_depth=6, min_samples_leaf=50, "
    "max_features=1.0 (framework regularised defaults; no inner tuning), n_jobs=1 inside the 4-way outer joblib pool.",
    "D5: X-S1 refits use the best X-P1 FEATURE SET block-averaged (OLS and HGBR_L1_Mono, LOBO); inner CV groups are the "
    "enclosing 2 km blocks. Block means are unweighted means of the land cells present in the panel.",
    "D6: X-I1 reports BOTH OLS and HGBR_L1_Mono bases on the best P1 feature set (registration says 'OLS or HGBR'); "
    "spatial residual model = Nystroem(RBF, 300 landmarks)+ridge on standardised (x_km, y_km), length scale and ridge "
    "tuned by inner grouped-2km-block CV on out-of-fold base residuals inside the training rows.",
]


# ------------------------------------------------------------------------------------------------------ features
def context_features(df: pd.DataFrame, radii=RADII_M, variables=CTX_VARS, open_water_lf: float = OPEN_WATER_LF,
                     tol: float = OPEN_WATER_TOL) -> pd.DataFrame:
    """Within-basin context from the PREDICTOR grid only (ix, iy x 100 m). Never reads the target (`rate`).

    Disc means (self included) at each radius of `variables`, SD of pre_rate within 1 km, and distance (m) to the
    nearest panel cell with land_fraction_2010 <= open_water_lf + tol. Neighbours are never taken across basins."""
    from scipy.spatial import cKDTree
    need = {"ix", "iy", "basin", *variables, "land_fraction_2010"}
    miss = need - set(df.columns)
    if miss:
        raise KeyError(f"context_features missing columns {sorted(miss)}")
    out = pd.DataFrame(index=df.index)
    cols = {}
    for b, g in df.groupby("basin", sort=False):
        xy = np.column_stack([g.ix.to_numpy(float), g.iy.to_numpy(float)]) * CELL_M
        tree = cKDTree(xy)
        vals = {v: g[v].to_numpy(float) for v in variables}
        for r in radii:
            nb = tree.query_ball_point(xy, r + 1e-6)
            for v in variables:
                cols.setdefault(f"ctx_{v}_{int(r)}m", pd.Series(index=df.index, dtype=float))
                cols[f"ctx_{v}_{int(r)}m"].loc[g.index] = [vals[v][i].mean() for i in nb]
            if r == 1000.0:
                cols.setdefault("ctx_pre_rate_sd_1000m", pd.Series(index=df.index, dtype=float))
                cols["ctx_pre_rate_sd_1000m"].loc[g.index] = [vals["pre_rate"][i].std() for i in nb]
        ow = g.land_fraction_2010.to_numpy(float) <= open_water_lf + tol
        cols.setdefault("ctx_dist_open_water_m", pd.Series(index=df.index, dtype=float))
        if ow.sum() == 0:
            cols["ctx_dist_open_water_m"].loc[g.index] = np.nan
        else:
            cols["ctx_dist_open_water_m"].loc[g.index] = cKDTree(xy[ow]).query(xy)[0]
    for k, s in cols.items():
        out[k] = s
    return out[ctx_names(radii, variables)]


def ctx_names(radii=RADII_M, variables=CTX_VARS) -> list[str]:
    return [f"ctx_{v}_{int(r)}m" for r in radii for v in variables] + ["ctx_pre_rate_sd_1000m", "ctx_dist_open_water_m"]


def aggregate_blocks(df: pd.DataFrame, cell_per_block: int, value_cols) -> pd.DataFrame:
    """Unweighted land-cell means over square blocks of `cell_per_block` 100 m cells, within each basin."""
    g = df.assign(bx=(df.ix // cell_per_block).astype(int), by=(df.iy // cell_per_block).astype(int))
    agg = g.groupby(["basin", "bx", "by"], sort=True)[list(value_cols)].mean()
    agg["n_cells"] = g.groupby(["basin", "bx", "by"], sort=True).size()
    out = agg.reset_index()
    out["block2km"] = out.basin + "|" + ((out.bx * cell_per_block) // 20).astype(int).astype(str) + "_" + \
        ((out.by * cell_per_block) // 20).astype(int).astype(str)
    return out


def gamma_over_variance(blk: pd.DataFrame, col: str) -> dict:
    """gamma(smallest lag)/variance over 4-neighbour block pairs inside a basin (lag = one block width)."""
    num, n = 0.0, 0
    for _, g in blk.groupby("basin"):
        key = {(a, b): v for a, b, v in zip(g.bx, g.by, g[col])}
        for (a, b), v in key.items():
            for nb in ((a + 1, b), (a, b + 1)):
                if nb in key:
                    num += 0.5 * (v - key[nb]) ** 2
                    n += 1
    var = float(np.var(blk[col].to_numpy(float)))
    gm = num / n if n else float("nan")
    return {"gamma_lag1": gm, "variance": var, "gamma_over_variance": gm / var if var > 0 else float("nan"),
            "n_pairs": n}


# ------------------------------------------------------------------------------------------------------ models
class BasinCentered(mb.Model):
    """P1-BC (D3): basin effects fitted on the training basins; prediction adds the unweighted mean of the effects."""

    def __init__(self, factory):
        super().__init__()
        self.factory = factory

    def fit(self, train, spec):
        eff = train.groupby("basin")[spec.target].mean()
        if len(eff) < 1:
            raise ValueError("no training basins")
        self.effects_, self.mu_ = eff.to_dict(), float(eff.mean())
        t = train.copy()
        t[spec.target] = t[spec.target] - t["basin"].map(eff)
        self.m_ = self.factory().fit(t, spec)
        return self

    def predict(self, X):
        return np.asarray(self.m_.predict(X), float) + self.mu_

    def describe(self):
        return {"basin_effects": self.effects_, "mean_effect": self.mu_}


def p1_factories():
    base = {"OLS": mb.OLSModel,
            "Spline_GAM_L1": lambda: mb.QuantileLinear(spline=X.SPL, alpha_grid=(1e-4, 1e-3, 1e-2)),
            "HGBR_L1_Mono": mb.HGBRModel,
            "ExtraTrees": lambda: mb.ForestModel("et", **ET_PARAMS)}
    fac = {f"P1:{k}": v for k, v in base.items()}
    fac.update({f"P1BC:{k}": (lambda v=v: BasinCentered(v)) for k, v in base.items()})
    return fac


def make_spec(feats, block_col="block"):
    return mb.TaskSpec(features=tuple(feats), target="rate", block_col=block_col, class_col="max_oiling",
                       monotone={"log_fetch": 1, "pre_rate": 1}, inner_splits=5, seed=SEED)


def load_p1() -> tuple[pd.DataFrame, list[str], dict]:
    d = X.load().copy()
    d = d.reset_index(drop=True)
    ctx = context_features(d)
    d = pd.concat([d, ctx], axis=1)
    feats = X.FAMILIES["E2"] + ctx_names()
    nan = d[feats].isna().sum()
    info = {"n_panel": int(len(d)), "n_complete_P1": int(d[feats].notna().all(axis=1).sum()),
            "nan_by_feature": {k: int(v) for k, v in nan.items() if v},
            "nan_policy": "no NaN handling needed: all E2 and context features are complete for 12,696 cells; any NaN "
                          "would abort the run (assert) rather than be imputed",
            "n_open_water_cells": {b: int((g.land_fraction_2010 <= OPEN_WATER_LF + OPEN_WATER_TOL).sum())
                                   for b, g in d.groupby("basin")}}
    assert d[feats].notna().all().all(), "NaN in P1 features; registration requires explicit policy"
    return d, feats, info


# ------------------------------------------------------------------------------------------------------ gates
def gate_table(d: pd.DataFrame, ref: pd.DataFrame, arms: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """GP1-GP6 versus OLS_M1, identical formulas to validation/v8_3_physical_gate.py (acceptance gates unchanged).
    `ref` and each arm frame are indexed by row and carry pred, cross_lo, cross_hi, rate."""
    y = ref.rate.to_numpy()
    lo_t, hi_t = np.min(y), np.max(y)
    span = hi_t - lo_t
    rows = []
    for arm, p in {"OLS_M1": ref, **arms}.items():
        r = M.regression_metrics(y, p.pred.to_numpy(), lower=p.cross_lo.to_numpy(), upper=p.cross_hi.to_numpy())
        r0 = M.regression_metrics(y, ref.pred.to_numpy())
        j = pd.DataFrame({"y": y, "a": p.pred.to_numpy(), "b": ref.pred.to_numpy(), "block": d.block.to_numpy()})
        dlo, dhi, dpt = M.paired_diff_ci(j, "y", "a", "b", "r2", "block", n_boot=N_BOOT, seed=0)
        basin = {}
        for b in BASINS:
            m = (d.basin == b).to_numpy()
            basin[b] = (M.regression_metrics(y[m], p.pred.to_numpy()[m])["rmse"],
                        M.regression_metrics(y[m], ref.pred.to_numpy()[m])["rmse"],
                        M.regression_metrics(y[m], p.pred.to_numpy()[m], lower=p.cross_lo.to_numpy()[m],
                                             upper=p.cross_hi.to_numpy()[m])["coverage"])
        hv = d.max_oiling.eq("Heavy").to_numpy()
        mae_h = M.regression_metrics(y[hv], p.pred.to_numpy()[hv])["mae"]
        mae_h0 = M.regression_metrics(y[hv], ref.pred.to_numpy()[hv])["mae"]
        g = {"GP1_r2_ci_above_0": bool(dlo > 0) if arm != "OLS_M1" else None,
             "GP2_basin_rmse_within_2pct": all(v[0] <= 1.02 * v[1] for v in basin.values()),
             "GP3_mae_and_bias": bool(r["mae"] <= r0["mae"] and abs(r["bias"]) <= abs(r0["bias"]) + 0.05),
             "GP4_heavy_mae": bool(mae_h <= mae_h0 + 0.05),
             "GP5_intervals": bool(0.85 <= r["coverage"] <= 0.95 and all(0.80 <= v[2] <= 0.97 for v in basin.values())),
             "GP6_plausible": bool(p.pred.min() >= lo_t - 0.5 * span and p.pred.max() <= hi_t + 0.5 * span)}
        pg = [g[k] for k in ("GP1_r2_ci_above_0", "GP2_basin_rmse_within_2pct", "GP3_mae_and_bias", "GP4_heavy_mae",
                             "GP6_plausible")]
        rows.append({"arm": arm, "n": r["n"], "r2": r["r2"], "rmse": r["rmse"], "mae": r["mae"], "bias": r["bias"],
                     "coverage": r["coverage"], "winkler": r["winkler"], "r2_minus_OLS_M1": dpt, "lo90": dlo,
                     "hi90": dhi, "heavy_mae": mae_h, **{f"rmse_{b}": v[0] for b, v in basin.items()},
                     **{f"coverage_{b}": v[2] for b, v in basin.items()}, **g,
                     "point_gates_pass": None if arm == "OLS_M1" else bool(all(pg)),
                     "all_gates_pass": None if arm == "OLS_M1" else bool(all(pg) and g["GP5_intervals"]),
                     "disclosure": "post-selection (best X-P1 arm by pooled R2 chosen on the same cells)"
                     if arm != "OLS_M1" else "comparator"})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------------------ X-P1
def run_xp1(n_jobs: int = 4) -> dict:
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    d, feats, info = load_p1()
    spec = make_spec(feats)
    res = mb.run_outer_cv(d, spec, p1_factories(), "basin", folds=list(BASINS), conformal_schemes=("cross",),
                          calib_col="basin", n_jobs=n_jobs)
    P = mb.collect_predictions(res, d, spec)
    print("P1 arms done", round(time.time() - t0), "s", flush=True)
    spec0 = make_spec(X.E0)
    r0 = mb.run_outer_cv(d, spec0, {"OLS_M1": mb.OLSModel}, "basin", folds=list(BASINS), conformal_schemes=("cross",),
                         calib_col="basin", n_jobs=n_jobs)
    ref = mb.collect_predictions(r0, d, spec0).set_index("row").sort_index()
    meta = d[["cell", "basin", "block", "cell_2km", "ix", "iy", "max_oiling"]].rename(columns={"max_oiling": "oil"})
    A = P.merge(meta, left_on="row", right_index=True)
    ref_p = ref.pred
    rows, arms = [], {}
    for arm, s in A.groupby("model", sort=False):
        s = s.set_index("row").sort_index()
        arms[arm] = s
        r = M.regression_metrics(s.rate.to_numpy(), s.pred.to_numpy(), baseline=ref_p.reindex(s.index).to_numpy(),
                                 lower=s.cross_lo.to_numpy(), upper=s.cross_hi.to_numpy(), units="m/yr",
                                 transform="none", target="edge retreat rate 2010-2015")
        j = pd.DataFrame({"y": ref.rate, "a": s.pred, "b": ref_p, "block": d.block.reindex(ref.index)})
        dlo, dhi, dpt = M.paired_diff_ci(j, "y", "a", "b", "r2", "block", n_boot=N_BOOT, seed=0)
        lo, hi, _ = M.bootstrap_ci(s.reset_index(), "rate", "pred", "r2", group="block", n_boot=N_BOOT, seed=0)
        rows.append({"arm": arm, **r, "r2_lo90": lo, "r2_hi90": hi, "r2_minus_OLS_M1": dpt, "lo90": dlo, "hi90": dhi,
                     **{f"r2_{b}": M.regression_metrics(g.rate, g.pred)["r2"] for b, g in s.groupby("basin")},
                     **{f"rmse_{b}": M.regression_metrics(g.rate, g.pred)["rmse"] for b, g in s.groupby("basin")}})
    m0 = M.regression_metrics(ref.rate.to_numpy(), ref.pred.to_numpy(), lower=ref.cross_lo.to_numpy(),
                              upper=ref.cross_hi.to_numpy())
    rows.insert(0, {"arm": "OLS_M1", **m0, "r2_minus_OLS_M1": 0.0})
    tab = pd.DataFrame(rows)
    tab.to_csv(OUT / "xp1_leaderboard.csv", index=False, lineterminator="\n", float_format="%.6g")
    best = tab[tab.arm != "OLS_M1"].sort_values("r2", ascending=False).iloc[0]["arm"]
    # gate run for the best arm (GP1-GP6 unchanged; post-selection)
    gt = gate_table(d, ref, {best: arms[best]})
    gt.to_csv(OUT / "xp1_gates_best_arm.csv", index=False, lineterminator="\n", float_format="%.6g")
    # save predictions (gz)
    long = A[["cell", "basin", "block", "ix", "iy", "model", "fold", "rate", "pred", "cross_lo", "cross_hi"]]
    long.to_csv(OUT / "xp1_heldout_predictions.csv.gz", index=False, lineterminator="\n", float_format="%.6g")
    refo = ref.reset_index().merge(meta, left_on="row", right_index=True)
    refo[["cell", "basin", "block", "ix", "iy", "rate", "pred", "cross_lo", "cross_hi"]].to_csv(
        OUT / "xp1_olsm1_heldout_predictions.csv.gz", index=False, lineterminator="\n", float_format="%.6g")
    summ = {"experiment": "X-P1", "features": feats, "context_features": ctx_names(), "attrition": info,
            "best_arm": best, "best_arm_r2": float(tab.set_index("arm").loc[best, "r2"]),
            "olsm1_r2": float(m0["r2"]), "runtime_s": round(time.time() - t0), "deviations": DEVIATIONS,
            "model_descriptions": {f"{r.model}|{r.fold}": r.info for r in res if r.info}}
    (OUT / "xp1_summary.json").write_text(json.dumps(summ, indent=1, default=str) + "\n", encoding="utf-8")
    return summ


def write_xp1_summary_from_files(runtime_s=977) -> dict:
    """Rebuild xp1_summary.json from the saved leaderboard (used once: the first full run crashed AFTER writing the
    leaderboard, gates and predictions because of a FoldResult attribute typo in the summary step; no model was re-run)."""
    d, feats, info = load_p1()
    tab = pd.read_csv(OUT / "xp1_leaderboard.csv").set_index("arm")
    best = tab.drop(index="OLS_M1").r2.idxmax()
    summ = {"experiment": "X-P1", "features": feats, "context_features": ctx_names(), "attrition": info,
            "best_arm": best, "best_arm_r2": float(tab.loc[best, "r2"]), "olsm1_r2": float(tab.loc["OLS_M1", "r2"]),
            "runtime_s": runtime_s, "deviations": DEVIATIONS, "note": "summary rebuilt from files (see docstring)"}
    (OUT / "xp1_summary.json").write_text(json.dumps(summ, indent=1, default=str) + "\n", encoding="utf-8")
    return summ


def _load_best() -> tuple[pd.DataFrame, list[str], str, pd.DataFrame, pd.DataFrame]:
    d, feats, _ = load_p1()
    s = json.loads((OUT / "xp1_summary.json").read_text())
    best = s["best_arm"]
    P = pd.read_csv(OUT / "xp1_heldout_predictions.csv.gz")
    R = pd.read_csv(OUT / "xp1_olsm1_heldout_predictions.csv.gz")
    return d, feats, best, P[P.model == best].reset_index(drop=True), R


# ------------------------------------------------------------------------------------------------------ X-S1
def run_xs1(n_jobs: int = 4) -> pd.DataFrame:
    d, feats, best, Pb, R = _load_best()
    cellp = d[["cell", "basin", "ix", "iy"]].merge(R[["cell", "pred"]].rename(columns={"pred": "ols_m1"}), on="cell")
    cellp = cellp.merge(Pb[["cell", "pred"]].rename(columns={"pred": "best_p1"}), on="cell")
    cellp = cellp.merge(d[["cell", "rate"]], on="cell")
    assert len(cellp) == len(d)
    rows = []
    for name, cpb in (("100m (cell, reference)", 1), ("500m", 5), ("1km", 10), ("2km", 20)):
        blk = aggregate_blocks(cellp, cpb, ["rate", "ols_m1", "best_p1"])
        gv = gamma_over_variance(blk, "rate")
        for lab, col in (("OLS_M1 held-out, aggregated", "ols_m1"), (f"{best} held-out, aggregated", "best_p1")):
            m = M.regression_metrics(blk.rate.to_numpy(), blk[col].to_numpy())
            rows.append({"scale": name, "arm": lab, "n_blocks": len(blk), "r2": m["r2"], "rmse": m["rmse"],
                         "mae": m["mae"], "bias": m["bias"], "obs_sd": float(blk.rate.std(ddof=0)),
                         "mean_cells_per_block": float(blk.n_cells.mean()), **gv})
        if cpb == 1:
            continue
        # refit on block means (LOBO), P1 features block-averaged
        bd = aggregate_blocks(d.assign(rate=d.rate), cpb, ["rate"] + feats)
        bd["block"] = bd.block2km
        bd["max_oiling"] = "NA"
        sp = mb.TaskSpec(features=tuple(feats), target="rate", block_col="block", class_col=None,
                         monotone={"log_fetch": 1, "pre_rate": 1}, inner_splits=5, seed=SEED)
        res = mb.run_outer_cv(bd, sp, {"OLS": mb.OLSModel, "HGBR_L1_Mono": mb.HGBRModel}, "basin",
                              folds=list(BASINS), conformal_schemes=(), n_jobs=n_jobs)
        PP = mb.collect_predictions(res, bd, sp)
        for mdl, s in PP.groupby("model"):
            m = M.regression_metrics(s.rate.to_numpy(), s.pred.to_numpy())
            rows.append({"scale": name, "arm": f"{mdl} refit on block means (P1 features, LOBO)",
                         "n_blocks": len(s), "r2": m["r2"], "rmse": m["rmse"], "mae": m["mae"], "bias": m["bias"],
                         "obs_sd": float(s.rate.std(ddof=0)), "mean_cells_per_block": float(bd.n_cells.mean()),
                         **gv})
    t = pd.DataFrame(rows)
    t.to_csv(OUT / "xs1_scale_table.csv", index=False, lineterminator="\n", float_format="%.6g")
    return t


# ------------------------------------------------------------------------------------------------------ X-I1
class SpatialResidual:
    """Nystroem-RBF kernel ridge on standardised (x_km, y_km); hyper-parameters by inner grouped CV (training only)."""

    def __init__(self, length_km=(1.0, 2.0, 4.0, 8.0), alphas=(0.1, 1.0, 10.0), n_components=300, seed=SEED):
        self.length_km, self.alphas, self.nc, self.seed = tuple(length_km), tuple(alphas), n_components, seed

    def _mk(self, ell, a):
        from sklearn.kernel_approximation import Nystroem
        from sklearn.linear_model import Ridge
        from sklearn.pipeline import make_pipeline
        return make_pipeline(Nystroem(kernel="rbf", gamma=1.0 / (2 * ell ** 2), n_components=self.nc,
                                      random_state=self.seed), Ridge(alpha=a))

    def fit(self, xy_km: np.ndarray, resid: np.ndarray, groups: np.ndarray):
        self.mu_ = float(np.mean(resid))
        z = resid - self.mu_
        folds = mb.grouped_folds(groups, 5)
        best, bs = None, np.inf
        for ell in self.length_km:
            for a in self.alphas:
                err = np.empty(len(z))
                for tr, va in folds:
                    err[va] = z[va] - self._mk(ell, a).fit(xy_km[tr], z[tr]).predict(xy_km[va])
                s = float(np.mean(err ** 2))
                if round(s, 12) < round(bs, 12):
                    best, bs = (ell, a), s
        self.best_ = best
        self.m_ = self._mk(*best).fit(xy_km, z)
        return self

    def predict(self, xy_km):
        return self.mu_ + self.m_.predict(xy_km)


def interpolation_fold(train: pd.DataFrame, test: pd.DataFrame, spec: mb.TaskSpec, base_factory, use_spatial=True):
    """Base model + spatial residual fitted on training blocks only; residuals are OUT-OF-FOLD (inner grouped CV)."""
    base = base_factory().fit(train, spec)
    p_base = base.predict(test.drop(columns=[spec.target]))
    if not use_spatial:
        return p_base, None
    oof = mb.oof_predictions(base_factory, train, spec)            # inner grouped-by-block OOF predictions
    resid = train[spec.target].to_numpy(float) - oof
    xy_tr = np.column_stack([train.ix, train.iy]) * CELL_M / 1000.0
    xy_te = np.column_stack([test.ix, test.iy]) * CELL_M / 1000.0
    mu, sd = xy_tr.mean(0), xy_tr.std(0)
    sr = SpatialResidual().fit((xy_tr - mu) / sd * 1.0, resid, train[spec.block_col].to_numpy())
    return p_base + sr.predict((xy_te - mu) / sd), sr.best_


def run_xi1() -> pd.DataFrame:
    d, feats, best, _, _ = _load_best()
    spec = make_spec(feats)
    bases = {"OLS": mb.OLSModel, "HGBR_L1_Mono": mb.HGBRModel}
    parts, hyper = [], []
    for b, g in d.groupby("basin", sort=False):
        g = g.reset_index(drop=True)
        for k, (tr, te) in enumerate(mb.grouped_folds(g.block.to_numpy(), 5)):
            train, test = g.iloc[tr].reset_index(drop=True), g.iloc[te].reset_index(drop=True)
            assert not set(train.block) & set(test.block), "block leakage"
            for bn, fac in bases.items():
                p0, _ = interpolation_fold(train, test, spec, fac, use_spatial=False)
                p1, h = interpolation_fold(train, test, spec, fac, use_spatial=True)
                parts.append(pd.DataFrame({"cell": test.cell, "basin": b, "fold": k, "base": bn, "rate": test.rate,
                                           "pred_no_spatial": p0, "pred_spatial": p1}))
                hyper.append({"basin": b, "fold": k, "base": bn, "length_km_alpha": str(h)})
            print("X-I1", b, k, flush=True)
    P = pd.concat(parts, ignore_index=True)
    P.to_csv(OUT / "xi1_interpolation_predictions.csv.gz", index=False, lineterminator="\n", float_format="%.6g")
    pd.DataFrame(hyper).to_csv(OUT / "xi1_spatial_hyperparameters.csv", index=False, lineterminator="\n")
    rows = []
    for (bn, b), s in list(P.groupby(["base", "basin"])) + [((bn, "POOLED"), s) for bn, s in P.groupby("base")]:
        for lab, col in (("without_spatial_residual", "pred_no_spatial"), ("with_spatial_residual", "pred_spatial")):
            m = M.regression_metrics(s.rate.to_numpy(), s[col].to_numpy())
            rows.append({"label": "within-basin interpolation, NOT transfer", "base": bn, "basin": b, "variant": lab,
                         "n": m["n"], "r2": m["r2"], "rmse": m["rmse"], "mae": m["mae"], "bias": m["bias"]})
    t = pd.DataFrame(rows)
    t.to_csv(OUT / "xi1_interpolation_table.csv", index=False, lineterminator="\n", float_format="%.6g")
    return t


if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "all"
    nj = min(int(sys.argv[2]) if len(sys.argv) > 2 else 4, 4)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 50)
    if stage in ("xp1", "all"):
        s = run_xp1(nj)
        print(json.dumps({k: s[k] for k in ("best_arm", "best_arm_r2", "olsm1_r2", "runtime_s")}, indent=1))
        print(pd.read_csv(OUT / "xp1_leaderboard.csv")[["arm", "n", "r2", "r2_lo90", "r2_hi90", "rmse", "mae", "bias",
                                                         "coverage", "r2_minus_OLS_M1", "lo90", "hi90"]].to_string(index=False))
        print(pd.read_csv(OUT / "xp1_gates_best_arm.csv").T.to_string())
    if stage in ("xs1", "all"):
        print(run_xs1(nj).to_string(index=False))
    if stage in ("xi1", "all"):
        print(run_xi1().to_string(index=False))
