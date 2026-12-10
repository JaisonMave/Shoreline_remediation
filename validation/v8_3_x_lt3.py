"""V8.3 experiment X-LT3 (pre-registered in docs/autonomous_v8_3/EXPERIMENT_REGISTER.csv; decisions D10 and D11 in
docs/autonomous_v8_3/DECISION_LOG.md, 2026-12-11).

Question: does a measurement-improved multi-epoch retreat target (T3 = -100 x OLS slope of NAIP land fraction vs decimal
flight date over 2010-2025), split into two physical loss processes (exposed-edge wave erosion; interior drowning) and
given new open-data process predictors (F1-F3), reach a held-out R2 near 0.7?  What is the target's own reliability
ceiling?  The reliability (split-half) analysis is reported first and is the R2 ceiling.

Epochs (D11): 2010, 2013, 2015, 2017, 2019, 2021, 2023, 2025.  Split halves A = {2010, 2015, 2019, 2025},
B = {2013, 2017, 2021, 2023}.  Families: E0, E2, E6 = E4 + F1-F3 (forecast-time), E7 = E6 + H (HINDCAST forcing, never a
forecast predictor).  Models: OLS, HGBR_L1_Mono, ExtraTrees, PM-D (domain process model).  Protocols: LOBO (primary,
transfer), within-basin 2 km block 5-fold (secondary, INTERPOLATION).  Scopes: full cohort (primary), EDGE-only and
INTERIOR-only (secondary).  Gates GP1-GP6 analogues are post-selection and cannot support promotion.

Everything that was decided before any model was scored is listed in DEVIATIONS (also written to summary.json).
Outputs: results/v8_3_experiments/x_lt3/.   Usage: python validation/v8_3_x_lt3.py [n_jobs<=4]
"""
from __future__ import annotations

import dataclasses
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT, ROOT / "src", ROOT / "validation"):
    sys.path.insert(0, str(_p))
from shoreline_remediation import ml_benchmark as mb  # noqa: E402
from shoreline_remediation import v8_3_metrics as M  # noqa: E402
import v8_3_long_term as L  # noqa: E402
import v8_3_physical_experiments as X  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "x_lt3"
LT_DIR = ROOT / "data" / "external" / "v8_3_naip_lt"
P2_DIR = ROOT / "data" / "external" / "p2"
PROC = ROOT / "data" / "external" / "v8_3_process" / "cell_process_features.csv"
SEED = mb.DEFAULT_SEED
BASINS = X.BASINS
P_COL, FETCH_COL = L.P_COL, "fetch_mean16_m"
EDGE_FETCH_M = 1000.0
MILESTONES = L.MILESTONES
MIN_CELLS = L.MIN_CELLS

EPOCHS = (2010, 2013, 2015, 2017, 2019, 2021, 2023, 2025)
HALF_A, HALF_B = (2010, 2015, 2019, 2025), (2013, 2017, 2021, 2023)
EARLY, LATE = (2010, 2013, 2015, 2017), (2017, 2019, 2021, 2023, 2025)
MIN_VALID_FRAC, MIN_EPOCHS, LAST_EPOCH_MIN = 0.9, 6, 2023
EDGE_LF, BLOCK_TOL, MIN_HALF_EPOCHS = (0.1, 0.9), 0.15, 3
T0 = pd.Timestamp("2010-01-01")

F123 = ["elev_median_m", "elev_p10_m", "elev_p90_m", "mhw_navd88_m", "mn_tidal_range_m", "inundation_depth_m",
        "dist_mississippi_channel_km", "dist_atchafalaya_waxlake_km"]
INTERIOR_FEATS = ["inundation_depth_m", "crms_sy_flood_gs_pct", "crms_soil_organic_matter_pct_0_24cm",
                  "mn_tidal_range_m"]
# Monotone directions fixed from physics BEFORE scoring (target = retreat, positive = loss):
#   more inundation depth -> more loss; more CRMS flooding -> more loss; more onshore wave power -> more loss;
#   longer fetch -> more loss; faster pre-2010 retreat -> more loss (the last two as in X-P0..X-LT2).
MONO = {"log_fetch": 1, "pre_rate": 1, "log_wave_power_onshore": 1, "inundation_depth_m": 1,
        "crms_sy_flood_gs_pct": 1}
INTERIOR_MONO = {"inundation_depth_m": 1, "crms_sy_flood_gs_pct": 1}


def hindcast_columns() -> list[str]:
    return [c for c in pd.read_csv(PROC, nrows=1).columns if c.startswith("hind_")]


def make_families() -> dict[str, list[str]]:
    e6 = list(X.FAMILIES["E4"]) + F123
    return {"E0": list(X.FAMILIES["E0"]), "E2": list(X.FAMILIES["E2"]), "E6": e6, "E7": e6 + hindcast_columns()}


