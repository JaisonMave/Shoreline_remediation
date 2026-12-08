# HT-1.0 (DRAFT, NOT FROZEN): shared-physics, locally calibrated marsh-edge retreat model

**Development stopped at revision 2 (owner decision, 8 December 2026).** HT-1.0 is recorded as *not ready*: revision 2
does not beat no change on Tier 1 (skill -0.007), the readiness gate is not met, and the two further candidates (land share;
revision 3, wind-weighted fetch and lidar elevation) were not adopted. It is not frozen, not registered and not used by
`run_decision()` or the dashboard. The Tier 2 data (Texas NAIP after 2018) stay unspent, so a future model, or a
different calibration design, can still be tested blind on them. Restarting needs a new owner decision and a new
revision record in section 10.

**Status: draft for owner review, 8 December 2026 (revised the same day: tiered test hierarchy, section 6; model
revision 2 and the readiness gate, sections 3, 6 and 10). Not frozen: the readiness gate is not met.** This
draft has no freeze record and no SHA-256. The owner asked for the model to be built before the freeze, so the draft now
separates three tiers (section 6): Tier 0 development and Tier 1 calibration are done and may be rerun; Tier 2, the blind
test, is not authorised. Freezing means recording, in `results/hier_transfer_v1/protocol_freeze.txt`, the LF-normalised
SHA-256 of this file **and of the model code** (`src/shoreline_remediation/hier_transfer.py`). Until then, no Tier 2
outcome (any NAIP image of the footprint after 2018) may be requested, downloaded or opened.

Why this draft exists: `edge_loss_v1` did worse than assuming no change in Texas (TXY-3.0: MAE 2.129 against 1.946 m/yr)
and never beat persistence in Massachusetts (IV-2) or Guadalete (GV-1.0)
([index](../reports/EXTERNAL_OPEN_DATA_VALIDATION_INDEX.md)). A pooled ML ensemble over every site would have too little
outside data for an honest test. A Louisiana process model transferred unchanged keeps the Louisiana erodibility that
failed. This draft tests a third design:

- the physical structure is shared across sites;
- each site's erodibility is partially pooled across sites;
- each site is calibrated only on its own past;
- each site is tested on its own future.

## 1. Question and hypotheses

Q: Is a model with a shared physical structure and partially pooled site-level terms, calibrated at a target site only on
imagery before a cutoff date, more accurate after that cutoff than the simplest local alternatives?

- **H1 (primary):** at the Texas target (TXY footprint), out-of-sample cell MAE of `M_H` is lower than the local trend
  baseline `B1` (section 4).
- **H2:** `M_H` is lower than no change (`B0`) and lower than `edge_loss_v1` unchanged (`B2`).
- **H3 (intervals):** `M_H`'s 90% intervals cover between 0.80 and 0.95 of test cells.

## 2. Data

| Role | Source in the repository | Use | Not used for |
| --- | --- | --- | --- |
| Shared structure and pooled prior (Tier 0) | `data/demo/p5_sites.csv`: Louisiana in-scope cells. Inputs: `water_1km_2010`, `water_250m_2010`, `fetch_mean_m`, `pre_rate` (1999-2008). Outcome: `observed_rate` (2010-2015). | Fit shared slopes and the distribution of site terms; leave-one-basin-out check of the structure | Any test claim outside Louisiana |
| Prior site (point process) | `data/external/zengel2022/` Bay Jimmy DSAS rates, pre-spill rates, wave power | Check that the wave-exposure slope agrees with fetch; site-level term | Treatment effects |
| Prior site (site level) | `data/external/grand_bay_gps/` (GB-1.0 pairs) | One site-level term (site mean rate, exposure class) | Cell-level calibration |
| Calibration history, Texas (Tier 1) | `results/txy_edge_v3/cell_results.csv` and `data/external/txy_marsh_v2/`: inputs, `pre_rate`, and the **already opened** 2012-2016 and 2012-2018 rates | Estimate the Texas site term and residual scale **only**. These outcomes were opened in TXY-3.0, so they can no longer serve as a test | Any test or skill claim |
| Test, Texas (Tier 2) | NAIP for the same footprint and grid in **2020 and 2022** (2024 if published). Availability to be checked from catalogue metadata only, before the freeze | Primary out-of-sample test: rates from 2018 to the test year | Calibration, tuning, model choice |
| Excluded | Chandeleur shorelines (barrier sand island, not marsh edge); Massachusetts IV-2 and Guadalete GV-1.0 (too few periods; already scored) | Site-level sensitivity of the prior only, reported separately | Tests |

