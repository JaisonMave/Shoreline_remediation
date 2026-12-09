# V6.2 Master Plan: Geospatial Quality, Regional Reliability, Treatment-Response Evidence and Stakeholder Usability

Branch: `model_v6.2`, created from the verified `model_v6.1` baseline (`d8d4ccc`) on 9 December 2026.
Ledger: [V6_2_HANDOFF.md](./V6_2_HANDOFF.md). Baseline: [V6_2_BASELINE_AUDIT.md](./V6_2_BASELINE_AUDIT.md).
Inventory: [V6_2_DATA_AND_MODEL_INVENTORY.md](./V6_2_DATA_AND_MODEL_INVENTORY.md).
Governance: [CLAUDE.md](../CLAUDE.md). Delivered baselines: [V6_IMPLEMENTATION_HANDOFF.md](./V6_IMPLEMENTATION_HANDOFF.md),
[V6_1_REFINEMENT_RESULTS.md](./V6_1_REFINEMENT_RESULTS.md).

## 1. Mission

V6.2 makes what the platform already shows more trustworthy. It does not add model families. Four priorities:

1. **Geospatial data quality.** Every mapped point has traceable provenance, a checked habitat and edge definition, and
   a visible quality flag.
2. **Regional model reliability.** For every model and region, the platform states how the model did against the
   simplest local alternative on held-out data, and labels every number consistently.
3. **Treatment-response evidence.** Paired treatment evidence is ingested, structured and shown descriptively, with
   `untreated` kept distinct from `treatment_unknown`. Nothing is promoted to an effect model without independent data.
4. **Stakeholder usability.** Refinements, not redesign: consistent labels, fewer contradictions, and working controls
   verified in a real browser.

## 2. Invariants (apply to every session)

- **No new ML models or model families.** Regional work re-reads frozen results, recomputes the simple baselines
  already defined by the protocols, and fixes labels.
- **No model promotion.** Registry states change only by recorded owner decision after the CLAUDE.md promotion criteria
  are met. No task in this plan meets them.
- **`run_decision()` is unchanged** unless the owner separately authorises a named change. Task 3.3(b) is the only
  candidate, and it is gated on that authorisation.
- **Frozen artifacts are read-only:** `results/projection_baseline/`, `results/f5_process/`, `results/p2_basin_holdout/`,
  `results/pah_decline/`, `results/v5_p0/`, `results/v5_beach/`, `results/intl_validation*/`, `results/grand_bay_gps/`,
  `results/guadalete_gv/`, `results/evthd_qualification/`, `results/refugio_qualification/`, `results/txy_edge_v*/`,
  `results/external_*/`, `models/process_model_v2.json`, and every frozen protocol and freeze record. V6.2 writes go to
  new versioned paths (`results/v6_2_*/`, `docs/V6_2_*.md`).
- **Texas Tier 2 stays unspent.** No NAIP of the TXY footprint after 2018 is requested, downloaded or opened. Spending
  it needs a new owner decision, a frozen protocol and a freeze record (`docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md`).
- **Closed tracks stay closed:** CWV-1.0 NO-GO, EVTHD and Refugio closed, GRIIDC held.
- **No synthetic observations.** Synthetic or illustrative values are never shown as measurements.
- **Protocols come before outcomes.** Any new scored comparison is pre-registered, and its freeze record is written
  before any outcome is read. Outcome files are opened only through a script that verifies the freeze first.
- **No commit or push without explicit owner authorisation in that session.**

## 3. Session overview

| # | Session | Main output | Depends on | Owner decisions needed before start |
| --- | --- | --- | --- | --- |
| 1 | Baseline audit | The four V6.2 documents; test baseline | — | — (complete) |
| 2 | Geospatial data quality | `results/v6_2_geoqc/`, provenance completion, map quality flags | 1 | D1, D2 (map-point inventory and restriction) |
| 3 | Regional modelling and validation | Region × model reliability matrix; consistent scope labels; HT-1.0 governance text | 1, 2 (flags) | D3 (PAH-row fix in `run_decision()`), D4 (baseline display), D9 (Studio default) |
| 4 | Treatment-response evidence | OR&R 42 ingestion (if obtained); readiness matrix v2; descriptive Bay Jimmy view | 1 | D5 (OR&R 42 source), D6 (custodian requests) |
| 5 | Dashboard refinement | Label/flag display, contradiction fixes, browser-checked journeys | 2, 3, 4 | D7 (dead-code removal) |
| 6 | Integration and release | Full regression, docs reconciliation, release notes, PR when authorised | 2–5 | D8 (merge target, PR) |

