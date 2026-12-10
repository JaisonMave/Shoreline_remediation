# V8.2 integration review

Reviewed commit `22be480` on `model_v8.1`, 10 December 2026. An independent pass over the delivered V8.2 code, written
after the programme was marked complete; it re-checks claims instead of repeating them. Agent review, not independent
human review.

## 1. Verdict

V8.2 is **well integrated at the surface and governance level, and partly integrated between its own new features.**
Every new view is reachable from the dashboard and passes its tests in a clean checkout, protected assets are untouched,
and the single decision engine is reused everywhere. However, several new features were built in parallel and do not
yet talk to each other: the multi-site batch disagrees numerically with the Advisor for the same site, the downloadable
assessment record omits the Advisor's monitoring checklist, the new observation-update checks cannot be reached from
the form, and there is no route from the map lookup or the multi-site table into the Advisor. None of these affects
model status or scientific claims; one (§3, D1) is a real numerical-consistency defect.

## 2. How the review was done
- Static import graph from `dashboard.py` over all package modules (which new modules the app can reach).
- Same-site comparison of the engine through each entry point (Advisor vs multi-site batch).
- Cross-checks between parallel implementations (agreement statistics, report outputs, model metrics).
- Clean `git worktree` of `22be480`: all 14 V8.2-related test files (128 tests) pass; full per-file suite re-run (§6).
- `git diff dcbcbc7 22be480` over protected paths; CI configuration; the docs' quantitative claims (80 metrics,
  12 model entries, 3,353 added lines in `src/` and `tests/` across 38 files).

## 3. Defects and gaps (ordered by consequence)

| # | Finding | Evidence | Consequence | Suggested fix |
|---|---|---|---|---|
| D1 | **Multi-site batch runs the engine with 500 Monte Carlo draws; the Advisor uses 3,000** (`ui_pipeline.UI_DRAWS`), and calls `decision_pipeline.run_decision` directly instead of through `ui_pipeline` | Cell 8018_32612: same classes, but benefit lower bound differs for 2 options (planting 2.43 vs 2.53; manual removal 0.207 vs 0.199) | A site exported from the batch and the same site opened in the Advisor show different numbers; it also bypasses the documented `site_view → ui_pipeline → decision_pipeline` path | Call `ui_pipeline.decision_for_site` (or pass `UI_DRAWS`) in `multisite.batch_assessment` |
| G1 | The assessment record ZIP's monitoring section is a one-line natural-recovery note; the Advisor shows the WP10 research checklist | `assessment_report._monitoring` does not use `monitoring_checklist` | The "readable without the app" record is less complete than the screen it exports | Add `monitoring_checklist.as_rows(report)` to the bundle and a CSV table |
| G2 | Observation-update compatibility checks (support, date, matrix, depth) exist in `assimilation.py` but the form only sends value, error and source | `ui_research_layers._updating` builds `Forecast`/`Observation` without those fields | The new checks are tested but unreachable by users; updating is also detached from the Advisor's actual forecast (values retyped by hand) | Add optional fields to the form; later, pre-fill from the Advisor's forecast |
| G3 | No navigation from the research-map coordinate lookup or a multi-site row into the Remediation Advisor | The lookup's message says "open the Remediation Advisor" but offers no button; `ui_multisite` has no `ui_nav` call | Users must re-enter the site by hand; breaks the core journey (select → assess) | Add an "Open in Advisor" action using the existing `ui_nav` / `?focus=` mechanism |
| G4 | The site profile (WP06) is shown only inside the multi-site mode | `site_profile` imported only by `multisite`, `ui_multisite` (and `applicability`) | The Advisor and the single-point map panel do not show the consolidated profile with explicit missingness | Show the profile in the Advisor's site section and include it in the ZIP |
| G5 | Two report downloads sit side by side in the Advisor: the older "Download report (HTML)" (`ui_report`) and the new "Assessment record (ZIP)" (`assessment_report`) | `ui_results._scenario_row` | Two different documents of the same run; users cannot tell which is authoritative | Keep one (the ZIP, adding the comparison visual) or label the HTML as "summary" |
| G6 | Model metrics are read by two code paths: the existing *Models and validation* tab (`model_validation_data`) and the new *Model performance* tab (`model_performance`, direct file reads) | Only 2 references to `model_validation_data` in `model_performance`; the missing-results test failed for this reason during WP19 | Risk of the two tabs drifting; partially overlapping content | Route leaderboard reads through `model_validation_data` loaders |
| G7 | `review_agreement.py` duplicates `human_review/hq11.py` agreement logic and is used by neither reviewer app | Same kappa on test data (0.685 both); offline template columns are compatible with `hq11.import_history` | No wrong numbers, but two implementations to maintain | Make `review_agreement` call `hq11.cohens_kappa`; or use it from the adjudication app |
| G8 | Site-profile tide-gauge row depends on a git-ignored cache (`data/external/coops_tides/stations_waterlevels.json`) | Absent from a clean clone (only `SOURCE.md` is tracked) | In a fresh checkout or public snapshot the row shows "Unavailable" (handled, but behaviour differs by machine) | Commit the small station list or document it in the reproducibility report |
| G9 | No CI; the case matrix, browser checks and per-file suite run only by hand | No `.github/workflows` | Regressions are caught only when someone runs the scripts | Add a lightweight CI job for the V8.2 test files and the case matrix |
| G10 | Public snapshot manifest goes stale with every commit | Regenerated twice in WP18/WP19 already | Must be rebuilt at the release commit before any use | Already stated in the owner guide; keep |

