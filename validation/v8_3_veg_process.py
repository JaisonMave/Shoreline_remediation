"""V8.3 experiment X-B1 (pre-registered in docs/autonomous_v8_3/EXPERIMENT_REGISTER.csv, decision D13): do site process
predictors explain vegetation recovery (lnRR) across studies?

Cohort B-BENCH (`results/veg_recovery/units.csv`: 37 units, 9 studies; heavy-oiling subset 22 units, 4 studies),
leave-one-study-out (LOSO), study-weighted metrics primary, observation-weighted secondary.

SITE LOCATIONS: only from documented repository sources (scripts/v8_3_site_features.py::veg_site_locations). A study with
no documented coordinates is BLOCKED and is not geocoded. RULE FIXED BEFORE SCORING: if fewer than MIN_STUDIES = 5 studies
can be located, no model is scored (a reduced cohort of 1-4 studies cannot support LOSO with out-of-fold residuals inside
the training studies and is not comparable with B-BENCH); the experiment is reported BLOCKED.

Study-level features: the mean over the located sites of a study of the site features (the unit table is aggregated by
study / zone / year and carries no site identifier). Oiling class = unit belongs to the heavy-oiling subset.

MODELS (hyperparameters fixed here)
  M0       training-study mean of lnRR (validation/veg_recovery_curve.fit_m0), the B-BENCH comparator.
  M0+ridge M0 plus a ridge (alpha 1.0, intercept unpenalised) on M0 residuals; inputs = site features, t, heavy-oiling flag,
           standardised with scalers fitted on the training studies only. The residuals the ridge is fitted to are
           out-of-fold within the training studies (each training study's residual uses an M0 fitted on the other
           training studies), never in-sample.
  HGBR_L1  HistGradientBoostingRegressor(loss='absolute_error', max_depth=2, max_iter=100, learning_rate=0.1,
           min_samples_leaf=5, l2_regularization=1.0, early_stopping=False, random_state=ml_benchmark.DEFAULT_SEED) on
           [site features, t, heavy] -> lnRR.

GATES (docs/autonomous_v8_3/ACCEPTANCE_GATES.md section 3): GB1 study-weighted RMSE below M0 with the paired study-cluster
90% interval of the difference below 0; GB2 heavy-subset study-weighted RMSE difference <= 0 with upper bound < +0.05;
GB3 at most 3 of the studies (9 in B-BENCH) worse than M0 (study-mean absolute error); GB4 predictions finite and the
implied oiled cover exp(pred) * (reference cover + 1) - 1 within [0, max(100, reference cover)] (operationalisation fixed here).

Outputs: results/v8_3_experiments/x_b1/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src", ROOT / "validation", ROOT / "scripts"):
    sys.path.insert(0, str(p))
import v8_3_biological_experiments as BE  # noqa: E402
import veg_recovery_curve as V  # noqa: E402
from shoreline_remediation import ml_benchmark as mb  # noqa: E402
from shoreline_remediation import v8_3_metrics as M  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "x_b1"
FEAT_DIR = ROOT / "data/external/v8_3_site_features"
MIN_STUDIES = 5
ALPHA = 1.0
FEATURES = [("elev_median_m", None), ("inundation_depth_m", None), ("mn_tidal_range_m", None),
            ("fetch_mean16_m", "log1p"), ("wave_power_mean_w_m", "log1p"), ("dist_open_water_m", "log1p"),
            ("crms_om_pct", None), ("crms_bd_gcm3", None)]
MODELS = ["M0", "M0_ridge", "HGBR_L1"]


def feat_names():
    return [c if t is None else f"{t}({c})" for c, t in FEATURES]


# ------------------------------------------------------------------ tables
def study_features(site_feats: pd.DataFrame) -> pd.DataFrame:
    """Mean over located sites of each study (after the feature transforms)."""
    d = site_feats.copy()
    for (c, t), n in zip(FEATURES, feat_names()):
        d[n] = np.log1p(d[c].astype(float)) if t == "log1p" else d[c].astype(float)
    return d.groupby("study")[feat_names()].mean()


def unit_table(units_all, units_heavy, sfeat: pd.DataFrame) -> pd.DataFrame:
    key = ["study", "year", "zone"]
    u = units_all.merge(units_heavy[key].assign(heavy=1.0), on=key, how="left")
    u["heavy"] = u.heavy.fillna(0.0)
    u = u[u.study.isin(sfeat.index)].reset_index(drop=True)
    return pd.concat([u, sfeat.loc[u.study].reset_index(drop=True)], axis=1)


# ------------------------------------------------------------------ models
class TrainScaler:
    """Mean/sd fitted on the training rows only."""

    def fit(self, A: np.ndarray):
        self.mu_, sd = A.mean(0), A.std(0)
        self.sd_ = np.where(sd > 0, sd, 1.0)
        return self

    def transform(self, A):
        return (A - self.mu_) / self.sd_


def design(d: pd.DataFrame, names) -> np.ndarray:
    return np.c_[d[names].to_numpy(float), d.t.to_numpy(float), d.heavy.to_numpy(float)]


def ridge_fit(Z, y, alpha=ALPHA):
    Zc = np.c_[np.ones(len(Z)), Z]
    P = np.eye(Zc.shape[1]) * alpha
    P[0, 0] = 0.0
    beta = np.linalg.solve(Zc.T @ Zc + P, Zc.T @ y)
    return beta


def fit_m0_ridge(train: pd.DataFrame, names):
    """M0 + ridge on OUT-OF-FOLD (leave-one-training-study-out) M0 residuals; scaler from the training rows only."""
    studies = train.study.unique()
    if len(studies) < 3:
        raise ValueError("need at least 3 training studies for out-of-fold residuals")
    resid = np.empty(len(train))
    for s in studies:
        m = (train.study == s).to_numpy()
        resid[m] = train.lnRR.to_numpy()[m] - V.fit_m0(train[~m])(train[m])
    sc = TrainScaler().fit(design(train, names))
    beta = ridge_fit(sc.transform(design(train, names)), resid)
    m0 = V.fit_m0(train)
    f = lambda d: m0(d) + np.c_[np.ones(len(d)), sc.transform(design(d, names))] @ beta  # noqa: E731
    f.scaler, f.oof_residuals = sc, resid
    return f


def fit_hgbr(train: pd.DataFrame, names):
    from sklearn.ensemble import HistGradientBoostingRegressor
    h = HistGradientBoostingRegressor(loss="absolute_error", max_depth=2, max_iter=100, learning_rate=0.1,
                                      min_samples_leaf=5, l2_regularization=1.0, early_stopping=False,
                                      random_state=mb.DEFAULT_SEED).fit(design(train, names), train.lnRR.to_numpy(float))
    return lambda d: h.predict(design(d, names))


def loso(units: pd.DataFrame, names) -> pd.DataFrame:
    fitters = {"M0": lambda tr: V.fit_m0(tr), "M0_ridge": lambda tr: fit_m0_ridge(tr, names),
               "HGBR_L1": lambda tr: fit_hgbr(tr, names)}
    rows = []
    for s in sorted(units.study.unique()):
        tr, te = units[units.study != s], units[units.study == s]
        assert s not in set(tr.study), "study overlap between training and test"
        out = pd.DataFrame({"study": s, "unit": te.index.values, "obs": te.lnRR.values, "t": te.t.values,
                            "heavy": te.heavy.values, "reference_cover": te.reference_cover.values})
        for m, fit in fitters.items():
            out[m] = fit(tr)(te)
        rows.append(out)
    return pd.concat(rows, ignore_index=True)


# ------------------------------------------------------------------ scoring and gates
def score(pred: pd.DataFrame, subset: str, n_boot=2000):
    rows, diffs = [], []
    n_studies = pred.study.nunique()
    for m in MODELS:
        ro = M.regression_metrics(pred.obs, pred[m])
        g = M.group_weighted(pred, "obs", m, "study")
        e = pred.assign(e=(pred[m] - pred.obs).abs(), e0=(pred.M0 - pred.obs).abs()).groupby("study")[["e", "e0"]].mean()
        cover = np.exp(pred[m]) * (pred.reference_cover + 1) - 1
        gb4 = bool(np.isfinite(pred[m]).all() and ((cover >= 0) & (cover <= np.maximum(100, pred.reference_cover))).all())
        row = {"subset": subset, "model": m, "n_units": len(pred), "n_studies": n_studies,
               "r2_study_weighted": g["r2"], "rmse_study_weighted": g["rmse"], "mae_study_weighted": g["mae"],
               "r2_obs_weighted": ro["r2"], "rmse_obs_weighted": ro["rmse"], "mae_obs_weighted": ro["mae"], "bias": ro["bias"],
               "studies_worse_than_M0": int((e.e > e.e0).sum()), "GB4_physical_bounds": gb4}
        if m != "M0":
            pt, lo, hi = BE._study_weighted_rmse_diff(pred, m, n_boot=n_boot)
            row.update({"rmse_study_minus_M0": pt, "diff_lo90": lo, "diff_hi90": hi})
        rows.append(row)
    return pd.DataFrame(rows)


def apply_gates(all_tab: pd.DataFrame, heavy_tab: pd.DataFrame, max_worse=3):
    out = {}
    for m in MODELS[1:]:
        a = all_tab.set_index("model").loc[m]
        h = heavy_tab.set_index("model").loc[m]
        gb1 = bool(a.diff_hi90 < 0)
        gb2 = bool(h.rmse_study_minus_M0 <= 0 and h.diff_hi90 < 0.05)
        gb3 = bool(a.studies_worse_than_M0 <= max_worse)
        gb4 = bool(a.GB4_physical_bounds and h.GB4_physical_bounds)
        out[m] = {"GB1": gb1, "GB2": gb2, "GB3": gb3, "GB4": gb4, "gates_pass": gb1 and gb2 and gb3 and gb4}
    return out


def run_cohort(units_all, units_heavy, sfeat, n_boot=2000):
    names = feat_names()
    tabs, preds = [], []
    ua, uh = unit_table(units_all, units_heavy, sfeat), None
    uh = ua[ua.heavy == 1.0].reset_index(drop=True)
    for subset, u in (("all", ua), ("heavy", uh)):
        p = loso(u, names)
        tabs.append(score(p, subset, n_boot))
        preds.append(p.assign(subset=subset))
    return tabs[0], tabs[1], pd.concat(preds, ignore_index=True)


# ------------------------------------------------------------------ run
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    status = pd.read_csv(FEAT_DIR / "veg_study_status.csv")
    loc = pd.read_csv(FEAT_DIR / "veg_site_locations.csv")
    located = status[status.status == "located"]
    documented = loc[loc.coord_status == "documented_label_match"].study.nunique()
    status.to_csv(OUT / "study_location_status.csv", index=False, lineterminator="\n")
    summary = {
        "experiment": "X-B1", "decision": "D13", "cohort": "B-BENCH (37 units, 9 studies)", "min_studies_rule": MIN_STUDIES,
        "studies_total": int(len(status)), "studies_located": int(len(located)),
        "studies_located_documented_label_match": int(documented),
        "located": located.study.tolist(), "blocked": status[status.status != "located"].study.tolist(),
        "features_planned": feat_names(), "models_planned": MODELS, "ridge_alpha": ALPHA,
    }
    if len(located) < MIN_STUDIES:
        summary.update({
            "result": "BLOCKED",
            "reason": f"Only {len(located)} of {len(status)} studies have coordinates in documented repository sources "
                      f"({documented} by documented label match, {len(located) - documented} by an unverified label match); "
                      f"the other {len(status) - len(located)} have none and were not geocoded. The pre-fixed rule requires at "
                      f"least {MIN_STUDIES}. No model was scored; there is no X-B1 leaderboard.",
            "what_would_unblock": "Site coordinates (or plot-to-GRIIDC site-ID tables) for Hester, Silliman, Willis, McClenahan, "
                                  "Rabalais, Hughes and Cebrian from the study authors or the GRIIDC/NRDA metadata; or a "
                                  "documented plot-ID match for Zengel (A).",
            "deviations": ["NDVI site feature (named in the register) was not built: the experiment is blocked before modelling.",
                           "Models and gate code are implemented and unit-tested on synthetic fixtures only (tests/test_v8_3_chem_veg_process.py)."],
            "reduced_cohort_option": "Not run: with 2 located studies (both Bay Jimmy plots) LOSO leaves one "
                                     "training study, so out-of-fold residuals and the ridge cannot be fitted, and the cohort would "
                                     "not be comparable with B-BENCH.",
            "note": "No model is promoted. Gates were not changed.",
        })
    else:  # pragma: no cover - only reachable if more studies become locatable
        feats = pd.read_csv(FEAT_DIR / "veg_site_features.csv")
        sfeat = study_features(feats)
        units = pd.read_csv(ROOT / "results/veg_recovery/units.csv")
        ua, uh = units[units.subset == "all"], units[units.subset == "heavy"]
        all_tab, heavy_tab, preds = run_cohort(ua, uh, sfeat)
        tab = pd.concat([all_tab, heavy_tab])
        tab.to_csv(OUT / "leaderboard.csv", index=False, lineterminator="\n", float_format="%.6g")
        preds.to_csv(OUT / "heldout_predictions_veg.csv", index=False, lineterminator="\n", float_format="%.8g")
        summary.update({"result": "RUN (reduced cohort, not comparable with B-BENCH)" if len(located) < len(status) else "RUN",
                        "gates": apply_gates(all_tab, heavy_tab)})
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=float) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(run(), indent=1))
