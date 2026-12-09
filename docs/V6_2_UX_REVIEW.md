# V6.2 Session 5 UX review: stakeholder dashboard refinement

Date: 9 December 2026. Branch `model_v6.2`, uncommitted. Scope: presentation only. No change to `run_decision()`,
registry states, model cards, knowledge tables, protected datasets or frozen protocols. Software checks below are not
scientific validation.

## 1. What changed

| Brief task | Delivered | Main files |
| --- | --- | --- |
| A. Four areas | Top navigation is now **Overview, Explore Shorelines, Remediation Advisor, Evidence & Confidence**. Models and the research (legacy) page are sub-pages of Evidence & Confidence, so there is no duplicate navigation entry. Every old route still works: `?page=landing|site|evidence|models|legacy|studio` and `ui_nav.go(...)`. `DEFAULT_PAGE` stays `landing` (map first); Overview is one click away. On mobile, the navigation is a 2×2 grid with 44 px targets | `ui_nav.py`, `dashboard.py`, `ui_overview.py` (new) |
| B. Map with habitat and input quality | Each mapped point is coloured by its HQ-1.0 habitat qualification (qualified, uncertain, not applicable, missing). Study locations are white markers with a blue ring, so they are not mistaken for mapped points. The legend says habitat quality is not model confidence. Deep link: `?page=landing&focus=<id>` | `ui_atlas.py`, `ui_landing.py`, `atlas_habitat.py` (additive), `regional_baselines.py` (new) |
| C. Status-first forecast card | The primary view shows a validated number only for Louisiana marsh-edge cells inside the `edge_loss_v1` scope. Everywhere else it shows "No validated forecast" with the reason. Model estimates, including HT-1.0 rev. 2 and failed-transfer models, are in a labelled research section. The D4 references (no change and the regional mean) are shown where they exist. One six-term status vocabulary is used throughout | `ui_status.py` (new), `ui_atlas.py` |
| D. Remediation Advisor | Six sections after the pipeline's finding: site conditions, eligible options (banner: eligibility is not effectiveness), excluded options with the pipeline's own reasons, treatment-effect evidence from the Session 4 matrix, missing information (one line per endpoint) and monitoring. Options are grouped by the pipeline's category and sorted alphabetically, labelled as a display convention, not a ranking. Scores, the comparison plot and the provisional-rank table are under "Technical details". `run_decision()` is unchanged; a test compares its output | `advisor_view.py` (new), `ui_results.py`, `ui_theme.py` (additive) |
| E. One chart per outcome | Quick-view retreat, vegetation and contaminant charts are separate. Line style shows status: solid for the experimental model reference (HT-1.0 rev. 2, the D9 default, labelled experimental), dashed for the user's hypothetical, dotted for untouched illustrative starters. Bands are captioned as scenario ranges, not prediction intervals. A clicked point states that no observed points exist there. The identical-starter warning is kept. The Bay Jimmy observed / fit / conditional charts keep their encoding with the new status words | `ui_scenario_quick.py`, `ui_results.py` |
| F. Evidence & Confidence | Plain findings come first: validated models, then experimental models behind an expander, the regional comparison of `edge_loss_v1` with no change, and "No treatment-effect estimate is supported". Then come the "Models and validation" tab (Models at a glance reused) and the "Evidence records and citations" tab, and a button to the research page. There is no composite score, and the ordering is stated as a display convention | `ui_confidence.py` (new), `ui_models.py`, `ui_evidence_explorer.py` (`embedded=` flag) |
| Exports | The assessment HTML and the quick-view summary HTML gain a "Scientific status, sources, assumptions and uncertainty" block: status, source, pipeline and model versions with registry state, assumptions, and uncertainty (method, level, validation status, scope). The quick-view digests and `calculation_id` are unchanged (tested) | `ui_report.py`, `ui_scenario_quick.py` |

## 2. Six-case browser check (Task G)

Method: Streamlit on port 8501 and Playwright Chromium; desktop 1440×900 and mobile 390×844 (device scale 3). For each
page the run records page exceptions and console errors and checks for key labels. Screenshots:
`results/v6_2_ux/screenshots/before/` (14, before any change) and `results/v6_2_ux/screenshots/after/` (24). Earlier
per-agent captures are in `after_ui_b/` and `after_ui_c/`.

