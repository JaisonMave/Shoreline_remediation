# HQ-1.1 habitat qualification protocol (V6.3 WP 6.3-2 / 6.3-3) — FROZEN

Frozen before any HQ-1.1 label exists. Digest: `results/v6_3_hq11/protocol_freeze.txt`. Changes after freezing are
recorded as dated deviations and may only tighten gates.

## 1. Question
Can a habitat rule or simple classifier identify 100 m cells whose centre lies on a **vegetated marsh–open tidal water
interface** (`EDGE`, annotation guide §3) with independently supported precision ≥ 0.80, acceptable recall and
retained coverage, better than the V6.1 flag?

## 2. Candidates (all fixed now)
| Id | Candidate | Fitted on |
| --- | --- | --- |
| C0 | V6.1 marsh flag (P0), as deployed | nothing |
| C1 | HQ-1.0 frozen rules (digest `fd133efb…`), `qualified` | nothing (frozen) |
| C2 | Interpretable rule set: C1 with `SEASONAL_WATER` removed and `ISOLATED_WATER` kept (motivated by the HQ-1.0 failure review) | nothing |
| C3 | L2-regularised logistic regression on the 12 pre-declared features below; C chosen by grouped CV on development blocks | development |
| C4 | Decision tree, depth ≤ 3, min leaf 10, on the same features | development |
Features (from `habitat_evidence.csv` builder): `gtm_share_land`, `wc_wetland`, `wc_water_share`, `wc_built`,
`wc_crop`, `water_open_connected_share`, `water_small_isolated_share`, `jrc_seasonal_share`, `s2_ndvi_land_median`,
`s2_ndvi_amplitude`, `s2_intertidal_share`, `marsh_water_contact_px`. Missing features → the candidate abstains
(`insufficient_data`), which counts against coverage.
Thresholds of C3/C4 are set on the calibration set to the smallest score with calibration precision ≥ 0.85, then frozen.

## 3. Points and split (fresh; none from HQ-1.0)
- Sample: cells drawn at random (seed 20261209) from Global Tidal Marsh 2020 candidate cells at the six HQ-1.0
  locations plus Louisiana (Barataria) and Texas (Galveston, imagery ≤ 2018 only — the post-2018 Texas hold-out stays
  unspent), stratified by location, **excluding every 2 km block used in HQ-1.0** (`results/v6_2_habitat_eval/split.csv`).
- Target: 400 cells; 2 km spatial blocks assigned to development 40%, calibration 20%, evaluation 40%, per location.
- Evaluation labels are human labels (annotation guide §4). NWI and C-CAP labels are secondary references for US cells
  only; OSM is presence-only screening.

## 4. Metrics
Precision, recall, coverage (share of cells not `insufficient_data`), F1, with Wilson 95% intervals and 2 km-block
bootstrap 95% intervals (2,000 resamples, seed 20261209); results by location; kappa between labellers; base rate.
Candidates are compared on identical cells; differences by paired block bootstrap.

## 5. Gates (fixed now)
| Gate | Rule |
| --- | --- |
| G1 precision | Evaluation precision ≥ 0.80 **and** Wilson 95% lower bound ≥ 0.70 |
| G1-demonstrated | Wilson 95% lower bound ≥ 0.80 (needed to call the target "demonstrated") |
| G2 recall | Recall ≥ 0.50 |
| G3 coverage | Coverage ≥ 0.60 |
| G4 over chance | Precision − base rate ≥ 0.10 with block-bootstrap lower bound > 0 |
| G5 vs C0 | Paired block-bootstrap 95% interval of precision difference vs C0 excludes 0 to claim an improvement |
| G6 reference quality | Labeller kappa ≥ 0.60; otherwise the evaluation is reported as inconclusive |
A candidate passing G1–G4 and G6 may be proposed as the map habitat screen; adoption needs owner approval.
Non-US precision is reported separately and is not pooled with US precision.

## 6. Readiness and blocker
Executable by agents now: sampling, feature extraction for new cells, development/calibration fitting with
**non-evaluation** reference labels. Not executable: the evaluation, which needs two human labellers (BLOCKERS B-01).
If labels never arrive, HQ-1.1 ends as BLOCKED_EXTERNAL with candidates frozen and unevaluated.
