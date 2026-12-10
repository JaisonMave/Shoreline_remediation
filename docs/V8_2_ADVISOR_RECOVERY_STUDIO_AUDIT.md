# V8.2 audit: Remediation Advisor (WP07), Recovery explorer (WP08), Scenario Studio (WP09)

Audit by code reading and existing targeted tests, with small presentation-only fixes. No numerical behaviour, decision category,
replay digest (`input_sha256`, `calculation_id`) or frozen artifact was changed. Status: MET / PARTIAL / GAP.
This is a software audit, not scientific validation and not independent human review.

## WP07 Advisor

| Requirement | Where | Status | Evidence |
|---|---|---|---|
| Single decision pipeline reused | `ui_results._advisor_sections` reads the report from `run_decision()`; `advisor_view.option_groups` reuses `ui_decision_board.board_model` | MET | `test_run_decision_output_is_unchanged_by_the_view` |
| Eligibility | `advisor_view.ELIGIBLE_BANNER`, section 2 (`ui_results.py` `_advisor_sections`) | MET | `test_advisor_sections_render_without_exception` |
| Conditional / excluded reasons | `ui_results._main_reason`, `_options_html`, sections 2-3 | MET | `test_excluded_options_are_listed_with_the_pipelines_reasons` |
| Habitat / oil / severity constraints | `advisor_view.site_conditions` (habitat, oiling, oil category, season, scope tier) | MET | `test_site_conditions_carry_status_pills` |
| Potential harm per option | Harm flag in `_main_reason` (excluded/conditional only); matrix `potential_harm` was not displayed | GAP, fixed | New `advisor_view.option_profile_rows`, shown in expander "Option profile" (`ui_results.py` ~619); `test_profile_rows_carry_harm_prerequisite_evidence_and_quantitative_status` |
| Prerequisites | Pipeline `_PREREQUISITE` (planting presupposes mechanical removal) surfaced only in the conditional reason | PARTIAL, fixed | `advisor_view.prerequisites`, profile column "Prerequisite" (same test) |
| Evidence strength / sources | Section 4 evidence table (observed evidence, uncertainty, missing info); basis text per option (`_basis_text`) | MET; strength column added to profile | `test_evidence_matrix_rows_shown_for_salt_marsh_manual_and_mechanical_removal` |
| Monitoring | Section 6 `advisor_view.monitoring_items`, research checklist `_monitoring_checklist` | MET | `test_advisor_helpers_do_not_invent_monitoring_advice`, `tests/test_v7_5_monitoring.py` |
| Availability of quantitative effects | Section 4 states "no effect estimate"; no per-option yes/no | PARTIAL, fixed | `advisor_view.quantitative_effect_text` (from matrix `methods_passed`); `test_quantitative_effect_text_never_overstates` |
| Distinguish immediate response / cleanup / restoration / monitoring | Not in the option catalogue or evidence matrix (only treatment-observation `phase` = pre/post treatment, a different concept) | GAP, not fixable without inventing categories | Limitation text `advisor_view.RESPONSE_STAGE_LIMITATION` shown in the profile expander; `test_no_response_stage_grouping_is_invented` |
| No invented deadlines or prescriptions | No time limits or operational steps in the advisor text | MET | `test_advisor_helpers_do_not_invent_monitoring_advice` |
| No unsupported ranking | `ORDER_CONVENTION`, alphabetical within category | MET | `test_no_numeric_ranking_in_the_primary_view` |

Summary WP07: 7 MET, 3 PARTIAL/GAP fixed, 1 GAP documented (response stage).

## WP08 Recovery explorer

| Requirement | Where | Status | Evidence |
|---|---|---|---|
| Separate retreat, contaminant decline, vegetation | `recovery_view.build` panels (erosion, vegetation, PAH field, PAH decline); `recovery_trajectories` tabs retreat / cover / tPAH (`ui_results.TRAJECTORY_TABS`) | MET | `tests/test_recovery_view.py`, `tests/test_recovery_trajectories.py` |
| Units | `Series.unit`, `_series_frame` "Outcome and unit", `_draw_trajectory_panel` "Plotted quantity ... in unit" | MET | `test_recovery_view.py` |
| Baseline | Untreated baseline series / reference marsh series; PAH index 100 = first campaign | MET | `recovery_view.LABELS`, `pah_decline_panel` |
| Observations | Field group means with 90% t intervals; observed cell rate | MET | `test_recovery_view.py` |
| Supported horizons | `Series.time_support`; "Nothing is extrapolated past the supported period" | MET | `RECOVERY_INTRO`, `PERIODS` |
| Forecasts and justified intervals | Interval type and level in `Series.interval`; trajectory bands described as scenario ranges | MET | `TRAJECTORY_MARKS`, `RECOVERY_MARKS` |
| Status / applicability / assumptions / limits | `Series.evidence`, `scope`, `Panel.note`, `missing`, "Series sources, scope and evidence status" expander | MET | `_series_frame` |
| Clearly label extrapolation (site level) | `RecoveryView.outside_validated_scope` warning; deployed edge-loss series evidence text; trajectory `notes` | MET | `test_outside_scope_cells_with_inputs_get_a_flagged_view` |
| Clearly label extrapolation (PAH decline series) | `pah_decline_panel` always said "Validated within Deepwater Horizon only", even for a site outside the PAH station box or its class box (the decision pipeline labels this since the V6.3 F1 fix) | PARTIAL, fixed | New `recovery_view.pah_scope_reasons` and `PAH_DECLINE_EVIDENCE_OUT`; `build` passes the reasons; label text only, points identical; `test_pah_decline_extrapolation_is_labelled_outside_station_area_and_numbers_unchanged` |
| Numerical behaviour preserved | Series points unchanged | MET | same test asserts identical points; `test_recovery_view.py`, `test_recovery_trajectories.py`, `test_recovery_timeseries.py`, `test_v54_results.py` pass |

