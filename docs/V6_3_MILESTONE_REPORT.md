# V6.3 milestone report: foundation, habitat, features and evidence

Branch `model_v6.3`, 9 December 2026. Programme: `docs/MASTER_PLAN_V6_3_TO_V8.md`. Agent work, not independent human
review. No model was promoted. Every scope fix changed labels only, not values.

## Packages

| Package | Status | Result | Report |
| --- | --- | --- | --- |
| V63-1 Foundation | VERIFIED | Baseline and branch verified. F1 fixed, plus F1b–F1f found by the similar-defect audit. F17/F18 baseline test breaks fixed (navigation only). Full suite accounted for twice (per file, and in one process: 2,232 passed, 0 failed, 3 skipped, 850 MB peak). The V6.2 exit 137 did not reproduce: environmental, not a suite memory problem. Persistent execution established | `docs/V6_3_FOUNDATION_AUDIT.md` |
| V63-2 HQ-1.0 failure review | VERIFIED | Lenient NWI base rate 0.78; definition mismatch; seasonal-water confound; undated references; no non-US reference. Annotation guide (11 definitions, 6 primary labels) and protocol frozen before any label | `docs/V6_3_HQ_1_1_ANNOTATION_GUIDE.md`, `docs/V6_3_HQ_1_1_PROTOCOL.md` |
| V63-3 HQ-1.1 evaluation | BLOCKED_EXTERNAL | Candidates C0–C4, features, split and gates G1–G6 frozen. Evaluation needs two independent human labellers (B-01) | `docs/V6_3_HQ_1_1_READINESS.md` |
| V63-4 Feature dictionary | VERIFIED | 67 features: 22 used, 35 unused, 6 documented gaps, 4 not found. Leakage findings: the map-point `pre_rate` covers 2014–2021, not pre-spill; Zengel wave power overlaps outcomes. Gaps: tides, wind/wave fields, oiled-edge sediment, edge length | `docs/V6_3_FEATURE_DICTIONARY.md` |
| V63-5 Treatment record audit | VERIFIED | 1,824 rows verified. Each salt-marsh cell rests on 1 study, 1 site and 1 spill. The seven "independent" EVOS hot-water citations are one programme. A bounded repository search found no new treatment-control data | `docs/V6_3_TREATMENT_EVIDENCE_AUDIT.md` |
| V63-6 Row provenance | VERIFIED | 1,047 original, 594 derived, 100 AI-extracted, 83 study summaries; 318-row human-review package; no human row-level verification exists | same |
| V63-7 Applicability interface | VERIFIED | `applicability.assess()` and, since V7.0, `site_profile()`: validated in scope / experimental / extrapolation / abstain. It covers habitat, geography (boxes from model data), horizon, input grade and analyte/matrix/depth/basis | `src/shoreline_remediation/applicability.py`, `tests/test_v6_3_applicability.py` |
| V63-8 Milestone | VERIFIED | This report | |

## Gates

- **A. Data integrity:** no protected asset changed (guard PASS at every commit). Provenance classes are recorded per
  treatment row. Independence was tightened, never loosened (`SCIENTIFIC_ACCEPTANCE_GATES.md`).
- **B. Software integrity:** full suite accounted for (above); new tests for every change.
- **C. Science:** HQ-1.1 was frozen before labels. No fit or result was opened to tune a gate.
- **D. Integration:** outside-scope values now carry their labels end to end: engine row → `reference_grade` →
  decision-board warning.
- **E. Release:** all work pushed to `origin/model_v6.3`; blockers B-01 to B-04 recorded.