Sessions 2 and 4 are independent of each other and can run in either order. Session 3 uses the Session 2 quality flags
but can start its read-only matrix (task 3.1) without them.

### Owner decision register

| Id | Decision | Options | Needed by |
| --- | --- | --- | --- |
| D1 | External map-point inventory | Keep the tidal-marsh rebuild (`map_points_v6_1_tm`, current) or revert to the first build | Session 2 |
| D2 | External map scope | Restrict to habitat-confirmed locations (today Grand Bay only), or keep all six with warnings | Session 2 |
| D3 | PAH reference-row scope label | Authorise a named change to `decision_pipeline._reference_rows` so a PAH row outside DWH context is labelled an extrapolation, or keep it as is and document | Session 3 |
| D4 | Local baselines beside model forecasts | Show no-change and local-trend references beside `edge_loss_v1` and HT-1.0 outside DWH scope, or keep them on the Models page only | Session 3 |
| D5 | NOAA OR&R 42 | Owner obtains the PDF and zone layer, or the task stays blocked | Session 4 |
| D6 | Custodian requests | Send CWV-1.0 Q1–Q7 and Massachusetts marsh metadata requests | Session 4 |
| D7 | Unused UI code | Remove `ui_map.render_map`, `ui_map.coordinate_check`, `ui_intl_cases.render_world_map` / `render_explorer` and `atlas_points.EXT_PATH_WORLDCOVER`, or keep them | Session 5 |
| D8 | Release | Merge target (`model_v6.1` or a release branch), PR, tag | Session 6 |
| D9 | Studio default reference retreat rate | Keep HT-1.0 rev. 2 (not ready; ties no change in Texas) as the quick-view default, or default to an explicit user assumption / no change with HT-1.0 and `edge_loss_v1` offered as labelled options | Session 3 |
| — | Not on the V6.2 path | Spending Texas Tier 2; resuming HT-1.0; Grand Bay scope note; MPX-1.1 scoring | Separate decisions; see 3.5 |

## 4. Session 1: Baseline audit (complete on 9 December 2026)

| Task | Output | Status |
| --- | --- | --- |
| 1.1 Repository state, branch safety, `model_v6.2` creation | Branch `model_v6.2` at `d8d4ccc` | Done |
| 1.2 Full test baseline | Baseline audit, section 2 | Done |
| 1.3 Inventory of models, datasets, protocols, pipelines, UI | [Inventory](./V6_2_DATA_AND_MODEL_INVENTORY.md) | Done |
| 1.4 Execution-pathway trace (seven pathways) | Baseline audit, section 3 | Done |
| 1.5 Documented-vs-actual inconsistencies | Baseline audit, section 4 | Done |
| 1.6 Protected datasets, frozen protocols, hold-outs, prohibited access | Baseline audit, section 5 | Done |
| 1.7 Reusable functions | Baseline audit, section 6 | Done |

## 5. Session 2: Geospatial data quality

Goal: every mapped point and every geospatial input has traceable provenance, a checked definition and a visible
quality flag. No model is refitted and no forecast changes.

### 2.1 Provenance completion for `data/external/`

- **Inputs:** the six folders without `SOURCE.md` (`landsat_barataria`, `naip_edge`, `p1`, `p2`, `scat_dwh`,
  `zengel2015`); `crms` (copied README only); folders without `SHA256SUMS.txt`; `data/meta/catalogue.csv`.
- **Reuse:** `scripts/build_catalogue.py`; `integrity.file_sha256` and `integrity.sha256_bytes`; `docs/HASH_POLICY.md`
  (`raw-bytes` vs `portable-text-v1`); the `SOURCE.md` layout used in `data/external/map_points_v6_1_tm/`.
- **Outputs:** a `SOURCE.md` per folder giving source, licence, retrieval date, producing script and derived/observed
  status; `SHA256SUMS.txt` where missing; regenerated catalogue and `docs/DATA_CATALOGUE.md`.
