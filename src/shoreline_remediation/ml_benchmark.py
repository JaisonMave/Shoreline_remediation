"""Zero-leakage nested grouped cross-validation, residual hybrids, convex shrinkage stacking and group-aware
conformal intervals for the V6 multi-model benchmark (docs/CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md, Workstream 4).

Research utilities only. Nothing in decision_pipeline, the model registry or the dashboard imports this module.

Leakage contract
----------------
* `run_outer_cv` fits every model on the outer-training rows only. Outer-test rows reach `Model.predict` with the
  target column removed.
* Everything a model learns is fitted inside `Model.fit` on the rows it is given and is exposed through
  `Model.artifacts()`, so tests can show it does not depend on outer-test rows. That covers scalers, spline knots,
  kernels and their hyperparameters, Nystroem landmarks, tuned penalties, quantile fits, out-of-fold residuals and
  convex weights.
* Tuning, out-of-fold (OOF) residuals for residual learners, and the convex weight use an inner `GroupKFold` over
  `TaskSpec.block_col` inside the training rows. A residual learner never sees in-sample residuals.
* Conformal offsets come from nested residuals of the training rows only:
  - `cross`: leave-one-`calib_col`-group-out when the training rows hold at least two such groups (for example
    the two training basins), otherwise an inner block `GroupKFold`;
  - `split`: one inner calibration share of training blocks (`GroupShuffleSplit`).
  The offsets use the finite-sample rank correction, per class when a class has at least `min_cal` calibration
  residuals, else the all-class offsets (the V5 Phase 0.2 rule).
* Exact Gaussian processes are only fitted on block aggregates and refuse more than `MAX_EXACT_GP_ROWS` rows, so
  no dense kernel over all 12,696 NAIP cells is ever built.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Mapping, Sequence

import numpy as np
import pandas as pd

MAX_EXACT_GP_ROWS = 2000
DEFAULT_SEED = 20261114
W_GRID = tuple(np.round(np.linspace(0.0, 1.0, 21), 2))


@dataclass(frozen=True)
class TaskSpec:
    """What a model may use. `block_col` defines the inner groups; `class_col` the conformal classes."""
    features: tuple[str, ...]
    target: str
    block_col: str
    class_col: str | None = None
    monotone: Mapping[str, int] = field(default_factory=dict)
    inner_splits: int = 5
    seed: int = DEFAULT_SEED


ModelFactory = Callable[[], "Model"]


# ---------------------------------------------------------------------------------------------------------------
# Splits

def grouped_folds(groups, k: int) -> list[tuple[np.ndarray, np.ndarray]]:
    """Deterministic grouped k-fold (no shuffling) with min(k, number of groups) folds; positional indices.

    Implements the unshuffled scikit-learn `GroupKFold` rule that produced every committed V6/V6.1 result: groups are
    ordered by size with NumPy's default `argsort`, the order is reversed, and each group goes to the currently lightest
    fold. scikit-learn 1.9 changed the tie order (`argsort(kind="stable")[::-1]`), which moves equal-sized groups between
    inner folds and changes tuned penalties and conformal offsets. The rule is coded here so the fold assignment no
    longer depends on the installed scikit-learn version."""
    g = np.asarray(groups)
    unique, group_idx = np.unique(g, return_inverse=True)
    n = len(unique)
    if n < 2:
        raise ValueError("grouped_folds needs at least two groups")
    k = min(k, n)
    sizes = np.bincount(group_idx)
    order = np.argsort(sizes)[::-1]
    load = np.zeros(k)
    group_to_fold = np.zeros(n, dtype=int)
    for gi in order:
        f = int(np.argmin(load))
        load[f] += sizes[gi]
        group_to_fold[gi] = f
    fold_of_row = group_to_fold[group_idx]
    rows = np.arange(len(g))
    return [(rows[fold_of_row != f], rows[fold_of_row == f]) for f in range(k)]


def leave_one_group_out(groups) -> list[tuple[np.ndarray, np.ndarray]]:
    g = np.asarray(groups)
    return [(np.flatnonzero(g != v), np.flatnonzero(g == v)) for v in sorted(pd.unique(g))]


def _strip(df: pd.DataFrame, spec: TaskSpec) -> pd.DataFrame:
    return df.drop(columns=[spec.target])


def oof_predictions(factory: ModelFactory, train: pd.DataFrame, spec: TaskSpec,
                    folds: Sequence[tuple[np.ndarray, np.ndarray]] | None = None) -> np.ndarray:
    """Out-of-fold predictions for every training row; each fold's model never sees that fold."""
    folds = folds if folds is not None else grouped_folds(train[spec.block_col], spec.inner_splits)
    out = np.full(len(train), np.nan)
    for tr, va in folds:
        out[va] = factory().fit(train.iloc[tr], spec).predict(_strip(train.iloc[va], spec))
    if np.isnan(out).any():
        raise RuntimeError("out-of-fold predictions left rows unpredicted")
    return out


TIE_DECIMALS = 12


def _tie_key(score: float) -> float:
    """Selection key for an inner-CV score. Scores equal to 12 decimals are ties, so the documented tie rule (smaller
    weight, earlier candidate) decides them instead of last-bit floating-point noise that varies across platforms and
    library versions. Real differences between candidates are many orders of magnitude larger."""
    return round(float(score), TIE_DECIMALS)


