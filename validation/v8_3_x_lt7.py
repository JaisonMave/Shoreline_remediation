"""V8.3 experiment X-LT7 (pre-registered in docs/autonomous_v8_3/EXPERIMENT_REGISTER.csv; binding design = decision D15 in
docs/autonomous_v8_3/DECISION_LOG.md, 2026-12-11).

Question: do WIS (USACE Wave Information Studies Gulf hindcast) wave-climate features, projected onto each cell's shore
normal, improve leave-one-basin-out (LOBO) erosion transfer R2 on the three original basins (Terrebonne, Barataria, Breton),
and does interval wave energy explain epoch-to-epoch land loss?

Part 1 (primary): T3-cell|common and T3-1km|common; scored rows identical to X-LT5/X-LT6 (asserted against the saved X-LT6
observed.csv.gz).  Arms (each with no WIS / W-pre / W-hind):  X6:EPH HGBR_L1_Mono and STACK trained on set (b) = original
other basins + the three extra Louisiana basins; X5:E8_nooil HGBR_L1_Mono and STACK trained on the other original basins only.
W-pre = 1980-2009 climatology (forecast-time).  W-hind = 2010-2025 (HINDCAST, labelled, reported separately).
Part 2 (secondary, hindcast): cell x NAIP-epoch-interval panel, target = interval land-loss rate; LOBO; pooled R2 and a
descriptive within-cell decomposition.  Every arm is reported; no winner is selected.

Features are built by scripts/v8_3_wis_features.py (definitions in its docstring and data/external/v8_3_wis/SOURCE.md).
Everything decided before any model was scored is in DEVIATIONS (also written to summary.json).
Outputs: results/v8_3_experiments/x_lt7/.   Usage: python validation/v8_3_x_lt7.py [n_jobs<=2]   Texas data are not used.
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
import v8_3_x_lt6 as W  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "x_lt7"
X5, X6 = ROOT / "results" / "v8_3_experiments" / "x_lt5", ROOT / "results" / "v8_3_experiments" / "x_lt6"
WIS = ROOT / "data" / "external" / "v8_3_wis"
BASINS, N_BOOT, HIST, KEYS = X.BASINS, V.N_BOOT, V.HIST, W.KEYS

WIS_PRE = ["wis_pre_log_P", "wis_pre_hs_p95", "wis_pre_log_Ponshore", "wis_pre_storm_onshore_h_yr"]
WIS_HIND = [c.replace("_pre_", "_hind_") for c in WIS_PRE]
WIS_INT = ["wis_int_log_P", "wis_int_log_Ponshore", "wis_int_storm_onshore_h_yr"]
WIS_ALL = WIS_PRE + WIS_HIND
WIS_MONO = ("wis_pre_log_Ponshore", "wis_hind_log_Ponshore", "wis_int_log_Ponshore")   # the onshore POWER features only
VARIANTS = (("", "none", "no WIS (comparator)", []), ("+Wpre", "pre", "W-pre 1980-2009 (forecast-time)", WIS_PRE),
            ("+Whind", "hind", "W-hind 2010-2025 (HINDCAST, labelled)", WIS_HIND))
LINEAGES = (("X6", "EPH", "b", "X-LT6 EPH, trained on original + extra basins (b)"),
            ("X5", "E8_nooil", "a", "X-LT5 E8_nooil, trained on the other original basins only (a)"))
KINDS = (("HGBR_L1_Mono", "HGBR"), ("STACK", "STACK"))

DEVIATIONS = [
    "D1 (WIS source): USACE ERDC WIS Gulf of Mexico hindcast, 365 save points, hourly 1980-01-01 to 2026-01-01, OPeNDAP "
    "(chlthredds.erdc.dren.mil).  Variables waveHs, waveTpPeak, waveMeanDirection (direction waves come FROM).  Nearest valid "
    "node = haversine-nearest save point with >= 90 percent valid hours over 1980-2025 and over 1980-2009; all cells (the "
    "12,696-cell X-LT5 panel and the three extra basins) are assigned a node; distances are reported, no distance cap was set.",
    "D2 (power / period choice): P = rho g^2 Hs^2 Te / (64 pi), rho 1025, g 9.81, Te = 0.9 Tp(peak) because WIS provides no "
    "Tm-1,0 in the downloaded variables.  This is an approximation of the energy period.  P is the wave energy flux at the "
    "WIS save point (depths 5-454 m); it is not deep-water power for the shallow save points that serve the marsh basins.",
    "D3 (shore normal): shore_normal_deg from the existing E2 physical features (scripts/v8_3_physical_features.py, column "
    "of cell_physical_features*): compass bearing of the shore normal pointing toward open water, the same convention as "
    "the existing wave_power_onshore_w_m (cos = 1 when the waves come from the direction the shore faces).  Onshore weight = "
    "max(cos(normal - wave_from_direction), 0), computed with 1-degree direction bins (centre of bin; error <= 0.5 degree).",
    "D4 (features, fixed before scoring): per window log1p(mean P kW/m), P95(Hs), log1p(mean onshore-projected P kW/m; mean over "
    "all valid hours, offshore-directed hours contribute 0), onshore storm hours per year.  The storm threshold is the node's "
    "1980-2009 P95(Hs) for BOTH windows: Hs > within-window P95 would make the unconditional storm-hour count 5 percent of "
    "hours by construction, so the registered 'storm hours above P95' is implemented as the count of hours above the W-pre "
    "P95 whose wave direction has a positive onshore component (cos > 0).  W-pre = t < 2010-01-01 strictly (the stamp "
    "2010-01-01 00:00 is hindcast); W-hind = 2010-01-01 <= t < 2026-01-01.",
    "D5 (monotone): +1 on the onshore power feature only (wis_pre_log_Ponshore / wis_hind_log_Ponshore / wis_int_log_Ponshore).  "
    "P95 Hs, mean power and storm hours are unconstrained.  Other constraints are X-LT6/X-LT5 (V.MONO restricted to the family).",
    "D6 (arms): X6:EPH (35 columns) and X5:E8_nooil (E6 + HIST) x {HGBR_L1_Mono, STACK (0.5 HGBR + 0.5 ExtraTrees, fixed)} x "
    "{no WIS, W-pre (+4 columns), W-hind (+4 columns)} = 12 arms per set.  The X6 arms are trained on set (b), the X5 arms on set "
    "(a); the extra-basin rows get WIS features from their own nearest WIS node.  Rows, folds and models are those of X-LT6/X-LT5; "
    "the no-WIS arms are re-fitted here and compared with the saved X-LT6/X-LT5 numbers (replication_check in summary.json).",
    "D7 (statistics): pooled LOBO R2/RMSE/MAE/bias; 90% 2 km-block cluster bootstrap (seed 0, 2000 draws) for R2 and for dR2 "
    "against the same arm without WIS on the same rows (also per basin).  W-hind arms are HINDCAST (use 2010-2025 forcing "
    "that overlaps the outcome period) and are never forecast skill.  No winner is selected; no gate is evaluated.",
    "D8 (Part 2): interval panel from the X-LT3 T3-cell|common cohort cells of the original three basins (QC 0.10 files, "
    "valid_fraction >= 0.9), consecutive epoch pairs (2010-13, 13-15, 15-17, 17-19, 19-21, 21-23, 23-25) with both epochs valid.  "
    "Target = -100 x (land_{k+1} - land_k) / (t_{k+1} - t_k) (positive = loss, same scaling as T3, per year).  Predictors: "
    "EPH (35 static columns) + interval W-hind (mean power, onshore power, onshore storm hours/yr over [flight date k, "
    "flight date k+1) per cell).  Arms: P2:static (EPH), P2:static+Wint, P2:Wint-only; HGBR_L1_Mono; LOBO over the three "
    "basins; 90% 2 km-block cluster bootstrap.  HINDCAST: interval forcing overlaps the outcome.",
    "D9 (within-cell decomposition): anomalies = y and prediction minus their cell means over the cell's own held-out "
    "intervals (cells with >= 2 intervals).  Demeaning a test cell uses its own outcomes, so the within-cell R2 is a "
    "DESCRIPTIVE decomposition, not forecast skill.  The cell-mean R2 (cell means of y vs of predictions) is the matching "
    "between-cell part.  No CI is computed for these two descriptive quantities.",
    "D10 (storage): held-out predictions %.5g; independent_recompute.csv recomputes R2/RMSE/MAE with sklearn from the saved "
    "files.  Texas TXY data and the post-2018 hold-out are not used.  The WIS raw downloads (data/raw/v8_3_wis/) are git-ignored.",
]


# ------------------------------------------------------------------------------------------------ data
def load_wis() -> pd.DataFrame:
    w = pd.read_csv(WIS / "cell_wis_features.csv.gz")
    return w[["cell", "wis_node", "wis_dist_km"] + WIS_ALL]


def mono_for(feats) -> dict:
    m = W.mono_for(feats)
    m.update({c: 1 for c in feats if c in WIS_MONO})
    return m


def build_orig_sets(panel: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """The X-LT5 T3-cell|common and T3-1km|common frames (same cohort/units/targets as V.build_sets) with WIS columns."""
    t3f = T.make_families()
    feats_all = sorted(set(t3f["E7"]))
    d3 = T.build_t3(panel, "qc010")
    cohort = d3[d3.in_cohort].reset_index(drop=True)
    common = cohort[cohort[feats_all].notna().all(axis=1)].reset_index(drop=True)
    frames = T.model_frames(common, feats_all + HIST + WIS_ALL)
    return {"T3-cell|common": frames["T3-cell"], "T3-1km|common": frames["T3-1km"]}, common


def extra_frames_wis(coh: pd.DataFrame, fams: dict) -> dict[str, pd.DataFrame]:
    cols = sorted(set(fams["EPH"]) | set(WIS_ALL))
    cell = L.cell_frame(coh, "t3")
    km = L.aggregate_units(coh, "blk", "t3", cols)
    keep = ["unit", "basin", "grp", "oil_mode", "n_cells", "y"] + cols
    return {"T3-cell|common": cell[keep], "T3-1km|common": km[keep]}


def assert_rows_match_x_lt6(orig: dict) -> dict:
    o6 = pd.read_csv(X6 / "observed.csv.gz")
    chk = {}
    for k in KEYS:
        a = orig[k][["unit", "y", "basin", "grp"]].reset_index(drop=True)
        b = o6[o6.set == k][["unit", "y", "basin", "grp"]].reset_index(drop=True)
        assert len(a) == len(b) and (a.unit.to_numpy() == b.unit.to_numpy()).all(), f"{k}: scored units differ from X-LT6"
        assert np.allclose(a.y, b.y, atol=1e-4) and (a.basin == b.basin).all() and (a.grp == b.grp).all()
        chk[k] = {"n": int(len(a)), "max_abs_dy": float(np.abs(a.y - b.y).max()), "identical_units": True}
    return chk


def make_arms() -> dict:
    fams5, fams6 = V.make_families(), W.make_families()
    arms = {}
    for lin, fam, tset, _ in LINEAGES:
        base = list(fams6[fam] if lin == "X6" else fams5[fam])
        for suffix, kind in KINDS:
            for vs, vtag, _, extra in VARIANTS:
                feats = base + extra
                arms[f"{lin}:{fam}:{suffix}{vs}"] = dict(
                    feats=feats, factory=V.model_factory(kind, False), spec=F4.spec_for(mono_for(feats), feats),
                    family=fam, kind=kind, lineage=lin, tset=tset, wis=vtag, base=f"{lin}:{fam}:{suffix}")
    return arms


def forecast_label(vtag: str) -> str:
    return {"none": "no WIS", "pre": "forecast-time (W-pre 1980-2009)", "hind": "HINDCAST (W-hind 2010-2025)",
            "int": "HINDCAST (interval W, Part 2)"}[vtag]


# ------------------------------------------------------------------------------------------------ scoring
def _metrics(s: pd.DataFrame) -> dict:
    r = M.regression_metrics(s.y.to_numpy(), s.pred.to_numpy())
    return {"n": r["n"], "r2": r["r2"], "rmse": r["rmse"], "mae": r["mae"], "bias": r["bias"]}


def leaderboard(P: pd.DataFrame, arms: dict, meta: dict) -> pd.DataFrame:
    rows = []
    for arm, s in P.groupby("model", sort=False):
        s = s.sort_values("row").reset_index(drop=True)
        a = arms[arm]
        lo, hi, _ = M.bootstrap_ci(s, "y", "pred", "r2", group="grp", n_boot=N_BOOT, seed=0)
        row = {**meta, "arm": arm, "lineage": a["lineage"], "family": a["family"], "model": a["kind"], "wis": a["wis"],
               "wis_label": forecast_label(a["wis"]), "train_set": a["tset"], "n_features": len(a["feats"]),
               **_metrics(s), "r2_lo90": lo, "r2_hi90": hi}
        for b in BASINS:
            g = s[s.basin == b]
            rb = _metrics(g)
            row.update({f"r2_{b}": rb["r2"], f"rmse_{b}": rb["rmse"], f"n_{b}": rb["n"]})
        rows.append(row)
    return pd.DataFrame(rows)


def paired_table(P: pd.DataFrame, arms: dict, meta: dict) -> pd.DataFrame:
    rows = []
    by = {k: g.set_index("row").sort_index() for k, g in P.groupby("model", sort=False)}
    for arm, a in arms.items():
        if a["wis"] == "none":
            continue
        ref, s = by[a["base"]], by[arm]
        assert (s.index == ref.index).all(), "scored rows differ between arms"
        for scope in ("pooled",) + BASINS:
            sel = np.ones(len(ref), bool) if scope == "pooled" else (ref.basin == scope).to_numpy()
            pt, lo, hi = V._paired(s[sel], ref[sel], N_BOOT)
            rows.append({**meta, "arm": arm, "comparator": a["base"], "lineage": a["lineage"], "family": a["family"],
                         "model": a["kind"], "wis": a["wis"], "wis_label": forecast_label(a["wis"]), "scope": scope,
                         "n": int(sel.sum()), "dR2": pt, "dR2_lo90": lo, "dR2_hi90": hi,
                         "ci_excludes_zero": bool(np.isfinite(lo) and (lo > 0 or hi < 0))})
    return pd.DataFrame(rows)


def independent_recompute(lb_name: str, pred_name: str, obs_name: str, keys: list[str]) -> pd.DataFrame:
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
    lb = pd.read_csv(OUT / lb_name)
    P = pd.read_csv(OUT / pred_name)
    O = pd.read_csv(OUT / obs_name)
    rows = []
    for _, r in lb.iterrows():
        s = P[(P.set == r["set"]) & (P.model == r.arm)].merge(O[O.set == r["set"]][["unit", "y"]], on="unit", validate="m:1")
        r2 = float(r2_score(s.y, s.pred))
        rmse = float(np.sqrt(mean_squared_error(s.y, s.pred)))
        mae = float(mean_absolute_error(s.y, s.pred))
        rows.append({"set": r["set"], "arm": r.arm, "n": int(len(s)), "n_leaderboard": int(r.n), "r2_leaderboard": float(r.r2),
                     "r2_sklearn": r2, "r2_abs_diff": abs(r2 - float(r.r2)), "rmse_abs_diff": abs(rmse - float(r.rmse)),
                     "mae_abs_diff": abs(mae - float(r.mae))})
    return pd.DataFrame(rows)


def _write(df: pd.DataFrame, name: str, gz: bool = False, fmt: str = "%.6g"):
    df.to_csv(OUT / (name + (".gz" if gz else "")), index=False, lineterminator="\n", float_format=fmt)


def _gzip_file(name: str):
    with open(OUT / name, "rb") as fi, gzip.open(OUT / (name + ".gz"), "wb") as fo:
        shutil.copyfileobj(fi, fo)
    (OUT / name).unlink()


# ------------------------------------------------------------------------------------------------ Part 2
def interval_panel(common: pd.DataFrame) -> pd.DataFrame:
    """cell x consecutive-epoch interval rows for the T3-cell common-cohort cells (original basins)."""
    cells = pd.Index(common.cell)
    a = T.epoch_arrays("qc010", cells)
    ok = (a["valid"] >= T.MIN_VALID_FRAC) & np.isfinite(a["land"]) & np.isfinite(a["t"])
    iw = pd.read_csv(WIS / "cell_interval_wis.csv.gz").set_index(["cell", "k"])
    base = common.reset_index(drop=True)
    parts = []
    for k in range(len(T.EPOCHS) - 1):
        both = ok[:, k] & ok[:, k + 1]
        dt = a["t"][:, k + 1] - a["t"][:, k]
        sel = both & (dt > 0)
        d = base[sel].copy()
        d["interval"] = f"{T.EPOCHS[k]}-{T.EPOCHS[k + 1]}"
        d["k"] = k
        d["dt_yr"] = dt[sel]
        d["y"] = -100.0 * (a["land"][sel, k + 1] - a["land"][sel, k]) / dt[sel]
        parts.append(d)
    p = pd.concat(parts, ignore_index=True)
    idx = pd.MultiIndex.from_arrays([p.cell, p.k])
    for c in WIS_INT:
        p[c] = iw[c].reindex(idx).to_numpy()
    p["unit"] = p.cell.astype(str) + "|" + p.interval
    p["grp"] = p.block
    p["oil_mode"] = p.max_oiling.astype(str)
    p["n_cells"] = 1
    p = p.dropna(subset=WIS_INT + ["y"]).reset_index(drop=True)
    return p


def part2_arms(fams6: dict) -> dict:
    eph = list(fams6["EPH"])
    out = {}
    for name, feats in (("P2:static", eph), ("P2:static+Wint", eph + WIS_INT), ("P2:Wint-only", list(WIS_INT))):
        out[name] = dict(feats=feats, factory=V.model_factory("HGBR", False), spec=F4.spec_for(mono_for(feats), feats),
                         family="EPH" if "static" in name else "-", kind="HGBR", wis="int", base="P2:static")
    return out


def within_cell_decomposition(s: pd.DataFrame) -> dict:
    """Descriptive: R2 of cell-demeaned anomalies and R2 of cell means (cells with >= 2 held-out intervals)."""
    d = s.copy()
    d["n_c"] = d.groupby("cell").y.transform("size")
    d = d[d.n_c >= 2]
    if d.empty:
        return {"n_rows": 0, "n_cells": 0, "r2_within_cell": np.nan, "corr_within_cell": np.nan, "r2_cell_mean": np.nan,
                "var_share_within": np.nan}
    ya, pa = d.y - d.groupby("cell").y.transform("mean"), d.pred - d.groupby("cell").pred.transform("mean")
    ss = float((ya ** 2).sum())
    cm = d.groupby("cell")[["y", "pred"]].mean()
    return {"n_rows": int(len(d)), "n_cells": int(d.cell.nunique()),
            "r2_within_cell": float(1 - ((ya - pa) ** 2).sum() / ss) if ss > 0 else np.nan,
            "corr_within_cell": float(np.corrcoef(ya, pa)[0, 1]) if ss > 0 and pa.std() > 0 else np.nan,
            "r2_cell_mean": float(M.regression_metrics(cm.y.to_numpy(), cm.pred.to_numpy())["r2"]),
            "var_share_within": float(ss / ((d.y - d.y.mean()) ** 2).sum())}


def run_part2(common: pd.DataFrame, fams6: dict, n_jobs: int):
    from joblib import Parallel, delayed
    p = interval_panel(common)
    arms = part2_arms(fams6)
    folds = F4.make_folds(p, "LOBO")
    jobs = [(n, a["factory"], tr, te, a["spec"], f) for f, tr, te in folds for n, a in arms.items()]
    parts = Parallel(n_jobs=min(n_jobs, 2), backend="loky")(delayed(F4.fit_predict_job)(*j) for j in jobs)
    P = pd.concat(parts, ignore_index=True)
    for c in ("y", "unit", "basin", "grp", "cell", "interval"):
        P[c] = p[c].reindex(P.row).to_numpy()
    meta = {"set": "interval|LOBO", "target": "interval land-loss rate (per year)"}
    lb = leaderboard(P.assign(), {**{n: {**a, "lineage": "P2", "tset": "LOBO"} for n, a in arms.items()}}, meta)
    pd_ = paired_table(P, {n: {**a, "lineage": "P2"} for n, a in arms.items()}, meta)
    pd_ = pd_[pd_.arm != "P2:Wint-only"]
    wc = []
    for n in arms:
        s = P[P.model == n]
        wc.append({"arm": n, "scope": "pooled", **within_cell_decomposition(s)})
        for b in BASINS:
            wc.append({"arm": n, "scope": b, **within_cell_decomposition(s[s.basin == b])})
    return p, P, lb, pd_, pd.DataFrame(wc)


# ------------------------------------------------------------------------------------------------ driver
def replication_check(LB: pd.DataFrame) -> list[dict]:
    l6 = pd.read_csv(X6 / "leaderboard.csv")
    l5 = pd.read_csv(X5 / "leaderboard.csv")
    out = []
    for _, r in LB[LB.wis == "none"].iterrows():
        if r.lineage == "X6":
            ref = l6[(l6.set == r["set"]) & (l6.train_set == "b") & (l6.arm == f"{r.family}:{"HGBR_L1_Mono" if r.model == "HGBR" else r.model}")]
        else:
            ref = l5[(l5.set == r["set"]) & (l5.protocol == "LOBO") & (l5.arm == r.arm.split(":", 1)[1])]
        out.append({"set": r["set"], "arm": r.arm, "r2_here": float(r.r2),
                    "r2_saved": float(ref.r2.iloc[0]) if len(ref) else None,
                    "abs_diff": abs(float(r.r2) - float(ref.r2.iloc[0])) if len(ref) else None})
    return out


def main(n_jobs: int = 2) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    n_jobs = min(n_jobs, 2)
    t0 = time.time()
    fams5, fams6 = V.make_families(), W.make_families()
    arms = make_arms()
    # leakage: no-WIS and W-pre feature names must pass the outcome-period name check; W-hind names are labelled hindcast
    leak = {a: V.leakage_violations(v["feats"]) for a, v in arms.items()}
    assert all(not leak[a] for a, v in arms.items() if v["wis"] != "hind"), "outcome-period name in a non-hindcast arm"
    wis = load_wis()
    panel = X.load().reset_index(drop=True)
    proc = pd.read_csv(T.PROC).drop(columns=["basin", "ix", "iy", "cell_2km", "lat", "lon"])
    panel = panel.merge(proc, on="cell", how="left", validate="1:1")
    panel = V.load_hist(panel)
    panel = panel.merge(wis, on="cell", how="left", validate="1:1")
    assert panel[WIS_ALL].notna().all().all(), "WIS features incomplete for the original panel"
    orig, common = build_orig_sets(panel)
    row_check = assert_rows_match_x_lt6(orig)
    print("scored rows identical to X-LT6", round(time.time() - t0), "s", flush=True)
    fams6 = W.make_families()
    ed = W.load_extra(fams6).merge(wis, on="cell", how="left", validate="1:1")
    coh = W.extra_cohort(ed, fams6)
    assert coh[WIS_ALL].notna().all().all(), "WIS features incomplete for extra-basin training cells"
    ef = extra_frames_wis(coh, fams6)
    lbs, pds, preds, obs, cohort_rows = [], [], [], [], []
    for k in KEYS:
        df = orig[k].reset_index(drop=True)
        need = sorted(set(sum([a["feats"] for a in arms.values()], [])))
        miss = [c for c in need if c not in df.columns]
        assert not miss, f"{k}: missing {miss}"
        allf = W.combine(df[["unit", "basin", "grp", "oil_mode", "n_cells", "y"] + [c for c in need if c in df.columns]], ef[k])
        P = pd.concat([W.run_set(allf, {n: a for n, a in arms.items() if a["tset"] == ts}, (ts,), n_jobs)
                       for ts in ("b", "a")], ignore_index=True)
        meta = {"set": k, "target": "T3-cell" if k.startswith("T3-cell") else "T3-1km"}
        lbs.append(leaderboard(P, arms, meta))
        pds.append(paired_table(P, arms, meta))
        preds.append(P.assign(set=k)[["set", "tset", "model", "fold", "unit", "pred"]])
        obs.append(df[["unit", "y", "basin", "grp"]].assign(set=k))
        cohort_rows += [{"set": k, "role": "scored (original, X-LT5 cohort)", "basin": b, "n": int((df.basin == b).sum())}
                        for b in BASINS]
        cohort_rows += [{"set": k, "role": "training only (extra) for X6 arms", "basin": b,
                         "n": int((ef[k].basin == b).sum())} for b in W.EXTRA_BASINS]
        print(k, "done", round(time.time() - t0), "s", flush=True)
    LB, PD = pd.concat(lbs, ignore_index=True), pd.concat(pds, ignore_index=True)
    _write(LB, "leaderboard.csv")
    _write(PD, "paired.csv")
    _write(pd.concat(preds, ignore_index=True), "heldout_predictions.csv", gz=True, fmt="%.5g")
    _write(pd.concat(obs, ignore_index=True), "observed.csv")
    _gzip_file("observed.csv")
    _write(pd.DataFrame(cohort_rows), "cohort.csv")
    IR = independent_recompute("leaderboard.csv", "heldout_predictions.csv.gz", "observed.csv.gz", list(KEYS))
    _write(IR, "independent_recompute.csv", fmt="%.10g")
    nodes = pd.read_csv(WIS / "wis_nodes.csv")
    _write(nodes, "wis_nodes.csv")
    cw = pd.read_csv(WIS / "cell_wis_features.csv.gz")
    dist = cw.groupby(["group", "basin"]).wis_dist_km.describe(percentiles=[0.5, 0.9]).reset_index()
    dist["n_nodes"] = dist.basin.map(cw.groupby("basin").wis_node.nunique())
    _write(dist, "wis_distance_by_basin.csv")
    print("part 1 written", round(time.time() - t0), "s", flush=True)
    # ---- part 2
    p2, P2, lb2, pd2, wc2 = run_part2(common, fams6, n_jobs)
    _write(lb2, "part2_leaderboard.csv")
    _write(pd2, "part2_paired.csv")
    _write(wc2, "part2_within_cell.csv")
    _write(P2.assign(set="interval|LOBO")[["set", "model", "fold", "unit", "pred"]], "part2_heldout_predictions.csv", gz=True,
           fmt="%.5g")
    _write(p2[["unit", "cell", "interval", "basin", "grp", "y"]].assign(set="interval|LOBO"), "part2_observed.csv")
    _gzip_file("part2_observed.csv")
    ir2 = independent_recompute("part2_leaderboard.csv", "part2_heldout_predictions.csv.gz", "part2_observed.csv.gz", [])
    _write(ir2, "part2_independent_recompute.csv", fmt="%.10g")
    _write(pd.DataFrame({"interval": p2.interval.value_counts().sort_index().index,
                         "n_rows": p2.interval.value_counts().sort_index().to_numpy()}), "part2_cohort.csv")
    summary = {"experiment": "X-LT7", "decision": "D15", "n_boot": N_BOOT, "deviations": DEVIATIONS,
               "wis_features": {"pre": WIS_PRE, "hind": WIS_HIND, "interval": WIS_INT, "monotone_wis": list(WIS_MONO)},
               "arms": {a: {"n_features": len(v["feats"]), "train_set": v["tset"], "wis": v["wis"],
                            "monotone": mono_for(v["feats"])} for a, v in arms.items()},
               "leakage_name_check": leak, "scored_rows_vs_x_lt6": row_check, "replication_check": replication_check(LB),
               "independent_recompute_max_abs_diff": {"r2": float(IR.r2_abs_diff.max()), "rmse": float(IR.rmse_abs_diff.max()),
                                                      "mae": float(IR.mae_abs_diff.max()),
                                                      "n_equal": bool((IR.n == IR.n_leaderboard).all()),
                                                      "part2_r2": float(ir2.r2_abs_diff.max()),
                                                      "part2_n_equal": bool((ir2.n == ir2.n_leaderboard).all())},
               "n_wis_nodes": int(len(nodes)), "part2_n_rows": int(len(p2)),
               "label": ("post-selection comparison on the same cells; no promotion possible; no winner selected; Texas data "
                         "and hold-out untouched; W-hind and Part 2 are HINDCAST analyses, not forecasts; WIS is an offshore "
                         "model hindcast, not an observation at the marsh edge"),
               "runtime_s": round(time.time() - t0)}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=str) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(min(int(sys.argv[1]) if len(sys.argv) > 1 else 2, 2))
