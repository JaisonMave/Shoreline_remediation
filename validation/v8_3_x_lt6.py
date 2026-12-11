"""V8.3 experiment X-LT6 (pre-registered in docs/autonomous_v8_3/EXPERIMENT_REGISTER.csv; binding design = decision D14 in
docs/autonomous_v8_3/DECISION_LOG.md, 2026-12-11).

Question: do additional Louisiana training basins (Pontchartrain, Teche-Vermilion, Mermentau; training only, never scored)
improve leave-one-basin-out transfer R2 on the three original basins (Terrebonne, Barataria, Breton)?

Families (fixed by D14): EP = X-LT3 E2 columns + F1-F3 (67-column physical set is E2 in the extra-basin files; here E2 = the
16 X-LT3 E2 features, F123 = 8 columns); EPH = EP + the 11 HIST columns.  Arms per family: OLS, HGBR_L1_Mono (unweighted),
ExtraTrees, STACK (0.5 HGBR + 0.5 ET, fixed).  Training sets: (a) the other two original basins; (b) (a) + every extra-basin
cohort row; (c) SENSITIVITY (a) + extra rows with pbench_status_rule == in_scope.  Scoring: held-out original-basin rows of
the X-LT5 T3-cell|common and T3-1km|common sets only; identical rows for (a), (b), (c).  Every arm is reported; no winner.

Everything decided before any model was scored is in DEVIATIONS (also written to summary.json).
Outputs: results/v8_3_experiments/x_lt6/.   Usage: python validation/v8_3_x_lt6.py [n_jobs<=4]
Texas data are not used.
"""
from __future__ import annotations

import gzip
import json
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
import v8_3_x_lt5 as V  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "x_lt6"
X5 = ROOT / "results" / "v8_3_experiments" / "x_lt5"
EXTRA = ROOT / "data" / "external" / "v8_3_extra_basins"
EXTRA_BASINS = ("pontchartrain", "teche_vermilion", "mermentau")
BASINS = X.BASINS
HIST = V.HIST
N_BOOT = V.N_BOOT
KEYS = ("T3-cell|common", "T3-1km|common")
TRAIN_SETS = ("a", "b", "c")
TRAIN_LABEL = {"a": "original basins only (comparator)", "b": "original + all extra-basin cohort rows",
               "c": "SENSITIVITY: original + extra rows with pbench_status_rule == in_scope"}
FAMILY_ORDER = ("EP", "EPH")
ARM_KINDS = (("OLS", "OLS"), ("HGBR_L1_Mono", "HGBR"), ("ExtraTrees", "ET"), ("STACK", "STACK"))
CTX = "E0:OLS"