## 4. Integration matrix

| Feature (WP) | Reachable in app | Uses shared engine/data | Connected to other V8.2 features | Rating |
|---|---|---|---|---|
| Guided steps (02) | Advisor | `advisor_view` counts | Points to ZIP and checklist | **Integrated** |
| Research tab sections, filters (03/04) | Evidence → Research layers | `research_layers` | Lookup is a dead end (G3) | Mostly |
| Multi-site workspace (05) | Explore → Several sites | Engine, but other draws (D1) | No Advisor link (G3) | **Partial** |
| Site profile (06) | Multi-site only | Atlas, applicability | Not in Advisor/ZIP (G4) | **Partial** |
| Option profile, PAH label (07/08) | Advisor | `advisor_view`, `recovery_view` | Consistent with engine scope rules | **Integrated** |
| Scenario Studio (09) | Explore → Any shoreline point | Unchanged engine, digests preserved | Independent by design | Integrated (unchanged) |
| Monitoring checklist (10) | Advisor §6 + CSV | Report fields only | Missing from ZIP (G1) | Mostly |
| Observation updating (10) | Research layers form | `assimilation` | New checks unreachable (G2) | **Partial** |
| Tide control (11) | Research layers → Landsat | Committed results | Correctly isolated from forecasts | **Integrated** |
| Model performance (13) | Evidence → Model performance | Direct file reads (G6) | Overlaps Models tab | Mostly |
| Reviewer packages (15) | Offline | Frozen sample, checksums verified | Duplicate agreement code (G7) | Standalone (by design) |
| Assessment record (16) | Advisor header | Reformats the run; no recalculation | Lacks checklist/profile (G1, G4); duplicate report (G5) | Mostly |
| Performance, distribution (17/18) | Scripts/docs | — | — | Standalone (by design) |

## 5. What holds up well
- One engine: `run_decision()` callers are limited to an explicit allow-list (`tests/test_v7_0_trace.py`), and every new
  view only reformats engine output — except D1's draw count.
- Governance: `git diff dcbcbc7..22be480` touches no protected model, frozen result or dataset (one new `SOURCE.md`
  only); no model status changed; proximity never grants applicability; missingness is never scored; nothing ranks
  treatments.
- Clean-checkout behaviour: all 128 V8.2-related tests pass from a fresh worktree; the dashboard and the four
  pages render without exceptions (browser checks).
- The new modules follow the house pattern (pure logic + thin `ui_*` view, lazy imports), and the documents' numbers
  checked here (80 metrics, 12 entries, suite counts) match the code.

## 6. Full test suite on the reviewed commit
Clean worktree at `22be480`, `bash scripts/run_suite_per_file.sh` (one process per file): 145 files, **2,426 passed,
0 failed, 3 skipped, 0 errors**. A passing suite is software correctness only, not scientific validation.

## 7. Recommended next step
Fix D1 and G3 first (small, high user value: consistent numbers and a connected journey), then G1/G4 (complete the
assessment record), then G2 and G6. Each is a focused change with existing tests to extend; none touches protected
assets or model status.

## 8. Bug hunt addendum (10 December 2026, not yet fixed)
Each item below was reproduced by a direct call or a reading of the code; none is fixed in this commit.

| # | Severity | Location | Defect |
|---|---|---|---|
| B1 | High | `site_profile._habitat_class` | Any stated habitat containing "marsh" (e.g. "freshwater marsh", "not marsh") becomes `salt_marsh`; at a Terrebonne point both models then read `validated_in_scope`. |
| B2 | High | `research_layers.locate` | Containment uses a 1.42 km radius from the block centre, not the 2 km square: 791 of 2,336 test points 0.2 km outside a block received that block's status. Proximity is treated as applicability. |
| B3 | High | `ui_results` ZIP button | `assessment_report.build_bundle` receives the UI run record, not the engine inputs: no coordinates and non-engine "request parameters", so the record cannot be reproduced. |
| B4 | Medium | `ui_multisite` | `ms_batch_result` survives Clear workspace and site edits; stale downloads remain offered. |
| B5 | Medium | `multisite._engine_summary` | n_draws=500 versus the Advisor's 3,000 (D1): same classes, different benefit bounds. |
| B6 | Medium | `multisite._engine_summary` | Stated habitat ignored; engine always runs `salt_marsh` without saying so. |
| B7 | Medium | `review_agreement._read` | A missing label counts as a disagreement (kappa 0.0 on a 3-item check) instead of incomplete. |
| B8 | Low | `ui_multisite` "Add one site" | CSV built with an f-string; a comma in any field corrupts the row. |
| B9 | Low | `multisite.batch_assessment` | The run cap counts successful runs only; failing sites never consume it. |
| B10 | Low | `assessment_report.to_zip` | Entries stored uncompressed. |
| B11 | Docs | V8.1 CHANGELOG, README, `V8_1_RELEASE_REPORT.md` | "Grand Bay PAH is now an extrapolation" overstates: with unknown oiling class `pah_decline_v1` remains `validated_in_scope`; only class-specific half-lives became extrapolations. |
| B12 | Docs | `docs/autonomous_v8_2/RESUME.md` | Permits a one-process suite run, contrary to CLAUDE.md §14. |
