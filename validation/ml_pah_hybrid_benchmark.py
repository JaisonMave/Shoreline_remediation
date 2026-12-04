"""V6 Session 6, ML-T2: soil PAH multi-model, exact station-level GP and process-hybrid benchmark (diagnostic).

Pre-specified before the first run. Nothing here is promoted; models/registry.json, decision_pipeline.py and the
F5/v3 artifacts are read only. Outputs go to results/ml_benchmarks/pah_* only.

Target
  obs = ln(PAH_sum(t) / PAH_sum(t0)) for 0-2 cm station x campaign cells, t0 = the station's first positive campaign.

Evaluation sets
  core      F5/v3 core set: heavy + moderate, 61 stations, 130 cells (all LA). GATED set.
  extended  F5/v3 extended set: + light, 85 stations, 188 cells. Diagnostic.
  Both use the precomputed whole-station `fold` column of results/f5_process_v3/station_predictions.csv (5 folds,
  checked against validation.f5_process_v3.load_targets_for; never recomputed).
  loso      every anchored 0-2 cm cell of results/pah_decline/station_campaign.csv (196 stations, 482 cells), outer
            Leave-One-State-Out (LA, MS, AL, FL). Diagnostic only. P_v3c is N/A (no process scenario for the
            unknown / none classes that make up the non-LA states).

Features (known at prediction time; the target-time est_share is excluded as an outcome-measurement leak)
  elapsed = t - t0 (monotone -1 in tree models), t0, ln_pah0 (ln PAH sum of the anchor cell), est_share0 (anchor
  cell), d_scat_m (core/extended only; missing for non-LA), oil_ord (none/unknown 0, very_light 1, light 2,
  moderate 3, heavy 4), lat, lon; loso adds oil_unknown. Linear models also get elapsed_x_oil = elapsed * oil_ord.
  Trees and GPs use the list without the interaction so the monotone constraint is on elapsed alone.

Inner design (zero outer-test leakage)
  TaskSpec(inner_splits=4, block_col="station"): every tuned penalty, scaler, spline knot, GP kernel, quantile,
  out-of-fold residual, stack weight w and conformal offset is fitted on the outer-training rows only, with inner
  whole-station GroupKFold(4).
  B_emp_fold   validation.pah_decline.fit_m1 (class decline rates, mixed model) on station_campaign cells minus every
               station of the evaluation universe that is not in the training frame. For core/extended the universe
               is the set's target stations, which reproduces F5 exactly (outer-test stations excluded); inside an
               inner fold the inner-validation stations are excluded as well, so inner OOF base residuals never
               use a held-out station. For loso the universe is every station in the file.
  P_v3c        the gated process mode's 1500 prior engine draws (identical tasks to f5_process_v3.run), re-weighted
               by the SIGMA=0.75 station likelihood of the training rows only (validation.f5_process_v3.calibrate
               with the training mask); prediction = weighted median, native 90% = weighted 5-95% quantiles.
               Inner OOF base residuals re-weight the draws on the inner-training rows only.
  Hybrids      base + residual learner trained on inner OOF base residuals (ResidualHybrid). GP hybrids report
               base + GP native interval.
  Convex_Stack (1 - w) * B_emp_fold + w * candidate, candidate and w in [0, 1] (step 0.05) by inner station CV.
  Conformal    cross-conformal 90% offsets (finite-sample rank correction) from nested residuals: inner station
               GroupKFold(4) for core/extended; leave-one-state-out within the training states for loso.

Small-n settings (ASSUMED; the plan's min_samples_leaf 50 is half the training set here)
  HGBR depth 2, min_samples_leaf 10, l2 1, lr 0.05, 200 iterations; XGB depth 2, min_child_weight 10, 200 rounds,
  subsample 0.8; RF/ET depth 4, min leaf 10; ExactGP C*Matern(nu=1.5, ARD)+White, normalize_y, 2 restarts.
  Penalty grids (inner station CV): Ridge 0.1-100, Huber 1e-4-0.1, Quantile_L1 L1 alpha {0, 1e-3, 1e-2, 3e-2};
  Spline_GAM_L1 uses {1e-4, 1e-3, 1e-2, 3e-2} because the unpenalised spline LP has no HiGHS solution on some
  ~59-row inner-inner folds (found in the smoke run before any result was read). Splines: 4 quantile knots, cubic;
  t0, oil_ord, oil_unknown and elapsed_x_oil enter linearly.

Scoring (F5 convention)
  MAE and bias are station-weighted (mean over stations of the station's cell mean), via f5_process_v3.score, with
  the paired 90% station bootstrap of MAE - MAE(B_emp_fold). Cell-level MAE/RMSE/median AE also reported.

Verdict (core only; extended and loso are diagnostic)
  (a) MAE < B_emp_fold, bootstrap 90% upper bound of the difference < 0, and lower fold MAE in >= 3 of 5 folds;
  (b) |bias| overall, heavy and moderate each <= |B_emp_fold value| + 0.05;
  (c) cross-conformal Winkler <= B_emp_fold's;
  (d) cross-conformal coverage of heavy and moderate cells (n >= 50 each) within [0.80, 0.97].
  candidate_for_owner_promotion_review if all pass; point_gain_fails_gates if (a) passes only;
  not_better_than_B_emp_fold otherwise; B_emp_fold / P_v3c / M0 are labelled reference.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import pickle
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT,):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from src.shoreline_remediation import ml_benchmark as MB  # noqa: E402
from src.shoreline_remediation import process_uncertainty as PU  # noqa: E402
from validation import f5_process_v3 as F  # noqa: E402
from validation import pah_decline as PD  # noqa: E402

OUT = ROOT / "results" / "ml_benchmarks"
F5_CSV = ROOT / "results" / "f5_process_v3" / "station_predictions.csv"
F5_ABLATION = ROOT / "results" / "f5_process_v3" / "ablation_cv.csv"
SEED = MB.DEFAULT_SEED
ALPHA = 0.10
BIAS_MARGIN = 0.05
BAND = (0.80, 0.97)
MIN_CLASS_CELLS = 50
GATED_MODE = "P_v3c_burial"
REF = {"core": {"B_emp_fold": 0.7635, "P_v3c_burial_calibrated": 0.7925},
       "extended": {"B_emp_fold": 0.7220, "P_v3c_burial_calibrated": 0.7746}}
STATES = ("LA", "MS", "AL", "FL")
OIL_ORD = {"none": 0, "unknown": 0, "very_light": 1, "light": 2, "moderate": 3, "heavy": 4}

BASE_FEATS = ("elapsed", "t0", "ln_pah0", "est_share0", "d_scat_m", "oil_ord", "lat", "lon")
LOSO_FEATS = ("elapsed", "t0", "ln_pah0", "est_share0", "oil_ord", "oil_unknown", "lat", "lon")
LINEAR_ONLY = ("elapsed_x_oil",)
SPLINE_LINEAR = ("t0", "oil_ord", "oil_unknown", "elapsed_x_oil")
MONOTONE = {"elapsed": -1}

RIDGE_GRID = (0.1, 1.0, 10.0, 100.0)
HUBER_GRID = (1e-4, 1e-3, 1e-2, 1e-1)
QL_GRID = (0.0, 1e-3, 1e-2, 3e-2)
SPLINE_QL_GRID = (1e-4, 1e-3, 1e-2, 3e-2)   # alpha=0 spline LP has no HiGHS solution on some ~59-row inner-inner folds
HGB = dict(max_depth=2, min_samples_leaf=10, l2_regularization=1.0, learning_rate=0.05, max_iter=200)
XGB = dict(max_depth=2, min_child_weight=10, n_estimators=200, reg_lambda=1.0, subsample=0.8)
FOREST = dict(max_depth=4, min_samples_leaf=10)

REFERENCE = ("M0_zero", "B_emp_fold", "P_v3c_burial_calibrated")
PROCESS_MODELS = ("P_v3c_burial_calibrated", "Hybrid_Pv3_Plus_ExactGP", "Hybrid_Pv3_Plus_HGBR_Mono")
FAMILY = {"M0_zero": "reference", "B_emp_fold": "reference", "P_v3c_burial_calibrated": "process",
          "Quantile_L1": "linear", "Huber": "linear", "Ridge": "linear", "Spline_GAM_L1": "spline",
          "Spline_GAM_Ridge": "spline", "HGBR_L1_Mono": "tree", "HGBR_Quantile_Mono": "tree", "XGB_L1_Mono": "tree",
          "XGB_Quantile_Mono": "tree", "RandomForest": "tree", "ExtraTrees": "tree", "GP_Exact": "gp",
          "Hybrid_Pv3_Plus_ExactGP": "hybrid", "Hybrid_Pv3_Plus_HGBR_Mono": "hybrid",
          "Hybrid_Bemp_Plus_ExactGP": "hybrid", "Convex_Stack": "stack"}
MODELS = tuple(FAMILY)


# ---------------------------------------------------------------------------------------------------------------
# Data

def _add_features(df: pd.DataFrame, loso: bool) -> pd.DataFrame:
    df = df.copy()
    df["elapsed"] = (df.t - df.t0).astype(float)
    df["oil_ord"] = df.oil_class.map(OIL_ORD).astype(float)
    if df.oil_ord.isna().any():
        raise ValueError(f"unmapped oil classes {sorted(df.oil_class[df.oil_ord.isna()].unique())}")
    df["elapsed_x_oil"] = df.elapsed * df.oil_ord
    df["heavy"] = df.oil_class.eq("heavy")
    if loso:
        df["oil_unknown"] = df.oil_class.eq("unknown").astype(float)
    return df


def build_f5_set(name: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(targets with features, the matching F5/v3 station_predictions rows). Row order = F5 order."""
    classes = F.CORE_CLASSES if name == "core" else F.EXT_CLASSES
    t = F.load_targets_for(classes)
    f5 = pd.read_csv(F5_CSV)
    f5 = f5[f5.set == name].reset_index(drop=True)
    if len(f5) != len(t) or not (f5.station.astype(str).to_numpy() == t.station.astype(str).to_numpy()).all() \
            or not np.allclose(f5.t, t.t) or not np.allclose(f5.obs, t.obs, atol=1e-12, rtol=0):
        raise AssertionError(f"{name}: targets do not match {F5_CSV.name}")
    if not (f5.fold.to_numpy() == t.fold.to_numpy()).all():
        raise AssertionError(f"{name}: recomputed folds differ from the precomputed F5 fold column")
    t["fold"] = f5.fold.to_numpy()                       # the precomputed column is the one used
    sc = pd.read_csv(PU.PAH_CELLS)
    anchor = sc.set_index(["station", "depth_class", "t"]).est_share_median
    t["est_share0"] = [float(anchor.loc[(s, d, t0)]) for s, d, t0 in zip(t.station, t.depth_class, t.t0)]
    t["ln_pah0"] = np.log(t.pah0.astype(float))
    df = _add_features(t, loso=False)
    cols = ["station", "state", "oil_class", "fold", "code", "depth_class", "t0", "t", "obs", *BASE_FEATS,
            "elapsed_x_oil", "heavy"]
    return df[list(dict.fromkeys(cols))], f5