def select_by_inner_cv(candidates: Mapping, train: pd.DataFrame, spec: TaskSpec) -> tuple[object, dict]:
    """Pick the key of `candidates` (key -> factory) with the lowest inner grouped-CV MAE. Ties keep the first."""
    folds = grouped_folds(train[spec.block_col], spec.inner_splits)
    y = train[spec.target].to_numpy(float)
    scores = {k: float(np.mean(np.abs(oof_predictions(f, train, spec, folds) - y))) for k, f in candidates.items()}
    best = min(scores, key=lambda k: (_tie_key(scores[k]), list(candidates).index(k)))
    return best, scores


# ---------------------------------------------------------------------------------------------------------------
# Feature transforms (fitted on training rows only)

class Standardizer:
    def fit(self, X: np.ndarray) -> "Standardizer":
        X = np.asarray(X, float)
        self.mean_ = X.mean(axis=0)
        sd = X.std(axis=0)
        self.sd_ = np.where(sd > 0, sd, 1.0)
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        return (np.asarray(X, float) - self.mean_) / self.sd_


# ---------------------------------------------------------------------------------------------------------------
# Models

class Model:
    """fit(train_df, spec) -> self; predict(df without target) -> array. Fresh instance per fit."""
    native_interval = False

    def __init__(self, features: Sequence[str] | None = None):
        self.features_override = tuple(features) if features else None

    def feats(self, spec: TaskSpec) -> list[str]:
        return list(self.features_override or spec.features)

    def _X(self, df: pd.DataFrame) -> np.ndarray:
        return df[self.features_].to_numpy(float)

    def _setup(self, train: pd.DataFrame, spec: TaskSpec) -> tuple[np.ndarray, np.ndarray]:
        self.spec_ = spec
        self.features_ = self.feats(spec)
        return self._X(train), train[spec.target].to_numpy(float)

    def fit(self, train: pd.DataFrame, spec: TaskSpec) -> "Model":
        raise NotImplementedError

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        raise NotImplementedError

    def predict_interval(self, X: pd.DataFrame, alpha: float = 0.10) -> tuple[np.ndarray, np.ndarray]:
        raise NotImplementedError(f"{type(self).__name__} has no native interval")

    def artifacts(self) -> dict[str, np.ndarray]:
        return {}

    def describe(self) -> dict:
        """Tuned or learned settings worth reporting (no arrays)."""
        return {}


class MeanModel(Model):
    """M0: training-fold mean."""

    def fit(self, train, spec):
        _, y = self._setup(train, spec)
        self.mu_ = float(y.mean())
        return self

    def predict(self, X):
        return np.full(len(X), self.mu_)

    def artifacts(self):
        return {"mu": np.array([self.mu_])}


class OLSModel(Model):
    """OLS_M1: least squares on [1, features] (edge_loss_v1 / P2 M1 when features are the four exposure terms)."""

    def fit(self, train, spec):
        X, y = self._setup(train, spec)
        A = np.column_stack([np.ones(len(X)), X])
        self.beta_, *_ = np.linalg.lstsq(A, y, rcond=None)
        return self

    def predict(self, X):
        return np.column_stack([np.ones(len(X)), self._X(X)]) @ self.beta_

    def artifacts(self):
        return {"beta": self.beta_}


def _spline(spline: Mapping):
    from sklearn.preprocessing import SplineTransformer
    return SplineTransformer(n_knots=spline.get("n_knots", 5), degree=spline.get("degree", 3), knots="quantile",
                             extrapolation="constant", include_bias=False)


class _Basis:
    """Standardised features, or a B-spline basis (quantile knots, constant extrapolation) fitted on training rows.
    `spline["linear_idx"]` (optional) lists feature positions that enter standardised and linear instead of as splines
    (binary or few-valued columns)."""

    def __init__(self, spline: Mapping | None):
        self.spline = spline

    def fit(self, X):
        X = np.asarray(X, float)
        self.lin_ = tuple(self.spline.get("linear_idx", ())) if self.spline else ()
        self.spl_ = [i for i in range(X.shape[1]) if i not in self.lin_]
        if not self.spline:
            self.tf_ = Standardizer().fit(X)
        elif not self.lin_:
            self.tf_ = _spline(self.spline).fit(X)
        else:
            self.tf_ = _spline(self.spline).fit(X[:, self.spl_])
            self.lin_sc_ = Standardizer().fit(X[:, list(self.lin_)])
        return self

    def transform(self, X):
        if self.spline and self.lin_:
            X = np.asarray(X, float)
            return np.hstack([self.tf_.transform(X[:, self.spl_]), self.lin_sc_.transform(X[:, list(self.lin_)])])
        return self.tf_.transform(X)

    def artifacts(self) -> dict:
        if self.spline:
            out = {f"knots_{i}": b.t for i, b in enumerate(self.tf_.bsplines_)}
            if self.lin_:
                out.update(lin_scaler_mean=self.lin_sc_.mean_, lin_scaler_sd=self.lin_sc_.sd_)
            return out
        return {"scaler_mean": self.tf_.mean_, "scaler_sd": self.tf_.sd_}


