# HQ-1.1 readiness (V6.3 WP 6.3-3)

| Item | State |
| --- | --- |
| Failure review, definitions, annotation guide | Done: `docs/V6_3_HQ_1_1_ANNOTATION_GUIDE.md` (frozen) |
| Candidates C0–C4, features, thresholds rule, split, metrics, gates G1–G6 | Frozen before any label: `docs/V6_3_HQ_1_1_PROTOCOL.md`, `results/v6_3_hq11/protocol_freeze.txt` (2026-12-09T17:42Z) |
| Fresh evaluation cells | Not drawn. Drawing and feature extraction (WorldCover, Global Tidal Marsh, JRC, Sentinel-2) reuse `scripts/build_habitat_evidence_v6_2.py`; about 400 cells of public-raster reads |
| Independent human labels (2 labellers, kappa) | **Not available — blocker B-01.** Agents cannot supply them; an AI label is not an independent human label |
| Evaluation | **BLOCKED_EXTERNAL** |

**Decision (AD-008).** Feature extraction and C3/C4 development fitting are deferred until labellers are arranged:
without an evaluation, fitted candidates could not be assessed against any gate, and developing them on NWI-only labels
would repeat the HQ-1.0 reference problem. The map keeps the V6.1 flag and HQ-1.0 categories with their current
"screening aid" labelling. Nothing about habitat precision changes in V6.3.

**To unblock:** two people label the evaluation chips per the guide. Then run sampling and extraction, fit C3/C4 on
development blocks, set thresholds on calibration blocks, freeze, and evaluate once.
