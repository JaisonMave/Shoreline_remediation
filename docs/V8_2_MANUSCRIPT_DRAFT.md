# V8.2 manuscript draft (agent draft for human authors; not peer reviewed)

Builds on `docs/V8_1_MANUSCRIPT_OUTLINE.md` (structure, figure plan, limitations and the R1–R13 results inventory, all
still valid) and adds the V8.2 results below. Every number is copied from the committed file named beside it; authors
must re-derive each before submission. No treatment-effect claim, no claim of operational readiness and no claim of
independent expert review is made.

## Working title
*Knowing where a model applies: validated forecasts, labelled extrapolation and abstention for oiled salt-marsh
recovery after Deepwater Horizon*

## Abstract (draft, 200 words)
Decision support after oil spills risks presenting forecasts where they have no demonstrated skill. We describe an
open research platform that couples two simple, held-out-validated models — marsh-edge retreat (leave-one-basin-out
MAE 1.296 vs 1.416 m/yr for no predictor) and soil PAH decline (whole-station ln-MAE 0.592 vs 0.631) — with an
explicit applicability layer that labels every number as validated, experimental, extrapolation or abstention. Every
more complex alternative tested under pre-specified gates (machine-learning, process and coupled models) failed.
Treatment-effect evidence collapsed to at most one independent study per salt-marsh habitat cell, below the frozen
gates, so the platform shows no treatment-effect estimate or ranking. A descriptive Landsat water-fraction indicator
was found to be partly confounded by tide stage at image time; a pre-registered comparison of five tide controls
reproduced the original indicator exactly and selected a fixed tide band, while a tide-adjusted regression met its
pre-specified criterion in only two of six blocks. We argue that transparent abstention and negative results are as
important to stakeholders as validated skill. *(Authors to revise; numbers to re-check.)*

## New V8.2 results for the inventory

| # | Result | Value | Source |
|---|---|---|---|
| R14 | E-V82-11a reproduction check | C0 equals V7.5 for 5,725 cell-years (max difference 0) | `results/v8_2_tide/summary.json` |
| R15 | Tide control usable (frozen rule: ≥70 % of cells, ≥6 years per block) | C1 532/534 cells, C2 534, C3 399, C4 534 usable; C5 not (one block < 6 years) | same |
| R16 | Tide effect criterion for C4 | positive significant tide coefficient in a majority of cells in 2 of 6 blocks (needed 4) → C1 shown next to C0 | `results/v8_2_tide/tide_effect.csv` |
| R17 | C1 vs C0 trend sign change | median 9.9 % of cells per block (1.9–17.6 %) | `results/v8_2_tide/paired_change.csv` |
| R18 | Rank correlation of cell trends with 2010–2015 edge loss (descriptive) | C0 ρ 0.27, C1 0.25, C4 0.34 | `results/v8_2_tide/summary.json` |
| R19 | Treatment gates after targeted acquisition | M3/M4/M5 = 0/0/0; fertiliser × contaminant upper bound 3–4 studies (< 5) | `docs/V8_2_DATA_ACQUISITION_REPORT.md` |
| R20 | Environmental feature audit | 14 candidates, 11 rejected (leakage, duplication, no within-basin variation); E1/E2 not run | `docs/V8_2_ENVIRONMENTAL_FEATURES.md` |

R14–R18 go in a supplementary section on monitoring indicators (with supplementary figure S1 of the V8.1 plan and a
new S2: C0 vs C1 cell trends per block from `results/v8_2_tide/cell_trends_by_control.csv`).

## Methods additions
- 3.6 (revised) Descriptive Landsat monitoring: V7.5 pipeline; NOAA CO-OPS verified water level interpolated to scene
  time at the nearest gauge; five pre-registered tide controls and sensitivity bands (protocol commit `83e14e7`,
  committed before the comparison). Bootstrap over cells (2,000 resamples, seed 20261210), stated to under-cover.
- 3.7 Software verification (not scientific validation): case matrix over five demonstration cases
  (`results/v8_2_verification/case_matrix.csv`), per-file test suite, browser checks.

## Discussion additions
- A monitoring indicator can look informative (ρ ≈ 0.3 with observed edge loss) while being partly driven by
  acquisition conditions; pre-registering the control choice prevents choosing the most flattering version.
- Usable tooling for human verification (blind, randomised packages) is necessary before any habitat-label evaluation.

## Limitations added in V8.2
Gauges 19–49 km from the blocks; unvalidated MNDWI threshold; spatially dependent cells; water fraction is not marsh
loss and acquisition-time water levels are not a sea-level measure; no human labels yet (HQ-1.1); site-profile
attributes such as elevation and inundation are unavailable rather than proxied.

## Before submission (human actions, in addition to the V8.1 list)
1. Re-run `validation/v8_2_tide_controlled_monitoring.py extract` and `analyse` and confirm R14–R18.
2. Decide licence and public snapshot (`docs/V8_2_OWNER_ACTION_GUIDE.md` items 5–6).
3. Independent expert review (none obtained).