class LinearModel(Model):
    """Ridge / Huber on standardised features or a spline basis; the penalty is tuned by inner grouped CV."""

    def __init__(self, kind: str = "ridge", spline: Mapping | None = None, grid: Sequence[float] | None = None,
                 param: float | None = None, features=None):
        super().__init__(features)
        self.kind, self.spline, self.grid, self.param = kind, spline, grid, param

    def _est(self, p: float):
        from sklearn.linear_model import HuberRegressor, Ridge
        if self.kind == "ridge":
            return Ridge(alpha=p)
        if self.kind == "huber":
            return HuberRegressor(epsilon=1.35, alpha=p, max_iter=2000)
        raise ValueError(self.kind)

    def fit(self, train, spec):
        X, y = self._setup(train, spec)
        self.inner_scores_ = {}
        p = self.param
        if p is None:
            grid = list(self.grid or [1.0])
            if len(grid) > 1:
                cands = {g: (lambda g=g: LinearModel(self.kind, self.spline, None, g, self.features_override))
                         for g in grid}
                p, self.inner_scores_ = select_by_inner_cv(cands, train, spec)
            else:
                p = grid[0]
        self.param_ = float(p)
        self.basis_ = _Basis(self.spline).fit(X)
        self.est_ = self._est(self.param_).fit(self.basis_.transform(X), y)
        return self

    def predict(self, X):
        return self.est_.predict(self.basis_.transform(self._X(X)))

    def artifacts(self):
        return {"param": np.array([self.param_]), "coef": np.r_[self.est_.intercept_, self.est_.coef_],
                **self.basis_.artifacts()}

    def describe(self):
        return {"penalty": self.param_}


class QuantileLinear(Model):
    """Linear or spline quantile regression (pinball loss; q=0.5 minimises absolute error). Optional q05/q95."""

    def __init__(self, spline: Mapping | None = None, alpha_grid: Sequence[float] = (0.0,), intervals: bool = False,
                 alpha: float | None = None, features=None):
        super().__init__(features)
        self.spline, self.alpha_grid, self.intervals, self.alpha = spline, tuple(alpha_grid), intervals, alpha
        self.native_interval = intervals

    @staticmethod
    def _qr(q: float, a: float):
        from sklearn.linear_model import QuantileRegressor
        return QuantileRegressor(quantile=q, alpha=a, solver="highs")

    def fit(self, train, spec):
        X, y = self._setup(train, spec)
        a = self.alpha
        self.inner_scores_ = {}
        if a is None:
            if len(self.alpha_grid) > 1:
                cands = {g: (lambda g=g: QuantileLinear(self.spline, (g,), False, g, self.features_override))
                         for g in self.alpha_grid}
                a, self.inner_scores_ = select_by_inner_cv(cands, train, spec)
            else:
                a = self.alpha_grid[0]
        self.alpha_ = float(a)
        self.basis_ = _Basis(self.spline).fit(X)
        Z = self.basis_.transform(X)
        qs = (0.05, 0.5, 0.95) if self.intervals else (0.5,)
        self.models_ = {q: self._qr(q, self.alpha_).fit(Z, y) for q in qs}
        return self

    def _q(self, X, q):
        return self.models_[q].predict(self.basis_.transform(self._X(X)))

    def predict(self, X):
        return self._q(X, 0.5)

    def predict_interval(self, X, alpha=0.10):
        if not self.intervals or not math.isclose(alpha, 0.10):
            raise NotImplementedError("native quantile interval is fitted at the 90% level only")
        lo, hi = self._q(X, 0.05), self._q(X, 0.95)
        return np.minimum(lo, hi), np.maximum(lo, hi)

    def artifacts(self):
        out = {"alpha": np.array([self.alpha_]), **self.basis_.artifacts()}
        for q, m in self.models_.items():
            out[f"coef_q{q}"] = np.r_[m.intercept_, m.coef_]
        return out

    def describe(self):
        return {"l1_alpha": self.alpha_}


def _monotone(spec: TaskSpec, feats: Sequence[str]) -> list[int]:
    return [int(spec.monotone.get(f, 0)) for f in feats]


TREE_PARAMS = dict(max_depth=3, min_samples_leaf=50, l2_regularization=1.0, learning_rate=0.05, max_iter=300)


class HGBRModel(Model):
    """HistGradientBoostingRegressor with L1 or pinball loss and the spec's monotone constraints."""

    def __init__(self, loss: str = "absolute_error", intervals: bool = False, monotone: bool = True, features=None,
                 **params):
        super().__init__(features)
        self.loss, self.intervals, self.monotone, self.params = loss, intervals, monotone, {**TREE_PARAMS, **params}
        self.native_interval = intervals

    def _one(self, spec, cst, q=None):
        from sklearn.ensemble import HistGradientBoostingRegressor
        kw = dict(loss="quantile", quantile=q) if q is not None else dict(loss=self.loss)
        return HistGradientBoostingRegressor(**kw, monotonic_cst=cst, early_stopping=False, random_state=spec.seed,
                                             **self.params)

    def fit(self, train, spec):
        X, y = self._setup(train, spec)
        self.cst_ = _monotone(spec, self.features_) if self.monotone else None
        if self.intervals:
            self.models_ = {q: self._one(spec, self.cst_, q).fit(X, y) for q in (0.05, 0.5, 0.95)}
        else:
            self.models_ = {0.5: self._one(spec, self.cst_).fit(X, y)}
        return self

    def predict(self, X):
        return self.models_[0.5].predict(self._X(X))

    def predict_interval(self, X, alpha=0.10):
        if not self.intervals or not math.isclose(alpha, 0.10):
            raise NotImplementedError("native quantile interval is fitted at the 90% level only")
        lo, hi = self.models_[0.05].predict(self._X(X)), self.models_[0.95].predict(self._X(X))
        return np.minimum(lo, hi), np.maximum(lo, hi)


