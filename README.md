# Shoreline Remediation Decision Support

## Platform V8.3: scientific model enhancement (branch `model_v8.1`, 10 December 2026, not operational)

Start here: [docs/V8_3_RELEASE_REPORT.md](docs/V8_3_RELEASE_REPORT.md). Model comparison:
[docs/V8_3_MODEL_COMPARISON.md](docs/V8_3_MODEL_COMPARISON.md).

- **Validation engine:** held-out R² (1 − SSE/SST, negative values kept) and RMSE are the primary metrics. It has group
  bootstraps and prediction-level exports under `results/v8_3_validation/`.
- **Physical:** wave-exposure and shoreline-geometry predictors raise held-out retreat R² from 0.084 to 0.132
  (leave-one-basin-out). The candidate fails the pre-registered bias gate and is not promoted.
- **Chemical:** PAH change-scale R² of about 0.33 (environment-dependent decay, HGBR) is mostly regression to the mean
  of the first sample: R² is about 0 on later intervals. Two-pool kinetics are not identifiable.
- **Biological:** no recovery curve beats the training mean across studies with confidence (best study-weighted R²
  0.08).
- **Couplings and treatment effects:** none passes held-out validation, and none is identifiable from current data.
- **Fixes:** bugs B1–B12 from the V8.2 review are fixed.
- **Dashboard:** a *Model validation (V8.3)* view shows held-out results, labelled by protocol.

The validated models are unchanged (`edge_loss_v1`, `pah_decline_v1`, DWH scope only).

## Platform V8.2: usability, workflows and verification readiness (branch `model_v8.1`, 10 December 2026, not operational)

Start here: [docs/V8_2_RELEASE_REPORT.md](docs/V8_2_RELEASE_REPORT.md). Users: [docs/V8_2_USER_GUIDE.md](docs/V8_2_USER_GUIDE.md).

- Guided assessment steps, a sectioned *Research layers* tab with map filters and a coordinate lookup (proximity is
  never applicability), and WCAG contrast checks.
- *Several sites (compare)* map mode: CSV import, saved groups, site profiles with explicit missingness, batch export
  (no ranking, missing is not low risk).
- Advisor: option profile (harm, prerequisites, evidence), research monitoring checklist, and an assessment record ZIP
  (HTML/JSON/CSV, reformatting the same run).
- *Model performance* tab: metrics read from committed artifacts with their sources.
- Tide-controlled Landsat indicator (pre-registered E-V82-11a) shown next to the original; observation updating checks
  support, date, matrix and depth.
- Reviewer packages for HQ-1.1 and the treatment rows (awaiting human reviewers), deployment guide and public-snapshot
  manifest (no deployment, no licence chosen).

The validated models are unchanged (`edge_loss_v1`, `pah_decline_v1`, DWH scope only).

## Platform V8.1: validation readiness and research deployment (branch `model_v8.1`, 10 December 2026, not operational)

Start here: [docs/V8_1_RELEASE_REPORT.md](docs/V8_1_RELEASE_REPORT.md).

- Stricter scope labels: the PAH class box; at Grand Bay only the class-specific PAH half-lives became
  extrapolations (the pooled decline stays in scope with an unknown oiling class; see `docs/V8_3_ERRATA.md`).
- Human-review apps: `apps/hq11_annotation_app.py` and `apps/treatment_review_app.py`.
- A *Research layers* tab under Evidence & Confidence.
- Readiness reports and deployment notes.

The validated models are unchanged (`edge_loss_v1`, `pah_decline_v1`, DWH scope only).

## Platform V8: research release, conditional (branch `model_v6.3`, 9 December 2026, not operational)

Start here: [docs/V8_FINAL_RELEASE_REPORT.md](docs/V8_FINAL_RELEASE_REPORT.md) (verdict, capability classes, V6.2 → V8
comparison), [docs/V8_STAKEHOLDER_SUMMARY.md](docs/V8_STAKEHOLDER_SUMMARY.md),
[docs/V8_SCIENTIFIC_LIMITATIONS.md](docs/V8_SCIENTIFIC_LIMITATIONS.md) and the programme state in
[docs/autonomous/HANDOFF.md](docs/autonomous/HANDOFF.md).