def build_loso_set() -> pd.DataFrame:
    sc = pd.read_csv(PU.PAH_CELLS)
    lo = PD.anchors(PD.make_cells(sc, "pah_sum"))
    inv = {v: k for k, v in PD.CAMPAIGN_ORDER.items()}
    key = sc.set_index(["station", "campaign", "depth_class"])
    lo["a_campaign"] = lo.a_order.map(inv)
    lo["est_share0"] = [float(key.est_share_median.loc[(s, c, d)]) for s, c, d in zip(lo.station, lo.a_campaign, lo.depth_class)]
    lo["lat"] = [float(key.lat.loc[(s, c, d)]) for s, c, d in zip(lo.station, lo.campaign, lo.depth_class)]
    lo["lon"] = [float(key.lon.loc[(s, c, d)]) for s, c, d in zip(lo.station, lo.campaign, lo.depth_class)]
    lo["t0"], lo["ln_pah0"], lo["obs"] = lo.a_t, lo.a_y, lo.y - lo.a_y
    lo["code"] = pd.factorize(lo.station)[0]
    df = _add_features(lo, loso=True)
    cols = ["station", "state", "oil_class", "code", "depth_class", "t0", "t", "obs", *LOSO_FEATS, "elapsed_x_oil",
            "heavy"]
    return df[list(dict.fromkeys(cols))].reset_index(drop=True)