| Case | Point or route | Primary view (after) | Exceptions |
| --- | --- | --- | --- |
| Louisiana in-scope | `la:8018_32612` (Bay Jimmy, Barataria) | Validated `edge_loss_v1` value within scope; research section present | 0 |
| Texas failed transfer | `tx:3096_32423` | "No validated forecast for the upper Texas coast: edge_loss_v1 did worse than no change there in the TXY-3.0 test"; status Insufficient evidence; observed NAIP rate; D4 references; model estimates in research | 0 |
| Grand Bay limited evidence | `GB-1.0:3669_33627` | No validated forecast; D4 references (no change, regional mean +2.009 m/yr); model estimates in research | 0 |
| International uncertain habitat | `GV-1.0:7517_40525` | Habitat: uncertain pill; no validated forecast; references "not available" | 0 |
| Non-marsh | `INTL-HEBEI-TAEAN:2491_40788` | Abstains for the marsh-edge model; habitat pill; no number in the primary view | 0 |
| User hypothetical | Scenario Studio quick view, clicked point | Hypothetical and illustrative-starter labels; experimental reference labelled; no observed points claimed | 0 |
| Also checked | Overview, map, Remediation Advisor (Bay Jimmy, run assessment), Evidence & Confidence | Validated and eligibility labels present where expected | 0 |

The label flags for every capture are in `results/v6_2_ux/screenshots/after/flags.txt`.

## 3. Review findings

Fixed during the session:
- The Remediation Advisor's missing-information list repeated endpoints under raw column names
  (`cumulative_shoreline_retreat` three times). It now gives one plain-language line per endpoint (test added).
- The first mobile capture stacked the navigation into one tall column. It is now a 2×2 grid.

Open, recorded for Session 6 (not fixed):
1. **Texas habitat pill.** Texas cells read "Habitat: qualified" from the TXY-3.0 cohort record, and the card text says
   they were not rescored by the Session 2 gate. Consider an "as recorded" qualifier, or rescoring Texas under HQ-1.1.
2. **Louisiana in-scope opens the site panel.** A named Louisiana site opens the existing "Site and spill scenario"
   panel rather than the forecast card. This is the existing V6.1 behaviour and was kept.
3. **Advisor evidence table density.** The treatment-effect evidence table is dense on mobile. It is readable but long;
   a per-option expander would help.
4. **Accessibility.** No separate Haiku copy and accessibility pass was run, per the owner's request to finish quickly.
   The status pills carry text, not colour alone, and line style (not colour) carries chart status. Contrast was not
   measured.
5. **Full suite not run.** Only the targeted UI and treatment test set was run (section 4).

## 4. Tests

- Combined UI and treatment set, 24 files:
  `python -m pytest -q -p no:cacheprovider tests/test_v6_2_ui_nav.py tests/test_v6_2_ui_map.py tests/test_v6_2_ui_advisor.py tests/test_v6_2_ui_status.py tests/test_comprehensive_map.py tests/test_ui_stage3.py tests/test_v54_shell.py tests/test_scenario_studio_ui.py tests/test_stage3_links.py tests/test_map_sites.py tests/test_dashboard_v5.py tests/test_stage5_journey.py tests/test_ui_stage2.py tests/test_ui_stage4.py tests/test_v52_pages.py tests/test_scenario_quick.py tests/test_recovery_view.py tests/test_ui_theme.py tests/test_ml_pah_hybrid.py tests/test_model_scorecard.py tests/test_v6_2_treatment.py tests/test_v6_2_treatment_feasibility.py tests/test_v6_2_treatment_matrix.py tests/test_treatment_records.py`.
  Result: **556 passed, 0 failed, 0 skipped** (7 min 29 s).
- After the missing-information fix:
  `python -m pytest -q -p no:cacheprovider tests/test_v6_2_ui_advisor.py tests/test_data_catalogue.py tests/test_f9_pipeline.py`.
  Result: **104 passed, 0 failed**.
- **Full suite not run** (about 23 minutes), at the owner's request to finish quickly. The last full run was Session 4:
  2101 passed, 3 skipped. Session 6 should run it first.

## 5. Governance check

- `decision_pipeline.py`, `site_view.py` (logic), `registry`, model cards and knowledge tables: not modified.
- No protected result path or frozen protocol written.
- No validated status was added: only `edge_loss_v1` and `pah_decline_v1` are shown as validated, and only within scope.
- HT-1.0 rev. 2 is shown as the experimental default reference (D9), never as validated.
- No treatment-effect estimate or ranking is shown. "Recommended" is described as a rule-based category.
