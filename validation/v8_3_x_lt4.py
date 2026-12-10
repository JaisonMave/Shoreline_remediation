"""V8.3 experiment X-LT4 (pre-registered in docs/autonomous_v8_3/EXPERIMENT_REGISTER.csv; decision D12 in
docs/autonomous_v8_3/DECISION_LOG.md, 2026-12-11).

Question: do SCAT 2010 oiling inputs (+OIL: oil_heavy, oil_moderate, oil_light one-hots) and/or a fixed training sample
weight of 3 on heavily oiled cells (+W; 1 otherwise; never tuned) remove the GP4 failure (heavy-oiled MAE worse than the
E0 OLS comparator) of X-LT1 without losing pooled accuracy?

Targets: X-LT1 LT-cell (2010-2023 rate; primary) and X-LT3 T3-cell (8-epoch trend; secondary), reusing their cohorts,
filters and folds.  Base arms: E2 HGBR_L1_Mono, E6 HGBR_L1_Mono, E2 OLS, E6 ExtraTrees; variants base, +OIL, +W,
+OIL+W; comparator E0 OLS.  Protocols: LOBO (primary, transfer) and within-basin 2 km-block 5-fold (INTERPOLATION).
Scoring is unweighted.  Every arm is reported; no winner is selected.

Decisions taken BEFORE any model was scored are listed in DEVIATIONS (also written to summary.json).
Outputs: results/v8_3_experiments/x_lt4/.  Usage: python validation/v8_3_x_lt4.py [n_jobs<=4]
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
import v8_3_long_term as L  # noqa: E402
import v8_3_x_lt3 as T  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "x_lt4"
SEED, N_BOOT = mb.DEFAULT_SEED, 2000
BASINS = X.BASINS
OIL = list(X.OIL)                                   # oil_heavy, oil_moderate, oil_light
HEAVY_WEIGHT = 3.0                                  # fixed by the registration; never tuned
WCOL = "w_oil"
COMP = "E0:OLS"
VARIANTS = ("", "+OIL", "+W", "+OIL+W")
BASE_ARMS = {"E2:HGBR_L1_Mono": ("E2", "HGBR_L1_Mono"), "E6:HGBR_L1_Mono": ("E6", "HGBR_L1_Mono"),
             "E2:OLS": ("E2", "OLS"), "E6:ExtraTrees": ("E6", "ExtraTrees")}
STRATA = ("heavy", "moderate", "light")

DEVIATIONS = [
    "D1 (cohorts, decided before scoring): X-LT1's LT-cell cohort carries E0/E2 features only and X-LT3's E6 family needs "
    "CRMS and process features that some cells lack.  LT-cell therefore runs as two cohort sets: 'LT-cell|E2cohort' = the "
    "unchanged X-LT1 qc010 cohort (pass_block; E2 arms and the E0 OLS comparator; this is the primary X-LT1 cohort) and "
    "'LT-cell|E6cohort' = the same cells restricted to complete E6 features (E6 arms and an E0 OLS comparator refitted on "
    "exactly those rows).  T3-cell runs one set 'T3-cell|common' = the unchanged X-LT3 qc010 common cohort (all four base "
    "arms and the comparator).  dR2 and the gates are always against the E0 OLS fitted on the same rows.  qc010 only "
    "(the 0.20 QC variant is not part of the registration).",
    "D2 (monotone constraints): LT-cell|E2cohort uses the X-LT1 constraints (log_fetch, pre_rate +1); the other sets use "
    "the X-LT3 MONO dict (log_fetch, pre_rate, log_wave_power_onshore, inundation_depth_m, crms_sy_flood_gs_pct +1, "
    "applied where the feature is in the family).  No constraint on oil columns.  As in X-LT3 D12 'Mono' only holds "
    "approximately with the absolute_error loss.",
    "D3 (weights): w = 3 for max_oiling == 'Heavy' (oil_heavy == 1), 1 otherwise, passed as sample_weight to "
    "HistGradientBoostingRegressor.fit, ExtraTreesRegressor.fit and sklearn LinearRegression.fit.  The unweighted OLS "
    "arms use mb.OLSModel (lstsq) as in X-LT1/X-LT3; the weighted OLS uses LinearRegression(sample_weight), which is "
    "mathematically identical when w = 1.  No arm in this experiment has inner hyper-parameter tuning (the models are "
    "the untuned X-LT1/X-LT3 configurations), so there is nothing to weight inside tuning; the cross-conformal "
    "calibration fits used for the GP5 intervals reuse the same weighted factories on inner training rows only.  The "
    "E0 OLS comparator is never weighted.  +W without +OIL still derives its weights from the SCAT column but does not "
    "give the oil columns to the model as features.",
    "D4 (scoring): all reported metrics are unweighted.  Oil strata come from the SCAT max_oiling: heavy = Heavy, "
    "moderate = Moderate, light = Light (Very_Light and NOO are in the pooled metrics only).  Heavy MAE/RMSE/bias are "
    "pooled over held-out heavy cells.  dHeavyMAE uses the same 2 km-block cluster bootstrap (seed 0, 2000 draws) "
    "restricted to heavy cells.  GP1-GP6 use v8_3_long_term.gate_row unchanged (GP4 needs >= 30 heavy rows); GP5 "
    "intervals are 90% cross-conformal (leave-one-basin-out calibration) for every LOBO arm.  Gates are post-selection "
    "on the same cells and cannot support promotion; the Texas hold-out is untouched.  Interpolation is never gated.",
    "D5 (predictions file): held-out predictions are stored as float32-precision text (%.5g) with the observed values "
    "and cluster metadata in a separate observed.csv.gz to stay under the size limit; the independent recomputation "
    "joins them.",
]


# ------------------------------------------------------------------------------------------------ weights, features
def sample_weights(df: pd.DataFrame) -> np.ndarray:
    """3 for heavily oiled cells (oil_heavy == 1), 1 otherwise."""
    return np.where(df["oil_heavy"].to_numpy(float) == 1.0, HEAVY_WEIGHT, 1.0)


def arm_features(base_feats: list[str], variant: str) -> list[str]:
    """Oil one-hots are appended only in the +OIL variants (never for base or +W)."""
    return list(base_feats) + (OIL if "+OIL" in variant else [])


def _w(df: pd.DataFrame) -> np.ndarray:
    return df[WCOL].to_numpy(float)


class WOLS(mb.OLSModel):
    """Weighted least squares through sklearn LinearRegression(sample_weight)."""

    def fit(self, train, spec):
        from sklearn.linear_model import LinearRegression
        X_, y = self._setup(train, spec)
        lr = LinearRegression().fit(X_, y, sample_weight=_w(train))
        self.beta_ = np.concatenate([[lr.intercept_], lr.coef_])
        return self


class WHGBR(mb.HGBRModel):
    def fit(self, train, spec):
        X_, y = self._setup(train, spec)
        self.cst_ = mb._monotone(spec, self.features_) if self.monotone else None
        self.models_ = {0.5: self._one(spec, self.cst_).fit(X_, y, sample_weight=_w(train))}
        return self


class WET(mb.ForestModel):
    def fit(self, train, spec):
        from sklearn.ensemble import ExtraTreesRegressor
        X_, y = self._setup(train, spec)
        self.model_ = ExtraTreesRegressor(random_state=spec.seed, **self.params).fit(X_, y, sample_weight=_w(train))
        return self


def model_factory(kind: str, weighted: bool):
    if kind == "OLS":
        return WOLS if weighted else mb.OLSModel
    if kind == "HGBR_L1_Mono":
        return WHGBR if weighted else mb.HGBRModel
    if kind == "ExtraTrees":
        return (lambda: WET("et", **L.ET_PARAMS)) if weighted else (lambda: mb.ForestModel("et", **L.ET_PARAMS))
    raise ValueError(kind)


def spec_for(mono: dict, feats) -> mb.TaskSpec:
    return mb.TaskSpec(features=tuple(feats), target="y", block_col="grp", class_col=None, monotone=dict(mono),
                       inner_splits=5, seed=SEED)


def build_arms(fams: dict[str, list[str]], base_arms: dict, mono: dict) -> dict:
    """arm name -> dict(feats, factory, spec, base, variant, family, kind).  Includes the E0 OLS comparator."""
    arms = {COMP: dict(feats=list(fams["E0"]), factory=mb.OLSModel, spec=spec_for(mono, fams["E0"]), base=COMP,
                       variant="", family="E0", kind="OLS")}
    for bname, (fam, kind) in base_arms.items():
        for v in VARIANTS:
            feats = arm_features(fams[fam], v)
            arms[bname + v] = dict(feats=feats, factory=model_factory(kind, "+W" in v), spec=spec_for(mono, feats),
                                   base=bname, variant=v, family=fam, kind=kind)
    return arms


# ------------------------------------------------------------------------------------------------ protocols
def make_folds(df: pd.DataFrame, protocol: str):
    """[(fold, train, test)].  LOBO: whole basins held out (asserted disjoint).  interp: within each basin, 2 km-block
    5-fold (asserted group-disjoint)."""
    return T.make_folds(df, protocol)


def fit_predict_job(name, factory, train, test, spec, fold):
    return L._fit_predict(name, factory, train, test, spec, fold)


def run_protocol(df: pd.DataFrame, arms: dict, protocol: str, n_jobs: int = 4) -> pd.DataFrame:
    from joblib import Parallel, delayed
    jobs = [(name, a["factory"], train, test, a["spec"], fold) for fold, train, test in make_folds(df, protocol)
            for name, a in arms.items()]
    parts = Parallel(n_jobs=min(n_jobs, 4), backend="loky")(delayed(fit_predict_job)(*j) for j in jobs)
    P = pd.concat(parts, ignore_index=True)
    P["y"] = df.y.reindex(P.row).to_numpy()
    for c in ("unit", "basin", "grp", "oil_mode", "oil_heavy", "oil_moderate", "oil_light"):
        P[c] = df[c].reindex(P.row).to_numpy()
    return P


# ------------------------------------------------------------------------------------------------ metrics
def stratum_mask(s: pd.DataFrame, stratum: str) -> np.ndarray:
    return s[f"oil_{stratum}"].to_numpy(float) == 1.0


def _paired(s: pd.DataFrame, other: pd.DataFrame, metric: str, mask: np.ndarray | None, n_boot: int):
    j = pd.DataFrame({"y": other.y.to_numpy(), "a": s.pred.reindex(other.index).to_numpy(),
                      "b": other.pred.to_numpy(), "grp": other.grp.to_numpy()})
    if mask is not None:
        j = j[mask]
    if len(j) < 2 or j.grp.nunique() < 2:
        return np.nan, np.nan, np.nan
    lo, hi, pt = M.paired_diff_ci(j, "y", "a", "b", metric, "grp", n_boot=n_boot, seed=0)
    return (np.nan if lo is None else lo), (np.nan if hi is None else hi), (np.nan if pt is None else pt)


def leaderboard(P: pd.DataFrame, arms: dict, meta: dict, n_boot: int = N_BOOT) -> pd.DataFrame:
    by = {a: g.set_index("row").sort_index() for a, g in P.groupby("model", sort=False)}
    comp = by[COMP]
    rows = []
    for arm, s in by.items():
        spec = arms[arm]
        r = M.regression_metrics(s.y.to_numpy(), s.pred.to_numpy())
        lo, hi, _ = M.bootstrap_ci(s.reset_index(), "y", "pred", "r2", group="grp", n_boot=n_boot, seed=0)
        row = {**meta, "arm": arm, "base_arm": spec["base"], "variant": spec["variant"] or "base",
               "family": spec["family"], "model": spec["kind"], "n_features": len(spec["feats"]),
               "oil_features": "+OIL" in spec["variant"], "weighted_fit": "+W" in spec["variant"],
               "n": r["n"], "r2": r["r2"], "r2_lo90": lo, "r2_hi90": hi, "rmse": r["rmse"], "mae": r["mae"],
               "bias": r["bias"]}
        for st in STRATA:
            m = stratum_mask(s, st)
            rr = M.regression_metrics(s.y.to_numpy()[m], s.pred.to_numpy()[m]) if m.any() else {}
            row.update({f"{st}_n": int(m.sum()), f"{st}_mae": rr.get("mae", np.nan),
                        f"{st}_rmse": rr.get("rmse", np.nan), f"{st}_bias": rr.get("bias", np.nan)})
        for b, g in s.groupby("basin"):
            row[f"r2_{b}"] = M.regression_metrics(g.y.to_numpy(), g.pred.to_numpy())["r2"]
        hv = stratum_mask(s, "heavy")
        for tag, ref_name in (("E0_OLS", COMP), ("base_arm", spec["base"])):
            if arm == ref_name:                      # an arm against itself: difference is exactly 0, no CI
                vals = (0.0, np.nan, np.nan, 0.0, np.nan, np.nan)
            else:
                ref = by[ref_name]
                lo2, hi2, pt = _paired(s, ref, "r2", None, n_boot)
                lo3, hi3, pt3 = _paired(s, ref, "mae", hv, n_boot)
                vals = (pt, lo2, hi2, pt3, lo3, hi3)
            row.update(dict(zip((f"dR2_vs_{tag}", f"dR2_vs_{tag}_lo90", f"dR2_vs_{tag}_hi90",
                                 f"dHeavyMAE_vs_{tag}", f"dHeavyMAE_vs_{tag}_lo90", f"dHeavyMAE_vs_{tag}_hi90"), vals)))
        rows.append(row)
    return pd.DataFrame(rows)


def conformal_preds(df: pd.DataFrame, arms: dict, names, n_jobs: int) -> pd.DataFrame:
    out = []
    for name in names:
        a = arms[name]
        res = mb.run_outer_cv(df, a["spec"], {name: a["factory"]}, "basin", folds=list(BASINS),
                              conformal_schemes=("cross",), calib_col="basin", n_jobs=min(n_jobs, 4))
        P = mb.collect_predictions(res, df, a["spec"]).rename(columns={"cross_lo": "lo", "cross_hi": "hi"})
        out.append(P[["row", "model", "pred", "lo", "hi"]])
    return pd.concat(out, ignore_index=True)


def gate_all(df: pd.DataFrame, P_lobo: pd.DataFrame, arms: dict, n_jobs: int) -> list[dict]:
    names = [COMP] + [a for a in arms if a != COMP]
    C = conformal_preds(df, arms, names, n_jobs)
    meta = df[["y", "grp", "basin", "oil_mode"]]
    ref = C[C.model == COMP].set_index("row").sort_index().join(meta)
    rows = []
    for a in names[1:]:
        p = C[C.model == a].set_index("row").sort_index().join(meta)
        q = P_lobo[P_lobo.model == a].set_index("row").sort_index().pred
        assert np.allclose(p.pred.to_numpy(), q.to_numpy(), atol=1e-6, rtol=1e-6), f"non-reproducible predictions: {a}"
        rows.append(L.gate_row(a, p, ref))
    return rows


# ------------------------------------------------------------------------------------------------ cohorts
def with_weights(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for k, v in (("oil_heavy", "Heavy"), ("oil_moderate", "Moderate"), ("oil_light", "Light")):
        df[k] = df.oil_mode.eq(v).astype(float)
    df[WCOL] = sample_weights(df)
    return df.reset_index(drop=True)


def build_sets(panel: pd.DataFrame) -> dict[str, dict]:
    fams = T.make_families()
    feats_all = sorted(set(fams["E7"]))
    # LT-cell (X-LT1 cohort, qc010)
    d = L.lt_cell_rates(panel, L.load_lt("qc010", panel))
    lt = with_weights(L.cell_frame(d[d.pass_block].reset_index(drop=True), "rate_lt"))
    e6_ok = lt[fams["E6"]].notna().all(axis=1)
    lt6 = lt[e6_ok].reset_index(drop=True)
    # T3-cell (X-LT3 common cohort, qc010)
    d3 = T.build_t3(panel, "qc010")
    cohort = d3[d3.in_cohort].reset_index(drop=True)
    common = cohort[cohort[feats_all].notna().all(axis=1)].reset_index(drop=True)
    t3 = T.model_frames(common, feats_all)["T3-cell"]
    t3 = with_weights(t3)
    mono_l1 = {"log_fetch": 1, "pre_rate": 1}
    f2 = {k: fams[k] for k in ("E0", "E2")}
    f6 = {k: fams[k] for k in ("E0", "E6")}
    return {
        "LT-cell|E2cohort": dict(target="LT-cell", df=lt, arms=build_arms(f2, {k: v for k, v in BASE_ARMS.items()
                                 if v[0] == "E2"}, mono_l1), primary=True),
        "LT-cell|E6cohort": dict(target="LT-cell", df=lt6, arms=build_arms(f6, {k: v for k, v in BASE_ARMS.items()
                                 if v[0] == "E6"}, T.MONO), primary=False),
        "T3-cell|common": dict(target="T3-cell", df=t3, arms=build_arms(
            {k: fams[k] for k in ("E0", "E2", "E6")}, BASE_ARMS, T.MONO), primary=False),
    }


def cohort_table(sets: dict) -> pd.DataFrame:
    rows = []
    for name, s in sets.items():
        df = s["df"]
        for b, g in list(df.groupby("basin")) + [("ALL", df)]:
            rows.append({"set": name, "target": s["target"], "basin": b, "n_cells": int(len(g)),
                         "n_heavy": int(g.oil_heavy.sum()), "n_moderate": int(g.oil_moderate.sum()),
                         "n_light": int(g.oil_light.sum()), "target_mean": float(g.y.mean()),
                         "target_sd": float(g.y.std())})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------------ driver
def _write(df: pd.DataFrame, name: str, gz: bool = False, fmt: str = "%.6g"):
    df.to_csv(OUT / (name + (".gz" if gz else "")), index=False, lineterminator="\n", float_format=fmt)


def independent_recompute() -> list[dict]:
    """sklearn r2_score / mean_absolute_error on the SAVED predictions for every LOBO arm of the primary set (and the
    other LOBO sets), compared with the leaderboard values."""
    from sklearn.metrics import mean_absolute_error, r2_score
    lb = pd.read_csv(OUT / "leaderboard.csv")
    P = pd.read_csv(OUT / "heldout_predictions.csv.gz")
    O = pd.read_csv(OUT / "observed.csv.gz")
    rows = []
    for _, r in lb[lb.protocol == "LOBO"].iterrows():
        s = P[(P.set == r["set"]) & (P.protocol == "LOBO") & (P.model == r.arm)].merge(
            O[O.set == r["set"]][["unit", "y", "oil_mode"]], on="unit", validate="m:1")
        h = s[s.oil_mode == "Heavy"]
        r2s, mh = float(r2_score(s.y, s.pred)), float(mean_absolute_error(h.y, h.pred))
        rows.append({"set": r["set"], "target": r.target, "arm": r.arm, "n": int(len(s)), "r2_leaderboard": float(r.r2),
                     "r2_sklearn": r2s, "r2_abs_diff": abs(r2s - float(r.r2)), "heavy_n": int(len(h)),
                     "heavy_mae_leaderboard": float(r.heavy_mae), "heavy_mae_sklearn": mh,
                     "heavy_mae_abs_diff": abs(mh - float(r.heavy_mae))})
    return rows


def main(n_jobs: int = 4) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    panel = X.load().reset_index(drop=True)
    proc = pd.read_csv(T.PROC).drop(columns=["basin", "ix", "iy", "cell_2km", "lat", "lon"])
    panel = panel.merge(proc, on="cell", how="left", validate="1:1")
    assert panel[T.F123].notna().all().all(), "F1-F3 incomplete"
    sets = build_sets(panel)
    ct = cohort_table(sets)
    _write(ct, "cohorts.csv")
    lbs, gates, preds, obs = [], [], [], []
    for name, s in sets.items():
        df, arms = s["df"], s["arms"]
        obs.append(df[["unit", "y", "basin", "grp", "oil_mode"]].assign(set=name))
        for proto in ("LOBO", "interp"):
            label = ("LOBO (transfer)" if proto == "LOBO" else
                     "within-basin 2 km-block 5-fold (INTERPOLATION, not transfer)")
            P = run_protocol(df, arms, proto, n_jobs)
            meta = {"set": name, "target": s["target"], "protocol": proto, "protocol_label": label,
                    "primary": bool(s["primary"] and proto == "LOBO")}
            lbs.append(leaderboard(P, arms, meta))
            preds.append(P.assign(set=name, protocol=proto)[["set", "protocol", "model", "fold", "unit", "pred"]])
            print(name, proto, "scored", round(time.time() - t0), "s", flush=True)
            if proto == "LOBO":
                for g in gate_all(df, P, arms, n_jobs):
                    g.update({"set": name, "target": s["target"], "protocol": "LOBO",
                              "base_arm": arms[g["arm"]]["base"], "variant": arms[g["arm"]]["variant"] or "base"})
                    gates.append(g)
                print(name, "gates done", round(time.time() - t0), "s", flush=True)
    LB = pd.concat(lbs, ignore_index=True)
    _write(LB, "leaderboard.csv")
    _write(pd.DataFrame(gates), "gates.csv")
    _write(pd.concat(preds, ignore_index=True), "heldout_predictions.csv", gz=True, fmt="%.5g")
    _write(pd.concat(obs, ignore_index=True), "observed.csv", gz=False)
    import gzip, shutil
    with open(OUT / "observed.csv", "rb") as fi, gzip.open(OUT / "observed.csv.gz", "wb") as fo:
        shutil.copyfileobj(fi, fo)
    (OUT / "observed.csv").unlink()
    summary = {"experiment": "X-LT4", "decision": "D12", "heavy_weight": HEAVY_WEIGHT, "n_boot": N_BOOT,
               "deviations": DEVIATIONS, "monotone_X_LT3": T.MONO, "oil_columns": OIL,
               "families": {k: v for k, v in T.make_families().items() if k in ("E0", "E2", "E6")},
               "cohorts": ct.to_dict("records"),
               "known_limitation": "501 of 552 heavy cells lie in Barataria (registered); under LOBO the Barataria fold "
                                   "learns any oiling effect from the 51 heavy cells elsewhere; interpolation is "
                                   "within-basin and not transfer",
               "label": "post-selection gate evaluation on the same cells; no promotion possible; Texas hold-out "
                        "unspent; no winner selected; interpolation is not transfer",
               "independent_recompute_lobo": independent_recompute(),
               "runtime_s": round(time.time() - t0)}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=str) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(min(int(sys.argv[1]) if len(sys.argv) > 1 else 4, 4))
