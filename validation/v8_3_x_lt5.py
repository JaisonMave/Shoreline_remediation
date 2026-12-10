"""V8.3 experiment X-LT5 (pre-registered in docs/autonomous_v8_3/EXPERIMENT_REGISTER.csv; decision D13 in
docs/autonomous_v8_3/DECISION_LOG.md, 2026-12-11).

Question: do pre-2010 land-loss history / neighbourhood-contagion predictors (HIST; USGS Couvillion 2018 land-area
composites 1985-2009, data/external/v8_3_history) together with the E6 process features, SCAT oiling one-hots and the
fixed heavy-cell weight (3) raise LOBO transfer R2 toward the T3 reliability ceiling (~0.67)?

Targets: T3-cell (primary, X-LT3 common cohort), T3-seg, T3-1km (unit means) and LT-cell (X-LT1 rate, E6 cohort); cohorts,
filters and folds are those of X-LT3 / X-LT4 and are unchanged.  Families: E6, E8 = E6 + oil one-hots + HIST,
E8_nooil = E6 + HIST.  Models: OLS, HGBR_L1_Mono (unweighted and +W), ExtraTrees (X-P1 parameters), STACK = fixed
equal-weight mean of the unweighted HGBR and the ExtraTrees predictions of the same family.  Protocols: LOBO (primary,
transfer) and within-basin 2 km-block 5-fold (secondary, INTERPOLATION; never gated).  Comparators: E0 OLS and the
E6 HGBR_L1_Mono (unweighted).  Every arm is reported; no winner is selected.

Everything decided before any model was scored is in DEVIATIONS (also written to summary.json).
Outputs: results/v8_3_experiments/x_lt5/.   Usage: python validation/v8_3_x_lt5.py [n_jobs<=4]
"""
from __future__ import annotations

import dataclasses
import gzip
import json
import re
import shutil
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
import v8_3_x_lt4 as F4  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "x_lt5"
HIST_CSV = ROOT / "data" / "external" / "v8_3_history" / "cell_history_features.csv"
REL_CSV = ROOT / "results" / "v8_3_experiments" / "x_lt3" / "reliability.csv"
SEED, N_BOOT = mb.DEFAULT_SEED, 2000
BASINS = X.BASINS
OIL = list(X.OIL)
COMP = "E0:OLS"
REF6 = "E6:HGBR_L1_Mono"                      # unweighted E6 HGBR, second comparator
CEILING = 0.67

HIST = ["hist_loss_rate_cell", "hist_loss_rate_250m", "hist_loss_rate_500m", "hist_loss_rate_1km",
        "hist_frac_converted_250m", "hist_frac_converted_500m", "hist_frac_converted_1km",
        "hist_dist_to_pre2010_loss_m", "hist_years_since_last_loss", "hist_any_loss_250m", "hist_land_frac_2009"]
# columns that can be NaN; OLS / ExtraTrees get training-fold median imputation + a missing indicator (HGBR: native NaN)
IMPUTE = ["hist_years_since_last_loss", "hist_frac_converted_250m", "hist_frac_converted_500m",
          "hist_frac_converted_1km"]
MONO_HIST = {c: 1 for c in HIST if c.startswith(("hist_loss_rate_", "hist_frac_converted_"))}
MONO = {**T.MONO, **MONO_HIST}                  # X-LT3 constraints + HIST (documented before scoring); others free
PRE_RATE_NOTE = ("pre_rate (part of E0 by design) = (Landsat land fraction epoch A, mid 1999.55 - epoch B, mid 2008.55) "
                 "x 100 / 9 yr from data/external/p2/<basin>/landsat_cell_fraction.csv "
                 "(validation/p2_basin_holdout.py load_basin; E.load_panel): a pre-2010 Landsat trend, not an outcome.")

# (suffix, kind, weighted); the registered arm list per family
ARM_KINDS = (("OLS", "OLS", False), ("HGBR_L1_Mono", "HGBR", False), ("HGBR_L1_Mono+W", "HGBR", True),
             ("ExtraTrees", "ET", False), ("STACK", "STACK", False))
FAMILY_ORDER = ("E6", "E8", "E8_nooil")