The test-year rate uses the TXY-3.0 definitions unchanged:
`(land_fraction_2018 - land_fraction_y) * 100 / years`, with the same grid, the same Otsu thresholds and
`naip_edge_extract.py` operations, and the same eligibility rules. Any change requires a protocol revision before the freeze.

Period roles are defined by the cutoff, not by the file:

| Quantity | Tier 1 calibration (cutoff 2012) | Tier 2 test (cutoff 2018) |
| --- | --- | --- |
| Outcome | 2012-2018 rate (`rate_2018`, opened) | 2018 to test-year rate (unopened) |
| Inputs `water_1km`, `water_250m`, `fetch` | 2012 imagery (`*_t0`, `fetch_mean_m`) | recomputed from the 2018 imagery with the same TXY-3.0 operations |
| `trend` | Landsat pre-period rate (`pre_rate`) | Landsat pre-period rate (`pre_rate`), unchanged (revision 2) |
| Eligibility | TXY-3.0 rules at 2012 | TXY-3.0 rules at 2018 and at the test year |

The 2018 imagery was opened in TXY-3.0, so 2018 inputs are allowed before the freeze. Revision 2 keeps `trend` as the
Landsat pre-period rate in every tier, because `lambda` was fitted on that feature in Louisiana and the Texas structure
weight is calibrated on it; switching to a NAIP trend for the test would change the feature between calibration and test.
The 2012-2018 NAIP rate still enters the test as comparator `B1`, and through the calibrated site term.

## 3. Model `M_H`

For cell `i` at site `s`, the cell's mean edge-loss rate over a period (m/yr, positive = land lost) is

```
r_is = a_s + gamma_s * [b1*log(fetch_is + c) + b2*water_1km_is + b3*water_250m_is + lambda*trend_is] + e_is
a_s ~ Normal(mu_a + (1 - gamma_s)*mean_core_s, tau_a^2)   (partial pooling across sites and Louisiana basins)
gamma_s in [0, 1]                      (local structure weight, revision 2)
e_is ~ Normal(0, sigma_s^2)            (site-specific residual scale)
```

- `c` is the fetch offset of `edge_loss_v1` (unchanged).
- `trend_is` is the cell's Landsat pre-period rate (`pre_rate`) in every tier (revision 2; section 2).
- `lambda` is shared and bounded to [0, 1]. Choosing 0 to 1 by weight is the point: `edge_loss_v1` fixes it at 0.22 and
  lets the Louisiana intercept do the rest. If the fit falls outside [0, 1], `lambda` is set to the nearest bound and the
  other coefficients are refitted.
