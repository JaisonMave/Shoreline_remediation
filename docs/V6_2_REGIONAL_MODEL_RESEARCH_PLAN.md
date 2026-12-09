# V6.2 Session 3, Task C: pre-specified research plan for regional retreat candidates

Status: **decision recorded, 9 December 2026. No candidate is fitted in V6.2.** This document pre-specifies what each
candidate would be, the evidence available for it, and the conditions under which development would become
justified. It was written after Tasks A and B. Its sources:
- `docs/V6_2_REGIONAL_DIAGNOSTIC.md`;
- `results/v6_2_regional/benchmarks/`;
- `results/ml_benchmarks/edge_loss_summary.txt` (frozen);
- `docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md`.

HT-1.0 stays stopped at revision 2 (owner decision, 8 December 2026). Texas Tier 2 (NAIP after 2018) stays unspent.

## 1. Question

Can improved geospatial inputs or regional adaptation improve marsh-edge retreat prediction (m/yr, retreat > 0)
outside the Louisiana training basins, in a way that an independent test could confirm?

## 2. Evidence available (authorised, already opened)

| Data | Units (effective) | Status | Usable for |
| --- | --- | --- | --- |
| Louisiana NAIP edge cells, 2010–2015, 3 basins | 12,696 cells. About 1,600 effective (Moran's I 0.45, 2 km-block design effect 8). Only **3** basins for transfer | Training and leave-one-basin-out (LOBO) development; fully used | Development only |
| Texas TXY-3.0, 2012–2016 and 2012–2018 | 278–279 cells, 53 blocks, about 126 effective | Opened in TXY-3.0 and used as HT-1.0 Tier 1 calibration | Calibration or diagnostics only; never a test |
| Grand Bay GB-1.0 / MPX-1.0 | 11 units (136 transects), 10 site groups | Opened as an external check | Diagnostic only |
| Massachusetts IV-2, Guadalete GV-1.0 | 4 sites; 0 usable cell units | Different estimand (transect displacement), or no units | Not usable for cell-rate models |
| Texas Tier 2 (NAIP after 2018) | Unknown | **Unspent**: the only remaining blind test of transfer | Reserved for one frozen test |

## 3. Findings that constrain development

1. **Louisiana headroom is small and already measured.** Under LOBO on the same 12,696 cells, the V6 benchmark found
   the spline GAM (L1) at 1.242, quantile L1 at 1.249 and Huber at 1.252 m/yr, against OLS M1 at 1.296. That is a gain
   of about 3–4% (90% interval of the difference about −0.066 to −0.042). Every variant was marked
   `point_gain_fails_gates`.
   - Candidates 1 and 2 below are therefore already benchmarked in Louisiana.
   - With 3 basins, any further selection among them would be tuned on the same held-out basins.
2. **Texas transfer fails, and the cause is not just eligibility.**
   - The `edge_loss_v1` Texas MAE is worse than no change: 2.129 vs 1.946 m/yr, skill −0.094 (95% group bootstrap −0.165 to −0.049).
   - It is worse both inside and outside the 0.1–0.9 edge band.
   - Fetch, water and trend carry almost no rank signal in Texas (Spearman 0.05, against 0.43 in Louisiana).
   - The 2016 and 2018 Texas rates correlate at only 0.49.
   - The observed distribution is centred on net gain or zero (mean −0.94; 19% exactly 0).
   - The bias sign differs by region (mean signed error, prediction minus observed: Breton +0.56 and Terrebonne
     −0.43 on the 3-basin ML-benchmark estimand; Texas 2012–2018 +0.97; Grand Bay −0.53), so a single transferable
     correction is not supported.
3. **Regional adaptation was tried.**
   - HT-1.0 revision 2 (a hierarchical local weight with a prior-implied shrinkage target) reached Tier 1 skill −0.007
     against no change. Its estimated local weight was 0 to 0.2, and the readiness gate was not met.
   - A scratch check of separate local physics and trend weights did no better (MAE 1.966).
4. **Improved inputs do not yet exist for the outcome periods.**
   - The Session 2 habitat gate is not shown to raise edge precision (`docs/V6_2_HABITAT_QUALITY_REPORT.md`).
   - Its evidence comes from 2020–2022 products, which do not align with the 2010–2015 Louisiana or 2012–2018 Texas
     outcome windows.
   - The Landsat and NAIP trends disagree in sign at 61% of US map points.
   - No tide-controlled input exists.
5. **Grand Bay is small.**
   - 11 units, with under-prediction: mean error −0.53 m/yr, 7 of 11 under-predicted, calibration slope 2.3.
   - Any model change motivated by it would have no independent test left at Grand Bay.

## 4. Candidates, pre-specified, and the decision for each

| Candidate | Specification (if ever run) | Justified now? | Reason |
| --- | --- | --- | --- |
| C1 Robust regional regression | Huber or L1 linear model on the M1 features (`water_1km`, `water_250m`, `log_fetch`, `pre_rate`) plus a region intercept; fitted on Louisiana; region intercept estimated only from calibration data | **No** | Already benchmarked (Huber 1.252; L1 1.249) and failed its gates. A region intercept needs calibration data that, in Texas, are already used, and the bias sign is unstable |
| C2 Spline GAM | L1 spline GAM on the same features, knots fixed (as `results/ml_benchmarks`), no new features | **No** | Already benchmarked (best, 1.242) and failed its gates. Texas rank signal of the features is near zero, so smoother shapes cannot recover transfer |
| C3 Hierarchical regional adaptation | Partial pooling of intercept and slope across regions | **No** | This is HT-1.0's design. Revision 2 failed the readiness gate, and the owner stopped development. A new revision needs a new owner-approved experimental plan and more than one calibration region |

**Overall decision:** new development cannot be justified by the available authorised data.
- There is no candidate with measured headroom outside Louisiana, and no independent units on which to show it.
- Fitting any candidate would either re-select on Louisiana basins already used, or calibrate on Texas Tier 1 data
  already used, and could not be tested without spending Tier 2.
- Under the owner's Session 3 brief ("Stop and report if new development cannot be justified"), no model is fitted.

## 5. What would justify development (conditions, for owner decision)

1. **A second independent calibration region** with cell-level rates over a pre-spill-like period: at least 10
   independent blocks, with inputs from the same sensors as the model. This would let a regional term be estimated
   outside Texas and Louisiana.
2. **Period-aligned improved inputs:**
   - habitat and edge qualification built from imagery of the outcome window (for example NAIP 2010 for Louisiana, 2012 for Texas);
   - a tide-stage record for each acquisition;
   - then a pre-registered check that these inputs change LOBO error.
3. **A pre-registered Texas Tier 2 protocol:** spending Tier 2 needs a model that first meets the HT-1.0 readiness
   gate on calibration data, a frozen protocol, and an owner decision. No current candidate meets the gate.
4. **For Grand Bay:** additional transect surveys after 2020 as a prospective test of the existing `edge_loss_v1`, not
   of a new model.

## 6. Recommended alternative within V6.2 (no fitting)

Show the simplest local alternatives beside every forecast outside the Louisiana basins, with their held-out record from
`results/v6_2_regional/benchmarks/` (master plan task 3.4, needs owner decision D4):
- no change, which won in Texas;
- the local trend;
- the regional mean.
