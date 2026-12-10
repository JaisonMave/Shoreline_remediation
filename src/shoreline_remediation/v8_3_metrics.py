"""Standardised regression validation engine (V8.3).

One definition of every regression metric, used by all validation reports.

Definitions (all moments are *population* moments, i.e. divide by sum of weights)
-------------------------------------------------------------------------------
* ``r2``  = 1 - SSE/SST, the *predictive* R^2 on the evaluated set, where
  SSE = sum w (obs - pred)^2 and SST = sum w (obs - weighted mean of obs)^2.
  The mean is that of the **evaluated observations** (not the training mean).
  It is NOT the squared correlation; it is negative when the predictions are
  worse than predicting the evaluated-set mean, and negative values are kept.
  If SST is zero (constant target, within 1e-12 relative) ``r2`` is None and
  ``r2_status`` = "undefined_constant_target".
* ``rmse`` = sqrt(weighted mean squared error); ``mae`` = weighted mean |e|;
  ``medae`` = (weighted) median |e| (midpoint convention at exact half weight,
  so unit weights reproduce ``numpy.median``).
* ``bias`` = weighted mean(pred - obs). Positive = over-prediction.
  (The prediction export's ``residual`` column is the opposite sign:
  observed - predicted.)
* ``nrmse_sd`` = RMSE / SD(obs); ``nrmse_range`` = RMSE / (max - min); None when
  the denominator is 0. ``obs_sd`` is the population (weighted) SD.
* ``pearson_r`` (None if either input is constant) and ``lin_ccc`` (Lin's
  concordance: 2 cov / (var_o + var_p + (mean_o - mean_p)^2)).
* ``n_eff_weight`` = Kish effective sample size (sum w)^2 / sum w^2.
* Skill vs a baseline: ``skill_rmse`` = 1 - RMSE/RMSE_base, ``skill_mse`` =
  1 - MSE/MSE_base, ``skill_mae`` = 1 - MAE/MAE_base (1 = perfect, 0 = same as
  baseline, negative = worse). Evaluated on rows where the baseline is finite.
* Intervals: ``coverage``, ``mean_width`` and ``winkler`` (interval score at
  level 1 - alpha: width + (2/alpha)(lower - y) if y < lower +
  (2/alpha)(y - upper) if y > upper; smaller is better). Evaluated on rows with
  finite bounds. These describe an interval's empirical behaviour only; the
  interval method and validation status must be stated separately.

Weights: when given, every moment, the SST mean, medians and Kish n use them.
Pairs with NaN obs, pred or weight are dropped and counted in
``n_dropped_missing``.

Training-set or random-CV metrics are DIAGNOSTICS ONLY. Scientific validation
requires whole-group hold-outs (basin / station / state) with all fitting done
inside training folds; this module only computes metrics and cannot establish
independence of the supplied predictions.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd

_REL_TOL = 1e-12

PREDICTION_EXPORT_COLUMNS = [
    "observation_id", "model_id", "model_version", "pillar", "target", "units",
    "transform", "observed", "predicted", "baseline",
    "residual",  # observed - predicted (opposite sign to metric ``bias``)
    "lower", "upper", "interval_method", "fold",
    "protocol",  # e.g. "leave_one_basin_out"
    "group_type", "group_id", "study", "station", "basin", "spill",
    "oiling_severity", "lat", "lon", "time", "provenance",
]
_REQUIRED_EXPORT = ["observation_id", "model_id", "target", "observed",
                    "predicted", "fold", "protocol"]
_NOT_NULL_EXPORT = ["observation_id", "model_id", "target", "fold", "protocol"]


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _as_float(x, name):
    try:
        return np.asarray(x, dtype=float).ravel()
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be numeric: {exc}") from exc


def _wmedian(x, w):
    """Weighted median, midpoint convention (matches np.median for unit w)."""
    keep = w > 0
    x, w = x[keep], w[keep]
    order = np.argsort(x, kind="mergesort")
    x, w = x[order], w[order]
    cw = np.cumsum(w)
    half = cw[-1] / 2.0
    i = int(np.searchsorted(cw, half, side="left"))
    if math.isclose(cw[i], half, rel_tol=1e-12, abs_tol=0.0) and i + 1 < len(x):
        return float((x[i] + x[i + 1]) / 2.0)
    return float(x[i])


def _wmean(x, w):
    return float(np.sum(w * x) / np.sum(w))


def _round_or_none(v):
    return None if v is None else float(v)


def _core(y, p, w):
    e = p - y
    mse = _wmean(e * e, w)
    mae = _wmean(np.abs(e), w)
    return mse, mae


def regression_metrics(obs, pred, *, baseline=None, weights=None, lower=None,
                       upper=None, alpha=0.10, units="", transform="none",
                       target=""):
    """Standard regression metrics; see module docstring for definitions."""
    y = _as_float(obs, "obs")
    p = _as_float(pred, "pred")
    n0 = len(y)
    if len(p) != n0:
        raise ValueError(f"length mismatch: obs={n0}, pred={len(p)}")

    def _opt(a, name):
        if a is None:
            return None
        arr = _as_float(a, name)
        if len(arr) != n0:
            raise ValueError(f"length mismatch: obs={n0}, {name}={len(arr)}")
        return arr

    b = _opt(baseline, "baseline")
    w = _opt(weights, "weights")
    lo = _opt(lower, "lower")
    up = _opt(upper, "upper")
    if (lo is None) != (up is None):
        raise ValueError("lower and upper must be supplied together")
    if w is not None and np.any(w[~np.isnan(w)] < 0):
        raise ValueError("weights must be non-negative")
    if not (0 < alpha < 1):
        raise ValueError("alpha must be in (0, 1)")

    ok = ~(np.isnan(y) | np.isnan(p))
    if w is not None:
        ok &= ~np.isnan(w)
    n_dropped = int(n0 - ok.sum())
    if not ok.any():
        raise ValueError("no valid (obs, pred) pairs after dropping missing values")
    y, p = y[ok], p[ok]
    w = np.ones(len(y)) if w is None else w[ok]
    weighted = weights is not None
    if w.sum() <= 0:
        raise ValueError("weights sum to zero")
    b = None if b is None else b[ok]
    lo = None if lo is None else lo[ok]
    up = None if up is None else up[ok]

    sw = w.sum()
    mse, mae = _core(y, p, w)
    rmse = math.sqrt(mse)
    ybar = _wmean(y, w)
    pbar = _wmean(p, w)
    sst = float(np.sum(w * (y - ybar) ** 2))
    sse = float(np.sum(w * (y - p) ** 2))
    var_o = sst / sw
    scale2 = _wmean(y * y, w)
    constant = (var_o <= 0.0) or (math.sqrt(var_o) <= _REL_TOL * max(abs(ybar), math.sqrt(scale2), 1e-300))
    if constant:
        r2, r2_status = None, "undefined_constant_target"
    else:
        r2, r2_status = 1.0 - sse / sst, "ok"
    obs_sd = math.sqrt(var_o)
    rng = float(y.max() - y.min())

    var_p = _wmean((p - pbar) ** 2, w)
    cov = _wmean((y - ybar) * (p - pbar), w)
    pearson = None
    if not constant and var_p > 0 and math.sqrt(var_p) > _REL_TOL * max(abs(pbar), 1e-300):
        pearson = float(np.clip(cov / math.sqrt(var_o * var_p), -1.0, 1.0))
    denom_ccc = var_o + var_p + (ybar - pbar) ** 2
    ccc = float(2 * cov / denom_ccc) if denom_ccc > 0 else None

    absr = np.abs(p - y)
    medae = _wmedian(absr, w) if weighted else float(np.median(absr))

    out: dict[str, Any] = {
        "n": int(len(y)),
        "n_dropped_missing": n_dropped,
        "n_eff_weight": float(sw ** 2 / np.sum(w ** 2)),
        "weighting": "weighted" if weighted else "unweighted",
        "r2": r2, "r2_status": r2_status,
        "rmse": rmse, "mae": mae, "medae": medae,
        "bias": _wmean(p - y, w),
        "nrmse_sd": rmse / obs_sd if obs_sd > 0 else None,
        "nrmse_range": rmse / rng if rng > 0 else None,
        "pearson_r": pearson, "lin_ccc": ccc,
        "obs_mean": ybar, "obs_sd": obs_sd,
        "units": units, "transform": transform, "target": target,
    }

    if b is not None:
        bk = ~np.isnan(b)
        out["n_baseline"] = int(bk.sum())
        if bk.any():
            bmse, bmae = _core(y[bk], b[bk], w[bk])
            mmse, mmae = _core(y[bk], p[bk], w[bk])
            out["baseline_rmse"] = math.sqrt(bmse)
            out["baseline_mae"] = bmae
            out["skill_rmse"] = 1 - math.sqrt(mmse) / math.sqrt(bmse) if bmse > 0 else None
            out["skill_mse"] = 1 - mmse / bmse if bmse > 0 else None
            out["skill_mae"] = 1 - mmae / bmae if bmae > 0 else None
        else:
            for k in ("baseline_rmse", "baseline_mae", "skill_rmse", "skill_mse", "skill_mae"):
                out[k] = None

    if lo is not None:
        ik = np.isfinite(lo) & np.isfinite(up)
        if np.any(lo[ik] > up[ik]):
            raise ValueError("lower bound exceeds upper bound")
        out["nominal"] = 1 - alpha
        out["n_interval"] = int(ik.sum())
        if ik.any():
            yy, l_, u_, ww = y[ik], lo[ik], up[ik], w[ik]
            width = u_ - l_
            pen = (2 / alpha) * (np.maximum(l_ - yy, 0) + np.maximum(yy - u_, 0))
            out["coverage"] = _wmean(((yy >= l_) & (yy <= u_)).astype(float), ww)
            out["mean_width"] = _wmean(width, ww)
            out["winkler"] = _wmean(width + pen, ww)
        else:
            out["coverage"] = out["mean_width"] = out["winkler"] = None
    return out


# --------------------------------------------------------------------------
# grouped metrics
# --------------------------------------------------------------------------
_COLKW = ("baseline", "weights", "lower", "upper")


def _resolve(df, kw):
    """Turn column-name kwargs (baseline/weights/lower/upper) into arrays."""
    kw = dict(kw)
    for k in _COLKW:
        v = kw.get(k)
        if isinstance(v, str):
            if v not in df.columns:
                raise KeyError(f"column {v!r} (for {k}) not in DataFrame")
            kw[k] = df[v].to_numpy(dtype=float)
    return kw


def _sub(df, kw, idx):
    """Subset resolved kwargs to positional index ``idx``."""
    return {k: (v[idx] if k in _COLKW and v is not None else v) for k, v in kw.items()}


def group_metrics(df, obs, pred, group, **kw):
    """regression_metrics per group. baseline/weights/lower/upper are column names."""
    kw = _resolve(df, kw)
    rows = []
    gcodes = df[group]
    for g in sorted(gcodes.dropna().unique(), key=lambda v: (str(type(v)), v)):
        idx = np.flatnonzero((gcodes == g).to_numpy())
        try:
            m = regression_metrics(df[obs].to_numpy()[idx], df[pred].to_numpy()[idx],
                                   **_sub(df, kw, idx))
        except ValueError as exc:
            m = {"n": 0, "error": str(exc)}
        rows.append({group: g, **m})
    return pd.DataFrame(rows)


def group_weighted(df, obs, pred, group, **kw):
    """Metrics with equal total weight per group (weight = 1/n_group).

    n_group counts rows with valid obs and pred. Any ``weights`` argument is
    rejected: the weights are defined by the grouping.
    """
    if kw.get("weights") is not None:
        raise ValueError("group_weighted constructs its own weights; do not pass weights")
    kw.pop("weights", None)
    kw = _resolve(df, kw)
    y = pd.to_numeric(df[obs], errors="coerce")
    p = pd.to_numeric(df[pred], errors="coerce")
    valid = y.notna() & p.notna() & df[group].notna()
    n_g = valid.groupby(df[group]).transform("sum")
    w = np.where(valid, 1.0 / n_g.where(n_g > 0, 1).to_numpy(dtype=float), 0.0)
    m = regression_metrics(df[obs].to_numpy(), df[pred].to_numpy(),
                           weights=np.where(df[group].notna(), w, np.nan), **kw)
    m["weighting"] = f"equal_per_group({group})"
    m["n_groups"] = int(df.loc[valid, group].nunique())
    return m


# --------------------------------------------------------------------------
# bootstrap
# --------------------------------------------------------------------------
def _metric_val(m, metric):
    if metric not in m:
        raise KeyError(f"metric {metric!r} not produced (check baseline/interval args)")
    v = m[metric]
    return np.nan if v is None else float(v)


def _resample_indices(df, group, n_boot, seed):
    rng = np.random.default_rng(seed)
    n = len(df)
    if group is None:
        for _ in range(n_boot):
            yield rng.integers(0, n, n)
    else:
        codes = df[group]
        keep = codes.notna().to_numpy()
        members = [np.flatnonzero(((codes == g).to_numpy()) & keep)
                   for g in sorted(codes.dropna().unique(), key=lambda v: (str(type(v)), v))]
        ng = len(members)
        for _ in range(n_boot):
            pick = rng.integers(0, ng, ng)
            yield np.concatenate([members[i] for i in pick])


def _ci(draws, level):
    draws = np.asarray(draws, float)
    draws = draws[~np.isnan(draws)]
    if len(draws) == 0:
        return (None, None)
    a = (1 - level) / 2
    return (float(np.quantile(draws, a)), float(np.quantile(draws, 1 - a)))


def bootstrap_ci(df, obs, pred, metric="r2", group=None, n_boot=2000, seed=0,
                 level=0.90, baseline=None):
    """Percentile bootstrap CI -> (lo, hi, point).

    Cluster bootstrap (resample whole groups) if ``group`` is given, else row
    bootstrap. ``baseline`` is a column name (needed for skill_* metrics).
    Replicates where the metric is undefined are discarded.
    """
    df = df.reset_index(drop=True)
    y, p = df[obs].to_numpy(float), df[pred].to_numpy(float)
    b = None if baseline is None else df[baseline].to_numpy(float)

    def f(idx):
        return _metric_val(regression_metrics(
            y[idx], p[idx], baseline=None if b is None else b[idx]), metric)

    point = f(np.arange(len(df)))
    draws = [f(idx) for idx in _resample_indices(df, group, n_boot, seed)]
    lo, hi = _ci(draws, level)
    return lo, hi, (None if np.isnan(point) else point)


def paired_diff_ci(df, obs, pred_a, pred_b, metric="r2", group=None,
                   n_boot=2000, seed=0, level=0.90, baseline=None):
    """CI for metric(pred_a) - metric(pred_b) on the same resamples -> (lo, hi, point)."""
    df = df.reset_index(drop=True)
    y = df[obs].to_numpy(float)
    pa, pb = df[pred_a].to_numpy(float), df[pred_b].to_numpy(float)
    b = None if baseline is None else df[baseline].to_numpy(float)

    def f(idx):
        bb = None if b is None else b[idx]
        return (_metric_val(regression_metrics(y[idx], pa[idx], baseline=bb), metric)
                - _metric_val(regression_metrics(y[idx], pb[idx], baseline=bb), metric))

    point = f(np.arange(len(df)))
    draws = [f(idx) for idx in _resample_indices(df, group, n_boot, seed)]
    lo, hi = _ci(draws, level)
    return lo, hi, (None if np.isnan(point) else point)


# --------------------------------------------------------------------------
# log-scale helpers
# --------------------------------------------------------------------------
def duan_smearing(log_residuals, base="e"):
    """Duan (1983) smearing factor mean(base**residual); residuals = obs_log - pred_log
    from the TRAINING fit (never from the evaluation set)."""
    r = _as_float(log_residuals, "log_residuals")
    return float(np.mean(np.exp(r) if base == "e" else 10.0 ** r))


def back_transform_log(values, base="e", offset=0.0, smearing=None):
    """Back-transform log values: ``base**values * smearing - offset``.

    ``offset`` is the constant added before taking the log (y_log = log(y + offset)).
    ``smearing`` is an optional multiplicative retransformation-bias factor
    (e.g. :func:`duan_smearing`). With ``smearing=None`` (factor 1) the result
    estimates the conditional MEDIAN on the original scale, not the mean;
    exp(mean log) is biased low for the mean.
    """
    if base not in ("e", "10"):
        raise ValueError("base must be 'e' or '10'")
    if smearing is not None and not (np.isfinite(smearing) and smearing > 0):
        raise ValueError("smearing must be a positive finite number")
    v = _as_float(values, "values")
    out = (np.exp(v) if base == "e" else 10.0 ** v) * (1.0 if smearing is None else smearing)
    return out - offset


def log_change_metrics(obs_log, pred_log, initial_log, **kw):
    """Metrics on the absolute log scale and on change from the measured initial log.

    ``change`` uses obs - initial vs pred - initial. RMSE/MAE/bias are identical
    to the absolute scale (the initial value cancels in the error), but R^2
    differs because SST is about the mean of the observed change. baseline,
    lower and upper (log scale) are shifted by the initial value for the change
    metrics.
    """
    y, p, i = (_as_float(a, n) for a, n in
               ((obs_log, "obs_log"), (pred_log, "pred_log"), (initial_log, "initial_log")))
    if not (len(y) == len(p) == len(i)):
        raise ValueError("obs_log, pred_log, initial_log length mismatch")
    kw_c = dict(kw)
    for k in ("baseline", "lower", "upper"):
        if kw_c.get(k) is not None:
            kw_c[k] = _as_float(kw_c[k], k) - i
    return {"absolute": regression_metrics(y, p, **kw),
            "change": regression_metrics(y - i, p - i, **kw_c)}


# --------------------------------------------------------------------------
# prediction export
# --------------------------------------------------------------------------
def make_prediction_frame(**columns):
    """Build a validated prediction-export frame (columns: PREDICTION_EXPORT_COLUMNS).

    Scalars broadcast to the length of the array-like columns. ``residual`` is
    observed - predicted and is derived when not supplied. Missing optional
    columns are filled with NA.
    """
    unknown = sorted(set(columns) - set(PREDICTION_EXPORT_COLUMNS))
    if unknown:
        raise ValueError(f"unknown prediction columns: {unknown}")
    missing = [c for c in _REQUIRED_EXPORT if c not in columns]
    if missing:
        raise ValueError(f"missing required columns: {missing}")
    lens = {len(v) for v in columns.values()
            if not np.isscalar(v) and v is not None and not isinstance(v, str)}
    if len(lens) > 1:
        raise ValueError(f"columns have inconsistent lengths: {sorted(lens)}")
    n = lens.pop() if lens else 1
    data = {}
    for c in PREDICTION_EXPORT_COLUMNS:
        v = columns.get(c)
        if v is None:
            data[c] = [pd.NA] * n
        elif np.isscalar(v) or isinstance(v, str):
            data[c] = [v] * n
        else:
            data[c] = list(v)
    df = pd.DataFrame(data, columns=PREDICTION_EXPORT_COLUMNS)
    for c in ("observed", "predicted", "baseline", "residual", "lower", "upper", "lat", "lon"):
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(float) if c in columns \
            else np.full(n, np.nan)
    for c in ("observed", "predicted"):
        raw = pd.Series(columns[c] if not np.isscalar(columns[c]) else [columns[c]] * n)
        if pd.to_numeric(raw, errors="coerce").isna().sum() != raw.isna().sum():
            raise ValueError(f"column {c!r} must be numeric")
    for c in _NOT_NULL_EXPORT:
        if df[c].isna().any() or (df[c].astype(str).str.strip() == "").any():
            raise ValueError(f"column {c!r} must be non-null and non-empty")
    if "residual" not in columns:
        df["residual"] = df["observed"] - df["predicted"]
    both = df["lower"].notna() & df["upper"].notna()
    if (df.loc[both, "lower"] > df.loc[both, "upper"]).any():
        raise ValueError("lower exceeds upper in prediction frame")
    if (df["lower"].notna() ^ df["upper"].notna()).any():
        raise ValueError("lower and upper must both be present or both missing")
    if df["lower"].notna().any() and df.loc[df["lower"].notna(), "interval_method"].isna().any():
        raise ValueError("interval_method is required where lower/upper are given")
    key = ["observation_id", "model_id", "target", "protocol", "fold"]
    if df.duplicated(key).any():
        raise ValueError(f"duplicate rows for key {key}")
    return df


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_predictions(df, path_stem, config: Mapping[str, Any] | None = None):
    """Write ``<stem>.csv`` (+ ``<stem>.parquet`` if pyarrow is importable) and
    ``<stem>.manifest.json``; returns the manifest dict."""
    missing = [c for c in PREDICTION_EXPORT_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"frame lacks export columns: {missing}")
    stem = Path(path_stem)
    stem.parent.mkdir(parents=True, exist_ok=True)
    csv_path = stem.with_name(stem.name + ".csv")
    df[PREDICTION_EXPORT_COLUMNS].to_csv(csv_path, index=False, lineterminator="\n")
    manifest: dict[str, Any] = {
        "csv": csv_path.name, "rows": int(len(df)),
        "csv_sha256": _sha256(csv_path),
        "columns": list(PREDICTION_EXPORT_COLUMNS),
        "config": dict(config or {}),
        "residual_definition": "observed - predicted",
    }
    try:
        import pyarrow  # noqa: F401
        pq_path = stem.with_name(stem.name + ".parquet")
        df[PREDICTION_EXPORT_COLUMNS].astype(object).where(df[PREDICTION_EXPORT_COLUMNS].notna(), None) \
            .to_parquet(pq_path, index=False)
        manifest["parquet"] = pq_path.name
        manifest["parquet_sha256"] = _sha256(pq_path)
    except ImportError:
        pass
    with open(stem.with_name(stem.name + ".manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, sort_keys=True, default=str)
        fh.write("\n")
    return manifest