- **Validated scope is unchanged:** `edge_loss_v1` (three Louisiana basins) and `pah_decline_v1` (Deepwater Horizon
  marsh soil). No model was promoted; the registry is still 2 validated and 9 experimental.
- **Stricter labels, same numbers:** PAH, vegetation, mangrove and beach rows that claimed to be in range outside
  their models' places are now labelled extrapolations. Every model answers "does it apply here?" with a reason
  (`applicability.py`).
- **Negative results kept:** hierarchical/oiling retreat models, vegetation curve families, a two-pool PAH model and
  endpoint coupling all failed preregistered gates. No treatment-effect estimate is supported.
- **Regional view:** applicability and data-gap priorities for all 45,404 mapped Louisiana cells. A descriptive
  Landsat 2014–2024 monitoring pilot is included; it is not validation of any model.

## Platform V6.2: research release candidate (branch `model_v6.2`, 9 December 2026, uncommitted, not operational)

Start here: [docs/V6_2_RELEASE_REPORT.md](docs/V6_2_RELEASE_REPORT.md) (verdict and V6.1 → V6.2 comparison),
[docs/V6_2_SCIENTIFIC_LIMITATIONS.md](docs/V6_2_SCIENTIFIC_LIMITATIONS.md), [docs/V6_2_FUTURE_WORK.md](docs/V6_2_FUTURE_WORK.md)
and the session ledger [docs/V6_2_HANDOFF.md](docs/V6_2_HANDOFF.md).

- **Dashboard:** four areas: Overview, Explore Shorelines (map and Scenario Studio), Remediation Advisor (Evidence
  Assessment) and Evidence & Confidence (models, evidence, research page). All old `?page=` links still work.
- **Validated scope is unchanged:** `edge_loss_v1` and `pah_decline_v1`, within Deepwater Horizon only. No model was
  promoted and no registry state changed.
- **Habitat qualification (HQ-1.0):** every external map point has a category and its reasons. The 80% precision
  target was not met, so habitat colours are a screening aid.
- **Regional benchmark (post-hoc):** against no change, `edge_loss_v1` has skill +0.114 on held-out Louisiana basins,
  −0.094 in Texas (worse than no change), and +0.626 at Grand Bay on 11 units, too few to show transfer. This is not
  validation of transfer.
- **Treatment evidence:** a harmonised treatment-response table (1,824 rows) and a frozen feasibility protocol. **No
  treatment-effect estimate is supported**: there are too few independent studies and sites.
- **Tests:** the last full suite (Session 4) gave 2,101 passed and 3 skipped; the release review ran priority sets
  only. Software tests are not model validation.

## Platform V6: unified map, three outcomes, process model v3 & ML benchmarks (delivered on branch `model_v6`)

Plan: [docs/CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md](docs/CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md); session ledger:
[docs/V6_IMPLEMENTATION_HANDOFF.md](docs/V6_IMPLEMENTATION_HANDOFF.md); findings:
[docs/V6_ML_AND_PROCESS_FINDINGS.md](docs/V6_ML_AND_PROCESS_FINDINGS.md). Sessions 1–7 are delivered and committed on
`model_v6` (software delivery, not an operationally validated forecast release).

