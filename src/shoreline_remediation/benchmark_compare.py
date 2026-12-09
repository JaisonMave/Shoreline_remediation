"""Benchmark comparison interface for marsh-edge (shoreline) retreat prediction (V6.2 Session 3, Task B).

Sign convention everywhere: m/yr, retreat > 0 (landward loss), advance < 0; errors are predicted - observed.

A `Dataset` holds evaluation units (one row each) with the columns below. `Predictor` adapters share one signature,
``predictor(units) -> DataFrame[pred, lo, hi]`` (index aligned to ``units``; NaN = no value). `compare()` scores all
predictors on the IDENTICAL eligible intersection: a unit is dropped for every predictor if any requested predictor
has no value for it (reported in ``Result.drops``).

Unit columns
    unit_id      unique id
    group        blocking unit for the bootstrap and the "effective independent units" count (basin, cell_2km,
                 transect, site)
    fold         optional; the leave-out unit used by fitted baselines B2/B2m (defaults to `group`). Use a coarser
                 `fold` (e.g. basin) when `group` is a small block inside it.
    region       reference population for B2/B2m (leave-one-fold-out inside the same region)
    observed     observed rate, m/yr, retreat > 0
    pre_rate     the protocol's pre-period local trend, m/yr (used by B1; may be NaN)
    eligible     bool; False units are dropped (with `ineligible_reason`); include edge-band and quality gates here
    horizon_yr, period, provenance, previously_opened  documentation columns carried through to the outputs
    any other columns (inputs for adapters, `habitat_quality`, ...) are kept.

Reused code: ml_benchmark.point_metrics / interval_metrics (metrics), point_forecasts.ht_forecast (HT-1.0 rev. 2
predict function, as-is). The bootstrap is new because ml_benchmark.block_bootstrap_mae_diff returns a stratified
90% MAE difference, not a 95% interval on skill = 1 - MAE/MAE_baseline.

Software correctness here is not scientific validation: the interface only scores stored or as-is predictions.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Sequence

import numpy as np
import pandas as pd

from .ml_benchmark import interval_metrics, point_metrics

SEED = 20261209
N_BOOT = 2000
LEVEL = 0.95
BASELINES = ("B0", "B1")
REQUIRED = ("unit_id", "group", "region", "observed")


@dataclass
class Dataset:
    name: str
    units: pd.DataFrame
    estimand: str                      # period, unit, horizon, sign
    protocol: str                      # protocol under which the outcome was opened
    previously_opened: bool = True
    post_hoc: bool = True              # True: re-analysis of already-opened outcomes, not a new test
    notes: str = ""

    def validated_units(self) -> pd.DataFrame:
        u = self.units.copy()
        miss = [c for c in REQUIRED if c not in u.columns]
        if miss:
            raise ValueError(f"dataset {self.name}: missing columns {miss}")
        if u.unit_id.duplicated().any():
            raise ValueError(f"dataset {self.name}: duplicate unit_id")
        if "fold" not in u.columns:
            u["fold"] = u["group"]
        if "eligible" not in u.columns:
            u["eligible"] = True
        if "ineligible_reason" not in u.columns:
            u["ineligible_reason"] = ""
        if "pre_rate" not in u.columns:
            u["pre_rate"] = np.nan
        return u.reset_index(drop=True)


# ---------------------------------------------------------------------------------------------------------------
# Predictor adapters

@dataclass
class Predictor:
    """Common signature: p(units) -> DataFrame[pred, lo, hi]. `fn` does the work; `label` and `in_sample` document it."""
    name: str
    fn: Callable[[pd.DataFrame], pd.DataFrame]
    label: str = ""
    in_sample: bool = False            # True if any parameter was fitted on (or includes) the evaluated outcomes

    def __call__(self, units: pd.DataFrame) -> pd.DataFrame:
        out = self.fn(units)
        out = out.reindex(columns=["pred", "lo", "hi"])
        out.index = units.index
        return out.astype(float)


def _frame(pred, lo=None, hi=None, index=None) -> pd.DataFrame:
    n = len(pred)
    nan = np.full(n, np.nan)
    return pd.DataFrame({"pred": np.asarray(pred, float), "lo": nan if lo is None else np.asarray(lo, float),
                         "hi": nan if hi is None else np.asarray(hi, float)}, index=index)


def b0_no_change() -> Predictor:
    return Predictor("B0", lambda u: _frame(np.zeros(len(u)), index=u.index), "no change (0 m/yr)")


def b1_local_trend() -> Predictor:
    return Predictor("B1", lambda u: _frame(u["pre_rate"].to_numpy(float), index=u.index),
                     "historical local trend (unit pre_rate as defined by the dataset's protocol)")


def _regional_lofo(units: pd.DataFrame, stat: str) -> np.ndarray:
    """Mean/median of observed rates in the same region, excluding the unit's own fold (never its outcome)."""
    units = units.assign(fold=units["fold"] if "fold" in units else units["group"],
                         eligible=units["eligible"] if "eligible" in units else True)
    obs = units["observed"].to_numpy(float)
    ok = np.isfinite(obs) & units["eligible"].to_numpy(bool)
    out = np.full(len(units), np.nan)
    for reg, idx in units.groupby("region").indices.items():
        for fold in np.unique(units["fold"].to_numpy()[idx]):
            own = units["fold"].to_numpy()[idx] == fold
            pool = obs[idx[~own & ok[idx]]]
            if pool.size:
                out[idx[own]] = pool.mean() if stat == "mean" else np.median(pool)
    return out