DEVIATIONS = [
    "D1 (WIS): the register lists WIS wave climate as optional.  It was reachable but no WIS features were built, so: "
    "WIS not used (no features built).",
    "D2 (monotone constraints, documented before scoring): MONO = the X-LT3 dictionary (log_fetch, pre_rate, "
    "log_wave_power_onshore, inundation_depth_m, crms_sy_flood_gs_pct = +1) plus +1 on every hist_loss_rate_* "
    "(cell, 250m, 500m, 1km) and every hist_frac_converted_* (250m, 500m, 1km).  hist_dist_to_pre2010_loss_m, "
    "hist_years_since_last_loss, hist_any_loss_250m and hist_land_frac_2009 and the oil one-hots are unconstrained.  "
    "Constraints apply only where the feature is in the arm's family.  As in X-LT3 D12 'Mono' is approximate with the "
    "absolute_error loss.  The same dictionary is used for all targets (LT-cell included, as X-LT4 D2 did for E6).",
    "D3 (NaN handling): HGBR uses native NaN handling (no imputation, no indicator).  OLS and ExtraTrees (also the "
    "ExtraTrees member of STACK) receive the training-fold median of each NaN-capable HIST column plus a 0/1 missing "
    "indicator miss_<col>, both fitted on training rows only inside every fold (also inside the conformal-calibration "
    "refits).  The registration names hist_years_since_last_loss; the three hist_frac_converted_* columns also contain "
    "NaN (0-0.6 %), so the identical rule is applied to them (decided before scoring).  Indicators are created for all "
    "four columns whenever the column is in the family (constant 0 if a training fold has no NaN).",
    "D4 (aggregation): HIST features of segment and 1 km units are unit means over the common-cohort cells "
    "(L.aggregate_units, pandas mean skipping NaN; NaN only if every cell is NaN).  Unit oil one-hots come from the "
    "modal SCAT class (oil_mode) of the unit and the +W weight is 3 for units whose modal class is Heavy (X-LT4 D3 "
    "rule applied to units; unit-level weights are a convention, decided before scoring).  Scoring is unweighted.",
    "D5 (cohorts): T3-cell/seg/1km use the X-LT3 qc010 common cohort (complete E7 features, so complete E6; no HIST "
    "requirement because HIST is NaN-tolerant).  LT-cell uses the X-LT1 qc010 pass_block cohort restricted to complete "
    "E6 features (X-LT4 'LT-cell|E6cohort').  qc010 only.  E0 OLS comparator and every arm are fitted and scored on "
    "exactly the same rows of each set.",
    "D6 (stack): STACK = 0.5 x HGBR_L1_Mono (unweighted, native NaN) + 0.5 x ExtraTrees (imputed) of the SAME family; "
    "equal weights, fixed, no fitted blending.  No +W stack was registered or run.  OLS and ExtraTrees have no +W arm "
    "(not registered).",
    "D7 (comparators and gates): dR2 vs E0 OLS (E0 features, same rows) and vs E6 HGBR_L1_Mono (unweighted) with a 90% "
    "2 km-block (unit for segments) cluster bootstrap, seed 0, 2000 draws.  GP1-GP6 analogues reuse "
    "v8_3_long_term.gate_row via X-LT4 gate_all against E0 OLS for every LOBO arm (90% cross-conformal intervals; "
    "GP4 needs >= 30 heavy rows, otherwise None).  Gates are post-selection on the same cells and cannot support "
    "promotion; the Texas hold-out is untouched; interpolation is never gated.",
    "D8 (context ratio): R2/rho uses the X-LT3 split-half Spearman-Brown rho of the common cohort (qc010) at the matching "
    "scale: cell 0.653137, seg 0.663107, 1km 0.711522 (LT-cell uses the cell rho although LT-cell is a different "
    "target and has no own reliability estimate); R2/0.67 is also given.  Context only: the rho carries its own "
    "uncertainty and a ratio above 1 is possible.",
    "D9 (permutation importance): reported after scoring for the best E8-family arm (E8 with oil one-hots; chosen by "
    "pooled LOBO R2 on T3-cell) as a descriptive reporting item, not a model-selection step: models refitted per LOBO "
    "fold on the training basins, each feature permuted within the held-out basin (10 repeats, seed 0), importance = "
    "drop in pooled held-out R2.  Correlated features share importance (permutation understates them).",
    "D10 (predictions file): held-out predictions are stored with %.5g text precision in heldout_predictions.csv.gz; "
    "observed values and strata in observed.csv.gz; the independent sklearn recomputation joins them.",
]


