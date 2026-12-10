"""V8.3 WP13: in-sample (training) R2/RMSE for the consolidated model comparison table. Diagnostic only.

Each model is refitted on all rows of its benchmark cohort with the same specification used in the held-out runs and
scored on those same rows. Training R2 is NOT validation; it is reported beside held-out R2 to show the generalisation
gap. Output: results/v8_3_experiments/training_fit.csv.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src", ROOT / "validation"):
    sys.path.insert(0, str(p))
import ml_pah_hybrid_benchmark as BM  # noqa: E402
import v8_3_biological_experiments as BIO  # noqa: E402
import v8_3_chemical_experiments as CH  # noqa: E402
import v8_3_physical_experiments as PX  # noqa: E402
from shoreline_remediation import v8_3_metrics as M  # noqa: E402


def run():
    rows = []

    def add(pillar, model, cohort, y, yhat):
        r = M.regression_metrics(np.asarray(y, float), np.asarray(yhat, float))
        rows.append({"pillar": pillar, "model": model, "cohort": cohort, "n": len(y), "train_r2": r["r2"],
                     "train_rmse": r["rmse"]})

    d = PX.load()
    for fam, name, coh in (("E0", "OLS_M1 (E0 OLS)", "P-BENCH 12,696"), ("E2", "E2 OLS", "X-P0 cohort")):
        f = PX.FAMILIES[fam]
        dd = d.dropna(subset=f + ["rate"])
        if fam == "E2":
            keep = pd.read_csv(ROOT / "results/v8_3_experiments/physical/heldout_predictions_wide.csv.gz",
                               usecols=["observation_id"]).observation_id
            dd = dd[dd.cell.isin(keep)]
        m = make_pipeline(StandardScaler(), LinearRegression()).fit(dd[f], dd.rate)
        add("physical", name, f"{coh} ({len(dd)})", dd.rate, m.predict(dd[f]))
    df, _ = BM.build_f5_set("core")
    df = df.reset_index(drop=True)
    for m in ("C1r", "C2", "C3", "C5", "C6"):
        g, _ = CH.FITTERS[m](df)
        add("chemical", m, "C-BENCH core 130", df.obs, g(df))
    u = pd.read_csv(ROOT / "results/veg_recovery/units.csv")
    u = u[u.subset == "all"].reset_index(drop=True)
    for m in ("M0", "M1", "M2", "B2", "B3"):
        g = BIO.FITTERS[m](u)
        pred = g(u) if callable(g) else g.predict(u)
        add("biological", m, "B-BENCH 37 units (observation-weighted)", u.lnRR, pred)
    out = pd.DataFrame(rows)
    out.to_csv(ROOT / "results/v8_3_experiments/training_fit.csv", index=False, lineterminator="\n",
               float_format="%.6g")
    return out


if __name__ == "__main__":
    print(run().round(4).to_string(index=False))