DEVIATIONS = [
    "D1 (epochs): D11 supersedes the registered nine epochs (no NAIP 2022 exists): 2010, 2013, 2015, 2017, 2019, 2021, "
    "2023, 2025; halves A={2010,2015,2019,2025}, B={2013,2017,2021,2023}. The 2021 campaign is leaf-off (seasonal caveat).",
    "D2 (cohort): the T3 cohort is the P-BENCH panel (12,696 cells, which already passed the 2010-2015 filters, including "
    "valid_fraction_2015 >= 0.9 and the 2010->2015 block-share filter) intersected with the registered T3 filters. "
    "That inherited 2015 requirement is a selection of cells with a valid 2015 record and is not removed. The "
    "block-share filter compares the block land share at the LAST valid epoch with the 2010 share (<= 0.15). "
    "The QC 0.20 variant uses *_qc020 files for 2013, 2017, 2019, 2021, 2023, 2025; no 0.20 variant exists for 2010 and "
    "2015, which are the unchanged p2 files in both variants.",
    "D3 (decimal date, SE): t = days since 2010-01-01 / 365.25 at the cell's own flight date; T3 = -100 x OLS slope of "
    "land fraction vs t (m/yr equivalent, positive = retreat); SE = 100 x sqrt(RSS/(n-2)/Sxx).",
    "D4 (reliability rule): split-half slopes require >= 3 valid epochs (valid >= 0.9) in EACH half; cells failing this "
    "are excluded from the reliability sample only (not from modelling). Temporal stability uses the epoch sets "
    "2010/2013/2015/2017 and 2017/2019/2021/2023/2025 (2017 is shared) with >= 3 valid epochs in each. Segment and "
    "1 km reliability use unit means of the half slopes over cells that satisfy the rule, units >= 5 such cells. "
    "Spearman-Brown rho = 2r/(1+r) on Pearson r; the ceiling is approximate: halves share the 2010 classifier training "
    "and span different date ranges, which can raise r (shared error) or lower it (real non-linearity).",
    "D5 (missing predictors): the E4/CRMS features are missing for 7-16 % of cells. All arms (E0..E7) are fitted and "
    "scored on ONE common cohort = T3 cohort cells with complete E7 features (X-P0 rule, no imputation, no "
    "NaN-tolerant learners). A supplementary run of the NaN-free families E0/E2 on the full T3 cohort (cell, LOBO) is "
    "reported with cohort = 'T3_full' so that the cost of the restriction is visible.",
    "D6 (domains): EDGE = fetch_mean16_m >= 1000 m, INTERIOR otherwise, from the 2010-based predictor only. For "
    "segment and 1 km units the domain is that of the UNIT-MEAN fetch_mean16_m. Models other than PM-D are trained on "
    "the full cohort and scored separately on the EDGE / INTERIOR subsets (R2 within a scope uses that scope's own "
    "mean). dR2 in a scope is against E0 OLS (full-cohort fit) scored in the same scope.",
    "D7 (PM-D): EDGE base R = c P_onshore^m, m in [0.5, 2], log-space bounded least squares on R > 0 rows (the X-LT2 "
    "PM2 procedure with the edge-density exponent removed; predicts all rows, no smearing). INTERIOR base: "
    "HGBR_L1 on (inundation_depth_m, crms_sy_flood_gs_pct, crms_soil_organic_matter_pct_0_24cm, mn_tidal_range_m) with "
    "monotone + on inundation depth and flood % (organic matter and tidal range unconstrained: no firm sign). Each "
    "domain base is followed by an HGBR_L1 residual learner (UNCONSTRAINED: residual signs are unknown) on E6 features "
    "fitted to inner out-of-fold residuals (grouped 5-fold by the arm's group inside the training rows of that domain). "
    "Monotone HGBR arms use MONO (log_fetch, pre_rate, log_wave_power_onshore, inundation_depth_m, "
    "crms_sy_flood_gs_pct all +1; applied where the feature is in the family). No PM-D hindcast (E7) variant was "
    "registered and none is run.",
    "D8 (aggregates): T3-seg = (basin, SCAT segment) unit means; T3-1km = 1 km block unit means; units need >= 5 "
    "cohort cells; features and target are unit means (L.aggregate_units); inner/bootstrap groups are the unit "
    "(seg) or the enclosing 2 km block (1 km) as in X-LT1.",
    "D9 (weights): inverse-variance weights 1/SE^2 with the cell SE^2 floored at the 5th percentile of cohort SE^2 "
    "(decided before scoring; avoids infinite weights from near-perfect fits); unit weight = n_cells / mean(floored "
    "SE^2). Weighted sensitivity covers the OLS, HGBR_L1_Mono and ExtraTrees arms of E0, E2, E6 (LOBO only), scored "
    "with the same weights; PM-D and E7 are not re-run weighted.",
    "D10 (gates): GP1-GP6 analogues reuse L.gate_row (comparator = E0 OLS on the same target and cohort) for the best "
    "forecast arm (E0/E2/E6/PM-D, excluding the comparator) and the best hindcast arm (E7) per target by pooled LOBO "
    "R2 on the full cohort; 90% cross-conformal intervals (LOBO calibration). Post-selection on the same cells; "
    "cannot support promotion; the Texas hold-out is untouched. Interpolation is never gated.",
    "D12 (monotone limitation): HGBR_L1_Mono uses scikit-learn's absolute_error loss, which refits leaf values by the "
    "median after tree growth; the monotonic_cst is then honoured only approximately (synthetic check: reversals up to "
    "about 5-8 % of the effect range; strictly monotone with squared_error). The machinery (mb.HGBRModel) is reused "
    "unchanged and the arm keeps the registered name; 'Mono' therefore means 'monotone-constrained in tree growth', "
    "not a guarantee of monotone predictions. Not altered after scoring.",
    "D11 (models): OLS = mb.OLSModel; HGBR_L1_Mono = mb.HGBRModel (L1, max_depth 3); ExtraTrees = mb.ForestModel('et', "
    "n_estimators=300, max_depth=6, min_samples_leaf=50, max_features=1.0) as X-LT1; no inner tuning. Spline_GAM was "
    "not registered here and is not run. Bootstraps: 90% cluster bootstrap (2 km block, unit for segments), seed 0, "
    "2000 draws (1000 for the qc020 variant).",
]


