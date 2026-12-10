"""V8.3 experiments X-LT1 and X-LT2 (pre-registered in docs/autonomous_v8_3/EXPERIMENT_REGISTER.csv, 2026-12-11).

X-LT1  Is a long-interval (2010-2023) or segment/1 km-scale retreat target more predictable than the 2010-2015 cell
       target?  Targets LT-cell, LT-seg, LT-1km on P-BENCH; repeatability 2010-2015 vs 2015-2023; models OLS,
       Spline_GAM_L1, HGBR_L1_Mono, ExtraTrees on E0 and E2 (X-P0/X-P1 machinery); LOBO primary, within-basin 2 km
       block 5-fold labelled interpolation; comparator E0 OLS on the same target; GP1-GP6 analogues; milestones.
X-LT2  Process laws PM1 (linear in onshore wave power, a >= 0), PM2 (power law with edge exposure), PM3 (PM1 + HGBR_L1
       residual learner on inner out-of-fold PM1 residuals, E2 features) on the same targets, plus the 2010-2015
       P-BENCH target for reference.

Decisions taken BEFORE any model was scored are listed in DEVIATIONS (also written to summary.json).
Outputs: results/v8_3_experiments/long_term/ (the task text names results/v8_3_experiments/long_term, nothing else).

Usage: python validation/v8_3_long_term.py [n_jobs<=4]
"""
from __future__ import annotations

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
import v8_3_physical_experiments as X  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "long_term"
LT_DIR = ROOT / "data" / "external" / "v8_3_naip_lt"
P2_DIR = ROOT / "data" / "external" / "p2"
SEED, N_BOOT = mb.DEFAULT_SEED, 2000
BASINS = X.BASINS
P_COL = "wave_power_onshore_w_m"
EDGE_COL = "edge_px_density_250m_per_km2"
MILESTONES = (0.25, 0.40, 0.60, 0.70)
MIN_CELLS = 5
ET_PARAMS = dict(n_estimators=300, max_depth=6, min_samples_leaf=50, n_jobs=1, max_features=1.0)
FEATS_E0, FEATS_E2 = X.FAMILIES["E0"], X.FAMILIES["E2"]
AGG_COLS = sorted(set(FEATS_E2) | {P_COL, EDGE_COL})

