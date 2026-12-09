"""E-V64-5a (preregistered, docs/autonomous/EXPERIMENT_REGISTER.csv, commit 38225ef): vegetation curve families.

Reuses the V5 leave-one-study-out machinery of validation/veg_recovery_curve.py (frozen V5 outputs are not rewritten).
Writes results/v6_4_veg/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "validation"))
import veg_recovery_curve as V  # noqa: E402

OUT = ROOT / "results/v6_4_veg"


def fit_m4(train):
    x = np.log(train.t.to_numpy())
    c = np.polyfit(x, train.lnRR.to_numpy(), 2) if len(np.unique(x)) >= 3 else np.array([0.0, 0.0, train.lnRR.mean()])
    return lambda d: np.polyval(c, np.log(d.t.to_numpy()))


T50 = np.linspace(0.0, 10.0, 41)
S = np.geomspace(0.1, 10.0, 31)


def fit_m5(train):
    t, y = train.t.to_numpy(float), train.lnRR.to_numpy(float)
    best = (np.inf, 0.0, 1.0, 0.0)
    for t50 in T50:
        for s in S:
            g = 1.0 / (1.0 + np.exp((t - t50) / s))          # y = -A g
            A = max(0.0, -(g @ y) / max(g @ g, 1e-300))
            sse = float(((y + A * g) ** 2).sum())
            if sse < best[0]:
                best = (sse, t50, s, A)
    _, t50, s, A = best
    return lambda d: -A / (1.0 + np.exp((d.t.to_numpy() - t50) / s))


def fit_m6(train):
    """M2 with each study weighted 1 (units weighted 1 / n_units of their study)."""
    t, y = train.t.to_numpy(float), train.lnRR.to_numpy(float)
    w = 1.0 / train.groupby("study").study.transform("size").to_numpy(float)
    e = np.exp(-t[None, :] / V.TAU_GRID[:, None])
    a = np.clip(-((e * w) @ y) / np.maximum(((e ** 2) * w).sum(1), 1e-300), 0.0, None)
    sse = (w[None, :] * (y[None, :] + a[:, None] * e) ** 2).sum(1)
    k = int(np.argmin(sse))
    A, tau = float(a[k]), float(V.TAU_GRID[k])
    return lambda d: -A * np.exp(-d.t.to_numpy() / tau)


FITTERS = {"M0": V.fit_m0, "M1": V.fit_m1, "M2": V.fit_m2, "M4": fit_m4, "M5": fit_m5, "M6": fit_m6}


def run(subset: str) -> dict:
    u = pd.read_csv(ROOT / "results/veg_recovery/units.csv")
    u = u[u.subset == subset].reset_index(drop=True)
    pred = V.loso(u, FITTERS)
    models = list(FITTERS)
    tab = V.per_study_table(pred, models)
    avg = V.study_average(tab, models)
    diffs = V.bootstrap_differences(tab, models)
    worse = {m: int((tab[f"MAE_{m}"] > tab["MAE_M0"]).sum()) for m in models if m != "M0"}
    gate = {m: bool(diffs[m]["diff"] < 0 and diffs[m]["hi"] < 0 and avg[m] <= avg["M2"]) for m in ("M4", "M5", "M6")}
    OUT.mkdir(parents=True, exist_ok=True)
    tab.to_csv(OUT / f"loso_by_study_{subset}.csv", index=False, lineterminator="\n", float_format="%.6f")
    return {"subset": subset, "n_units": int(len(u)), "n_studies": int(u.study.nunique()), "study_avg_mae": avg,
            "diff_vs_M0_90": diffs, "studies_worse_than_M0": worse, "gate_pass": gate}


if __name__ == "__main__":
    res = {s: run(s) for s in ("all", "heavy")}
    (OUT / "summary.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    for s, r in res.items():
        print(s, r["n_units"], {k: round(v, 3) for k, v in r["study_avg_mae"].items()})
        print("  diff", {k: (round(v["diff"], 3), round(v["lo"], 3), round(v["hi"], 3)) for k, v in r["diff_vs_M0_90"].items()})
        print("  worse", r["studies_worse_than_M0"], "gate", r["gate_pass"])