# ------------------------------------------------------------------------------------------------ target T3
def epoch_path(variant: str, basin: str, year: int) -> Path:
    if year in (2010, 2015):
        return P2_DIR / basin / "cell_land_by_year.csv"
    return LT_DIR / basin / f"cell_land_by_year_{year}{'' if variant == 'qc010' else '_qc020'}.csv"


def load_epoch(variant: str, year: int) -> pd.DataFrame:
    parts = []
    for b in BASINS:
        t = pd.read_csv(epoch_path(variant, b, year))
        parts.append(t[t.year == year])
    e = pd.concat(parts, ignore_index=True)
    assert e.cell.is_unique, f"duplicate cells in epoch {year}"
    return e.set_index("cell")


def epoch_arrays(variant: str, cells: pd.Index) -> dict[str, np.ndarray]:
    n, k = len(cells), len(EPOCHS)
    land, valid, t, bs = (np.full((n, k), np.nan) for _ in range(4))
    for j, y in enumerate(EPOCHS):
        e = load_epoch(variant, y).reindex(cells)
        land[:, j] = e.land_fraction.to_numpy(float)
        valid[:, j] = e.valid_fraction.to_numpy(float)
        t[:, j] = ((pd.to_datetime(e.flight_date) - T0).dt.days / 365.25).to_numpy(float)
        bs[:, j] = e.block_land_fraction.to_numpy(float)
    return {"land": land, "valid": valid, "t": t, "bshare": bs}