DEVIATIONS = [
    "D1: the 2015-2023 rate used for repeatability is (land_2015 - land_2023) * 100 / years between the two flight "
    "dates on the LT-cell cohort (cells passing the 2010->2023 filters), i.e. no separate 2015->2023 block-share filter "
    "is applied. 2010-2015 rate = the P-BENCH `rate` column. Out-of-fold R2 is that of a univariate OLS "
    "y_1523 ~ rate_1015 (identity-prediction R2 is also reported).",
    "D2: a SCAT segment can span two basins (a segment code occurs in more than one basin). Units for LT-seg are "
    "(basin, segment) pairs so that every unit sits in exactly one LOBO fold; the >= 5 cells rule applies per unit.",
    "D3: LT-seg and LT-1km models are fitted to unit means of the E0/E2 predictors (and of the target); the inner "
    "tuning groups are the unit itself (segments) or the enclosing 2 km block (1 km blocks); the bootstrap groups are "
    "the same (cell and 1 km: 2 km block; segment: the unit).",
    "D4: PM2 exposure f(edge) = (edge_px_density_250m_per_km2)^k, exact form decided before running: "
    "log R = log c + m log P + k log(edge density), fitted on R > 0 rows by bounded least squares (scipy lsq_linear) with "
    "m in [0.5, 2] (registered) and k in [0, 2] (bound chosen by me: exposure must not reduce erosion). Predictions "
    "exp(log c) P^m edge^k for ALL rows (R <= 0 rows included in scoring); no smearing/back-transformation bias "
    "correction (geometric-mean prediction). The registered land-fraction proxy variant is not run.",
    "D5: PM3 reuses v8_3_physical_experiments.PhysResidual unchanged (power column = wave_power_onshore_w_m, "
    "inner OOF grouped by the arm's tuning group, HGBR_L1 residual learner with the spec's monotone terms on E2).",
    "D6: GP1-GP6 analogues reuse the gate_table formulas (comparator = E0 OLS on the same target). GP5 needs intervals: "
    "90% cross-conformal intervals (leave-one-basin-out calibration) are computed only for the arms that are gated "
    "(post-selection best LT1 arm, best LT2 arm, and the comparator). GP4 (heavy-oiling MAE) uses cells with "
    "max_oiling == Heavy, and for segment/block units those whose modal max_oiling is Heavy; not evaluable (None) with "
    "fewer than 30 such rows. Gates are evaluated on LOBO only (interpolation is never gated). All gate results are "
    "post-selection on the same cells and cannot support promotion; the Texas hold-out is untouched.",
    "D7: ExtraTrees uses mb.ForestModel('et', n_estimators=300, max_depth=6, min_samples_leaf=50, max_features=1.0) as "
    "in X-P1 (no inner tuning). Within-basin interpolation folds: mb.grouped_folds over 2 km blocks (cells) or over "
    "units (segments, 1 km blocks), per basin.",
    "D8: LT-cell cohort = P-BENCH cells with a 2023 record passing valid_fraction >= 0.9 and the 1 km block-share "
    "filter |share_2023 - share_2010| <= 0.15 (the 2010 edge/valid filters hold by P-BENCH construction). The 0.20 QC "
    "variant uses the *_qc020 files with identical filters.",
]


# ------------------------------------------------------------------------------------------------ targets
def lt_cell_rates(panel: pd.DataFrame, lt: pd.DataFrame, min_valid: float = 0.9, edge=(0.1, 0.9),
                  block_tol: float = 0.15) -> pd.DataFrame:
    """Per-cell long-term rate for panel cells that have an LT (year Y) record, with cumulative filter flags.

    rate_lt = (land_2010 - land_Y) * 100 / years(flight_2010 -> flight_Y), after the naip_edge_loss.cell_rates filters:
    0.1 <= land_2010 <= 0.9, valid >= 0.9 in both years, |block share Y - block share 2010| <= 0.15.
    rate_1523 = (land_2015 - land_Y) * 100 / years(flight_2015 -> flight_Y)  (repeatability companion)."""
    lt = lt.rename(columns={c: f"{c}_lt" for c in lt.columns if c != "cell"})
    d = panel.merge(lt, on="cell", how="left", validate="1:1").copy()
    d["has_lt"] = d.land_fraction_lt.notna()
    d["pass_edge"] = d.has_lt & d.land_fraction_2010.between(*edge)
    d["pass_valid"] = d.pass_edge & (d.valid_fraction_2010 >= min_valid) & (d.valid_fraction_lt >= min_valid)
    d["pass_block"] = d.pass_valid & ((d.block_land_fraction_lt - d.block_land_fraction_2010).abs() <= block_tol)
    t10 = pd.to_datetime(d.flight_date_2010)
    t15 = pd.to_datetime(d.flight_date_t)
    tl = pd.to_datetime(d.flight_date_lt)
    d["years_lt"] = (tl - t10).dt.days / 365.25
    d["years_1523"] = (tl - t15).dt.days / 365.25
    d["rate_lt"] = (d.land_fraction_2010 - d.land_fraction_lt) * 100 / d.years_lt
    d["rate_1523"] = (d.land_fraction_t - d.land_fraction_lt) * 100 / d.years_1523
    d["rate_1015"] = d["rate"]
    return d