def b2_regional_mean() -> Predictor:
    return Predictor("B2", lambda u: _frame(_regional_lofo(u, "mean"), index=u.index),
                     "regional mean of observed rates, leave-one-fold-out within the evaluation set")


def b2m_regional_median() -> Predictor:
    return Predictor("B2m", lambda u: _frame(_regional_lofo(u, "median"), index=u.index),
                     "regional median of observed rates, leave-one-fold-out within the evaluation set")


def stored(name: str, pred_col: str, lo_col: str | None = None, hi_col: str | None = None, lo_offset: float | None = None,
           hi_offset: float | None = None, label: str = "", in_sample: bool = False) -> Predictor:
    """Adapter for stored per-unit predictions. Interval from columns, or pred + fixed offsets, or none."""
    def fn(u: pd.DataFrame) -> pd.DataFrame:
        p = u[pred_col].to_numpy(float)
        if lo_col and hi_col:
            return _frame(p, u[lo_col], u[hi_col], u.index)
        if lo_offset is not None and hi_offset is not None:
            return _frame(p, p + lo_offset, p + hi_offset, u.index)
        return _frame(p, index=u.index)
    return Predictor(name, fn, label, in_sample)


def ht_rev2(name: str = "HT-1.0r2", calibration=None, label: str = "", in_sample: bool = False) -> Predictor:
    """HT-1.0 rev. 2 via its existing predict function (point_forecasts.ht_forecast), as-is.
    `calibration`: None (prior site term), a card key ('texas', 'louisiana:barataria') or callable(row) -> key|None.
    Needs columns water_1km, water_250m, fetch_mean_m, pre_rate; rows with missing/invalid inputs give NaN."""
    from .point_forecasts import ht_forecast

    def fn(u: pd.DataFrame) -> pd.DataFrame:
        res = np.full((len(u), 3), np.nan)
        for i, row in enumerate(u.to_dict("records")):
            key = calibration(row) if callable(calibration) else calibration
            try:
                f = ht_forecast({k: row.get(k) for k in ("water_1km", "water_250m", "fetch_mean_m", "pre_rate")}, key)
            except ValueError:
                continue
            res[i] = (f["rate"], f["lo"], f["hi"])
        return _frame(res[:, 0], res[:, 1], res[:, 2], u.index)
    return Predictor(name, fn, label, in_sample)


def standard_baselines() -> list[Predictor]:
    return [b0_no_change(), b1_local_trend(), b2_regional_mean(), b2m_regional_median()]


# ---------------------------------------------------------------------------------------------------------------
# Comparison

@dataclass
class Result:
    n_input: int
    n_units: int
    n_groups: int
    summary: pd.DataFrame
    by_group: pd.DataFrame
    by_breakdown: pd.DataFrame
    drops: pd.DataFrame
    predictions: pd.DataFrame = field(repr=False, default_factory=pd.DataFrame)


def _skill_ci(abs_err: dict[str, np.ndarray], codes: np.ndarray, n_groups: int, n_boot: int, seed: int, level: float):
    """Group-block bootstrap (resample whole groups) of MAE and of skill = 1 - MAE/MAE_baseline, paired across predictors."""
    sums = {k: np.bincount(codes, weights=v, minlength=n_groups) for k, v in abs_err.items()}
    cnt = np.bincount(codes, minlength=n_groups).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n_groups, (n_boot, n_groups))
    tn = cnt[idx].sum(axis=1)
    tot = {k: s[idx].sum(axis=1) for k, s in sums.items()}
    a = (1 - level) / 2 * 100
    pct = lambda x: tuple(float(v) for v in np.nanpercentile(x, [a, 100 - a]))
    mae = {k: pct(t / tn) for k, t in tot.items()}

    def skill(p, q):
        with np.errstate(divide="ignore", invalid="ignore"):
            return pct(1 - tot[p] / np.where(tot[q] > 0, tot[q], np.nan))
    return mae, skill


