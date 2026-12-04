"""V6.1 refinement experiments: a pre-specified, non-destructive diagnostic study.

Pre-specification: docs/V6_1_REFINEMENT_PROTOCOL.md (written before this script was run; its SHA-256 is recorded
in every output JSON). Results are documented in docs/V6_1_REFINEMENT_RESULTS.md.

Experiments
-----------
A  P_v4_class_geometry: P_v3c_burial with a class-specific initial band width and retreat multiplier, a uniform
   discrete geometry prior per class, shared parameter draws, and class-marginal importance weights fitted on the
   outer-training stations only. Core (gated) and extended (diagnostic) DIVER sets, F5 station folds.
B  Stack_LOTBO_9: the ML-T1 convex stack with leave-one-training-basin-out inner CV, against the same 9-candidate
   stack with 2 km block GroupKFold(5) inner CV and the committed Session 5 Convex_Stack. LOBO over 3 basins.
C  ClassBiasCentered: HGBR_L1_Mono and Hybrid_Pv3_Plus_HGBR_Mono with a per-oiling-class offset equal to the
   station-weighted mean (primary) or median (diagnostic) inner out-of-fold error on the outer-training rows.

Every reference model is regenerated through the same code path and asserted against the committed Session 4-6
values before a new arm is scored. Outputs go to results/v6_1_refinements/ only; smoke or partial runs must use
another --out. Nothing here touches results/f5_process_v3/, results/ml_benchmarks/, models/ or decision_pipeline.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pickle
import sys
import tempfile
import time
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from src.shoreline_remediation import ml_benchmark as MB  # noqa: E402
from src.shoreline_remediation import process_uncertainty as PU  # noqa: E402
from src.shoreline_remediation.integrity import PORTABLE_TEXT_V1, file_sha256  # noqa: E402
from validation import f5_process_v3 as F  # noqa: E402
from validation import ml_edge_loss_benchmark as E  # noqa: E402
from validation import ml_pah_hybrid_benchmark as H  # noqa: E402

OUT = ROOT / "results" / "v6_1_refinements"
PROTOCOL = ROOT / "docs" / "V6_1_REFINEMENT_PROTOCOL.md"
PROTECTED = (ROOT / "results" / "f5_process_v3", ROOT / "results" / "ml_benchmarks", ROOT / "models",
             ROOT / "results" / "f5_process")
SEED = F.SEED
GATED_MODE = "P_v3c_burial"
REPRO_TOL_PRED = 1e-9
REPRO_TOL_TABLE = 1e-6

# ---------------------------------------------------------------- Experiment A constants (protocol section 1)
BANDS = (3, 5, 8, 10, 13, 15)
R_MULTS = (0.5, 1.0, 2.0)
GEOMS = tuple((b, r) for b in BANDS for r in R_MULTS)
RETREAT_BOUNDS = (0.1, 6.0)
H_A_HEAVY_TOL = 0.02
A_PRIMARY = "P_v4_class_geometry"
A_DIAGNOSTIC = ("P_v4_band_only", "P_v4_retreat_only", "P_v4_default_only")

# ---------------------------------------------------------------- Experiment B constants (protocol section 2)
B_PRIMARY = "Stack_LOTBO_9"
B_CONTROL = "Stack_BlockCV_9"
B_LINEAR_L1 = ("Quantile_L1", "Spline_GAM_L1")
B_REFERENCES = ("OLS_M1", "Spline_GAM_L1", "Quantile_L1", "Convex_Stack")

# ---------------------------------------------------------------- Experiment C constants (protocol section 3)
C_REFERENCES = ("B_emp_fold", "P_v3c_burial_calibrated", "HGBR_L1_Mono", "Hybrid_Pv3_Plus_HGBR_Mono")
C_PRIMARY = ("HGBR_L1_Mono_ClassMean", "Hybrid_Pv3_Plus_HGBR_Mono_ClassMean")
C_DIAGNOSTIC = ("HGBR_L1_Mono_ClassMedian", "Hybrid_Pv3_Plus_HGBR_Mono_ClassMedian")
C_TABLE_COLS = ("MAE", "bias", "bias_heavy", "bias_moderate", "bias_light", "folds_better", "cross_conformal_winkler",
                "cross_conformal_coverage_heavy", "cross_conformal_coverage_moderate")


# ================================================================================================ output guard

def check_out(out: Path, official: bool) -> Path:
    """Refuse protected directories; only the official full run may write results/v6_1_refinements/."""
    o = Path(out).resolve()
    for p in PROTECTED:
        q = p.resolve()
        if o == q or q in o.parents:
            raise SystemExit(f"refusing to write to protected path {o}")
    if o == OUT.resolve() and not official:
        raise SystemExit("smoke or partial runs must not write to results/v6_1_refinements; pass --out")
    return o


def _jsonable(x):
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, np.ndarray):
        return [_jsonable(v) for v in x.tolist()]
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        v = float(x)
        return v if np.isfinite(v) else None
    if isinstance(x, Path):
        return str(x)
    return x


def _write_json(path: Path, obj: dict) -> None:
    path.write_text(json.dumps(_jsonable(obj), indent=2) + "\n", encoding="utf-8")


def _write_csv(df: pd.DataFrame, path: Path) -> None:
    H._round(df).to_csv(path, index=False, lineterminator="\n")


# ================================================================================================ Experiment A

def default_band(oil_class: str) -> int:
    """The engine's default band for a class (shoreline_transport._initial_state)."""
    scenario, _ = F.scenario_for(oil_class)
    return int(round(np.clip(3 + scenario.oil_coverage / 100.0 * 12, 3, 15)))