DEVIATIONS = [
    "D1 (families): EP = the 16 X-LT3 E2 columns (X.FAMILIES['E2']) + the 8 F123 columns (24 columns); EPH = EP + 11 HIST "
    "(35).  MONO = X-LT5 MONO (X-LT3 dictionary + HIST +1) restricted to the columns of the family (log_fetch, pre_rate, "
    "log_wave_power_onshore, inundation_depth_m, and for EPH the hist_loss_rate_* / hist_frac_converted_*; "
    "crms_sy_flood_gs_pct is dropped because it is not in EP).  Arms OLS, HGBR_L1_Mono (unweighted), ExtraTrees (L.ET_PARAMS), "
    "STACK (0.5 HGBR + 0.5 ET, fixed); imputation exactly as X-LT5 D3 (training-fold medians + missing indicators for "
    "the four NaN-capable HIST columns; no-op for EP).",
    "D2 (extra-basin cohort rule): extra-basin training rows = T3 cohort cells (t3_target.csv.gz in_cohort, QC 0.10) with "
    "complete EP features (no NaN in any of the 24 EP columns; HIST NaN tolerated as in X-LT5).  The P-BENCH "
    "in_scope status rule (Landsat pre-spill trend agreement; pbench_status_rule in cell_e0_features.csv) is NOT part of the "
    "X-LT3 cohort rule and is NOT applied to training set (b); training set (c) is a pre-declared SENSITIVITY that "
    "applies it (in_scope rows only).  (c) is reported but not a registered arm of D14.",
    "D3 (grouping): the cell-level inner/bootstrap group of extra cells is basin|cell_2km (as P-BENCH 'block' = "
    "basin|cell_2km); 1 km units = basin|ix//10_iy//10, group basin|ix//20_iy//20 (L.aggregate_units, unchanged); units "
    "need >= 5 EP-complete cohort cells (L.MIN_CELLS).",
    "D4 (derived columns): log_wave_power = log1p(wave_power_mean_w_m), log_wave_power_onshore = log1p(wave_power_onshore_w_m), "
    "log_dir_fetch = ln(exposure_dir_weighted_fetch_m + 16) exactly as X.load; log_fetch and pre_rate from the extra-basin "
    "cell_e0_features.csv; F1-F3 from cell_process_features.csv.gz.",
    "D5 (rows): no subsampling, reweighting or balancing of extra-basin rows; they are added whole to every training fold.  "
    "Extra rows outnumber the two-basin original training set in some folds; that is a property of the registered design.",
    "D6 (extra T3): taken from t3_target.csv.gz only after verifying that it equals a recomputation by T.t3_table "
    "from cell_land_by_year.csv.gz: NaN pattern and in_cohort flags must be identical and |dT3| <= 2e-4 (the stored land "
    "fractions are rounded to 4 decimals, so exact equality is not expected; check written to summary.json).",
    "D7 (statistics): pooled LOBO R2/RMSE/MAE/bias on the pooled held-out original-basin rows; 90% 2 km-block cluster "
    "bootstrap CIs (seed 0, 2000 draws) for R2 and for dR2 = (b) - (a) (and (c) - (a)) on the same rows; per-basin "
    "dR2 is reported in addition (scope column).  The X-LT5 E0 OLS comparator is run here under (a), (b), (c) with the same "
    "features as context (family E0, arm E0:OLS).  No gates, no interpolation protocol, no permutation importance.",
    "D8 (limitations carried from D14): extra cells are imagery-selected edge cells (no SCAT/ESI habitat, no oil), lower "
    "exposure (fetch/water fraction), elevation filter <= 1.2 m, wind/tide forcing from distant stations (extrapolated), "
    "HIST NaN shares are higher than in the original basins.  Training-set (b) is therefore a covariate-shifted "
    "extension, not a like-for-like enlargement.  Texas TXY data and the post-2018 hold-out are not used.",
    "D9 (storage): held-out predictions are stored with %.5g precision; independent_recompute.csv recomputes R2/RMSE/MAE "
    "from the saved files with sklearn.",
]


# ------------------------------------------------------------------------------------------------ families
def make_families() -> dict[str, list[str]]:
    ep = list(X.FAMILIES["E2"]) + list(T.F123)
    assert len(ep) == len(set(ep)) == 24
    return {"E0": list(X.FAMILIES["E0"]), "EP": ep, "EPH": ep + HIST}


def mono_for(feats) -> dict:
    return {k: v for k, v in V.MONO.items() if k in set(feats)}


def build_arms(fams: dict) -> dict:
    arms = {CTX: dict(feats=fams["E0"], factory=mb.OLSModel, spec=F4.spec_for(mono_for(fams["E0"]), fams["E0"]),
                      family="E0", kind="OLS")}
    for fam in FAMILY_ORDER:
        for suffix, kind in ARM_KINDS:
            arms[f"{fam}:{suffix}"] = dict(feats=fams[fam], factory=V.model_factory(kind, False),
                                           spec=F4.spec_for(mono_for(fams[fam]), fams[fam]), family=fam, kind=kind)
    return arms


