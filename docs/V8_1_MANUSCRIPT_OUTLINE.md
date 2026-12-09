# V8.1 W81-10: manuscript outline

Agent draft for the owner and human co-authors. It is not peer review. Every number below is copied from the
committed file named beside it; authors must re-check each one. This outline makes no treatment-effect claim and no
claim of operational readiness. It builds on `docs/V8_RESEARCH_PUBLICATION_READINESS.md` (the candidate list) and
applies the V8.1 corrections (`docs/V8_1_RELEASE_AUDIT.md`).

## Working title

*Knowing where a model applies: validated forecasts, labelled extrapolation and abstention for oiled salt-marsh
recovery after Deepwater Horizon*

Article type: research article (methods plus results). Possible target: an environmental-modelling or marine-pollution
journal; the authors choose.

## Central claim (bounded)

Two simple models, a marsh-edge retreat model and a soil-PAH decline model, beat no-skill baselines on held-out data
inside the Deepwater Horizon (DWH) scope. Every more complex alternative tested under pre-specified gates failed. A
transparent applicability layer (validated / experimental / extrapolation / abstain) shows where these models may and
may not be used. The paper does **not** claim:

- that any treatment improves recovery;
- that models transfer beyond DWH Louisiana;
- operational readiness.

## Structure

1. **Introduction.** Decision support after oil spills; risk of over-generalised forecasts; aim: validated skill plus
   explicit scope and abstention.
2. **Data.**
   - NAIP and Landsat edge-loss cells (Louisiana, 3 basins).
   - DIVER DWH marsh-soil PAH stations.
   - SCAT oiling classes.
   - Vegetation recovery studies.
   - Treatment evidence package (audit only).
   - Licences in §Data availability.
3. **Methods.**
   - 3.1 `edge_loss_v1`: exposure predictors, leave-one-basin-out.
   - 3.2 `pah_decline_v1`: first-order decline by oiling class, whole-station CV, 90% intervals.
   - 3.3 Pre-specified gates and the alternative models tested (ML-T1, ML-T2, F5 v3, Phase C, E-V64-2a/4a/5a).
     These were post-hoc preregistrations, and must be stated as such.
   - 3.4 Applicability rules, including the V8.1 class-specific PAH station box and the requirement that a mapped
     cell must be confirmed.
   - 3.5 Treatment-evidence independence audit (frozen M1–M5).
   - 3.6 Descriptive Landsat monitoring with a tide-stage check.
4. **Results.** The inventory below.
5. **Discussion.**
   - Value of negative results.
   - Why bounding boxes are necessary but not sufficient.
   - Independence collapse in treatment evidence.
   - What data would change the conclusions (Texas hold-out, external PAH, multi-site controlled treatments).
6. **Limitations.** The section below.
7. **Data and code availability.** The section below.

## Results inventory (numbers to be re-checked by authors)

| # | Result | Value | Source file |
| --- | --- | --- | --- |
| R1 | `edge_loss_v1` held-out basins vs no predictor | MAE 1.296 vs 1.416 m/yr | `docs/V8_MODEL_VALIDATION_REPORT.md`; model card `models/p5_edge_loss_v1.json` |
| R2 | `pah_decline_v1` held-out stations vs no change | ln-MAE 0.592 vs 0.631; difference −0.039 [−0.066, −0.010]; 90% coverage 0.89 | same; `models/pah_decline_v1.json` |
| R3 | Hierarchical / oiling-term retreat (E-V64-2a) | MIX_RI 1.305, OLS_OIL 1.309 vs 1.296: NO-GO | `docs/V8_MODEL_VALIDATION_REPORT.md` |
| R4 | Two-pool PAH (E-V64-4a) | 0.772 vs 0.766; diff +0.006 [−0.005, +0.018]: NO-GO | same |
| R5 | Vegetation curves (E-V64-5a) | No family beats a constant; heavy oiling: all worse | same |
| R6 | ML benchmarks | ML-T1 best Spline_GAM_L1 1.242 m/yr but interval gates failed. ML-T2 best HGBR_L1_Mono 0.676 vs 0.764 but heavy-bias gate failed | same; `docs/V6_ML_AND_PROCESS_FINDINGS.md` |
| R7 | Process model v3, coupling | F5 v3 0.7925 vs 0.7635 FAIL; Phase C FAIL | same |
| R8 | Regional applicability, edge loss (45,404 cells) | 12,696 validated / 11,051 extrapolation / 21,657 abstain | `results/v8_1_dashboard/summary.json` |
| R9 | Regional applicability, PAH, V8.1 rules | 31,501 validated / 7,819 extrapolation / 6,084 abstain. Previously 38,953 / 367 / 6,084, so 7,452 cells moved | `results/v8_1_audit/pah_class_scope_impact.json` |
| R10 | Grand Bay (Mississippi) PAH scope | Extrapolation: all classed stations lie west of −88.82; Grand Bay is outside every class box (V8 finding 6 corrected) | `docs/V8_1_RELEASE_AUDIT.md` A2 |
| R11 | Treatment evidence independence | 1,824 rows → 1 study/site/spill per salt-marsh cell; M3 = 0, M4 = 0. V8.1 search: new leads, no cell reaches M3/M4 | `docs/V8_SCIENTIFIC_FINDINGS.md` #2; `docs/V8_1_TREATMENT_DATA_SEARCH.md` |
| R12 | Landsat pilot (descriptive) | 534 cells, 5,725 cell-years; Spearman ρ 0.27 with 2010s edge loss | `results/v7_5_monitoring/summary.json` |
| R13 | Tide stage at image time | +1.3 to +2.0 cm/yr in 5 of 6 blocks (p ≤ 0.01). Indicator not tide-controlled | `results/v8_1_dashboard/tide_stage_by_block.csv` |

