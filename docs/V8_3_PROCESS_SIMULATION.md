# V8.3 coupled mechanistic marsh simulation (WP25: X-PM1, X-PM2, X-PM3; decisions D16, D17)

**Status:** research experiment. Nothing was fitted to outcomes and nothing is promoted. The simulator is not wired
into the dashboard or `run_decision()`, because cross-endpoint coupling stays gated (CLAUDE.md Phase C). Agent
checks are not independent human review.

## 1. What was built
Code: `src/shoreline_remediation/v8_3_marsh_simulator.py` (tests: `tests/test_v8_3_x_pm1.py`, 16 passed).

**State per marsh unit:** relative depth D = MHW − z, vegetation biomass B, sediment PAH C, land fraction f and a
drowning clock. Time steps are annual.

**Processes**
- **Accretion:** mineral accretion is Krone-type and depth-capped, from a sinusoidal tide. Organic accretion is
  proportional to B.
- **Elevation:** D changes by RSLR − accretion. RSLR comes from NOAA CO-OPS gauge trends, which include subsidence.
- **Vegetation:** B relaxes or regrows logistically toward the MEM equilibrium × salinity stress × oil toxicity
  1/(1 + (C/EC50)ⁿ).
- **Edge erosion:** retreat = (α/h) · onshore wave power · (1 + γ(1 − B/Bmax)). Lost roots mean faster erosion.
- **Drowning:** below the MEM window for ≥ N years, the interior converts to water.
- **PAH:** C decays by first-order biodegradation plus burial dilution (accretion over the mixing depth). Erosion and
  drowning export are mass accounting only.

**Couplings** (each can be switched off): oil → vegetation, vegetation → erosion, vegetation → accretion, burial,
export, biodegradation.

**Parameters**, frozen before any comparison: `data/external/v8_3_pm_params/` (sha256 f601400f…) and
`data/external/v8_3_pm2_params/` (sha256 ae8fc747…).

Verified and used:

| Source | DOI | Value used |
|---|---|---|
| Marani et al. 2011, GRL | 10.1029/2011GL048995 | α = 0.0364 m² yr⁻¹ per W m⁻¹ (Venice) |
| NOAA CO-OPS RSLR trends | — | Grand Isle 9.12, New Canal 5.99, Bay Waveland 4.60, Sabine Pass 6.17 mm/yr |
| Jankowski et al. 2017 | 10.1038/ncomms14792 | Present-day RSLR range |
| Alizad et al. 2016 | 10.1016/j.ecolmodel.2016.01.013 | MEM parabola (North Inlet SC, not Louisiana) |
| Nyman et al. 2006 | 10.1016/j.ecss.2006.05.041 | Organic accumulation |
| Silliman et al. 2012 | 10.1073/pnas.1204922109 | Oiled-edge erosion ratio 2.17; mortality threshold |
| Zengel et al. 2022 | 10.1002/eap.2489 | Vegetation recovery |
| Mahmoudi et al. 2013 | 10.1021/es4036072 | Early PAH loss |
| Turner et al. 2019 | 10.1016/j.envpol.2019.05.134 | Long-term PAH decline |

The following are labelled assumptions with ranges: scarp height, edge length, SSC, settling velocity, bulk density,
drowning persistence and rate, erodibility γ, salinity stress, PAH EC50 and mixing depth. No verified
Louisiana-specific MEM parameters were found.

**Use of observations:** only for initial conditions, forcing and comparison.
- Initial conditions: 2010 NAIP land, CoNED elevation, SCAT oiling class, first DIVER sample, first CRMS cover.
- Forcing: waves, tides, RSLR and salinity.

## 2. Erosion (X-PM1), literature-fixed, no fitting
Scores via sklearn, recomputed independently by the orchestrator.

| Dataset | n | R² | RMSE | Bias | Spearman | Best trained comparator (R²) |
|---|---|---|---|---|---|---|
| P-BENCH 2010–2015 | 12,696 | 0.039 | 2.24 | −0.32 | 0.47 | E2 OLS 0.118 |
| LT 2010–2023 | 9,914 | 0.003 | 1.36 | −0.41 | 0.47 | E8_nooil STACK 0.184 |
| T3-cell 2010–2025 | 9,821 | −0.094 | 1.25 | −0.51 | 0.44 | EPH HGBR 0.203 |
| T3-1 km | 696 | −0.254 | 0.97 | −0.54 | 0.51 | EPH HGBR 0.206 |
| Extra basins T3 | 11,595 | 0.069 | 1.44 | −0.06 | 0.29 | (training data for ML) |
| Landsat 1999–2008 | 12,696 | −0.116 | 1.47 | −0.65 | 0.35 | — |
| USGS 1985–2009 | 12,696 | −0.224 | 1.01 | −0.54 | 0.36 | — |