- **Acceptance:** every `data/external/*` folder has `SOURCE.md`; every committed data file has a digest in a
  `SHA256SUMS.txt` or the catalogue; a new test verifies the digests under the hash policy on any checkout; no data file
  content changes (`git diff --stat data/` shows only added `.md` and `.txt` files).
- **Depends on:** Session 1.
- **Risks:** CRLF/LF digest drift (use the hash policy; `txy_marsh_v2` is CRLF by `.gitattributes`); a provenance claim
  written from memory instead of from the producing script.
- **Blockers:** none. Licence text for third-party sets may need owner confirmation; record "unconfirmed" if unknown.

### 2.2 Raw-data reproducibility manifest

- **Inputs:** every script and validation runner that reads `data/raw/` (Git-ignored, absent from a clean checkout).
- **Reuse:** the inventory's geospatial pipeline table; `SOURCE.md` files; the STAC queries already in
  `scripts/build_map_points.py`, `scripts/naip_edge_extract.py` and `scripts/landsat_edge_fraction.py`.
- **Outputs:** `docs/V6_2_RAW_DATA_MANIFEST.md`, one row per raw input: retrieval method, query, expected digest if one
  was recorded, producing and consuming scripts, and whether a fresh clone can replay it.
- **Acceptance:** every `data/raw/` reference in `scripts/`, `validation/` and `src/` appears in the manifest; the
  Texas Tier 2 imagery is listed as **prohibited** with its rule, and no query for it is written out.
- **Depends on:** 2.1.
- **Risks:** someone running a re-acquisition command that reaches Tier 2. Mitigation: the manifest gives Texas NAIP
  year bounds explicitly (≤ 2018).
- **Blockers:** none (documentation; no download).

### 2.3 Point-layer geometry and definition QC

- **Inputs:** the three map layers from `atlas_points.load_points`: Louisiana NAIP cells (`data/demo/p5_sites.csv`),
  Texas TXY cells (`data/external/txy_marsh_v2/prefeatures.csv` plus opened `rate_2018`), and external points
  (`data/external/map_points_v6_1_tm/points_inputs.csv`).
- **Reuse:** `atlas_points.load_points`, `point_by_id`, `nearest_point`; `point_forecasts.input_problems`;
  `site_evidence.input_problems` and `site_flags`; `atlas_habitat.habitat_check`; the `[0.1, 0.9]` edge-cell band in
  `validation/naip_edge_loss.py`.
- **Outputs:** `validation/v6_2_geoqc.py`, writing `results/v6_2_geoqc/point_flags.csv` (one row per point: CRS
  check, duplicate or near-duplicate, coordinate on land or water by the point's own land map, land fraction inside or
  outside the edge band, input completeness, habitat-check result) and `summary.json`.
- **Acceptance:** every point has a flag set; flag counts reproduce the known diagnostics (111 of 279 TXY cells outside
  the edge band; the V6.1 habitat confirmation counts by location); the script reads no outcome column except where
  the map already displays it (TXY `rate_2018`, opened); tests cover each flag rule on fixtures.
- **Depends on:** 2.1 (digests), D1.
- **Risks:** a flag rule tuned after looking at forecast errors (forbidden: rules are fixed from definitions only);
  slow full-inventory runs (sample in tests).
- **Blockers:** D1 decides which external inventory is checked.

### 2.4 Habitat reliability tiers for external locations

- **Inputs:** `data/external/map_points_v6_1_tm_habitat/`, `_imagecheck/`, C-CAP and JRC results, V6.1 visual-check
  sheets.
- **Reuse:** `atlas_habitat.habitat_check`, `atlas_habitat.location_warning`.
- **Outputs:** a per-location tier (`confirmed`, `partly confirmed`, `unreliable`) with its rule, added to
  `results/v6_2_geoqc/location_tiers.csv`; the rule text in `docs/V6_2_GEOQC.md`.
- **Acceptance:** the tier rule is written before it is applied; Grand Bay comes out "confirmed" and the five others
  "unreliable" or "partly confirmed", as the V6.1 checks found; if D2 restricts the map, only the display changes and
  the data stay in place.
