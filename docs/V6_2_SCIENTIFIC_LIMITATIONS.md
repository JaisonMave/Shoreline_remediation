# V6.2 scientific limitations

Status: research release candidate, 9 December 2026. **Not an operational release.** Passing software tests are not
scientific validation. Read with [V6_2_RELEASE_REPORT.md](./V6_2_RELEASE_REPORT.md).

## 1. What is validated

| Model | Validated for | Evidence | Not validated for |
| --- | --- | --- | --- |
| `edge_loss_v1` (marsh-edge retreat) | Louisiana salt marsh affected by Deepwater Horizon, cell scale | P2 leave-one-basin-out: MAE 1.330 vs no change 1.501 m/yr, skill +0.114 (95% group bootstrap +0.084 to +0.145), 8,592 cells, 412 blocks, **3 basins** | Texas: worse than no change (MAE 2.129 vs 1.946, skill −0.094, −0.165 to −0.049). Grand Bay: better than no change on 11 units (MAE 0.751 vs 2.009), which is too few to establish transfer. Anywhere else, extrapolation |
| `pah_decline_v1` (soil PAH half-life) | Deepwater Horizon salt-marsh stations | Held-out, one spill | Any other spill or habitat. See F1 below |

All other models are experimental: HT-1.0 rev. 2, `pah_hgbr_l1_mono_v1`, `process_model_v3`, the D32 composer, the
vegetation curve, oil-excess and sand-beach persistence. V6.2 changed no registry state.

## 2. Limitations by area

**Habitat qualification (HQ-1.0, Session 2)**
- The ≥ 80% independently confirmed precision target is **not met**.
- Against NWI, the qualified category (P1) reaches 0.95 precision (Wilson 0.76–0.99, n = 20) against a 0.78 base rate,
  and is not shown to beat the V6.1 flag (+0.02, block bootstrap −0.07 to +0.12).
- The blind visual check (one AI labeller) gives P1 a precision of 0.40, which contradicts NWI.
- Non-US precision is not assessed: there is no authoritative reference.
- The map's habitat colours are a screening aid, not a confidence measure. Texas and Louisiana cells keep their
  original record labels; they were not rescored by HQ-1.0.

**Regional transfer (Session 3)**
- All V6.2 regional numbers are post-hoc, on outcomes already opened in V6.1.
- Effective sample sizes are small: about 126 effective cells in Texas, 10 site groups in Grand Bay, and 3 basins for
  Louisiana transfer.
- Texas 90% interval coverage is 0.766, under its nominal level.
- HT-1.0 rev. 2 figures on Louisiana held-out basins and on the Texas site term are in-sample and are labelled so.
- Texas Tier 2 (post-2018 imagery) is unspent and remains the only clean blind test for Texas.

**Treatment effects (Session 4)**
- **No treatment-effect estimate is supported.** The best cell has 1 independent study (2 after the owner's
  verification), against a pre-registered need of ≥ 5 for meta-analysis, ≥ 3 sites for hierarchical models, or a BACI
  design. No analysis was run.
- The Bay Jimmy plot data (Zengel 2015/2021) are one site and are shown descriptively only.
- The owner's literature verification (D11) is a blanket statement. It is not a row-level source check and not expert
  review.
- NOAA OR&R 42 is downloaded but not ingested; its figures are not georeferenced.
- The Remediation Advisor's "eligible" means the do-no-harm screen did not exclude the option. It does not mean the
  option is effective. Options are not ranked.

**Scenario Studio**
- Its outputs are hypothetical and conditional on user assumptions. Starter values are illustrative, not evidence.
- Sensitivity bands are scenario ranges, not prediction intervals.
- The default reference retreat rate is HT-1.0 rev. 2 (owner decision D9), an experimental model that failed its
  readiness gate. It is labelled experimental wherever it is used.
- Shoreline retreat, vegetation cover and contaminant concentration are not mechanistically coupled; the Phase C
  coupling gate failed in V6.

## 3. Known open defects (pre-existing; not introduced by V6.2)

| Id | Severity | Issue | Needs |
| --- | --- | --- | --- |
| F1 | High | `run_decision()` returns the `pah_decline_v1` half-life row as `state: validated, scope: in range` for any salt-marsh run, including generic scenarios outside DWH context | Owner decision D3 (changes `run_decision()` output) |
| F2 | Medium | The Studio quick view runs the Evidence Assessment pipeline on every render | Refactor (Session 6 backlog) |
| F6 | Medium | The `edge_loss_v1` model card and scorecard list only the Louisiana results. The Texas failure appears on the map card and in Evidence & Confidence, but not on the card | Card text update, with owner approval |
| F8 | Medium | `pah_hgbr_l1_mono_v1` uses latitude and longitude as features, so it interpolates within region only | Card limits text |
| F11 | Medium | External map-point habitat is weak, and HQ-1.0 did not fix this (see section 2) | New reference data (D1, D2) |
| F12–F16 | Low | Wording, duplicate helpers, unused UI code, "demo" naming | D7 and documentation |

## 4. Protected and closed tracks (unchanged)

The following stay closed:
- CWV-1.0 is NO-GO, pending custodian answers Q1–Q7.
- EVTHD and Refugio PAH are closed for fitting and scoring.
- GRIIDC data are held.
- Texas NAIP after 2018 is unspent.

V6.2 opened none of them. Every protected result path and frozen protocol is unchanged: `git status` on those paths
is clean, and the freeze hashes were re-verified.