# ------------------------------------------------------------------------------------------------ extra basins
def t3_recompute_check(basin: str, tol: float = 2e-4) -> dict:
    """Recompute T3 / cohort flags with T.t3_table from cell_land_by_year.csv.gz and compare with t3_target.csv.gz."""
    d = EXTRA / basin
    t3 = pd.read_csv(d / "t3_target.csv.gz")
    land = pd.read_csv(d / "cell_land_by_year.csv.gz")
    cells = pd.Index(t3.cell)
    n, k = len(cells), len(T.EPOCHS)
    arr = {n_: np.full((n, k), np.nan) for n_ in ("land", "valid", "t", "bs")}
    for j, y in enumerate(T.EPOCHS):
        e = land[land.year == y].drop_duplicates("cell").set_index("cell").reindex(cells)
        arr["land"][:, j] = e.land_fraction.to_numpy(float)
        arr["valid"][:, j] = e.valid_fraction.to_numpy(float)
        arr["t"][:, j] = ((pd.to_datetime(e.flight_date) - T.T0).dt.days / 365.25).to_numpy(float)
        arr["bs"][:, j] = e.block_land_fraction.to_numpy(float)
    r = T.t3_table(arr["land"], arr["valid"], arr["t"], arr["bs"])
    both = np.isfinite(r.t3.to_numpy()) & np.isfinite(t3.t3.to_numpy())
    same_nan = (np.isfinite(r.t3.to_numpy()) == np.isfinite(t3.t3.to_numpy())).all()
    return {"basin": basin, "n_cells": int(n), "t3_nan_pattern_equal": bool(same_nan),
            "max_abs_diff_t3": float(np.abs(r.t3.to_numpy()[both] - t3.t3.to_numpy()[both]).max()) if both.any() else 0.0,
            "in_cohort_equal": bool((r.in_cohort.to_numpy() == t3.in_cohort.to_numpy()).all()),
            "n_in_cohort_recomputed": int(r.in_cohort.sum()), "n_in_cohort_file": int(t3.in_cohort.sum()),
            "ok": bool(same_nan and (np.abs(r.t3.to_numpy()[both] - t3.t3.to_numpy()[both]).max() <= tol if both.any() else True)
                       and (r.in_cohort.to_numpy() == t3.in_cohort.to_numpy()).all())}


def load_extra(fams: dict) -> pd.DataFrame:
    """All extra-basin cells with E0 / physical / process / HIST features, derived columns, T3 and cohort flags."""
    parts = []
    for b in EXTRA_BASINS:
        d = EXTRA / b
        c = pd.read_csv(d / "cells.csv")[["cell", "ix", "iy", "basin", "cell_2km", "max_oiling", "segment"]]
        e0 = pd.read_csv(d / "cell_e0_features.csv")
        ph = pd.read_csv(d / "cell_physical_features.csv.gz").drop(columns=["basin"])
        pr = pd.read_csv(d / "cell_process_features.csv.gz")
        pr = pr[["cell"] + [x for x in T.F123 if x in pr.columns] + [x for x in (T.P_COL,) if x in pr.columns]]
        t3 = pd.read_csv(d / "t3_target.csv.gz")[["cell", "t3", "t3_se", "in_cohort"]]
        hi = pd.read_csv(d / "cell_history_features.csv")[["cell"] + HIST]
        m = c.merge(e0, on="cell", validate="1:1")
        for o in (ph, pr, t3, hi):
            dup = [x for x in o.columns if x in m.columns and x != "cell"]
            m = m.merge(o.drop(columns=dup), on="cell", how="left", validate="1:1")
        parts.append(m)
    d = pd.concat(parts, ignore_index=True)
    d["log_wave_power"] = np.log1p(d.wave_power_mean_w_m)
    d["log_wave_power_onshore"] = np.log1p(d.wave_power_onshore_w_m)
    d["log_dir_fetch"] = np.log(d.exposure_dir_weighted_fetch_m + 16.0)
    d["block"] = d.basin.astype(str) + "|" + d.cell_2km.astype(str)
    miss = [c for c in fams["EP"] if c not in d.columns]
    assert not miss, f"EP columns missing from the extra-basin files: {miss}"
    assert d.cell.is_unique
    return d


def extra_cohort(d: pd.DataFrame, fams: dict) -> pd.DataFrame:
    ok = d.in_cohort.astype(bool) & d[fams["EP"]].notna().all(axis=1) & d.t3.notna()
    return d[ok].reset_index(drop=True)


def extra_frames(coh: pd.DataFrame, fams: dict) -> dict[str, pd.DataFrame]:
    cols = sorted(set(fams["EPH"]))
    cell = L.cell_frame(coh, "t3")
    km = L.aggregate_units(coh, "blk", "t3", cols)
    keep = ["unit", "basin", "grp", "oil_mode", "n_cells", "y"] + cols
    return {"T3-cell|common": cell[keep], "T3-1km|common": km[keep]}