- **Depends on:** 2.3, D2.
- **Risks:** one labeller only (V6.1 visual check used a subagent); stated as a limit, not hidden.
- **Blockers:** an independent second labeller (expert or field) for non-US points is an owner action; without it the
  tiers stay provisional.

### 2.5 Trend-input uncertainty record

- **Inputs:** `data/external/map_points_v6_1_tm_naip/naip_trend.csv` (Massachusetts and Mississippi, NAIP 2014→2021)
  and the Landsat `pre_rate`.
- **Reuse:** `atlas_naip.naip_trend`.
- **Outputs:** a per-location summary of the Landsat-vs-NAIP difference in `results/v6_2_geoqc/trend_uncertainty.csv`;
  a scenario-range input (not a prediction interval) for Session 5 to show.
- **Acceptance:** no model interval is widened or relabelled; the output says "input disagreement", with method and
  scope; Texas is not included (no Texas NAIP after 2018 exists in the repository, and none is fetched).
- **Depends on:** 2.3.
- **Risks:** presenting the difference as a calibrated error (forbidden).
- **Blockers:** none.

### 2.6 Geospatial QC tests and documentation

- **Outputs:** `tests/test_v6_2_geoqc.py`; `docs/V6_2_GEOQC.md`; handoff record.
- **Acceptance:** targeted tests pass; the full suite has no new failures against the Session 1 baseline.

## 6. Session 3: Regional modelling and validation

Goal: for each model and region, state plainly how the model performed against simple local alternatives on held-out
data, and make every displayed number carry the correct scope label. No refit and no new model.

### 3.1 Region × model reliability matrix (read-only)

- **Inputs:** frozen and scored results only: `results/p2_basin_holdout/` (Louisiana LOBO), `results/txy_edge_v3/`
  (Texas 2012-2016, 2012-2018), `results/intl_validation_iv2*/` (Massachusetts), `results/grand_bay_gps/`,
  `results/guadalete_gv/`, `results/map_point_external_check_v1/` (MPX-1.0), `results/hier_transfer_v1/` (Tier 0/1),
  `results/pah_decline/`, `results/v6_1_refinements/`, `results/ml_benchmarks/`.
- **Reuse:** `model_scorecard.records` and `table` (one reader per model, frozen sources only); `ml_benchmark.point_metrics`,
  `group_coverage`, `block_bootstrap_mae_diff`.
- **Outputs:** `validation/v6_2_regional_matrix.py` → `results/v6_2_regional/matrix.csv` and `matrix.json`
  (model × region: n units, held-out MAE, comparator MAE for no change and local trend, skill with its recorded
  interval, coverage, verdict, source file and digest); `docs/V6_2_REGIONAL_RELIABILITY.md`.
- **Acceptance:** every cell traces to a frozen artifact and its digest; a test recomputes each value from its source;
  "not assessed" is used where a protocol did not score (never imputed); the matrix restates the known findings
  (`edge_loss_v1` worse than no change in Texas, 2.129 vs 1.946 m/yr; HT-1.0 Tier 1 skill −0.007; no external marsh
  test beat persistence); no new scoring run.
- **Depends on:** Session 1. 2.4 tiers are added as a column when available.
- **Risks:** mixing estimands (2010-2015 vs 2012-2018 periods; cell vs transect units). Each cell states its estimand.
- **Blockers:** none.

### 3.2 HT-1.0 governance text reconciliation

- **Inputs:** `models/hier_transfer_v1.json` (intended use "Display only … Not used by run_decision()"),
  `scripts/build_ht_card.py`, `docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md` header ("not registered and not used by …
  the dashboard"), `hier_transfer.py` module docstring, the V6.1 owner decision (HT-1.0 in Scenario Studio).
- **Reuse:** `scripts/build_ht_card.py` (the card is rebuilt from it; only the builder hash should change).
- **Outputs:** corrected intended-use wording (map display and the Studio quick-view default reference rate; never in
  `run_decision()`), a dated note in the protocol's revision record rather than an edit of its frozen sections (it is
  a draft, not frozen), and a corrected module docstring.
- **Acceptance:** every fitted number in the card is identical before and after (test compares); the registry state
  stays `experimental`/not ready; the Tier 2 rule is untouched.