# ------------------------------------------------------------------------------------------------ leakage check
POST_YEAR = re.compile(r"(201[1-9]|202\d)")
HIST_YEAR = re.compile(r"hist_land_frac_(\d{4})")
EXEMPT = {"pre_rate"}


def leakage_violations(feats) -> list[str]:
    """Names that look like outcome-period quantities.  pre_rate is exempt (pre-2010 Landsat trend, part of E0 by design).
    hist_* columns are allowed only if they are in HIST (all computed from imagery up to 2009-11-14) and the only
    per-year fraction is 2009."""
    bad = []
    for f in feats:
        low = f.lower()
        if f in EXEMPT:
            continue
        if low.startswith("miss_"):                 # derived missing indicator: judge the underlying column
            low = low[5:]
            f = f[5:]
        if f.startswith("hist_"):
            m = HIST_YEAR.match(f)
            if f not in HIST or (m and m.group(1) != "2009") or POST_YEAR.search(f):
                bad.append(f)
            continue
        if (POST_YEAR.search(low) or low.startswith(("hind_", "lt_", "t3")) or "_t3" in low or re.search(r"(^|_)rate($|_)", low)
                or low in ("y", "rate_lt", "retreat") or "slope" in low or low.startswith("retro_")
                or "hind_" in low):
            bad.append(f)
    return bad


def assert_no_leakage(fams: dict[str, list[str]]) -> dict:
    out = {}
    for k, v in fams.items():
        bad = leakage_violations(v)
        assert not bad, f"outcome-period feature names in {k}: {bad}"
        assert len(v) == len(set(v)), f"duplicate features in {k}"
        out[k] = {"n_features": len(v), "violations": bad}
    return out


# ------------------------------------------------------------------------------------------------ models
class Imp(mb.Model):
    """Wrap a model: training-fold median imputation + missing indicator for the NaN-capable HIST columns in the
    feature list.  Medians are computed from the training rows only (fit) and re-used on any later frame (predict)."""

    def __init__(self, inner: mb.Model, cols=IMPUTE):
        super().__init__(None)
        self.inner, self.cols = inner, tuple(cols)

    def _tf(self, df: pd.DataFrame) -> pd.DataFrame:
        d = df.copy()
        for c in self.cols_:
            d["miss_" + c] = d[c].isna().astype(float)
            d[c] = d[c].fillna(self.med_[c])
        return d

    def fit(self, train, spec):
        self.cols_ = [c for c in self.cols if c in spec.features]
        self.med_ = {}
        for c in self.cols_:
            v = train[c].to_numpy(float)
            self.med_[c] = float(np.nanmedian(v)) if np.isfinite(v).any() else 0.0
        spec2 = dataclasses.replace(spec, features=tuple(spec.features) + tuple("miss_" + c for c in self.cols_))
        self.inner.fit(self._tf(train), spec2)
        return self

    def predict(self, X):
        return self.inner.predict(self._tf(X))


class Stack(mb.Model):
    """STACK = 0.5 x HGBR_L1_Mono (unweighted, native NaN) + 0.5 x ExtraTrees (imputed); fixed equal weights."""

    def fit(self, train, spec):
        self.h_ = mb.HGBRModel().fit(train, spec)
        self.e_ = Imp(mb.ForestModel("et", **L.ET_PARAMS)).fit(train, spec)
        return self

    def predict(self, X):
        return 0.5 * np.asarray(self.h_.predict(X), float) + 0.5 * np.asarray(self.e_.predict(X), float)


def model_factory(kind: str, weighted: bool):
    if kind == "OLS":
        return lambda: Imp(mb.OLSModel())
    if kind == "HGBR":
        return F4.WHGBR if weighted else mb.HGBRModel
    if kind == "ET":
        return lambda: Imp(mb.ForestModel("et", **L.ET_PARAMS))
    if kind == "STACK":
        return Stack
    raise ValueError(kind)


def make_families() -> dict[str, list[str]]:
    f = T.make_families()
    e6 = list(f["E6"])
    return {"E0": list(f["E0"]), "E6": e6, "E8": e6 + OIL + HIST, "E8_nooil": e6 + HIST}