- **Ranking and bias:** the simulator ranks cells moderately well (Spearman 0.29–0.51), but it under-predicts loss on
  every dataset (negative bias).
- **What drives it:** edge retreat from wave power. Turning off vegetation → erosion lowers P-BENCH R² from 0.039 to
  0.015.
- **What does not:** RSLR, accretion and drowning barely matter, because modelled accretion of about 10 mm/yr keeps
  pace with RSLR.
- **Sensitivity** (scenario ranges, not intervals): scarp height and α move R² by up to ±0.1. SSC, settling velocity,
  bulk density and RSLR ×0.5–1.5 move it by ≤ 0.02.

## 3. Vegetation (X-PM3 on the X-B2 CRMS pairs and B-BENCH scenarios)
**CRMS year-ahead cover change** (6,011 pairs)
- Simulator R² is −8.27 (RMSE 43 percentage points, bias −29.5). Mean reversion A1 scores 0.143, and trained F
  HGBR_L1 scores 0.185.
- Cause: the North Inlet MEM applied to CoNED site medians puts 37% of pairs above the zero-biomass depth and 10%
  below the drowning depth, so equilibrium cover is 0 and cover collapses.
- The parabola does not transfer to Louisiana microtidal marshes without local parameters.

**B-BENCH oiled-recovery scenarios** (study-level oiling class, no coordinates; assumptions explicit)

| Subset | Simulator RMSE | M0 RMSE | Simulator R² | M0 R² |
|---|---|---|---|---|
| All | 0.747 | 0.683 | −0.27 | −0.07 |
| Heavy | 0.949 | 0.775 | −0.59 | −0.06 |

The simulator fails GB1 on both subsets. Oil toxicity is nearly inert, because the initial PAH (about 3 mg/kg) sits far
below the assumed EC50 of 50.

## 4. PAH (X-PM3 and the frozen process_model_v3, X-PM2)
**C-BENCH later-interval change** (69 intervals)

| Model | R² |
|---|---|
| Simulator | −1.41 |
| C0 | −0.325 |
| C1 | 0.016 |
| X-C3 H0r | 0.040 |
| Frozen process_model_v3, calibrated per its frozen protocol | −0.033 |
| Frozen process_model_v3, prior | −0.676 |

On the change scale the simulator scores −4.01.

- **Cause:** the literature decay rates (Mahmoudi 2013, 3.5 yr⁻¹ early; Turner 2019, 0.66 yr⁻¹) are all-process rates
  that include flushing. Applied on top of burial, they predict far faster decline than DIVER observed. With
  biodegradation switched off the primary R² is −0.015.
- **Frozen v3:** reproduced exactly (MAE to 1e-15). It does not beat C1.

## 5. Reading
- A literature-parameterised, fully mechanistic simulator explains part of the spatial ranking of erosion (Spearman
  about 0.45). It does not reproduce magnitudes (R² −0.25 to 0.07), and it fails for vegetation and PAH.
- The failures point to specific gaps:
  1. Louisiana MEM parameters by marsh type, and a land-only elevation source.
  2. Local edge-erosion coefficients (α is from Venice) and scarp heights.
  3. Field PAH degradation rates separated from physical export.
  4. A dose metric that links SCAT oiling to plant toxicity.
- These are data and parameter gaps. Fitting them to the benchmark data would turn the simulator back into a trained
  model, which the owner excluded (D17).

**Deviations:** the full lists are in each results `summary.json`.
- Elevation proxies: CoNED p90 for erosion, the median for CRMS.
- The erosion run's MEM window differs from the vegetation run's Alizad MEM. The erosion run was frozen first.
- PAH units are assumed to be ng/g.
- The Mermentau RSLR uses the Sabine Pass tide gauge, which is Texas-side tide data. No TXY outcome data were read.
- The pre-scoring JSON of X-PM3 was rewritten on re-runs. The X-PM3 numbers were unchanged after re-pinning to the
  final parameter table.
