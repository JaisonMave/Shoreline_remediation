"""V8.3 WP3: reconstruct prediction-level held-out metrics for the erosion and vegetation models.

Re-runs the frozen protocols in-process (nothing in the frozen result directories is rewritten):
  erosion     validation/ml_edge_loss_benchmark.py (ML-T1, leave-one-basin-out, 12,696 NAIP cells, 19 models)
  vegetation  validation/veg_recovery_curve.py + validation/v6_4_veg_curves.py (37 units, 9 studies, LOSO, M0-M6)

Each reconstruction is first checked against the frozen aggregates (MAE to 1e-6); a mismatch is recorded, not hidden.
Then predictive R^2 and RMSE (primary) and the secondary metrics of v8_3_metrics are computed from the held-out
predictions, which are exported under results/v8_3_validation/. Training-set fits are never called validation.

Usage: python validation/v8_3_reconstruct_metrics.py [erosion|vegetation|all]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "validation"))
from shoreline_remediation import v8_3_metrics as M  # noqa: E402

OUT = ROOT / "results" / "v8_3_validation"
N_BOOT, SEED = 2000, 0


def _metric_rows(df, models, *, obs, group, extra_groups=(), baseline_model=None, label_cols=None):
    rows = []
    for m in models:
        s = df[df.model == m]
        base = None
        if baseline_model is not None:
            base = df[df.model == baseline_model].set_index("row").pred.reindex(s.row).to_numpy()
        r = M.regression_metrics(s[obs].to_numpy(), s.pred.to_numpy(), baseline=base,
                                 lower=s.lo.to_numpy() if "lo" in s else None,
                                 upper=s.hi.to_numpy() if "hi" in s else None, **(label_cols or {}))
        lo, hi, _ = M.bootstrap_ci(s.assign(_y=s[obs]), "_y", "pred", metric="r2", group=group, n_boot=N_BOOT,
                                   seed=SEED)
        rmse_lo, rmse_hi, _ = M.bootstrap_ci(s.assign(_y=s[obs]), "_y", "pred", metric="rmse", group=group,
                                             n_boot=N_BOOT, seed=SEED)
        rows.append({"model": m, "scope": "pooled", "weighting": "observation", **r,
                     "r2_lo90": lo, "r2_hi90": hi, "rmse_lo90": rmse_lo, "rmse_hi90": rmse_hi})
        for g in extra_groups:
            gw = M.group_weighted(s.assign(_y=s[obs]), "_y", "pred", g, **(label_cols or {}))
            rows.append({"model": m, "scope": "pooled", **gw})
            for key, sub in s.groupby(g):
                rr = M.regression_metrics(sub[obs].to_numpy(), sub.pred.to_numpy(), **(label_cols or {}))
                rows.append({"model": m, "scope": f"{g}={key}", "weighting": "observation", **rr})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------------- erosion

def erosion() -> dict:
    from validation import ml_edge_loss_benchmark as E
    d = E.load_panel()
    models = list(E.MODELS)
    lb, per, iv, P, _ = E.run_edge_loss(d, models, 4)
    frozen = pd.read_csv(ROOT / "results/ml_benchmarks/edge_loss_leaderboard.csv").set_index("model")
    recon = P.groupby("model").apply(lambda s: float(np.mean(np.abs(s.pred - s.rate))), include_groups=False)
    check = {m: {"frozen_mae": float(frozen.loc[m, "mae_pooled_3basin"]), "reconstructed_mae": float(recon[m]),
                 "match_1e-6": bool(abs(frozen.loc[m, "mae_pooled_3basin"] - recon[m]) < 1e-6)} for m in models}
    P = P.copy()
    P["lo"], P["hi"] = P.cross_lo, P.cross_hi
    P["heavy_class"] = np.where(P.heavy, "heavy", "not_heavy")
    lab = {"units": "m/yr", "transform": "none", "target": "marsh-edge retreat rate 2010-2015 (positive = retreat)"}
    met = _metric_rows(P, models, obs="rate", group="block", extra_groups=("basin", "heavy_class"),
                       baseline_model="OLS_M1", label_cols=lab)
    # paired R^2 difference vs the deployed reference, block-cluster bootstrap
    ref = P[P.model == "OLS_M1"].set_index("row")
    diffs = []
    for m in models:
        if m == "OLS_M1":
            continue
        s = P[P.model == m].set_index("row")
        j = pd.DataFrame({"y": ref.rate, "a": s.pred, "b": ref.pred, "block": ref.block})
        lo, hi, pt = M.paired_diff_ci(j, "y", "a", "b", "r2", "block", n_boot=N_BOOT, seed=SEED)
        diffs.append({"model": m, "r2_minus_OLS_M1": pt, "lo90": lo, "hi90": hi})
    d2 = d.reset_index(drop=True)
    pf = M.make_prediction_frame(
        observation_id=d2.cell.to_numpy()[P.row.to_numpy()], model_id=P.model.to_numpy(), model_version="ml_benchmarks@frozen",
        pillar="physical", target="edge_retreat_rate", units="m/yr", transform="none", observed=P.rate.to_numpy(),
        predicted=P.pred.to_numpy(), lower=P.cross_lo.to_numpy(), upper=P.cross_hi.to_numpy(),
        interval_method="cross-conformal 90% (basin)", fold=P.fold.to_numpy(), protocol="leave_one_basin_out",
        group_type="basin", group_id=P.basin.to_numpy(), basin=P.basin.to_numpy(),
        oiling_severity=P.max_oiling.to_numpy(), provenance="validation/ml_edge_loss_benchmark.py re-run in-process")
    out = OUT / "erosion"
    out.mkdir(parents=True, exist_ok=True)
    M.write_predictions(pf, out / "edge_loss_heldout_predictions",
                        config={"protocol": "ML-T1 leave-one-basin-out", "n_cells": int(len(d)), "models": models,
                                "source": "validation/ml_edge_loss_benchmark.py", "bootstrap": "block (cell_2km)"})
    met.to_csv(out / "edge_loss_metrics.csv", index=False, lineterminator="\n", float_format="%.6g")
    pd.DataFrame(diffs).to_csv(out / "edge_loss_r2_diff_vs_OLS_M1.csv", index=False, lineterminator="\n",
                               float_format="%.6g")
    (out / "reconstruction_check.json").write_text(json.dumps(check, indent=2) + "\n", encoding="utf-8")
    pooled = met[(met.scope == "pooled") & (met.weighting == "unweighted") & (met.target == lab["target"])].set_index("model")
    return {"check_all_match": all(v["match_1e-6"] for v in check.values()),
            "r2": pooled.r2.round(4).to_dict(), "rmse": pooled.rmse.round(4).to_dict()}


# ------------------------------------------------------------------------------------------------- vegetation

def vegetation() -> dict:
    import veg_recovery_curve as V
    import v6_4_veg_curves as V6
    fitters = dict(V6.FITTERS)
    fitters["M3"] = V.fit_m3
    out = OUT / "vegetation"
    out.mkdir(parents=True, exist_ok=True)
    frozen6 = json.loads((ROOT / "results/v6_4_veg/summary.json").read_text())
    frozen5 = pd.read_csv(ROOT / "results/veg_recovery/summary.csv").set_index(["subset", "row"]).estimate
    res, allpred, checks = {}, [], {}
    for subset in ("all", "heavy"):
        u = pd.read_csv(ROOT / "results/veg_recovery/units.csv")
        u = u[u.subset == subset].reset_index(drop=True)
        u["row"] = np.arange(len(u))
        pred = V.loso(u, fitters)
        tab = V.per_study_table(pred, list(fitters))
        avg = V.study_average(tab, list(fitters))
        for m, v in avg.items():
            ref = frozen6[subset]["study_avg_mae"].get(m)
            if ref is None and (subset, f"study_averaged_MAE_{m}") in frozen5.index:
                ref = float(frozen5[(subset, f"study_averaged_MAE_{m}")])
            checks[f"{subset}:{m}"] = {"frozen": ref, "reconstructed": v,
                                       "match_1e-6": None if ref is None else bool(abs(ref - v) < 1e-6)}
        long = []
        info = u.set_index("row").loc[pred.unit.to_numpy()]
        for m in fitters:
            long.append(pd.DataFrame({"row": pred.unit.to_numpy(), "model": m, "pred": pred[m].to_numpy(),
                                      "lnRR": pred.obs.to_numpy(), "study": pred.study.to_numpy(),
                                      "t": info.t.to_numpy()}))
        L = pd.concat(long, ignore_index=True)
        L["t_bin"] = np.where(L.t <= 1.5, "0-1.5 y", np.where(L.t <= 3.5, "1.5-3.5 y", ">3.5 y"))
        lab = {"units": "ln(oiled/reference cover)", "transform": "log response ratio", "target": "vegetation lnRR"}
        met = _metric_rows(L, list(fitters), obs="lnRR", group="study", extra_groups=("study", "t_bin"),
                           baseline_model="M0", label_cols=lab)
        # relative cover recovery: oiled/reference cover ratio on the original scale (exp of lnRR, no smearing:
        # the back-transform of a log-scale prediction is a conditional median, stated explicitly)
        rel = []
        for m in fitters:
            s = L[L.model == m]
            r = M.regression_metrics(np.exp(s.lnRR.to_numpy()), M.back_transform_log(s.pred.to_numpy()),
                                     units="ratio", transform="exp(lnRR), median back-transform",
                                     target="relative cover (oiled/reference)")
            gw = M.group_weighted(s.assign(y=np.exp(s.lnRR), p=np.exp(s.pred)), "y", "p", "study", units="ratio",
                                  transform="exp(lnRR), median back-transform")
            rel.append({"model": m, "scope": "pooled", "weighting": "observation", **r})
            rel.append({"model": m, "scope": "pooled", **gw, "target": "relative cover (oiled/reference)"})
        met = pd.concat([met, pd.DataFrame(rel)], ignore_index=True)
        met.insert(0, "subset", subset)
        met.to_csv(out / f"veg_metrics_{subset}.csv", index=False, lineterminator="\n", float_format="%.6g")
        diffs = []
        base = L[L.model == "M0"].reset_index(drop=True)
        for m in fitters:
            if m == "M0":
                continue
            s = L[L.model == m].reset_index(drop=True)
            j = pd.DataFrame({"y": base.lnRR, "a": s.pred, "b": base.pred, "study": base.study})
            for metric in ("rmse", "r2"):
                lo, hi, pt = M.paired_diff_ci(j, "y", "a", "b", metric, "study", n_boot=N_BOOT, seed=SEED)
                diffs.append({"subset": subset, "model": m, "metric": metric, "diff_vs_M0": pt, "lo90": lo,
                              "hi90": hi})
        pd.DataFrame(diffs).to_csv(out / f"veg_diff_vs_M0_{subset}.csv", index=False, lineterminator="\n",
                                   float_format="%.6g")
        L["subset"] = subset
        allpred.append(L)
        pooled = met[(met.scope == "pooled") & (met.target == "vegetation lnRR")]
        res[subset] = {
            "obs_weighted": pooled[pooled.weighting == "unweighted"].set_index("model")[["r2", "rmse"]].round(4)
            .to_dict(),
            "study_weighted": pooled[pooled.weighting.str.startswith("equal_per_group")].set_index("model")[
                ["r2", "rmse"]].round(4).to_dict()}
    A = pd.concat(allpred, ignore_index=True)
    pf = M.make_prediction_frame(
        observation_id=(A.subset + ":" + A.row.astype(str)).to_numpy(), model_id=A.model.to_numpy(),
        model_version="veg_recovery_curve/v6_4_veg_curves@frozen", pillar="biological", target="vegetation_lnRR",
        units="ln ratio", transform="log response ratio", observed=A.lnRR.to_numpy(), predicted=A.pred.to_numpy(),
        fold=A.study.to_numpy(), protocol=("leave_one_study_out:" + A.subset).to_numpy(), group_type="study",
        group_id=A.study.to_numpy(), study=A.study.to_numpy(), time=A.t.to_numpy(),
        oiling_severity=np.where(A.subset == "heavy", "heavy", "all").astype(object),
        provenance="validation/veg_recovery_curve.py + v6_4_veg_curves.py re-run in-process")
    M.write_predictions(pf, out / "veg_heldout_predictions",
                        config={"protocol": "LOSO", "units": "37 (all) / 22 (heavy)", "models": list(fitters)})
    (out / "reconstruction_check.json").write_text(json.dumps(checks, indent=2) + "\n", encoding="utf-8")
    return {"checks": checks, "metrics": res}


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    summary = {}
    if what in ("vegetation", "all"):
        summary["vegetation"] = vegetation()
    if what in ("erosion", "all"):
        summary["erosion"] = erosion()
    print(json.dumps(summary, indent=1, default=str))
