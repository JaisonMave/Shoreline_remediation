# V8.3 integrated physical–chemical–biological framework (WP7) and intervention representation (WP8)

**Status:** no coupling has passed held-out validation. The three pillars remain uncoupled in every forecast, scenario
and export. This document defines the interfaces and records which couplings were tested, and how.

**Citations:** taken from `data/knowledge/literature_sources.csv` or `results/v8_1_treatment_search/candidates.csv`, with the DOIs as recorded there. No new citations
were added in V8.3.

## 1. Design rules
1. **Separate states and outputs.** Each pillar keeps its own target, units, status and uncertainty:
   - physical: edge retreat, m/yr;
   - chemical: ln PAH change;
   - biological: lnRR of cover.
   A coupling may only add a predictor or a process term to another pillar's model. It never replaces that pillar's
   output.
2. **Validate each pillar independently first**, then test the coupling for an incremental held-out gain on the same
   cohort and folds. The gates are GP, GC and GB in
   [`autonomous_v8_3/ACCEPTANCE_GATES.md`](autonomous_v8_3/ACCEPTANCE_GATES.md), §5 integration rules.
3. **No circular dependency within a time step.** The order is fixed:
   physical(t) → chemical(t + Δ) → biological(t + Δ) → physical(t + 2Δ).
   Feedback is allowed only across time steps.
4. **No double counting.** Oiling class already enters erosion and PAH as a covariate. A coupling must not add oiling
   a second time through a derived exposure.
5. **Unsupported assumptions do not propagate.** A coupled scenario that uses an unvalidated coupling is labelled
   "hypothetical scenario" and never "forecast".

## 2. Couplings
| # | Coupling | Mechanism | Literature (repo-recorded) | Required observations | Equation and interface | V8.3 / earlier held-out test | Verdict |
|---|---|---|---|---|---|---|---|
| K1 | Oiling → marsh-edge erosion | Oil kills or weakens roots and lowers soil shear strength, so edges erode faster | Silliman et al. 2012 PNAS (10.1073/pnas.1204922109); McClenachan et al. 2013 ERL (10.1088/1748-9326/8/4/044030); Turner et al. 2016 MPB (10.1016/j.marpolbul.2016.06.046); Lin et al. 2016 STOTEN (10.1016/j.scitotenv.2016.03.049); Beland et al. 2017 PLoS ONE | Cell oiling class (SCAT), pre-spill retreat, exposure | Oiling class as covariate in E5 / OLS_M1 | X-P0 E5: adding the oiling class to E4 does not improve transfer (E5 OLS R² 0.017 vs E2 0.118, cohort 11,048) | Not supported as an added predictor under basin transfer |
| K2 | Erosion → PAH redistribution and burial | Eroded or buried oiled sediment lowers surface concentration (export or dilution) | No repo-recorded primary source quantifies burial dilution of PAH in marsh soil; the term comes from the F5 process-model design (`docs/V6_ML_AND_PROCESS_FINDINGS.md`) | Station-level erosion, accretion and burial depth; depth-aligned cores | P_v3c burial dilution: `ln C = ln C0 − k t − ln(1 + b/d)` | C4 P_v3c change-scale R² 0.028 vs B_emp_fold 0.038, difference −0.009 [−0.125, 0.063] (X-C0); Phase C retreat-export term P_v3b_erosion ln-MAE 0.804 vs P_v3a_obs 0.800 (`results/ml_benchmarks/coupling_summary.txt`) | Fail |
| K3 | Chemical exposure → vegetation recovery | Residual oil inhibits regrowth; dose–response threshold | Silliman et al. 2016 Sci Rep (10.1038/srep32520); Lin et al. 2016 STOTEN (10.1016/j.scitotenv.2016.03.049) | Co-located PAH and cover time series per plot | lnRR(t) with initial PAH as a covariate | Not testable: B-BENCH units lack co-located PAH; only the oiling class is available, and the heavy subset R² is negative for every model | Insufficient data |
| K4 | Vegetation recovery → sediment stability | Root biomass raises the erosion threshold | Silliman et al. 2012; Lin et al. 2016 (soil-surface erosion) | Pre-period cover per erosion cell | Cover as an erosion covariate | Phase C, Bay Jimmy 28 plots / 56 cells: M1 (+cover) MAE 0.827 vs M0 0.816 m/yr (`results/ml_benchmarks/coupling_summary.txt`) | Fail |
| K5 | Hydrology → chemistry and biology | Flooding and salinity control oxygen supply and plant stress | Pezeshki et al. 2000 Environ Pollut (10.1016/S0269-7491(99)00244-4) | CRMS flooding, salinity and water level | CRMS hydrology as a predictor | X-P0 E4 (erosion): worsens transfer (R² below E2); no co-located chemistry | Not supported / insufficient |

