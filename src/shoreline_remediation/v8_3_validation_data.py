"""Data access for the V8.3 held-out validation view (WP11). No streamlit import; nothing here fits a model.

Every number comes from files already committed under ``results/v8_3_validation/`` (reconstructed held-out predictions and
metrics) and ``results/v8_3_experiments/`` (research leaderboards). Where a leaderboard or metrics file exists it is read;
per-model plots and group breakdowns are recomputed from the prediction-level files with ``v8_3_metrics`` (R^2 = 1 - SSE/SST,
negative values kept). A missing file raises ``ValidationDataUnavailable`` so the UI can say "unavailable" instead of crashing.

Reading these results is not validation of anything new: R^2 and RMSE on the same target and cohort are linked, a model that
ran is not thereby promoted, and the status labels below are an explicit mapping, not a verdict derived from the numbers.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from . import v8_3_metrics as M

RESULTS_DIR = Path(__file__).resolve().parents[2] / "results"
VALIDATION = "validation"      # results/v8_3_validation (held-out reconstruction of frozen benchmarks)
EXPERIMENTS = "experiments"    # results/v8_3_experiments (V8.3 research arms)
SOURCE_DIRS = {VALIDATION: "v8_3_validation", EXPERIMENTS: "v8_3_experiments"}
SOURCE_LABELS = {VALIDATION: "Reconstructed frozen benchmarks (v8_3_validation)", EXPERIMENTS: "V8.3 research experiments (v8_3_experiments)"}
PILLARS = ("physical", "chemical", "biological")
PILLAR_LABELS = {"physical": "Physical (marsh-edge retreat)", "chemical": "Chemical (PAH change)",
                 "biological": "Biological (vegetation lnRR)"}

PROTOCOL_LABELS = {"physical": "held-out (leave-one-basin-out)", "chemical": "held-out (whole-station 5-fold)",
                   "biological": "held-out (leave-one-study-out)"}
GROUP_KIND = {"physical": "basin", "chemical": "oil class", "biological": "study"}
TARGETS = {
    "physical": "Marsh-edge retreat rate 2010-2015 (m/yr, positive = retreat), Terrebonne / Barataria / Breton basins",
    "chemical": "ln change in sediment PAH since the first campaign (change scale) or ln PAH (absolute scale), Deepwater Horizon stations",
    "biological": "Vegetation log response ratio ln(oiled / reference cover), 9 studies",
}
BASELINE_LABELS = {
    ("physical", VALIDATION): "OLS_M1 (skill is relative to it)", ("physical", EXPERIMENTS): "E0:OLS",
    ("chemical", VALIDATION): "no change (predicted change = 0)", ("chemical", EXPERIMENTS): "C0 (no change)",
    ("biological", VALIDATION): "M0 (frozen baseline)", ("biological", EXPERIMENTS): "M0 (frozen baseline)",
}

# cohort id -> label, per (pillar, source). The first entry is the default.
COHORTS: dict[tuple[str, str], dict[str, str]] = {
    ("physical", VALIDATION): {"all_cells": "All 12,696 NAIP cells"},
    ("physical", EXPERIMENTS): {"common": "Common cohort (11,048 cells with every arm's covariates)"},
    ("chemical", VALIDATION): {"core": "Core (130 observations, 61 stations)", "extended": "Extended cohort", "decline_v1": "pah_decline_v1 cohort"},
    ("chemical", EXPERIMENTS): {"core": "Core (130 observations, 61 stations)"},
    ("biological", VALIDATION): {"all": "All units (37 units, 9 studies)", "heavy": "Heavy oiling only"},
    ("biological", EXPERIMENTS): {"all": "All units (37 units, 9 studies)", "all:anchored_later_units": "All, anchored later units",
                                  "heavy": "Heavy oiling only", "heavy:anchored_later_units": "Heavy, anchored later units"},
}

STATUS_VALIDATED = "validated (DWH scope)"
STATUS_EXPERIMENTAL = "experimental"
STATUS_RESEARCH = "research, not promoted"
STATUS_BASELINE = "baseline (reference, not a model)"
_BASELINE_MODELS = {"M0", "M0_zero", "pah_decline_v1_M0_nochange", "C0"}


class ValidationDataUnavailable(RuntimeError):
    """A committed results file the view needs is missing or unreadable."""


# --------------------------------------------------------------------------------------------------------------
# file access
def _path(source: str, *parts: str) -> Path:
    return Path(RESULTS_DIR) / SOURCE_DIRS[source] / Path(*parts)


def _read_csv(path: Path, **kw) -> pd.DataFrame:
    if not path.is_file():
        raise ValidationDataUnavailable(f"Results file not found: {_rel(path)}")
    try:
        return pd.read_csv(path, **kw)
    except Exception as exc:  # unreadable or malformed
        raise ValidationDataUnavailable(f"Results file could not be read ({_rel(path)}): {exc}") from exc


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(Path(RESULTS_DIR).parent))
    except ValueError:
        return str(path)


def read_json(source: str, *parts: str) -> dict:
    p = _path(source, *parts)
    if not p.is_file():
        raise ValidationDataUnavailable(f"Results file not found: {_rel(p)}")
    try:
        return json.loads(p.read_text())
    except Exception as exc:
        raise ValidationDataUnavailable(f"Results file could not be read ({_rel(p)}): {exc}") from exc


def model_status(pillar: str, source: str, model: str) -> str:
    """Explicit status mapping (not derived from the numbers)."""
    if pillar == "physical" and source == VALIDATION and model == "OLS_M1":
        return STATUS_VALIDATED
    if pillar == "chemical" and model == "pah_decline_v1_M1":
        return STATUS_VALIDATED
    if pillar == "biological" and model == "M2":
        return STATUS_EXPERIMENTAL
    if model in _BASELINE_MODELS:
        return STATUS_BASELINE
    return STATUS_RESEARCH


def cohorts(pillar: str, source: str) -> dict[str, str]:
    return dict(COHORTS.get((pillar, source), {}))


def sources_for(pillar: str) -> list[str]:
    return [s for s in (VALIDATION, EXPERIMENTS) if (pillar, s) in COHORTS]


LEADERBOARD_COLUMNS = ["source", "cohort", "model", "status", "protocol", "n_obs", "n_groups", "group_kind", "r2", "rmse", "mae", "bias",
                       "skill_rmse", "baseline", "coverage", "r2_scale"]


def _frame(rows: list[dict]) -> pd.DataFrame:
    extra = [c for c in ("r2_study_weighted", "rmse_study_weighted") if any(c in r for r in rows)]
    return pd.DataFrame(rows, columns=LEADERBOARD_COLUMNS + extra)


def _row(pillar, source, cohort, model, n_obs, n_groups, r2, rmse, mae, bias, skill, coverage=np.nan, scale="") -> dict:
    return {"source": source, "cohort": cohort, "model": model, "status": model_status(pillar, source, model),
            "protocol": PROTOCOL_LABELS[pillar], "n_obs": n_obs, "n_groups": n_groups, "group_kind": GROUP_KIND[pillar] if pillar != "chemical" else "station",
            "r2": r2, "rmse": rmse, "mae": mae, "bias": bias, "skill_rmse": skill, "baseline": BASELINE_LABELS[(pillar, source)],
            "coverage": coverage, "r2_scale": scale}


def _n_groups(df: pd.DataFrame, model: str, prefix: str) -> int | float:
    sc = df.loc[df["model"] == model, "scope"].astype(str)
    n = int(sc.str.startswith(prefix + "=").sum())
    return n if n else np.nan


# --------------------------------------------------------------------------------------------------------------
# leaderboards
def _lb_physical(source: str, cohort: str | None) -> pd.DataFrame:
    if source == VALIDATION:
        d = _read_csv(_path(source, "erosion", "edge_loss_metrics.csv"))
        d = d[(d["scope"] == "pooled") & (d["weighting"] == "unweighted")]
        full = _read_csv(_path(source, "erosion", "edge_loss_metrics.csv"))
        rows = [_row("physical", source, "all_cells", r.model, int(r.n), _n_groups(full, r.model, "basin"), r.r2, r.rmse, r.mae, r.bias,
                     r.skill_rmse, r.coverage, "target") for r in d.itertuples()]
        return _frame(rows)
    d = _read_csv(_path(source, "physical", "leaderboard.csv"))
    d = d[d["weighting"] == "unweighted"] if "weighting" in d else d
    rows = [_row("physical", source, "common", r.arm, int(r.n), 3, r.r2, r.rmse, r.mae, r.bias, r.skill_rmse, r.coverage, "target")
            for r in d.itertuples()]
    return _frame(rows)


def _lb_chemical(source: str, cohort: str | None, scale: str) -> pd.DataFrame:
    pre = "chg" if scale == "change" else "abs"
    if source == VALIDATION:
        d = _read_csv(_path(source, "pah", "pah_metrics.csv"))
        d = d[d["oil_class"] == "all"]
        if cohort:
            d = d[d["set"] == cohort]
        rows = [_row("chemical", source, r["set"], r["model"], int(r["n_cells"]), int(r["n_stations"]), r[f"{pre}_obsw_r2"], r[f"{pre}_obsw_rmse"],
                     r[f"{pre}_obsw_mae"], r[f"{pre}_obsw_bias"], r[f"{pre}_obsw_skill_rmse"], np.nan, scale) for _, r in d.iterrows()]
        return _frame(rows)
    d = _read_csv(_path(source, "chemical", "leaderboard.csv"))
    col = "r2_change" if scale == "change" else "r2_absolute"
    rows = [_row("chemical", source, "core", r.model, int(r.n_cells), int(r.n_stations), getattr(r, col), r.rmse, r.mae, r.bias,
                 r.skill_rmse_vs_C0, np.nan, scale) for r in d.itertuples()]
    return _frame(rows)


def _lb_biological(source: str, cohort: str | None) -> pd.DataFrame:
    if source == VALIDATION:
        rows = []
        for sub, fname in (("all", "veg_metrics_all.csv"), ("heavy", "veg_metrics_heavy.csv")):
            if cohort and cohort != sub:
                continue
            d = _read_csv(_path(source, "vegetation", fname))
            pooled = d[(d["scope"] == "pooled") & (d["weighting"] == "unweighted") & (d["transform"] == "log response ratio")]
            d = d[d["transform"] == "log response ratio"]     # the file also holds back-transformed (cover ratio) rows
            sw = d[(d["scope"] == "pooled") & (d["weighting"] == "equal_per_group(study)")].set_index("model")
            for r in pooled.itertuples():
                row = _row("biological", source, sub, r.model, int(r.n), _n_groups(d, r.model, "study"), r.r2, r.rmse, r.mae,
                           r.bias, r.skill_rmse, np.nan, "target")
                row["r2_study_weighted"] = sw["r2"].get(r.model, np.nan)
                row["rmse_study_weighted"] = sw["rmse"].get(r.model, np.nan)
                rows.append(row)
        return _frame(rows)
    d = _read_csv(_path(source, "biological", "leaderboard.csv"))
    if cohort:
        d = d[d["subset"] == cohort]
    rows = []
    for sub, g in d.groupby("subset", sort=False):
        base = g.loc[g["model"] == "M0", "rmse_obs"]
        for r in g.itertuples():
            skill = (1 - r.rmse_obs / base.iloc[0]) if len(base) else np.nan
            row = _row("biological", source, sub, r.model, int(r.n), int(r.n_studies), r.r2_obs, r.rmse_obs, r.mae_obs, r.bias,
                       skill, np.nan, "target")
            row["r2_study_weighted"], row["rmse_study_weighted"] = r.r2_study, r.rmse_study
            rows.append(row)
    return _frame(rows)


def pillar_leaderboard(pillar: str, *, source: str | None = None, cohort: str | None = None, scale: str = "change") -> pd.DataFrame:
    """Held-out metrics, one row per model, read from the committed leaderboards/metrics files.

    ``source`` / ``cohort`` of None means every available one. Sources whose files are missing are listed in
    ``df.attrs["unavailable"]``; if none could be read ``ValidationDataUnavailable`` is raised. R^2 is predictive (1-SSE/SST),
    negative values are kept. ``scale`` only matters for the chemical pillar.
    """
    if pillar not in PILLARS:
        raise ValueError(f"unknown pillar {pillar!r}")
    if scale not in ("change", "absolute"):
        raise ValueError("scale must be 'change' or 'absolute'")
    frames, missing = [], []
    for s in ([source] if source else sources_for(pillar)):
        try:
            if pillar == "physical":
                f = _lb_physical(s, cohort)
            elif pillar == "chemical":
                f = _lb_chemical(s, cohort, scale)
            else:
                f = _lb_biological(s, cohort)
            if cohort and not f.empty:
                f = f[f["cohort"] == cohort]
            frames.append(f)
        except ValidationDataUnavailable as exc:
            missing.append(str(exc))
    if not frames:
        raise ValidationDataUnavailable("; ".join(missing) or "no results sources for this pillar")
    out = pd.concat(frames, ignore_index=True) if frames else _frame([])
    out.attrs["unavailable"] = missing
    return out


def r2_diff_vs_ols() -> pd.DataFrame:
    """Paired block-bootstrap R^2 difference of each physical model vs OLS_M1 (file as committed)."""
    return _read_csv(_path(VALIDATION, "erosion", "edge_loss_r2_diff_vs_OLS_M1.csv"))


def physical_gates() -> pd.DataFrame:
    """Pre-registered gate results of the physical experiments (file as committed)."""
    return _read_csv(_path(EXPERIMENTS, "physical", "gates.csv"))


def later_interval_table() -> pd.DataFrame:
    """Chemical later-interval (no first-campaign anchor) scores, the regression-to-the-mean check."""
    return _read_csv(_path(EXPERIMENTS, "chemical", "later_interval_scores.csv"))


def rtm_diagnostic() -> dict:
    return read_json(EXPERIMENTS, "chemical", "rtm_diagnostic.json")


# --------------------------------------------------------------------------------------------------------------
# prediction-level frames
FRAME_COLUMNS = ["observation_id", "group", "oil_class", "observed", "predicted", "baseline_pred", "lower", "upper", "residual"]


def _finish(df: pd.DataFrame) -> pd.DataFrame:
    for c in FRAME_COLUMNS:
        if c not in df:
            df[c] = np.nan if c not in ("observation_id", "group", "oil_class") else ""
    df = df.copy()
    df["residual"] = df["observed"] - df["predicted"]      # observed - predicted (opposite sign to the metric `bias`)
    df = df[np.isfinite(df["observed"]) & np.isfinite(df["predicted"])]
    return df[FRAME_COLUMNS].reset_index(drop=True)


def _wide_physical(source: str, model: str) -> pd.DataFrame:
    if source == VALIDATION:
        p = _path(source, "erosion", "edge_loss_heldout_predictions_wide.csv.gz")
        base, extra = "OLS_M1", ["OLS_M1_cross_lower", "OLS_M1_cross_upper"]
    else:
        p = _path(source, "physical", "heldout_predictions_wide.csv.gz")
        base, extra = "E0:OLS", []
    head = _read_csv(p, nrows=0)
    if model not in head.columns:
        raise ValidationDataUnavailable(f"Model {model!r} has no held-out predictions in {_rel(p)}")
    use = ["observation_id", "basin", "oiling_severity", "observed", model] + ([base] if base != model else [])
    if model == "OLS_M1" and source == VALIDATION:
        use += [c for c in extra if c in head.columns]
    d = _read_csv(p, usecols=list(dict.fromkeys(use)))
    out = pd.DataFrame({"observation_id": d["observation_id"].astype(str), "group": d["basin"].astype(str),
                        "oil_class": d["oiling_severity"].astype(str), "observed": d["observed"], "predicted": d[model],
                        "baseline_pred": d[base]})
    if "OLS_M1_cross_lower" in d:
        out["lower"], out["upper"] = d["OLS_M1_cross_lower"], d["OLS_M1_cross_upper"]
    return _finish(out)


def _chem_validation(cohort: str, model: str, scale: str) -> pd.DataFrame:
    d = _read_csv(_path(VALIDATION, "pah", "pah_hybrid_predictions.csv"),
                  usecols=["observation_id", "model_id", "observed", "predicted", "baseline", "lower", "upper", "protocol", "oiling_severity"])
    d = d[(d["model_id"] == model) & d["protocol"].str.endswith("/" + cohort)]
    if d.empty:
        raise ValidationDataUnavailable(f"No held-out predictions for model {model!r} in cohort {cohort!r}")
    off = 0.0 if scale == "absolute" else d["baseline"]
    out = pd.DataFrame({"observation_id": d["observation_id"].astype(str), "group": d["oiling_severity"].astype(str),
                        "oil_class": d["oiling_severity"].astype(str), "observed": d["observed"] - off, "predicted": d["predicted"] - off,
                        "baseline_pred": d["baseline"] - off, "lower": d["lower"] - off, "upper": d["upper"] - off})
    return _finish(out)


def _chem_experiments(model: str, scale: str) -> pd.DataFrame:
    p = _path(EXPERIMENTS, "chemical", "heldout_predictions_core.csv")
    d = _read_csv(p)
    if model not in d.columns:
        raise ValidationDataUnavailable(f"Model {model!r} has no held-out predictions in {_rel(p)}")
    off = d["ln_pah0"] if scale == "absolute" else 0.0
    out = pd.DataFrame({"observation_id": d["station"].astype(str) + "|" + d.index.astype(str), "group": d["oil_class"].astype(str),
                        "oil_class": d["oil_class"].astype(str), "observed": d["obs"] + off, "predicted": d[model] + off,
                        "baseline_pred": d["C0"] + off})
    return _finish(out)


def _bio_validation(cohort: str, model: str) -> pd.DataFrame:
    p = _path(VALIDATION, "vegetation", "veg_heldout_predictions.csv")
    d = _read_csv(p, usecols=["observation_id", "model_id", "observed", "predicted", "protocol", "study"])
    d = d[d["protocol"] == f"leave_one_study_out:{cohort}"]
    m = d[d["model_id"] == model]
    if m.empty:
        raise ValidationDataUnavailable(f"No held-out predictions for model {model!r} in cohort {cohort!r}")
    base = d[d["model_id"] == "M0"].set_index("observation_id")["predicted"]
    out = pd.DataFrame({"observation_id": m["observation_id"].astype(str), "group": m["study"].astype(str), "observed": m["observed"],
                        "predicted": m["predicted"], "baseline_pred": m["observation_id"].map(base)})
    return _finish(out)


def _bio_experiments(cohort: str, model: str) -> pd.DataFrame:
    p = _path(EXPERIMENTS, "biological", "heldout_predictions_veg.csv")
    d = _read_csv(p)
    if model not in d.columns:
        raise ValidationDataUnavailable(f"Model {model!r} has no held-out predictions in {_rel(p)}")
    d = d[d["subset"] == cohort.replace("_later_units", "")]     # prediction file names the subset "all:anchored"
    out = pd.DataFrame({"observation_id": d["study"].astype(str) + "|" + d["unit"].astype(str), "group": d["study"].astype(str),
                        "observed": d["obs"], "predicted": d[model], "baseline_pred": d["M0"]})
    return _finish(out)


def scatter_frame(pillar: str, model: str, *, source: str | None = None, cohort: str | None = None, scale: str = "change") -> pd.DataFrame:
    """Held-out predictions of one model (columns FRAME_COLUMNS): observed vs predicted on the chosen scale, the group
    (basin / oil class / study), the baseline prediction used for skill, and interval bounds where the file has them.
    ``residual`` is observed - predicted."""
    if pillar not in PILLARS:
        raise ValueError(f"unknown pillar {pillar!r}")
    source = source or sources_for(pillar)[0]
    cohort = cohort or next(iter(cohorts(pillar, source)))
    if pillar == "physical":
        return _wide_physical(source, model)
    if pillar == "chemical":
        return _chem_validation(cohort, model, scale) if source == VALIDATION else _chem_experiments(model, scale)
    return _bio_validation(cohort, model) if source == VALIDATION else _bio_experiments(cohort, model)


def residual_frame(pillar: str, model: str, **kw) -> pd.DataFrame:
    """Columns group, predicted, residual (observed - predicted) for residual plots."""
    f = scatter_frame(pillar, model, **kw)
    return f[["group", "predicted", "residual"]]


def filter_groups(frame: pd.DataFrame, groups: list[str] | None) -> pd.DataFrame:
    """Keep only rows of the selected groups (None or empty keeps everything)."""
    return frame if not groups else frame[frame["group"].isin(groups)].reset_index(drop=True)


def frame_metrics(frame: pd.DataFrame, *, alpha: float = 0.10) -> dict[str, Any]:
    """Headline and secondary metrics of a prediction frame (v8_3_metrics.regression_metrics; R^2 = 1 - SSE/SST)."""
    if frame.empty:
        return {}
    kw: dict[str, Any] = {}
    if frame["baseline_pred"].notna().all():
        kw["baseline"] = frame["baseline_pred"].to_numpy()
    if frame["lower"].notna().any() and frame["upper"].notna().any():
        kw.update(lower=frame["lower"].to_numpy(), upper=frame["upper"].to_numpy(), alpha=alpha)
    m = M.regression_metrics(frame["observed"].to_numpy(), frame["predicted"].to_numpy(), **kw)
    m["n_groups"] = int(frame["group"].nunique())
    return m


def group_breakdown(frame: pd.DataFrame) -> pd.DataFrame:
    """Per-group n, R^2, RMSE, MAE and bias (bias = predicted - observed). A group's R^2 uses its own mean and is undefined
    (NaN) for one observation or a constant target; it can be strongly negative for small groups."""
    rows = []
    for g, sub in frame.groupby("group", sort=True):
        m = M.regression_metrics(sub["observed"].to_numpy(), sub["predicted"].to_numpy())
        rows.append({"group": g, "n": m["n"], "r2": np.nan if m["r2"] is None else m["r2"], "rmse": m["rmse"], "mae": m["mae"], "bias": m["bias"]})
    return pd.DataFrame(rows, columns=["group", "n", "r2", "rmse", "mae", "bias"])


def group_options(frame: pd.DataFrame) -> list[str]:
    return sorted(frame["group"].dropna().astype(str).unique())
