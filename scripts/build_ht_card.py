"""Write the HT-1.0 revision-2 model card (models/hier_transfer_v1.json) for display on the map and in Scenario Studio.

Owner decision (8 December 2026): show HT-1.0 next to edge_loss_v1 at every map point with inputs, labelled as a
development model that is not ready. The card holds what a forecast needs, fitted exactly as in
validation/hier_transfer_dev.py (revision 2, L1 shared structure on all Louisiana in-scope cells):

- shared slopes, lambda, fetch offset, Louisiana basin site terms, prior centre (mu_a) and spread (tau_a);
- the Texas site term calibrated on TXY-3.0 2012-2018 (Tier 1, already opened; no outcome after 2018 is read);
- 90% split-conformal offsets for three cases: a Louisiana basin (pooled leave-one-basin-out, block cross-fitted
  calibrated residuals), Texas (block cross-fitted calibrated residuals), and an uncalibrated new site (pooled
  leave-one-basin-out residuals of the prior site term mu_a).

The card is registered as card only (no adapter): never used by run_decision(). Usage: python scripts/build_ht_card.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.shoreline_remediation import hier_transfer as H  # noqa: E402
from src.shoreline_remediation.integrity import PORTABLE_TEXT_V1, file_sha256  # noqa: E402

CARD = ROOT / "models" / "hier_transfer_v1.json"
REGISTRY = ROOT / "models" / "registry.json"


def offsets(res: np.ndarray) -> dict:
    lo, hi = H.conformal_offsets(res)
    return {"lower": round(lo, 6), "upper": round(hi, 6), "n_residuals": int(len(res))}


def build() -> dict:
    L = H.louisiana_frame()
    S = H.fit_structure(L)
    cal_res, prior_res, lobo = [], [], {}
    for basin in sorted(L.site.unique()):
        train, test = L[L.site != basin].reset_index(drop=True), L[L.site == basin].reset_index(drop=True)
        s = H.fit_structure(train)
        cf = H.cross_fit(s, test)
        cal_res.append(test.rate.to_numpy() - cf.pred.to_numpy())
        prior = H.predict(s, s.mu_a, test)
        prior_res.append(test.rate.to_numpy() - prior)
        lobo[basin] = {"calibrated_mae": round(H.metrics(test.rate.to_numpy(), cf.pred.to_numpy())["mae"], 4),
                       "uncalibrated_mae": round(H.metrics(test.rate.to_numpy(), prior)["mae"], 4), "n": int(len(test))}
    T = H.texas_calibration_frame()
    tx = H.calibrate_site(S, T)
    tcf = H.cross_fit(S, T)
    tx_res = T.rate.to_numpy() - tcf.pred.to_numpy()
    tx_m = H.metrics(T.rate.to_numpy(), tcf.pred.to_numpy())
    return {
        "name": "hier_transfer_v1 (HT-1.0) revision 2",
        "model_id": H.MODEL_ID,
        "spec_revision": H.SPEC_REVISION,
        "state": "experimental",
        "readiness": "NOT READY: on Texas 2012-2018 (Tier 1) revision 2 does not beat no change (skill -0.007); not frozen; "
                     "Tier 2 test data unspent. Development stopped at revision 2 (owner decision, 8 December 2026).",
        "intended_use": "Display only, next to edge_loss_v1: natural marsh-edge loss rate (m/yr) at a salt-marsh edge "
                        "point from four exposure inputs. Not used by run_decision(); not a treatment or oiling effect.",
        "formula": "rate = a + gamma * (b_log_fetch * log(fetch_mean_m + fetch_offset_m) + b_water_1km * water_1km "
                   "+ b_water_250m * water_250m + lambda * trend)",
        "fetch_offset_m": H.fetch_offset(),
        "slopes": {k: round(float(v), 6) for k, v in S.slopes.items()},
        "lambda_clipped": bool(S.lambda_clipped),
        "mu_a": round(float(S.mu_a), 6),
        "tau_a": round(float(S.tau_a), 6),
        "site_terms": {
            **{f"louisiana:{k}": {"a": round(float(v), 6), "gamma": 1.0, "n": int(S.n_by_site.get(k, 0)),
                                  "how": "fitted with the shared structure (in sample for Louisiana)"}
               for k, v in S.site_terms.items()},
            "texas": {"a": round(tx.a, 6), "gamma": tx.gamma, "weight": round(tx.weight, 4), "n": int(tx.n),
                      "how": "calibrated on TXY-3.0 observed 2012-2018 rates (Tier 1, opened); inputs 2012"},
        },
        "interval_level": H.LEVEL,
        "interval_offsets": {
            "louisiana": {**offsets(np.concatenate(cal_res)), "method": "pooled leave-one-basin-out, block cross-fitted calibrated residuals"},
            "texas": {**offsets(tx_res), "method": "block cross-fitted calibrated residuals, Texas 2012-2018"},
            "uncalibrated": {**offsets(np.concatenate(prior_res)),
                             "method": "pooled leave-one-basin-out residuals of the prior site term (no local calibration)"},
        },
        "diagnostics": {"louisiana_lobo": lobo,
                        "texas_tier1": {"mae": round(tx_m["mae"], 4), "median_bias": round(tx_m["median_bias"], 4),
                                        "no_change_mae": round(float(np.mean(np.abs(T.rate))), 4), "n": int(len(T))}},
        "limitations": [
            "Development model: not frozen, not validated, readiness gate not met; in Texas it ties with assuming no change.",
            "Louisiana basin forecasts are in sample; a point outside Louisiana and Texas has no local calibration and uses "
            "the prior site term with the wider uncalibrated interval.",
            "Salt-marsh edge only. Inputs from another sensor (WorldCover 2021, Landsat 8) make the forecast an extrapolation.",
        ],
        "provenance": {"code_sha256_portable_text_v1": {
            "src/shoreline_remediation/hier_transfer.py": file_sha256(ROOT / "src/shoreline_remediation/hier_transfer.py", PORTABLE_TEXT_V1),
            "scripts/build_ht_card.py": file_sha256(ROOT / "scripts/build_ht_card.py", PORTABLE_TEXT_V1)},
            "inputs_sha256_portable_text_v1": {p: file_sha256(ROOT / p, PORTABLE_TEXT_V1) for p in H.FROZEN_INPUTS}},
    }


REGISTRY_ENTRY = {
    "model_id": "hier_transfer_v1",
    "title": "Marsh-edge loss, shared-physics locally calibrated (HT-1.0 rev. 2, development, not ready)",
    "card": "models/hier_transfer_v1.json",
    "declared_state": "experimental",
    "evidence_grade": "experimental: development model, readiness gate not met (Texas Tier 1 skill against no change -0.007); "
                      "shown next to edge_loss_v1 on the map and in Scenario Studio at the owner's request; outside the decision path",
    "governance": {
        "intended_use": "Display only: natural marsh-edge loss rate at a salt-marsh edge point, next to edge_loss_v1. Not used by run_decision().",
        "habitat_scope": "Salt marsh edge only: ESI 10A in Louisiana; elsewhere a WorldCover edge cell at least half of whose land the Global tidal marshes 2020 map (v2.6) classes as tidal marsh",
        "geographic_scope": "Fitted on three Louisiana basins; calibrated in Texas (TXY footprint); elsewhere uncalibrated extrapolation",
        "training_data": "12,696 Louisiana in-scope NAIP edge cells (2010-2015 rate); Texas TXY-3.0 2012-2018 calibration cells",
        "validation_data": "Tier 0 leave-one-basin-out (Louisiana); Tier 1 Texas 2012-2018 (opened, diagnostic). Tier 2 blind test not run.",
        "validation_design": "docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md (draft, not frozen)",
        "baseline": "No change: Texas Tier 1 MAE 1.960 against 1.946 (skill -0.007); Louisiana held-out basins beat edge_loss_v1 in 3 of 3",
        "uncertainty_method": "90% split-conformal offsets (Louisiana pooled LOBO, Texas cross-fitted, uncalibrated prior)",
        "interval_status": "Texas Tier 1 coverage 0.906; not independently validated; uncalibrated sites use LOBO prior residuals",
        "limitations": "Development stopped at revision 2 (owner decision, 8 December 2026). Not frozen; Tier 2 data unspent.",
        "gates": [
            {"gate_id": "HT-R6", "description": "Freeze readiness: Tier 1 skill above 0 against no change and against the local trend",
             "passed": False, "blocks_promotion": True, "source": "results/hier_transfer_v1/model_development.json"},
            {"gate_id": "HT-T2", "description": "Tier 2 blind test on Texas 2018-2022 under the frozen protocol",
             "passed": False, "blocks_promotion": True, "source": "not run (owner decision: data kept unspent)"},
        ],
    },
}


def main() -> int:
    card = build()
    CARD.write_text(json.dumps(card, indent=1) + "\n", encoding="utf-8")
    reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
    reg["cards_without_adapter"] = [e for e in reg["cards_without_adapter"] if e["model_id"] != H.MODEL_ID] + [REGISTRY_ENTRY]
    REGISTRY.write_text(json.dumps(reg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: card[k] for k in ("slopes", "mu_a", "interval_offsets")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