def all_cells() -> pd.DataFrame:
    return PD.make_cells(pd.read_csv(PU.PAH_CELLS), "pah_sum")


# ---------------------------------------------------------------------------------------------------------------
# Reference and process models (ml_benchmark Model protocol)

class ZeroModel(MB.Model):
    """M0: no change, ln ratio 0."""

    def fit(self, train, spec):
        self.spec_ = spec
        return self

    def predict(self, X):
        return np.zeros(len(X))


_M1_MEMO: dict = {}


def _fit_m1_cached(cells: pd.DataFrame, data_key: str, excluded: frozenset, cache_dir: str | None) -> dict:
    """fit_m1 on cells without the excluded stations. Deterministic, so memoised in-process and on disk."""
    k = hashlib.sha1((data_key + "|" + "|".join(sorted(map(str, excluded)))).encode()).hexdigest()
    if k in _M1_MEMO:
        return _M1_MEMO[k]
    path = Path(cache_dir) / f"m1_{k}.pkl" if cache_dir else None
    if path is not None and path.exists():
        try:
            _M1_MEMO[k] = pickle.loads(path.read_bytes())
            return _M1_MEMO[k]
        except (OSError, pickle.UnpicklingError, EOFError):
            pass
    train = cells[~cells.station.isin(excluded)]
    model = PD.fit_m1(train)
    _M1_MEMO[k] = model
    if path is not None:
        tmp = path.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_bytes(pickle.dumps(model))
        os.replace(tmp, path)
    return model