def attrition_table(d: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for b, g in list(d.groupby("basin")) + [("ALL", d)]:
        rows.append({"basin": b, "n_panel": len(g), "has_record": int(g.has_lt.sum()),
                     "pass_edge_0.1_0.9": int(g.pass_edge.sum()), "pass_valid_0.9_both": int(g.pass_valid.sum()),
                     "pass_block_share_0.15": int(g.pass_block.sum())})
    return pd.DataFrame(rows)


def aggregate_units(cells: pd.DataFrame, kind: str, target: str, cols, min_cells: int = MIN_CELLS) -> pd.DataFrame:
    """Unweighted unit means over cells: kind 'seg' -> (basin, SCAT segment); 'blk' -> 1 km block (ix//10, iy//10)
    within the basin. Units with fewer than `min_cells` cells are dropped. Adds y (mean target), n_cells, basin,
    grp (inner/bootstrap group) and oil_mode (modal max_oiling)."""
    c = cells.copy()
    if kind == "seg":
        c["unit"] = c.basin.astype(str) + "|" + c.segment.astype(str)
        c["grp_tmp"] = c["unit"]
    elif kind == "blk":
        c["unit"] = (c.basin.astype(str) + "|" + (c.ix // 10).astype(int).astype(str) + "_" +
                     (c.iy // 10).astype(int).astype(str))
        c["grp_tmp"] = (c.basin.astype(str) + "|" + (c.ix // 20).astype(int).astype(str) + "_" +
                     (c.iy // 20).astype(int).astype(str))
    else:
        raise ValueError(kind)
    num = [target] + [k for k in cols if k != target]
    g = c.groupby("unit", sort=True)
    agg = g[num].mean()
    agg["n_cells"] = g.size()
    agg["basin"] = g.basin.first()
    agg["grp"] = g.grp_tmp.first()
    agg["oil_mode"] = g.max_oiling.agg(lambda s: s.astype(str).value_counts().idxmax())
    agg = agg[agg.n_cells >= min_cells].reset_index()
    return agg.rename(columns={target: "y"})


def cell_frame(cells: pd.DataFrame, target: str) -> pd.DataFrame:
    d = cells.copy()
    d["y"] = d[target]
    d["unit"] = d.cell
    d["grp"] = d.block                      # basin|2 km block (inner tuning, bootstrap)
    d["oil_mode"] = d.max_oiling.astype(str)
    d["n_cells"] = 1
    return d.reset_index(drop=True)


def build_targets(d: pd.DataFrame, keep_col: str = "pass_block") -> dict[str, pd.DataFrame]:
    c = d[d[keep_col]].reset_index(drop=True)
    cols = sorted(set(AGG_COLS) | {"rate_1015", "rate_1523"})
    return {"LT-cell": cell_frame(c, "rate_lt"),
            "LT-seg": aggregate_units(c, "seg", "rate_lt", cols),
            "LT-1km": aggregate_units(c, "blk", "rate_lt", cols)}


# ------------------------------------------------------------------------------------------------ models
class PM1(mb.Model):
    """R = a P + b, a >= 0, median (L1) fit; a < 0 -> a = 0, b = median (PhysResidual._phys_fit, reused)."""

    def fit(self, train, spec):
        self.b_, self.a_ = X.PhysResidual._phys_fit(train[P_COL].to_numpy(float), train[spec.target].to_numpy(float))
        return self

    def predict(self, Xd):
        return self.b_ + self.a_ * Xd[P_COL].to_numpy(float)

    def describe(self):
        return {"b": self.b_, "a": self.a_}


class PM2(mb.Model):
    """R = c P^m edge^k, log-space bounded LS on R > 0 rows; m in [0.5, 2], k in [0, 2]; predicts all rows."""

    M_BOUNDS, K_BOUNDS = (0.5, 2.0), (0.0, 2.0)

    @staticmethod
    def _design(df):
        P = np.maximum(df[P_COL].to_numpy(float), 1e-9)
        E = np.maximum(df[EDGE_COL].to_numpy(float), 1e-9)
        return np.column_stack([np.ones(len(df)), np.log(P), np.log(E)])

    def fit(self, train, spec):
        from scipy.optimize import lsq_linear
        y = train[spec.target].to_numpy(float)
        pos = y > 0
        if pos.sum() < 10:
            raise ValueError("PM2 needs at least 10 training rows with R > 0")
        A = self._design(train)[pos]
        r = lsq_linear(A, np.log(y[pos]), bounds=([-np.inf, self.M_BOUNDS[0], self.K_BOUNDS[0]],
                                                  [np.inf, self.M_BOUNDS[1], self.K_BOUNDS[1]]))
        self.theta_ = r.x
        self.n_pos_ = int(pos.sum())
        return self

    def predict(self, Xd):
        return np.exp(self._design(Xd) @ self.theta_)

    def describe(self):
        return {"log_c": float(self.theta_[0]), "m": float(self.theta_[1]), "k": float(self.theta_[2]),
                "n_pos": self.n_pos_}


def lt1_arms():
    base = {"OLS": mb.OLSModel,
            "Spline_GAM_L1": lambda: mb.QuantileLinear(spline=X.SPL, alpha_grid=(1e-4, 1e-3, 1e-2)),
            "HGBR_L1_Mono": mb.HGBRModel,
            "ExtraTrees": lambda: mb.ForestModel("et", **ET_PARAMS)}
    return {f"{fam}:{k}": (feats, v) for fam, feats in (("E0", FEATS_E0), ("E2", FEATS_E2)) for k, v in base.items()}


def lt2_arms():
    return {"PM1": (FEATS_E2, PM1), "PM2": (FEATS_E2, PM2),
            "PM3": (FEATS_E2, lambda: X.PhysResidual(power_col=P_COL))}


def make_spec(feats):
    return mb.TaskSpec(features=tuple(feats), target="y", block_col="grp", class_col=None,
                       monotone={"log_fetch": 1, "pre_rate": 1}, inner_splits=5, seed=SEED)


# ------------------------------------------------------------------------------------------------ protocols
def assert_disjoint(train: pd.DataFrame, test: pd.DataFrame, col: str = "basin") -> None:
    """No basin (or other group) may appear in both the training and test rows of a fold."""
    both = set(train[col]) & set(test[col])
    if both:
        raise AssertionError(f"leakage: {col} values in train and test: {sorted(both)}")


def lobo_folds(df: pd.DataFrame):
    """[(basin, train_idx, test_idx)] leave-one-basin-out; asserts disjointness."""
    out = []
    for b in sorted(df.basin.unique()):
        te = np.flatnonzero((df.basin == b).to_numpy())
        tr = np.flatnonzero((df.basin != b).to_numpy())
        assert_disjoint(df.iloc[tr], df.iloc[te])
        out.append((b, tr, te))
    return out


def _fit_predict(name, factory, train, test, spec, fold):
    m = factory().fit(train, spec)
    return pd.DataFrame({"row": test.index.to_numpy(), "model": name, "fold": fold,
                         "pred": np.asarray(m.predict(test.drop(columns=[spec.target])), float)})


def run_protocol(df: pd.DataFrame, arms: dict, protocol: str, n_jobs: int = 4) -> pd.DataFrame:
    """Held-out predictions for every arm (arm -> (features, factory)). protocol: 'LOBO' or 'interp'."""
    from joblib import Parallel, delayed
    n_jobs = min(n_jobs, 4)
    jobs = []
    if protocol == "LOBO":
        folds = [(b, df.iloc[tr], df.iloc[te]) for b, tr, te in lobo_folds(df)]
    elif protocol == "interp":
        folds = []
        for b in sorted(df.basin.unique()):
            g = df[df.basin == b]
            for k, (tr, te) in enumerate(mb.grouped_folds(g.grp.to_numpy(), 5)):
                train, test = g.iloc[tr], g.iloc[te]
                assert not set(train.grp) & set(test.grp), "group leakage in interpolation fold"
                folds.append((f"{b}|{k}", train, test))
    else:
        raise ValueError(protocol)
    for fold, train, test in folds:
        for name, (feats, fac) in arms.items():
            jobs.append((name, fac, train, test, make_spec(feats), fold))
    parts = Parallel(n_jobs=n_jobs, backend="loky")(delayed(_fit_predict)(*j) for j in jobs)
    P = pd.concat(parts, ignore_index=True)
    P["y"] = df.y.reindex(P.row).to_numpy()
    for c in ("unit", "basin", "grp", "oil_mode"):
        P[c] = df[c].reindex(P.row).to_numpy()
    return P


# ------------------------------------------------------------------------------------------------ metrics / gates
def arm_metrics(P: pd.DataFrame, comp: str, df: pd.DataFrame, n_boot: int = N_BOOT) -> pd.DataFrame:
    """Per-arm metrics with 90% cluster-bootstrap CI of R2 and of the R2 difference vs the comparator arm."""
    ref = P[P.model == comp].set_index("row").sort_index()
    rows = []
    for arm, s in P.groupby("model", sort=False):
        s = s.set_index("row").sort_index()
        r = M.regression_metrics(s.y.to_numpy(), s.pred.to_numpy())
        lo, hi, _ = M.bootstrap_ci(s.reset_index(), "y", "pred", "r2", group="grp", n_boot=n_boot, seed=0)
        row = {"arm": arm, "n": r["n"], "r2": r["r2"], "r2_lo90": lo, "r2_hi90": hi, "rmse": r["rmse"],
               "mae": r["mae"], "bias": r["bias"]}
        if arm == comp:
            row.update({"dR2_vs_E0_OLS": 0.0, "dR2_lo90": np.nan, "dR2_hi90": np.nan})
        else:
            j = pd.DataFrame({"y": ref.y, "a": s.pred, "b": ref.pred, "grp": ref.grp})
            dlo, dhi, dpt = M.paired_diff_ci(j, "y", "a", "b", "r2", "grp", n_boot=n_boot, seed=0)
            row.update({"dR2_vs_E0_OLS": dpt, "dR2_lo90": dlo, "dR2_hi90": dhi})
        for b, g in s.groupby("basin"):
            row[f"r2_{b}"] = M.regression_metrics(g.y.to_numpy(), g.pred.to_numpy())["r2"]
        for m in MILESTONES:
            row[f"reaches_{m:.2f}"] = bool(r["r2"] >= m)
        rows.append(row)
    return pd.DataFrame(rows)


def gate_row(arm: str, p: pd.DataFrame, ref: pd.DataFrame) -> dict:
    """GP1-GP6 analogues for one arm against the comparator. `p`, `ref` indexed by row, with y, pred, lo, hi, grp,
    basin, oil_mode (same rows). Formulas follow v8_3_physical_r2.gate_table."""
    y = ref.y.to_numpy()
    lo_t, hi_t = float(np.min(y)), float(np.max(y))
    span = hi_t - lo_t
    r = M.regression_metrics(y, p.pred.to_numpy(), lower=p.lo.to_numpy(), upper=p.hi.to_numpy())
    r0 = M.regression_metrics(y, ref.pred.to_numpy())
    j = pd.DataFrame({"y": y, "a": p.pred.to_numpy(), "b": ref.pred.to_numpy(), "grp": ref.grp.to_numpy()})
    dlo, dhi, dpt = M.paired_diff_ci(j, "y", "a", "b", "r2", "grp", n_boot=N_BOOT, seed=0)
    basin = {}
    for b in BASINS:
        m = (ref.basin == b).to_numpy()
        basin[b] = (M.regression_metrics(y[m], p.pred.to_numpy()[m])["rmse"],
                    M.regression_metrics(y[m], ref.pred.to_numpy()[m])["rmse"],
                    M.regression_metrics(y[m], p.pred.to_numpy()[m], lower=p.lo.to_numpy()[m],
                                         upper=p.hi.to_numpy()[m])["coverage"])
    hv = ref.oil_mode.eq("Heavy").to_numpy()
    if hv.sum() >= 30:
        mae_h = M.regression_metrics(y[hv], p.pred.to_numpy()[hv])["mae"]
        mae_h0 = M.regression_metrics(y[hv], ref.pred.to_numpy()[hv])["mae"]
        gp4 = bool(mae_h <= mae_h0 + 0.05)
    else:
        mae_h = mae_h0 = np.nan
        gp4 = None
    g = {"GP1_dR2_ci_above_0": bool(dlo > 0),
         "GP2_basin_rmse_within_2pct": all(v[0] <= 1.02 * v[1] for v in basin.values()),
         "GP3_mae_and_bias": bool(r["mae"] <= r0["mae"] and abs(r["bias"]) <= abs(r0["bias"]) + 0.05),
         "GP4_heavy_mae": gp4,
         "GP5_intervals": bool(0.85 <= r["coverage"] <= 0.95 and all(0.80 <= v[2] <= 0.97 for v in basin.values())),
         "GP6_plausible": bool(p.pred.min() >= lo_t - 0.5 * span and p.pred.max() <= hi_t + 0.5 * span)}
    pg = [g[k] for k in ("GP1_dR2_ci_above_0", "GP2_basin_rmse_within_2pct", "GP3_mae_and_bias", "GP4_heavy_mae",
                         "GP6_plausible")]
    return {"arm": arm, "n": r["n"], "r2": r["r2"], "dR2": dpt, "dR2_lo90": dlo, "dR2_hi90": dhi, "rmse": r["rmse"],
            "mae": r["mae"], "bias": r["bias"], "coverage": r["coverage"], "heavy_mae": mae_h,
            "heavy_mae_comparator": mae_h0, **{f"rmse_{b}": v[0] for b, v in basin.items()},
            **{f"rmse_cmp_{b}": v[1] for b, v in basin.items()},
            **{f"coverage_{b}": v[2] for b, v in basin.items()}, **g,
            "point_gates_pass": None if any(v is None for v in pg) else bool(all(pg)),
            "all_gates_pass": None if any(v is None for v in pg) else bool(all(pg) and g["GP5_intervals"])}


def conformal_preds(df: pd.DataFrame, arms: dict, names, n_jobs: int) -> pd.DataFrame:
    """LOBO predictions with 90% cross-conformal intervals for the named arms (and the comparator)."""
    out = []
    for name in names:
        feats, fac = arms[name]
        spec = make_spec(feats)
        res = mb.run_outer_cv(df, spec, {name: fac}, "basin", folds=list(BASINS), conformal_schemes=("cross",),
                              calib_col="basin", n_jobs=min(n_jobs, 4))
        P = mb.collect_predictions(res, df, spec).rename(columns={"cross_lo": "lo", "cross_hi": "hi"})
        out.append(P[["row", "model", "pred", "lo", "hi"]])
    return pd.concat(out, ignore_index=True)


def gate_arms(df: pd.DataFrame, P_lobo: pd.DataFrame, arms: dict, chosen: list[str], comp: str, n_jobs: int):
    C = conformal_preds(df, arms, [comp] + [a for a in chosen if a != comp], n_jobs)
    meta = df[["y", "grp", "basin", "oil_mode"]]
    ref = C[C.model == comp].set_index("row").sort_index().join(meta)
    rows = []
    for a in chosen:
        p = C[C.model == a].set_index("row").sort_index().join(meta)
        # the conformal pass must reproduce the leaderboard predictions
        q = P_lobo[P_lobo.model == a].set_index("row").sort_index().pred
        assert np.allclose(p.pred.to_numpy(), q.to_numpy(), atol=1e-6, rtol=1e-6), f"non-reproducible predictions: {a}"
        rows.append(gate_row(a, p, ref))
    return rows


# ------------------------------------------------------------------------------------------------ repeatability
def repeatability(units: dict[str, pd.DataFrame]) -> pd.DataFrame:
    from scipy.stats import pearsonr, spearmanr
    rows = []
    for name, u in units.items():
        a, b = u.rate_1015.to_numpy(float), u.rate_1523.to_numpy(float)
        k = np.isfinite(a) & np.isfinite(b)
        u = u[k].reset_index(drop=True)
        a, b = a[k], b[k]
        grp = u.grp.to_numpy() if name == "cell" else u.unit.to_numpy()
        oof = np.empty(len(b))
        for tr, te in mb.grouped_folds(grp, 5):
            sl, ic = np.polyfit(a[tr], b[tr], 1)
            oof[te] = ic + sl * a[te]
        r_oof = M.regression_metrics(b, oof)["r2"]
        r_id = M.regression_metrics(b, a)["r2"]
        rows.append({"level": name, "n": len(u), "pearson_r": pearsonr(a, b)[0], "spearman_rho": spearmanr(a, b)[0],
                     "r2_oof_ols": r_oof, "r2_identity": r_id, "sd_1015": a.std(), "sd_1523": b.std(),
                     "folds": "grouped 5-fold by 2 km block" if name == "cell" else "5-fold over units (grouped)"})
    return pd.DataFrame(rows)


def load_lt(variant: str, panel: pd.DataFrame) -> pd.DataFrame:
    suffix = "" if variant == "qc010" else "_qc020"
    parts = [pd.read_csv(LT_DIR / b / f"cell_land_by_year_2023{suffix}.csv") for b in BASINS]
    lt = pd.concat(parts, ignore_index=True)
    assert (lt.year == 2023).all()
    return lt.drop(columns=["year", "block"])


def check_2010_2015_identity(panel: pd.DataFrame) -> dict:
    """The panel's 2010/2015 land fractions must equal data/external/p2/<basin>/cell_land_by_year.csv."""
    mx = {}
    for b in BASINS:
        t = pd.read_csv(P2_DIR / b / "cell_land_by_year.csv")
        for yr, col in ((2010, "land_fraction_2010"), (2015, "land_fraction_t")):
            s = t[t.year == yr].set_index("cell").land_fraction
            g = panel[panel.basin == b].set_index("cell")[col]
            mx[f"{b}_{yr}"] = float((g - s.reindex(g.index)).abs().max())
    return mx


# ------------------------------------------------------------------------------------------------ driver
def _write(df: pd.DataFrame, name: str, gz: bool = False):
    df.to_csv(OUT / (name + (".gz" if gz else "")), index=False, lineterminator="\n", float_format="%.6g")


def run_variant(variant: str, panel: pd.DataFrame, n_jobs: int, out: dict) -> None:
    t0 = time.time()
    tag = "" if variant == "qc010" else "_qc020"
    d = lt_cell_rates(panel, load_lt(variant, panel))
    att = attrition_table(d).assign(variant=variant)
    targets = build_targets(d)
    n_seg_cross = int((panel.groupby("segment").basin.nunique() > 1).sum())
    out[variant] = {"attrition": att.to_dict("records"), "n_units": {k: int(len(v)) for k, v in targets.items()},
                    "n_segments_spanning_basins_in_panel": n_seg_cross}
    rep = repeatability({"cell": targets["LT-cell"], "seg": targets["LT-seg"], "1km": targets["LT-1km"]})
    rep["variant"] = variant
    ref_target = {"PB-cell-2010-2015": cell_frame(panel, "rate")} if variant == "qc010" else {}
    lt1, lt2, gates, preds = [], [], [], []
    a1, a2 = lt1_arms(), lt2_arms()
    for tname, df in {**targets, **ref_target}.items():
        is_ref = tname in ref_target
        for proto in ("LOBO", "interp"):
            label = "LOBO (transfer)" if proto == "LOBO" else "within-basin 2 km-block/unit 5-fold (INTERPOLATION, not transfer)"
            arms = {**({} if is_ref else a1), **a2}
            arms["E0:OLS"] = a1["E0:OLS"]
            P = run_protocol(df, arms, proto, n_jobs)
            P["variant"], P["target"], P["protocol"] = variant, tname, proto
            M_all = arm_metrics(P, "E0:OLS", df)
            M_all["variant"], M_all["target"], M_all["protocol"], M_all["protocol_label"] = variant, tname, proto, label
            lt1.append(M_all[M_all.arm.isin(a1)] if not is_ref else M_all[M_all.arm == "E0:OLS"])
            lt2.append(M_all[M_all.arm.isin(list(a2) + ["E0:OLS"])])
            preds.append(P)
            print(variant, tname, proto, "done", round(time.time() - t0), "s", flush=True)
            if proto == "LOBO":
                m = M_all.set_index("arm")
                best1 = m.loc[[a for a in a1 if a in m.index and a != "E0:OLS"]].r2.idxmax() if not is_ref else None
                best2 = m.loc[list(a2)].r2.idxmax()
                chosen = [a for a in (best1, best2) if a]
                for rw in gate_arms(df, P[P.protocol == "LOBO"], arms, chosen, "E0:OLS", n_jobs):
                    rw.update({"variant": variant, "target": tname, "protocol": "LOBO",
                               "experiment": "X-LT1" if rw["arm"] == best1 else "X-LT2",
                               "selection": "post-selection best arm by pooled LOBO R2 (same cells)"})
                    gates.append(rw)
    L1, L2 = pd.concat(lt1, ignore_index=True), pd.concat(lt2, ignore_index=True)
    _write(rep, f"repeatability{tag}.csv")
    _write(att, f"attrition{tag}.csv")
    _write(L1, f"leaderboard_lt1{tag}.csv")
    # LT2 leaderboard also carries the best LT1 arm per (target, protocol) for reference
    best_rows = []
    for (t, pr), g in L1.groupby(["target", "protocol"]):
        gg = g[g.arm != "E0:OLS"]
        if len(gg):
            best_rows.append(gg.loc[gg.r2.idxmax()].to_dict() | {"arm": "BEST_LT1:" + gg.loc[gg.r2.idxmax(), "arm"]})
    L2 = pd.concat([L2.drop_duplicates(["target", "protocol", "arm"]), pd.DataFrame(best_rows)], ignore_index=True)
    _write(L2, f"leaderboard_lt2{tag}.csv")
    _write(pd.DataFrame(gates), f"gates{tag}.csv")
    allp = pd.concat(preds, ignore_index=True)
    _write(allp.drop(columns=["row", "oil_mode"]).drop_duplicates(["target", "protocol", "model", "unit"]),
           f"heldout_predictions{tag}.csv", gz=True)
    out[variant]["repeatability"] = rep.to_dict("records")
    out[variant]["runtime_s"] = round(time.time() - t0)


def main(n_jobs: int = 4) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    panel = X.load().reset_index(drop=True)
    out = {"experiments": ["X-LT1", "X-LT2"], "n_panel": int(len(panel)), "deviations": DEVIATIONS,
           "identity_2010_2015_vs_p2_max_abs_diff": check_2010_2015_identity(panel), "n_boot": N_BOOT,
           "label": "post-selection gate evaluation on the same cells; no promotion possible; Texas hold-out unspent"}
    for variant in ("qc010", "qc020"):
        run_variant(variant, panel, n_jobs, out)
    (OUT / "summary.json").write_text(json.dumps(out, indent=1, default=str) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(min(int(sys.argv[1]) if len(sys.argv) > 1 else 4, 4))
