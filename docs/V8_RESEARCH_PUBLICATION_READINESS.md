# V8 research publication readiness

Branch `model_v6.3`, 9 December 2026. Agent assessment, not peer review. Each candidate is rated against what a
journal reviewer would need.

| Candidate contribution | Evidence in repository | Ready? | Missing |
| --- | --- | --- | --- |
| Exposure-based marsh-edge retreat model with basin hold-out (`edge_loss_v1`) and its failed transfer to Texas | Card, LOBO results, TXY-3.0 external test, ML-T1 benchmark | **Near ready** (methods and negative transfer result) | Independent human review of the analysis; data-licence check for NAIP-derived tables; Texas post-2018 test only if the owner authorises it |
| DWH soil-PAH decline by oiling class (`pah_decline_v1`), and the failure of two-pool and ML alternatives | Card, whole-station CV, E-V64-4a, ML-T2 | **Near ready** | External spill data; the depth and analyte limits must be prominent |
| Negative result: no transferable vegetation recovery curve after DWH oiling | E-V64-5a (preregistered, post-hoc data) | **Possible as a short note** | Post-hoc status must be stated; access to the original study data for reviewers |
| Treatment evidence audit: independence collapses on inspection (1,824 rows → 1 study/site/spill per salt-marsh cell) | V6.3-5/6 audit, frozen M1–M5 protocol | **Possible** (evidence-synthesis short communication) | Human row-level verification of the 318-row package; human check of AI-extracted rows |
| Applicability-labelling framework (validated / experimental / extrapolation / abstain) | `applicability.py`, case and integration tests | **Software/methods note** | User study; independent review |
| Landsat monitoring pilot | E-V75-3a, descriptive | **Not ready** | Tide control; validation against field edge positions |
| Endpoint coupling | Phase C FAIL | **No** (negative, small n) | New co-located data |

## Cross-cutting requirements before any submission

1. Human authors must check every claim and number; agent work is not independent review.
2. Preregistration evidence: commit hashes exist for E-V64-2a, 4a and 5a, and E-V75-3a. The outcome data were
   opened earlier, so these are post-hoc preregistrations and must be reported that way.
3. Licences: the CC0 and CC-BY sources are recorded. NAIP and Landsat are public domain. Check the
   redistribution terms of any GRIIDC data before release.
4. Reproducibility: scripts, seeds and checksums are recorded (`docs/V8_REPRODUCIBILITY_REPORT.md`).