- **Depends on:** Session 1.
- **Risks:** an edit that reads as a status change. Mitigation: wording-only diff reviewed line by line.
- **Blockers:** none.

### 3.3 Scope-label consistency

- **(a) Map vs Studio for the same point (no `run_decision()` change).** A Louisiana cell is "Validated (within
  scope)" on the map card but "Extrapolation" in the Studio quick view, because `ui_scenario_quick` forces
  `external_point` and drops the coordinates. The map card also shows in-sample training cells as "Validated".
  - **Reuse:** `point_forecasts.edge_loss_forecast`, `forecast_point`; `site_evidence.site_flags`.
  - **Outputs:** one label function used by both views; labels that separate "in validated scope (training cell,
    in-sample)" from "in validated scope (held-out basin)", and HT-1.0 Louisiana values marked as using in-sample site
    terms.
  - **Acceptance:** the same point gets the same label in both views (test); no grade is raised; no forecast value
    changes.
- **(b) PAH reference row outside DWH context (needs D3).** `run_decision()` returns the `pah_decline_v1` half-life
  row as `state: validated`, `scope: in range` for any salt-marsh scenario, including a generic one whose scope tier is
  `experimental`. `registry.PahDeclineAdapter` ignores geography, and `_reference_rows` does not apply
  `_outside_fields` to the PAH row.
  - **Outputs (only if D3 authorises):** apply the existing `_outside_fields` labelling to the PAH row when the run is
    not a DWH-scope site; record the change and its tests.
  - **Acceptance:** DWH-scope runs are unchanged (regression on existing pipeline tests); non-DWH runs show the PAH
    row as an extrapolation; categories are unchanged in every existing test case.
  - **If D3 is not given:** document the behaviour in the reliability report and the UI help text only.
- **Depends on:** 3.1. **Risks:** category changes through a labelling change (guard with category-equality tests).
- **Blockers:** D3 for (b).

### 3.4 Local-baseline references (needs D4)

- **Inputs:** no-change (B0) and local-trend (B1, Landsat `pre_rate`) baselines, which the TXY-3.0, IV-2 and HT-1.0
  protocols already define.
- **Reuse:** the baseline definitions in `hier_transfer.py` and the TXY-3.0 runner; `point_forecasts.forecast_point`.
- **Outputs:** if D4 approves, a display-only "simplest local alternative" value beside the model forecasts outside
  DWH scope, labelled as a baseline with its held-out record from 3.1. Otherwise, the Models page only.
- **Acceptance:** the baseline is never called a forecast model; it is not used by `run_decision()`; its label states
  the trend-input uncertainty from 2.5.
- **Depends on:** 3.1, 2.5, D4.
- **Risks:** stakeholders reading a baseline as a recommendation. Mitigation: wording reviewed in Session 5.
- **Blockers:** D4.

### 3.4a Complete external evidence on model cards and the scorecard

- **Finding:** the `edge_loss_v1` entry in `model_scorecard.py` and the registry records only the Louisiana held-out
  basins. TXY-3.0 (worse than no change), IV-2 Massachusetts and GV-1.0 Guadalete (never beat persistence) are not on
  it. `pah_hgbr_l1_mono_v1` uses `lat`/`lon` as features, which its card's limits do not mention (CLAUDE.md treats
  coordinate features as within-region interpolation).
- **Reuse:** `model_scorecard` readers; the 3.1 matrix.
- **Outputs:** external rows on the scorecard from frozen results; a limit sentence on the `pah_hgbr` card via a
  wording-only card edit (no refit; fitted values compared before and after).
- **Acceptance:** every scored external test of a model appears on its card, favourable or not; no state changes.
- **Depends on:** 3.1. **Blockers:** none.

### 3.4b Studio default reference rate (needs D9)

- **Finding:** `ui_scenario_quick` defaults the no-intervention retreat reference to HT-1.0 rev. 2 and saves it as a
  "Derived" input. HT-1.0 is not ready (Tier 1 skill −0.007; Texas structure weight 0), and external points use the
  uncalibrated prior.
- **Outputs:** the default chosen in D9; whatever is chosen is labelled with model, readiness and region row from 3.1.
- **Acceptance:** the default's provenance badge and saved workspace field state the model and its status; CLI replay
  of existing workspaces is unchanged.