def run_geometry(task: tuple) -> dict:
    """One P_v3c_burial engine run with a band override and a retreat multiplier. Module-level for workers."""
    oil_class, band, r_mult, overrides, extra = task
    ex = dict(extra)
    ex["retreat_rate_m_per_yr"] = float(np.clip(r_mult * extra["retreat_rate_m_per_yr"], *RETREAT_BOUNDS))
    return F.run_one((GATED_MODE, oil_class, {**overrides, "band_m": float(band)}, ex))


def geometry_grids(n: int, workers: int, cache_dir: str | None) -> tuple[dict, float, int]:
    """{(class, geometry index): {'0-2cm', 'deeper'}} for all 18 geometries x 3 classes x n draws."""
    tag = hashlib.sha1(repr((GEOMS, RETREAT_BOUNDS, F.SEED)).encode()).hexdigest()[:12]
    path = Path(cache_dir) / f"v61_geom_grids_{n}_{tag}.pkl" if cache_dir else None
    if path is not None and path.exists():
        blob = pickle.loads(path.read_bytes())
        return blob["grids"], blob["mb_max"], blob["n_runs"]
    from concurrent.futures import ProcessPoolExecutor
    draws, _ = F.base_draws(n)
    extra = F.extra_draws(n)
    ov = [{c: float(draws.iloc[i][c]) for c in draws.columns} for i in range(n)]
    ex = [{c: float(extra.iloc[i][c]) for c in extra.columns} for i in range(n)]
    tasks, keys = [], []
    for cls in F.EXT_CLASSES:
        for g, (band, r_mult) in enumerate(GEOMS):
            for i in range(n):
                tasks.append((cls, band, r_mult, ov[i], ex[i]))
                keys.append((cls, g))
    t0 = time.time()
    print(f"[A] engine runs: {len(tasks)} on {workers} workers", flush=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        res = list(pool.map(run_geometry, tasks, chunksize=max(1, len(tasks) // (workers * 40))))
    print(f"[A] engine runs done in {time.time() - t0:.0f} s", flush=True)
    grids, mb_max = {}, 0.0
    for start in range(0, len(res), n):
        block = res[start:start + n]
        key = keys[start]
        grids[key] = {k: np.vstack([r[k] for r in block]) for k in ("0-2cm", "deeper")}
        mb_max = max(mb_max, max(r["mb_rel"] for r in block))
    if path is not None:
        path.write_bytes(pickle.dumps({"grids": grids, "mb_max": mb_max, "n_runs": len(tasks)}))
    return grids, float(mb_max), len(tasks)


def geometry_tensor(grids: dict, df: pd.DataFrame) -> np.ndarray:
    """(n_draws, n_geometries, n_cells) log-relative predictions."""
    mats = []
    for g in range(len(GEOMS)):
        sub = {(c, k): grids[(c, g)][k] for c in F.EXT_CLASSES for k in ("0-2cm", "deeper")}
        mats.append(F.predictions(sub, df, GATED_MODE))
    return np.stack(mats, axis=1)


def arm_selection(arm: str) -> dict:
    """Geometry indices per class for each Experiment A arm (protocol section 1)."""
    out = {}
    for c in F.EXT_CLASSES:
        d = default_band(c)
        if arm == A_PRIMARY:
            out[c] = list(range(len(GEOMS)))
        elif arm == "P_v4_band_only":
            out[c] = [g for g, (b, r) in enumerate(GEOMS) if r == 1.0]
        elif arm == "P_v4_retreat_only":
            out[c] = [g for g, (b, r) in enumerate(GEOMS) if b == d]
        elif arm == "P_v4_default_only":
            out[c] = [GEOMS.index((d, 1.0))]
        else:
            raise ValueError(arm)
    return out


def subset_tensor(D: np.ndarray, classes: np.ndarray, sel: dict) -> tuple[np.ndarray, dict]:
    sizes = {len(v) for v in sel.values()}
    if len(sizes) != 1:
        raise ValueError("every class needs the same number of geometries")
    k = sizes.pop()
    out = np.empty((D.shape[0], k, D.shape[2]))
    for c in np.unique(classes):
        cols = classes == c
        out[:, :, cols] = D[:, sel[c], :][:, :, cols]
    return out, {c: [GEOMS[g] for g in sel[c]] for c in sel}


def _logsumexp(a: np.ndarray, axis: int) -> np.ndarray:
    m = np.max(a, axis=axis, keepdims=True)
    return np.squeeze(m, axis=axis) + np.log(np.sum(np.exp(a - m), axis=axis))


class ClassGeometryProcessModel(MB.Model):
    """Process model with a class-specific geometry. draws3 is (n_draws, n_geometries, n_cells) over the frame's
    cells (columns follow the frame index); classes gives each cell's oiling class. Weights use the training rows
    only: W_c(i, g) is proportional to exp(ll_c(i, g)) * prod_{c' != c} sum_g' exp(ll_c'(i, g'))."""
    native_interval = True

    def __init__(self, draws3: np.ndarray, codes, classes, geometries: dict | None = None):
        super().__init__(None)
        self.draws3 = np.asarray(draws3, float)
        self.codes, self.classes = np.asarray(codes), np.asarray(classes).astype(str)
        self.geometries = geometries
        self.flat = self.draws3.reshape(-1, self.draws3.shape[2])

    def fit(self, train, spec):
        self.spec_ = spec
        n, G, m = self.draws3.shape
        idx = train.index.to_numpy()
        train_mask = np.zeros(m, dtype=bool)
        train_mask[idx] = True
        obs = np.full(m, np.nan)
        obs[idx] = train[spec.target].to_numpy(float)
        self.levels_ = sorted(np.unique(self.classes))
        if G == 1:
            # One geometry: the joint weight is the shared-parameter weight of ProcessModel, computed identically.
            w = PU._weights(PU._station_loglik(self.flat, obs, self.codes, train_mask))
            self.w_ = {c: w for c in self.levels_}
        else:
            ll = {}
            for c in self.levels_:
                mask = train_mask & (self.classes == c)
                ll[c] = (PU._station_loglik(self.flat, obs, self.codes, mask).reshape(n, G) if mask.any()
                         else np.zeros((n, G)))
            lse = {c: _logsumexp(ll[c], axis=1) for c in self.levels_}
            total = np.sum([lse[c] for c in self.levels_], axis=0)
            self.w_ = {c: PU._weights((ll[c] + (total - lse[c])[:, None]).ravel()) for c in self.levels_}
        self.geom_post_ = {c: self.w_[c].reshape(n, G).sum(axis=0) for c in self.levels_}
        self.n_train_stations_ = {c: int(len(np.unique(self.codes[train_mask & (self.classes == c)])))
                                  for c in self.levels_}
        return self

    def _by_class(self, X, fn):
        cols = X.index.to_numpy()
        out = np.empty(len(cols))
        cls = self.classes[cols]
        for c in np.unique(cls):
            sel = cls == c
            out[sel] = fn(self.flat[:, cols[sel]], self.w_[c])
        return out

    def predict(self, X):
        return self._by_class(X, PU._weighted_median)

    def predict_interval(self, X, alpha=H.ALPHA):
        def q(p):
            return lambda mat, w: np.array([PU._weighted_quantile(mat[:, j], w, p) for j in range(mat.shape[1])])
        return self._by_class(X, q(alpha / 2)), self._by_class(X, q(1 - alpha / 2))

    def artifacts(self):
        out = {f"w.{c}": self.w_[c] for c in self.levels_}
        out.update({f"geom_post.{c}": self.geom_post_[c] for c in self.levels_})
        return out

    def describe(self):
        return {**{f"ess_{c}": float(1.0 / np.sum(self.w_[c] ** 2)) for c in self.levels_},
                **{f"map_geom_{c}": int(np.argmax(self.geom_post_[c])) for c in self.levels_}}


def _proc_factory(pred, codes):
    return H.ProcessModel(pred, codes)


def _geom_factory(D, codes, classes, geoms):
    return ClassGeometryProcessModel(D, codes, classes, geoms)


def _committed_rows(path: Path, set_name: str, models, cols) -> dict:
    lb = pd.read_csv(path)
    lb = lb[lb.set == set_name].set_index("model")
    return {m: {c: lb.loc[m, c] for c in cols if c in lb.columns} for m in models if m in lb.index}


def _assert_table(got: pd.DataFrame, committed: dict, label: str, checks: dict) -> None:
    g = got.set_index("model")
    for m, ref in committed.items():
        for c, v in ref.items():
            a = g.loc[m, c]
            if pd.isna(v) and pd.isna(a):
                continue
            d = abs(float(a) - float(v))
            if not d <= REPRO_TOL_TABLE:
                raise AssertionError(f"{label}: {m} {c} regenerated {a} != committed {v} (|diff| {d:.3g})")
        checks[f"{label} {m} committed row reproduced (cols {','.join(ref)}) tol {REPRO_TOL_TABLE:g}"] = True


def exp_a(out: Path, n: int, workers: int, n_jobs: int, cache_dir: str | None, official: bool) -> dict:
    t_start = time.time()
    defaults = {c: default_band(c) for c in F.EXT_CLASSES}
    assert defaults == {"heavy": 13, "moderate": 8, "light": 5}, defaults
    grids, mb_max, n_runs = geometry_grids(n, workers, cache_dir)
    cells = H.all_cells()
    spec = H.make_spec(loso=False)
    arms = (A_PRIMARY, *A_DIAGNOSTIC)
    for m in arms:
        H.FAMILY.setdefault(m, "process_v4")
    lbs, ivs, post_rows, desc_rows, checks = [], [], [], [], {}
    for set_name in ("core", "extended"):
        df, f5 = H.build_f5_set(set_name)
        classes = df.oil_class.to_numpy().astype(str)
        codes = df.code.to_numpy()
        D = geometry_tensor(grids, df)
        sel_default = arm_selection("P_v4_default_only")
        pv3c = subset_tensor(D, classes, sel_default)[0][:, 0, :]
        if official:
            cal = F.calibrate(pv3c, df)
            for col, arr in (("P_v3c_burial_calibrated", cal["calibrated"]),
                             ("P_v3c_burial_calibrated_p05", cal["p05"]), ("P_v3c_burial_calibrated_p95", cal["p95"])):
                d = float(np.max(np.abs(arr - f5[col].to_numpy(float))))
                if d > REPRO_TOL_PRED:
                    raise AssertionError(f"[A] {set_name}: default geometry {col} differs from F5/v3 by {d}")
                checks[f"A {set_name} default-geometry {col} max |diff| vs F5/v3"] = d
        fac = {"B_emp_fold": partial(H.BempModel, cells, set(df.station), cache_dir),
               "P_v3c_burial_calibrated": partial(_proc_factory, pv3c, codes)}
        for arm in arms:
            Ds, geoms = subset_tensor(D, classes, arm_selection(arm))
            fac[arm] = partial(_geom_factory, Ds, codes, classes, geoms)
        t0 = time.time()
        # Serial: the process fits are cheap and the (draws x geometries x cells) tensors stay in one process.
        res = MB.run_outer_cv(df, spec, fac, "fold", conformal_schemes=("cross",), alpha=H.ALPHA, n_jobs=1,
                              keep_artifacts=True)
        print(f"[A] {set_name}: {len(res)} fold fits in {time.time() - t0:.0f} s", flush=True)
        lb, iv, preds = H.score_set(set_name, df, res, spec, list(fac))
        if official:
            for model, col in (("B_emp_fold", "B_emp_fold"), ("P_v3c_burial_calibrated", "P_v3c_burial_calibrated"),
                               ("P_v4_default_only", "P_v3c_burial_calibrated")):
                d = float(np.max(np.abs(H._wide(preds, model, df, "pred") - f5[col].to_numpy(float))))
                if d > REPRO_TOL_PRED:
                    raise AssertionError(f"[A] {set_name}: {model} differs from F5/v3 {col} by {d}")
                checks[f"A {set_name} {model} (run_outer_cv) max |diff| vs F5/v3 {col}"] = d
            _assert_table(lb, _committed_rows(H.OUT / "pah_hybrid_leaderboard.csv", set_name,
                                              ("B_emp_fold", "P_v3c_burial_calibrated"), C_TABLE_COLS),
                          f"A {set_name}", checks)
        for r in res:
            if r.model == A_PRIMARY:
                for c in sorted(k.split(".", 1)[1] for k in r.artifacts if k.startswith("geom_post.")):
                    for g, mass in enumerate(r.artifacts[f"geom_post.{c}"]):
                        post_rows.append({"set": set_name, "fit": f"fold_{r.fold}", "oil_class": c,
                                          "band_m": GEOMS[g][0], "r_mult": GEOMS[g][1], "posterior_mass": mass})
            if r.model in arms:
                desc_rows.append({"set": set_name, "model": r.model, "fold": r.fold, **r.info})
        full = ClassGeometryProcessModel(D, codes, classes).fit(df, spec)
        for c in full.levels_:
            for g, mass in enumerate(full.geom_post_[c]):
                post_rows.append({"set": set_name, "fit": "all_stations", "oil_class": c, "band_m": GEOMS[g][0],
                                  "r_mult": GEOMS[g][1], "posterior_mass": mass})
        lb = _relabel(lb, set_name, A_DIAGNOSTIC)
        lbs.append(lb)
        ivs.append(iv)
    lb = pd.concat(lbs, ignore_index=True)
    core = lb[lb.set == "core"].set_index("model")
    p, r = core.loc["P_v3c_burial_calibrated"], core.loc[A_PRIMARY]
    h_a = {"moderate_MAE_below_P_v3c": bool(r.MAE_moderate < p.MAE_moderate),
           "abs_moderate_bias_below_P_v3c": bool(abs(r.bias_moderate) < abs(p.bias_moderate)),
           "heavy_MAE_within_0.02_of_P_v3c": bool(r.MAE_heavy <= p.MAE_heavy + H_A_HEAVY_TOL)}
    gates = {"a_point": bool(r.gate_a_point), "b_bias": bool(r.gate_b_bias), "c_winkler": bool(r.gate_c_winkler),
             "d_class_coverage": bool(r.gate_d_class_coverage), "e_mass_balance": bool(mb_max < F.MB_TOL)}
    if all(gates.values()):
        verdict = "candidate_for_owner_promotion_review"
    elif all(h_a.values()):
        verdict = "bottleneck_reduced_fails_gates"
    else:
        verdict = "not_supported"
    lb["gate_e_mass_balance"] = bool(mb_max < F.MB_TOL)
    _write_csv(lb, out / "exp_a_process_geometry_leaderboard.csv")
    _write_csv(pd.concat(ivs, ignore_index=True), out / "exp_a_process_geometry_intervals.csv")
    _write_csv(pd.DataFrame(post_rows), out / "exp_a_geometry_posterior.csv")
    _write_csv(pd.DataFrame(desc_rows), out / "exp_a_fold_fits.csv")
    summary = {"experiment": "A", "primary": A_PRIMARY, "n_draws": n, "geometries": [list(g) for g in GEOMS],
               "default_band": defaults, "engine_runs": n_runs, "mass_balance_max_relative_error": mb_max,
               "H_A": h_a, "H_A_holds": all(h_a.values()), "gates": gates, "verdict": verdict,
               "reproduction_checks": checks, "runtime_s": time.time() - t_start,
               "core": _rows(lb, "core", ("B_emp_fold", "P_v3c_burial_calibrated", A_PRIMARY, *A_DIAGNOSTIC)),
               "extended": _rows(lb, "extended", ("B_emp_fold", "P_v3c_burial_calibrated", A_PRIMARY, *A_DIAGNOSTIC))}
    _write_json(out / "exp_a.json", summary)
    return summary


ROW_COLS = ("MAE", "bias", "MAE_heavy", "bias_heavy", "MAE_moderate", "bias_moderate", "MAE_light", "bias_light",
            "diff_vs_B_emp_fold", "diff_lo90", "diff_hi90", "folds_better", "cross_conformal_winkler",
            "cross_conformal_coverage_heavy", "cross_conformal_coverage_moderate", "gate_a_point", "gate_b_bias",
            "gate_c_winkler", "gate_d_class_coverage", "verdict", "tuned")


def _rows(lb: pd.DataFrame, set_name: str, models) -> dict:
    t = lb[lb.set == set_name].set_index("model")
    return {m: {c: t.loc[m, c] for c in ROW_COLS if c in t.columns} for m in models if m in t.index}


def _relabel(lb: pd.DataFrame, set_name: str, diagnostic) -> pd.DataFrame:
    lb = lb.copy()
    pre = "" if set_name == "core" else "diagnostic:"
    sel = lb.model.isin(list(diagnostic))
    lb.loc[sel, "verdict"] = [f"diagnostic_arm:{v[len(pre):] if pre and v.startswith(pre) else v}"
                              for v in lb.loc[sel, "verdict"]]
    return lb


# ================================================================================================ Experiment B

class BasinGroupedConvexStack(E.mb.ConvexStack):
    """ConvexStack whose inner folds are leave-one-`group_col`-out (leave-one-training-basin-out) when the training
    rows hold at least two groups; otherwise (or when group_col is None) 2 km block GroupKFold(spec.inner_splits)."""

    def __init__(self, base, candidates, group_col: str | None = "basin", w_grid=E.mb.W_GRID):
        super().__init__(base, candidates, w_grid)
        self.group_col = group_col

    def inner_folds(self, train, spec):
        if self.group_col is not None and train[self.group_col].nunique() >= 2:
            self.inner_label_ = f"leave-one-{self.group_col}-out"
            return E.mb.leave_one_group_out(train[self.group_col])
        self.inner_label_ = f"{spec.block_col}-groupkfold{spec.inner_splits}"
        if self.group_col is not None:
            self.inner_label_ = "fallback:" + self.inner_label_
        return E.mb.grouped_folds(train[spec.block_col], spec.inner_splits)

    def fit(self, train, spec):
        # ConvexStack.fit with the inner folds supplied by inner_folds().
        self.spec_ = spec
        y = train[spec.target].to_numpy(float)
        folds = self.inner_folds(train, spec)
        self.n_inner_folds_ = len(folds)
        self.oof_base_ = E.mb.oof_predictions(self.base, train, spec, folds)
        self.oof_cand_ = {k: E.mb.oof_predictions(f, train, spec, folds) for k, f in self.candidates.items()}
        rows = []
        for ci, (k, p) in enumerate(self.oof_cand_.items()):
            for w in self.w_grid:
                rows.append((float(np.mean(np.abs((1 - w) * self.oof_base_ + w * p - y))), w, ci, k))
        rows.sort(key=lambda r: (r[0], r[1], r[2]))
        self.inner_mae_, self.w_, ci, self.choice_ = rows[0]
        self.choice_index_ = ci
        self.inner_table_ = rows
        self.base_ = self.base().fit(train, spec)
        self.cand_ = self.candidates[self.choice_]().fit(train, spec) if self.w_ > 0 else None
        return self

    def describe(self):
        best = {}
        for mae, w, _, k in self.inner_table_:
            if k not in best:
                best[k] = (mae, w)
        out = {"w": self.w_, "candidate": self.choice_, "inner_mae": self.inner_mae_, "inner": self.inner_label_,
               "n_inner_folds": self.n_inner_folds_}
        out.update({f"best_w.{k}": v[1] for k, v in best.items()})
        out.update({f"best_mae.{k}": v[0] for k, v in best.items()})
        return out


def pool9() -> dict:
    return {**E._stack_pool(), "Spline_GAM_L1": E.MODELS["Spline_GAM_L1"]}


def _stack_lotbo():
    return BasinGroupedConvexStack(E._ols, pool9(), group_col="basin")


def _stack_block9():
    return BasinGroupedConvexStack(E._ols, pool9(), group_col=None)


def b_factories() -> dict:
    return {"OLS_M1": E.MODELS["OLS_M1"], "Spline_GAM_L1": E.MODELS["Spline_GAM_L1"],
            "Quantile_L1": E.MODELS["Quantile_L1"], "Convex_Stack": E.MODELS["Convex_Stack"],
            B_CONTROL: _stack_block9, B_PRIMARY: _stack_lotbo}


def smoke_panel(d: pd.DataFrame, frac: float = 0.08) -> pd.DataFrame:
    blocks = np.array(sorted(d.block.unique()))
    keep = np.random.default_rng(SEED).choice(blocks, max(10, int(len(blocks) * frac)), replace=False)
    return d[d.block.isin(set(keep))].copy()


def exp_b(out: Path, n_jobs: int, official: bool, smoke: bool) -> dict:
    t_start = time.time()
    for m, fam in ((B_PRIMARY, "stack"), (B_CONTROL, "stack")):
        E.FAMILY.setdefault(m, fam)
    d = E.load_panel()
    if smoke:
        d = smoke_panel(d)
    fac = b_factories()
    models = list(fac)
    t0 = time.time()
    res = E.mb.run_outer_cv(d, E.SPEC, fac, "basin", folds=list(E.BASINS), conformal_schemes=("cross",),
                            calib_col="basin", class_levels=E.CLASSES, n_jobs=n_jobs)
    print(f"[B] {len(res)} fold fits in {time.time() - t0:.0f} s", flush=True)
    P = E.mb.collect_predictions(res, d, E.SPEC)
    per, intervals, P = E._scope_rows(P, d, models)
    boot = E._bootstrap(P, models)
    lb = E.leaderboard(per, intervals, boot, res, models)
    checks = {}
    if official:
        committed = pd.read_csv(E.OUT / "edge_loss_leaderboard.csv").set_index("model")
        cols = ("mae_pooled_3basin", "mae_terrebonne", "mae_barataria", "mae_breton", "heavy_bias",
                "cross_conformal_winkler", "cross_conformal_groups_in_band")
        _assert_table(lb, {m: {c: committed.loc[m, c] for c in cols} for m in B_REFERENCES}, "B", checks)
    w = P.assign(ae=(P.pred - P.rate).abs()).pivot_table(index="row", columns="model", values="ae")
    meta = P.drop_duplicates("row").set_index("row").loc[w.index, ["basin", "block"]]
    pt, lo, hi = E.mb.block_bootstrap_mae_diff(w[B_PRIMARY].to_numpy(), w[B_CONTROL].to_numpy(),
                                               meta.basin.to_numpy(), meta.block.to_numpy(), E.N_BOOT, SEED)
    lotbo_vs_block = {"mae_diff": pt, "lo90": lo, "hi90": hi}
    choices = []
    for r in res:
        if r.model in (B_PRIMARY, B_CONTROL, "Convex_Stack"):
            choices.append({"model": r.model, "outer_fold": r.fold, **r.info})
    choices = pd.DataFrame(choices)
    by = lb.set_index("model")
    lot = choices[choices.model == B_PRIMARY]
    n_linear = int(sum((c in B_LINEAR_L1) and (wv > 0) for c, wv in zip(lot.candidate, lot.w)))
    r, c9, cs = by.loc[B_PRIMARY], by.loc[B_CONTROL], by.loc["Convex_Stack"]
    h_b1 = n_linear >= 2
    h_b2 = {"mae_below_Stack_BlockCV_9": bool(r.mae_pooled_3basin < c9.mae_pooled_3basin),
            "mae_below_Convex_Stack": bool(r.mae_pooled_3basin < cs.mae_pooled_3basin),
            "winkler_le_Stack_BlockCV_9": bool(r.cross_conformal_winkler <= c9.cross_conformal_winkler),
            "winkler_le_Convex_Stack": bool(r.cross_conformal_winkler <= cs.cross_conformal_winkler)}
    supported = h_b1 and all(h_b2.values())
    fails = ([] if h_b1 else ["H_B1"]) + [k for k, v in h_b2.items() if not v]
    lb["role"] = lb.model.map({B_PRIMARY: "primary", B_CONTROL: "control"}).fillna("reference")
    _write_csv(lb, out / "exp_b_edge_loss_stack_leaderboard.csv")
    _write_csv(intervals[intervals.interval_type == "cross_conformal"], out / "exp_b_edge_loss_stack_intervals.csv")
    _write_csv(choices, out / "exp_b_stack_choices.csv")
    keep = ("mae_pooled_3basin", "mae_terrebonne", "mae_barataria", "mae_breton", "worst_basin_mae", "heavy_bias",
            "bias_pooled_3basin", "pooled_diff_lo90", "pooled_diff_hi90", "n_basins_better_than_OLS",
            "cross_conformal_coverage", "cross_conformal_winkler", "cross_conformal_groups_n100",
            "cross_conformal_groups_in_band", "verdict", "verdict_reason", "tuned")
    summary = {"experiment": "B", "primary": B_PRIMARY, "control": B_CONTROL, "smoke": smoke,
               "n_cells": int(len(d)), "H_B1": {"linear_l1_choice_folds": n_linear, "holds": h_b1},
               "H_B2": h_b2, "H_B_supported": supported,
               "H_B_verdict": "H_B supported" if supported else "H_B not supported (fails " + ", ".join(fails) + ")",
               "lotbo_vs_blockcv9_block_bootstrap": lotbo_vs_block,
               "stack_choices": choices.to_dict(orient="records"),
               "rows": {m: {c: by.loc[m, c] for c in keep} for m in models},
               "reproduction_checks": checks, "runtime_s": time.time() - t_start}
    _write_json(out / "exp_b.json", summary)
    return summary


# ================================================================================================ Experiment C

class ClassBiasCentered(MB.Model):
    """base - offset[class]; the offset is the station-weighted mean (or median) of the base model's inner
    out-of-fold error on the training rows (inner GroupKFold over spec.block_col). Unknown classes use the pooled
    station-weighted offset."""

    def __init__(self, base, stat: str = "mean", class_col: str = "oil_class"):
        super().__init__(None)
        if stat not in ("mean", "median"):
            raise ValueError(stat)
        self.base, self.stat, self.class_col = base, stat, class_col
        self.native_interval = False

    def fit(self, train, spec):
        self.spec_ = spec
        y = train[spec.target].to_numpy(float)
        folds = MB.grouped_folds(train[spec.block_col], spec.inner_splits)
        self.oof_ = MB.oof_predictions(self.base, train, spec, folds)
        st = (pd.DataFrame({"g": train[spec.block_col].to_numpy(), "c": train[self.class_col].astype(str).to_numpy(),
                            "e": self.oof_ - y})
              .groupby(["g", "c"], sort=True).e.mean().reset_index())
        agg = np.mean if self.stat == "mean" else np.median
        self.pooled_ = float(agg(st.e.to_numpy()))
        self.offsets_ = {c: float(agg(s.e.to_numpy())) for c, s in st.groupby("c", sort=True)}
        self.base_ = self.base().fit(train, spec)
        return self

    def predict(self, X):
        off = X[self.class_col].astype(str).map(self.offsets_).fillna(self.pooled_).to_numpy(float)
        return np.asarray(self.base_.predict(X), float) - off

    def artifacts(self):
        out = {"oof": self.oof_, "pooled_offset": np.array([self.pooled_]),
               "offsets": np.array([self.offsets_[c] for c in sorted(self.offsets_)])}
        out.update({f"base.{k}": v for k, v in self.base_.artifacts().items()})
        return out

    def describe(self):
        return {"pooled_offset": self.pooled_, **{f"offset_{c}": v for c, v in self.offsets_.items()}}


def exp_c(out: Path, n: int, workers: int, n_jobs: int, cache_dir: str | None, official: bool) -> dict:
    t_start = time.time()
    for m in (*C_PRIMARY, *C_DIAGNOSTIC):
        H.FAMILY.setdefault(m, "hybrid_debiased" if m.startswith("Hybrid") else "tree_debiased")
    cells = H.all_cells()
    grids = H.process_grids(n, workers, cache_dir)
    spec = H.make_spec(loso=False)
    lbs, ivs, offs, checks = [], [], [], {}
    for set_name in ("core", "extended"):
        df, f5 = H.build_f5_set(set_name)
        pred_mat = F.predictions(grids, df, GATED_MODE)
        if official:
            cal = F.calibrate(pred_mat, df)
            d = float(np.max(np.abs(cal["calibrated"] - f5["P_v3c_burial_calibrated"].to_numpy(float))))
            if d > REPRO_TOL_PRED:
                raise AssertionError(f"[C] {set_name}: P_v3c draws differ from F5/v3 by {d}")
            checks[f"C {set_name} P_v3c_burial_calibrated max |diff| vs F5/v3"] = d
        base = H.factories(spec, cells, set(df.station), pred_mat, df.code.to_numpy(), cache_dir,
                           models=C_REFERENCES)
        fac = dict(base)
        for b in ("HGBR_L1_Mono", "Hybrid_Pv3_Plus_HGBR_Mono"):
            fac[f"{b}_ClassMean"] = partial(ClassBiasCentered, base[b], "mean")
            fac[f"{b}_ClassMedian"] = partial(ClassBiasCentered, base[b], "median")
        t0 = time.time()
        res = MB.run_outer_cv(df, spec, fac, "fold", conformal_schemes=("cross",), alpha=H.ALPHA, n_jobs=n_jobs)
        print(f"[C] {set_name}: {len(res)} fold fits in {time.time() - t0:.0f} s", flush=True)
        lb, iv, preds = H.score_set(set_name, df, res, spec, list(fac))
        if official:
            _assert_table(lb, _committed_rows(H.OUT / "pah_hybrid_leaderboard.csv", set_name, C_REFERENCES,
                                              C_TABLE_COLS), f"C {set_name}", checks)
        for r in res:
            if r.model in (*C_PRIMARY, *C_DIAGNOSTIC):
                offs.append({"set": set_name, "model": r.model, "fold": r.fold, **r.info})
        lbs.append(_relabel(lb, set_name, C_DIAGNOSTIC))
        ivs.append(iv)
    lb = pd.concat(lbs, ignore_index=True)
    core = lb[lb.set == "core"].set_index("model")
    hyp = {}
    for m in C_PRIMARY:
        r = core.loc[m]
        h1 = bool(r.gate_a_point) and (int(r.folds_better) == 5 if m == "HGBR_L1_Mono_ClassMean" else True)
        hyp[m] = {"H_C1_point_gate": h1, "H_C2_bias_gate": bool(r.gate_b_bias),
                  "gates": {"a_point": bool(r.gate_a_point), "b_bias": bool(r.gate_b_bias),
                            "c_winkler": bool(r.gate_c_winkler), "d_class_coverage": bool(r.gate_d_class_coverage)},
                  "verdict": r.verdict}
    _write_csv(lb, out / "exp_c_pah_class_bias_leaderboard.csv")
    _write_csv(pd.concat(ivs, ignore_index=True), out / "exp_c_pah_class_bias_intervals.csv")
    _write_csv(pd.DataFrame(offs), out / "exp_c_class_offsets.csv")
    models = (*C_REFERENCES, *C_PRIMARY, *C_DIAGNOSTIC)
    summary = {"experiment": "C", "primary": list(C_PRIMARY), "n_draws": n, "hypotheses": hyp,
               "core": _rows(lb, "core", models), "extended": _rows(lb, "extended", models),
               "reproduction_checks": checks, "runtime_s": time.time() - t_start}
    _write_json(out / "exp_c.json", summary)
    return summary


# ================================================================================================ summary

def _fmt(v, nd=4):
    if isinstance(v, (bool, np.bool_)):
        return "PASS" if v else "FAIL"
    if isinstance(v, (float, np.floating)):
        return f"{float(v):.{nd}f}" if np.isfinite(v) else "nan"
    return str(v)


def consolidate(out: Path, protocol_sha: str) -> dict:
    parts = {k: json.loads((out / f"exp_{k.lower()}.json").read_text(encoding="utf-8"))
             for k in ("A", "B", "C") if (out / f"exp_{k.lower()}.json").exists()}
    L = ["V6.1 refinement experiments (diagnostic; nothing promoted). Generated by",
         "validation/v6_1_refinement_experiments.py. Pre-specification: docs/V6_1_REFINEMENT_PROTOCOL.md",
         f"(sha256 portable-text-v1 {protocol_sha}). Owner review required before any registry change.", ""]
    if "A" in parts:
        a = parts["A"]
        L += [f"Experiment A - {a['primary']} ({a['engine_runs']} engine runs, {a['n_draws']} draws x "
              f"{len(a['geometries'])} geometries x 3 classes; max relative mass-balance error "
              f"{a['mass_balance_max_relative_error']:.2e})", "  core (gated):"]
        for m, r in a["core"].items():
            L.append(f"    {m:28s} MAE {_fmt(r['MAE'])} heavy {_fmt(r['MAE_heavy'])} moderate {_fmt(r['MAE_moderate'])}"
                     f" | bias {_fmt(r['bias'])} heavy {_fmt(r['bias_heavy'])} moderate {_fmt(r['bias_moderate'])}"
                     f" | hi90 {_fmt(r['diff_hi90'])} folds {r['folds_better']}/5 | Winkler "
                     f"{_fmt(r['cross_conformal_winkler'])} | {r['verdict']}")
        L.append("  extended (diagnostic):")
        for m, r in a["extended"].items():
            L.append(f"    {m:28s} MAE {_fmt(r['MAE'])} light {_fmt(r['MAE_light'])} | bias heavy "
                     f"{_fmt(r['bias_heavy'])} moderate {_fmt(r['bias_moderate'])} light {_fmt(r['bias_light'])}")
        L.append("  H_A: " + "; ".join(f"{k} {_fmt(v)}" for k, v in a["H_A"].items()))
        L.append("  Gates: " + "; ".join(f"{k} {_fmt(v)}" for k, v in a["gates"].items()))
        L += [f"  VERDICT A: {a['verdict']}", ""]
    if "B" in parts:
        b = parts["B"]
        L += [f"Experiment B - {b['primary']} vs {b['control']} (ML-T1 LOBO, {b['n_cells']} cells"
              + (", SMOKE SUBSET" if b["smoke"] else "") + ")"]
        for m, r in b["rows"].items():
            L.append(f"    {m:28s} MAE {_fmt(r['mae_pooled_3basin'])} (T {_fmt(r['mae_terrebonne'])} "
                     f"Ba {_fmt(r['mae_barataria'])} Br {_fmt(r['mae_breton'])}) heavy bias {_fmt(r['heavy_bias'])}"
                     f" | Winkler {_fmt(r['cross_conformal_winkler'], 3)} | groups "
                     f"{r['cross_conformal_groups_in_band']}/{r['cross_conformal_groups_n100']} | {r['verdict']}")
        L.append("  Stack choices (outer fold: candidate, w, inner):")
        for c in b["stack_choices"]:
            L.append(f"    {c['model']:16s} {c['outer_fold']:10s} {c['candidate']:26s} w={_fmt(c['w'], 2)} "
                     f"{c.get('inner') or 'block-groupkfold5'}")
        bb = b["lotbo_vs_blockcv9_block_bootstrap"]
        L.append(f"  LOTBO - BlockCV_9 pooled MAE {bb['mae_diff']:+.4f} (90% block bootstrap {bb['lo90']:+.4f} to "
                 f"{bb['hi90']:+.4f})")
        L.append(f"  H_B1 linear-L1 choice in {b['H_B1']['linear_l1_choice_folds']}/3 folds: {_fmt(b['H_B1']['holds'])}")
        L.append("  H_B2: " + "; ".join(f"{k} {_fmt(v)}" for k, v in b["H_B2"].items()))
        L += [f"  VERDICT B: {b['H_B_verdict']}; Session 5 verdict {b['rows'][b['primary']]['verdict']}", ""]
    if "C" in parts:
        c = parts["C"]
        L += ["Experiment C - training-fold class-bias-centred monotone boosting (ML-T2)", "  core (gated):"]
        for m, r in c["core"].items():
            L.append(f"    {m:40s} MAE {_fmt(r['MAE'])} | bias {_fmt(r['bias'])} heavy {_fmt(r['bias_heavy'])} "
                     f"moderate {_fmt(r['bias_moderate'])} | hi90 {_fmt(r['diff_hi90'])} folds {r['folds_better']}/5"
                     f" | Winkler {_fmt(r['cross_conformal_winkler'])} | {r['verdict']}")
        L.append("  extended (diagnostic):")
        for m, r in c["extended"].items():
            L.append(f"    {m:40s} MAE {_fmt(r['MAE'])} | bias heavy {_fmt(r['bias_heavy'])} moderate "
                     f"{_fmt(r['bias_moderate'])} light {_fmt(r['bias_light'])} | {r['verdict']}")
        for m, h in c["hypotheses"].items():
            L.append(f"  {m}: H_C1 {_fmt(h['H_C1_point_gate'])}; H_C2 {_fmt(h['H_C2_bias_gate'])}; gates "
                     + "; ".join(f"{k} {_fmt(v)}" for k, v in h["gates"].items()) + f"; VERDICT {h['verdict']}")
        L.append("")
    L.append("Reproduction checks: " + str(sum(len(p.get("reproduction_checks", {})) for p in parts.values()))
             + " passed (hard assertions; a failure aborts the run).")
    (out / "summary.txt").write_text("\n".join(L) + "\n", encoding="utf-8")
    combined = {"protocol": str(PROTOCOL.relative_to(ROOT)).replace("\\", "/"), "protocol_sha256": protocol_sha,
                "protocol_hash_policy": PORTABLE_TEXT_V1, "status": "diagnostic; nothing promoted",
                "registry_changed": False, "experiments": parts}
    _write_json(out / "v6_1_refinements.json", combined)
    return combined


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--experiments", default="A,B,C")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--n-draws", type=int, default=F.N_DRAWS)
    ap.add_argument("--smoke", action="store_true", help="tiny draws and a block subset; requires --out")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--n-jobs", type=int, default=-1)
    ap.add_argument("--cache-dir", default=str(Path(tempfile.gettempdir()) / "ml_pah_hybrid_cache"))
    a = ap.parse_args(argv)
    exps = [e.strip().upper() for e in a.experiments.split(",") if e.strip()]
    if not set(exps) <= {"A", "B", "C"}:
        raise SystemExit(f"unknown experiments {exps}")
    n = 40 if a.smoke else a.n_draws
    official = (not a.smoke) and n == F.N_DRAWS and Path(a.out).resolve() == OUT.resolve()
    out = check_out(Path(a.out), official)
    if not PROTOCOL.exists():
        raise SystemExit(f"{PROTOCOL} is missing; the protocol must exist before any run")
    protocol_sha = file_sha256(PROTOCOL, PORTABLE_TEXT_V1)
    os.environ.setdefault("PYTHONWARNINGS", "ignore")
    Path(a.cache_dir).mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    full_draws = n == F.N_DRAWS and not a.smoke
    for e in exps:
        if e == "A":
            exp_a(out, n, a.workers, a.n_jobs, a.cache_dir, full_draws)
        elif e == "B":
            exp_b(out, a.n_jobs, not a.smoke, a.smoke)
        else:
            exp_c(out, n, a.workers, a.n_jobs, a.cache_dir, full_draws)
        consolidate(out, protocol_sha)
    print((out / "summary.txt").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
