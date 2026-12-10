"""V8.3 experiment X-C2 (pre-registered in docs/autonomous_v8_3/EXPERIMENT_REGISTER.csv, decision D13): do station-level
process predictors explain PAH decline between campaigns?

Cohort C-BENCH (61 stations, 130 post-initial observations, `ml_pah_hybrid_benchmark.build_f5_set("core")`), frozen
whole-station 5 folds (column `fold`). No station is in both the training and the test side of any fold.

TARGETS
  primary    later-interval change: obs(t_j) - obs(t_i) between consecutive post-t0 campaigns of one station (69 intervals,
             excludes the t0 measurement), built exactly as `v8_3_chemical_experiments.later_interval_scores`
             (predicted change = prediction(t_j) - prediction(t_i)).
  secondary  change-scale obs = ln PAH(t) - ln PAH(t0), labelled as contaminated by regression to the mean (D5).

FEATURES (fixed here before any scoring; computed in scripts/v8_3_site_features.py, no outcome used)
  elev_median_m, inundation_depth_m, mn_tidal_range_m, log1p(fetch_mean16_m), log1p(wave_power_mean_w_m),
  log1p(dist_open_water_m), crms_om_pct, crms_bd_gcm3, log1p(dist_mississippi_channel_km).
  The Atchafalaya / Wax Lake distance (33-232 km from every station) is not used as a sediment-supply proxy.

MODELS (all hyperparameters fixed here; nothing is tuned on scores)
  C0       no change.
  K1       obs = -k0 exp(b'z) * elapsed, z = features standardised with scalers fitted on the TRAINING stations of the
           fold only; penalised least squares: sum(resid^2) + alpha ||b||^2, alpha = 1.0, log k0 free in [-6, 3],
           b in [-3, 3] (the bound only guards against overflow).
  K2       K1 with sign constraints fixed a priori, before scoring: wave exposure and lower ground faster decline, i.e.
           b[elev_median_m] <= 0, b[inundation_depth_m] >= 0, b[log1p fetch] >= 0, b[log1p wave power] >= 0. All other
           coefficients are free (no a-priori sign is claimed for tidal range, open-water distance, soil OM, bulk
           density or river distance).
  HGBR_L1  sklearn HistGradientBoostingRegressor(loss='absolute_error', max_depth=2, max_iter=100, learning_rate=0.1,
           min_samples_leaf=10, l2_regularization=1.0, monotonic_cst=-1 on elapsed, early_stopping=False,
           random_state=ml_benchmark.DEFAULT_SEED) on [features, elapsed] -> obs. The registered values are max_depth 2
           and 100 trees; the other settings were fixed here (min_samples_leaf 10 because n is about 100).
  C1       B_emp_fold comparator taken from the V8.3 reconstruction (same join and checks as v8_3_chemical_experiments).

Gates (docs/autonomous_v8_3/ACCEPTANCE_GATES.md section 2) are evaluated on the change scale exactly as in X-C0 and, as
the registered primary target is the later-interval change, the analogous GC1/GC2/GC3 are also evaluated there (GC1_later:
paired R2 difference from C1 with 90% interval above 0; GC2_later: RMSE below C0; GC3_later: no class RMSE more than 10%
worse than C1). GC4 is reported as a fold-wise proxy only (convergence in >= 90% of folds and no coefficient at the bound
in more than 10% of folds); parameter bootstrap intervals were not computed. GC5: no intervals are offered.

Outputs: results/v8_3_experiments/x_c2/.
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
import v8_3_chemical_experiments as CE  # noqa: E402
from shoreline_remediation import ml_benchmark as mb  # noqa: E402
from shoreline_remediation import v8_3_metrics as M  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "x_c2"
FEATS_CSV = ROOT / "data/external/v8_3_site_features/chem_station_features.csv"
N_BOOT = 2000
ALPHA = 1.0
LOGK_BOUNDS = (-6.0, 3.0)
B_BOUND = 3.0

# (column, transform) in the order of the coefficient vector
FEATURES = [("elev_median_m", None), ("inundation_depth_m", None), ("mn_tidal_range_m", None),
            ("fetch_mean16_m", "log1p"), ("wave_power_mean_w_m", "log1p"), ("dist_open_water_m", "log1p"),
            ("crms_om_pct", None), ("crms_bd_gcm3", None), ("dist_mississippi_channel_km", "log1p")]
# K2 a-priori signs (+1: coefficient >= 0, -1: <= 0), fixed before scoring; absent = unconstrained
K2_SIGNS = {"elev_median_m": -1, "inundation_depth_m": +1, "log1p(fetch_mean16_m)": +1,
            "log1p(wave_power_mean_w_m)": +1}      # keys are the transformed feature names (see feature_names)


def feature_names(features=FEATURES):
    return [c if t is None else f"{t}({c})" for c, t in features]


def transform_features(df: pd.DataFrame, features=FEATURES) -> pd.DataFrame:
    out = {}
    for (c, t), name in zip(features, feature_names(features)):
        v = df[c].to_numpy(float)
        out[name] = np.log1p(v) if t == "log1p" else v
    return pd.DataFrame(out, index=df.index)


# ------------------------------------------------------------------ models
class Standardiser:
    """Mean / sd (and median imputation) fitted on the unique TRAINING stations only."""

    def fit(self, X: pd.DataFrame, station: pd.Series):
        U = X.assign(_s=station.to_numpy()).drop_duplicates("_s").drop(columns="_s")
        self.median_ = U.median()
        self.mean_ = U.fillna(self.median_).mean()
        self.sd_ = U.fillna(self.median_).std(ddof=0).replace(0, 1.0).fillna(1.0)
        return self

    def transform(self, X: pd.DataFrame) -> np.ndarray:
        return ((X.fillna(self.median_) - self.mean_) / self.sd_).to_numpy(float)


def sign_bounds(names, signs: dict | None):
    lo, hi = np.full(len(names), -B_BOUND), np.full(len(names), B_BOUND)
    unknown = set(signs or {}) - set(names)
    if unknown:                      # a sign constraint that matches no feature would be silently ignored
        raise ValueError(f"sign constraints for unknown features: {sorted(unknown)}")
    for i, n in enumerate(names):
        s = (signs or {}).get(n)
        if s == 1:
            lo[i] = 0.0
        elif s == -1:
            hi[i] = 0.0
    return lo, hi


def fit_rate_model(Xtr: pd.DataFrame, station_tr, elapsed_tr, obs_tr, signs=None, alpha=ALPHA):
    """obs = -exp(logk0 + z'b) * elapsed, ridge on b, z standardised with training-only scalers."""
    sc = Standardiser().fit(Xtr, pd.Series(np.asarray(station_tr)))
    Z, t, y = sc.transform(Xtr), np.asarray(elapsed_tr, float), np.asarray(obs_tr, float)
    names = list(Xtr.columns)
    lo, hi = sign_bounds(names, signs)
    eps = 1e-6
    x0 = np.r_[np.log(0.4), np.clip(np.zeros(len(names)), lo + eps * (lo == 0), hi - eps * (hi == 0))]

    def resid(p):
        return np.r_[-np.exp(np.clip(p[0] + Z @ p[1:], -30, 30)) * t - y, np.sqrt(alpha) * p[1:]]

    r = least_squares(resid, x0=x0, bounds=(np.r_[LOGK_BOUNDS[0], lo], np.r_[LOGK_BOUNDS[1], hi]))
    p = r.x

    def predict(Xte: pd.DataFrame, elapsed_te):
        return -np.exp(np.clip(p[0] + sc.transform(Xte) @ p[1:], -30, 30)) * np.asarray(elapsed_te, float)

    info = {"logk0": float(p[0]), "b": dict(zip(names, map(float, p[1:]))), "success": bool(r.success),
            "n_at_bound": int(np.sum(((np.abs(p[1:] - lo) < 1e-3) & (lo == -B_BOUND))
                                     | ((np.abs(p[1:] - hi) < 1e-3) & (hi == B_BOUND)))),
            "scaler_stations": int(Xtr.assign(_s=np.asarray(station_tr)).drop_duplicates("_s").shape[0]),
            "scaler_mean": dict(zip(names, map(float, sc.mean_)))}
    return predict, info


def fit_hgbr(Xtr: pd.DataFrame, elapsed_tr, obs_tr):
    from sklearn.ensemble import HistGradientBoostingRegressor
    X = np.c_[Xtr.to_numpy(float), np.asarray(elapsed_tr, float)]
    cst = [0] * Xtr.shape[1] + [-1]
    h = HistGradientBoostingRegressor(loss="absolute_error", max_depth=2, max_iter=100, learning_rate=0.1,
                                      min_samples_leaf=10, l2_regularization=1.0, monotonic_cst=cst,
                                      early_stopping=False, random_state=mb.DEFAULT_SEED).fit(X, np.asarray(obs_tr, float))
    return lambda Xte, elapsed_te: h.predict(np.c_[Xte.to_numpy(float), np.asarray(elapsed_te, float)])


def cross_validate(df: pd.DataFrame, X: pd.DataFrame, k2_signs=K2_SIGNS):
    """df has station, fold, elapsed, obs. X: transformed station features aligned to df. Returns predictions + fit info."""
    pred = {m: np.full(len(df), np.nan) for m in ("K1", "K2", "HGBR_L1")}
    info = {"K1": [], "K2": []}
    for f in sorted(df.fold.unique()):
        te = (df.fold == f).to_numpy()
        tr = ~te
        assert not set(df.station[tr]) & set(df.station[te]), "station overlap between training and test"
        for name, signs in (("K1", None), ("K2", k2_signs)):
            g, i = fit_rate_model(X[tr], df.station[tr], df.elapsed[tr], df.obs[tr], signs)
            pred[name][te] = g(X[te], df.elapsed[te])
            info[name].append({"fold": int(f), **i})
        pred["HGBR_L1"][te] = fit_hgbr(X[tr], df.elapsed[tr], df.obs[tr])(X[te], df.elapsed[te])
    return pred, info


# ------------------------------------------------------------------ scoring
def interval_frame(P: pd.DataFrame, t: np.ndarray, models) -> pd.DataFrame:
    """Same construction as v8_3_chemical_experiments.later_interval_scores (consecutive post-t0 campaigns, one station)."""
    Q = P.assign(t=t).sort_values(["station", "t"])
    rows = []
    for st, g in Q.groupby("station"):
        for i in range(len(g) - 1):
            a, b = g.iloc[i], g.iloc[i + 1]
            rows.append({"station": st, "oil_class": a.oil_class, "t_i": a.t, "t_j": b.t, "obs": b.obs - a.obs,
                         **{m: b[m] - a[m] for m in models}})
    return pd.DataFrame(rows)


def score_table(D: pd.DataFrame, models, ref="B_emp_fold", c0="C0", n_boot=N_BOOT):
    """R2, RMSE, MAE, bias with station cluster-bootstrap 90% intervals; paired R2 difference from the comparator;
    class RMSE; GC1-GC3 against `ref`. D has columns station, oil_class, obs and one column per model."""
    rows = []
    cr = {c: M.regression_metrics(g.obs, g[ref])["rmse"] for c, g in D.groupby("oil_class")}
    rmse0 = M.regression_metrics(D.obs, D[c0])["rmse"]
    for m in models:
        r = M.regression_metrics(D.obs, D[m])
        row = {"model": m, "n": len(D), "n_stations": int(D.station.nunique())}
        for met in ("r2", "rmse", "mae", "bias"):
            lo, hi, pt = M.bootstrap_ci(D, "obs", m, met, group="station", n_boot=n_boot, seed=0)
            row.update({met: r[met], f"{met}_lo90": lo, f"{met}_hi90": hi})
        cls = {f"rmse_{c}": M.regression_metrics(g.obs, g[m])["rmse"] for c, g in D.groupby("oil_class")}
        row.update(cls)
        row["skill_rmse_vs_C0"] = 1 - r["rmse"] / rmse0
        if m != ref:
            dlo, dhi, dpt = M.paired_diff_ci(D, "obs", m, ref, "r2", "station", n_boot=n_boot, seed=0)
            row.update({"r2_minus_C1": dpt, "r2_minus_C1_lo90": dlo, "r2_minus_C1_hi90": dhi,
                        "GC1": bool(dlo is not None and dlo > 0), "GC2": bool(row["skill_rmse_vs_C0"] > 0),
                        "GC3": bool(all(cls[f"rmse_{c}"] <= 1.10 * cr[c] for c in cr))})
            row["gates_pass"] = bool(row["GC1"] and row["GC2"] and row["GC3"])
        rows.append(row)
    return pd.DataFrame(rows)


def gc4_proxy(info):
    out = {}
    for m, folds in info.items():
        conv = np.mean([f["success"] for f in folds])
        atb = np.mean([f["n_at_bound"] > 0 for f in folds])
        out[m] = {"converged_share": float(conv), "share_of_folds_with_coef_at_bound": float(atb),
                  "GC4_proxy_pass": bool(conv >= 0.9 and atb <= 0.1),
                  "note": "fold-wise proxy only; parameter bootstrap intervals not computed"}
    return out


def comparator_c1(df, P):
    """B_emp_fold change-scale predictions from the V8.3 reconstruction (same join and checks as X-C0)."""
    rec = pd.read_csv(CE.RECON)
    rec = rec[rec.protocol.str.endswith("/core")]
    s = rec[rec.model_id == "B_emp_fold"][["station", "time", "observed", "predicted", "baseline"]].copy()
    s["station"] = s.station.astype(str)
    s["_t"] = s.time.round(5)
    key = P.assign(station=P.station.astype(str), _t=df.t.round(5))[["station", "_t"]]
    m_ = key.merge(s, on=["station", "_t"], how="left", validate="one_to_one")
    assert m_.predicted.notna().all() and np.allclose(m_.observed - m_.baseline, P.obs, atol=1e-6) \
        and np.allclose(m_.baseline, P.ln_pah0, atol=1e-6)
    return (m_.predicted - m_.baseline).to_numpy()


# ------------------------------------------------------------------ run
def run(n_boot=N_BOOT):
    OUT.mkdir(parents=True, exist_ok=True)
    df, _ = BM.build_f5_set("core")
    df = df.reset_index(drop=True)
    df["station"] = df.station.astype(str)
    feats = pd.read_csv(FEATS_CSV, dtype={"station": str})
    assert set(df.station) <= set(feats.station) and feats.station.is_unique
    S = feats.set_index("station").loc[df.station].reset_index(drop=True)
    X = transform_features(S)
    assert np.isfinite(X.to_numpy()).all(), "missing site feature"
    pred, info = cross_validate(df, X)
    P = df[["station", "oil_class", "fold", "obs", "ln_pah0", "elapsed"]].copy()
    P["C0"] = 0.0
    for m, v in pred.items():
        P[m] = v
    P["B_emp_fold"] = comparator_c1(df, P)
    models = ["C0", "K1", "K2", "HGBR_L1", "B_emp_fold"]
    # primary: later intervals
    L = interval_frame(P, df.t.to_numpy(), models)
    primary = score_table(L, models, n_boot=n_boot)
    chk = CE.later_interval_scores(P, df.t.to_numpy(), models, n_boot=50).set_index("model")
    assert np.allclose(chk.loc[models, "r2"].to_numpy(float), primary.set_index("model").loc[models, "r2"].to_numpy(float))
    # secondary: change scale (contaminated by regression to the mean)
    secondary = score_table(P.assign(), models, n_boot=n_boot)
    sw = {m: M.group_weighted(P, "obs", m, "station")["r2"] for m in models}
    secondary["r2_station_weighted"] = secondary.model.map(sw)
    abs_r2 = {m: M.log_change_metrics(P.ln_pah0 + P.obs, P.ln_pah0 + P[m], P.ln_pah0)["absolute"]["r2"] for m in models}
    secondary["r2_absolute_scale_inflated"] = secondary.model.map(abs_r2)
    primary.to_csv(OUT / "leaderboard_primary_later_interval.csv", index=False, lineterminator="\n", float_format="%.6g")
    secondary.to_csv(OUT / "leaderboard_secondary_change_scale.csv", index=False, lineterminator="\n", float_format="%.6g")
    P.to_csv(OUT / "heldout_predictions_change.csv", index=False, lineterminator="\n", float_format="%.8g")
    L.to_csv(OUT / "heldout_predictions_later_interval.csv", index=False, lineterminator="\n", float_format="%.8g")
    (OUT / "fit_info.json").write_text(json.dumps(info, indent=1, default=float) + "\n", encoding="utf-8")
    coef = pd.DataFrame([{"model": m, "fold": f["fold"], "logk0": f["logk0"], **f["b"]} for m in info for f in info[m]])
    coef.to_csv(OUT / "coefficients_by_fold.csv", index=False, lineterminator="\n", float_format="%.6g")
    summary = {
        "experiment": "X-C2", "decision": "D13", "cohort": "C-BENCH core", "n_stations": int(P.station.nunique()),
        "n_cells": int(len(P)), "n_later_intervals": int(len(L)), "n_later_stations": int(L.station.nunique()),
        "folds": "frozen whole-station 5 folds (column fold of build_f5_set core)", "features": feature_names(),
        "k2_signs": K2_SIGNS, "ridge_alpha": ALPHA, "n_boot": n_boot,
        "deviations": [
            "Hyperparameters not given in the register (HGBR min_samples_leaf 10, learning_rate 0.1, l2 1.0, monotone -1 on "
            "elapsed; K-model bounds) were fixed in the module docstring before scoring.",
            "GC4 evaluated only as a fold-wise proxy; no parameter bootstrap was run.",
            "Station features are static per station; the Atchafalaya distance is not used.",
            "Implementation bug fixed before the final run: the first execution keyed the K2 sign constraints by raw column "
            "names, so the two log1p features (fetch, wave power) were left unconstrained. The a-priori signs themselves "
            "were not changed; sign_bounds now raises on unknown keys. The first (buggy) K2 numbers are discarded.",
        ],
        "gc4_proxy": gc4_proxy(info),
        "primary_gates_pass": primary.set_index("model").gates_pass.dropna().to_dict(),
        "secondary_gates_pass": secondary.set_index("model").gates_pass.dropna().to_dict(),
        "note": "No model is promoted. Gates were not changed after results. Secondary target is contaminated by regression "
                "to the mean (D5); the primary target excludes the t0 measurement.",
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=lambda o: bool(o) if isinstance(o, np.bool_) else float(o)) + "\n",
                                      encoding="utf-8")
    return primary, secondary, info