Summary WP08: 9 MET, 1 PARTIAL fixed. Limitation: the recovery view is built only for a salt-marsh site with all four edge-loss inputs,
and treatment series only for heavily oiled cells (Bay Jimmy evidence); other habitats get no recovery panels by design.

## WP09 Scenario Studio

| Requirement | Where | Status | Evidence |
|---|---|---|---|
| Reuse existing engine | `ui_scenario_quick` -> `scenario_studio.quick.build/run` -> `retreat`, `cover`, `concentration`, `recovery` | MET | `tests/test_scenario_quick.py` |
| Natural (no-intervention) reference | Reference line `REF_LABEL`; reference parameters editable (`_assumptions`) | MET | `test_three_processes_calculated_for_salt_marsh` |
| Editable alternative assumptions | Effect parameters, timing, curve shape (`_set_override`, `_set_timing`, `_set_shape`); up to 3 arms | MET | `test_quick_view_edit_recalculates_and_never_changes_the_screening`, `test_quick_view_curve_shape_switch` |
| Horizons | Slider 3-30 years (`Q.MIN_HORIZON`, `MAX_HORIZON`) | MET | `test_quick_view_*` |
| Side-by-side comparison | Three process tabs; end values and differences table | MET | `test_quick_view_shows_screening_and_three_process_tabs`, `test_quick_view_compares_techniques_with_screening_labels` |
| Sensitivity | `Q.ranges`, scenario-range bands and drivers table, labelled "not prediction intervals" | MET | `test_scenario_sensitivity.py`, `test_quick_view_ranges_and_drivers_are_shown` |
| Saving / replay / export / provenance | Workspace JSON, summary HTML, trajectory CSV downloads; CLI replay; badges | MET | `test_quick_workspace_replays_through_the_cli`, `tests/test_scenario_cli.py`, `test_quick_view_has_no_workspace_editor_button_and_keeps_its_downloads` |
| User hypothetical assumptions prominent | `HYPOTHETICAL_NOTE`, "Hypothetical ... not a forecast" headings, line-style status | MET | `test_every_value_is_a_labelled_user_assumption` |
| No invented default treatment coefficients | `quick.STARTERS` / `EQUATION_STARTERS` do hold round intervention starters (-0.3 m/yr, -20 points, +0.3 per year, 0.5 fraction). They are labelled "Illustrative starter", drawn dotted, and an identical-untouched-starter banner appears | PARTIAL (documented, not changed) | `test_quick_view_identical_starter_banner_and_provenance_badges`, `test_starters_are_generic_round_values_not_site_values`. Removing them would change starter replay digests (`STARTER_SET_ID` quick-starter/2) and is an owner decision |
| No cross-endpoint ranking | Rankings appear only inside one endpoint (drivers, labelled a display order); endpoints are separate tabs with independent status | MET | code reading of `_drivers`, `_trajectory_tab`; no cross-endpoint table exists |

Summary WP09: 9 MET, 1 PARTIAL documented.

## Fixes made

- `src/shoreline_remediation/advisor_view.py` (appended, from line 164): `RESPONSE_STAGE_LIMITATION`, `PROFILE_NOTE`,
  `quantitative_effect_text`, `prerequisites`, `option_profile_rows`.
- `src/shoreline_remediation/ui_results.py` (~619-624): "Option profile" expander in Advisor section 4.
- `src/shoreline_remediation/recovery_view.py` (~299-317, 343-346, 369): `PAH_DECLINE_EVIDENCE_OUT`, `pah_scope_reasons`,
  optional `outside_reasons` argument of `pah_decline_panel`.
- `tests/test_v8_2_advisor_recovery_studio.py`: 6 new tests.

## Tests run (each file separately, `timeout 900 python -m pytest -q -p no:cacheprovider <file>`)

test_v8_2_advisor_recovery_studio 6, test_v6_2_ui_advisor 16, test_decision_board 13, test_recovery_view 20, test_recovery_trajectories 12,
test_recovery_timeseries 6, test_v54_results 34, test_scenario_studio_ui 13, test_scenario_quick 68, test_scenario_sensitivity 41,
test_scenario_cli 35. All passed, none failed or skipped. Browser inspection was not performed (AppTest only).

## Remaining limitations

- No immediate-response / cleanup / restoration / monitoring attribute exists in the catalogue; adding one needs sourced data.
- The option profile is read from the Session 4 evidence matrix, which covers habitats 10A, 10D, 1A, 3A, 4, 5, 6A, 8A; other habitats show no profile.
- Intervention starters in Scenario Studio remain illustrative defaults (see WP09).
- Advisor "Quantitative effect" reflects matrix `methods_passed` only; it is not an effect estimate or a validation.
