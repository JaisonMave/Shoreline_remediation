"""HT-1.0 development run: fit the shared-physics model, run the development diagnostics, write results/hier_transfer_v1/.

DEVELOPMENT ONLY (docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md, section 6, Tiers 0 and 1). Nothing here is a test of transfer:
- Tier 0 (development): shared structure fitted on Louisiana in-scope cells; leave-one-basin-out diagnostic.
- Tier 1 (calibration): Texas site term and structure weight calibrated on the TXY-3.0 2012-2018 rates, which were opened
  before this model existed; the block cross-fitted numbers are calibration diagnostics, not evidence of skill. They also
  decide the freeze readiness gate (protocol section 6, rule 6).
- Tier 2 (blind test, 2018 to 2020/2022) is not run here and cannot be: no test-period file is read.

Usage: python validation/hier_transfer_dev.py [--out results/hier_transfer_v1] [--n-boot 2000]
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

STATE = "development: not scored on any test period, not registered, not used by run_decision() or the dashboard"
DWH_MEAN = 0.5712866414618777        # TXY-3.0 comparator M0 (fixed DWH training mean)
PRIMARY = "HT primary (revision 2: local structure weight, L1, shrunk site term)"
REV1 = "HT revision 1 (structure weight fixed at 1)"


def _rel(p: Path) -> str:
    return str(p.relative_to(ROOT)).replace("\\", "/")


def _skills(row: dict, obs, pred, comps: dict, blocks, n_boot: int) -> None:
    for cname, cpred in comps.items():
        sk = H.block_bootstrap_skill(obs, pred, cpred, blocks, n_boot=n_boot)
        key = cname.split(" (")[0].replace(" ", "_")
        row.update({f"skill_vs_{key}": sk["skill"], f"skill_vs_{key}_lo90": sk["lo90"], f"skill_vs_{key}_hi90": sk["hi90"]})


def _interval(row: dict, obs, cf: pd.DataFrame) -> None:
    row["coverage90"] = float(np.mean((obs >= cf.lo90) & (obs <= cf.hi90)))
    row["width90"] = float(np.mean(cf.hi90 - cf.lo90))
    row["gamma_folds"] = " ".join(f"{g:.2f}" for g in cf.groupby("fold").gamma.first())


def lobo(L: pd.DataFrame, n_boot: int) -> pd.DataFrame:
    rows = []
    for basin in sorted(L.site.unique()):
        train, test = L[L.site != basin].reset_index(drop=True), L[L.site == basin].reset_index(drop=True)
        s = H.fit_structure(train)
        obs, blocks = test.rate.to_numpy(), test.block.to_numpy()
        comps = {"edge_loss_v1 (P2 held-out)": test.edge_loss_v1_lobo.to_numpy(), "no change": np.zeros(len(test)),
                 "training mean": np.full(len(test), train.rate.mean()), "local trend continued": test.trend.to_numpy()}
        cfs = {"HT calibrated, revision 2 (block cross-fitted)": H.cross_fit(s, test),
               "HT calibrated, revision 1 (block cross-fitted)": H.cross_fit(s, test, local_weight=False)}
        models = {"HT uncalibrated (prior mean site term)": H.predict(s, s.mu_a, test),
                  **{k: v.pred.to_numpy() for k, v in cfs.items()}, **comps}
        for name, pred in models.items():
            row = {"held_out_basin": basin, "model": name, **H.metrics(obs, pred)}
            if name.startswith("HT"):
                _skills(row, obs, pred, comps, blocks, n_boot)
            if name in cfs:
                _interval(row, obs, cfs[name])
            rows.append(row)
    return pd.DataFrame(rows)


def texas(S: H.Structure, S2: H.Structure, T: pd.DataFrame, n_boot: int) -> pd.DataFrame:
    obs, blocks = T.rate.to_numpy(), T.block.to_numpy()
    site_median = np.empty(len(T))
    for tr, te in H.grouped_folds(blocks, H.K_FOLDS):
        site_median[te] = np.median(obs[tr])
    variants = {PRIMARY: H.cross_fit(S, T),
                REV1: H.cross_fit(S, T, local_weight=False),
                "HT sensitivity: revision 2, unshrunk site term": H.cross_fit(S, T, shrink=False),
                "HT sensitivity: revision 2, L2 structure and mean site term": H.cross_fit(S2, T, loss="l2")}
    comps = {"no change": np.zeros(len(T)), "edge_loss_v1": T.edge_loss_v1.to_numpy(), "local trend continued": T.trend.to_numpy(),
             "DWH mean": np.full(len(T), DWH_MEAN), "site median (block cross-fitted)": site_median}
    rows = []
    for name, cf in variants.items():
        pred = cf.pred.to_numpy()
        row = {"model": name, **H.metrics(obs, pred)}
        _interval(row, obs, cf)
        _skills(row, obs, pred, comps, blocks, n_boot)
        rows.append(row)
    for cname, cpred in comps.items():
        rows.append({"model": cname, **H.metrics(obs, cpred)})
    return pd.DataFrame(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(H.RESULTS_DIR))
    ap.add_argument("--n-boot", type=int, default=2000)
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    L = H.louisiana_frame()
    T = H.texas_calibration_frame()
    S = H.fit_structure(L)
    S2 = H.fit_structure(L, loss="l2")
    lobo_df = lobo(L, args.n_boot)
    tx_df = texas(S, S2, T, args.n_boot)
    term = H.calibrate_site(S, T)
    term1 = H.calibrate_site(S, T, local_weight=False)
    primary = H.cross_fit(S, T)
    lo_off, hi_off = H.conformal_offsets(T.rate.to_numpy() - primary.pred.to_numpy())
    p = tx_df.set_index("model").loc[PRIMARY]
    readiness = H.freeze_readiness(p.skill_vs_no_change, p.skill_vs_local_trend_continued)

    code = [ROOT / r for r in H.FROZEN_CODE]
    data = [ROOT / r for r in H.FROZEN_INPUTS]
    model = {
        "model_id": H.MODEL_ID, "spec_revision": H.SPEC_REVISION, "state": STATE,
        "protocol": "docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md (HT-1.0, draft, not frozen)",
        "equation": "rate = a_site + gamma_site * [b1*log(fetch_m + c) + b2*water_1km + b3*water_250m + lambda*trend] "
                    "(m/yr, positive = land lost)",
        "fetch_offset_c_m": H.fetch_offset(),
        "trend_definition": "Landsat pre-period rate (pre_rate) in every tier",
        "shared_structure": S.to_dict(),
        "sensitivity_structure_l2": S2.to_dict(),
        "sites": {"texas_upper_coast": {
            "structure_weight_gamma": term.gamma, "site_term": term.a, "site_term_unshrunk": term.a_raw,
            "shrinkage_target": term.prior_centre, "shrinkage_weight": term.weight, "robust_residual_scale": term.scale,
            "n_calibration_cells": term.n,
            "revision_1_site_term": term1.a,
            "calibration_period": "2012-2018 (TXY-3.0 primary rate; opened before this model existed)",
            "inputs_for_test": "water_1km, water_250m and fetch recomputed at 2018 with the TXY-3.0 operations; trend unchanged",
            "interval": {"method": "split-conformal, block cross-fitted calibration residuals", "level": H.LEVEL,
                         "offset_lo": lo_off, "offset_hi": hi_off,
                         "status": "calibration-period coverage only; validity for the test period is hypothesis H3"}}},
        "freeze_readiness": readiness,
        "code_sha256_portable_text_v1": {_rel(q): file_sha256(q, PORTABLE_TEXT_V1) for q in code},
        "input_sha256_portable_text_v1": {_rel(q): file_sha256(q, PORTABLE_TEXT_V1) for q in data},
        "n_boot": args.n_boot, "folds": H.K_FOLDS,
        "not_read": "no NAIP 2019-or-later file, outcome or metadata",
    }
    (out / "model_development.json").write_text(json.dumps(model, indent=2) + "\n", encoding="utf-8")
    lobo_df.to_csv(out / "lobo_diagnostic.csv", index=False, float_format="%.6f", lineterminator="\n")
    tx_df.to_csv(out / "texas_calibration_diagnostic.csv", index=False, float_format="%.6f", lineterminator="\n")

    g = tx_df.set_index("model")
    r1 = g.loc[REV1]
    lines = ["HT-1.0 shared-physics model: DEVELOPMENT RUN (not a test; nothing scored on a test period)",
             f"Specification revision {H.SPEC_REVISION} (local structure weight gamma); revision 1 is reported as a sensitivity.", "",
             f"Shared structure (Louisiana in-scope cells, n = {len(L)}, L1): "
             + ", ".join(f"{k} {v:+.4f}" for k, v in S.slopes.items())
             + "; basin intercepts " + ", ".join(f"{k} {v:+.3f}" for k, v in S.site_terms.items())
             + f"; mu_a {S.mu_a:+.3f}, tau_a {S.tau_a:.3f}; lambda clipped: {S.lambda_clipped}", "",
             "Tier 0, development: leave-one-basin-out (cell MAE, m/yr; diagnostic):"]
    for b in sorted(lobo_df.held_out_basin.unique()):
        d = lobo_df[lobo_df.held_out_basin == b].set_index("model")
        r2 = d.loc["HT calibrated, revision 2 (block cross-fitted)"]
        lines.append(f"  {b}: HT revision 2 {r2.mae:.3f} (gamma by fold {r2.gamma_folds}), "
                     f"revision 1 {d.loc['HT calibrated, revision 1 (block cross-fitted)', 'mae']:.3f}, "
                     f"uncalibrated {d.loc['HT uncalibrated (prior mean site term)', 'mae']:.3f}, "
                     f"edge_loss_v1 held-out {d.loc['edge_loss_v1 (P2 held-out)', 'mae']:.3f}, "
                     f"no change {d.loc['no change', 'mae']:.3f}")
    lines += ["", f"Tier 1, calibration: Texas period 2012-2018 (n = {len(T)} cells, {T.block.nunique()} blocks; block cross-fitted; "
                  "these outcomes were opened before the model existed, so this is a calibration diagnostic, not a test):",
              f"  HT revision 2 MAE {p.mae:.3f}, median bias {p.median_bias:+.3f} (mean {p.bias:+.3f}), 90% coverage {p.coverage90:.3f} (width {p.width90:.2f}); "
              f"gamma by fold {p.gamma_folds}",
              f"  skill vs no change {p.skill_vs_no_change:+.3f} ({p.skill_vs_no_change_lo90:+.3f} to {p.skill_vs_no_change_hi90:+.3f}); "
              f"vs local trend {p.skill_vs_local_trend_continued:+.3f}; vs edge_loss_v1 {p.skill_vs_edge_loss_v1:+.3f}; "
              f"vs site median {p.skill_vs_site_median:+.3f}",
              f"  HT revision 1 (sensitivity) MAE {r1.mae:.3f}, median bias {r1.median_bias:+.3f} (mean {r1.bias:+.3f}), skill vs no change {r1.skill_vs_no_change:+.3f}",
              f"  no change: median bias {g.loc['no change', 'median_bias']:+.3f} (mean {g.loc['no change', 'bias']:+.3f}); "
              "the pass rule uses the median signed error (protocol section 5, owner decision 8 Dec 2026)",
              "  comparators MAE: " + ", ".join(f"{m} {g.loc[m, 'mae']:.3f}" for m in
                                                 ("no change", "edge_loss_v1", "local trend continued", "DWH mean",
                                                  "site median (block cross-fitted)")),
              f"  Texas calibration on all 278 cells: gamma {term.gamma:.2f}, site term {term.a:+.3f} "
              f"(unshrunk {term.a_raw:+.3f}, weight {term.weight:.2f}); interval offsets {lo_off:+.2f} / {hi_off:+.2f} m/yr",
              "", "Freeze readiness (protocol section 6, rule 6): " + ("READY" if readiness["ready"] else "NOT READY")
              + ("" if readiness["ready"] else " - " + "; ".join(readiness["reasons"])
                 + ". Owner decision (8 Dec 2026): keep the Tier 2 data unspent; no override."),
              "", "Tier 2 (blind test on 2018-2020/2022 imagery) has not been run and is not authorised. State: " + STATE + "."]
    (out / "summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