XGB_PARAMS = dict(n_estimators=300, learning_rate=0.05, max_depth=3, min_child_weight=50, reg_lambda=1.0,
                  subsample=0.8, tree_method="hist", n_jobs=1)


class XGBModel(Model):
    """XGBRegressor with absolute-error or multi-quantile (0.05, 0.5, 0.95) loss and monotone constraints."""

    def __init__(self, intervals: bool = False, monotone: bool = True, features=None, **params):
        super().__init__(features)
        self.intervals, self.monotone, self.params = intervals, monotone, {**XGB_PARAMS, **params}
        self.native_interval = intervals

    def fit(self, train, spec):
        import xgboost as xgb
        X, y = self._setup(train, spec)
        cst = tuple(_monotone(spec, self.features_)) if self.monotone else None
        kw = (dict(objective="reg:quantileerror", quantile_alpha=np.array([0.05, 0.5, 0.95])) if self.intervals
              else dict(objective="reg:absoluteerror"))
        self.model_ = xgb.XGBRegressor(**kw, monotone_constraints=cst, random_state=spec.seed, **self.params).fit(X, y)
        return self

    def _raw(self, X):
        return np.asarray(self.model_.predict(self._X(X)), float)

    def predict(self, X):
        p = self._raw(X)
        return p[:, 1] if p.ndim == 2 else p

    def predict_interval(self, X, alpha=0.10):
        if not self.intervals or not math.isclose(alpha, 0.10):
            raise NotImplementedError("native quantile interval is fitted at the 90% level only")
        p = self._raw(X)
        return np.minimum(p[:, 0], p[:, 2]), np.maximum(p[:, 0], p[:, 2])


class ForestModel(Model):
    """Regularised RandomForest / ExtraTrees (squared-error splits; shallow, large leaves)."""

    def __init__(self, kind: str = "rf", features=None, **params):
        super().__init__(features)
        self.kind = kind
        self.params = {"n_estimators": 300, "max_depth": 6, "min_samples_leaf": 50, "n_jobs": 1,
                       "max_features": 0.5 if kind == "rf" else 1.0, **params}

    def fit(self, train, spec):
        from sklearn.ensemble import ExtraTreesRegressor, RandomForestRegressor
        X, y = self._setup(train, spec)
        cls = RandomForestRegressor if self.kind == "rf" else ExtraTreesRegressor
        self.model_ = cls(random_state=spec.seed, **self.params).fit(X, y)
        return self

    def predict(self, X):
        return self.model_.predict(self._X(X))


def _gp_kernel(p: int, nu: float):
    from sklearn.gaussian_process.kernels import ConstantKernel, Matern, WhiteKernel
    return (ConstantKernel(1.0, (1e-3, 1e3)) * Matern(length_scale=np.ones(p), length_scale_bounds=(1e-2, 1e3), nu=nu)
            + WhiteKernel(0.1, (1e-6, 1e1)))