def compare(dataset: Dataset | pd.DataFrame, predictors: Sequence[Predictor], breakdowns: Sequence[str] = (),
            n_boot: int = N_BOOT, seed: int = SEED, level: float = LEVEL) -> Result:
    """Evaluate all predictors on the identical eligible intersection. B0 is required; B1 is used for skill when present."""
    ds = dataset if isinstance(dataset, Dataset) else Dataset("adhoc", dataset, "", "", True, True)
    u = ds.validated_units()
    names = [p.name for p in predictors]
    if len(set(names)) != len(names):
        raise ValueError("predictor names must be unique")
    if "B0" not in names:
        raise ValueError("B0 (no change) is required as the reference baseline")
    n_in = len(u)

    drops = []
    keep = np.ones(n_in, bool)
    bad = ~u["eligible"].to_numpy(bool)
    drops += [{"unit_id": r.unit_id, "group": r.group, "reason": f"ineligible: {r.ineligible_reason or 'flag false'}"}
              for r in u[bad].itertuples()]
    keep &= ~bad
    obs_bad = ~np.isfinite(u["observed"].to_numpy(float)) & keep
    drops += [{"unit_id": r.unit_id, "group": r.group, "reason": "no observed rate"} for r in u[obs_bad].itertuples()]
    keep &= ~obs_bad

    outs = {p.name: p(u) for p in predictors}     # predictors see all rows (B2 pools use eligible observed rates only)
    for p in predictors:
        miss = keep & ~np.isfinite(outs[p.name]["pred"].to_numpy())
        drops += [{"unit_id": r.unit_id, "group": r.group, "reason": f"no value from {p.name}"} for r in u[miss].itertuples()]
        keep &= ~miss
    drops_df = pd.DataFrame(drops, columns=["unit_id", "group", "reason"])
    drops_df.insert(0, "dataset", ds.name)

    e = u[keep].reset_index(drop=True)
    if e.empty:
        raise ValueError(f"dataset {ds.name}: no units left after the identical-intersection rule")
    y = e["observed"].to_numpy(float)
    pred = {p.name: outs[p.name][keep].reset_index(drop=True) for p in predictors}
    abs_err = {k: np.abs(v["pred"].to_numpy() - y) for k, v in pred.items()}
    codes, uniq = pd.factorize(e["group"])
    G = len(uniq)
    mae_ci, skill = _skill_ci(abs_err, codes, G, n_boot, seed, level)

    rows = []
    for p in predictors:
        v = pred[p.name]
        m = point_metrics(y, v["pred"])
        err = v["pred"].to_numpy() - y
        row = {"dataset": ds.name, "predictor": p.name, "label": p.label, "in_sample": p.in_sample, "n_units": m["n"],
               "n_groups": G, "MAE": m["MAE"], "MAE_lo95": mae_ci[p.name][0], "MAE_hi95": mae_ci[p.name][1],
               "RMSE": m["RMSE"], "median_signed_error": float(np.median(err)), "mean_signed_error": m["bias"]}
        for base in BASELINES:
            if base in pred and p.name != base:
                lo, hi = skill(p.name, base)
                row[f"skill_vs_{base}"] = 1 - m["MAE"] / float(abs_err[base].mean())
                row[f"skill_vs_{base}_lo95"], row[f"skill_vs_{base}_hi95"] = lo, hi
            else:
                row[f"skill_vs_{base}"] = row[f"skill_vs_{base}_lo95"] = row[f"skill_vs_{base}_hi95"] = np.nan
        has_iv = v["lo"].notna().all() and v["hi"].notna().all()
        if has_iv:
            im = interval_metrics(y, v["lo"], v["hi"])
            row["interval_coverage"], row["interval_mean_width"] = im["coverage"], im["mean_width"]
        else:
            row["interval_coverage"] = row["interval_mean_width"] = np.nan
        rows.append(row)
    summary = pd.DataFrame(rows)

    by_group = []
    for g, idx in e.groupby("group").indices.items():
        for p in predictors:
            by_group.append({"dataset": ds.name, "group": g, "predictor": p.name, "n_units": len(idx),
                             "MAE": float(abs_err[p.name][idx].mean()),
                             "mean_signed_error": float((pred[p.name]["pred"].to_numpy()[idx] - y[idx]).mean())})
    cols = [c for c in list(breakdowns) + ["habitat_quality"] if c in e.columns]
    by_bd = []
    for c in dict.fromkeys(cols):
        for lvl, idx in e.groupby(c).indices.items():
            for p in predictors:
                by_bd.append({"dataset": ds.name, "breakdown": c, "level": lvl, "predictor": p.name, "n_units": len(idx),
                              "n_groups": int(e["group"].iloc[idx].nunique()), "MAE": float(abs_err[p.name][idx].mean())})
    pr = e[["unit_id", "group", "observed"]].copy()
    for k, v in pred.items():
        pr[k] = v["pred"].to_numpy()
    return Result(n_in, len(e), G, summary, pd.DataFrame(by_group),
                  pd.DataFrame(by_bd, columns=["dataset", "breakdown", "level", "predictor", "n_units", "n_groups", "MAE"]),
                  drops_df, pr)
