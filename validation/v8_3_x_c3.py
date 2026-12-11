"""V8.3 experiment X-C3 (pre-registered in docs/autonomous_v8_3/EXPERIMENT_REGISTER.csv, decision D15): does a hierarchical
measurement-error model of PAH decay give held-out skill on later-interval change, and how much of any skill is correction
of baseline measurement noise (regression to the mean, RTM) rather than process?

Labelled: this is a FORECAST THAT USES THE STATION'S OWN PAST OBSERVATIONS (including the t0 measurement). It is not a
site-characteristics-only forecast and is not comparable in kind with X-C2 predictions, which use no outcome of the test
station. Nothing here is validated or promoted.

COHORT / FOLDS / TARGET: exactly X-C2 (`v8_3_chem_process`): C-BENCH core, 61 stations, 130 post-t0 observations, frozen
whole-station 5 folds; primary target = change between consecutive post-t0 campaigns (69 intervals); secondary target =
change from t0 (RTM-contaminated, D5).

MODEL (fixed before scoring; see DEVIATIONS for simplifications)
  y_s(e) = ln PAH of station s at time e = t - t0 (years since the station's own first measurement; e = 0 is the t0 sample)
         = [mu_a + g'z_s] + [-k + beta'z_s] e + a_s + b_s e + eps,   a_s ~ N(0, tau_a2), b_s ~ N(0, tau_b2), eps ~ N(0, sigma2)
  z = X-C2 features, log1p transforms and TRAINING-FOLD standardisation (X-C2 `Standardiser`); no ridge penalty.
  Estimation: REML on the training stations' full histories (all samples incl. t0). a_s and b_s independent (diagonal G).
ARMS
  H0       random intercept + common slope; no features; no random slope (pure shrinkage / RTM correction).
  H0r      (extra arm, added before scoring so that the random-slope effect is separated from the feature effect)
           H0 + random slope.
  H1       H0r + features on the slope mean.
  H2       H1 + features on the intercept mean.
  H1_sign  H1 with the X-C2 K2 sign constraints translated to the linear-slope scale (constrained REML; see DEVIATIONS).
PREDICTION for a held-out station and interval (t_i, t_j): posterior mean of ln PAH(t_j) given ONLY that station's samples at
times <= t_i (including t0), training-fold fixed effects and variance components; predicted change = that mean - observed
ln PAH(t_i). Secondary target: posterior mean at t_k given the t0 sample only, minus the t0 sample.

Outputs: results/v8_3_experiments/x_c3/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import lsq_linear, minimize

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src", ROOT / "validation"):
    sys.path.insert(0, str(p))
import ml_pah_hybrid_benchmark as BM  # noqa: E402
import v8_3_chem_process as X2  # noqa: E402
import v8_3_chemical_experiments as CE  # noqa: E402
from shoreline_remediation import v8_3_metrics as M  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "x_c3"
X2_OUT = ROOT / "results" / "v8_3_experiments" / "x_c2"
N_BOOT = 2000
LOG_LO, LOG_HI = np.log(1e-6), np.log(25.0)
SIGMA_LO = np.log(1e-4)          # measurement sd floor 0.01 ln units
BOUNDARY_TOL = 1e-3              # a log-variance within this of its floor counts as "at boundary"

ARMS = {  # name: (random_slope, slope_features, intercept_features, signs)
    "H0": (False, False, False, None),
    "H0r": (True, False, False, None),
    "H1": (True, True, False, None),
    "H2": (True, True, True, None),
    "H1_sign": (True, True, False, "K2"),
}

DEVIATIONS = [
    "Simplification: the random intercept and random slope are independent (diagonal G); the intercept-slope correlation is "
    "not estimated because most stations have only 1-3 post-t0 samples and the correlation is not identified.",
    "Time origin: e = t - t0 (the station's own first sample), so the random intercept is ln PAH at t0; the register's "
    "'a_s + b_s*t' is therefore reparameterised, not changed in structure.",
    "Estimation is a transparent numpy/scipy REML (log-variance parameters bounded below by 1e-6; measurement variance by "
    "1e-4) rather than statsmodels MixedLM, because MixedLM cannot impose coefficient sign bounds for H1_sign and the "
    "variance components are frequently at the boundary. Convergence and boundary status are recorded per fold and arm.",
    "H0 has no random slope (register: random intercept + common slope). H1/H2/H1_sign have a random slope with free "
    "variance; extra arm H0r (random slope, no features) added before scoring to separate the random-slope contribution "
    "from the feature contribution in the decomposition.",
    "Training uses each training station's full history including its t0 sample. The held-out station contributes only "
    "its own samples at times <= t_i to its prediction; its later samples (and any other held-out station) never enter "
    "a fit.",
    "H1_sign: K2 sign constraints (b[elev] <= 0, b[inundation] >= 0, b[log fetch] >= 0, b[log wave power] >= 0 on the "
    "log-rate scale) translated to the linear slope scale (rate k = -slope): beta[elev] >= 0, beta[inundation] <= 0, "
    "beta[log fetch] <= 0, beta[log wave power] <= 0. Fixed effects are a bounded generalised least squares solution "
    "(scipy lsq_linear) inside the REML criterion; the REML log-determinant term is evaluated at the constrained solution "
    "(an approximation, not exact constrained REML). Same bounded solution is used for the final fit.",
    "No ridge penalty on feature coefficients (X-C2 used alpha = 1 on the log-rate model); registered model has none. "
    "The H1/H2 coefficient counts are large for about 49 training stations; this is part of what is being tested.",
    "GC4 evaluated only as a fold-wise proxy (convergence share; coefficient at sign bound; variance at boundary reported "
    "separately); no parameter bootstrap was run. GC5: no intervals are offered.",
    "Secondary compound-ratio target (alkylated PAH / hopane): not run: no analyte-level data in repository for the "
    "C-BENCH DWH stations (repository PAH tables hold summed PAH only; the only analyte-level PAH file belongs to the "
    "closed EVTHD track and was not opened). Nothing was downloaded.",
]


# ------------------------------------------------------------------ model
def design(e, z, int_feats, slope_feats):
    """Fixed-effect design rows for one station: [1, z (if int), e, e*z (if slope)]."""
    e = np.atleast_1d(np.asarray(e, float))
    cols = [np.ones_like(e)]
    if int_feats:
        cols += [np.full_like(e, v) for v in z]
    cols.append(e)
    if slope_feats:
        cols += [e * v for v in z]
    return np.column_stack(cols)


def ranef_design(e, random_slope):
    e = np.atleast_1d(np.asarray(e, float))
    return np.column_stack([np.ones_like(e), e]) if random_slope else np.ones((len(e), 1))


def coef_names(feat_names, int_feats, slope_feats):
    n = ["intercept"] + ([f"int:{f}" for f in feat_names] if int_feats else []) + ["slope"]
    return n + ([f"slope:{f}" for f in feat_names] if slope_feats else [])


def beta_bounds(feat_names, int_feats, slope_feats, signs):
    names = coef_names(feat_names, int_feats, slope_feats)
    lo, hi = np.full(len(names), -np.inf), np.full(len(names), np.inf)
    if signs == "K2":
        unknown = set(X2.K2_SIGNS) - set(feat_names)
        if unknown:
            raise ValueError(f"sign constraints for unknown features: {sorted(unknown)}")
        for f, s in X2.K2_SIGNS.items():
            i = names.index(f"slope:{f}")
            if s == 1:       # rate coefficient >= 0  -> slope coefficient <= 0
                hi[i] = 0.0
            else:            # rate coefficient <= 0  -> slope coefficient >= 0
                lo[i] = 0.0
    return lo, hi


def _gls(stations, theta, random_slope, lo, hi, constrained):
    ta, tb, sg = np.exp(theta[0]), (np.exp(theta[1]) if random_slope else 0.0), np.exp(theta[2])
    G = np.diag([ta, tb]) if random_slope else np.array([[ta]])
    A = 0.0
    bvec = 0.0
    logdet = 0.0
    cache = []
    for X, Z, y in stations:
        V = Z @ G @ Z.T + sg * np.eye(len(y))
        L = np.linalg.cholesky(V)
        Li = np.linalg.solve(L, np.c_[X, y])
        Xw, yw = Li[:, :-1], Li[:, -1]
        A = A + Xw.T @ Xw
        bvec = bvec + Xw.T @ yw
        logdet += 2 * np.log(np.diag(L)).sum()
        cache.append((Xw, yw))
    if constrained:
        # minimise ||W beta - c||^2 with A = W'W, W'c = bvec  <=> bounded GLS
        Lc = np.linalg.cholesky(A + 1e-10 * np.eye(len(A)))
        c = np.linalg.solve(Lc, bvec)
        beta = lsq_linear(Lc.T, c, bounds=(lo, hi)).x
    else:
        beta = np.linalg.solve(A, bvec)
    quad = sum(float(np.sum((yw - Xw @ beta) ** 2)) for Xw, yw in cache)
    sign, ld_a = np.linalg.slogdet(A)
    return beta, logdet, quad, ld_a


def neg2_reml(theta, stations, random_slope, lo, hi, constrained):
    try:
        beta, logdet, quad, ld_a = _gls(stations, theta, random_slope, lo, hi, constrained)
    except np.linalg.LinAlgError:
        return 1e12
    return logdet + ld_a + quad


class HierFit:
    """Fitted hierarchical model for one arm and one training set."""

    def __init__(self, random_slope, int_feats, slope_feats, beta, ta, tb, sg, info):
        self.random_slope, self.int_feats, self.slope_feats = random_slope, int_feats, slope_feats
        self.beta, self.tau_a2, self.tau_b2, self.sigma2, self.info = beta, ta, tb, sg, info

    def mean(self, e, z):
        return design(e, z, self.int_feats, self.slope_feats) @ self.beta

    def posterior_mean(self, z, e_hist, y_hist, e_target):
        """E[ln PAH(e_target) | y_hist] for a station with standardised features z (no noise term of the target)."""
        e_hist = np.asarray(e_hist, float)
        G = np.diag([self.tau_a2, self.tau_b2]) if self.random_slope else np.array([[self.tau_a2]])
        Zh, Zt = ranef_design(e_hist, self.random_slope), ranef_design([e_target], self.random_slope)
        V = Zh @ G @ Zh.T + self.sigma2 * np.eye(len(e_hist))
        cov = Zt @ G @ Zh.T
        r = np.asarray(y_hist, float) - self.mean(e_hist, z)
        return float(self.mean([e_target], z)[0] + (cov @ np.linalg.solve(V, r))[0])


def fit_hier(train, Z, feat_names, arm):
    """train: list of (station, e array, y array); Z: dict station -> standardised feature vector (training scaler).
    Uses ONLY the supplied stations."""
    random_slope, slope_feats, int_feats, signs = ARMS[arm]
    stations = [(design(e, Z[s], int_feats, slope_feats), ranef_design(e, random_slope), np.asarray(y, float))
                for s, e, y in train]
    lo, hi = beta_bounds(feat_names, int_feats, slope_feats, signs)
    constrained = signs is not None
    best = None
    n_ok = 0
    vals = []
    for ta0 in (0.1, 1.0):
        for tb0 in ((0.01, 0.1) if random_slope else (0.01,)):
            for sg0 in (0.05, 0.3):
                th0 = np.log([ta0, tb0, sg0])
                bounds = [(LOG_LO, LOG_HI), (LOG_LO, LOG_HI) if random_slope else (th0[1], th0[1]), (SIGMA_LO, LOG_HI)]
                r = minimize(neg2_reml, th0, args=(stations, random_slope, lo, hi, constrained), method="L-BFGS-B",
                             bounds=bounds)
                n_ok += int(r.success)
                vals.append(float(r.fun))
                if best is None or r.fun < best.fun:
                    best = r
    th = best.x
    beta, _, _, _ = _gls(stations, th, random_slope, lo, hi, constrained)
    at_sign_bound = int(np.sum(np.isfinite(lo) & (np.abs(beta - lo) < 1e-8)) + np.sum(np.isfinite(hi) & (np.abs(beta - hi) < 1e-8)))
    info = {"arm": arm, "success": bool(best.success), "n_starts": len(vals), "n_starts_converged": n_ok,
            "start_spread_neg2reml": float(max(vals) - min(vals)), "neg2reml": float(best.fun),
            "tau_a2": float(np.exp(th[0])), "tau_b2": float(np.exp(th[1])) if random_slope else None,
            "sigma2": float(np.exp(th[2])),
            "tau_a2_at_floor": bool(th[0] < LOG_LO + BOUNDARY_TOL),
            "tau_b2_at_floor": bool(random_slope and th[1] < LOG_LO + BOUNDARY_TOL),
            "sigma2_at_floor": bool(th[2] < SIGMA_LO + BOUNDARY_TOL),
            "n_coef_at_sign_bound": at_sign_bound, "n_train_stations": len(train),
            "n_train_obs": int(sum(len(y) for _, _, y in train)),
            "coef": dict(zip(coef_names(feat_names, int_feats, slope_feats), map(float, beta)))}
    return HierFit(random_slope, int_feats, slope_feats, beta, float(np.exp(th[0])),
                   float(np.exp(th[1])) if random_slope else 0.0, float(np.exp(th[2])), info)


# ------------------------------------------------------------------ cross-validation
def station_histories(df):
    """Per station: sorted post-t0 times, e (years since t0) incl. e=0 sample, y = ln PAH."""
    out = {}
    for s, g in df.sort_values(["station", "t"]).groupby("station"):
        e = np.r_[0.0, g.elapsed.to_numpy(float)]
        y = np.r_[float(g.ln_pah0.iloc[0]), (g.ln_pah0 + g.obs).to_numpy(float)]
        out[s] = (e, y, g.t.to_numpy(float), g.index.to_numpy())
    return out


def cross_validate_hier(df, X, arms=tuple(ARMS)):
    """df: station, fold, t, elapsed, obs, ln_pah0 (index 0..n-1). X: transformed station features aligned to df.
    Returns (secondary change-scale predictions per df row per arm, interval predictions list of dicts, fit info)."""
    hist = station_histories(df)
    feat_names = list(X.columns)
    sec = {a: np.full(len(df), np.nan) for a in arms}
    ints, info = [], {a: [] for a in arms}
    for f in sorted(df.fold.unique()):
        te_st = sorted(set(df.station[df.fold == f]))
        tr_st = sorted(set(df.station[df.fold != f]))
        assert not set(te_st) & set(tr_st), "station overlap between training and test"
        stfeat = X.assign(station=df.station.to_numpy()).drop_duplicates("station").set_index("station")
        sc = X2.Standardiser().fit(stfeat.loc[tr_st], pd.Series(tr_st))
        Zall = dict(zip(stfeat.index, sc.transform(stfeat)))
        train = [(s, hist[s][0], hist[s][1]) for s in tr_st]
        for a in arms:
            fit = fit_hier(train, {s: Zall[s] for s in tr_st}, feat_names, a)
            info[a].append({"fold": int(f), **fit.info})
            for s in te_st:
                e, y, tt, idx = hist[s]
                z = Zall[s]
                for k in range(1, len(e)):      # secondary: condition on t0 only
                    sec[a][idx[k - 1]] = fit.posterior_mean(z, e[:1], y[:1], e[k]) - y[0]
                for i in range(1, len(e) - 1):  # primary: interval (i, i+1), history = samples 0..i
                    ints.append({"station": s, "arm": a, "t_i": tt[i - 1], "t_j": tt[i],
                                 "pred": fit.posterior_mean(z, e[:i + 1], y[:i + 1], e[i + 1]) - y[i]})
    return sec, pd.DataFrame(ints), info


# ------------------------------------------------------------------ run
def load_cohort():
    df, _ = BM.build_f5_set("core")
    df = df.reset_index(drop=True)
    df["station"] = df.station.astype(str)
    feats = pd.read_csv(X2.FEATS_CSV, dtype={"station": str})
    assert set(df.station) <= set(feats.station) and feats.station.is_unique
    S = feats.set_index("station").loc[df.station].reset_index(drop=True)
    X = X2.transform_features(S)
    assert np.isfinite(X.to_numpy()).all(), "missing site feature"
    return df, X


def run(n_boot=N_BOOT):
    OUT.mkdir(parents=True, exist_ok=True)
    # DEVIATIONS are written to disk before any model is fitted or scored
    (OUT / "deviations_before_scoring.json").write_text(json.dumps({"experiment": "X-C3", "deviations": DEVIATIONS,
                                                                      "arms": {k: list(v) for k, v in ARMS.items()}}, indent=1) + "\n",
                                                          encoding="utf-8")
    df, X = load_cohort()
    assert df.station.nunique() == 61 and len(df) == 130 and df.fold.nunique() == 5
    # comparators via X-C2 code
    pred, cinfo = X2.cross_validate(df, X)
    P = df[["station", "oil_class", "fold", "obs", "ln_pah0", "elapsed"]].copy()
    P["C0"] = 0.0
    for m, v in pred.items():
        P[m] = v
    P["B_emp_fold"] = X2.comparator_c1(df, P)
    comp = ["C0", "K1", "K2", "HGBR_L1", "B_emp_fold"]
    # re-check against saved X-C2 outputs
    saved = pd.read_csv(X2_OUT / "heldout_predictions_change.csv", dtype={"station": str})
    comp_check = {m: float(np.max(np.abs(saved[m].to_numpy() - P[m].to_numpy()))) for m in comp}
    # hierarchical arms
    sec, ints, info = cross_validate_hier(df, X)
    arms = list(ARMS)
    for a in arms:
        P[a] = sec[a]
    L = X2.interval_frame(P, df.t.to_numpy(), comp)
    assert len(L) == 69
    saved_L = pd.read_csv(X2_OUT / "heldout_predictions_later_interval.csv", dtype={"station": str})
    same_set = bool(len(saved_L) == len(L) and (saved_L.station.to_numpy() == L.station.to_numpy()).all()
                    and np.allclose(saved_L.t_i, L.t_i, atol=1e-6) and np.allclose(saved_L.t_j, L.t_j, atol=1e-6)
                    and np.allclose(saved_L.obs, L.obs, atol=1e-6))
    assert same_set, "later-interval set differs from X-C2"
    for a in arms:
        piv = ints[ints.arm == a].copy()
        piv["_ti"], piv["_tj"] = piv.t_i.round(5), piv.t_j.round(5)
        key = L.assign(_ti=L.t_i.round(5), _tj=L.t_j.round(5))[["station", "_ti", "_tj"]]
        mg = key.merge(piv[["station", "_ti", "_tj", "pred"]], on=["station", "_ti", "_tj"], how="left", validate="one_to_one")
        assert mg.pred.notna().all()
        L[a] = mg.pred.to_numpy()
    models = comp + arms
    primary = X2.score_table(L, models, n_boot=n_boot)
    secondary = X2.score_table(P.copy(), models, n_boot=n_boot)
    # decomposition: noise correction (H0) vs process increments
    dec_rows = []
    for name, ma, mb_ in (("H0 vs C0 (noise correction alone)", "H0", "C0"), ("H0r vs H0 (random slope)", "H0r", "H0"),
                          ("H1 vs H0r (features on slope)", "H1", "H0r"), ("H1 vs H0 (total slope-feature increment)", "H1", "H0"),
                          ("H2 vs H1 (features on intercept)", "H2", "H1"), ("H2 vs H0 (all features)", "H2", "H0"),
                          ("H1_sign vs H1 (K2 signs)", "H1_sign", "H1"), ("H0 vs C1", "H0", "B_emp_fold")):
        for metric in ("r2", "rmse"):
            lo, hi, pt = M.paired_diff_ci(L, "obs", ma, mb_, metric, "station", n_boot=n_boot, seed=0)
            dec_rows.append({"comparison": name, "metric": metric, "diff": pt, "lo90": lo, "hi90": hi, "n": len(L)})
    dec = pd.DataFrame(dec_rows)
    dec.to_csv(OUT / "decomposition.csv", index=False, lineterminator="\n", float_format="%.6g")
    primary.to_csv(OUT / "leaderboard_primary_later_interval.csv", index=False, lineterminator="\n", float_format="%.6g")
    secondary.to_csv(OUT / "leaderboard_secondary_change_scale_RTM_contaminated.csv", index=False, lineterminator="\n", float_format="%.6g")
    P.to_csv(OUT / "heldout_predictions_change.csv", index=False, lineterminator="\n", float_format="%.8g")
    L.to_csv(OUT / "heldout_predictions_later_interval.csv", index=False, lineterminator="\n", float_format="%.8g")
    (OUT / "fit_info.json").write_text(json.dumps(info, indent=1, default=float) + "\n", encoding="utf-8")
    gc4 = {}
    for a, fl in info.items():
        gc4[a] = {"converged_share": float(np.mean([f["success"] for f in fl])),
                  "share_folds_with_coef_at_sign_bound": float(np.mean([f["n_coef_at_sign_bound"] > 0 for f in fl])),
                  "share_folds_tau_b2_at_floor": float(np.mean([bool(f["tau_b2_at_floor"]) for f in fl])),
                  "share_folds_tau_a2_at_floor": float(np.mean([bool(f["tau_a2_at_floor"]) for f in fl])),
                  "share_folds_sigma2_at_floor": float(np.mean([bool(f["sigma2_at_floor"]) for f in fl])),
                  "max_start_spread_neg2reml": float(max(f["start_spread_neg2reml"] for f in fl)),
                  "note": "fold-wise proxy only; parameter bootstrap intervals not computed"}
        gc4[a]["GC4_proxy_pass"] = bool(gc4[a]["converged_share"] >= 0.9 and gc4[a]["share_folds_with_coef_at_sign_bound"] <= 0.1)
    summary = {"experiment": "X-C3", "decision": "D15", "cohort": "C-BENCH core", "n_stations": int(P.station.nunique()),
               "n_cells": int(len(P)), "n_later_intervals": int(len(L)), "n_later_stations": int(L.station.nunique()),
               "later_interval_set_identical_to_X_C2": same_set, "folds": "frozen whole-station 5 folds",
               "labelled": "forecast that uses the station's own past observations (not site-characteristics-only)",
               "features": X2.feature_names(), "k2_signs_log_rate_scale": X2.K2_SIGNS, "n_boot": n_boot,
               "deviations": DEVIATIONS, "comparator_recheck_max_abs_diff_vs_X_C2_saved": comp_check,
               "gc4_proxy": gc4,
               "GC5": "no prediction intervals are offered",
               "primary_gates_pass": primary.set_index("model").gates_pass.dropna().to_dict(),
               "secondary_gates_pass": secondary.set_index("model").gates_pass.dropna().to_dict(),
               "compound_ratio_secondary": "not run: no analyte-level data in repository",
               "note": "No model is promoted. Gates unchanged. Secondary target is contaminated by regression to the mean (D5)."}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=lambda o: bool(o) if isinstance(o, np.bool_) else float(o)) + "\n",
                                      encoding="utf-8")
    return primary, secondary, dec, comp_check


def recompute_from_saved():
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
    out = {}
    lbs = {"primary_later_interval": ("heldout_predictions_later_interval.csv", "leaderboard_primary_later_interval.csv"),
           "secondary_change_scale": ("heldout_predictions_change.csv", "leaderboard_secondary_change_scale_RTM_contaminated.csv")}
    for k, (pf, lf) in lbs.items():
        d, lb = pd.read_csv(OUT / pf), pd.read_csv(OUT / lf).set_index("model")
        out[k] = {}
        for m in lb.index:
            r2 = float(r2_score(d.obs, d[m]))
            out[k][m] = {"r2": r2, "rmse": float(np.sqrt(mean_squared_error(d.obs, d[m]))),
                         "mae": float(mean_absolute_error(d.obs, d[m])), "bias": float((d[m] - d.obs).mean()),
                         "max_abs_diff_vs_leaderboard_r2": abs(r2 - float(lb.loc[m, "r2"]))}
    out["max_abs_diff_r2_all"] = max(v["max_abs_diff_vs_leaderboard_r2"] for k in lbs for v in out[k].values())
    (OUT / "recompute_sklearn.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return out


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    pr, se, dec, chk = run()
    cols = ["model", "n", "r2", "r2_lo90", "r2_hi90", "rmse", "mae", "bias", "r2_minus_C1", "r2_minus_C1_lo90",
            "r2_minus_C1_hi90", "GC1", "GC2", "GC3"]
    print("PRIMARY later-interval\n", pr[cols].round(4).to_string(index=False))
    print("SECONDARY change scale (RTM-contaminated)\n", se[cols].round(4).to_string(index=False))
    print(dec.round(4).to_string(index=False))
    print("comparator recheck", chk)
    print("recompute max diff", recompute_from_saved()["max_abs_diff_r2_all"])