class BlockGP(Model):
    """Exact GP on block aggregates: block-mean target against block-mean standardised features.

    Training blocks with fewer than `min_cells` cells are dropped. Prediction aggregates the rows to predict by block
    (features only) and maps each block's prediction back to its cells. The native interval adds the pooled training
    within-block cell variance to the GP predictive variance (block-level noise included), so it is cell-level.
    """
    native_interval = True

    def __init__(self, min_cells: int = 5, nu: float = 1.5, restarts: int = 2, features=None):
        super().__init__(features)
        self.min_cells, self.nu, self.restarts = min_cells, nu, restarts

    def _blocks(self, df: pd.DataFrame, y: np.ndarray | None = None):
        b = df[self.spec_.block_col].to_numpy()
        keys, inv, n = np.unique(b, return_inverse=True, return_counts=True)
        Z = self.scaler_.transform(self._X(df))
        Zb = np.zeros((len(keys), Z.shape[1]))
        np.add.at(Zb, inv, Z)
        Zb /= n[:, None]
        yb = None
        if y is not None:
            yb = np.bincount(inv, weights=y, minlength=len(keys)) / n
        return keys, inv, n, Zb, yb

    def fit(self, train, spec):
        from sklearn.gaussian_process import GaussianProcessRegressor
        X, y = self._setup(train, spec)
        self.scaler_ = Standardizer().fit(X)
        keys, inv, n, Zb, yb = self._blocks(train, y)
        keep = n >= self.min_cells
        if keep.sum() < 10:
            keep = n >= 1
        if keep.sum() > MAX_EXACT_GP_ROWS:
            raise ValueError(f"exact GP refused: {int(keep.sum())} rows > {MAX_EXACT_GP_ROWS}; aggregate further")
        dev = y - yb[inv]
        dof = max(len(y) - len(keys), 1)
        self.cell_var_ = float(np.sum(dev ** 2) / dof)
        self.Xb_, self.yb_, self.nb_ = Zb[keep], yb[keep], n[keep]
        self.gp_ = GaussianProcessRegressor(_gp_kernel(Zb.shape[1], self.nu), normalize_y=True,
                                            n_restarts_optimizer=self.restarts,
                                            random_state=spec.seed).fit(self.Xb_, self.yb_)
        return self

    def _predict(self, X, return_std=False):
        _, inv, _, Zb, _ = self._blocks(X)
        if return_std:
            m, s = self.gp_.predict(Zb, return_std=True)
            return m[inv], s[inv]
        return self.gp_.predict(Zb)[inv]

    def predict(self, X):
        return self._predict(X)

    def predict_interval(self, X, alpha=0.10):
        from scipy.stats import norm
        m, s = self._predict(X, return_std=True)
        half = norm.ppf(1 - alpha / 2) * np.sqrt(s ** 2 + self.cell_var_)
        return m - half, m + half

    def artifacts(self):
        return {"scaler_mean": self.scaler_.mean_, "scaler_sd": self.scaler_.sd_, "gp_X": self.Xb_, "gp_y": self.yb_,
                "kernel_theta": self.gp_.kernel_.theta, "cell_var": np.array([self.cell_var_])}

    def describe(self):
        return {"n_blocks": int(len(self.yb_)), "kernel": str(self.gp_.kernel_)}


class ExactGP(Model):
    """Exact GP on standardised row-level features (C * Matern(nu, ARD) + White, normalize_y). For small tasks only:
    refuses more than MAX_EXACT_GP_ROWS training rows. The native interval is mean +/- z * predictive sd, which
    includes the fitted white-noise level, so it is an interval for an observation."""
    native_interval = True

    def __init__(self, nu: float = 1.5, restarts: int = 2, features=None):
        super().__init__(features)
        self.nu, self.restarts = nu, restarts

    def fit(self, train, spec):
        from sklearn.gaussian_process import GaussianProcessRegressor
        X, y = self._setup(train, spec)
        if len(X) > MAX_EXACT_GP_ROWS:
            raise ValueError(f"exact GP refused: {len(X)} rows > {MAX_EXACT_GP_ROWS}")
        self.scaler_ = Standardizer().fit(X)
        self.X_, self.y_ = self.scaler_.transform(X), y
        self.gp_ = GaussianProcessRegressor(_gp_kernel(X.shape[1], self.nu), normalize_y=True,
                                            n_restarts_optimizer=self.restarts, random_state=spec.seed).fit(self.X_, y)
        return self

    def predict(self, X):
        return self.gp_.predict(self.scaler_.transform(self._X(X)))

    def predict_interval(self, X, alpha=0.10):
        from scipy.stats import norm
        m, s = self.gp_.predict(self.scaler_.transform(self._X(X)), return_std=True)
        half = norm.ppf(1 - alpha / 2) * s
        return m - half, m + half

    def artifacts(self):
        return {"scaler_mean": self.scaler_.mean_, "scaler_sd": self.scaler_.sd_, "gp_X": self.X_, "gp_y": self.y_,
                "kernel_theta": self.gp_.kernel_.theta}

    def describe(self):
        return {"n_rows": int(len(self.y_)), "kernel": str(self.gp_.kernel_)}


class NystroemGP(Model):
    """Sparse GP-mean approximation: RBF Nystroem features (landmarks from training rows, median-heuristic length
    scale) + ridge, i.e. approximate kernel ridge / GP posterior mean. Ridge penalty tuned by inner grouped CV."""

    def __init__(self, n_components: int = 400, alphas: Sequence[float] = (0.1, 1.0, 10.0, 100.0),
                 alpha: float | None = None, features=None):
        super().__init__(features)
        self.n_components, self.alphas, self.alpha = n_components, tuple(alphas), alpha

    def fit(self, train, spec):
        from scipy.spatial.distance import pdist
        from sklearn.kernel_approximation import Nystroem
        from sklearn.linear_model import Ridge
        X, y = self._setup(train, spec)
        a = self.alpha
        self.inner_scores_ = {}
        if a is None:
            cands = {g: (lambda g=g: NystroemGP(self.n_components, (g,), g, self.features_override))
                     for g in self.alphas}
            a, self.inner_scores_ = select_by_inner_cv(cands, train, spec)
        self.alpha_ = float(a)
        self.scaler_ = Standardizer().fit(X)
        Z = self.scaler_.transform(X)
        rng = np.random.default_rng(spec.seed)
        sub = Z[np.sort(rng.permutation(len(Z))[:1000])]
        med = float(np.median(pdist(sub))) or 1.0
        self.gamma_ = 1.0 / (2.0 * med ** 2)
        self.ny_ = Nystroem(kernel="rbf", gamma=self.gamma_, n_components=min(self.n_components, len(Z)),
                            random_state=spec.seed).fit(Z)
        self.ridge_ = Ridge(alpha=self.alpha_).fit(self.ny_.transform(Z), y)
        return self

    def predict(self, X):
        return self.ridge_.predict(self.ny_.transform(self.scaler_.transform(self._X(X))))

    def artifacts(self):
        return {"scaler_mean": self.scaler_.mean_, "scaler_sd": self.scaler_.sd_, "gamma": np.array([self.gamma_]),
                "landmarks": self.ny_.components_, "alpha": np.array([self.alpha_]),
                "coef": np.r_[self.ridge_.intercept_, self.ridge_.coef_]}

    def describe(self):
        return {"ridge_alpha": self.alpha_, "gamma": self.gamma_, "n_components": int(self.ny_.components_.shape[0])}


