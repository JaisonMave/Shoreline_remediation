# Roadmap status (current: V8.3 research release, not operational; V8.2, V8.1, V8 conditional; V6.2, V6, V5.5 and historical V5 below)

## Platform V8.3 (branch `model_v8.1`, 10 December 2026)

Plan: [autonomous_v8_3/MASTER_PLAN.md](./autonomous_v8_3/MASTER_PLAN.md). Release: [V8_3_RELEASE_REPORT.md](./V8_3_RELEASE_REPORT.md).
Register: [autonomous_v8_3/TASK_REGISTER.csv](./autonomous_v8_3/TASK_REGISTER.csv). Experiments:
[autonomous_v8_3/EXPERIMENT_REGISTER.csv](./autonomous_v8_3/EXPERIMENT_REGISTER.csv). Scientific model enhancement across the physical,
chemical and biological pillars, with R² and RMSE as primary metrics. No candidate passed its pre-registered gates and no model
status changed. Next data: [V8_3_LIMITATIONS_AND_RESEARCH_GAPS.md](./V8_3_LIMITATIONS_AND_RESEARCH_GAPS.md).

## Platform V8.2 (branch `model_v8.1`, 10 December 2026)

Plan: [autonomous_v8_2/MASTER_PLAN.md](./autonomous_v8_2/MASTER_PLAN.md). Release: [V8_2_RELEASE_REPORT.md](./V8_2_RELEASE_REPORT.md).
Register: [autonomous_v8_2/TASK_REGISTER.csv](./autonomous_v8_2/TASK_REGISTER.csv). Owner actions:
[V8_2_OWNER_ACTION_GUIDE.md](./V8_2_OWNER_ACTION_GUIDE.md). Next: [V8_2_FUTURE_WORK.md](./V8_2_FUTURE_WORK.md).
All 20 work packages are delivered; the remaining blockers (B-01 to B-07) need people, data or owner decisions.

## Platform V8.1 (branch `model_v8.1`, 9–10 December 2026)

Release: [V8_1_RELEASE_REPORT.md](./V8_1_RELEASE_REPORT.md). Register: [autonomous_v8_1/TASK_REGISTER.csv](./autonomous_v8_1/TASK_REGISTER.csv).
All ten work packages are VERIFIED. Next steps need people or data: HQ-1.1 reviewers, a treatment-row reviewer, the
CWV custodian answers, new treated-vs-untreated data, an external PAH dataset, and an owner decision on the Texas
hold-out (blockers B-01 to B-07).

## Platform V8 (branch `model_v6.3`, autonomous V6.3–V8 programme, 9 December 2026)

Plan: [MASTER_PLAN_V6_3_TO_V8.md](./MASTER_PLAN_V6_3_TO_V8.md). Release: [V8_FINAL_RELEASE_REPORT.md](./V8_FINAL_RELEASE_REPORT.md).
Limits: [V8_SCIENTIFIC_LIMITATIONS.md](./V8_SCIENTIFIC_LIMITATIONS.md). Next: [V8_FUTURE_WORK.md](./V8_FUTURE_WORK.md).
Register: [autonomous/TASK_REGISTER.csv](./autonomous/TASK_REGISTER.csv).

| Milestone | Result |
| --- | --- |
| V6.3 foundation, habitat, features, evidence | Delivered; F1 and similar scope-label defects fixed (values unchanged); HQ-1.1 frozen, blocked on human labels |
| V6.4 endpoint benchmarks | Three preregistered experiments, all NO-GO; transfer and contaminant evaluation blocked on data/owner decision |
| V6.5 treatment response | Frozen gates re-applied: no treatment-effect estimate supported |
| V7.0 decision intelligence | Single engine verified; case tests; evidence filters; guarded multi-endpoint helpers (not wired) |
| V7.5 spatial and temporal | Batch applicability over 45,404 cells; priorities; descriptive Landsat pilot; same-quantity updating (not wired) |
| V8.0 integration | Consolidation without replacement; coupling NO-GO; end-to-end label consistency; final reports |

Registry: 2 validated and 9 experimental, unchanged. `run_decision()` values unchanged; labels stricter.


## Platform V6.2 (branch `model_v6.2`, Sessions 1–5 complete and release review done, 9 December 2026; uncommitted)

