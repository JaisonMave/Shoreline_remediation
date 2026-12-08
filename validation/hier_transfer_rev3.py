"""HT-1.0 revision-3 candidate: evaluate the pre-registered covariates (protocol section 10) on Tiers 0 and 1 only.

Adoption (pre-registered): candidate C3 (wind-weighted fetch replacing mean fetch, plus within-site relative elevation)
replaces revision 2 if its block cross-fitted, calibrated leave-one-basin-out MAE is lower than revision 2's on the same
Louisiana cells in at least 2 of 3 basins. Tier 1 (Texas 2012-2018, opened) is reported and decides only the readiness
gate. C1 and C2 are sensitivities. No Texas imagery after 2018 and no test-period outcome is read.

Usage: python validation/hier_transfer_rev3.py [--out results/hier_transfer_v1] [--n-boot 2000]
Writes rev3_tier0.csv, rev3_tier1.csv, rev3_summary.json, rev3_summary.txt.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.shoreline_remediation import hier_transfer as H  # noqa: E402
from src.shoreline_remediation.integrity import PORTABLE_TEXT_V1, file_sha256  # noqa: E402

MODELS = {"revision 2 (same cells)": H.SLOPES, **{f"{k}": v for k, v in H.REV3_SLOPES.items()}}
CANDIDATE = "C3"


def tier0(L: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for basin in sorted(L.site.unique()):
        train, test = L[L.site != basin].reset_index(drop=True), L[L.site == basin].reset_index(drop=True)
        obs = test.rate.to_numpy()
        for name, slopes in MODELS.items():
            s = H.fit_structure(train, slopes=slopes)
            cf = H.cross_fit(s, test)
            rows.append({"held_out_basin": basin, "model": name, **H.metrics(obs, cf.pred.to_numpy()),
                         "gamma_folds": " ".join(f"{g:.2f}" for g in cf.groupby("fold").gamma.first()),
                         **{f"slope_{k}": v for k, v in s.slopes.items()}})
        rows.append({"held_out_basin": basin, "model": "edge_loss_v1 (P2 held-out)", **H.metrics(obs, test.edge_loss_v1_lobo.to_numpy())})
        rows.append({"held_out_basin": basin, "model": "no change", **H.metrics(obs, np.zeros(len(test)))})
    return pd.DataFrame(rows)


def tier1(L: pd.DataFrame, T: pd.DataFrame, n_boot: int) -> pd.DataFrame:
    obs, blocks = T.rate.to_numpy(), T.block.to_numpy()
    comps = {"no change": np.zeros(len(T)), "local trend continued": T.trend.to_numpy(), "edge_loss_v1": T.edge_loss_v1.to_numpy()}
    rows = []
    for name, slopes in MODELS.items():
        s = H.fit_structure(L, slopes=slopes)
        cf = H.cross_fit(s, T)
        pred = cf.pred.to_numpy()
        row = {"model": name, **H.metrics(obs, pred), "coverage90": float(np.mean((obs >= cf.lo90) & (obs <= cf.hi90))),
               "gamma_folds": " ".join(f"{g:.2f}" for g in cf.groupby("fold").gamma.first()),
               **{f"slope_{k}": v for k, v in s.slopes.items()}}
        for cname, cpred in comps.items():
            sk = H.block_bootstrap_skill(obs, pred, cpred, blocks, n_boot=n_boot)
            key = cname.replace(" ", "_")
            row.update({f"skill_vs_{key}": sk["skill"], f"skill_vs_{key}_lo90": sk["lo90"], f"skill_vs_{key}_hi90": sk["hi90"]})
        rows.append(row)
    for cname, cpred in comps.items():
        rows.append({"model": cname, **H.metrics(obs, cpred)})
    return pd.DataFrame(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(H.RESULTS_DIR))
    ap.add_argument("--n-boot", type=int, default=2000)
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    L_all, T_all = H.louisiana_frame(), H.texas_calibration_frame()
    L, T = H.with_rev3_covariates(L_all), H.with_rev3_covariates(T_all)
    t0, t1 = tier0(L), tier1(L, T, a.n_boot)
    t0.to_csv(out / "rev3_tier0.csv", index=False, float_format="%.6f", lineterminator="\n")
    t1.to_csv(out / "rev3_tier1.csv", index=False, float_format="%.6f", lineterminator="\n")

    m = t0.pivot(index="held_out_basin", columns="model", values="mae")
    wins = int((m[CANDIDATE] < m["revision 2 (same cells)"]).sum())
    adopted = wins >= 2
    c = t1.set_index("model").loc[CANDIDATE]
    readiness = H.freeze_readiness(c.skill_vs_no_change, c.skill_vs_local_trend_continued)
    summary = {
        "candidate": CANDIDATE, "slopes": list(H.REV3_SLOPES[CANDIDATE]),
        "adoption_rule": "C3 calibrated LOBO MAE below revision 2 on the same cells in at least 2 of 3 Louisiana basins",
        "tier0_basin_wins": wins, "adopted": adopted,
        "tier0_cells": {b: int((L.site == b).sum()) for b in sorted(L.site.unique())},
        "tier0_cells_without_covariates": {b: int((L_all.site == b).sum() - (L.site == b).sum()) for b in sorted(L_all.site.unique())},
        "tier1_cells": int(len(T)), "tier1_cells_without_covariates": int(len(T_all) - len(T)),
        "readiness_if_adopted": readiness if adopted else None,
        "inputs_sha256_portable_text_v1": {str(p.relative_to(ROOT)).replace("\\", "/"): file_sha256(p, PORTABLE_TEXT_V1)
                                           for p in (H.REV3_PATH, H.SITES_PATH, H.TXY_CELLS_PATH)},
        "code_sha256_portable_text_v1": {str(p.relative_to(ROOT)).replace("\\", "/"): file_sha256(p, PORTABLE_TEXT_V1)
                                         for p in (ROOT / "src/shoreline_remediation/hier_transfer.py", Path(__file__).resolve(),
                                                   ROOT / "scripts/ht_rev3_covariates.py")},
    }
    (out / "rev3_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    g = t1.set_index("model")
    lines = ["HT-1.0 revision-3 candidate (pre-registered, protocol section 10): DEVELOPMENT, Tiers 0 and 1 only", "",
             "Tier 0, Louisiana leave-one-basin-out, calibrated (block cross-fitted) cell MAE on cells with both new inputs:"]
    for b in m.index:
        lines.append(f"  {b} (n = {summary['tier0_cells'][b]}): " + ", ".join(f"{k} {m.loc[b, k]:.3f}" for k in m.columns))
    lines += [f"  adoption rule: C3 better than revision 2 in {wins} of 3 basins -> {'ADOPTED' if adopted else 'NOT ADOPTED'}", "",
              f"Tier 1, Texas 2012-2018 (opened; diagnostic), n = {len(T)} cells with both new inputs:"]
    for k in MODELS:
        r = g.loc[k]
        lines.append(f"  {k}: MAE {r.mae:.3f}, median bias {r.median_bias:+.3f}, skill vs no change {r.skill_vs_no_change:+.3f} "
                     f"({r.skill_vs_no_change_lo90:+.3f} to {r.skill_vs_no_change_hi90:+.3f}), vs trend {r.skill_vs_local_trend_continued:+.3f}, "
                     f"gamma by fold {r.gamma_folds}")
    lines.append("  comparators MAE: " + ", ".join(f"{k} {g.loc[k, 'mae']:.3f}" for k in ("no change", "local trend continued", "edge_loss_v1")))
    if adopted:
        lines.append("Readiness gate for C3: " + ("READY" if readiness["ready"] else "NOT READY - " + "; ".join(readiness["reasons"])))
    (out / "rev3_summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