class ResidualHybrid(Model):
    """base + residual learner, the residual learner trained only on inner out-of-fold base residuals.
    With `native_from_residual=True` the native interval is base + the residual learner's native interval."""

    def __init__(self, base: ModelFactory, residual: ModelFactory, native_from_residual: bool = False):
        super().__init__(None)
        self.base, self.residual = base, residual
        self.native_interval = bool(native_from_residual)

    def predict_interval(self, X, alpha=0.10):
        if not self.native_interval:
            raise NotImplementedError("ResidualHybrid native interval not enabled")
        b = self.base_.predict(X)
        lo, hi = self.resid_.predict_interval(X, alpha)
        return b + lo, b + hi

    def fit(self, train, spec):
        self.spec_ = spec
        y = train[spec.target].to_numpy(float)
        self.oof_base_ = oof_predictions(self.base, train, spec)
        self.oof_resid_ = y - self.oof_base_
        self.base_ = self.base().fit(train, spec)
        self.resid_ = self.residual().fit(train.assign(**{spec.target: self.oof_resid_}), spec)
        return self

    def predict(self, X):
        return self.base_.predict(X) + self.resid_.predict(X)

    def artifacts(self):
        out = {"oof_resid": self.oof_resid_}
        out.update({f"base.{k}": v for k, v in self.base_.artifacts().items()})
        out.update({f"resid.{k}": v for k, v in self.resid_.artifacts().items()})
        return out

    def describe(self):
        return {**{f"base.{k}": v for k, v in self.base_.describe().items()},
                **{f"resid.{k}": v for k, v in self.resid_.describe().items()}}


class ConvexStack(Model):
    """(1 - w) * base + w * candidate. The candidate and w in [0, 1] minimise inner grouped-CV MAE of the OOF
    combination; ties keep the smaller w, then the earlier candidate. w = 0 returns the base model alone."""

    def __init__(self, base: ModelFactory, candidates: Mapping[str, ModelFactory], w_grid: Sequence[float] = W_GRID):
        super().__init__(None)
        self.base, self.candidates, self.w_grid = base, dict(candidates), tuple(float(w) for w in w_grid)

    def fit(self, train, spec):
        self.spec_ = spec
        y = train[spec.target].to_numpy(float)
        folds = grouped_folds(train[spec.block_col], spec.inner_splits)
        self.oof_base_ = oof_predictions(self.base, train, spec, folds)
        self.oof_cand_ = {k: oof_predictions(f, train, spec, folds) for k, f in self.candidates.items()}
        rows = []
        for ci, (k, p) in enumerate(self.oof_cand_.items()):
            for w in self.w_grid:
                rows.append((float(np.mean(np.abs((1 - w) * self.oof_base_ + w * p - y))), w, ci, k))
        rows.sort(key=lambda r: (_tie_key(r[0]), r[1], r[2]))
        self.inner_mae_, self.w_, ci, self.choice_ = rows[0]
        self.choice_index_ = ci
        self.inner_table_ = rows
        self.base_ = self.base().fit(train, spec)
        self.cand_ = self.candidates[self.choice_]().fit(train, spec) if self.w_ > 0 else None
        return self

    def predict(self, X):
        p = self.base_.predict(X)
        if self.cand_ is None:
            return p
        return (1 - self.w_) * p + self.w_ * self.cand_.predict(X)

    def artifacts(self):
        out = {"w": np.array([self.w_]), "choice": np.array([self.choice_index_]), "oof_base": self.oof_base_,
               "inner_mae": np.array([self.inner_mae_])}
        out.update({f"oof_cand.{k}": v for k, v in self.oof_cand_.items()})
        return out

    def describe(self):
        return {"w": self.w_, "candidate": self.choice_, "inner_mae": self.inner_mae_}


# ---------------------------------------------------------------------------------------------------------------
# Conformal calibration

def conformal_offsets(resid, alpha: float = 0.10) -> tuple[float, float]:
    """Split-conformal residual offsets with the finite-sample rank correction, alpha/2 in each tail."""
    r = np.sort(np.asarray(resid, float))
    n = len(r)
    k_lo = math.floor((alpha / 2) * (n + 1))
    k_hi = math.ceil((1 - alpha / 2) * (n + 1))
    lo = -np.inf if k_lo < 1 else float(r[k_lo - 1])
    hi = np.inf if k_hi > n else float(r[k_hi - 1])
    return lo, hi