def build_arms(fams: dict[str, list[str]], mono: dict = MONO) -> dict:
    arms = {COMP: dict(feats=fams["E0"], factory=mb.OLSModel, spec=F4.spec_for(mono, fams["E0"]), base=COMP,
                       variant="", family="E0", kind="OLS")}
    for fam in FAMILY_ORDER:
        for suffix, kind, w in ARM_KINDS:
            arms[f"{fam}:{suffix}"] = dict(feats=fams[fam], factory=model_factory(kind, w),
                                           spec=F4.spec_for(mono, fams[fam]), base=f"{fam}:{suffix}",
                                           variant="+W" if w else "", family=fam, kind=kind)
    return arms


# ------------------------------------------------------------------------------------------------ data / sets
def load_hist(panel: pd.DataFrame) -> pd.DataFrame:
    h = pd.read_csv(HIST_CSV)
    assert h.cell.is_unique and set(panel.cell) <= set(h.cell), "HIST does not cover the panel"
    chk = panel[["cell", "basin"]].merge(h[["cell", "basin"]], on="cell", suffixes=("", "_h"), validate="1:1")
    assert (chk.basin == chk.basin_h).all(), "basin mismatch between panel and HIST"
    return panel.merge(h[["cell"] + HIST], on="cell", how="left", validate="1:1")


def rho_table() -> dict[str, float]:
    r = pd.read_csv(REL_CSV)
    r = r[(r.variant == "qc010") & (r.cohort == "common cohort") & r.analysis.str.startswith("split")
          & (r.basin == "ALL")]
    return {row.scale: float(row.sb_rho) for row in r.itertuples()}


def build_sets(panel: pd.DataFrame) -> dict[str, dict]:
    fams = make_families()
    t3f = T.make_families()
    feats_all = sorted(set(t3f["E7"]))
    d3 = T.build_t3(panel, "qc010")
    cohort = d3[d3.in_cohort].reset_index(drop=True)
    common = cohort[cohort[feats_all].notna().all(axis=1)].reset_index(drop=True)
    frames = T.model_frames(common, feats_all + HIST)
    need = sorted(set(sum(fams.values(), [])))
    sets = {}
    for tname, scale in (("T3-cell", "cell"), ("T3-seg", "seg"), ("T3-1km", "1km")):
        df = F4.with_weights(frames[tname])
        sets[f"{tname}|common"] = dict(target=tname, df=df, scale=scale, primary=(tname == "T3-cell"))
    d = L.lt_cell_rates(panel, L.load_lt("qc010", panel))
    lt = F4.with_weights(L.cell_frame(d[d.pass_block].reset_index(drop=True), "rate_lt"))
    lt = lt[lt[fams["E6"]].notna().all(axis=1)].reset_index(drop=True)
    sets["LT-cell|E6cohort"] = dict(target="LT-cell", df=lt, scale="cell", primary=False)
    for k, s in sets.items():
        miss = [c for c in need if c not in s["df"].columns]
        assert not miss, f"{k}: missing columns {miss}"
        s["arms"] = build_arms(fams)
        s["fams"] = fams
    return sets


def cohort_table(sets: dict) -> pd.DataFrame:
    rows = []
    for name, s in sets.items():
        df = s["df"]
        for b, g in list(df.groupby("basin")) + [("ALL", df)]:
            rows.append({"set": name, "target": s["target"], "basin": b, "n": int(len(g)),
                         "n_heavy": int(g.oil_heavy.sum()), "target_mean": float(g.y.mean()),
                         "target_sd": float(g.y.std()),
                         **{f"nan_{c}": int(g[c].isna().sum()) for c in IMPUTE}})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------------ scoring
def _paired(s: pd.DataFrame, ref: pd.DataFrame, n_boot: int):
    j = pd.DataFrame({"y": ref.y.to_numpy(), "a": s.pred.reindex(ref.index).to_numpy(), "b": ref.pred.to_numpy(),
                      "grp": ref.grp.to_numpy()})
    lo, hi, pt = M.paired_diff_ci(j, "y", "a", "b", "r2", "grp", n_boot=n_boot, seed=0)
    return (np.nan if pt is None else pt, np.nan if lo is None else lo, np.nan if hi is None else hi)


