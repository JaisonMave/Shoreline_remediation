# V6.2 Session 4, Task D: pre-specified feasibility rules for treatment-effect analysis

Written 9 December 2026, **before** the Task C treatment-response table was built or any treatment-effect value was
computed or inspected in this session.
- `results/ml_benchmarks/treatment_data_readiness.json` (V6) was read for its counts only. Those show 0 of 16 rows
  ready beyond description.
- No rule below may be changed after the table exists. A change needs a new version of this file, recorded as a
  deviation with its reason.

## 1. Unit of decision

A **cell** is one combination of:
- habitat;
- technique (a catalogued `technique_code`);
- endpoint;
- comparator type: documented untreated control, unoiled reference, or before-after only.

The endpoints are:

| Endpoint | Scale |
| --- | --- |
| Cumulative shoreline retreat | m |
| Total vegetation cover | % |
| Stem density | per m² |
| Sediment or soil PAH, one PAH-sum definition, matrix, depth and analytical basis | as reported |

Rows with different PAH sums, matrices, depths or bases are different cells and are never pooled.

**Independence.**
- An *independent study* is one `independence_group` in the treatment-response table.
- Plots or sites reported in several publications count once. For example, the Bay Jimmy plots in Zengel 2015 and 2022
  are one group.
- A review or guidance document that quotes a primary study adds no study.

**Evidence kind.**
- Only `primary_measurement` rows count toward the thresholds.
- `derived_value` rows count only when they derive directly from primary rows.
- `literature_summary` rows count only when the reported mean, dispersion and n per arm are present, and the source
  is a primary study.
- `ai_extracted` and `illustrative_assumption` rows never count. An `ai_extracted` row can count once it is verified
  against its source by a human.

## 2. Minimum requirements per method (all must hold within one cell)

| Method | Minimum requirement | Additional conditions |
| --- | --- | --- |
| M1 Paired treatment–control effect (descriptive) | 1 independent study with treated and documented untreated units at the same site, with initial oiling recorded for both arms, surveyed on shared dates | With 1 study: descriptive only, with no interval presented as transferable. An effect estimate with uncertainty needs **at least 2 independent studies** |
| M2 Log response ratio (LRR) | Positive ratio-scale endpoint (cover, density, concentration on one basis); for each arm the mean, a dispersion (SD, SE or CI) and n | Not for retreat, which can be 0 or negative. Plot-level primary data may give the arm means and SD directly |
| M3 Random-effects meta-analysis of LRR | **At least 5 independent studies** in the cell, each meeting M2 | Fewer than 5 leaves the between-study variance unidentifiable in practice |
| M4 Hierarchical treatment-effect model | **At least 3 independent sites**, each with at least 3 units per arm and repeated surveys | Needed to separate site, unit and time variance |
| M5 Before-after-control-impact (BACI) | At least 1 pre-treatment survey and 1 post-treatment survey on **both** treated and control units, on shared dates | With 1 site: descriptive only. Inference needs at least 2 sites |

Dependence that must be handled whenever a method is applied:
- **Repeated measurements:** one time point per unit, or a unit random effect.
- **Shared controls:** split the control n across comparisons, or use a multivariate variance.
- **Study dependence:** one effect per `independence_group`.
- **Treatment-selection bias:** report whether assignment was random, and whether initial oiling differed between
  arms. Any cell where treatment was chosen by oiling severity is labelled "confounded by selection".

## 3. The one exploratory analysis (run only if a cell qualifies)

If **at least one cell meets M3**:
- **Method:** random-effects meta-analysis of LRR (treated vs documented untreated control).
  - REML for between-study variance; Hartung–Knapp–Sidik–Jonkman 95% interval; 95% prediction interval.
  - One effect per `independence_group`.
- **Time point:** the latest survey shared by both arms between 1 and 3 years after treatment. Otherwise, the survey
  nearest to 2 years.
- **Choice of cell:** the qualifying cell with the most independent studies; ties go to salt marsh, then vegetation
  cover.
- **Labelling:** the result is "exploratory, experimental, not validated". It is not wired into `run_decision()` or
  the registry, and it is not used to rank treatments.

If **no cell meets M3 but at least one cell meets M4**: a hierarchical model with the same time-point rule and the
same labels.

If **no cell meets M3 or M4**: no inferential analysis is run.
- The deliverable is a quantified data-gap report: for each cell, studies, sites, units per arm, surveys and
  dispersion present, against each requirement above, and the shortfall.
- Where M1 is met at one study, a descriptive paired table is allowed: arm means per survey, with no effect size, no
  p-value and no interval. This is master-plan task 4.2.

## 4. Things this protocol forbids

- Imputing a missing SD, n, date, oiling level or treatment assignment.
- Pooling across habitats, endpoints, PAH definitions, matrices, depths or bases.
- Counting the same plots twice.
- Using EVTHD or Refugio concentrations, or opening CWV archives.
- Using `ai_extracted` or `illustrative_assumption` rows as evidence.
- Ranking techniques from the result.