class BempModel(MB.Model):
    """B_emp_fold: fit_m1 on all station_campaign cells minus (universe - training stations); -k[class] * elapsed."""

    def __init__(self, cells: pd.DataFrame, universe, cache_dir: str | None = None):
        super().__init__(None)
        self.cells, self.universe, self.cache_dir = cells, frozenset(universe), cache_dir
        self.data_key = hashlib.sha1(pd.util.hash_pandas_object(cells, index=False).to_numpy().tobytes()).hexdigest()

    def fit(self, train, spec):
        self.spec_ = spec
        self.excluded_ = self.universe - frozenset(train.station)
        self.m_ = _fit_m1_cached(self.cells, self.data_key, self.excluded_, self.cache_dir)
        return self

    def predict(self, X):
        k = X.oil_class.map(self.m_["k"]).fillna(self.m_["k_pooled"]).to_numpy(float)
        return -k * (X.t.to_numpy(float) - X.t0.to_numpy(float))

    def artifacts(self):
        ks = [self.m_["k"].get(c, np.nan) for c in ("heavy", "moderate", "light", "very_light", "none", "unknown")]
        return {"k": np.array([*ks, self.m_["k_pooled"]]), "n_excluded": np.array([len(self.excluded_)])}

    def describe(self):
        return {"k_pooled": self.m_["k_pooled"], **{f"k_{c}": v for c, v in self.m_["k"].items()}}


class ProcessModel(MB.Model):
    """P_v3c_burial calibrated on the training rows only: importance weights from the station log-likelihood of the
    training rows (exactly f5_process_v3.calibrate with a training mask). `draws` columns follow the frame index."""
    native_interval = True

    def __init__(self, draws: np.ndarray, codes: np.ndarray):
        super().__init__(None)
        self.draws, self.codes = np.asarray(draws, float), np.asarray(codes)

    def fit(self, train, spec):
        self.spec_ = spec
        idx = train.index.to_numpy()
        mask = np.zeros(self.draws.shape[1], dtype=bool)
        mask[idx] = True
        obs = np.full(self.draws.shape[1], np.nan)
        obs[idx] = train[spec.target].to_numpy(float)
        self.w_ = PU._weights(PU._station_loglik(self.draws, obs, self.codes, mask))
        return self

    def predict(self, X):
        return PU._weighted_median(self.draws[:, X.index.to_numpy()], self.w_)

    def predict_interval(self, X, alpha=ALPHA):
        cols = X.index.to_numpy()
        lo = np.array([PU._weighted_quantile(self.draws[:, j], self.w_, alpha / 2) for j in cols])
        hi = np.array([PU._weighted_quantile(self.draws[:, j], self.w_, 1 - alpha / 2) for j in cols])
        return lo, hi

    def artifacts(self):
        return {"weights": self.w_}

    def describe(self):
        return {"ess": float(1.0 / np.sum(self.w_ ** 2))}


# ---------------------------------------------------------------------------------------------------------------
# Process draws (same engine tasks as f5_process_v3.run, gated mode only)