def leaderboard(P: pd.DataFrame, arms: dict, meta: dict, rho: float, n_boot: int = N_BOOT) -> pd.DataFrame:
    by = {a: g.set_index("row").sort_index() for a, g in P.groupby("model", sort=False)}
    rows = []
    for arm, s in by.items():
        a = arms[arm]
        r = M.regression_metrics(s.y.to_numpy(), s.pred.to_numpy())
        lo, hi, _ = M.bootstrap_ci(s.reset_index(), "y", "pred", "r2", group="grp", n_boot=n_boot, seed=0)
        hv = (s.oil_mode == "Heavy").to_numpy()
        rh = M.regression_metrics(s.y.to_numpy()[hv], s.pred.to_numpy()[hv]) if hv.any() else {}
        row = {**meta, "arm": arm, "family": a["family"], "model": a["kind"], "weighted_fit": a["variant"] == "+W",
               "n_features": len(a["feats"]), "n": r["n"], "r2": r["r2"], "r2_lo90": lo, "r2_hi90": hi,
               "rmse": r["rmse"], "mae": r["mae"], "bias": r["bias"], "heavy_n": int(hv.sum()),
               "heavy_mae": rh.get("mae", np.nan), "heavy_bias": rh.get("bias", np.nan),
               "rho_reliability": rho, "r2_over_rho": r["r2"] / rho, "r2_over_0.67": r["r2"] / CEILING}
        for b in BASINS:
            g = s[s.basin == b]
            row[f"r2_{b}"] = M.regression_metrics(g.y.to_numpy(), g.pred.to_numpy())["r2"] if len(g) else np.nan
        for tag, ref in (("E0_OLS", COMP), ("E6_HGBR", REF6)):
            if arm == ref:
                vals = (0.0, np.nan, np.nan)
            else:
                vals = _paired(s, by[ref], n_boot)
            row.update({f"dR2_vs_{tag}": vals[0], f"dR2_vs_{tag}_lo90": vals[1], f"dR2_vs_{tag}_hi90": vals[2]})
        rows.append(row)
    return pd.DataFrame(rows)


def _write(df: pd.DataFrame, name: str, gz: bool = False, fmt: str = "%.6g"):
    df.to_csv(OUT / (name + (".gz" if gz else "")), index=False, lineterminator="\n", float_format=fmt)


# ------------------------------------------------------------------------------------------------ post-hoc reporting
def independent_recompute() -> list[dict]:
    """sklearn r2_score / MAE on the SAVED predictions for every LOBO arm of every set."""
    from sklearn.metrics import mean_absolute_error, r2_score
    lb = pd.read_csv(OUT / "leaderboard.csv")
    P = pd.read_csv(OUT / "heldout_predictions.csv.gz")
    O = pd.read_csv(OUT / "observed.csv.gz")
    rows = []
    for _, r in lb[lb.protocol == "LOBO"].iterrows():
        s = P[(P.set == r["set"]) & (P.protocol == "LOBO") & (P.model == r.arm)].merge(
            O[O.set == r["set"]][["unit", "y", "oil_mode"]], on="unit", validate="m:1")
        r2s = float(r2_score(s.y, s.pred))
        maes = float(mean_absolute_error(s.y, s.pred))
        rows.append({"set": r["set"], "arm": r.arm, "n": int(len(s)), "r2_leaderboard": float(r.r2), "r2_sklearn": r2s,
                     "r2_abs_diff": abs(r2s - float(r.r2)), "mae_leaderboard": float(r.mae), "mae_sklearn": maes,
                     "mae_abs_diff": abs(maes - float(r.mae))})
    return rows


def permutation_importance(df: pd.DataFrame, arm: dict, n_rep: int = 10, top: int = 15) -> pd.DataFrame:
    """LOBO permutation importance on held-out folds: refit per fold on the training basins, permute one feature
    within each held-out basin, importance = drop in pooled held-out R2 (mean/sd over repeats)."""
    from sklearn.metrics import r2_score
    folds = F4.make_folds(df, "LOBO")
    fitted = []
    for fold, train, test in folds:
        m = arm["factory"]().fit(train, arm["spec"])
        fitted.append((m, test.drop(columns=[arm["spec"].target])))
    y = np.concatenate([t.index.to_series().map(df.y).to_numpy() for _, t in fitted])
    base = r2_score(y, np.concatenate([np.asarray(m.predict(t), float) for m, t in fitted]))
    rng = np.random.default_rng(0)
    rows = []
    for f in arm["feats"]:
        drops = []
        for _ in range(n_rep):
            preds = []
            for m, t in fitted:
                tp = t.copy()
                tp[f] = rng.permutation(tp[f].to_numpy())
                preds.append(np.asarray(m.predict(tp), float))
            drops.append(base - r2_score(y, np.concatenate(preds)))
        rows.append({"feature": f, "is_hist": f in HIST, "is_oil": f in OIL, "baseline_r2": float(base),
                     "importance_dR2_mean": float(np.mean(drops)), "importance_dR2_sd": float(np.std(drops))})
    out = pd.DataFrame(rows).sort_values("importance_dR2_mean", ascending=False).reset_index(drop=True)
    out["rank"] = np.arange(1, len(out) + 1)
    return out