Ledger: [V6_2_HANDOFF.md](./V6_2_HANDOFF.md). Release: [V6_2_RELEASE_REPORT.md](./V6_2_RELEASE_REPORT.md). Limits:
[V6_2_SCIENTIFIC_LIMITATIONS.md](./V6_2_SCIENTIFIC_LIMITATIONS.md). Next: [V6_2_FUTURE_WORK.md](./V6_2_FUTURE_WORK.md).

| Session | Deliverable | Result |
| --- | --- | --- |
| 1 | Baseline audit (2000 passed, 3 skipped; 16 findings F1–F16) | Delivered |
| 2 | HQ-1.0 habitat qualification of external map points (frozen protocol) | Delivered; **80% precision target not met**; screening aid only |
| 3 | Regional retreat diagnostics and benchmark interface | Delivered; post-hoc; `edge_loss_v1` worse than no change in Texas; no model fitted |
| 4 | Treatment-response table, frozen feasibility protocol, evidence matrix | Delivered; **no treatment-effect estimate supported** |
| 5 | Four-area stakeholder dashboard | Delivered; presentation only; browser-checked at 1440 and 390 px |
| 6 | Release review | Verdict: GO for a research release candidate, subject to the full suite and acknowledgement of F1/D3; not operational |

Registry: 2 validated and 9 experimental, unchanged. `run_decision()` unchanged.


## Platform V6 (delivered on branch `model_v6`, Sessions 1–7 complete)

Plan: [CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md](./CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md); session ledger:
[V6_IMPLEMENTATION_HANDOFF.md](./V6_IMPLEMENTATION_HANDOFF.md); findings: [V6_ML_AND_PROCESS_FINDINGS.md](./V6_ML_AND_PROCESS_FINDINGS.md).