- **Depends on:** 3.1, D9.

### 3.5 Pre-registration backlog (documents only; no scoring in V6.2 without a separate decision)

- Candidates: an edge-cell-only Texas retest (only as a post-hoc diagnostic on already-opened data, or as a Tier 2
  protocol, which spends Tier 2); MPX-1.1 for Guadalete (longer Landsat 5 window); an independent-spill or prospective
  hold-out search for `pah_hgbr_l1_mono_v1` (metadata only, protocol frozen before any outcome access).
- **Output:** `docs/V6_2_PREREGISTRATION_BACKLOG.md` listing each candidate's question, data, what it would spend, and
  the owner decision it needs.
- **Acceptance:** no outcome is accessed; no web search about a candidate dataset's outcomes before its protocol is
  frozen (the V3 GRIIDC lesson).
- **Blockers:** owner decisions; none are on the V6.2 critical path.

### 3.6 Tests and documentation

- **Outputs:** `tests/test_v6_2_regional_matrix.py`, label-consistency tests, handoff record.
- **Acceptance:** full suite has no new failures; registry counts unchanged (2 validated, 9 experimental, per `registry.governance_table()`).

## 7. Session 4: Treatment-response evidence

Goal: structure and show the paired treatment evidence that exists, ingest the one open segment-scale source if
obtained, and keep `untreated` distinct from `treatment_unknown`. Baseline: 0 of 16 (habitat, endpoint, technique) rows
are ready beyond description (`results/ml_benchmarks/treatment_data_readiness.json`).

### 4.1 NOAA OR&R 42 ingestion (needs D5)

- **Inputs:** `data/external/dwh_treatment/NOAA_TM_NOS_ORR_42.pdf` and its zone layer (absent today); the expected
  file list in `treatment_data_readiness.json` (`orr42.expected_files`).
- **Reuse:** `treatment_records.TreatmentRecord`, `validate_record`, `status_from_label`, `validate_georef`,
  `join_cells`, `overlap_audit`; `validation/treatment_data_readiness.py`.
- **Outputs:** `orr42_zones.gpkg`, `orr42_georef.csv`, `orr42_cell_join.csv`, `orr42_qa.csv` with `SOURCE.md` and
  digests; a readiness matrix v2 at a new path (`results/v6_2_treatment/treatment_data_readiness.*`). The V6 file in
  `results/ml_benchmarks/` stays as the record.
- **Acceptance:** georeferencing QA recorded per zone; every record validates; `untreated` appears only for documented
  set-asides or controls; the matrix is regenerated by script, and its change from 0/16 is explained row by row.
- **Depends on:** D5. **Risks:** georeferencing error at segment scale; double-counting plots shared between Zengel
  2015 and 2022 (already flagged as not independent).
- **Blockers:** the PDF and zone layer (owner/data action).

### 4.2 Bay Jimmy descriptive evidence view

- **Inputs:** `data/external/zengel2015/`, `zengel2022/`, `zengel2022_meta/`; readiness rows for Bay Jimmy (9 plots,
  7 surveys, unoiled reference).
- **Reuse:** `scenario_studio/evidence.py` (Bay Jimmy adapter, V6 Session 3); `site_evidence.treatment_evidence`;
  `decision_pipeline._verdict_rows` and `_aggregate_verdicts` (read-only).
- **Outputs:** a descriptive trajectory table and figure, per plot group (treated, untreated, reference), endpoint
  and survey, written to `results/v6_2_treatment/bay_jimmy_descriptive.*`, ready for Session 5 display.
- **Acceptance:** labelled "descriptive, one site, not an effect estimate"; no effect size, no p-value, no model fit;
  every value traces to a source row; mechanical-removal retreat since the common origin is shown as "not observed".
- **Depends on:** Session 1. **Risks:** visual comparison read as causal evidence. Mitigation: labelling and help text.
- **Blockers:** none.

### 4.3 Treatment-status semantics audit

- **Inputs:** `data/knowledge/` tables (`literature_effects.csv`, `evidence_verdicts.csv`, `treatment_conditions.csv`,
  `technology.csv`), `scenario_studio/technique_screening.json`, `treatment_records.py`, Studio technique lists.