def status_in_scope(d: pd.DataFrame) -> set:
    return set(d.loc[d.pbench_status_rule == "in_scope", "cell"])


# ------------------------------------------------------------------------------------------------ design
def combine(orig: pd.DataFrame, extra: pd.DataFrame) -> pd.DataFrame:
    """orig rows keep index 0..n-1 (identical to the X-LT5 set row ids); extra rows are appended after them."""
    assert (orig.index.to_numpy() == np.arange(len(orig))).all()
    assert not set(orig.unit) & set(extra.unit), "unit id collision between original and extra rows"
    assert not set(extra.basin) & set(BASINS), "extra frame contains an original basin"
    e = extra.copy()
    e.index = np.arange(len(orig), len(orig) + len(e))
    allf = pd.concat([orig.assign(role="orig"), e.assign(role="extra")])
    return allf


def make_folds(allf: pd.DataFrame, tset: str):
    """[(held_out_basin, train, test)]: test = held-out original basin only; train = other original basins, plus every
    extra-basin row of `allf` for training sets 'b' / 'c' (the caller passes the frame holding the right extra rows)."""
    out = []
    orig = allf[allf.role == "orig"]
    ext = allf[allf.role == "extra"]
    for b in BASINS:
        te = orig[orig.basin == b]
        tr = orig[orig.basin != b]
        if tset in ("b", "c"):
            tr = pd.concat([tr, ext])
        assert b not in set(tr.basin), "held-out basin in training"
        assert (te.role == "orig").all() and not set(te.index) & set(tr.index)
        out.append((b, tr, te))
    return out


def run_set(allf: pd.DataFrame, arms: dict, tsets, n_jobs: int) -> pd.DataFrame:
    from joblib import Parallel, delayed
    jobs = []
    for tset in tsets:
        for fold, train, test in make_folds(allf, tset):
            for name, a in arms.items():
                jobs.append((name, a["factory"], train, test, a["spec"], f"{tset}|{fold}"))
    parts = Parallel(n_jobs=min(n_jobs, 4), backend="loky")(delayed(F4.fit_predict_job)(*j) for j in jobs)
    P = pd.concat(parts, ignore_index=True)
    P["tset"] = P.fold.str.split("|").str[0]
    P["fold"] = P.fold.str.split("|", n=1).str[1]
    for c in ("y", "unit", "basin", "grp"):
        P[c] = allf[c].reindex(P.row).to_numpy()
    return P


# ------------------------------------------------------------------------------------------------ scoring
def _metrics_row(s: pd.DataFrame) -> dict:
    r = M.regression_metrics(s.y.to_numpy(), s.pred.to_numpy())
    return {"n": r["n"], "r2": r["r2"], "rmse": r["rmse"], "mae": r["mae"], "bias": r["bias"]}


def leaderboard(P: pd.DataFrame, arms: dict, meta: dict) -> pd.DataFrame:
    rows = []
    for (tset, arm), s in P.groupby(["tset", "model"], sort=False):
        s = s.sort_values("row").reset_index(drop=True)
        r = _metrics_row(s)
        lo, hi, _ = M.bootstrap_ci(s, "y", "pred", "r2", group="grp", n_boot=N_BOOT, seed=0)
        row = {**meta, "train_set": tset, "train_label": TRAIN_LABEL[tset], "arm": arm, "family": arms[arm]["family"],
               "model": arms[arm]["kind"], "n_features": len(arms[arm]["feats"]), **r, "r2_lo90": lo, "r2_hi90": hi}
        for b in BASINS:
            g = s[s.basin == b]
            rb = _metrics_row(g)
            row.update({f"r2_{b}": rb["r2"], f"rmse_{b}": rb["rmse"], f"n_{b}": rb["n"]})
        rows.append(row)
    return pd.DataFrame(rows)