| Session | Deliverable | Result |
| --- | --- | --- |
| 1 | Unified **Map & Studio** page, `?page=studio` compatibility | Delivered (`77641f5`) |
| 2 | Provenance badges, identical-starter banner, curve-shape selector, workspace screening (exclusion/harm) annotations | Delivered (`77641f5`) |
| 3 | Bay Jimmy observation adapter, `OR&R 42` treatment-record schema and readiness matrix | Delivered (`7353a5d`) |
| 4 | `process_model_v3` erosion/burial/depth-operator ablations | Gate **FAIL**; experimental (`3ff8f41`) |
| 5 | Marsh-edge ML/GP benchmark (`ML-T1`) and beach diagnostic (`ML-T3`) | No promotion (`bdfefcf`) |
| 6 | Soil-PAH process + GP hybrid benchmark (`ML-T2`), `Models` page V6 tab | No promotion (`a4614d0`) |
| 7 | Three-outcome view (retreat, cover, concentration side by side, ledger, replayable exports); Phase C coupling check | Delivered; coupling gate **FAIL**, outcomes stay uncoupled |
| V6.1 | Pre-specified refinements: A class process geometry, B leave-one-training-basin-out stack, C class-bias-centred monotone boosting ([results](./V6_1_REFINEMENT_RESULTS.md)) | A and B fail gates. C passes gates (a)–(d) (soil PAH MAE 0.6834 vs 0.7635, 5/5 folds) and is registered as the **experimental** card `pah_hgbr_l1_mono_v1` only. The wider-band follow-up is in the backlog |
| UI (`80e09ac`) | Multi-point workspace editor UI removed from the dashboard | Scenario Studio shows only the click-anywhere quick view; the `scenario_studio` package, multi-point workspace contract and CLI replay are unchanged |
| Forecast policy (8 Dec 2026, owner decision) | Forecasts outside the training range are computed and labelled as extrapolations instead of declined | About 11,000 more mapped cells and typed places with entered inputs get an `edge_loss_v1` number, graded experimental with reasons; tiers and categories unchanged. Draft protocol [HT-1.0](./HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md) (not frozen) for a locally calibrated transfer model |
| HT-1.0 model (8 Dec 2026, development; **stopped at revision 2, not ready**, owner decision) | Shared-physics, locally calibrated edge-loss model `hier_transfer_v1` built; protocol tiered into development, calibration and frozen blind test ([draft](./HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md)) | Not registered or wired. Tier 0 Louisiana held-out basins: beats `edge_loss_v1` in all three. Tier 1 Texas 2012–2018 (opened data, diagnostic), revision 2 with a local structure weight: MAE 1.960 vs `edge_loss_v1` 2.129, still slightly worse than no change (1.946). Freeze readiness gate **not met**; owner decision: Tier 2 test data kept unspent, pass rule uses the median signed error. Revision 3 (wind-weighted fetch and pre-cutoff lidar elevation, new data) pre-registered and **not adopted** (1 of 3 basins; Tier 1 MAE 1.907 vs no change 1.893) |
| V6.1 comprehensive map (8 Dec 2026, owner request) | The map modes are merged into one comprehensive map: Louisiana, Texas, and derived points around six external study locations, one colour each: 288 WorldCover/Landsat points at first, 259 since the tidal-marsh rebuild. `edge_loss_v1` and HT-1.0 rev. 2 are shown side by side at every salt-marsh point with inputs. Scenario Studio can take its reference retreat rate from either model | Software delivery, not validation. Outside Louisiana every `edge_loss_v1` number is an extrapolation. HT-1.0 is registered as card only, experimental, readiness gate failed, outside `run_decision()`. Non-marsh points get no number |
| V6.1 map-point checks and MPX-1.0 (8 Dec 2026) | Habitat cross-checks (C-CAP, JRC GSW, blind visual sample), NAIP second trend, per-location habitat warnings, credits, Texas reasons, browser-checked UI fixes. MPX-1.0 external check pre-registered before scoring | Grand Bay: both models beat no change (weak evidence, 11 units); Guadalete, Wild Harbor, Ram Island not assessed. Non-US habitat mostly not marsh edge (1/18 visual). No registry or scope change |
| V6.1 tidal-marsh rebuild of the map points (8 Dec 2026, owner request) | The external map points are rebuilt so that marsh means the global tidal-marsh map 2020 covers at least half of the cell's land. This rule was declared before the values were seen. The map now has 259 points, 146 of them marsh (`data/external/map_points_v6_1_tm/`). The first build is kept as the record. The habitat check, the second NAIP trend and the blind visual check were repeated for the rebuilt points | Data-quality result, not validation. C-CAP confirms Grand Bay 59/60, Ram Island 8/16 and Wild Harbor 5/11. The visual check confirms 14 of 39 marsh-edge points. The rebuild did not improve habitat reliability: only Grand Bay is largely confirmed, and the other five locations are unreliable. MPX-1.0 is unaffected. There is no registry, scope or `run_decision()` change |
| V6.1 Models page (8 Dec 2026, owner request) | New "Models at a glance" tab: per-model training data, test design, held-out error against the simplest baseline, % gain with 90% interval, coverage, verdict and source, with charts | Presentation only: built from frozen results and cards. 2 validated, 7 of 14 results beat their baseline, gain proven for 5 of 11. No status change |
| External V1–V3 (`4c13d75`) | Frozen-protocol external open-data runs ([index](../reports/EXTERNAL_OPEN_DATA_VALIDATION_INDEX.md)) | TXY-3.0 Texas marsh: `edge_loss_v1` **worse than no change** (2012–2018 MAE 2.129 vs 1.946 m/yr, skill −0.094, 90% CI −0.149 to −0.057). CHEM-3.0: one EVTHD station, non-inferential; EVTHD stays closed. GRIIDC held. No status change |

`run_decision()` is unchanged, and no V6 ML/GP or `process_model_v3` model feeds Scenario Studio or the decision report. `models/registry.json` was unchanged through Session 7. V6.1 added one experimental card (blocked from promotion by an unpassed independent-spill gate), giving 2 validated and 8 experimental entries.

## Delivered upgrade: Scenario Studio (Stages S1–S8.2 on `model_v5_5`, through `f4a65dc`)

Direction and agent instructions updated and committed. S1 (workspace contract `shoreline-scenario-workspace/1`),
S2 (multi-point retreat calculation), S3 (Scenario Studio page), S4 (optional evidence and deliberate adoption), S5
(hypothetical vegetation-cover and soil-concentration scenarios), S6 (one-input-at-a-time sensitivity, compatible
comparisons, opt-in weighted summaries, HTML report and analysis replay), S7 (command-line replay, run-folder
contract, verification against browser downloads, consolidated journey) and S8–S8.2 (quick view: click any map point,
habitat-level screening plus three hypothetical trajectories with recovery-shaped curves, up to 3 treatment comparisons,
assumption-range bands, shareable links and HTML summary from editable illustrative starter assumptions `quick-starter/2`)
are **delivered, committed, tested and browser-checked** at 1440 and 390 px.
Scenario Studio is **delivered software, not an operationally validated forecast release**.
See the [Scenario Studio roadmap](./SCENARIO_STUDIO_ROADMAP.md) and [Scenario Studio handoff](./SCENARIO_STUDIO_HANDOFF.md).
The V5.5 functionality and scientific limits below remain the implemented baseline.