# ------------------------------------------------------------------------------------------------ driver
def main(n_jobs: int = 4) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    panel = X.load().reset_index(drop=True)
    proc = pd.read_csv(T.PROC).drop(columns=["basin", "ix", "iy", "cell_2km", "lat", "lon"])
    panel = panel.merge(proc, on="cell", how="left", validate="1:1")
    assert panel[T.F123].notna().all().all(), "F1-F3 incomplete"
    panel = load_hist(panel)
    fams = make_families()
    leak = assert_no_leakage(fams)
    sets = build_sets(panel)
    rho = rho_table()
    ct = cohort_table(sets)
    _write(ct, "cohorts.csv")
    lbs, gates, preds, obs = [], [], [], []
    for name, s in sets.items():
        df, arms = s["df"], s["arms"]
        obs.append(df[["unit", "y", "basin", "grp", "oil_mode"]].assign(set=name))
        for proto in ("LOBO", "interp"):
            label = ("LOBO (transfer)" if proto == "LOBO" else
                     "within-basin 2 km-block 5-fold (INTERPOLATION, not transfer)")
            P = F4.run_protocol(df, arms, proto, n_jobs)
            meta = {"set": name, "target": s["target"], "protocol": proto, "protocol_label": label,
                    "primary": bool(s["primary"] and proto == "LOBO")}
            lbs.append(leaderboard(P, arms, meta, rho[s["scale"]]))
            preds.append(P.assign(set=name, protocol=proto)[["set", "protocol", "model", "fold", "unit", "pred"]])
            print(name, proto, "scored", round(time.time() - t0), "s", flush=True)
            if proto == "LOBO":
                for g in F4.gate_all(df, P, arms, n_jobs):
                    g.update({"set": name, "target": s["target"], "protocol": "LOBO", "family": arms[g["arm"]]["family"]})
                    gates.append(g)
                print(name, "gates done", round(time.time() - t0), "s", flush=True)
    LB = pd.concat(lbs, ignore_index=True)
    _write(LB, "leaderboard.csv")
    _write(pd.DataFrame(gates), "gates.csv")
    _write(pd.concat(preds, ignore_index=True), "heldout_predictions.csv", gz=True, fmt="%.5g")
    _write(pd.concat(obs, ignore_index=True), "observed.csv")
    with open(OUT / "observed.csv", "rb") as fi, gzip.open(OUT / "observed.csv.gz", "wb") as fo:
        shutil.copyfileobj(fi, fo)
    (OUT / "observed.csv").unlink()
    # permutation importance: best E8 (with oil) arm on LOBO T3-cell
    key = "T3-cell|common"
    e8 = LB[(LB.set == key) & (LB.protocol == "LOBO") & (LB.family == "E8")].sort_values("r2", ascending=False)
    best = e8.iloc[0].arm
    imp = permutation_importance(sets[key]["df"], sets[key]["arms"][best])
    _write(imp, "permutation_importance_all.csv")
    _write(imp.head(15), "permutation_importance_top15.csv")
    summary = {"experiment": "X-LT5", "decision": "D13", "heavy_weight": F4.HEAVY_WEIGHT, "n_boot": N_BOOT,
               "deviations": DEVIATIONS, "monotone": MONO, "hist_columns": HIST, "impute_columns": IMPUTE,
               "families": fams, "leakage_check": leak, "pre_rate_definition": PRE_RATE_NOTE,
               "reliability_rho_common_cohort_qc010": rho, "cohorts": ct.to_dict("records"),
               "best_E8_arm_for_permutation_importance": best,
               "label": ("post-selection gate evaluation on the same cells; no promotion possible; Texas hold-out "
                         "unspent; no winner selected; interpolation is not transfer; HIST/pre_rate are pre-2010 "
                         "predictors"),
               "independent_recompute_lobo": independent_recompute(), "runtime_s": round(time.time() - t0)}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=str) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(min(int(sys.argv[1]) if len(sys.argv) > 1 else 4, 4))
