"""V8.3 WP5 experiment X-C0 (pre-registered in docs/autonomous_v8_3/EXPERIMENT_REGISTER.csv before this script ran).

Soil PAH decline, ML-T2 core set (heavy + moderate, 61 stations, 130 cells, 0-2 cm), the frozen precomputed whole-station
5 folds of results/f5_process_v3/station_predictions.csv. Target obs = ln(PAH_sum(t)/PAH_sum(t0)) (change scale);
absolute scale = obs + ln PAH_sum(t0). Models are fitted on training stations only:

  C0  no change (0)
  C1  the existing first-order reference B_emp_fold (pre-registered reference, taken from the V8.3 reconstruction)
  C1r class first-order refit here: obs = -k_class * elapsed (least squares through the origin per oiling class);
      a diagnostic re-implementation, not the gate reference
  C2  two-pool: obs = ln(f exp(-k_fast dt) + (1-f) exp(-k_slow dt)); bounds f in [0,1], k_fast in [0.5, 20]/yr,
      k_slow in [0, 0.5]/yr; identifiability assessed (fold convergence away from bounds; station-bootstrap intervals)
  C3  environment-dependent first-order: obs = -exp(b0 + b1 (ln_pah0 - 7.5) + b2 heavy + b3 est_share0) * elapsed
      (covariates available at the first campaign: initial concentration, oiling class, estimated oil share)
  C5  class first-order with empirical-Bayes shrinkage of class k toward the pooled k. Deviation (D4): the register
      says "hierarchical station shrinkage"; a held-out station has no fitted station effect, so station shrinkage
      reduces to the pooled k at prediction time; the shrinkage is therefore applied at the oiling-class level.
  C6  C3 + HGBR L1 residual learner on out-of-fold (inner station-grouped 4-fold) C3 residuals
  C4  (process-informed fate) = existing P_v3c_burial_calibrated, and the existing ML-T2 HGBR_L1_Mono, are taken from the
      V8.3 reconstruction (results/v8_3_validation/pah/) and re-scored on the same cells (post hoc for those two).

Temperature, redox, SOC, microbial and molecular-composition observations are not available per cell in this set, so
mechanisms that need them are not represented. Disappearance is not confirmed biodegradation (hopane-normalised decline is
a separate diagnostic, results/pah_decline). Outputs: results/v8_3_experiments/chemical/.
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
from shoreline_remediation import ml_benchmark as mb  # noqa: E402
from shoreline_remediation import v8_3_metrics as M  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "chemical"
RECON = ROOT / "results/v8_3_validation/pah/pah_hybrid_predictions.csv"
N_BOOT = 2000


def c1_fit(tr):
    k = {}
    for c, g in tr.groupby("oil_class"):
        t, y = g.elapsed.to_numpy(), g.obs.to_numpy()
        k[c] = float(-(t @ y) / (t @ t))
    return lambda d: -d.oil_class.map(k).to_numpy(float) * d.elapsed.to_numpy(), k


def c5_fit(tr):
    t, y = tr.elapsed.to_numpy(), tr.obs.to_numpy()
    kp = float(-(t @ y) / (t @ t))
    res = y + kp * t
    s2 = float(np.var(res, ddof=1))
    k = {}
    for c, g in tr.groupby("oil_class"):
        tc, yc = g.elapsed.to_numpy(), g.obs.to_numpy()
        kc = float(-(tc @ yc) / (tc @ tc))
        var_k = s2 / float(tc @ tc)                        # sampling variance of the class slope
        between = max(0.0, (kc - kp) ** 2 - var_k)        # moment estimate of between-class variance (one class)
        w = between / (between + var_k) if between + var_k > 0 else 0.0
        k[c] = w * kc + (1 - w) * kp
    return lambda d: -d.oil_class.map(k).to_numpy(float) * d.elapsed.to_numpy(), k


def _two_pool(p, t):
    f, kf, ks = p
    return np.log(np.clip(f * np.exp(-kf * t) + (1 - f) * np.exp(-ks * t), 1e-12, None))


LB, UB = np.array([0.0, 0.5, 0.0]), np.array([1.0, 20.0, 0.5])


def c2_fit(tr):
    t, y = tr.elapsed.to_numpy(), tr.obs.to_numpy()
    best = None
    for f0 in (0.2, 0.5, 0.8):
        for kf0 in (1.0, 3.0):
            r = least_squares(lambda p: _two_pool(p, t) - y, x0=[f0, kf0, 0.1], bounds=(LB, UB))
            if best is None or r.cost < best.cost:
                best = r
    p = best.x
    at_bound = bool(np.any(np.isclose(p, LB, atol=1e-3) | np.isclose(p, UB, atol=1e-3)))
    return (lambda d: _two_pool(p, d.elapsed.to_numpy())), {"f": p[0], "k_fast": p[1], "k_slow": p[2],
                                                             "at_bound": at_bound, "success": bool(best.success)}


def _c3_pred(b, d):
    z = b[0] + b[1] * (d.ln_pah0.to_numpy() - 7.5) + b[2] * d.heavy.to_numpy(float) + b[3] * d.est_share0.to_numpy()
    return -np.exp(z) * d.elapsed.to_numpy()


def c3_fit(tr):
    r = least_squares(lambda b: _c3_pred(b, tr) - tr.obs.to_numpy(), x0=[np.log(0.4), 0, 0, 0],
                      bounds=([-6, -2, -3, -50], [3, 2, 3, 50]))
    return (lambda d: _c3_pred(r.x, d)), {"b": r.x.tolist(), "success": bool(r.success)}


def c6_fit(tr):
    f3, info = c3_fit(tr)
    resid = np.empty(len(tr))
    for a, b in mb.grouped_folds(tr.station.to_numpy(), 4):          # out-of-fold C3 residuals
        g, _ = c3_fit(tr.iloc[a])
        resid[b] = tr.obs.to_numpy()[b] - g(tr.iloc[b])
    from sklearn.ensemble import HistGradientBoostingRegressor
    X = tr[list(BM.BASE_FEATS)].to_numpy(float)
    cst = [(-1 if f == "elapsed" else 0) for f in BM.BASE_FEATS]
    h = HistGradientBoostingRegressor(loss="absolute_error", max_depth=2, min_samples_leaf=10, l2_regularization=1.0,
                                      learning_rate=0.05, max_iter=200, monotonic_cst=cst, early_stopping=False,
                                      random_state=mb.DEFAULT_SEED).fit(X, resid)
    return (lambda d: f3(d) + h.predict(d[list(BM.BASE_FEATS)].to_numpy(float))), info


def rtm_diagnostic(df, n_boot=N_BOOT, seed=0):
    """Regression-to-the-mean check for the ln_pah0 effect in C3 (added after the C3 result; disclosed as post hoc).

    obs = ln PAH(t) - ln PAH(t0) shares the t0 measurement error with ln_pah0, so a negative slope of the decline rate
    on ln_pah0 can arise from measurement error alone. Later-interval rates (ln PAH(t_j) - ln PAH(t_i)) / (t_j - t_i)
    between two post-t0 campaigns of the same station do not contain the t0 error; if the ln_pah0 slope persists there,
    it is not only a regression-to-the-mean artefact.
    """
    def slopes(d, ycol):
        X = np.column_stack([np.ones(len(d)), d.ln_pah0 - 7.5, d.heavy.astype(float), d.est_share0])
        return np.linalg.lstsq(X, d[ycol].to_numpy(), rcond=None)[0][1]

    first = df.assign(rate=df.obs / df.elapsed)
    later = []
    for st, g in df.sort_values("t").groupby("station"):
        g = g.reset_index(drop=True)
        for i in range(len(g) - 1):
            later.append({"station": st, "ln_pah0": g.ln_pah0[i], "heavy": g.heavy[i], "est_share0": g.est_share0[i],
                          "rate": (g.obs[i + 1] - g.obs[i]) / (g.t[i + 1] - g.t[i])})
    later = pd.DataFrame(later)
    rng = np.random.default_rng(seed)
    out = {}
    for name, d in (("intervals_from_t0", first), ("later_intervals_without_t0", later)):
        st = d.station.unique()
        idx = {k: np.flatnonzero(d.station.to_numpy() == k) for k in st}
        bs = [slopes(d.iloc[np.concatenate([idx[k] for k in rng.choice(st, len(st))])], "rate") for _ in range(n_boot)]
        out[name] = {"n_intervals": int(len(d)), "n_stations": int(len(st)),
                     "slope_rate_per_ln_pah0": float(slopes(d, "rate")),
                     "slope_lo90": float(np.quantile(bs, 0.05)), "slope_hi90": float(np.quantile(bs, 0.95))}
    return out


def later_interval_scores(P, t, models, n_boot=N_BOOT):
    """Score held-out predictions on changes between two post-t0 campaigns (no t0 measurement error in the target).

    predicted change = prediction(t_j) - prediction(t_i); observed change = obs(t_j) - obs(t_i), same station."""
    Q = P.assign(t=t).sort_values(["station", "t"])
    rows = []
    for st, g in Q.groupby("station"):
        for i in range(len(g) - 1):
            a, b = g.iloc[i], g.iloc[i + 1]
            rows.append({"station": st, "obs": b.obs - a.obs, **{m: b[m] - a[m] for m in models}})
    L = pd.DataFrame(rows)
    out = []
    for m in models:
        r = M.regression_metrics(L.obs, L[m])
        lo, hi, _ = M.bootstrap_ci(L, "obs", m, "r2", group="station", n_boot=n_boot, seed=0)
        out.append({"model": m, "n_intervals": len(L), "n_stations": int(L.station.nunique()), "r2": r["r2"],
                    "r2_lo90": lo, "r2_hi90": hi, "rmse": r["rmse"], "mae": r["mae"], "bias": r["bias"]})
    return pd.DataFrame(out)


FITTERS = {"C0": lambda tr: ((lambda d: np.zeros(len(d))), {}), "C1r": c1_fit, "C2": c2_fit, "C3": c3_fit,
           "C5": c5_fit, "C6": c6_fit}


def run():
    df, _ = BM.build_f5_set("core")
    df = df.reset_index(drop=True)
    pred = {m: np.full(len(df), np.nan) for m in FITTERS}
    info = {m: [] for m in FITTERS}
    for f in sorted(df.fold.unique()):
        te = df.fold == f
        tr = df[~te]
        assert not set(tr.station) & set(df[te].station)
        for m, fit in FITTERS.items():
            g, i = fit(tr)
            pred[m][te.to_numpy()] = g(df[te])
            info[m].append(i if isinstance(i, dict) else {"k": i})
    P = df[["station", "oil_class", "fold", "obs", "ln_pah0", "elapsed"]].copy()
    for m in FITTERS:
        P[m] = pred[m]
    rec = pd.read_csv(RECON)
    rec = rec[rec.protocol.str.endswith("/core")]
    for src, name in (("P_v3c_burial_calibrated", "C4_P_v3c"), ("HGBR_L1_Mono", "ML_HGBR_L1_Mono"),
                      ("B_emp_fold", "B_emp_fold")):
        s = rec[rec.model_id == src][["station", "time", "observed", "predicted", "baseline"]].copy()
        s["station"] = s.station.astype(str)
        s["_t"] = s.time.round(5)
        key = P.assign(station=P.station.astype(str), _t=df.t.round(5))[["station", "_t"]]
        m_ = key.merge(s, on=["station", "_t"], how="left", validate="one_to_one")
        assert m_.predicted.notna().all() and np.allclose(m_.observed - m_.baseline, P.obs, atol=1e-6) \
            and np.allclose(m_.baseline, P.ln_pah0, atol=1e-6)
        P[name] = (m_.predicted - m_.baseline).to_numpy()
    models = list(FITTERS) + ["C4_P_v3c", "ML_HGBR_L1_Mono", "B_emp_fold"]
    REF = "B_emp_fold"
    rows = []
    for m in models:
        lc = M.log_change_metrics(P.ln_pah0 + P.obs, P.ln_pah0 + P[m], P.ln_pah0, baseline=P.ln_pah0 + P[REF])
        sw = M.group_weighted(P, "obs", m, "station")
        lo, hi, _ = M.bootstrap_ci(P, "obs", m, "r2", group="station", n_boot=N_BOOT, seed=0)
        cls = {f"rmse_{c}": M.regression_metrics(g.obs, g[m])["rmse"] for c, g in P.groupby("oil_class")}
        row = {"model": m, "n_cells": len(P), "n_stations": int(P.station.nunique()),
               "r2_change": lc["change"]["r2"], "r2_change_lo90": lo, "r2_change_hi90": hi,
               "r2_absolute": lc["absolute"]["r2"], "rmse": lc["change"]["rmse"], "mae": lc["change"]["mae"],
               "bias": lc["change"]["bias"], "skill_rmse_vs_C1_ref": lc["change"].get("skill_rmse"),
               "skill_rmse_vs_C0": 1 - lc["change"]["rmse"] / M.regression_metrics(P.obs, P.C0)["rmse"],
               "r2_change_station_weighted": sw["r2"], "rmse_station_weighted": sw["rmse"], **cls}
        if m != REF:
            dlo, dhi, dpt = M.paired_diff_ci(P, "obs", m, REF, "r2", "station", n_boot=N_BOOT, seed=0)
            row.update({"r2_change_minus_C1_ref": dpt, "diff_lo90": dlo, "diff_hi90": dhi})
        rows.append(row)
    tab = pd.DataFrame(rows)
    c1 = tab.set_index("model").loc[REF]
    tab["GC1"] = tab.diff_lo90 > 0
    tab["GC2"] = tab.skill_rmse_vs_C0 > 0
    tab["GC3"] = (tab.rmse_heavy <= 1.10 * c1.rmse_heavy) & (tab.rmse_moderate <= 1.10 * c1.rmse_moderate)
    c2 = pd.DataFrame(info["C2"])
    gc4 = bool((~c2.at_bound).mean() >= 0.9)
    tab.loc[tab.model == "C2", "GC4_identifiable"] = gc4
    tab[["GC1", "GC3"]] = tab[["GC1", "GC3"]].astype(object)
    tab.loc[tab.model == REF, ["GC1", "GC3"]] = None                # the reference is not gated against itself
    tab["GC5"] = "n/a (no intervals offered)"
    tab["post_hoc"] = tab.model.isin(["C4_P_v3c", "ML_HGBR_L1_Mono"])
    tab["reference"] = tab.model.eq(REF)
    g = tab.GC1.eq(True) & tab.GC2.eq(True) & tab.GC3.eq(True)
    tab["gates_pass"] = np.where(tab.model.eq("C2"), g & gc4, g)
    tab["gates_pass"] = tab.gates_pass.astype(object)
    tab.loc[tab.model == REF, "gates_pass"] = None
    OUT.mkdir(parents=True, exist_ok=True)
    tab.to_csv(OUT / "leaderboard.csv", index=False, lineterminator="\n", float_format="%.6g")
    P.to_csv(OUT / "heldout_predictions_core.csv", index=False, lineterminator="\n", float_format="%.6g")
    (OUT / "fit_info.json").write_text(json.dumps({m: info[m] for m in ("C1r", "C2", "C3", "C5")}, indent=1,
                                                  default=float) + "\n", encoding="utf-8")
    later_interval_scores(P, df.t.to_numpy(), models).to_csv(OUT / "later_interval_scores.csv", index=False,
                                                             lineterminator="\n", float_format="%.6g")
    (OUT / "rtm_diagnostic.json").write_text(json.dumps(rtm_diagnostic(df), indent=1) + "\n", encoding="utf-8")
    return tab, c2


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    t, c2 = run()
    print(t[["model", "r2_change", "r2_change_lo90", "r2_change_hi90", "r2_absolute", "rmse", "mae", "bias",
             "skill_rmse_vs_C0", "r2_change_station_weighted", "rmse_heavy", "rmse_moderate", "r2_change_minus_C1_ref",
             "diff_lo90", "diff_hi90", "GC1", "GC2", "GC3", "gates_pass"]].round(3).to_string(index=False))
    print(c2.round(3).to_string())
    print((OUT / "rtm_diagnostic.json").read_text())
    print(pd.read_csv(OUT / "later_interval_scores.csv").round(3).to_string(index=False))