def class_offsets(resid, classes, levels: Sequence[str] | None = None, min_cal: int = 100,
                  alpha: float = 0.10) -> dict:
    """{class: (lo, hi, n_cal, fallback)} plus '__all__'. Classes with < min_cal residuals use the all-class offsets."""
    resid = np.asarray(resid, float)
    lo_all, hi_all = conformal_offsets(resid, alpha)
    out = {"__all__": (lo_all, hi_all, int(len(resid)), False)}
    if classes is None:
        return out
    classes = np.asarray(classes)
    for c in (levels if levels is not None else sorted(pd.unique(classes))):
        r = resid[classes == c]
        out[c] = (*conformal_offsets(r, alpha), int(len(r)), False) if len(r) >= min_cal else \
            (lo_all, hi_all, int(len(r)), True)
    return out


def apply_offsets(pred, classes, offsets: Mapping) -> tuple[np.ndarray, np.ndarray]:
    pred = np.asarray(pred, float)
    keys = np.full(len(pred), "__all__", dtype=object) if classes is None else np.asarray(classes, dtype=object)
    keys = np.array([k if k in offsets else "__all__" for k in keys], dtype=object)
    lo = np.array([offsets[k][0] for k in keys]); hi = np.array([offsets[k][1] for k in keys])
    return pred + lo, pred + hi


def nested_residuals(factory: ModelFactory, train: pd.DataFrame, spec: TaskSpec, scheme: str = "cross",
                     calib_col: str | None = None, split_frac: float = 0.25) -> tuple[np.ndarray, np.ndarray, str]:
    """Residuals of training rows predicted by models that never saw them. Returns (resid, row positions, label)."""
    y = train[spec.target].to_numpy(float)
    if scheme == "cross":
        if calib_col and train[calib_col].nunique() >= 2:
            folds, label = leave_one_group_out(train[calib_col]), f"cross:leave-one-{calib_col}-out"
        else:
            folds, label = grouped_folds(train[spec.block_col], spec.inner_splits), f"cross:{spec.block_col}-groupkfold"
    elif scheme == "split":
        from sklearn.model_selection import GroupShuffleSplit
        tr, va = next(GroupShuffleSplit(n_splits=1, test_size=split_frac, random_state=spec.seed)
                      .split(np.zeros(len(train)), groups=train[spec.block_col].to_numpy()))
        folds, label = [(tr, va)], f"split:{spec.block_col}-{split_frac:g}"
    else:
        raise ValueError(scheme)
    resid, pos = [], []
    for tr, va in folds:
        p = factory().fit(train.iloc[tr], spec).predict(_strip(train.iloc[va], spec))
        resid.append(y[va] - p); pos.append(va)
    pos = np.concatenate(pos)
    order = np.argsort(pos, kind="stable")
    return np.concatenate(resid)[order], pos[order], label


# ---------------------------------------------------------------------------------------------------------------
# Outer cross-validation

@dataclass
class FoldResult:
    model: str
    fold: object
    test_index: np.ndarray
    pred: np.ndarray
    native_lo: np.ndarray | None
    native_hi: np.ndarray | None
    conformal: dict          # scheme -> {"lo", "hi", "offsets", "label", "resid"}
    artifacts: dict
    info: dict = field(default_factory=dict)


def _fit_fold(df, spec, name, factory, fold_col, fold, conformal_schemes, calib_col, alpha, min_cal, class_levels,
              keep_artifacts) -> FoldResult:
    train = df[df[fold_col] != fold]
    test = df[df[fold_col] == fold]
    test_X = _strip(test, spec)
    m = factory().fit(train, spec)
    pred = np.asarray(m.predict(test_X), float)
    nlo = nhi = None
    if getattr(m, "native_interval", False):
        nlo, nhi = m.predict_interval(test_X, alpha)
    conf = {}
    cls_test = test[spec.class_col].to_numpy() if spec.class_col else None
    for scheme in conformal_schemes:
        r, pos, label = nested_residuals(factory, train, spec, scheme, calib_col)
        cls = train[spec.class_col].to_numpy()[pos] if spec.class_col else None
        offs = class_offsets(r, cls, class_levels, min_cal, alpha)
        lo, hi = apply_offsets(pred, cls_test, offs)
        conf[scheme] = {"lo": lo, "hi": hi, "offsets": offs, "label": label,
                        "resid": r if keep_artifacts else None}
    arts = {}
    if keep_artifacts:
        arts = dict(m.artifacts())
        arts["train_fingerprint"] = np.asarray(m.predict(_strip(train, spec)), float)
    return FoldResult(name, fold, test.index.to_numpy(), pred, nlo, nhi, conf, arts, m.describe())