- **Software (Sessions 1–3, 7):** `Map` and `Scenario Studio` are one **Map & Studio** page (`?page=studio` links still
  work) with provenance badges, an identical-starter banner and Evidence Assessment screening annotations (exclusions and
  harm) on workspace interventions; a Bay Jimmy (Zengel 2015/2022) observation adapter and an `OR&R 42` paired
  treatment-record schema with a data-readiness matrix; and, in Session 7, a **three-outcome view**: configure points,
  habitat, horizon and one named intervention (optional technique code) once and see shoreline retreat (m), total
  vegetation cover (%) and soil contaminant concentration (stated analyte, matrix, depth, basis and unit) side by side, with
  an assumption-provenance and screening ledger and HTML/CSV/JSON exports that the command line replays and verifies.
  Each outcome is calculated independently: a missing, non-applicable or out-of-domain outcome never blocks or fills in
  another ([three outcomes](docs/SCENARIO_STUDIO_WORKSPACE.md#three-outcomes-side-by-side-v6-session-7)). The multi-point
  workspace editor UI was later removed; the three-outcome view stays in the click-anywhere quick view (see below).
- **Science (Sessions 4–7), all diagnostic:** `process_model_v3` physical-loss ablations, the marsh-edge and soil-PAH
  ML/Gaussian-process benchmarks and the Phase C cross-endpoint coupling check **all failed their pre-specified gates**.
  No model was promoted, `models/registry.json` and `run_decision()` are unchanged, and no V6 ML/GP or `process_model_v3`
  model feeds Scenario Studio or the decision report. The three outcomes therefore stay **uncoupled**.
- **V6.1 refinements (pre-specified, diagnostic):**
  - **A**, class-specific process geometry: reduces the moderate-class bottleneck but fails gate (a).
  - **B**, leave-one-training-basin-out stack: supports its hypothesis but fails the interval gates.
  - **C**, class-bias-centred monotone boosting `HGBR_L1_Mono_ClassMean`: passes gates (a)–(d). Soil PAH MAE is 0.6834 against 0.7635, better in 5/5 folds, with heavy bias +0.0251 and moderate bias −0.0004.
  - By owner decision C is registered only as the **experimental** card `pah_hgbr_l1_mono_v1`.
    - It has an unpassed independent-spill gate that blocks promotion, and the validated count stays at 2.
    - It is not wired into `run_decision()` or Scenario Studio.
  - The shared wider-band process follow-up is deferred to the backlog.
  - Details: [docs/V6_1_REFINEMENT_RESULTS.md](docs/V6_1_REFINEMENT_RESULTS.md).
- **V6.1 comprehensive map (8 Dec 2026, owner request, branch `model_v6.1`):** the former *Mapped Louisiana marsh* and
  *Study & benchmark locations* modes are one **Comprehensive map**. It shows each location in its own colour:
  - the three Louisiana basins;
  - the 350 Texas TXY cells;
  - 259 derived shoreline points around Grand Bay, Guadalete, Ram Island, Wild Harbor, Ile Grande and Taean. Since the
    tidal-marsh rebuild (8 Dec 2026), a point is marsh when the global tidal-marsh map 2020 covers at least half of its
    cell's land. Land and water come from ESA WorldCover 2021, and the trend comes from Landsat 8. The first
    WorldCover-only build (288 points) is kept as the record.

  Every salt-marsh edge point with valid inputs shows **`edge_loss_v1` and HT-1.0 rev. 2 side by side** with the no-change
  reference. Outside Louisiana, `edge_loss_v1` is an extrapolation and HT-1.0 is a development model that is not ready.
  Other habitats show no number. Scenario Studio can take the reference retreat rate from either model (badge
  *Derived*, with a citation to the model card). Data: [data/external/map_points_v6_1_tm/SOURCE.md](data/external/map_points_v6_1_tm/SOURCE.md).
- **V6.1 map-point checks (8 Dec 2026):**
  - **Habitat check of the rebuilt points:** NOAA C-CAP and a blind visual sample (AI interpretation, not expert review)
    were used. The tidal-marsh map no longer counts, because it now defines the points.
    - C-CAP confirms Grand Bay 59/60, Ram Island 8/16 and Wild Harbor 5/11.
    - The visual sample confirms 14 of 39 marsh-edge points, against 15 of 38 for the first build.
    - The rebuild did not make the points look more like marsh edges.
    - Grand Bay is **Habitat largely confirmed**. The other five locations carry a **Habitat unreliable here**
      warning.
  - **External check:** MPX-1.0 was pre-registered before scoring. At Grand Bay both models beat no change (weak
    evidence, 11 units); the other locations were not assessed. No model's status changed.
  - Details: [docs/MAP_POINT_EXTERNAL_CHECK_RESULTS.md](docs/MAP_POINT_EXTERNAL_CHECK_RESULTS.md).
- **Models page, "Models at a glance" (8 Dec 2026):** one place for every model worked on so far. For each model it
  shows:
  - what the model predicts and its method;
  - the data used to train it and how it was tested;
  - its held-out error against its simplest baseline, and the gain as % lower error with a 90% interval;
  - its 90% range coverage, its verdict and its source file.

  The tab also has charts, a sortable table and a CSV download. It is built from the frozen results and model cards
  only, and changes no status: 2 models are validated within scope, and the gain is proven for 5 of 11 results that
  report an interval.

## Delivered workflow: Scenario Studio (Stages S1–S8.2 on `model_v5_5`)

Click-anywhere hypothetical shoreline scenarios are delivered on `model_v5_5`, with optional evidence and a separate
retained Evidence Assessment mode. They do not require observational datasets. This is delivered software, not expanded
model validation, and not an operationally validated release. Scenario Studio is the **Any shoreline point (Scenario
Studio)** mode of the **Map & Studio** page since V6 Session 1 (`?page=studio` and its shareable `qlat`/`qlon`/`qshore`
links still open it directly).

**Quick view (S8-S8.2), the only Scenario Studio UI:** click anywhere on the map (or type a coordinate), choose the
shoreline type, and see the Evidence Assessment's habitat-level screening next to three hypothetical trajectories at that
point (shoreline retreat, vegetation cover where the shore is vegetated, soil contaminant concentration). Curves are
recovery-shaped by default, with up to three named treatment comparisons against the no-intervention reference, screening
annotations, one-at-a-time assumption-range bands and drivers, editable starter assumptions, a **Three outcomes side by
side** view, a shareable point link, and HTML/JSON/CSV downloads. The trajectories start from a labelled set of
illustrative starter assumptions (`quick-starter/2`, not measurements); the screening is not location-specific, and
nothing in the trajectories feeds it. These are hypothetical arithmetic, not recovery forecasts or chemical fate models.

**Workspace editor UI removed (2026-12-04, `model_v6`):** the multi-point "Workspace editor (multi-point, advanced)" view,
its hand-off buttons from the quick view and from study locations, and its panels were removed from the dashboard to keep
Scenario Studio around the click-anywhere quick view. The pure-Python `src/shoreline_remediation/scenario_studio/`
package is unchanged: its workspace and analysis schemas, programmatic use and command-line replay still work
(`python -m src.shoreline_remediation.scenario_studio run --input <analysis export> --output <new folder> --reference
<downloads>`). [docs/SCENARIO_STUDIO_WORKSPACE.md](docs/SCENARIO_STUDIO_WORKSPACE.md) describes the package and the
historical editor UI.
See the [Scenario Studio roadmap](docs/SCENARIO_STUDIO_ROADMAP.md) and
[Scenario Studio handoff](docs/SCENARIO_STUDIO_HANDOFF.md).


The implemented V5.5 baseline is an evidence-led prototype for screening oil-spill shoreline response options. It combines SCAT/shoreline inputs, feasibility rules, field and literature evidence, and scoped prediction components. It is a research prototype—not an operational response recommendation system.

## Status at V5.5 (27 Nov 2026, branch `model_v5_5`; historical)

- **Continue from:** [docs/V5_5_UPGRADE_HANDOFF.md](docs/V5_5_UPGRADE_HANDOFF.md) (stage table and open-task register),
  then [docs/ROADMAP_STATUS.md](docs/ROADMAP_STATUS.md).
- **Implemented and tested software:**
  - the Bay Jimmy assessment with replayable what-if scenarios (retreat, vegetation cover, soil tPAH);
  - the international study-location explorer;
  - the external benchmark scripts IV-1, IV-2, IV-2.1, GB-1.0 and GV-1.0;
  - the hashing policy ([docs/HASH_POLICY.md](docs/HASH_POLICY.md)).
- **Validated scope is unchanged:** `edge_loss_v1` and `pah_decline_v1`, within Deepwater Horizon only.
  - The external benchmarks are descriptive or exploratory.
  - None has an agreed operational tolerance, and none promoted a model.
  - Persistence was not beaten at Wild Harbor or Guadalete.
  - At Grand Bay the frozen Bay Jimmy rate had the lowest site-balanced error, but that ranking is sensitive to survey
    offsets and is not validation of `edge_loss_v1`.
- **Blocked:**
  - CWV-1.0 metadata qualification, before any outcome access ([matrix](docs/CWV_QUALIFICATION_MATRIX.md));
  - field-record requests for the Massachusetts marshes (drafted, unsent);
  - human verification of the NOAA rating transcription;
  - expert review (no responses collected).
- **Closed:** the Alaska/Refugio chemistry-transfer track. Neither source can test `pah_decline_v1`.
- **Tests:** 1,278 passed, 0 failed, 2 skipped (PowerShell, 27 Nov 2026).
- **Report provenance:** each report states its source commit and whether relevant files had uncommitted changes
  (clean, modified or unknown). A clean status alone does not make a report reproducible.
- **Browser:** the stakeholder journey was checked in Chromium at 1440 and 390 px (V5.5 upgrade Stage 5).
  This is software verification, not scientific validation and not an operational release. Software checks are not model validation.

## Start here

On the scenario branch, select **Use Bay Jimmy**, run the assessment, and open **Explore future scenarios**
below the historical trajectories. Choose **Manual removal** in the technique selector to see its historical field
comparison with natural recovery for total vegetation cover, soil tPAH and cumulative retreat. These are dated plot
measurements with n and 90% intervals, not forecasts. Other techniques show their screening status and the evidence they
lack. Below that, adjust the end date and the assumed retreat rate, optionally change the rate on a second date, and download the scenario inputs or resulting series. The curve describes the nine untreated Bay Jimmy plots under the selected assumptions. For techniques that screening allows (manual removal and passive sorbents in the Bay Jimmy case), you can then add a **User-defined what-if**: an intervention period and a signed change from the natural-recovery retreat rate. It is drawn beside natural recovery and labelled as your assumption, not a measured effect. The downloaded what-if JSON is a replayable scenario: `python -m src.shoreline_remediation.projections run --scenario <file> --output <new folder>` re-runs the assessment, re-screens the technique and recomputes both curves from the inputs (docs/REMEDIATION_SCENARIOS_HANDOFF.md, Session R5). Switch **Future outcome** to **Vegetation cover** for the same kind of what-if on total cover: the natural-recovery scenario holds cover at the last untreated survey (September 2016, 70.0%, 5 plots) and a user-entered, temporary peak change rises to its peak and returns to zero; its JSON download replays the same way (Session R6). **Soil tPAH** works the same way: it starts from the last untreated measurement (September 2012, 112 mg/kg, nine plots, 0-10 cm cores), holds it or applies a user-assumed half-life (zero long-term background), and applies a user-entered one-time percentage reduction in soil concentration on an intervention date (Session R7). The long-term endpoint has no independent forecast validation.

**International study locations (platform V5.5, branch `model_v5_5`, 25 Nov 2026):** on the Map page, switch to **Explore study locations** for a world view of
Bay Jimmy and three external spill cases:
- Bouchard B-120 at Ram Island, Massachusetts (2003).
- Amoco Cadiz at Île Grande, Brittany (1978).
- Hebei Spirit on the Taean coast, Korea (2007).

Choose a marker or a name in the list to open the case panel. It shows the spill, the recorded cleanup and the source of each
location, and for each outcome its evidence status, its reason, the record that is missing and a JSON/CSV export. The
external points are approximate study areas, not stations.

Only the Ram Island stake survey could be scored, as an **exploratory** comparison with no agreed acceptance criterion:
- The Bay Jimmy retreat rate does not transfer. Applied unchanged, it overpredicted Ram Island retreat by 1.027 m over the
  evaluated interval (April to October 2006). A local refit is a separate exploratory comparison, and no model was promoted.
- The other external outcomes abstain with documented gaps.

**External retreat benchmark (IV-2, 25 Nov 2026):** the frozen Bay Jimmy retreat rate was tested at a fifth
location, Wild Harbor (West Falmouth, MA, barge *Florida* spill of 1969), and at three B-120 marshes. The test used public USGS
shoreline-change transects, which are a proxy shoreline with about ±5 m survey uncertainty, not field stakes.
- **Coverage:** IV-2 evaluated 5 intervals at 4 Massachusetts marshes. Three B-120 intervals span the 2003 spill and one
  precedes it.
- **Wild Harbor** (two mapped marsh transects; the interval begins about 25 years after the 1969 spill): over 1994-2009 the
  rate forecast 31.7 m of retreat against 7.5 m observed, an error of +24.2 m. Assuming no further retreat was off by −7.5 m.
- **Three spill-spanning B-120 intervals:** the rate's error was +33 to +39 m.
- **Persistence was never beaten.**
  - A locally fitted rate, using 3-5 surveys back to 1845, reduced absolute error by 0.2 m at Wild Harbor.
  - The ±5 m map precision alone cannot show whether so small a difference is detectable.
- **No model was promoted.** See [protocol IV-2](docs/EXTERNAL_RETREAT_PROTOCOL.md) and reproduce with
  `python -m validation.external_retreat_benchmark`.

**Matched 1-4-year check (IV-2.1, 25 Nov 2026):** no comparable interval exists in the public Massachusetts
record for these marshes, so nothing new was scored.
- The "2018 update" shoreline is a lidar elevation contour surveyed Nov 2013 to Dec 2014, at least 4.7 years after 2009 and a
  different feature from the 2009 vegetated edge.
- The "2021 update" 2018 shoreline does not reach these marshes.
- Run `python -m validation.external_retreat_qualification`. Unsent field-data requests are in
  [docs/EXTERNAL_RETREAT_DATA_REQUESTS.md](docs/EXTERNAL_RETREAT_DATA_REQUESTS.md).

**Regional location expansion (qualification, 25 Nov 2026):** Mississippi and Alabama Coastal Wetland Vegetation sites are a
candidate for same-spill geographic transfer, not independent-spill validation. A separate
[field-transect protocol](docs/CWV_FIELD_TRANSECT_PROTOCOL.md) was frozen before outcome access. **Qualification is blocked:**
the edge schema, cross-season joins, exact dates, reference continuity and disturbance histories remain unverified. Local
exploration was authorized; redistribution terms remain unresolved. Five alternative datasets were screened, but none is
qualified under CWV-1.0. No new model was fitted, scored or promoted. See the
[candidate screen and handoff](docs/REGIONAL_EXPANSION_HANDOFF.md).

**Grand Bay GB-1.0 (Mississippi, scored once 25 Nov 2026):** a descriptive regional test of mapped marsh-edge retreat using
GBNERR RTK-GPS vegetation-water boundary lines.
- **Coverage:** 11 sites, 155 transects and 26 survey dates; 1,096 site-level comparison pairs, 996 of them in the set that
  allows all three rules.
- **Site-balanced MAE, identical set:**
  - persistence: 4.45 m;
  - frozen Bay Jimmy rate: 2.42 m;
  - local cutoff rate: 3.90 m.
- **Interpretation:**
  - Metrics weight each site equally; repeated transects and intervals are not counted as independent site
    replications. The 11 sites lie within one reserve and are spatially correlated.
  - The ranking is sensitive to survey offsets and the uncertainty convention.
  - Oiling is not established by the source.
  - This is descriptive mapped-edge agreement, not validation of the Bay Jimmy rule, `edge_loss_v1`, an oiling effect,
    a treatment effect or operational performance.
- See [docs/GRAND_BAY_GPS_RESULTS.md](docs/GRAND_BAY_GPS_RESULTS.md); reproduce with
  `python -m validation.grand_bay_gps_benchmark`.

**Guadalete GV-1.0 (Cadiz Bay, Spain, scored once 26 Nov 2026):** a descriptive geographic test at one unoiled estuary.
It used the outer edge of published low/medium-marsh habitat polygons.
- **Pooled MAE over five year pairs (2008-2022):**
  - persistence: 0.26 m;
  - frozen Bay Jimmy rate: 6.30 m.
- **Limits:**
  - Map dates are year-only. Under every combined date assignment, the rate was never closer than persistence.
  - Positional uncertainty is unpublished for several map years.
  - Edges reused between map editions limit physical interpretation.
- See [docs/GUADALETE_GV_1_0_RESULTS.md](docs/GUADALETE_GV_1_0_RESULTS.md).

**Dashboard:** on the Map page, **Explore study locations** now also lists Grand Bay (GB-1.0) and Guadalete (GV-1.0) as
research benchmark locations. Each panel shows the main finding first, then methods, counts, uncertainty and provenance, and
offers derived-summary JSON/CSV downloads. They are evidence only: no site record, screening run or forecast.

**Chemistry-transfer track (closed 25 Nov 2026):** metadata-only audits of the Exxon Valdez EVTHD and Refugio DIVER chemistry
found no eligible external test of `pah_decline_v1`. No concentration was read, fitted or scored. See
[docs/EVTHD_PAH_QUALIFICATION.md](docs/EVTHD_PAH_QUALIFICATION.md) and
[docs/REFUGIO_PAH_QUALIFICATION.md](docs/REFUGIO_PAH_QUALIFICATION.md).

See [the handoff](docs/INTERNATIONAL_VALIDATION_HANDOFF.md), [the protocol and results](docs/INTERNATIONAL_VALIDATION_PROTOCOL.md)
and `data/external/intl_cases/SOURCE.md`. Reproduce with `python -m validation.intl_independence_audit` and
`python -m validation.intl_benchmark`.

Add `--figures` to a version-2 replay to save the dashboard PNG and SVG alongside the CSV. To reproduce the historical comparison of manual removal with natural recovery, run `python -m validation.remediation_benchmark`. The [validation protocol and results](docs/REMEDIATION_MODEL_VALIDATION.md) give the error in each outcome's own units and identify the independent data needed for a treatment forecast.

**Dashboard history (V5.4, 17 Nov 2026, branch `model_v5_1`; still the base of the current Assessment view):** map-first assessment with continuous experimental recovery trajectories. Start with
[`docs/V5_4_RECOVERY_VIEW.md`](docs/V5_4_RECOVERY_VIEW.md) (continuous trajectory equations, sources, recovery-plot fixes and scientific limits) and
[`docs/V5_4_PLOT_FIRST_HANDOFF.md`](docs/V5_4_PLOT_FIRST_HANDOFF.md) (assessment and treatment comparisons).
The older recovery-view and synthetic-demonstration sections are no longer displayed; their source helpers remain for reproducibility.
The retained **Continuous trajectories: experimental fits and conditional scenarios** section shows Bay Jimmy marsh-edge retreat fits,
logistic total-cover fits and conditional PAH decay, with observed survey points and uncertainty. Manual cover borrows the untreated rate;
all PAH scenarios borrow a class-wide rate with different sampling depth and analytes. These are one-site research curves, not validated
site forecasts or treatment-effect estimates, and do not change screening, comparisons or reports.
For architecture/governance history see [`docs/V5_1_HANDOFF.md`](docs/V5_1_HANDOFF.md); for interpretation of validation results see
[`docs/V5_1_VALIDATION.md`](docs/V5_1_VALIDATION.md).

Historical (V5, 14 Nov 2026, branch `model_v4`): [`docs/FINDINGS_V5.md`](docs/FINDINGS_V5.md) (plain summary at the top; four gated tests, three failed or experimental) and [`docs/HANDOFF.md`](docs/HANDOFF.md) (how to restore the work and what to do next).

For continuation or review, read these in order:

1. [`docs/V5_5_UPGRADE_HANDOFF.md`](docs/V5_5_UPGRADE_HANDOFF.md) — current stage, open tasks, next actions and blockers.
2. [`docs/ROADMAP_STATUS.md`](docs/ROADMAP_STATUS.md) — current status by track; supersedes older summary rows in the historical roadmap.
3. [`docs/REGIONAL_EXPANSION_HANDOFF.md`](docs/REGIONAL_EXPANSION_HANDOFF.md) and [`docs/INTERNATIONAL_VALIDATION_HANDOFF.md`](docs/INTERNATIONAL_VALIDATION_HANDOFF.md) — detailed V5.5 benchmark records.
4. [`docs/TRACK_F_BRIEF.md`](docs/TRACK_F_BRIEF.md) — concise AI-agent continuation instructions and guardrails.
5. [`docs/FINDINGS_V4.md`](docs/FINDINGS_V4.md) and [`docs/FINDINGS_V5.md`](docs/FINDINGS_V5.md) — historical evidence and results (sections 34–51).
6. [`docs/HANDOFF.md`](docs/HANDOFF.md) — historical V5 state and owner actions.
7. [`docs/ROADMAP.md`](docs/ROADMAP.md) — historical roadmap and decision register; retain historical entries.
8. [`CHANGELOG.md`](CHANGELOG.md) and [`docs/WRAP_UP.md`](docs/WRAP_UP.md) — change trail and documentation close-out.

## Current scope and limitations

The validated numerical scope is limited to heavily oiled northern Gulf salt-marsh edge loss (held out by Louisiana basin) and DWH soil PAH-sum decline, within the documented scopes. Other habitats are screening/literature-only or experimental. The process model failed its held-out comparison gate and stays illustrative, outside the decision path. The experimental scenario composer still fails its heavy-cell bias gate after D32 scaling.

F11 historical replay agreed with active versus natural recovery in 2 of 6 cases, compared with 5 of 6 for an always-active baseline. The older legacy replay's 5 of 6 is that same always-active baseline (the legacy model chose an active method in every case), so neither figure shows skill; see `docs/V5_1_VALIDATION.md`. The sample is small and the disagreements need human review. Ten expert-review reports are prepared, but no expert responses have been collected. There is no qualifying second spill for whole-spill validation and no usable public segment-level DWH cleanup-treatment record. The three international cases (`docs/INTERNATIONAL_VALIDATION_PROTOCOL.md`) do not change this:
- Ram Island supports one exploratory retreat comparison only.
- Amoco Cadiz recovery windows are already training data.
- Hebei Spirit station records are not public. Do not claim cross-spill transfer, expert endorsement, operational readiness, or a v4.0 release.

See [`docs/F0_F1_SCOPE_AND_DECISIONS.md`](docs/F0_F1_SCOPE_AND_DECISIONS.md), [`models/registry.json`](models/registry.json), and [`docs/ROADMAP_STATUS.md`](docs/ROADMAP_STATUS.md) for precise scope and status.

## Run the application

Windows launcher:

```text
run_shoreline_dashboard.bat
```

Or in PowerShell:

```powershell
py -3.11 -m pip install -r requirements.txt
py -3.11 -m streamlit run src\shoreline_remediation\dashboard.py
```

From another shell, use the equivalent `python` command. The primary dashboard includes a site-evidence view; treat experimental predictions and screening results according to their displayed scope and evidence labels.

## Tests and analysis dependencies

```bash
python -m pip install -r requirements-analysis.txt
python -m pytest tests
```

The historical full-suite record was 371 passing tests on 15 Nov 2026 with Python 3.11.15 (327 on 14 Nov with Python 3.13 before V5.1).
Current recovery-change acceptance: 107 passing tests across recovery trajectories, recovery view, comparison, V5.4 results and decision board.
Current full suite (27 Nov 2026, Windows PowerShell, `python -m pytest -q tests --tb=line`): 1,278 passed, 0 failed,
2 skipped. The earlier CRLF-hash failures are resolved by [docs/HASH_POLICY.md](docs/HASH_POLICY.md); no recorded digest
was changed. The 2 skips are the NOAA PDF-transcription checks, which need `pdftotext`. With Git Bash's xpdf
`pdftotext` they run and fail on layout parsing (first recorded in R10), so the transcription remains unverified.
Passing tests are software checks, not model validation.
Some validation checks require local, git-ignored DIVER/SCAT data; consult `docs/DATA_ACQUISITION.md` and the relevant plan first.

## Repository map

- `data/`: input, external, knowledge, schema and demo data; see provenance files and catalogue.
- `docs/`: analysis plans, findings, decisions, roadmap, handoff and protocols.
- `models/`: model cards and registry states.
- `results/`: preserved outputs, including `results/f11_validation/`.
- `scripts/`: acquisition and build helpers.
- `src/shoreline_remediation/`: Python package and Streamlit dashboard.
- `tests/`: focused and integration tests.
- `validation/`: reproducible analysis and validation modules.

## Reproducible work principles

Plan before analysis; define a baseline and gate; hold out whole units; label assumptions and evidence provenance; preserve failed/null results; source numbers from result files; update findings, roadmap status, changelog and handoff together. See [`docs/workflow.md`](docs/workflow.md) and [`docs/TRACK_F_BRIEF.md`](docs/TRACK_F_BRIEF.md).