def paired_table(P: pd.DataFrame, arms: dict, meta: dict) -> pd.DataFrame:
    rows = []
    by = {k: g.set_index("row").sort_index() for k, g in P.groupby(["tset", "model"], sort=False)}
    for arm in arms:
        ref = by[("a", arm)]
        for tset in ("b", "c"):
            s = by[(tset, arm)]
            assert (s.index == ref.index).all(), "scored rows differ between training sets"
            for scope in ("pooled",) + BASINS:
                sel = np.ones(len(ref), bool) if scope == "pooled" else (ref.basin == scope).to_numpy()
                pt, lo, hi = V._paired(s[sel], ref[sel], N_BOOT)
                rows.append({**meta, "arm": arm, "family": arms[arm]["family"], "model": arms[arm]["kind"],
                             "comparison": f"({tset}) - (a)", "scope": scope, "n": int(sel.sum()), "dR2": pt,
                             "dR2_lo90": lo, "dR2_hi90": hi,
                             "ci_excludes_zero": bool(np.isfinite(lo) and (lo > 0 or hi < 0))})
    return pd.DataFrame(rows)


def independent_recompute() -> pd.DataFrame:
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
    lb = pd.read_csv(OUT / "leaderboard.csv")
    P = pd.read_csv(OUT / "heldout_predictions.csv.gz")
    O = pd.read_csv(OUT / "observed.csv.gz")
    rows = []
    for _, r in lb.iterrows():
        s = P[(P.set == r["set"]) & (P.tset == r.train_set) & (P.model == r.arm)].merge(
            O[O.set == r["set"]][["unit", "y"]], on="unit", validate="m:1")
        r2 = float(r2_score(s.y, s.pred))
        rmse = float(np.sqrt(mean_squared_error(s.y, s.pred)))
        mae = float(mean_absolute_error(s.y, s.pred))
        rows.append({"set": r["set"], "train_set": r.train_set, "arm": r.arm, "n": int(len(s)), "n_leaderboard": int(r.n),
                     "r2_leaderboard": float(r.r2), "r2_sklearn": r2, "r2_abs_diff": abs(r2 - float(r.r2)),
                     "rmse_abs_diff": abs(rmse - float(r.rmse)), "mae_abs_diff": abs(mae - float(r.mae))})
    return pd.DataFrame(rows)


def _write(df: pd.DataFrame, name: str, gz: bool = False, fmt: str = "%.6g"):
    df.to_csv(OUT / (name + (".gz" if gz else "")), index=False, lineterminator="\n", float_format=fmt)