No coupling is implemented in the scenario engine. Earlier code (`scenario_studio` three-outcome bundle) still states
"Uncoupled", and V8.3 keeps it that way.

## 3. What would make a coupling testable
- **K2:** depth-aligned PAH cores at stations with a measured local erosion or accretion rate (SET or marker horizons)
  over the same interval.
- **K3:** plots with co-located initial PAH (or TPH) and repeated cover surveys. Candidate source: Zengel 2015/2022
  plot data, if released at plot level.
- **K4:** cover and edge position surveyed at the same plots across basins. Bay Jimmy alone is one site.

## 4. Intervention representation (WP8)
### 4.1 Classification of effects
Each technique in the treatment catalogue is classified by effect pathway. The classification is qualitative and
recorded from the literature catalogue; it does not estimate effectiveness.

| Pathway | Example techniques | Evidence class available |
|---|---|---|
| Physical removal of oil | manual / mechanical removal, vacuum, sorbents, flushing | literature-supported qualitative; field comparisons, mostly single-programme |
| Chemical persistence | bioremediation (nutrients), surface-washing agents, in-situ burning | experimental plots and mesocosms (Tate et al. 2012, 10.1007/s11270-011-0929-z, in `results/v8_1_treatment_search/candidates.csv`; Lin et al. 2002 and Baustian et al. 2010 (10.1007/s00267-010-9549-4), in `literature_sources.csv`) |
| Biological recovery | planting, vegetation cutting | Zengel 2015 (planted vs unplanted, n = 5 per arm, one site); Zengel & Michel 1996 |
| Sediment stability / secondary damage | mechanical removal (trampling, elevation loss), sediment relocation | qualitative (Michel et al. 2022 NOAA OR&R guidance) |

### 4.2 Causal identification review
- **Design gates:** the treatment-effect gates frozen in V6.2 (`docs/V6_2_TREATMENT_FEASIBILITY_PROTOCOL.md`) are:
  - M1: paired descriptive comparison.
  - M2: log response ratio (LRR).
  - M3: random-effects meta-analysis, requiring at least 5 independent studies.
  - M4: hierarchical model, requiring at least 3 sites with at least 3 units per arm.
  - M5: before-after-control-impact (BACI).
- **Data status** (re-applied in V6.5, with no new eligible evidence found in V8.1,
  `docs/V8_1_TREATMENT_DATA_SEARCH.md`):
  - 0 cells meet M3 and 0 cells meet M4;
  - the most independent studies in any cell is 2;
  - no source seen meets M5.
- **Consequences:**
  - Without M3, M4 or M5 data, difference-in-differences, matched controls, hierarchical treatment effects and causal
    ML cannot be identified. An association between treatment and outcome in the available records would be confounded
    by the choice of sites to treat: treated sites were the most heavily oiled.
- **Conclusion:** there is insufficient evidence for any empirically validated treatment effect.
  - Natural recovery stays the reference option.
  - Scenario Studio treatment effects stay explicit user assumptions.
  - The Evidence Assessment recommendation system (`run_decision()`) is unchanged.

### 4.3 What evidence would change this
Plot-level data from independent programmes with documented untreated oiled controls and repeated surveys. The
highest-ranked acquisition candidate is C01 in `results/v6_2_treatment/feasibility_summary_v2.json`: the Deepwater
Horizon reference / oiled-control / mechanical / mechanical + planted design.