def run_outer_cv(df: pd.DataFrame, spec: TaskSpec, factories: Mapping[str, ModelFactory], fold_col: str, *,
                 folds: Sequence | None = None, conformal_schemes: Sequence[str] = ("cross",),
                 calib_col: str | None = None, alpha: float = 0.10, min_cal: int = 100,
                 class_levels: Sequence[str] | None = None, n_jobs: int = 1,
                 keep_artifacts: bool = False) -> list[FoldResult]:
    """Fit every model on each outer fold's training rows and predict its held-out rows (target removed).
    `df` must have a unique index. Results are ordered by (fold, model) as given, whatever n_jobs is."""
    if not df.index.is_unique:
        raise ValueError("df index must be unique")
    folds = list(folds) if folds is not None else sorted(pd.unique(df[fold_col]))
    jobs = [(name, f, fold) for fold in folds for name, f in factories.items()]
    args = (conformal_schemes, calib_col, alpha, min_cal, class_levels, keep_artifacts)
    if n_jobs == 1:
        return [_fit_fold(df, spec, n, f, fold_col, fold, *args) for n, f, fold in jobs]
    from joblib import Parallel, delayed
    return list(Parallel(n_jobs=n_jobs, backend="loky")(
        delayed(_fit_fold)(df, spec, n, f, fold_col, fold, *args) for n, f, fold in jobs))


def collect_predictions(results: Sequence[FoldResult], df: pd.DataFrame, spec: TaskSpec) -> pd.DataFrame:
    """Long table: one row per (model, held-out row) with prediction, native and conformal intervals."""
    parts = []
    for r in results:
        t = pd.DataFrame({"row": r.test_index, "model": r.model, "fold": r.fold, "pred": r.pred})
        t["native_lo"] = r.native_lo if r.native_lo is not None else np.nan
        t["native_hi"] = r.native_hi if r.native_hi is not None else np.nan
        for s, c in r.conformal.items():
            t[f"{s}_lo"], t[f"{s}_hi"] = c["lo"], c["hi"]
        parts.append(t)
    out = pd.concat(parts, ignore_index=True)
    keep = [spec.target] + ([spec.class_col] if spec.class_col else [])
    return out.merge(df[keep], left_on="row", right_index=True, how="left")


# ---------------------------------------------------------------------------------------------------------------
# Scoring

def point_metrics(y, p, heavy=None) -> dict:
    y, p = np.asarray(y, float), np.asarray(p, float)
    e = p - y
    out = {"n": int(len(y)), "MAE": float(np.mean(np.abs(e))), "RMSE": float(np.sqrt(np.mean(e ** 2))),
           "median_AE": float(np.median(np.abs(e))), "bias": float(np.mean(e))}
    if heavy is not None:
        h = np.asarray(heavy, bool)
        out.update({"n_heavy": int(h.sum()), "heavy_MAE": float(np.mean(np.abs(e[h]))) if h.any() else np.nan,
                    "heavy_bias": float(np.mean(e[h])) if h.any() else np.nan})
    return out


def winkler(lo, hi, y, alpha: float = 0.10) -> np.ndarray:
    lo, hi, y = (np.asarray(v, float) for v in (lo, hi, y))
    return (hi - lo) + (2 / alpha) * np.clip(lo - y, 0, None) + (2 / alpha) * np.clip(y - hi, 0, None)


def interval_metrics(y, lo, hi, alpha: float = 0.10) -> dict:
    y, lo, hi = (np.asarray(v, float) for v in (y, lo, hi))
    return {"n": int(len(y)), "coverage": float(np.mean((lo <= y) & (y <= hi))),
            "mean_width": float(np.mean(hi - lo)), "winkler": float(np.mean(winkler(lo, hi, y, alpha)))}


def group_coverage(frame: pd.DataFrame, y: str, lo: str, hi: str, by: Sequence[str], min_n: int = 100,
                   band: tuple[float, float] = (0.80, 0.97), alpha: float = 0.10) -> pd.DataFrame:
    rows = []
    for key, g in frame.groupby(list(by), sort=True):
        key = key if isinstance(key, tuple) else (key,)
        m = interval_metrics(g[y], g[lo], g[hi], alpha)
        rows.append({**dict(zip(by, key)), **m, "gated_group": m["n"] >= min_n,
                     "in_band": bool(band[0] <= m["coverage"] <= band[1])})
    return pd.DataFrame(rows)


def block_bootstrap_mae_diff(abs_err_a, abs_err_b, strata, blocks, n_boot: int = 2000,
                             seed: int = DEFAULT_SEED) -> tuple[float, float, float]:
    """MAE(a) - MAE(b) with a 90% interval from resampling whole blocks within each stratum (paired)."""
    d = pd.DataFrame({"s": np.asarray(strata), "b": np.asarray(blocks),
                      "a": np.asarray(abs_err_a, float), "r": np.asarray(abs_err_b, float)})
    g = d.groupby(["s", "b"], sort=True).agg(a=("a", "sum"), r=("r", "sum"), n=("a", "size")).reset_index()
    rng = np.random.default_rng(seed)
    parts = [x[["a", "r", "n"]].to_numpy(float) for _, x in g.groupby("s", sort=True)]
    tot = np.zeros((n_boot, 3))
    for p in parts:
        idx = rng.integers(0, len(p), (n_boot, len(p)))
        tot += p[idx].sum(axis=1)
    diffs = (tot[:, 0] - tot[:, 1]) / tot[:, 2]
    point = float((d.a.sum() - d.r.sum()) / len(d))
    return point, float(np.percentile(diffs, 5)), float(np.percentile(diffs, 95))
