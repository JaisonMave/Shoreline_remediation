"""X-T1 (V8.3, pre-registered; docs/autonomous_v8_3/EXPERIMENT_REGISTER.csv): temporal repeatability and transfer.

Data: existing Barataria NAIP cell land fractions 2010/2015/2017 (data/external/naip_edge; no download), panel built by
`validation.period_split_check.build_panel` (filters F1-F7, about 4,241 cells), joined on the `cell` id to the P-BENCH
12,696-cell panel (`validation.v8_3_physical_experiments.load`) for the E0/E2 predictors.

Cell-id mapping: naip_edge `cell` ("ix_iy", 100 m NAIP grid) is the same id as the P-BENCH / p2 `cell` column; the 2010-2015
rate of naip_edge (`cell_rates(...,2015).rate`) is the P-BENCH `rate` (checked cell by cell and written to id_check.csv).
P-BENCH Barataria additionally requires the Landsat agreement filter (P2 amendment 4), so it is a subset of the panel.

(a) Repeatability: Pearson/Spearman, R2 of rate_1517 on rate_1015 (OLS; in sample and grouped 5-fold by 2 km block),
    at cell and 2 km block-mean scale; reliability and ceiling reading (caveated: intervals differ in length).
(b) Temporal transfer: OLS on E0 and E2 features fitted on ALL P-BENCH 2010-2015 rates (all basins, features pre-2010,
    no 2015-2017 information), predicting Barataria 2015-2017 rates; baselines training mean and persistence.
(c) Different target (2010-2017 rate), same cells, grouped 5-fold by 2 km block within Barataria, OLS E0/E2:
    held-out R2 for target 2010-2017 vs 2010-2015.

Run: python -m validation.v8_3_temporal      Outputs: results/v8_3_experiments/temporal/
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
from shoreline_remediation import ml_benchmark as mb  # noqa: E402
from shoreline_remediation import v8_3_metrics as M  # noqa: E402

OUT = ROOT / "results" / "v8_3_experiments" / "temporal"
NAIP = ROOT / "data" / "external" / "naip_edge"
N_BOOT, SEED = 2000, 0


def rate_m_per_yr(f_start, f_end, days):
    """Same conversion as validation.naip_edge_loss.cell_rates: (land fraction lost) * 100 m / (days / 365.25)."""
    return (np.asarray(f_start, float) - np.asarray(f_end, float)) * 100.0 / (np.asarray(days, float) / 365.25)


def block_folds(blocks, k=5):
    """Grouped k-fold over blocks: list of (train_idx, test_idx); a block is never in both train and test."""
    return mb.grouped_folds(np.asarray(blocks), k)


def oof_ols(X, y, blocks, k=5):
    """Out-of-fold OLS predictions (intercept + X) with grouped folds; scaler-free so nothing leaks."""
    pred = np.full(len(y), np.nan)
    for tr, te in block_folds(blocks, k):
        A = np.column_stack([np.ones(len(tr)), X[tr]])
        beta, *_ = np.linalg.lstsq(A, y[tr], rcond=None)
        pred[te] = np.column_stack([np.ones(len(te)), X[te]]) @ beta
    return pred


def ols_fit_predict(Xtr, ytr, Xte):
    beta, *_ = np.linalg.lstsq(np.column_stack([np.ones(len(Xtr)), Xtr]), ytr, rcond=None)
    return np.column_stack([np.ones(len(Xte)), Xte]) @ beta


def _r2(y, p):
    return M.regression_metrics(y, p)["r2"]


def _ci(df, metric="r2"):
    lo, hi, pt = M.bootstrap_ci(df, "y", "p", metric, group="block", n_boot=N_BOOT, seed=SEED)
    return lo, hi


def build():
    from validation import period_split_check as P
    from validation import v8_3_physical_experiments as X
    from validation.naip_edge_loss import cell_rates
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pb = X.load()
    pan, flog = P.build_panel()
    r17 = cell_rates(NAIP, 2017).set_index("cell")
    r15 = cell_rates(NAIP, 2015).set_index("cell")
    pan = pan.set_index("cell")
    pan["rate_1017"] = r17.rate.reindex(pan.index)
    pan["years_1017"] = r17.years.reindex(pan.index)
    pan["rate_1015_check"] = r15.rate.reindex(pan.index)
    pan = pan.reset_index()
    return pb, pan, flog, X


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pb, pan, flog, X = build()
    E0, E2 = X.FAMILIES["E0"], X.FAMILIES["E2"]
    bar = pb[pb.basin == "barataria"]
    # ---- id mapping and rate agreement
    shared = pan.merge(bar[["cell", "rate", "cell_2km", "block"]].rename(columns={"cell_2km": "cell_2km_pb"}), on="cell")
    idc = {
        "panel_cells_F1_F7": len(pan), "pbench_cells_all": len(pb), "pbench_barataria": len(bar),
        "naip_edge_cells_10A": int(len(pd.read_csv(NAIP / "cells_10A.csv"))),
        "panel_in_pbench_any_basin": int(pan.cell.isin(pb.cell).sum()),
        "panel_in_pbench_barataria": len(shared),
        "panel_not_in_pbench": int((~pan.cell.isin(pb.cell)).sum()),
        "pbench_barataria_not_in_panel": int((~bar.cell.isin(pan.cell)).sum()),
        "max_abs_rate_diff_1015_vs_pbench": float(np.abs(shared.rate_1015 - shared.rate).max()),
        "pearson_rate_1015_vs_pbench": float(np.corrcoef(shared.rate_1015, shared.rate)[0, 1]),
        "cell_2km_identical_fraction": float((shared.cell_2km.astype(str) == shared.cell_2km_pb.astype(str)).mean()),
        "naip_rate_1015_internal_check_max_abs": float(np.abs(pan.rate_1015 - pan.rate_1015_check).max()),
        "panel_filter_log": {k: int(v) for k, v in flog},
    }
    pd.DataFrame([{"item": k, "value": v} for k, v in idc.items() if not isinstance(v, dict)]).to_csv(
        OUT / "id_check.csv", index=False, lineterminator="\n")
    # ---- (a) repeatability
    from scipy import stats
    rows_a = []

    def rep(df, scale, label):
        x, y = df.rate_1015.to_numpy(float), df.rate_1517.to_numpy(float)
        blk = df.cell_2km.astype(str).to_numpy() if scale == "cell" else np.arange(len(df)).astype(str)
        pr, sp = stats.pearsonr(x, y)[0], stats.spearmanr(x, y)[0]
        ins = _r2(y, ols_fit_predict(x[:, None], y, x[:, None]))
        oof = _r2(y, oof_ols(x[:, None], y, blk))
        slope = np.polyfit(x, y, 1)[0]
        d = pd.DataFrame({"y": y, "p": oof, "block": blk})
        lo, hi = _ci(d) if scale == "cell" else (np.nan, np.nan)
        # naive identity persistence (predict 2015-2017 = 2010-2015)
        pers = _r2(y, x)
        rows_a.append({"sample": label, "scale": scale, "n": len(df), "pearson": pr, "spearman": sp,
                       "r2_insample_ols": ins, "r2_oof_ols_grouped5": oof, "r2_oof_lo90": lo, "r2_oof_hi90": hi,
                       "ols_slope": slope, "r2_identity_persistence": pers,
                       "reliability_single_estimate_r": pr, "spearman_brown_two_period_composite": 2 * pr / (1 + pr),
                       "mean_rate_1015": x.mean(), "mean_rate_1517": y.mean(), "sd_1015": x.std(ddof=1),
                       "sd_1517": y.std(ddof=1)})

    pan["cell_2km"] = pan.cell_2km.astype(str)
    cohort_ok = pan.cell.isin(bar.cell)
    for label, df in (("panel_F1_F7", pan), ("pbench_cohort", pan[cohort_ok])):
        rep(df, "cell", label)
        g = df.groupby("cell_2km").agg(rate_1015=("rate_1015", "mean"), rate_1517=("rate_1517", "mean"),
                                       n=("cell", "size")).reset_index()
        rep(g, "block_mean_all", label)
        rep(g[g.n >= 5], "block_mean_n>=5", label)
    ta = pd.DataFrame(rows_a)
    ta.to_csv(OUT / "table_a_repeatability.csv", index=False, lineterminator="\n", float_format="%.6g")
    # ---- (b) temporal transfer
    allf = sorted(set(E0 + E2))
    ok = pb[allf + ["rate"]].notna().all(axis=1)
    train_all = pb[ok]
    co = bar.merge(pan[["cell", "rate_1015", "rate_1517", "rate_1017", "years_1517", "years_1015", "years_1017"]].rename(
        columns={"rate_1015": "r1015"}), on="cell")
    co = co[co[allf].notna().all(axis=1)].reset_index(drop=True)
    assert np.allclose(co.r1015, co.rate)
    y = co.rate_1517.to_numpy(float)
    rows_b, predfr = [], {"cell": co.cell.to_numpy(), "block": co.block.to_numpy(), "y_1517": y,
                          "persist_1015": co.rate.to_numpy(float)}
    trmean = float(train_all.rate.mean())
    arms = {"train_mean": np.full(len(co), trmean), "persistence_rate_1015": co.rate.to_numpy(float)}
    for name, feats in (("OLS_E0", E0), ("OLS_E2", E2)):
        arms[name] = ols_fit_predict(train_all[feats].to_numpy(float), train_all.rate.to_numpy(float),
                                     co[feats].to_numpy(float))
        # sensitivity (extra, labelled): exclude Barataria from training (the stricter cross-basin transfer)
        t2 = train_all[train_all.basin != "barataria"]
        arms[name + "_trained_without_barataria"] = ols_fit_predict(t2[feats].to_numpy(float), t2.rate.to_numpy(float),
                                                                    co[feats].to_numpy(float))
    # calibrated persistence (OOF; analogue of part a) as the empirical ceiling comparator
    arms["persistence_calibrated_OLS_oof"] = oof_ols(co[["rate"]].to_numpy(float), y, co.cell_2km.astype(str).to_numpy())
    for a, p in arms.items():
        predfr[a] = p
        met = M.regression_metrics(y, p, baseline=arms["train_mean"])
        d = pd.DataFrame({"y": y, "p": p, "block": co.block.to_numpy()})
        lo, hi = _ci(d)
        rows_b.append({"arm": a, "n": len(y), "r2": met["r2"], "r2_lo90": lo, "r2_hi90": hi, "rmse": met["rmse"],
                       "mae": met["mae"], "bias_pred_minus_obs": float(np.mean(p - y)), "mean_pred": float(p.mean()),
                       "mean_obs_1517": float(y.mean()), "n_train": int(len(train_all)),
                       "label": "extra sensitivity" if "without" in a else
                       ("comparator (OOF, uses 2015-2017 labels of other blocks)" if "calibrated" in a else "")})
    tb = pd.DataFrame(rows_b)
    tb.to_csv(OUT / "table_b_temporal_transfer.csv", index=False, lineterminator="\n", float_format="%.6g")
    pd.DataFrame(predfr).to_csv(OUT / "predictions_b.csv", index=False, lineterminator="\n", float_format="%.6g")
    # ---- (c) longer interval, different target
    rows_c = []
    blocks = co.cell_2km.astype(str).to_numpy()
    for fam, feats in (("E0", E0), ("E2", E2)):
        Xf = co[feats].to_numpy(float)
        for tname, col in (("2010-2015 (rate)", "rate"), ("2010-2017 (different target)", "rate_1017"),
                           ("2015-2017 (different target)", "rate_1517")):
            yy = co[col].to_numpy(float)
            p = oof_ols(Xf, yy, blocks)
            met = M.regression_metrics(yy, p)
            d = pd.DataFrame({"y": yy, "p": p, "block": co.block.to_numpy()})
            lo, hi = _ci(d)
            rows_c.append({"features": fam, "target": tname, "n": len(yy), "r2_oof": met["r2"], "r2_lo90": lo,
                           "r2_hi90": hi, "rmse": met["rmse"], "mae": met["mae"], "sd_target": float(yy.std(ddof=1)),
                           "median_interval_years": float(co[{"rate": "years_1015", "rate_1017": "years_1017",
                                                              "rate_1517": "years_1517"}[col]].median())})
    tc = pd.DataFrame(rows_c)
    tc.to_csv(OUT / "table_c_longer_interval.csv", index=False, lineterminator="\n", float_format="%.6g")
    # ---- independent sklearn recomputation of headline R2 (b: OLS_E0 transfer) and (a: OOF persistence, cell)
    from sklearn.linear_model import LinearRegression
    from sklearn.metrics import r2_score
    from sklearn.model_selection import GroupKFold
    lr = LinearRegression().fit(train_all[E0], train_all.rate)
    sk_b = float(r2_score(y, lr.predict(co[E0])))
    c = pan[cohort_ok]
    xx, yy = c[["rate_1015"]].to_numpy(float), c.rate_1517.to_numpy(float)
    pr = np.empty(len(c))
    for tr, te in GroupKFold(5).split(xx, yy, c.cell_2km):
        pr[te] = LinearRegression().fit(xx[tr], yy[tr]).predict(xx[te])
    sk_a = float(r2_score(yy, pr))
    ours_b = float(tb.set_index("arm").loc["OLS_E0", "r2"])
    ours_a = float(ta[(ta["sample"] == "pbench_cohort") & (ta.scale == "cell")].r2_oof_ols_grouped5.iloc[0])
    rec = {"headline_b_OLS_E0_transfer_r2_pipeline": ours_b, "sklearn_LinearRegression_r2_score": sk_b,
           "headline_a_oof_r2_cell_pbench_cohort_pipeline": ours_a,
           "sklearn_GroupKFold5_r2_a": sk_a,
           "note_a": "GroupKFold tie order may differ from mb.grouped_folds; small differences expected"}
    summary = {"id_check": idc, "n_cohort_b_c": int(len(co)), "n_train_b": int(len(train_all)),
               "train_mean_rate": trmean, "recompute": rec, "seed": SEED, "n_boot": N_BOOT}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n", encoding="utf-8")
    pd.set_option("display.width", 250, "display.max_columns", 40)
    print(json.dumps(idc, indent=1, default=str)); print(ta.round(4).T.to_string()); print(tb.round(4).to_string())
    print(tc.round(4).to_string()); print(json.dumps(rec, indent=1))


if __name__ == "__main__":
    main()