def process_grids(n: int = F.N_DRAWS, workers: int = 8, cache_dir: str | None = None) -> dict:
    path = Path(cache_dir) / f"pv3c_grids_{n}.pkl" if cache_dir else None
    if path is not None and path.exists():
        return pickle.loads(path.read_bytes())
    from concurrent.futures import ProcessPoolExecutor
    draws, _ = F.base_draws(n)
    extra = F.extra_draws(n)
    tasks, keys = [], []
    for cls in F.EXT_CLASSES:
        for i in range(n):
            tasks.append((GATED_MODE, cls, {c: float(draws.iloc[i][c]) for c in draws.columns},
                          {c: float(extra.iloc[i][c]) for c in extra.columns}))
            keys.append(cls)
    print(f"engine runs: {len(tasks)} on {workers} workers", flush=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        res = list(pool.map(F.run_one, tasks, chunksize=max(1, len(tasks) // (workers * 40))))
    grids = {}
    for cls in F.EXT_CLASSES:
        rs = [r for r, k in zip(res, keys) if k == cls]
        for key in ("0-2cm", "deeper"):
            grids[(cls, key)] = np.vstack([r[key] for r in rs])
    if path is not None:
        path.write_bytes(pickle.dumps(grids))
    return grids


# ---------------------------------------------------------------------------------------------------------------
# Model set

def make_spec(loso: bool) -> MB.TaskSpec:
    feats = (LOSO_FEATS if loso else BASE_FEATS) + LINEAR_ONLY
    return MB.TaskSpec(features=feats, target="obs", block_col="station", class_col=None, monotone=MONOTONE,
                       inner_splits=4, seed=SEED)


def factories(spec: MB.TaskSpec, cells: pd.DataFrame, universe, draws: np.ndarray | None, codes,
              cache_dir: str | None, models=MODELS) -> dict:
    tree = tuple(f for f in spec.features if f not in LINEAR_ONLY)
    spl = {"n_knots": 4, "degree": 3, "linear_idx": [spec.features.index(f) for f in SPLINE_LINEAR if f in spec.features]}

    def bemp():
        return BempModel(cells, universe, cache_dir)

    def proc():
        return ProcessModel(draws, codes)

    def gp():
        return MB.ExactGP(nu=1.5, restarts=2, features=tree)

    def hgbr():
        return MB.HGBRModel(features=tree, **HGB)

    def ql():
        return MB.QuantileLinear(alpha_grid=QL_GRID, intervals=True)

    f = {"M0_zero": ZeroModel, "B_emp_fold": bemp, "P_v3c_burial_calibrated": proc, "Quantile_L1": ql,
         "Huber": lambda: MB.LinearModel("huber", grid=HUBER_GRID),
         "Ridge": lambda: MB.LinearModel("ridge", grid=RIDGE_GRID),
         "Spline_GAM_L1": lambda: MB.QuantileLinear(spline=spl, alpha_grid=SPLINE_QL_GRID),
         "Spline_GAM_Ridge": lambda: MB.LinearModel("ridge", spline=spl, grid=RIDGE_GRID),
         "HGBR_L1_Mono": hgbr,
         "HGBR_Quantile_Mono": lambda: MB.HGBRModel(intervals=True, features=tree, **HGB),
         "XGB_L1_Mono": lambda: MB.XGBModel(features=tree, **XGB),
         "XGB_Quantile_Mono": lambda: MB.XGBModel(intervals=True, features=tree, **XGB),
         "RandomForest": lambda: MB.ForestModel("rf", features=tree, **FOREST),
         "ExtraTrees": lambda: MB.ForestModel("et", features=tree, **FOREST),
         "GP_Exact": gp,
         "Hybrid_Pv3_Plus_ExactGP": lambda: MB.ResidualHybrid(proc, gp, native_from_residual=True),
         "Hybrid_Pv3_Plus_HGBR_Mono": lambda: MB.ResidualHybrid(proc, hgbr),
         "Hybrid_Bemp_Plus_ExactGP": lambda: MB.ResidualHybrid(bemp, gp, native_from_residual=True)}
    cands = {"P_v3c_burial_calibrated": proc, "GP_Exact": gp, "Quantile_L1": ql, "HGBR_L1_Mono": hgbr,
             "Hybrid_Pv3_Plus_ExactGP": f["Hybrid_Pv3_Plus_ExactGP"]}
    if draws is None:
        cands = {k: v for k, v in cands.items() if k not in PROCESS_MODELS}
        f = {k: v for k, v in f.items() if k not in PROCESS_MODELS}
    f["Convex_Stack"] = lambda: MB.ConvexStack(bemp, cands)
    return {m: f[m] for m in models if m in f}


# ---------------------------------------------------------------------------------------------------------------
# Scoring

def _station_bias_by_class(df: pd.DataFrame, pred: np.ndarray) -> dict:
    tab = F.station_table(df, pred)
    return {f"bias_{c}": float(tab[tab.oil_class == c].bias.mean()) if (tab.oil_class == c).any() else np.nan
            for c in F.EXT_CLASSES}


def _fold_mae(df, pred, folds) -> dict:
    return {f: float(F.station_table(df[m], pred[m.to_numpy()]).mae.mean()) for f in folds
            for m in [df.fold.eq(f)]}


def _interval_rows(set_name, model, df, lo, hi, kind) -> list[dict]:
    rows = []
    y = df.obs.to_numpy(float)
    for cls in ("all", *F.EXT_CLASSES):
        m = np.ones(len(df), bool) if cls == "all" else df.oil_class.eq(cls).to_numpy()
        if not m.any():
            continue
        r = MB.interval_metrics(y[m], lo[m], hi[m], ALPHA)
        rows.append({"set": set_name, "model": model, "interval_type": kind, "class": cls, **r,
                     "in_band": bool(BAND[0] <= r["coverage"] <= BAND[1])})
    return rows


def _wide(preds: pd.DataFrame, model: str, df: pd.DataFrame, col: str) -> np.ndarray:
    return preds[preds.model == model].set_index("row")[col].reindex(df.index).to_numpy(float)


def score_set(set_name: str, df: pd.DataFrame, results, spec, models) -> tuple[pd.DataFrame, pd.DataFrame]:
    preds = MB.collect_predictions(results, df, spec)
    ref = _wide(preds, "B_emp_fold", df, "pred")
    folds = sorted(df.fold.unique())
    ref_fold = _fold_mae(df, ref, folds)
    info = {}
    for r in results:
        info.setdefault(r.model, []).append(r.info)
    lb, iv = [], []
    for m in models:
        p = _wide(preds, m, df, "pred")
        s = F.score(df, p, ref)
        pm = MB.point_metrics(df.obs, p)
        fm = _fold_mae(df, p, folds)
        lo, hi = _wide(preds, m, df, "cross_lo"), _wide(preds, m, df, "cross_hi")
        iv += _interval_rows(set_name, m, df, lo, hi, "cross_conformal")
        nlo, nhi = _wide(preds, m, df, "native_lo"), _wide(preds, m, df, "native_hi")
        has_native = not np.isnan(nlo).any()
        if has_native:
            iv += _interval_rows(set_name, m, df, nlo, nhi, "native")
        cc = MB.interval_metrics(df.obs, lo, hi, ALPHA)
        cov_cls = {c: MB.interval_metrics(df.obs[df.oil_class.eq(c)], lo[df.oil_class.eq(c).to_numpy()],
                                          hi[df.oil_class.eq(c).to_numpy()], ALPHA)["coverage"]
                   if df.oil_class.eq(c).any() else np.nan for c in F.EXT_CLASSES}
        row = {"set": set_name, "model": m, "family": FAMILY[m], "n_stations": s["n_stations"], "n_cells": s["n_cells"],
               "MAE": s["MAE"], "bias": s["bias"], "MAE_heavy": s["MAE_heavy"], "MAE_moderate": s["MAE_moderate"],
               "MAE_light": s["MAE_light"], **_station_bias_by_class(df, p),
               "diff_vs_B_emp_fold": s["diff_vs_B_emp_fold"], "diff_lo90": s["diff_lo90"], "diff_hi90": s["diff_hi90"],
               "folds_better": int(sum(fm[f] < ref_fold[f] for f in folds)), "n_folds": len(folds),
               "cell_MAE": pm["MAE"], "cell_RMSE": pm["RMSE"], "cell_median_AE": pm["median_AE"], "cell_bias": pm["bias"],
               "cross_conformal_coverage": cc["coverage"], "cross_conformal_width": cc["mean_width"],
               "cross_conformal_winkler": cc["winkler"],
               **{f"cross_conformal_coverage_{c}": v for c, v in cov_cls.items()},
               "native_coverage": np.nan, "native_width": np.nan, "native_winkler": np.nan}
        if has_native:
            nm = MB.interval_metrics(df.obs, nlo, nhi, ALPHA)
            row.update(native_coverage=nm["coverage"], native_width=nm["mean_width"], native_winkler=nm["winkler"])
        row["tuned"] = _tuned(info.get(m, []))
        lb.append(row)
    lb = pd.DataFrame(lb)
    lb = _verdicts(lb, set_name)
    return lb, pd.DataFrame(iv), preds


def _tuned(infos: list[dict]) -> str:
    keys = [k for k in ("w", "candidate", "penalty", "l1_alpha", "ess", "kernel") if any(k in i for i in infos)]
    out = []
    for k in keys:
        vals = [i.get(k) for i in infos]
        if k == "kernel":
            continue
        out.append(f"{k}=" + "/".join(f"{v:.3g}" if isinstance(v, float) else str(v) for v in vals))
    return "; ".join(out)


def _verdicts(lb: pd.DataFrame, set_name: str) -> pd.DataFrame:
    ref = lb.set_index("model").loc["B_emp_fold"]
    out = []
    for _, r in lb.iterrows():
        a = bool(r.MAE < ref.MAE and r.diff_hi90 < 0 and r.folds_better >= 3)
        b = all(abs(r[c]) <= abs(ref[c]) + BIAS_MARGIN for c in ("bias", "bias_heavy", "bias_moderate"))
        c = bool(r.cross_conformal_winkler <= ref.cross_conformal_winkler)
        d = all(BAND[0] <= r[f"cross_conformal_coverage_{k}"] <= BAND[1] for k in ("heavy", "moderate"))
        if r.model in REFERENCE:
            v = "reference"
        elif a and b and c and d:
            v = "candidate_for_owner_promotion_review"
        elif a:
            v = "point_gain_fails_gates"
        else:
            v = "not_better_than_B_emp_fold"
        out.append({"gate_a_point": a, "gate_b_bias": b, "gate_c_winkler": c, "gate_d_class_coverage": d,
                    "verdict": v if set_name == "core" else f"diagnostic:{v}"})
    lb = pd.concat([lb, pd.DataFrame(out)], axis=1)
    lb.insert(2, "rank_MAE", lb.MAE.rank(method="min").astype(int))
    return lb.sort_values(["MAE", "model"]).reset_index(drop=True)


def score_loso(df: pd.DataFrame, results, spec, models) -> pd.DataFrame:
    preds = MB.collect_predictions(results, df, spec)
    rows = []
    ref = _wide(preds, "B_emp_fold", df, "pred")
    for m in models:
        p = _wide(preds, m, df, "pred")
        lo, hi = _wide(preds, m, df, "cross_lo"), _wide(preds, m, df, "cross_hi")
        for st in (*STATES, "pooled"):
            mask = np.ones(len(df), bool) if st == "pooled" else df.state.eq(st).to_numpy()
            sub = df[mask]
            tab = F.station_table(sub, p[mask])
            rtab = F.station_table(sub, ref[mask])
            pm = MB.point_metrics(sub.obs, p[mask])
            cc = MB.interval_metrics(sub.obs, lo[mask], hi[mask], ALPHA)
            rows.append({"model": m, "family": FAMILY[m], "holdout": st, "n_stations": int(len(tab)),
                         "n_cells": int(mask.sum()), "MAE": float(tab.mae.mean()), "bias": float(tab.bias.mean()),
                         "diff_vs_B_emp_fold": float(tab.mae.mean() - rtab.mae.mean()), "cell_MAE": pm["MAE"],
                         "cell_bias": pm["bias"], "cross_conformal_coverage": cc["coverage"],
                         "cross_conformal_width": cc["mean_width"], "cross_conformal_winkler": cc["winkler"],
                         "label": "diagnostic_only"})
    rows.append({"model": "P_v3c_burial_calibrated", "family": "process", "holdout": "pooled",
                 "label": "not_applicable: no process scenario for the none/unknown classes outside LA"})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------------------------------------------
# Run

def _round(df: pd.DataFrame, nd: int = 6) -> pd.DataFrame:
    out = df.copy()
    for c in out.columns:
        if pd.api.types.is_float_dtype(out[c]):
            out[c] = out[c].round(nd)
    return out


def run_f5_set(name: str, grids: dict, cells: pd.DataFrame, models, n_jobs: int, cache_dir: str | None):
    df, f5 = build_f5_set(name)
    pred_mat = F.predictions(grids, df, GATED_MODE)
    cal = F.calibrate(pred_mat, df)
    checks = {}
    for col, arr in (("P_v3c_burial_calibrated", cal["calibrated"]), ("P_v3c_burial_calibrated_p05", cal["p05"]),
                     ("P_v3c_burial_calibrated_p95", cal["p95"])):
        diff = float(np.max(np.abs(arr - f5[col].to_numpy(float))))
        if diff > 1e-9:
            raise AssertionError(f"{name}: regenerated {col} differs from F5/v3 by {diff}")
        checks[f"{name} {col} max |diff| vs F5/v3"] = diff
    spec = make_spec(loso=False)
    fac = factories(spec, cells, set(df.station), pred_mat, df.code.to_numpy(), cache_dir, models)
    t0 = time.time()
    res = MB.run_outer_cv(df, spec, fac, "fold", conformal_schemes=("cross",), alpha=ALPHA, n_jobs=n_jobs)
    print(f"{name}: {len(res)} fold fits in {time.time() - t0:.0f} s", flush=True)
    lb, iv, preds = score_set(name, df, res, spec, list(fac))
    for col, model in (("B_emp_fold", "B_emp_fold"), ("P_v3c_burial_calibrated", "P_v3c_burial_calibrated")):
        if model in fac:
            diff = float(np.max(np.abs(_wide(preds, model, df, "pred") - f5[col].to_numpy(float))))
            if diff > 1e-9:
                raise AssertionError(f"{name}: {model} via run_outer_cv differs from F5/v3 by {diff}")
            checks[f"{name} {model} (run_outer_cv) max |diff| vs F5/v3 column"] = diff
    if "P_v3c_burial_calibrated" in fac:
        for c, k in (("native_lo", "P_v3c_burial_calibrated_p05"), ("native_hi", "P_v3c_burial_calibrated_p95")):
            diff = float(np.max(np.abs(_wide(preds, "P_v3c_burial_calibrated", df, c) - f5[k].to_numpy(float))))
            if diff > 1e-9:
                raise AssertionError(f"{name}: native {k} differs by {diff}")
            checks[f"{name} P_v3c native {c} max |diff| vs F5/v3 {k}"] = diff
    by = lb.set_index("model")
    for model, ref in REF[name].items():
        if model in by.index:
            got = float(by.loc[model, "MAE"])
            if round(got, 4) != ref:
                raise AssertionError(f"{name}: {model} MAE {got:.4f} != {ref}")
            checks[f"{name} {model} station-weighted MAE"] = f"{got:.4f} (F5/v3 {ref})"
    return lb, iv, checks


def run_loso(cells: pd.DataFrame, models, n_jobs: int, cache_dir: str | None) -> pd.DataFrame:
    df = build_loso_set()
    df["fold"] = df.state
    spec = make_spec(loso=True)
    fac = factories(spec, cells, set(cells.station), None, None, cache_dir, models)
    t0 = time.time()
    res = MB.run_outer_cv(df, spec, fac, "state", folds=list(STATES), conformal_schemes=("cross",),
                          calib_col="state", alpha=ALPHA, n_jobs=n_jobs)
    print(f"loso: {len(res)} fold fits in {time.time() - t0:.0f} s", flush=True)
    return score_loso(df, res, spec, list(fac))


def _table(df, cols, fmt="{:.4f}"):
    lines = [" | ".join(cols)]
    for _, r in df.iterrows():
        lines.append(" | ".join(fmt.format(r[c]) if isinstance(r[c], (float, np.floating)) else str(r[c]) for c in cols))
    return "\n".join("  " + x for x in lines)


def write_summary(path: Path, lb: pd.DataFrame, iv: pd.DataFrame, loso: pd.DataFrame, checks: dict) -> None:
    L = ["V6 Session 6 - ML-T2 soil PAH multi-model, exact station-level GP and process-hybrid benchmark",
         "Diagnostic. Nothing is promoted; registry, decision pipeline and F5/v3 artifacts untouched.",
         "Target ln(PAH_sum(t)/PAH_sum(t0)), 0-2 cm. MAE/bias station-weighted (F5 convention). Pre-specification in",
         "validation/ml_pah_hybrid_benchmark.py docstring.", "", "Reproduction checks:"]
    L += [f"  {k}: {v}" for k, v in checks.items()]
    for s in ("core", "extended"):
        t = lb[lb.set == s]
        L += ["", f"{s} leaderboard (F5/v3 precomputed whole-station folds):"]
        L.append(_table(t, ["rank_MAE", "model", "MAE", "bias", "diff_vs_B_emp_fold", "diff_lo90", "diff_hi90",
                            "folds_better", "cell_MAE", "verdict"]))
        L += ["", f"{s} per-class station-weighted MAE and bias:"]
        L.append(_table(t, ["model", "MAE_heavy", "bias_heavy", "MAE_moderate", "bias_moderate", "MAE_light", "bias_light"]))
        L += ["", f"{s} 90% intervals (cell level):"]
        L.append(_table(t, ["model", "cross_conformal_coverage", "cross_conformal_width", "cross_conformal_winkler",
                            "cross_conformal_coverage_heavy", "cross_conformal_coverage_moderate", "native_coverage",
                            "native_width", "native_winkler"]))
        L += ["", f"{s} inner-CV tuned settings per outer fold:"]
        L += [f"  {r.model}: {r.tuned}" for _, r in t.iterrows() if isinstance(r.tuned, str) and r.tuned]
    core = lb[lb.set == "core"]
    cands = core[core.verdict == "candidate_for_owner_promotion_review"].model.tolist()
    L += ["", f"Core gates: candidates for owner promotion review: {cands if cands else 'none'}"]
    L.append(_table(core, ["model", "gate_a_point", "gate_b_bias", "gate_c_winkler", "gate_d_class_coverage", "verdict"]))
    if not loso.empty:
        piv = loso[loso.label == "diagnostic_only"].pivot_table(index="model", columns="holdout", values="MAE")
        piv = piv[[*STATES, "pooled"]].sort_values("pooled").reset_index()
        L += ["", "Leave-One-State-Out diagnostic, station-weighted MAE (P_v3c not applicable outside LA):"]
        L.append(_table(piv, ["model", *STATES, "pooled"]))
        pc = loso[(loso.holdout == "pooled") & (loso.label == "diagnostic_only")].sort_values("MAE")
        L += ["", "Leave-One-State-Out pooled bias and cross-conformal (leave-one-state-out calibration) intervals:"]
        L.append(_table(pc, ["model", "bias", "cross_conformal_coverage", "cross_conformal_width", "cross_conformal_winkler"]))
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--models", default=None, help="comma-separated subset (requires --out); B_emp_fold always runs")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--n-jobs", type=int, default=-1)
    ap.add_argument("--workers", type=int, default=8, help="engine worker processes")
    ap.add_argument("--skip-loso", action="store_true")
    ap.add_argument("--cache-dir", default=str(Path(tempfile.gettempdir()) / "ml_pah_hybrid_cache"))
    a = ap.parse_args(argv)
    out = Path(a.out)
    partial = a.models is not None or a.skip_loso
    if partial and out.resolve() == OUT.resolve():
        raise SystemExit("partial runs must not write to results/ml_benchmarks; pass --out")
    models = list(MODELS) if a.models is None else [m.strip() for m in a.models.split(",")]
    if "B_emp_fold" not in models:
        models = ["B_emp_fold"] + models
    os.environ.setdefault("PYTHONWARNINGS", "ignore")
    Path(a.cache_dir).mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    cells = all_cells()
    grids = process_grids(F.N_DRAWS, a.workers, a.cache_dir)
    lbs, ivs, checks = [], [], {}
    for name in ("core", "extended"):
        lb, iv, ck = run_f5_set(name, grids, cells, models, a.n_jobs, a.cache_dir)
        lbs.append(lb); ivs.append(iv); checks.update(ck)
    lb, iv = pd.concat(lbs, ignore_index=True), pd.concat(ivs, ignore_index=True)
    _round(lb).to_csv(out / "pah_hybrid_leaderboard.csv", index=False, lineterminator="\n")
    _round(iv).to_csv(out / "pah_intervals.csv", index=False, lineterminator="\n")
    loso = pd.DataFrame()
    if not a.skip_loso:
        loso = run_loso(cells, models, a.n_jobs, a.cache_dir)
        _round(loso).to_csv(out / "pah_loso_state_diagnostic.csv", index=False, lineterminator="\n")
    write_summary(out / "pah_summary.txt", _round(lb), iv, _round(loso), checks)
    for k, v in checks.items():
        print(f"{k}: {v}")
    print(_round(lb)[["set", "rank_MAE", "model", "MAE", "bias", "diff_hi90", "folds_better", "cross_conformal_winkler",
                      "verdict"]].to_string(index=False))
    return lb


if __name__ == "__main__":
    main()