- **Reuse:** `treatment_records.status_from_label`; `scenario_studio.screening.technique_codes`, `habitat_annotation`.
- **Outputs:** `results/v6_2_treatment/status_audit.csv` (every place a treatment status or technique code is stored or
  inferred); fixes only where a missing record is shown as `untreated`.
- **Acceptance:** no free-text inference of a `technique_code`; every Studio technique maps to a catalogued code or is
  explicitly unmapped; tests for the status rule.
- **Depends on:** Session 1. **Blockers:** none.

### 4.4 Literature evidence source verification

- **Inputs:** `data/knowledge/literature_effects.csv`, `evidence_verdicts.csv`, `noaa_response_rating.csv` and its
  mapping; `results/v5_1/` (NOAA rating source check).
- **Reuse:** `validation/noaa_rating_source_check.py`; `knowledge.noaa_rating`.
- **Outputs:** a verification status column (`verified against source`, `transcribed, unverified`, `needs human
  review`) in a V6.2 sidecar file, not by editing the knowledge tables in place.
- **Acceptance:** no rating is marked authoritative without human review (CLAUDE.md); counts reported.
- **Depends on:** Session 1. **Risks:** reviewer time. **Blockers:** human reviewer for the final step.

### 4.5 Custodian and data requests (needs D6)

- **Outputs:** request texts for CWV-1.0 Q1–Q7 and Massachusetts marsh metadata, stored in `docs/`; nothing is sent
  by the agent.
- **Acceptance:** CWV-1.0 stays NO-GO until answers are recorded.
- **Blockers:** owner sends them.

### 4.6 Tests and documentation

- **Outputs:** `tests/test_v6_2_treatment.py`, `docs/V6_2_TREATMENT_EVIDENCE.md`, handoff record.
- **Acceptance:** full suite has no new failures; no treatment model is created; readiness conclusions stated as counts.

## 8. Session 5: Dashboard refinement

Goal: show the Session 2–4 outputs, remove contradictions and verify the stakeholder journeys in a real browser. No
redesign, no new page.

### 5.1 Display quality flags, habitat tiers and trend uncertainty on the map

- **Inputs:** `results/v6_2_geoqc/`.
- **Reuse:** `ui_atlas.forecast_card`, `atlas_habitat.location_warning`, `scenario_studio.badges`, `ui_theme`.
- **Acceptance:** each point card shows its flags; trend uncertainty is shown as a scenario range with method and
  scope; D2 is honoured.

### 5.2 Regional reliability on the Models page and in point cards

- **Inputs:** `results/v6_2_regional/matrix.json`.
- **Reuse:** `ui_model_overview`, `model_scorecard.table`.
- **Acceptance:** each displayed forecast links to its region's row; "not assessed" shown as such.

### 5.3 Studio and Assessment coupling and docstrings

- **Finding:** the Studio quick view runs `run_decision()` on every render through `_recommendation` →
  `site_view._run_spec`, while `ui_scenario_studio.py` says the Assessment is reached only through its button. The
  scenario arithmetic does not depend on it (a pipeline error is caught and the trajectories still render).
- **Outputs:** use the public `ui_pipeline.decision_for_*` entry rather than the private `site_view._run_spec`;
  confirm caching; correct the docstrings in `ui_scenario_studio.py`, `dashboard.py` and `ui_landing.py` (three map
  modes → two).
- **Acceptance:** a test shows the Studio trajectories render when the pipeline returns an error; no scenario value
  depends on the pipeline output; `run_decision()` unchanged.

### 5.4 Label consistency in the UI

- Every displayed interval names its method, level, validation status and scope (CLAUDE.md). The quick view
  (`ui_scenario_quick` model reference metrics) shows the level only today. The `edge_loss_v1` reference-row note in
  `decision_pipeline` ("held out by basin; the interval is for one cell") describes the validation design beside an
  all-cell-fit interval; any wording change there is a `run_decision()` change and needs authorisation.
- Show the 3.3 labels in both map and Studio; the HT-1.0 "not ready" pill everywhere it appears; the six
  `decision_pipeline` categories (including `CAT_NO_BENEFIT`) described in the help text, since CLAUDE.md lists five.