R12 and R13 belong in a supplementary section or a separate note: they are descriptive, and the tide finding weakens
the indicator.

## Figure plan

| Fig | Content | Data | Status |
| --- | --- | --- | --- |
| 1 | Study area: Louisiana basins, DWH PAH stations by SCAT class with their class boxes, Grand Bay marker | `data/demo/p5_sites.csv`, DIVER stations, `applicability.PAH_CLASS_STATION_BOX` | To draw |
| 2 | Held-out skill vs baseline for both validated models, with intervals | R1, R2 | To draw |
| 3 | Forest plot of every pre-specified alternative vs its baseline, gate line marked | R3–R7 | To draw |
| 4 | Applicability map (validated / extrapolation / abstain) for both models | `results/v8_1_dashboard/block_layers.csv` | Exists in dashboard (screenshot `docs/v8_1_screenshots/`); needs a publication version |
| 5 | Treatment-evidence funnel: rows → studies → independent programmes → gate cells | R11 | To draw |
| S1 | Tide stage at Landsat scene time by year, per block | `results/v8_1_dashboard/scene_tide_stage.csv` | To draw |

## Limitations (to state prominently)

- The validated scope is DWH Louisiana only. Texas transfer failed (TXY-3.0), and the Texas post-2018 hold-out is unspent.
- PAH validation is 0–2 cm marsh soil, PAH sum, about 1–3.6 years, DWH only. No independent external PAH dataset was
  available (`docs/V8_1_PAH_INDEPENDENT_VALIDATION_READINESS.md`).
- The bounding-box scope rules are necessary but not sufficient. Nearest same-class station distances reach 55 km.
  No distance threshold was pre-specified.
- The V6.4 experiments are post-hoc preregistrations on outcome data that had already been opened.
- Treatment evidence is below the frozen gates. No treatment-effect claim is possible. The 318-row package has not been
  verified by a human.
- HQ-1.1 habitat labels do not exist yet (human reviewers are needed).
- Agent analysis is not independent scientific review.

## Data and code availability (draft)

- Code: this repository, branch `model_v8.1`. Licence to be chosen by the owner (see `docs/V8_1_RESEARCH_DEPLOYMENT.md` §2).
- Derived results: `results/` with SHA256SUMS files. Reproduction notes are in `docs/V8_REPRODUCIBILITY_REPORT.md`.
- Source data are public:
  - NOAA DIVER (DWH NRDA) and SCAT;
  - NOAA CO-OPS;
  - USDA NAIP and USGS Landsat (via Microsoft Planetary Computer);
  - ESA WorldCover (CC BY 4.0);
  - Global Tidal Marshes 2020 (Zenodo; check the terms).
- Published supplements (for example Zengel et al.) are cited with their own terms. Third-party PDFs held in the
  repository are not redistributed with the paper.

## Before submission (human actions)

1. Human co-authors re-derive R1–R13 from the scripts.
2. Decide whether to spend the Texas hold-out first (owner authorisation needed). If not, report it as unspent.
3. Verify licences, and remove third-party PDFs from any public release.
4. Obtain independent expert review. None has been obtained so far.