def recompute_from_saved():
    """Independent check: sklearn r2_score on the saved prediction files (no module metric code)."""
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
    out = {}
    for name, f in (("primary_later_interval", "heldout_predictions_later_interval.csv"),
                    ("secondary_change_scale", "heldout_predictions_change.csv")):
        d = pd.read_csv(OUT / f)
        out[name] = {m: {"r2": float(r2_score(d.obs, d[m])), "rmse": float(np.sqrt(mean_squared_error(d.obs, d[m]))),
                         "mae": float(mean_absolute_error(d.obs, d[m])), "bias": float((d[m] - d.obs).mean())}
                     for m in ("C0", "K1", "K2", "HGBR_L1", "B_emp_fold")}
    lb = {"primary_later_interval": pd.read_csv(OUT / "leaderboard_primary_later_interval.csv").set_index("model"),
          "secondary_change_scale": pd.read_csv(OUT / "leaderboard_secondary_change_scale.csv").set_index("model")}
    for k in out:
        for m in out[k]:
            out[k][m]["max_abs_diff_vs_leaderboard_r2"] = abs(out[k][m]["r2"] - float(lb[k].loc[m, "r2"]))
    (OUT / "recompute_sklearn.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return out


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    pr, se, info = run()
    cols = ["model", "n", "r2", "r2_lo90", "r2_hi90", "rmse", "rmse_lo90", "rmse_hi90", "mae", "bias", "r2_minus_C1",
            "r2_minus_C1_lo90", "r2_minus_C1_hi90", "GC1", "GC2", "GC3"]
    print("PRIMARY later-interval\n", pr[cols].round(3).to_string(index=False))
    print("SECONDARY change scale\n", se[cols + ["r2_station_weighted", "r2_absolute_scale_inflated"]].round(3).to_string(index=False))
    print(json.dumps(recompute_from_saved(), indent=1)[:3000])