def slope_se(t: np.ndarray, y: np.ndarray, mask: np.ndarray, min_n: int = 3):
    """Row-wise OLS slope of y on t over masked epochs, its SE and n. NaN where n < max(min_n, 3) or Sxx == 0."""
    m = mask.astype(float)
    n = m.sum(axis=1)
    t0, y0 = np.where(mask, t, 0.0), np.where(mask, y, 0.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        tb = t0.sum(axis=1) / n
        yb = y0.sum(axis=1) / n
        dt = np.where(mask, t - tb[:, None], 0.0)
        sxx = (dt ** 2).sum(axis=1)
        slope = (dt * np.where(mask, y - yb[:, None], 0.0)).sum(axis=1) / sxx
        res = np.where(mask, y - yb[:, None] - slope[:, None] * dt, 0.0)
        rss = (res ** 2).sum(axis=1)
        se = np.sqrt(rss / (n - 2) / sxx)
    bad = (n < max(min_n, 3)) | (sxx <= 0)
    slope, se = np.where(bad, np.nan, slope), np.where(bad, np.nan, se)
    return slope, se, n


def t3_table(land, valid, t, bshare, epochs=EPOCHS) -> pd.DataFrame:
    """T3 and the cumulative cohort filters from epoch arrays (n x E). Positive T3 = land loss (m/yr equivalent)."""
    epochs = np.asarray(epochs)
    mask = (valid >= MIN_VALID_FRAC) & np.isfinite(land) & np.isfinite(t)
    slope, se, n = slope_se(t, land, mask, 3)
    i10 = int(np.flatnonzero(epochs == 2010)[0])
    last_idx = np.where(mask.any(axis=1), mask.shape[1] - 1 - np.argmax(mask[:, ::-1], axis=1), -1)
    last_year = np.where(last_idx >= 0, epochs[np.maximum(last_idx, 0)], 0)
    bs_last = np.where(last_idx >= 0, bshare[np.arange(len(bshare)), np.maximum(last_idx, 0)], np.nan)
    d = pd.DataFrame({"n_valid_epochs": n.astype(int), "last_valid_year": last_year,
                      "t3": -100.0 * slope, "t3_se": 100.0 * se})
    d["ok_2010_valid"] = mask[:, i10]
    d["ok_edge_0.1_0.9"] = d.ok_2010_valid & (land[:, i10] >= EDGE_LF[0]) & (land[:, i10] <= EDGE_LF[1])
    d["ok_ge6_epochs"] = d["ok_edge_0.1_0.9"] & (d.n_valid_epochs >= MIN_EPOCHS)
    d["ok_last_ge2023"] = d.ok_ge6_epochs & (d.last_valid_year >= LAST_EPOCH_MIN)
    d["ok_block_share_0.15"] = d.ok_last_ge2023 & (np.abs(bs_last - bshare[:, i10]) <= BLOCK_TOL)
    d["in_cohort"] = d["ok_block_share_0.15"]
    d["land_2010"] = land[:, i10]
    return d


def half_slopes(land, valid, t, epochs, subsets) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Slope (land fraction per year) over the epochs in `subsets`, requiring >= 3 valid epochs; (slope, se, n)."""
    sel = np.isin(np.asarray(epochs), subsets)
    mask = (valid >= MIN_VALID_FRAC) & np.isfinite(land) & np.isfinite(t) & sel[None, :]
    return slope_se(t, land, mask, MIN_HALF_EPOCHS)


def build_t3(panel: pd.DataFrame, variant: str) -> pd.DataFrame:
    a = epoch_arrays(variant, pd.Index(panel.cell))
    d = t3_table(a["land"], a["valid"], a["t"], a["bshare"])
    out = pd.concat([panel.reset_index(drop=True), d], axis=1)
    for name, sub in (("A", HALF_A), ("B", HALF_B), ("early", EARLY), ("late", LATE)):
        s, _, n = half_slopes(a["land"], a["valid"], a["t"], EPOCHS, sub)
        out[f"slope_{name}"] = -100.0 * s
        out[f"n_valid_{name}"] = n.astype(int)
    for j, y in enumerate(EPOCHS):
        out[f"valid_{y}"] = (a["valid"][:, j] >= MIN_VALID_FRAC) & np.isfinite(a["land"][:, j])
    return out


def attrition_table(d: pd.DataFrame, common: pd.DataFrame, units: dict) -> pd.DataFrame:
    stages = [("panel", None), ("2010 valid >= 0.9", "ok_2010_valid"), ("0.1 <= land_2010 <= 0.9", "ok_edge_0.1_0.9"),
              (">= 6 valid epochs", "ok_ge6_epochs"), ("last valid epoch >= 2023", "ok_last_ge2023"),
              ("|block share(last) - share(2010)| <= 0.15 = T3 cohort", "ok_block_share_0.15")]
    rows = []
    for b, g in list(d.groupby("basin")) + [("ALL", d)]:
        for s, c in stages:
            rows.append({"basin": b, "stage": s, "n_cells": int(len(g) if c is None else g[c].sum())})
        cm = common[common.basin == b] if b != "ALL" else common
        rows.append({"basin": b, "stage": "common cohort (complete E7 features; used for modelling)",
                     "n_cells": int(len(cm))})
        for k, u in units.items():
            uu = u[u.basin == b] if b != "ALL" else u
            rows.append({"basin": b, "stage": f"{k} units (>= {MIN_CELLS} common-cohort cells)",
                         "n_cells": int(len(uu))})
    return pd.DataFrame(rows)


def epoch_coverage(d: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for b, g in list(d.groupby("basin")) + [("ALL", d)]:
        for y in EPOCHS:
            rows.append({"basin": b, "epoch": y, "n_panel": len(g), "n_valid_ge_0.9": int(g[f"valid_{y}"].sum()),
                         "frac_valid": float(g[f"valid_{y}"].mean())})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------------ reliability
def sb_rho(r: float) -> float:
    return float(2 * r / (1 + r)) if np.isfinite(r) and r > -1 else float("nan")


def corr_stats(a: np.ndarray, b: np.ndarray, groups=None, n_boot: int = 1000) -> dict:
    from scipy.stats import pearsonr, spearmanr
    a, b = np.asarray(a, float), np.asarray(b, float)
    ok = np.isfinite(a) & np.isfinite(b)
    a, b = a[ok], b[ok]
    r = float(pearsonr(a, b)[0])
    out = {"n": int(len(a)), "pearson_r": r, "spearman_rank_r": float(spearmanr(a, b)[0]), "sb_rho": sb_rho(r),
           "sd_a": float(a.std()), "sd_b": float(b.std())}
    if groups is not None and len(np.unique(np.asarray(groups)[ok])) > 5:
        df = pd.DataFrame({"a": a, "b": b, "g": np.asarray(groups)[ok]})
        rs = []
        for idx in M._resample_indices(df, "g", n_boot, 0):
            if a[idx].std() > 0 and b[idx].std() > 0:
                rs.append(np.corrcoef(a[idx], b[idx])[0, 1])
        rs = np.asarray(rs)
        out.update({"pearson_lo90": float(np.quantile(rs, 0.05)), "pearson_hi90": float(np.quantile(rs, 0.95)),
                    "sb_rho_lo90": sb_rho(float(np.quantile(rs, 0.05))),
                    "sb_rho_hi90": sb_rho(float(np.quantile(rs, 0.95)))})
    return out


def reliability_table(cells: pd.DataFrame, label: str, variant: str) -> pd.DataFrame:
    """Split-half and temporal-stability correlations at cell, segment and 1 km scales (and per basin at cell scale)."""
    rows = []
    for kind, ca, cb, na, nb in (("split_half A vs B", "slope_A", "slope_B", "n_valid_A", "n_valid_B"),
                                 ("temporal 2010-2017 vs 2017-2025", "slope_early", "slope_late", "n_valid_early",
                                  "n_valid_late")):
        c = cells[(cells[na] >= MIN_HALF_EPOCHS) & (cells[nb] >= MIN_HALF_EPOCHS)].copy()
        c["_a"], c["_b"] = c[ca], c[cb]
        cell = {"cell": c}
        cell["seg"] = L.aggregate_units(c.assign(block=c.block), "seg", "_a", ["_b"])
        cell["1km"] = L.aggregate_units(c, "blk", "_a", ["_b"])
        for scale, g in cell.items():
            a = g["_a"].to_numpy() if scale == "cell" else g["y"].to_numpy()
            b = g["_b"].to_numpy()
            grp = g["block"].to_numpy() if scale == "cell" else g["grp"].to_numpy()
            for basin in ("ALL",) + (BASINS if scale == "cell" else ()):
                m = np.ones(len(g), bool) if basin == "ALL" else (g.basin == basin).to_numpy()
                s = corr_stats(a[m], b[m], grp[m])
                rows.append({"variant": variant, "cohort": label, "analysis": kind, "scale": scale, "basin": basin,
                             **s, "r2_ceiling_approx": s["sb_rho"] if kind.startswith("split") else np.nan,
                             "n_units_or_cells": int(m.sum())})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------------ frames
def add_domain(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["domain"] = np.where(df[FETCH_COL].to_numpy(float) >= EDGE_FETCH_M, "EDGE", "INTERIOR")
    return df


def model_frames(cells: pd.DataFrame, feats_all: list[str]) -> dict[str, pd.DataFrame]:
    """Cell / segment / 1 km frames with y = T3, grp, oil_mode, n_cells, domain, w (inverse-variance weight)."""
    c = cells.copy()
    floor = float(np.quantile((c.t3_se ** 2).to_numpy(), 0.05))
    c["se2f"] = np.maximum(c.t3_se ** 2, floor)
    cols = sorted(set(feats_all) | {P_COL, FETCH_COL, "se2f"})
    out = {"T3-cell": L.cell_frame(c, "t3"),
           "T3-seg": L.aggregate_units(c, "seg", "t3", cols),
           "T3-1km": L.aggregate_units(c, "blk", "t3", cols)}
    for k, d in out.items():
        d = add_domain(d)
        d["w"] = 1.0 / d.se2f if k == "T3-cell" else d.n_cells / d.se2f
        keep = ["unit", "basin", "grp", "oil_mode", "n_cells", "domain", "w", "y"] + cols
        out[k] = d[list(dict.fromkeys(keep))].reset_index(drop=True)
    return out


# ------------------------------------------------------------------------------------------------ models
class PMEdge(L.PM2):
    """EDGE base: R = c P_onshore^m, m in [0.5, 2], log-space bounded LS on R > 0 rows (PM2 with k removed)."""

    @staticmethod
    def _design(df):
        P = np.maximum(df[P_COL].to_numpy(float), 1e-9)
        return np.column_stack([np.ones(len(df)), np.log(P)])

    def fit(self, train, spec):
        from scipy.optimize import lsq_linear
        y = train[spec.target].to_numpy(float)
        pos = y > 0
        if pos.sum() < 10:
            raise ValueError("PM-D EDGE needs at least 10 training rows with R > 0")
        r = lsq_linear(self._design(train)[pos], np.log(y[pos]),
                       bounds=([-np.inf, self.M_BOUNDS[0]], [np.inf, self.M_BOUNDS[1]]))
        self.theta_ = r.x
        self.n_pos_ = int(pos.sum())
        return self

    def describe(self):
        return {"log_c": float(self.theta_[0]), "m": float(self.theta_[1]), "n_pos": self.n_pos_}


class PMD(mb.Model):
    """Domain process model. Domain = fetch_mean16_m >= 1000 m. Per domain: process base + HGBR_L1 residual learner
    (E6 features, unconstrained) fitted to INNER out-of-fold base residuals (never in-sample)."""

    def fit(self, train, spec):
        self.spec_ = spec
        dom = np.where(train[FETCH_COL].to_numpy(float) >= EDGE_FETCH_M, "EDGE", "INTERIOR")
        self.parts_ = {}
        for name in ("EDGE", "INTERIOR"):
            self.parts_[name] = self._fit_domain(name, train[dom == name], spec)
        return self

    @staticmethod
    def base_factory(name: str, spec):
        if name == "EDGE":
            return PMEdge, spec
        s = dataclasses.replace(spec, features=tuple(INTERIOR_FEATS), monotone=dict(INTERIOR_MONO))
        return (lambda: mb.HGBRModel(features=INTERIOR_FEATS)), s

    def _fit_domain(self, name, tr, spec):
        tr = tr.reset_index(drop=True)
        fac, sb = self.base_factory(name, spec)
        y = tr[spec.target].to_numpy(float)
        oof = np.empty(len(tr))
        for a, b in mb.grouped_folds(tr[spec.block_col].to_numpy(), spec.inner_splits):
            m = fac().fit(tr.iloc[a], sb)
            oof[b] = y[b] - m.predict(tr.iloc[b].drop(columns=[spec.target]))
        base = fac().fit(tr, sb)
        rt = tr.copy()
        rt[spec.target] = oof
        res = mb.HGBRModel(monotone=False).fit(rt, spec)
        return base, res, int(len(tr))

    def predict(self, Xd):
        dom = np.where(Xd[FETCH_COL].to_numpy(float) >= EDGE_FETCH_M, "EDGE", "INTERIOR")
        out = np.zeros(len(Xd))
        for name, (base, res, _) in self.parts_.items():
            idx = dom == name
            if idx.any():
                sub = Xd[idx]
                out[idx] = base.predict(sub) + res.predict(sub)
        return out

    def describe(self):
        return {k: v[2] for k, v in self.parts_.items()} | {"edge_m": float(self.parts_["EDGE"][0].theta_[1])}


def _w(df, spec=None):
    return df["w"].to_numpy(float)


class WOLS(mb.OLSModel):
    def fit(self, train, spec):
        X, y = self._setup(train, spec)
        sw = np.sqrt(_w(train))
        A = np.column_stack([np.ones(len(X)), X])
        self.beta_, *_ = np.linalg.lstsq(A * sw[:, None], y * sw, rcond=None)
        return self


class WHGBR(mb.HGBRModel):
    def fit(self, train, spec):
        X, y = self._setup(train, spec)
        self.cst_ = mb._monotone(spec, self.features_) if self.monotone else None
        self.models_ = {0.5: self._one(spec, self.cst_).fit(X, y, sample_weight=_w(train))}
        return self


class WET(mb.ForestModel):
    def fit(self, train, spec):
        from sklearn.ensemble import ExtraTreesRegressor
        X, y = self._setup(train, spec)
        self.model_ = ExtraTreesRegressor(random_state=spec.seed, **self.params).fit(X, y, sample_weight=_w(train))
        return self


def arm_table(weighted: bool = False) -> dict:
    """arm name -> (features, factory, family, model, hindcast)."""
    fams = make_families()
    base = {"OLS": WOLS if weighted else mb.OLSModel,
            "HGBR_L1_Mono": WHGBR if weighted else mb.HGBRModel,
            "ExtraTrees": (lambda: WET("et", **L.ET_PARAMS)) if weighted else (lambda: mb.ForestModel("et", **L.ET_PARAMS))}
    arms = {}
    for fam, feats in fams.items():
        if weighted and fam == "E7":
            continue
        for k, v in base.items():
            arms[f"{fam}:{k}"] = (feats, v, fam, k, fam == "E7")
    if not weighted:
        arms["E6:PM-D"] = (fams["E6"], PMD, "E6", "PM-D", False)
    return arms


def make_spec(feats):
    return mb.TaskSpec(features=tuple(feats), target="y", block_col="grp", class_col=None, monotone=dict(MONO),
                       inner_splits=5, seed=SEED)


# ------------------------------------------------------------------------------------------------ protocols
def make_folds(df: pd.DataFrame, protocol: str):
    if protocol == "LOBO":
        return [(b, df.iloc[tr], df.iloc[te]) for b, tr, te in L.lobo_folds(df)]
    if protocol == "interp":
        out = []
        for b in sorted(df.basin.unique()):
            g = df[df.basin == b]
            for k, (tr, te) in enumerate(mb.grouped_folds(g.grp.to_numpy(), 5)):
                train, test = g.iloc[tr], g.iloc[te]
                assert not set(train.grp) & set(test.grp), "group leakage in interpolation fold"
                out.append((f"{b}|{k}", train, test))
        return out
    raise ValueError(protocol)


def run_protocol(df: pd.DataFrame, arms: dict, protocol: str, n_jobs: int = 4) -> pd.DataFrame:
    from joblib import Parallel, delayed
    jobs = [(name, a[1], train, test, make_spec(a[0]), fold) for fold, train, test in make_folds(df, protocol)
            for name, a in arms.items()]
    parts = Parallel(n_jobs=min(n_jobs, 4), backend="loky")(delayed(L._fit_predict)(*j) for j in jobs)
    P = pd.concat(parts, ignore_index=True)
    P["y"] = df.y.reindex(P.row).to_numpy()
    for c in ("unit", "basin", "grp", "oil_mode", "domain", "n_cells"):
        P[c] = df[c].reindex(P.row).to_numpy()
    return P


# ------------------------------------------------------------------------------------------------ scoring
COMP = "E0:OLS"


def leaderboard(P: pd.DataFrame, df: pd.DataFrame, arms: dict, n_boot: int, meta: dict) -> pd.DataFrame:
    out = []
    for scope in ("full", "EDGE", "INTERIOR"):
        Ps = P if scope == "full" else P[P.domain == scope]
        if Ps.empty or Ps.groupby("model").size().min() < 20:
            continue
        T = L.arm_metrics(Ps, COMP, df, n_boot=n_boot)
        T["scope"] = scope
        out.append(T)
    T = pd.concat(out, ignore_index=True)
    T["family"] = T.arm.map(lambda a: arms[a][2])
    T["model"] = T.arm.map(lambda a: arms[a][3])
    T["hindcast"] = T.arm.map(lambda a: bool(arms[a][4]))
    T["forecast_time_available"] = ~T.hindcast
    for k, v in meta.items():
        T[k] = v
    return T


def conformal_preds(df, arms, names, n_jobs):
    out = []
    for name in names:
        spec = make_spec(arms[name][0])
        res = mb.run_outer_cv(df, spec, {name: arms[name][1]}, "basin", folds=list(BASINS),
                              conformal_schemes=("cross",), calib_col="basin", n_jobs=min(n_jobs, 4))
        P = mb.collect_predictions(res, df, spec).rename(columns={"cross_lo": "lo", "cross_hi": "hi"})
        out.append(P[["row", "model", "pred", "lo", "hi"]])
    return pd.concat(out, ignore_index=True)


def gate_arms(df, P_lobo, arms, chosen: dict, n_jobs):
    names = [COMP] + [a for a in chosen if a != COMP]
    C = conformal_preds(df, arms, names, n_jobs)
    meta = df[["y", "grp", "basin", "oil_mode"]]
    ref = C[C.model == COMP].set_index("row").sort_index().join(meta)
    rows = []
    for a, track in chosen.items():
        p = C[C.model == a].set_index("row").sort_index().join(meta)
        q = P_lobo[P_lobo.model == a].set_index("row").sort_index().pred
        assert np.allclose(p.pred.to_numpy(), q.to_numpy(), atol=1e-6, rtol=1e-6), f"non-reproducible: {a}"
        r = L.gate_row(a, p, ref)
        r["track"] = track
        rows.append(r)
    return rows


def weighted_sensitivity(df, P_unw, n_jobs, tname):
    arms_w = arm_table(weighted=True)
    P_w = run_protocol(df, arms_w, "LOBO", n_jobs)
    w = df.w
    rows = []
    for a in arms_w:
        s_w = P_w[P_w.model == a].set_index("row").sort_index()
        s_u = P_unw[P_unw.model == a].set_index("row").sort_index()
        ww = w.reindex(s_w.index).to_numpy()
        f = lambda s, wt=None: M.regression_metrics(s.y.to_numpy(), s.pred.to_numpy(), weights=wt)["r2"]
        rows.append({"target": tname, "arm": a, "n": len(s_w), "r2_wfit_wscore": f(s_w, ww),
                     "r2_unwfit_wscore": f(s_u, ww), "r2_wfit_unwscore": f(s_w), "r2_unwfit_unwscore": f(s_u)})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------------ driver
def _write(df: pd.DataFrame, name: str, gz: bool = False):
    df.to_csv(OUT / (name + (".gz" if gz else "")), index=False, lineterminator="\n", float_format="%.6g")


def best_arm(T: pd.DataFrame, hindcast: bool) -> str:
    g = T[(T.scope == "full") & (T.protocol == "LOBO") & (T.hindcast == hindcast) & (T.arm != COMP)]
    return g.loc[g.r2.idxmax(), "arm"]


def run_variant(variant: str, feat_panel: pd.DataFrame, n_jobs: int, n_boot: int, summary: dict) -> dict:
    t0 = time.time()
    tag = "" if variant == "qc010" else "_qc020"
    fams = make_families()
    feats_all = sorted(set(fams["E7"]))
    d = build_t3(feat_panel, variant)
    cohort = d[d.in_cohort].reset_index(drop=True)
    common = cohort[cohort[feats_all].notna().all(axis=1)].reset_index(drop=True)
    frames = model_frames(common, feats_all)
    full_frames = model_frames(cohort[cohort[sorted(set(fams["E2"]))].notna().all(axis=1)].reset_index(drop=True),
                               sorted(set(fams["E2"])))
    att = attrition_table(d, common, {k.replace("T3-", ""): v for k, v in frames.items() if k != "T3-cell"}) \
        .assign(variant=variant)
    rel = pd.concat([reliability_table(cohort, "T3 cohort", variant),
                     reliability_table(common, "common cohort", variant)], ignore_index=True)
    cov = epoch_coverage(d).assign(variant=variant)
    _write(att, f"attrition{tag}.csv")
    _write(rel, f"reliability{tag}.csv")
    _write(cov, f"epoch_coverage{tag}.csv")
    sd = {k: float(v.y.std()) for k, v in frames.items()}
    info = {"n_cohort": int(len(cohort)), "n_common": int(len(common)), "n_units": {k: int(len(v)) for k, v in frames.items()},
            "target_sd": sd, "target_mean": {k: float(v.y.mean()) for k, v in frames.items()},
            "domain_counts": {k: v.domain.value_counts().to_dict() for k, v in frames.items()},
            "domain_counts_by_basin": {k: {f"{a}|{b}": int(n) for (a, b), n in v.groupby(["basin", "domain"]).size().items()}
                                       for k, v in frames.items()}}
    arms = arm_table()
    lb, gates, preds, sens = [], [], [], []
    for tname, df in frames.items():
        for proto in ("LOBO", "interp"):
            label = "LOBO (transfer)" if proto == "LOBO" else \
                "within-basin 2 km-block/unit 5-fold (INTERPOLATION, not transfer)"
            P = run_protocol(df, arms, proto, n_jobs)
            T = leaderboard(P, df, arms, n_boot, {"variant": variant, "target": tname, "protocol": proto,
                                                  "protocol_label": label, "cohort": "common"})
            lb.append(T)
            P = P.assign(variant=variant, target=tname, protocol=proto, cohort="common")
            preds.append(P)
            print(variant, tname, proto, "done", round(time.time() - t0), "s", flush=True)
            if proto == "LOBO":
                if variant == "qc010":
                    bf, bh = best_arm(T, False), best_arm(T, True)
                    for r in gate_arms(df, P, arms, {bf: "best forecast arm", bh: "best hindcast arm (E7)",
                                                     COMP: "comparator"}, n_jobs):
                        r.update({"variant": variant, "target": tname, "protocol": "LOBO", "scope": "full",
                                  "selection": "post-selection best arm by pooled LOBO R2 (same cells)"})
                        gates.append(r)
                    sens.append(weighted_sensitivity(df, P, n_jobs, tname))
        # supplementary: full T3 cohort (no CRMS completeness requirement), NaN-free families, cell target only
    fdf = full_frames["T3-cell"]
    arms_f = {k: v for k, v in arms.items() if v[2] in ("E0", "E2")}
    Pf = run_protocol(fdf, arms_f, "LOBO", n_jobs)
    Tf = leaderboard(Pf, fdf, arms_f, n_boot, {"variant": variant, "target": "T3-cell", "protocol": "LOBO",
                                               "protocol_label": "LOBO (transfer)", "cohort": "T3_full"})
    lb.append(Tf)
    info["n_T3_full_cell"] = int(len(fdf))
    LB = pd.concat(lb, ignore_index=True)
    _write(LB, f"leaderboard{tag}.csv")
    _write(LB[~LB.hindcast], f"leaderboard_forecast{tag}.csv")
    _write(LB[LB.hindcast], f"leaderboard_hindcast{tag}.csv")
    if gates:
        _write(pd.DataFrame(gates), f"gates{tag}.csv")
        _write(pd.concat(sens, ignore_index=True), f"sensitivity_weighted{tag}.csv")
    allp = pd.concat(preds, ignore_index=True)
    keep = ["variant", "target", "protocol", "cohort", "model", "fold", "unit", "basin", "grp", "domain", "n_cells",
            "y", "pred"]
    _write(allp[keep], f"heldout_predictions{tag}.csv", gz=True)
    info.update({"runtime_s": round(time.time() - t0), "attrition": att.to_dict("records")})
    return info


def independent_recompute(variant: str = "qc010") -> list[dict]:
    """sklearn r2_score on the saved held-out predictions, for the best arms (LOBO full scope per target and track)
    and the best interpolation arm per target, against the leaderboard value."""
    from sklearn.metrics import r2_score
    tag = "" if variant == "qc010" else "_qc020"
    lb = pd.read_csv(OUT / f"leaderboard{tag}.csv")
    P = pd.read_csv(OUT / f"heldout_predictions{tag}.csv.gz")
    rows = []
    sel = lb[(lb.scope == "full") & (lb.cohort == "common")]
    for (t, proto), g in sel.groupby(["target", "protocol"]):
        picks = {"best_forecast": g[~g.hindcast].sort_values("r2").iloc[-1], "best_hindcast": g[g.hindcast].sort_values("r2").iloc[-1],
                 "comparator_E0_OLS": g[g.arm == COMP].iloc[0]}
        for k, r in picks.items():
            s = P[(P.target == t) & (P.protocol == proto) & (P.model == r.arm) & (P.cohort == "common")]
            rows.append({"target": t, "protocol": proto, "track": k, "arm": r.arm, "n": int(len(s)),
                         "r2_leaderboard": float(r.r2), "r2_sklearn": float(r2_score(s.y, s.pred)),
                         "abs_diff": abs(float(r.r2) - float(r2_score(s.y, s.pred)))})
    return rows


def main(n_jobs: int = 4) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    panel = X.load().reset_index(drop=True)
    proc = pd.read_csv(PROC).drop(columns=["basin", "ix", "iy", "cell_2km", "lat", "lon"])
    panel = panel.merge(proc, on="cell", how="left", validate="1:1")
    assert panel[F123].notna().all().all(), "F1-F3 incomplete"
    summary = {"experiment": "X-LT3", "n_panel": int(len(panel)), "epochs": list(EPOCHS), "half_A": list(HALF_A),
               "half_B": list(HALF_B), "deviations": DEVIATIONS, "families": make_families(),
               "monotone": MONO, "interior_features": INTERIOR_FEATS, "edge_fetch_m": EDGE_FETCH_M,
               "label": ("post-selection gate evaluation on the same cells; no promotion possible; Texas hold-out "
                         "unspent; E7 is HINDCAST (storm forcing realised in the target window), never a forecast; "
                         "interpolation is not transfer")}
    summary["identity_2010_2015_vs_p2_max_abs_diff"] = L.check_2010_2015_identity(panel)
    summary["qc010"] = run_variant("qc010", panel, n_jobs, 2000, summary)
    summary["qc020"] = run_variant("qc020", panel, n_jobs, 1000, summary)
    summary["independent_r2_recompute_qc010"] = independent_recompute("qc010")
    summary["independent_r2_recompute_qc020"] = independent_recompute("qc020")
    summary["total_runtime_s"] = round(time.time() - t0)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=str) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(min(int(sys.argv[1]) if len(sys.argv) > 1 else 4, 4))