### 5.5 Bay Jimmy descriptive panel and treatment readiness

- Show 4.2 in the Evidence page with the "descriptive, one site" label; readiness counts from 4.1.

### 5.6 Dead code and import hygiene (needs D7)

- Remove or keep the unused functions named in D7; make `src/shoreline_remediation/__init__.py` stop importing the
  legacy GPR stack eagerly, if tests show no dependency.

### 5.7 Browser verification

- Playwright Chromium at 1440×900 and 390×844: Map & Studio (Louisiana, Texas, external point), `?page=studio` with
  `qlat`/`qlon`/`qshore`, Assessment, Evidence, Models. Screenshots and console logs saved under
  `results/v6_2_ui_check/`.
- **Acceptance:** every visible control works; no console errors; the claims in the handoff match what was inspected.

Session 5 risks: Streamlit rerun cost (the quick view already runs the pipeline per render); layout regressions on
mobile. Blockers: D2, D4 and D7 for the parts that depend on them.

## 9. Session 6: Integration and release

### 6.1 Full regression

- `python -m pytest -q -p no:cacheprovider`; compare against the Session 1 baseline; every difference explained.

### 6.2 Frozen-artifact and protocol verification

- Recompute every freeze-record digest (`tests/test_external_open_data.py` approach and `integrity.py`);
  `git diff --stat model_v6.1..model_v6.2 -- <protected paths>` must be empty.
- Add the gaps found in Session 1 to a V6.2 protected-path manifest at a new path (`results/v6_2_release/protected_sha256.json`):
  `results/guadalete_gv/` is not in `results/txy_edge_v3/protected_baseline_sha256.json`, and the V6 and V6.1 output
  folders are in no manifest. Record LF-normalised digests alongside the existing CRLF-byte ones; do not edit the
  existing manifest.

### 6.3 Documentation reconciliation

- README.md (still presents V5.5 / `model_v5_5` as current and 1,278 tests), `docs/ROADMAP_STATUS.md` (title still
  "current V5.5 summary"), `docs/ROADMAP.md`, `docs/ARCHITECTURE_FOUNDATION.md` (no V6 content), `docs/V6_ML_AND_PROCESS_FINDINGS.md` and the V6 handoff
  (registry count "2 validated, 8 experimental"; the registry now gives 2/9 after the HT-1.0 card), CLAUDE.md and AGENTS.md (AGENTS.md lacks the
  V6.1 paragraph; both call V6 the "active next upgrade"). Edits to CLAUDE.md and AGENTS.md only with owner approval.
- Keep the strings `tests/test_current_status_docs.py` requires (headline benchmark figures, "not validation of",
  "155 transects and 26 survey dates", links to `V5_5_UPGRADE_HANDOFF.md`).

### 6.4 Release record

- CHANGELOG entry; `docs/V6_2_HANDOFF.md` final record; registry unchanged or changed only by recorded owner decision;
  PR against the target chosen in D8, opened only when authorised.

Acceptance for Session 6: no new failing tests; no protected path changed; every document in CLAUDE.md section 11
names V6.2 correctly; the release notes state what is implemented, tested, validated, experimental and planned.

## 10. Risk register

| Risk | Where | Mitigation |
| --- | --- | --- |
| Accidental Tier 2 access | Any Texas imagery task; `scripts/naip_edge_extract.py --years`; `scripts/freeze_hier_transfer.py` | Year bound ≤ 2018 in every Texas command; no freeze script runs; `hier_transfer.assert_no_test_outcomes` |
| Outcome exposure during QA | Session 2 and 3 scripts | Read only columns the map already shows; print counts, not values |
| Labelling change alters a category | 3.3, 5.4 | Category-equality regression tests on existing cases |
| Frozen artifact overwritten | Any runner | New versioned output paths; runner refuses to write existing paths; Session 6 diff check |
| Raw data missing in a clean checkout | All geospatial replays | 2.2 manifest; tests use committed derived data |
| Single labeller for habitat | 2.4 | Provisional tiers; owner action for a second labeller |
| Test suite runtime (about 20–60 min) | Every session | Targeted tests during work; one full run at session end |
| Documentation drift | Every session | Handoff ledger updated each session; 6.3 reconciliation |