## Current status: V5.5 (27 November 2026, branch `model_v5_5`)

Next actions and blockers for every open item are in the
[V5.5 upgrade handoff](./V5_5_UPGRADE_HANDOFF.md#open-task-register). Numbers come from the committed `results/`
artifacts named below. "Implemented and tested" is a software statement; scientific validation is stated separately.

| Track | Software | Scientific status | Source |
| --- | --- | --- | --- |
| Bay Jimmy what-if scenarios (retreat, cover, soil tPAH) and JSON replay (R5-R10) | Implemented and tested; real-browser checks at 1440 and 390 px in R10 | Conditional on user assumptions. No independent forecast validation; R9 found no endpoint able to advance a statistical challenger | `docs/REMEDIATION_SCENARIOS_HANDOFF.md`, `docs/REMEDIATION_MODEL_VALIDATION.md` |
| International study locations and IV-1 | Implemented and tested (map explorer and case panels) | Exploratory: Ram Island only. The Bay Jimmy rate overpredicted by 1.027 m; the other outcomes abstain | `docs/INTERNATIONAL_VALIDATION_PROTOCOL.md`, `results/intl_validation/` |
| IV-2 Massachusetts mapped shorelines | Benchmark script tested | Exploratory. Persistence was never beaten; Wild Harbor rate error +24.2 m | `results/intl_validation_iv2/` |
| IV-2.1 matched 1-4-year check | Qualification script tested | No comparable interval exists; nothing scored | `results/intl_validation_iv2_1/` |
| GB-1.0 Grand Bay GPS edge | Benchmark script tested; protocol frozen and matched | Descriptive. 11 sites and 996 identical-set pairs; site-balanced MAE 4.45 (persistence), 2.42 (Bay Jimmy rate) and 3.90 m (local). The ranking is offset-sensitive; this is not validation of `edge_loss_v1`, oiling or treatment effects | `results/grand_bay_gps/summary.txt`, `docs/GRAND_BAY_GPS_RESULTS.md` |
| Guadalete qualification and GV-1.0 | Scripts tested; protocol frozen and matched | Descriptive, one unoiled estuary. Pooled MAE 0.26 (persistence) vs 6.30 m (Bay Jimmy rate) over 5 pairs; dates are year-only | `results/guadalete_gv/summary.txt`, `docs/GUADALETE_GV_1_0_RESULTS.md` |
| CWV-1.0 Mississippi/Alabama field transects | Protocol frozen (raw-byte SHA-256, unchanged) | **Blocked before outcome access** (Stage 4 matrix, 27 Nov): 9 metadata prerequisites unresolved and none failed; local archive store absent; refined metadata-only request unsent | `docs/CWV_QUALIFICATION_MATRIX.md` |
| Chemistry transfer (EVTHD, Refugio) for `pah_decline_v1` | Qualification scripts tested | **Closed**: neither source is eligible. Nothing read, fitted or scored | `results/evthd_qualification/`, `results/refugio_qualification/` |
| Hashing policy and Windows reproducibility | Implemented and tested (V5.5 upgrade Stage 1) | Software integrity only | `docs/HASH_POLICY.md` |
| Benchmark evidence in the dashboard (GB-1.0, GV-1.0) | Implemented and tested (upgrade Stage 3): research benchmark panels in Explore study locations; real-browser check in Stage 5 (Chromium, 1440 and 390 px) | Presents stored evidence only; no forecast, screening or recommendation change (recommendation and evidence payloads identical to the frozen baseline) | `src/shoreline_remediation/benchmark_evidence.py`, `docs/V5_5_UPGRADE_HANDOFF.md` |

**Model registry:** unchanged. `edge_loss_v1` and `pah_decline_v1` are validated within Deepwater Horizon scope only;
everything else stays experimental or gated. No V5.5 benchmark has an agreed operational tolerance.

**Tests:** `python -m pytest -q tests --tb=line` (Windows PowerShell, 27 Nov 2026): 1,278 passed, 0 failed, 2 skipped. Stage 5 browser journey verified in Chromium at 1440 and 390 px. Decision reports match the frozen baseline except for three added version-block provenance fields; recommendation and evidence payloads are identical.
The skips are the NOAA PDF-transcription checks (no `pdftotext`).

The remainder is the historical V5 snapshot and is not a current V5.5 milestone
list.

This was the status view for branch `model_v4` after the V5 work. It supersedes older summary rows in `docs/ROADMAP.md` that say Track F is not started. The detailed milestone history and decision register (D1-D40) remain in `docs/ROADMAP.md`; evidence and numbers are in `docs/FINDINGS_V4.md` (sections 34-42) and `docs/FINDINGS_V5.md` (sections 43-51). "Implemented" does not mean "validated", "human-reviewed" or "released".

## Track F (carried forward from the F11 checkpoint)

| Item | Current status | Evidence / remaining gate |
| --- | --- | --- |
| F0 Scope (D30) | Documented; beach rows updated by D36/D39 | Validated, experimental, rules/literature-only and out-of-scope tiers in `docs/F0_F1_SCOPE_AND_DECISIONS.md`. Keep claims within those tiers. |
| F1 Decisions (D14-D21, D30-D31) | Implemented/documented; owner review remains | Parked P1-P5, variable-definition and dashboard reviews remain Jaison's. D23-D24 remain Proposed / AI-PROPOSED. |
| F2 Knowledge tables | Implemented; equivalence check passed in V4 | V5 changed rule 160 on purpose (hot high-pressure washing on permeable mixed sediment: eligible to conditional); nothing else in the frozen oracle changed. |
| F3 Interface and registry | Implemented; promotion limits apply | Edge-loss v1 and PAH decline v1 validated within stated scope; composer, vegetation, mangrove, process, oil-excess option, interval option and beach persistence are experimental or gated. The D20 promotion check is a presence check and is not a validation. |
| F4 Common schema | Implemented; reconciliation passed | 38/38 checks. Raw Galeta data not loaded. |
| F5 Process model | Gate failed; illustrative only | Calibrated held-out error 0.775 versus empirical 0.750. Outside the decision path. |
| F6 Treatment records | Awaiting usable data / owner action | No public segment-level DWH treatment records. OR&R 42 digitisation is the only route and is not started. |
| F7 Second spill | Awaiting data | No qualifying spill. Exxon Valdez lingering-oil data are downloaded, not analysed. |
| F8 Literature pooling | Completed with limited conclusions | Original two-study rule restored (D34): 0 benefit, 0 harm, 9 no clear difference, 24 no evidence. Rows carry the owner's attestation (D33). |
| F9 Decision pipeline | Implemented; conservative | Habitat-aware (ESI), NOAA ratings, `evidence_state` (D35). Not a claim of operational effectiveness. |
| F10 Adaptive monitoring | Within-period check passes; temporal update fails | Unchanged in V5. |
| F11 Integrated validation | Rerun in V5; review/sign-off outstanding | Agreement 2 of 6 (v4: 2 of 6) against 5 of 6 always-active; method allowed 320 of 400 (v4: 264) with allow-everything 400 of 400. No reviewer responses collected. |
| F12 Release v4.0 | Not released | Requires Jaison's review and sign-off, final test run, release decision. |

## V5 (14 Nov 2026)

| Item | Current status | Evidence / remaining gate |
| --- | --- | --- |
| Gate 0.1 out-of-sample oil excess (D37) | FAILED; non-default option, experimental | MAE not below no-excess baseline in Barataria (1.036 vs 1.011) or Breton (1.743 vs 1.570). FINDINGS_V5 44. |
| Gate 0.2 per-class intervals (D38) | FAILED; non-default option, experimental | 3 of 12 coverage groups outside 80-97%; Breton Winkler 11.28 vs 11.20. FINDINGS_V5 45. |
| F8 rule and B023 fix (D34) | Completed | No verdict changed by the B023 fix. FINDINGS_V5 46. |
| Insufficient-evidence state (D35) | Completed | Field `evidence_state`; class letters unchanged. |
| ESI habitat table and NOAA screening (D36) | Under validation | Scope approved; A-D mapping Proposed; transcription and beach notes need owner spot-check. FINDINGS_V5 47. |
| Sand-beach persistence (D39) | Gates B-1 and B-2 FAILED; baseline packaged, experimental | Pooled integrated Brier 0.284 model vs 0.216 baseline. FINDINGS_V5 48. |
| Literature and data obtained | Acquisition done; not analysed | OR&R 42, OSAT-2/3 and paywalled papers not obtained. FINDINGS_V5 49. |
| Dashboard (D40) | Under validation | Script-tested; no browser check; pydeck map not built. FINDINGS_V5 50. |
| Integration (registry, beach model, dashboard) | In progress | FINDINGS_V5 51. |
| Owner attestation of literature rows (D33) | Recorded | His statement, not an independent check. |

## V5.1 (15 Nov 2026 onward)

| Item | Current status | Evidence / remaining gate |
| --- | --- | --- |
| Session 1: one decision pathway | Implemented and tested | Legacy model call removed from the production site view; static import test. `docs/V5_1_IMPLEMENTATION.md`. |
| Session 1: recommendation categories and abstention (D41) | Implemented and tested; Proposed | Owner to accept the category rules and the sixth label. |
| Session 1: registry governance and stricter promotion | Implemented and tested | Validated set unchanged (`edge_loss_v1`, `pah_decline_v1`). |
| Session 1: validation figures reconciled | Documented | `docs/V5_1_VALIDATION.md`; no replay metric shows skill (unresolved). |
| Session 1: NOAA transcription check | Software check done (126/126) | Human review and D36 mapping still Proposed. |
| Session 2: premium dashboard foundation | Planned | Start point in `docs/V5_1_HANDOFF.md`. |
| Session 3: decision experience, evidence explorer, report, release | Planned | |

## Claim boundaries

- **Validated scope is unchanged:** heavily oiled northern Gulf salt-marsh edge loss within Deepwater Horizon (held out by Louisiana basin) and DWH soil PAH-sum decline (held out by station). Both are within one spill.
- **Beaches are rules and literature only**, with one experimental reference: the sand-beach persistence curve by starting oiling category (baseline; the model failed both gates). It describes persistence of visible oil under the response as carried out. It is not natural recovery and cannot rank treatments. Mixed sand and gravel, and gravel, have rules and literature only.
- **Wording corrected in V5 because the v4 wording overstated:**
  - The edge-loss card said held-out intervals "covered 89%". That figure belongs to P2 model M2's inner interval, not the deployed interval. The deployed interval's pooled 0.900 is true by construction (calibrated in sample); by basin and oiling class it covers 76-99%. Both are now stated on the card.
  - The edge-loss "validated" model has no oiling term; the oil term in the composer is experimental and did not beat no excess (gate 0.1).
  - The mangrove card's per-outcome "verdict: validated" is an outcome-level grade from one site, not a model state (model state: experimental).
  - The PAH card's "validated" means the PAH sum falls in soil; the PAH/hopane ratio does not fall, so degradation is not shown.
  - Planting is labelled observational, one site, not randomised.
  - Hot-water washing "harm" verdicts came from a post-run rule change (F8b) and are withdrawn; the caution now rests on sourced NOAA habitat ratings.
  - The literature table was described as accepted by Jaison with an empty `checked_by`; it now carries his attestation (D33).
- AI-proposed rows are not expert elicitation. Heavy-cell composer bias is not fixed. F11 agreement with responders and the "method allowed" rate are not performance measures.
- One spill supplies the evidence. Louisiana basin hold-out is within-spill generalisation, not independent-spill validation.
- External marsh transfer tests (IV-2 Massachusetts, GV-1.0 Guadalete, TXY-3.0 Texas) do not show `edge_loss_v1` skill outside the DWH Louisiana basins; TXY-3.0 is worse than assuming no change ([index](../reports/EXTERNAL_OPEN_DATA_VALIDATION_INDEX.md)).
- Costs, other contaminants, offshore response and broad ecosystem generalisation are out of scope.

## Not done or open

No browser check of the dashboard; OR&R 42, OSAT-2/3 and the paywalled papers not obtained; NOAA rating transcription and beach literature notes need the owner's spot-check; pydeck satellite map not built; no second spill; no treatment records per segment; no expert review. Exxon Valdez lingering-oil data are downloaded but not analysed.

## Close-out sequence

1. Jaison reviews the dashboard, the spot-check list and the decisions awaiting him (`docs/HANDOFF.md`).
2. Obtain genuine expert feedback; if unavailable, state that explicitly.
3. Resolve gates only through a pre-specified plan and new evidence. Do not weaken gates after the fact.
4. Run `python -m pytest tests` (327 tests, all passing on 14 Nov 2026 with Python 3.13) and the reproduction checks in the target environment; record outputs.
5. Release only after explicit owner sign-off.
