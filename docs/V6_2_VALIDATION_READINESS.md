# V6.2 Session 3, Task D: independent validation readiness report (shoreline retreat)

Date: 9 December 2026. **No blind test was run and no protected outcome was accessed.** Texas Tier 2 (NAIP after
2018) remains unopened.

## 1. Sources

All numbers below are post-hoc re-analyses of outcomes already opened under earlier protocols, computed by
`validation/v6_2_benchmark_run.py` (interface `src/shoreline_remediation/benchmark_compare.py`) and stored in
`results/v6_2_regional/benchmarks/`, which includes `manifest.json` with input SHA-256 values. The diagnostics in
`docs/V6_2_REGIONAL_DIAGNOSTIC.md` add effective sample sizes and coverage.

| Setting | Detail |
| --- | --- |
| Error | Prediction minus observed, in m/yr |
| Skill | 1 − MAE / MAE of the baseline |
| Intervals | 95% bootstrap over spatial groups (2,000 resamples, seed 20261209) |
| Spatial groups | `cell_2km` blocks (Louisiana), TXY blocks (Texas), site groups (Grand Bay) |

## 2. Estimands

| Dataset | Units / groups | Period | Validation design |
| --- | --- | --- | --- |
| Louisiana P2 held-out basins | 8,592 cells / 412 blocks | NAIP 2010→2015 | `edge_loss_v1` from the stored P2 leave-one-basin-out refit (Barataria and Breton held out in turn); P2 eligible cells |
| Texas TXY-3.0 | 278 cells / 53 blocks | 2012→2018 (and 2012→2016) | Transfer; already opened (HT-1.0 Tier 1 calibration data) |
| Grand Bay GB-1.0 (MPX-1.0 units) | 11 units / 10 site groups (136 transects) | first survey 2013–2015 → last survey, at least 4.6 yr | External check, already scored |

The V6 ML benchmark uses a different estimand, giving the 1.296 vs 1.489 figures in the diagnostic: all 12,696 cells,
three basins held out. Numbers from the two estimands are not mixed below.

## 3. Results on identical eligible units

| Dataset | No change (B0) MAE | Local trend (B1) MAE | Regional mean (B2) MAE | `edge_loss_v1` MAE | Skill of `edge_loss_v1` vs B0 (95%) | HT-1.0 rev. 2 |
| --- | --- | --- | --- | --- | --- | --- |
| Louisiana | 1.501 | 1.559 | 1.452 | 1.330 | +0.114 (+0.084 to +0.145) | 1.299 (prior) / 1.294 (site term), **in-sample** |
| Texas 2012–2018 | 1.946 | 2.234 | 2.164 | 2.129 | **−0.094 (−0.165 to −0.049)** | 2.097 (prior); site term 1.952, in-sample |
| Texas 2012–2016 | 2.130 | 2.404 | 2.208 | 2.242 | −0.053 (−0.105 to −0.013) | 2.209 (prior) |
| Grand Bay | 2.009 | 1.031 | 0.933 | 0.751 | +0.626 (+0.561 to +0.724) | 0.843 (prior) |

**Other results:**
- **Regional median (B2m):** in Texas it equals no change, because the regional median observed rate is 0.
- **Signed error:**
  - Grand Bay: −0.53 mean, under-prediction.
  - Louisiana P2 held-out cells: +0.22 mean (median +0.10). By basin on the separate 12,696-cell ML-benchmark
    estimand: Barataria +0.01, Breton +0.56, Terrebonne −0.43.
  - Texas 2012–2018: +0.97 mean, over-prediction. The model predicts loss where the observed mean is net gain
    (observed mean −0.94 m/yr; median 0).
- **Interval coverage (nominal 90%):**
  - Louisiana: 0.90 by construction (in-sample conformal), and 0.76–0.99 by basin and oiling class.
  - Texas: 0.766.
  - Grand Bay: 1.00. Its intervals are wide (mean width 6.0 m/yr), so this reflects width, not calibration.
- **Effective independent units:**
  - Louisiana: about 1,600 cells (Moran's I 0.45), but only 3 basins for transfer.
  - Texas: about 126 effective cells in 53 blocks.
  - Grand Bay: 10 site groups.
  - Cell-count intervals would be over-confident; the block bootstrap above accounts for this only within each dataset.
- **By site and habitat quality:**
  - Per-group tables are in `results/v6_2_regional/benchmarks/by_group.csv` and `by_breakdown.csv`.
  - Of the 11 Grand Bay units, only 5 have a Session 2 habitat point within 300 m (1 qualified, 4 probable), too few to
    stratify.
- **Not built (with reasons in `manifest.json`):** Massachusetts IV-2 (4 sites, different estimand), Guadalete (0
  units), Grand Bay pair-level displacements (different estimand).

## 4. Extrapolation limitations

**`edge_loss_v1`:**
- Validated within the Deepwater Horizon (DWH) Louisiana scope only.
- It does worse than no change in Texas, so outside Louisiana its forecast is an extrapolation and should be shown
  beside the no-change and local-trend references.
- The Grand Bay result rests on 11 units and a weak no-change baseline at an eroding site, so it does not establish
  transfer.

**HT-1.0 rev. 2:**
- Not ready, and its Louisiana numbers are in-sample.
- Its Texas site term is fitted to the same data it is scored on.

**Trend input:** the Landsat trend input disagrees with NAIP at the US map points (sign agreement 39%), so B1 and any
model using `pre_rate` inherit that uncertainty outside the training sensors.

## 5. Readiness gates

| Candidate | Gate | Status |
| --- | --- | --- |
| HT-1.0 rev. 2 | HT-1.0 readiness gate: Tier 1 block cross-fitted skill against no change > 0, with its interval | **Not met** (−0.007; 90% −0.011 to −0.004). Development stopped |
| `edge_loss_v1` for Texas use | Beat no change on Texas calibration data | **Not met** (skill −0.094) |
| C1–C3 (robust regression, spline GAM, hierarchical) | Pre-specified in `docs/V6_2_REGIONAL_MODEL_RESEARCH_PLAN.md` | **Not fitted**: not justified by available data |

**No candidate meets a readiness gate, so no frozen-test proposal is prepared.** The Texas Tier 2 blind test stays
unspent. Spending it would need:
1. a candidate that first meets the readiness gate on calibration data;
2. a protocol frozen with a freeze record before any post-2018 imagery is requested;
3. an explicit owner decision.

## 6. Status changes

None. Registry states are unchanged (2 validated, 9 experimental per `registry.governance_table()`). No model card, no
`run_decision()` code and no frozen artefact was modified.
