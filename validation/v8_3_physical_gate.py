"""V8.3 WP10 gate evaluation (ACCEPTANCE_GATES.md §1, P-BENCH) for the forecast-time physical arms of X-P0 whose
predictors exist for all 12,696 cells (E1 hydrodynamics, E2 + geomorphology).

Disclosure: these arms were chosen after X-P0 was scored on an 11,048-cell cohort that overlaps P-BENCH (87%), so this
is a post-selection evaluation on the same cells, not an independent confirmation. Any pass makes the arm a candidate
for owner review only; the Texas post-2018 hold-out stays unspent. Outputs: results/v8_3_experiments/physical/gates.csv.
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
from shoreline_remediation import ml_benchmark as mb  # noqa: E402
from shoreline_remediation import v8_3_metrics as M  # noqa: E402
import v8_3_physical_experiments as X  # noqa: E402

OUT = X.OUT


def main():
    d = X.load()
    arms = {"OLS_M1": (X.E0, mb.OLSModel), "E1:OLS": (X.E0 + X.HYDRO, mb.OLSModel),
            "E2:OLS": (X.E0 + X.HYDRO + X.GEOMORPH, mb.OLSModel),
            "E2:HGBR_L1_Mono": (X.E0 + X.HYDRO + X.GEOMORPH, mb.HGBRModel)}
    assert d[sorted(set(X.E0 + X.HYDRO + X.GEOMORPH))].notna().all().all()
    P = {}
    for arm, (feats, fac) in arms.items():
        spec = mb.TaskSpec(features=tuple(feats), target="rate", block_col="block", class_col="max_oiling",
                           monotone={"log_fetch": 1, "pre_rate": 1}, inner_splits=5, seed=X.SEED)
        res = mb.run_outer_cv(d, spec, {arm: fac}, "basin", folds=list(X.BASINS), conformal_schemes=("cross",),
                              calib_col="basin", n_jobs=3)
        P[arm] = mb.collect_predictions(res, d, spec).set_index("row").sort_index()
    ref = P["OLS_M1"]
    y = ref.rate.to_numpy()
    lo_t, hi_t = np.min(y), np.max(y)
    span = hi_t - lo_t
    rows = []
    for arm, p in P.items():
        r = M.regression_metrics(y, p.pred.to_numpy(), lower=p.cross_lo.to_numpy(), upper=p.cross_hi.to_numpy())
        r0 = M.regression_metrics(y, ref.pred.to_numpy())
        j = pd.DataFrame({"y": y, "a": p.pred.to_numpy(), "b": ref.pred.to_numpy(), "block": d.block.to_numpy()})
        dlo, dhi, dpt = M.paired_diff_ci(j, "y", "a", "b", "r2", "block", n_boot=2000, seed=0)
        basin = {}
        for b in X.BASINS:
            m = (d.basin == b).to_numpy()
            basin[b] = (M.regression_metrics(y[m], p.pred.to_numpy()[m])["rmse"],
                        M.regression_metrics(y[m], ref.pred.to_numpy()[m])["rmse"],
                        M.regression_metrics(y[m], p.pred.to_numpy()[m], lower=p.cross_lo.to_numpy()[m],
                                             upper=p.cross_hi.to_numpy()[m])["coverage"])
        hv = d.max_oiling.eq("Heavy").to_numpy()
        mae_h = M.regression_metrics(y[hv], p.pred.to_numpy()[hv])["mae"]
        mae_h0 = M.regression_metrics(y[hv], ref.pred.to_numpy()[hv])["mae"]
        g = {"GP1_r2_ci_above_0": bool(dlo > 0) if arm != "OLS_M1" else None,
             "GP2_basin_rmse_within_2pct": all(v[0] <= 1.02 * v[1] for v in basin.values()),
             "GP3_mae_and_bias": bool(r["mae"] <= r0["mae"] and abs(r["bias"]) <= abs(r0["bias"]) + 0.05),
             "GP4_heavy_mae": bool(mae_h <= mae_h0 + 0.05),
             "GP5_intervals": bool(0.85 <= r["coverage"] <= 0.95 and all(0.80 <= v[2] <= 0.97 for v in basin.values())),
             "GP6_plausible": bool(p.pred.min() >= lo_t - 0.5 * span and p.pred.max() <= hi_t + 0.5 * span)}
        point_gates = [g[k] for k in ("GP1_r2_ci_above_0", "GP2_basin_rmse_within_2pct", "GP3_mae_and_bias",
                                      "GP4_heavy_mae", "GP6_plausible")]
        rows.append({"arm": arm, "n": r["n"], "r2": r["r2"], "rmse": r["rmse"], "mae": r["mae"], "bias": r["bias"],
                     "coverage": r["coverage"], "winkler": r["winkler"], "r2_minus_OLS_M1": dpt, "lo90": dlo,
                     "hi90": dhi, "heavy_mae": mae_h,
                     **{f"rmse_{b}": v[0] for b, v in basin.items()},
                     **{f"coverage_{b}": v[2] for b, v in basin.items()}, **g,
                     "point_gates_pass": None if arm == "OLS_M1" else bool(all(point_gates)),
                     "all_gates_pass": None if arm == "OLS_M1" else bool(all(point_gates) and g["GP5_intervals"])})
    t = pd.DataFrame(rows)
    t.to_csv(OUT / "gates.csv", index=False, lineterminator="\n", float_format="%.6g")
    return t


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    print(main().round(4).T.to_string())