# ------------------------------------------------------------------------------------------------ driver
def main(n_jobs: int = 4) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    fams = make_families()
    leak = V.assert_no_leakage({k: v for k, v in fams.items()})
    # original three basins: exactly the X-LT5 sets
    panel = X.load().reset_index(drop=True)
    proc = pd.read_csv(T.PROC).drop(columns=["basin", "ix", "iy", "cell_2km", "lat", "lon"])
    panel = panel.merge(proc, on="cell", how="left", validate="1:1")
    assert panel[T.F123].notna().all().all(), "F1-F3 incomplete"
    panel = V.load_hist(panel)
    sets5 = V.build_sets(panel)
    x5 = pd.read_csv(X5 / "cohorts.csv")
    keep_cols = ["unit", "basin", "grp", "oil_mode", "n_cells", "y"] + sorted(set(fams["EPH"]))
    orig = {}
    cohort_rows = []
    for k in KEYS:
        df = sets5[k]["df"].reset_index(drop=True)
        miss = [c for c in fams["EPH"] if c not in df.columns]
        assert not miss, f"{k}: columns missing {miss}"
        assert df[fams["EP"]].notna().all().all(), f"{k}: NaN in EP features of the scored set"
        for b in BASINS + ("ALL",):
            n5 = int(x5[(x5.set == k) & (x5.basin == b)].n.iloc[0])
            n = int(len(df) if b == "ALL" else (df.basin == b).sum())
            assert n == n5, f"{k} {b}: rows {n} != X-LT5 {n5}"
        orig[k] = df[keep_cols]
    print("original sets match X-LT5 cohort counts", round(time.time() - t0), "s", flush=True)
    # extra basins
    t3chk = [t3_recompute_check(b) for b in EXTRA_BASINS]
    assert all(c["ok"] for c in t3chk), f"T3 recomputation mismatch: {t3chk}"
    ed = load_extra(fams)
    coh = extra_cohort(ed, fams)
    assert coh[fams["EP"]].notna().all().all()
    ins = status_in_scope(ed)
    frames = extra_frames(coh, fams)
    # masks for set (c): in_scope extra rows
    coh_ins = coh[coh.cell.isin(ins)]
    frames_c = extra_frames(coh_ins, fams)
    arms = build_arms(fams)
    lbs, pds, preds, obs = [], [], [], []
    for k in KEYS:
        ex = frames[k]
        allf = combine(orig[k], ex)
        allc = combine(orig[k], frames_c[k])       # (c): extra frame re-aggregated from in_scope cells only
        P = pd.concat([run_set(allf, arms, ("a", "b"), n_jobs), run_set(allc, arms, ("c",), n_jobs)], ignore_index=True)
        meta = {"set": k, "target": "T3-cell" if k.startswith("T3-cell") else "T3-1km"}
        lbs.append(leaderboard(P, arms, meta))
        pds.append(paired_table(P, arms, meta))
        preds.append(P.assign(set=k)[["set", "tset", "model", "fold", "unit", "pred"]])
        obs.append(orig[k][["unit", "y", "basin", "grp"]].assign(set=k))
        cohort_rows += [{"set": k, "role": "scored (original, X-LT5 cohort)", "basin": b,
                         "n": int((orig[k].basin == b).sum())} for b in BASINS]
        cohort_rows += [{"set": k, "role": "training only (extra, all cohort rows) = (b)", "basin": b,
                         "n": int((ex.basin == b).sum())} for b in EXTRA_BASINS]
        cohort_rows += [{"set": k, "role": "training only (extra, in_scope rows) = (c)", "basin": b,
                         "n": int((frames_c[k].basin == b).sum())} for b in EXTRA_BASINS]
        print(k, "done", round(time.time() - t0), "s", flush=True)
    LB, PD = pd.concat(lbs, ignore_index=True), pd.concat(pds, ignore_index=True)
    _write(LB, "leaderboard.csv")
    _write(PD, "paired.csv")
    _write(pd.concat(preds, ignore_index=True), "heldout_predictions.csv", gz=True, fmt="%.5g")
    _write(pd.concat(obs, ignore_index=True), "observed.csv")
    with open(OUT / "observed.csv", "rb") as fi, gzip.open(OUT / "observed.csv.gz", "wb") as fo:
        shutil.copyfileobj(fi, fo)
    (OUT / "observed.csv").unlink()
    cohort_rows += [{"set": "cell-level cohort attrition", "role": "extra cells total", "basin": b,
                     "n": int((ed.basin == b).sum())} for b in EXTRA_BASINS]
    cohort_rows += [{"set": "cell-level cohort attrition", "role": "extra in_cohort (QC 0.10)", "basin": b,
                     "n": int(((ed.basin == b) & ed.in_cohort.astype(bool)).sum())} for b in EXTRA_BASINS]
    cohort_rows += [{"set": "cell-level cohort attrition", "role": "extra in_cohort & EP-complete = training cells (b)",
                     "basin": b, "n": int((coh.basin == b).sum())} for b in EXTRA_BASINS]
    cohort_rows += [{"set": "cell-level cohort attrition", "role": "of which pbench_status in_scope = (c)",
                     "basin": b, "n": int((coh_ins.basin == b).sum())} for b in EXTRA_BASINS]
    _write(pd.DataFrame(cohort_rows), "cohort.csv")
    IR = independent_recompute()
    _write(IR, "independent_recompute.csv", fmt="%.10g")
    summary = {"experiment": "X-LT6", "decision": "D14", "n_boot": N_BOOT, "deviations": DEVIATIONS,
               "monotone_by_family": {k: mono_for(v) for k, v in fams.items()}, "families": fams,
               "leakage_check": leak, "t3_recompute_check": t3chk,
               "independent_recompute_max_abs_diff": {"r2": float(IR.r2_abs_diff.max()),
                                                      "rmse": float(IR.rmse_abs_diff.max()),
                                                      "mae": float(IR.mae_abs_diff.max()),
                                                      "n_equal": bool((IR.n == IR.n_leaderboard).all())},
               "label": ("post-selection comparison on the same cells; no promotion possible; no winner selected; Texas "
                         "data and hold-out untouched; extra-basin rows are training-only and imagery-selected"),
               "runtime_s": round(time.time() - t0)}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=str) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(min(int(sys.argv[1]) if len(sys.argv) > 1 else 4, 4))