- **Fit (as built, `hier_transfer.py`; revised from the first draft's REML MixedLM):** median (L1) regression,
  `statsmodels` QuantReg at q = 0.5, with one fixed intercept per Louisiana basin. The loss matches the MAE used for
  scoring and keeps heavy-tailed single cells from driving the slopes (CLAUDE.md V6 rules). `mu_a` and `tau_a` are the
  mean and standard deviation of the three basin intercepts.
- **Site term (partial pooling):** `a_TX` is the median of the Texas calibration residuals from the shared structure,
  shrunk towards `mu_a` with weight `w = n / (n + (s / tau_a)^2)`, where `s` is the robust (1.4826 x MAD) residual scale.
  Texas rows never change the shared slopes.
- **Structure weight (revision 2):** `gamma_TX` is chosen on the Texas calibration cells from {0, 0.05, ..., 1} by the
  same L1 loss, with the site term profiled out and ties going to the larger weight. `gamma = 1` is the shared model
  unchanged; `gamma = 0` says the Louisiana physics explains nothing at this site, and the model falls back to the site's
  own median rate. The shrinkage target of `a_TX` becomes the prior-implied value `mu_a + (1 - gamma_TX) * mean(core)`,
  which is `mu_a` when `gamma_TX = 1`. In block cross-fitting, `gamma` is chosen inside each training fold.
- **Sensitivities (reported, not used for the verdict):** revision 1 (`gamma` fixed at 1), the unshrunk site term
  (`w = 1`), and an L2 (least-squares) structure with a mean site term and an L2-chosen `gamma`.
- **Interval:** split-conformal, nominal 90%: finite-sample 5th and 95th percentiles of the block cross-fitted Texas
  calibration residuals. One period only, so its validity for the test period is a hypothesis (H3), not a guarantee.
- **Fixed before scoring:** no other covariate, no interaction, and no tuning on any test-period value. The code digest
  recorded at the freeze is the model that is scored.

## 4. Comparators

| ID | Definition |
| --- | --- |
| `B0` | No change: 0 m/yr |
| `B1` | Local trend: each cell's 2012-2018 rate continued unchanged (primary comparator) |
| `B2` | `edge_loss_v1` unchanged (`models/p5_edge_loss_v1.json`), with 2012 inputs as in TXY-3.0 |
| `B3` | Texas calibration-period site mean rate for every cell |

## 5. Metrics and decision rule

Unit: eligible TXY cells; resampling unit: whole 2 km blocks (as in TXY-3.0), 2,000 block-bootstrap replicates, seed
20261208.

- Primary: skill vs `B1` = `1 - MAE(M_H) / MAE(B1)`, 90% block-bootstrap interval.
- Secondary: skill vs `B0`, `B2` and `B3`; median signed error (bias, used in the pass rule) and mean signed error; Spearman rank correlation; 90% interval coverage and
  mean width; block-level MAE.

**Proposed pass rule (owner to confirm before the freeze):** all of the following, on the primary test year:

1. the lower 90% bound of skill vs `B1` is above 0;
2. point skill vs `B0` is above 0;
3. the absolute **median** signed error (median of prediction minus observation over test cells) is at most 0.25 m/yr
   (owner decision, 8 December 2026; the mean signed error is reported but not used in the rule);
4. interval coverage is between 0.80 and 0.95.

A pass would make `M_H` a candidate for an **experimental** card for the Texas Upper Coast only. It would not validate
`edge_loss_v1`, transfer to other regions, or oil or treatment effects. A fail is recorded as a fail, and the platform
keeps showing `edge_loss_v1` outside its scope as a labelled extrapolation (owner decision, 8 December 2026).

## 6. Test hierarchy

Building the model before the freeze is allowed because every number used to build it comes from data that were already
opened. What decides whether a result is a test is the tier of the data it is scored on, not when the code was written.

| Tier | Data | Purpose | May be rerun and revised before the freeze? | Status | Can it support a claim? |
| --- | --- | --- | --- | --- | --- |
| 0. Development | Louisiana in-scope cells (2010-2015 outcome); leave-one-basin-out | Fit the shared structure; check that it transfers between Louisiana basins | Yes | Done: `results/hier_transfer_v1/lobo_diagnostic.csv` | No. Diagnostic only |
| 1. Calibration | Texas 2012-2018 (opened in TXY-3.0); block cross-fitted | Estimate `a_TX`, `gamma_TX` and the interval offsets; check that the code runs end to end at the target; decide the readiness gate (rule 6) | Yes. Changes must be logged in `CHANGELOG.md` with the reason | Done: `results/hier_transfer_v1/texas_calibration_diagnostic.csv` | No. These outcomes were seen before the model existed |
| 2. Blind test | Texas 2018 to 2020/2022 (unopened) | H1-H3 and the section 5 pass rule | No. One run of the frozen code; a rerun after any change is a new protocol | Not authorised | Yes, for the Texas Upper Coast only |

Rules that keep Tier 0 and Tier 1 work from compromising Tier 2:

1. **Code freeze with the protocol.** The freeze record holds the SHA-256 (`portable-text-v1`) of this file, of
   `hier_transfer.py`, of `ml_benchmark.py` (block folds) and of the calibration inputs. The Tier 2 scoring script
   recomputes them and refuses to run if any differ (the `verify_freezes()` pattern of `scripts/run_txy_edge_v3.py`).
2. **Code-level leakage guard.** `hier_transfer.assert_no_test_outcomes` refuses any frame with an outcome, fraction,
   date, validity or reason column for 2019 or later, in fitting and in calibration. Only the Tier 2 scoring script may
   read such columns, and only after rule 1 passes.
3. **Tier 1 results do not choose the model.** The variant scored in Tier 2 is the primary specification above.
   Tier 1 results may not be used to switch to a sensitivity variant that happened to score better on 2012-2018. If the
   owner changes the specification after seeing Tier 1, the change and the Tier 1 numbers seen are recorded (section 10
   and the freeze record), so a reader can judge the risk of overfitting. Revision 2 is such a change.
4. **Repository tests stay out of Tier 2.** `tests/test_hier_transfer.py` checks fitting, calibration, intervals and the
   leakage guard on synthetic data and on Tier 0/1 frames only. It also checks that the Tier 0/1 result files match the
   current code, so a change to the model is visible before the freeze. After the freeze the code digest is fixed, and a
   failing digest check means the code changed and Tier 2 must not run.
5. **No promotion route through Tier 0 or 1.** Neither tier can register the model, write `models/hier_transfer_v1.json`
   or change what `run_decision()` or the dashboard shows. Only a Tier 2 pass followed by owner sign-off can.
6. **Readiness gate before the freeze.** There is one blind test, so it is not spent on a model that cannot beat the
   simplest alternatives on its own calibration period. The freeze requires the primary specification's Tier 1 block
   cross-fitted point skill to be above 0 against no change (`B0`) and against the local trend (`B1`). This is a
   necessary condition only: Tier 1 data were seen, so passing it is not evidence of skill. The owner may override it
   only with a reason that is written into the freeze record. `scripts/freeze_hier_transfer.py` enforces rules 1 and 6
   and the section 9 decisions, refuses if a freeze record exists, and reads no test-period file;
   `hier_transfer.verify_freeze()` is the check the Tier 2 scoring script must call first.

## 7. Hold-out and leakage rules

- Whole-site hold-out for the structure: Louisiana basins left out one at a time. Texas never contributes to the shared
  slopes, only to `a_TX` and `sigma_TX`.
- Temporal hold-out at the target: calibration rows end at the 2018 image date; no row after it is read before scoring.
- The outcome files of the test years are opened only by a script that first verifies the freeze record and the
  protected-baseline digests, and refuses otherwise. This is the `verify_freezes()` pattern of the V3 run scripts.
- Literature or web searches about the test imagery or its results happen only after the freeze; any such exposure
  before the freeze is disclosed and voids the blind status (see the GRIIDC incident in the index).
- Frozen artifacts listed in `CLAUDE.md` are not written. Outputs go to `results/hier_transfer_v1/` and, only if the owner
  promotes, to `models/hier_transfer_v1.json`.

## 8. Known limits

- One target region with one calibration window; a pass is evidence for Texas only.
- Image season differs between years (TXY-3.0 limit), and tide stage is not modelled.
- The calibration history (2012-2018) was opened before this draft. The draft uses it for calibration only, and the
  owner should note that its design was written knowing those results.
- No oiling term: Texas is a physical transfer test, as TXY-3.0 was.
- The model was built (Tiers 0 and 1) before the freeze, by the same team that will write the scoring script. The
  frozen code digest and the leakage guard limit what can change after Tier 2 data exist; they do not remove the fact
  that the design was written knowing the TXY-3.0 and Tier 1 results.
- The Landsat pre-period trend is older at the Tier 2 cutoff (2018) than at the Tier 1 cutoff (2012).
- Tier 1 shows that the Louisiana physics has no cell-level skill in Texas: rank correlation of the fetch and water part
  with the 2012-2018 rate is -0.04; of the trend part, 0.18. The Texas rates have median 0 and mean -0.94 m/yr (a net
  gain), and 18.7% of cells do not change.
- The outcome is skewed (Texas Tier 1: median 0, mean -0.94 m/yr). For this reason the bias criterion uses the median
  signed error, which matches the L1 fit and the MAE (decision 6). Under the original mean-error rule even no change
  failed (mean bias +0.94 m/yr). The mean signed error is still reported.

## 9. Decisions needed from the owner before the freeze

1. Approve or change the pass rule in section 5 (thresholds 0.25 m/yr bias, coverage 0.80-0.95).
2. Approve the test years (2020 and 2022) once metadata confirm NAIP coverage of the footprint.
3. Confirm that Massachusetts and Guadalete are prior-sensitivity sites only, not tests.
4. Name the person who runs the scoring script (blind to the test outcomes until then).
5. **Decided (owner, 8 December 2026): keep the Tier 2 data unspent.** The readiness gate (section 6, rule 6) is not met
   by revision 2 (Tier 1 skill against no change -0.007, 90% block interval -0.011 to -0.004). No override will be given.
   No Texas imagery after 2018, and no outcome derived from it, is requested or opened until a revision meets the gate.
6. **Decided (owner, 8 December 2026): the bias criterion is the median signed error**, |median bias| <= 0.25 m/yr
   (section 5, rule 3).
7. What would justify a further revision. Texas-relevant physics the Louisiana slopes lack (for example elevation
   relative to tide, wave power instead of fetch, sediment supply), or a different target site with more
   than one calibration period. A covariate searched for on Tier 1 data would need its own Tier 1 diagnostic and a new
   record in section 10. The one candidate already in the repository for both regions, the cell's starting land share,
   was checked on 8 December 2026 and not adopted (section 10). Pre-cutoff lidar elevation and wind-weighted fetch were
   downloaded for both regions and tested as revision 3 on 8 December 2026; not adopted (section 10).

## 10. Revision log (Tier 1 results seen before each change)

| Revision | Date | Change | Why | Tier 1 results seen before the change | Tier 1 after (block cross-fitted, diagnostic) |
| --- | --- | --- | --- | --- | --- |
| 1 | 2026-12-08 | Shared L1 structure, site term shrunk to `mu_a`; NAIP 2012-2018 trend planned for Tier 2 | First build (owner request) | TXY-3.0 only (`edge_loss_v1` and no change) | MAE 2.039, skill vs no change -0.048 |
| 2 | 2026-12-08 | Local structure weight `gamma`, prior-implied shrinkage target; Landsat trend in every tier; readiness gate added | Revision 1 lost to no change, and its trend feature changed sensor between calibration and test | Revision 1 Tier 1 table, and a scratch check that two separate local weights (physics and trend) or a local trend slope did not do better (MAE 1.966 each). Not adopted | MAE 1.960, skill vs no change -0.007; gamma 0 to 0.2 by fold; readiness NOT met |
| (3, not adopted) | 2026-12-08 | Candidate: starting land share of the cell (`land_fraction` 2010 in Louisiana, 2012 in Texas), the only further pre-cutoff input present for both regions | Owner asked for the next revision | Revision 2 Tier 1 table | Not fitted. Rank correlation with the rate is -0.09 in Louisiana and +0.29 in Texas: the sign differs, so a slope shared from Louisiana cannot carry it, and the Texas pattern (low-land cells gain, high-land cells lose) is what classification noise regressing to the mean would also produce. A Texas-only slope would be fitted on Tier 1 data alone. Revision 2 remains the current specification |
| (3, not adopted) | 2026-12-08 | Pre-registered candidate `C3`: wind-weighted fetch replaces mean fetch; within-site lidar elevation added (below) | Owner asked for the new source data and the next revision | Revision 2 Tier 1 table | Tier 0 rule not met: `C3` beat revision 2 in 1 of 3 basins (barataria 1.281 vs 1.275, breton 1.180 vs 1.180, terrebonne 0.660 vs 0.657). Tier 1 (diagnostic, 265 cells): `C3` MAE 1.907 vs no change 1.893, skill -0.008 (-0.015 to -0.003). Revision 2 remains the current specification |

### Revision 3 pre-registration (written 8 December 2026, before any revision-3 covariate was computed or fitted)

The owner asked for the new source data to be downloaded and the next revision tried. Decided before computing them:

- **Covariates** (script `scripts/ht_rev3_covariates.py`, inputs fixed before each cutoff; outputs in `data/external/ht_rev3/`):
  1. `log(fetch_wind_weighted_m + c)` **replaces** `log(fetch_mean_m + c)`. The wind-weighted fetch is the 16-direction
     fetch weighted by the share of wind energy (speed squared) from each compass sector. It uses CO-OPS hourly wind
     from Grand Isle, LA (8761724) for 2005-2009, and from Eagle Point, TX (8771013) for 2006-2011. The fetch rays and
     their rules are those of `exposure_metrics.py`, on 2010 (Louisiana) and 2012 (Texas) NAIP land maps.
  2. `elev_rel_site_m` is **added**: the cell's median lidar elevation minus the median over its site's cells. The
     Louisiana source is the Louisiana Statewide Lidar, from about 2000 (LSU Atlas). The Texas source is TWDB/USGS
     Galveston 2006 (USGS 3DEP DTM).
- **Candidate:** revision 2 with both changes (`C3`). Sensitivities, reported and not used for adoption: wind-weighted
  fetch only (`C1`); elevation only (`C2`).
- **Fitting rows:** Louisiana in-scope cells with a lidar value (complete cases). Revision 2 is refitted on the same rows
  for the comparison.
- **Adoption rule (Tier 0 only):** `C3` replaces revision 2 if its block cross-fitted, calibrated leave-one-basin-out
  MAE is lower than revision 2's on the same cells in at least 2 of the 3 Louisiana basins. Tier 1 is then reported
  and decides only the readiness gate (section 6, rule 6), never adoption.
- **Coverage limit known beforehand:** the 2000 Louisiana lidar covers all Barataria cells, but only about 37% of
  Breton and 11% of Terrebonne cells.

### Revision 3 result (8 December 2026, `validation/hier_transfer_rev3.py`, `results/hier_transfer_v1/rev3_*`)

**Not adopted.** Calibrated, block cross-fitted leave-one-basin-out cell MAE (m/yr), on cells that have both new inputs:

| Basin | Cells | Revision 2 (same cells) | `C1` wind fetch | `C2` elevation | `C3` both | `edge_loss_v1` | No change |
| --- | --- | --- | --- | --- | --- | --- | --- |
| barataria | 5,347 | 1.275 | 1.275 | 1.280 | 1.281 | 1.278 | 1.444 |
| breton | 1,186 | 1.180 | 1.178 | 1.181 | 1.180 | 1.330 | 1.227 |
| terrebonne | 466 | 0.657 | 0.661 | 0.657 | 0.660 | 0.907 | 1.154 |

`C3` was lower than revision 2 in 1 of 3 basins, so the rule in the pre-registration is not met. The differences are
all under 0.01 m/yr: neither input carries information that the 1 km and 250 m water shares and the local site term do
not already carry. Tier 1 (Texas 2012-2018, 265 cells with both inputs, diagnostic only) agrees: revision 2 MAE 1.919,
`C3` 1.907, no change 1.893; `C3` skill against no change -0.008 (block bootstrap 90% interval -0.015 to -0.003). It
would not have met the readiness gate either. The wind-weighted fetch (`C1`) is the only sensitivity that moved Tier 1
at all, by 0.012 m/yr, and that was not used to choose anything.

Limits: elevation covers only 37% of Breton and 11% of Terrebonne cells, so those two basins were tested on a subset;
the Texas lidar has a vertical offset of about 27 m against the Louisiana values, which is why only the within-site
relative elevation was used. The rebuilt 2010 and 2012 land maps reproduce the existing mean fetch exactly (correlation
1.0, median absolute difference 0 m in both regions).

Revision 2 remains the current specification and its readiness gate remains NOT met. Tier 2 data stay unspent (owner
decision). With the shared structure contributing almost nothing on top of the local terms, a further covariate is
unlikely to clear the gate; see section 9.

### Owner decision after revision 3 (8 December 2026)

Development stops at revision 2, recorded as not ready. No override of the readiness gate, no freeze, Tier 2 unspent.

### Owner decision on display (8 December 2026, V6.1)

HT-1.0 revision 2 is shown next to `edge_loss_v1` on the comprehensive map and can set the Scenario Studio reference
retreat rate. It is registered as card only (`models/hier_transfer_v1.json`, built by `scripts/build_ht_card.py`), and is
labelled experimental and not ready. The readiness gate (HT-R6) and the blind test (HT-T2) are recorded as not passed.
This does not freeze the protocol, spend the Tier 2 data, or change the specification. The model stays outside
`run_decision()`.

