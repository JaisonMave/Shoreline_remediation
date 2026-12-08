# Scenario Studio implementation handoff

## Continuation after Scenario Studio S1–S8.2 delivery

Stages S1–S8.2 are **committed and delivered** on `model_v5_5` (`aee7113` through `f4a65dc`).
Session notes below that mention *"uncommitted"* working trees describe their historical pre-commit states at the time each stage was verified.
The multi-point workspace editor UI was later removed from the dashboard (`80e09ac`, 4 December 2026); the quick view,
`?page=studio` links, the `scenario_studio` package and CLI replay remain. Records below that describe the editor UI are historical.
Active next-generation work (unified map & Scenario Studio shell, provenance badges & workspace exclusion/harm annotations, Bay Jimmy/`OR&R 42` observation-and-treatment infrastructure, `process_model_v3`, and multi-model ML + Gaussian-process residual benchmarks) continues in [CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md](./CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md) and [V6_IMPLEMENTATION_HANDOFF.md](./V6_IMPLEMENTATION_HANDOFF.md).

## S8 quick view: click any point (28 Nov 2026, historical pre-commit record; committed through `f4a65dc`)

The owner asked for this: select any map point and get a hypothetical scenario there in the simple format of the
Louisiana map journey, with an overall recommendation and continuous trajectories of the three processes.

Owner decisions taken in plan review:
1. **Starter values:** editable starter assumptions per shoreline type, labelled illustrative, not measured.
2. **Overall recommendation:** the Evidence Assessment habitat-level screening (`run_decision`), labelled not
   location-specific. Nothing from the trajectories feeds it.

Design, contract and limits: [SCENARIO_STUDIO_WORKSPACE.md, Stage S8](./SCENARIO_STUDIO_WORKSPACE.md#quick-view-click-any-point-stage-s8).

**Startup.** Branch `model_v5_5`, HEAD `4caa1b7`; S1-S7 are committed. Untracked `.vscode/`, `shoreline-iv21.bundle` and
`results/projection_baseline_session6/` were left alone. Nothing was staged, committed or pushed.

**Created:**
- `src/shoreline_remediation/scenario_studio/quick.py`: the pure builder, starter set `quick-starter/1`, applicability and
  habitat mapping.
- `src/shoreline_remediation/ui_click_map.py`: the Components v2 click-anywhere map.
- `src/shoreline_remediation/ui_scenario_quick.py`: the quick view.
- `tests/test_scenario_quick.py` (41 tests).

**Modified:**
- `ui_scenario_studio.py`:
  - the view switch (`MODE`, default quick);
  - `_set_mode`;
  - `_chart(markers=...)`.
- `dashboard.py`: keep-alive of the view and the quick-view keys.
- `tests/test_scenario_studio_ui.py`:
  - `studio()` now selects the workspace view;
  - 5 quick-view AppTests.
- Docs: this handoff, `SCENARIO_STUDIO_WORKSPACE.md`, `SCENARIO_STUDIO_ROADMAP.md`, `README.md`, `ROADMAP_STATUS.md`,
  `CHANGELOG.md`.
- Unchanged: `workspace.py`, `equations.py`, `retreat.py`, `editor.py`, `projections/`, `decision_pipeline.py`, every
  fixture, result and registry.

**Tests:**
- `python -m pytest -q tests/test_scenario_quick.py tests/test_scenario_studio_ui.py tests/test_ui_stage3.py
  tests/test_v54_shell.py -p no:cacheprovider`: 165 passed.
- Full suite in PowerShell, `python -m pytest -q tests --tb=line -p no:cacheprovider -rs`:
  - **1,615 executed: 1,613 passed, 0 failed, 2 skipped** (572.49 s);
  - the skips are the two NOAA PDF checks, as in every baseline;
  - the docs changed during the run, so `tests/test_current_status_docs.py` was rerun afterwards: 27 passed.

**Decision baseline** (`python -W ignore scripts/capture_projection_baseline.py --out <scratchpad>/baseline_s8`):
- The four reports differ only in the `version.source_tree*` provenance fields.
- `summary.json` differs only in the normalized hashes and the pre-existing "Explore future scenarios" expander.
- Classes and outcomes are identical.

**Browser verification.** Headless Chromium via Playwright, `streamlit run … --server.port 8770`, at **1440×900** and
**390×844**: **29 of 29 checks at each width**. Every screenshot had 0 exceptions and overflow 0, with no page or console
errors. Screenshots were inspected. Steps:
1. The map mounts and its tiles load.
2. A click on the Louisiana coast placed 29.8795, -89.9636. Salt marsh showed the habitat-level assessment and three tabs.
   The retreat chart showed 10.00 / 8.50 / -1.50 m.
3. Jump to Western Europe, click, then sand beach: the cover tab reads "not vegetated".
4. Reference rate 2 gave 20.00 m, labelled "Your value", and the assumptions section stayed open.
5. Exposed rocky shore asked for a retreat rate.
6. Mangrove showed the abstention.
7. Typed coordinates placed -33.86, 151.21 (Sydney).
8. "Open in the workspace editor" opened the editor.
9. "Open the full assessment" opened `?page=site`.

**Defects found in the browser and fixed:**
- Carto raster tiles return an "API key required" image (they answer HTTP 200). The map now uses darkened OpenStreetMap
  tiles; the tile URL is `ui_click_map.TILE_URL`.
- The assumptions expander collapsed after an edit, because its label contained a changing count. The label is now
  constant.
- Monthly point markers made the lines look dotted. The quick view draws plain lines.
- The intervention-timing note listed cover on unvegetated shores.

**Not verified:**
- real touch devices, browsers other than Chromium, and screen readers;
- OpenStreetMap tile-policy compliance for a public deployment (an owner decision).

**Limits:**
- The cover reference is constant: there is no recovery-curve equation.
- Intervention timing is fixed in the quick view and edited in the workspace editor.
- One point per quick scenario.
- The screening is habitat-level only.

**S8.1 (same day, owner request "do everything"):**
- **Done:**
  - one-at-a-time assumption-range bands and a drivers table;
  - treatment comparison of up to 3 techniques from the screening list, with status annotations and exclusion warnings;
  - editable intervention timing;
  - a one-page HTML summary;
  - a shareable link.
- **Files:** `scenario_studio/quick.py` (arms, timing, `ranges`, `summary_html`) and `ui_scenario_quick.py` (rewritten
  page); 18 new tests in `tests/test_scenario_quick.py` and `tests/test_scenario_studio_ui.py`.
- **Tests:** `python -m pytest -q tests/test_scenario_quick.py tests/test_scenario_studio_ui.py -k quick -p
  no:cacheprovider`: 63 passed. The full-suite result is recorded below once finished.
- **Browser:** `browser_s81.py` (scratchpad) at 1440×900 and 390×844 passed 14 of 14 checks at each width:
  - the shared link placed the point and shoreline type;
  - the range note, bands and drivers table appear;
  - manual removal and mechanical removal were compared, with the exclusion warning;
  - the summary download had no script and contained the excluded status;
  - the ranges can be hidden.
- **Defect found and fixed:** the range bands were not drawn while they shared a colour encoding. A stale server also hid
  the fix until it was restarted, so restart Streamlit after editing the component or chart modules.
- **Not done:**
  - recovery-shaped equations: logistic cover recovery and decaying excess retreat. They need new equation contracts in
    `equations.py`, runner dispatch, domain checks, hand-calculated fixtures and analysis compatibility, and they were
    deliberately not rushed;
  - two points side by side.

**S8.2 recovery-shaped curves (same day):**
- **Done:**
  - `equations.py`: `RETREAT_DECAYING_EXCESS` and `COVER_LOGISTIC_RECOVERY`, `EQUATION_LABELS`;
  - `recovery.py` (new);
  - `retreat._dispatch`;
  - `workspace.readiness` notes;
  - `editor.set_equation` and the `equation` argument of `_new_scenario`;
  - `ui_scenario_studio.py`: `PARAM_TEXT`, `ENDPOINT_TEXT`, `_chart_caption`, and a tolerant rate column in the retreat
    comparison;
  - quick view: `quick.py` (shapes, `EQUATION_STARTERS`, `quick-starter/2`) and the shape selector in
    `ui_scenario_quick.py`.
- **Hand checks:**
  - retreat: 10.590443 m reference and 9.090443 m with the intervention at 10 years;
  - cover: 79.6709 % and 79.8659 %.
- **Earlier S8 and S8.1 tests:** they now pin the first equation versions (`LIN`) explicitly. The edit AppTest uses
  `background_rate` (10.59 → 15.59 m).
- **Tests:** `python -m pytest -q tests/test_scenario_quick.py tests/test_scenario_studio_ui.py -k quick -p
  no:cacheprovider`: 77 passed.
- **Browser** (`browser_s82.py`, scratchpad), at 1440 and 390:
  - the default curves are recovery-shaped (10.59 m; 79.67 %);
  - switching to the constant rate gives 10.00 m;
  - the workspace editor opens with the new equations;
  - no exceptions, overflow or page errors.
  - Two script checks could not read the selected shape (it lives in the input value). The shape labels were confirmed
    from the screenshots.
- **Not changed:**
  - evidence adoption still targets only `retreat_piecewise_rate/1`; it reports an `equation` incompatibility for the
    decaying version;
  - the workspace editor has no shape selector, so new equations arrive through the quick view or an import.

**Next precise task:**
1. Owner review of S8, S8.1 and S8.2 in the browser; commit only on authorisation.
2. Optional: a curve-shape selector in the workspace editor, and two points side by side in the quick view.
3. Then the existing deferred item: Evidence Assessment exclusion and harm annotations.

## Earlier state (S1-S7)

Direction authorized 27 November 2026; roadmap and instruction updates complete.
**S1-S7 are implemented and tested** (27 Nov 2026, uncommitted):
- S1 workspace contract; S2 multi-point retreat calculation; S3 page; S4 optional evidence and deliberate adoption;
- S5 hypothetical vegetation-cover and soil-concentration scenarios;
- S6 sensitivity, comparisons, weighted summaries and report;
- S7 command-line replay, run folders and verification against browser downloads.

Verification and status:
- S3-S7 were checked in a real browser (headless Chromium via Playwright) at 1440×900 and 390×844.
- In S7 the actual browser downloads were replayed by the CLI and verified as matching.
- **The upgrade is ready for owner review.** It is not an operationally validated release: Scenario Studio outputs are
  hypothetical arithmetic on stated assumptions, and no model was promoted.
- Still deferred and not done: the Bay Jimmy observation adapter, and Evidence Assessment exclusion and harm annotations.
  The page and report now say explicitly that assumed interventions are not screened.
- Adoptable evidence exists for Grand Bay only. Other study locations are context only, by design of the evidence.

Contract, calculation, page and CLI reference: [SCENARIO_STUDIO_WORKSPACE.md](./SCENARIO_STUDIO_WORKSPACE.md).
Start with [SCENARIO_STUDIO_ROADMAP.md](./SCENARIO_STUDIO_ROADMAP.md).
The implemented baseline is [V5.5](./V5_5_UPGRADE_HANDOFF.md), local branch `model_v5_5`,
HEAD `5dc500e`. No branch was created or changed; nothing was staged, committed or pushed.

## Next precise task (owner review, then the deferred annotation)

1. **Owner review** of the S1-S7 working tree using the summary below.
   - Decide whether the proposed commit sequence is acceptable.
   - Commit only on explicit authorisation.
2. **Then the highest-value deferred item:** Evidence Assessment exclusion and harm annotations next to assumed
   interventions (annotations only, never permissions).
   - Read the screening table that `assessment_screening` / the inventory already uses for the scenario's habitat.
   - Show any exclusion or harm warning for an intervention whose name the user maps explicitly to a technique. Never
     infer a technique from a free-text name.
   - Record the annotation in the report and manifest, outside every identity.
   - Keep the S7 "not screened" wording until it exists.
3. **Later, separately scoped:** the Bay Jimmy observation adapter (Zengel field positions and aerial rates);
   real-device, touch and non-Chromium checks; joint sensitivity only with an explicit design decision.

## Owner-review summary (S1-S7)

**Software status (implemented and tested; not scientific validation):**
- **Hypothetical calculation:** a multi-point workspace with three equations (retreat, cover, concentration), each with
  its own contract and domain checks.
- **Evidence:** optional evidence with deliberate adoption, Grand Bay only.
- **Analysis:** one-input-at-a-time sensitivity, compatible comparisons, opt-in weighted summaries and an HTML report.
- **Replay:** the command line replays into run folders and verifies against downloads.
- **Evidence Assessment** is unchanged. Its decision-baseline comparison differs only in the documented provenance
  fields.

**Scientific status (unchanged by S1-S7):**
- No model was promoted. No benchmark was rerun or rescored. No validation result changed.
- Scenario Studio outputs are conditional arithmetic on user assumptions:
  - The reference is user-defined, not measured natural recovery.
  - Intervention effects are assumptions and are not screened in Scenario Studio.
  - Sensitivity is not an interval, a probability or a joint range.
  - A weighted summary is not an area estimate or a mass.
- The V5.5 limits (F5, D32, F11 replay, oil-excess and sand-beach experimental status, mangrove scope, no expert review,
  unverified NOAA crosswalks) remain in the [V5.5 register](./V5_5_UPGRADE_HANDOFF.md#open-task-register).

**Remaining software blockers for a release (none block owner review):**
- Evidence Assessment exclusion and harm annotations are missing. They are covered for now by explicit "not screened"
  wording, which is a limitation, not a fix.
- Not verified: real touch devices, browsers other than Chromium, and screen-reader use. The text status summaries and
  `alt` texts are present.
- Full-precision JSON verification across platforms is untested. Last-digit floating-point differences on another
  platform would be reported as mismatches, never tolerated silently.

**Proposed commit sequence** (dependency order; each step's tests pass on its own files; nothing has been staged):
1. **Owner's direction and instruction changes:** `AGENTS.md`, `CLAUDE.md`, `docs/ROADMAP.md`,
   `docs/ARCHITECTURE_FOUNDATION.md`, `docs/V5_5_UPGRADE_HANDOFF.md`. These are the owner's own edits; review them
   separately.
2. **Scenario contract and calculation core:**
   - `scenario_studio/__init__.py`, `equations.py`, `workspace.py`, `retreat.py`, `cover.py`, `concentration.py`;
   - `examples/scenario_studio/*.json`;
   - `tests/test_scenario_workspace.py`, `tests/test_scenario_retreat.py`.
   `retreat.py` dispatches to the S5 equations and `workspace.py` carries the S5/S4 optional fields, so S2 and S5 cannot
   be separated without rewriting the files.
3. **Editing and optional evidence:** `scenario_studio/editor.py`, `evidence.py`, `tests/test_scenario_editor.py`,
   `tests/test_scenario_evidence.py`, `tests/test_scenario_endpoints.py` (the endpoint tests use the editor).
4. **Analysis layer:** `scenario_studio/analysis.py`, `sensitivity.py`, `compare.py`, `report.py`,
   `tests/test_scenario_sensitivity.py`.
5. **Replay and CLI:** `scenario_studio/replay.py`, `__main__.py`, `tests/test_scenario_cli.py`.
6. **Page and navigation:** `src/shoreline_remediation/ui_scenario_studio.py`, `dashboard.py`, `ui_nav.py`,
   `tests/test_scenario_studio_ui.py`, `tests/test_ui_stage3.py`, `tests/test_v54_shell.py`.
7. **Status documentation:** `README.md`, `CHANGELOG.md`, `docs/ROADMAP_STATUS.md`, `docs/SCENARIO_STUDIO_ROADMAP.md`,
   `docs/SCENARIO_STUDIO_HANDOFF.md`, `docs/SCENARIO_STUDIO_WORKSPACE.md`.
   `CHANGELOG.md`, `README.md` and `docs/ROADMAP_STATUS.md` also contain earlier owner edits from step 1's session, so
   review their diffs as a whole.
- Leave alone, unrelated to this work: `.vscode/`, `shoreline-iv21.bundle`, `results/projection_baseline_session6/`.

## S7 replay, run-folder and verification decisions

- **Entry point:** `python -m src.shoreline_remediation.scenario_studio` with `validate`, `run` and `verify`. It mirrors
  the `projections` CLI conventions: a new output directory, a `running` manifest first, exit codes 0-4 plus 5 for
  verification mismatch.
- **One artifact builder:** `replay.artifacts` is shared by the page's report bundle and the CLI. That is what makes
  browser downloads and CLI files comparable byte by byte.
- **Snapshot consistency:** "Prepare report" now evaluates the snapshot with `replay.evaluate`.
  - Browser finding: a sensitivity result stays valid when an unrelated scenario is added, because its identity covers
    only varied scenarios. But its record embedded the earlier workspace and analysis identities, and the old bundle
    shipped it next to the newer snapshot. The CLI verification flagged exactly those fields; all values matched.
  - The sensitivity panel now says when its own download names an earlier workspace state.
- **Verification classes:**
  - calculation content: data files and records, which must be identical;
  - display content: the report outside its delimited blocks, which must be identical;
  - runtime metadata: only seven listed fields, plus the delimited report runtime block, may differ;
  - the source recheck block is reported separately.
  No tolerance: same code on the same platform is deterministic. A cross-platform difference would be reported, not
  absorbed.
- **Source recheck:** `--evidence-root` (or missing evidence files) changes only the recheck status. Adopted values are
  replayed from the saved input, and the replay still verifies as matching.
- **Incomplete work** is never success. A scenario not calculated, a perturbation not evaluated, a comparison not made or
  a summary withheld gives outcome `incomplete` and exit 3, with every reason in the manifest, the report (sensitivity
  INCOMPLETE) and the console. An available-case summary counts as produced, with its omissions disclosed.
- **Review fixes:**
  - unevaluated ranges are kept in the display order;
  - explicit event-state validation in `compare.align`, so pre never pairs with post and malformed states are
    `incompatible`;
  - keyed weighted means;
  - keyed, state-tracking expanders (start/import, add a point, evidence, result check), each found collapsing in the
    browser;
  - a text status summary for scenarios that are not calculated;
  - scrollable report tables;
  - "not screened" wording in the intervention settings and report limitations.

## S7 session record (27 Nov 2026)

**Startup and preservation.**
- Branch `model_v5_5`, HEAD `5dc500e`. All uncommitted S1-S6 and owner instruction work was preserved.
- Nothing was staged, committed or pushed, and no raw data was downloaded.
- `git diff HEAD -- results data models protocols` is empty. Registry, model, protocol and freeze files are unchanged.
- The set of modified tracked files equals the set at session start.

**Created:**
- `src/shoreline_remediation/scenario_studio/replay.py`
- `src/shoreline_remediation/scenario_studio/__main__.py`
- `tests/test_scenario_cli.py` (35 tests)

**Modified:**
- `scenario_studio/sensitivity.py`: `display_order` keeps unevaluated ranges.
- `scenario_studio/compare.py`: `AlignmentError` with explicit event-state checks; keyed weighted means.
- `scenario_studio/report.py`: delimited runtime and source-recheck blocks; the not-screened limitation; scrollable
  tables.
- `scenario_studio/__init__.py`: docstring.
- `ui_scenario_studio.py`:
  - the report bundle is evaluated by `replay.evaluate` and `replay.artifacts`, with nine downloads and a CLI hint;
  - the stale-record caption in the sensitivity panel;
  - keyed expanders;
  - a text status summary for failed scenarios;
  - not-screened wording;
  - tolerant summary-table keys.
- `tests/test_scenario_studio_ui.py`: 1 test for the bundle snapshot identity.
- Docs: this handoff, `docs/SCENARIO_STUDIO_WORKSPACE.md` (S7 section), `docs/SCENARIO_STUDIO_ROADMAP.md`, `README.md`,
  `docs/ROADMAP_STATUS.md`, `CHANGELOG.md`.

**Tests (final tree):**
- `python -m pytest -q tests/test_scenario_cli.py tests/test_scenario_sensitivity.py tests/test_scenario_studio_ui.py -p
  no:cacheprovider`: 110 passed. The bundle-identity UI test was added after this run and passed in its own run.
- Full suite in PowerShell, `python -m pytest -q tests --tb=line -p no:cacheprovider -rs`: **1,569 executed, 1,567 passed,
  0 failed, 2 skipped** (548.66 s). The skips are the two NOAA PDF-transcription checks (`pdftotext` not installed), as in
  every earlier baseline. Up from 1,531: 35 CLI tests and 1 page test. Documentation was edited while this run was in
  progress; afterwards `python -m pytest -q tests/test_current_status_docs.py -p no:cacheprovider` gave 27 passed.

**Decision baseline** (`python -W ignore scripts/capture_projection_baseline.py --out <scratchpad>/baseline_s7`):
- All four reports differ from `results/projection_baseline` only in `version.source_tree`,
  `version.source_tree_changes` and `version.source_tree_scope`.
- `summary.json` differs only in the derived normalized hashes and the pre-existing "Explore future scenarios" expander,
  as in S3-S6.
- The reference was not regenerated. v1/v2 projection identities are covered by the full suite (`test_whatif_replay.py`
  and others), and `runner.CODE_FILES` excludes the Scenario Studio package (tested).

**Browser verification.**
- Tool: headless Chromium via Playwright against `streamlit run … --server.port 8769`, run on the final code at
  **1440×900** and **390×844**.
- Each width: **33 of 33 checks passed**, 15 app screenshots plus 2 report-render screenshots. Every app screenshot had 0
  exception elements and page overflow 0, and the downloaded report rendered with overflow 0. No page errors, no console
  errors, and the server log showed only the existing openpyxl warnings.
- Screenshots and downloads were inspected; they are temporary, in the session scratchpad.
- Journey A (points):
  1. Grand Bay demo opened.
  2. An invalid import was refused and the active workspace kept.
  3. South was selected through the list, and west by clicking its computed map position.
  4. West was renamed; the scenario's point selection showed the new name with the ID kept.
  5. A custom location was created with no evidence. Two points were added and one removed; the removed point left the
     scenario and the remaining point calculated.
- Journey B (evidence):
  1. Site BHM, cutoff 2015-06-11 and target 2016-11-07 were inspected, with availability from 2016-11-07.
  2. The rate was adopted into north as a transfer assumption, with origin "Adopted from cited evidence". West 2.5 and
     south 0.4 were unchanged.
  3. Anchor coordinates were adopted separately into south; the rate was unchanged.
  4. Editing north to 1.5 showed "edited after adoption". The downloaded workspace kept value 1.5, origin
     `user_assumption`, an adoption record with status `user_modified` and adopted value 1.319758, and the south
     coordinate method `evidence_adopted`.
- Journey C (endpoints): imported cover plus chemistry workspace.
  1. Chemistry event rows 76.568542 (pre) and 48.284271 (post) were read from the downloaded CSV.
  2. Signed cover effect: 60 % - 20 points = 40 % at the peak.
  3. The dry vs wet chemistry comparison was refused (`mass_basis`).
  4. A peak change of +70 points showed the text status "Outside the equation's domain … reaches 110 % at the peak date".
  5. Switching an endpoint left an empty cover input and no concentration field.
- Journey D (analysis):
  1. Four ranges, including a zero-width range and a deliberately non-finite one, gave status INCOMPLETE with "7
     evaluated … 1 not evaluated".
  2. A bound edit showed "out of date".
  3. A compatible variant comparison was made.
  4. A weighted summary was shown with visible weights. Adding a variant left the sensitivity current.
  5. Removing south from the scenario withheld the summary and marked the prepared report as an earlier snapshot.
- Journey E (downloads and replay):
  1. Downloaded:
     - from Results: the results CSV and the result manifest;
     - from the save panel: the workspace JSON and the workspace-plus-analysis JSON;
     - from the sensitivity panel: its JSON;
     - all nine report-bundle files.
  2. In-app checks: the result manifest "matches this calculation", and the sensitivity record "matches this
     evaluation". The sensitivity check was the first browser exercise of that popover.
  3. The downloaded report had no script tag, showed INCOMPLETE and carried the not-screened limitation.
  4. **CLI replay in a fresh process** of the downloaded `analysis_export.json`, with the other 12 downloads as
     references: **exit 3** (completed but incomplete, as requested: `rng-4:high` calculation_error) and **verification
     matches on all 12 files**.
     - Byte-identical: `results.csv` (twice), `sensitivity.csv`, `analysis_results.json`, `workspace.json` (twice),
       `analysis.json`.
     - Identical except `exported_at`: `results_manifest.json` (twice), `sensitivity.json`, and the save panel's
       analysis export.
     - Report identical outside its runtime block; source recheck matches.
- Journey F (Evidence Assessment): Home → Bay Jimmy worked example → Run assessment. No exceptions; the assessment report
  HTML downloaded (27,610 characters) with its recommendation section.
- **Defects found in the browser and fixed:**
  - the stale sensitivity identity in the report bundle;
  - collapsing start/import and add-point expanders;
  - the domain failure readable only on a canvas;
  - report overflow at 390 px (729 px).
  The 1440 and 390 runs above are on the final code.
- **Not verified:** real touch input, real devices, browsers other than Chromium, and screen readers.

**Remaining limitations:** as listed in the owner-review summary and under the S6 record below.

## S6 sensitivity, comparison, summary and report decisions

- **Separate analysis document, not workspace fields.** The S5 handoff proposed an optional `range` on each input and
  weights stored in the workspace. Instead, S6 adds `shoreline-scenario-analysis/1` (`scenario_studio/analysis.py`), for
  three reasons:
  - Any workspace field, even written only when present, would enter `input_identity` and `scenario_input_sha256` once
    present, and so change central calculation IDs.
  - A separate document keeps every central identity unchanged.
  - A user can explore bounds without editing the workspace.
  Workspace, workspace-export and analysis-export files all import through `analysis.parse_text`; S1-S5 files get an
  empty analysis.
- **Central value** is read from the workspace, not stored in the range. A central-input edit changes
  `sensitivity_sha256` (it includes each varied scenario's `scenario_input_sha256`), so old results go stale. Bounds
  that no longer contain the new central value give `invalid_range` per perturbation.
- **Domain checks** are not a second copy. Each perturbed document runs through `workspace.from_dict` and `retreat.run`.
  - A static domain violation (half-life <= 0, fraction > 1, background > initial) is `invalid_input`.
  - A trajectory violation (cover outside 0-100 %) is `domain_error`.
  - Overflow is `calculation_error`.
  - Structural config errors (missing or unordered bounds, bad origin, duplicate targets) raise `AnalysisError` before
    anything runs.
- **Perturbed origin:** the range's origin. An adopted input becomes `user_modified` context with its `source_ref` kept,
  as an edit would. The run record keeps the input's original origin and source.
- **Duplicate bounds** (equal to the central value) reuse the central result: status `same_as_central`, same
  calculation ID and rows.
- **Independence check:** every evaluated run verifies that the other points' rows equal the central rows
  (`other_points_unchanged`). The CSV therefore exports rows at the varied point only.
- **Summary temporal support:** the scenario end date. Quantities are reference, intervention and their difference.
  Min/max and "from" are computed from evaluated values, and ties list every run.
- **Display order:** largest evaluated spread first, ties share a position (rounded to 12 decimal places), and
  incomplete ranges are last and unranked. Labelled a display convention.
- **Workload limits:** 30 ranges, 40 calculated runs and 1,000,000 estimated rows. The plan is shown before running.
  `MAX_RUNS` was set below `2 × MAX_RANGES` so the limit can actually bind.
- **Comparisons:** structural compatibility (endpoint, equation, unit, chemistry metadata, arm, cross-point absolute
  retreat) is reported before calculation status. This was found by an AppTest; earlier, an uncalculated cover scenario
  showed "unavailable" instead of "not comparable".
  - Common time: shared dates only, with event pre/post matched by side.
- **Aggregation:** within one scenario, so the date grid is shared and no time alignment is needed.
  - Retreat defaults to change from initial; absolute values need a `shared_datum`.
  - The default policy is `withhold`. `available_case` discloses omissions and renormalised weights.
- **Report:** built from the snapshot only; on the page it is frozen at "Prepare report". HTML is escaped, with no script,
  forms or links. Identities are listed with `workspace`/`analysis` prefixes, since one dict had overwritten the other's
  `identity_policy` (fixed after the browser check).
- **UI state:**
  - The four analysis sections are keyed, state-tracking expanders (`on_change="rerun"`).
  - Range IDs come from a session counter, so a removed ID is not reused in the session. The first summary in a session
    can therefore be `agg-5`; this is cosmetic.
  - Aggregation widgets carry an `ag|<id>` revision.

## S6 session record (27 Nov 2026)

**Startup and preservation.** Branch `model_v5_5`, HEAD `5dc500e`. The instruction and roadmap changes and the S1-S5 work
were preserved. Nothing was staged, committed or pushed. `git diff HEAD -- results data models protocols` is empty; no
registry, protocol or frozen artifact changed. The set of modified tracked files is the same as at session start.

**Created:**
- `src/shoreline_remediation/scenario_studio/analysis.py`
- `src/shoreline_remediation/scenario_studio/sensitivity.py`
- `src/shoreline_remediation/scenario_studio/compare.py`
- `src/shoreline_remediation/scenario_studio/report.py`
- `tests/test_scenario_sensitivity.py` (41 tests)

**Modified:**
- `src/shoreline_remediation/ui_scenario_studio.py`:
  - S6 state keys, and analysis reset on workspace replacement;
  - import through `analysis.parse_text`;
  - the "Sensitivity, comparisons and summaries (optional)" section;
  - analysis download in the save panel;
  - formula caption.
- `tests/test_scenario_studio_ui.py`: 7 S6 AppTest tests.
- Docs: this handoff, `docs/SCENARIO_STUDIO_WORKSPACE.md` (S6 section), `docs/SCENARIO_STUDIO_ROADMAP.md`, `README.md`,
  `docs/ROADMAP_STATUS.md` and `CHANGELOG.md`.
- Unchanged: `workspace.py`, `equations.py`, `retreat.py`, `cover.py`, `concentration.py`, `editor.py`, `evidence.py`,
  `projections/` and every fixture.

**Tests:**
- `python -m pytest -q tests/test_scenario_sensitivity.py -p no:cacheprovider`: 41 passed.
- `python -m pytest -q tests/test_scenario_sensitivity.py tests/test_scenario_studio_ui.py tests/test_scenario_endpoints.py
  tests/test_scenario_workspace.py tests/test_scenario_retreat.py tests/test_scenario_editor.py tests/test_scenario_evidence.py
  tests/test_ui_stage3.py tests/test_v54_shell.py -p no:cacheprovider --tb=short -rs`: 336 passed, 0 failed, 0 skipped
  (run before the final report-identity assertion was added; the S6 file was rerun afterwards: 41 passed).
- Full suite in PowerShell, `python -m pytest -q tests --tb=line -p no:cacheprovider -rs`: **1,533 executed, 1,531
  passed, 0 failed, 2 skipped** (564.22 s). The skips are the two NOAA PDF-transcription checks, as in the baseline. The
  increase from 1,483 is the 48 new S6 tests. This run started before the final one-line report assertion was added to an
  existing S6 test (which was then rerun: 41 passed).

**Decision baseline** (`python -W ignore scripts/capture_projection_baseline.py --out <scratchpad>/baseline_s6`):
- The four reports differ from `results/projection_baseline` only in `version.source_tree`, `version.source_tree_changes`
  and `version.source_tree_scope`.
- `summary.json` differs only in the derived normalized report hashes and the pre-existing "Explore future scenarios"
  expander (26 to 27 expanders), as in S3-S5.
- The reference was not regenerated.

**Browser verification.**
- Tool: headless Chromium via Playwright against `streamlit run … --server.port 8769`, run on the final code at
  **1440×900** and **390×844**. Each run had 32 scripted checks, all passed, and 16 screenshots, all with 0 exception
  elements and page overflow 0. No page errors.
- Screenshots and downloads were inspected. The server log showed only the existing openpyxl warnings. Scripts,
  screenshots and downloads are temporary, in the session scratchpad.
- Steps checked (numbers refer to the S6 request):
  1. **Retreat (1, 5):** Grand Bay demo, calculated. North retreat rate 0.5-2.0 m/yr gave intervention 8.5 / 3.5 /
     18.5 m. West rate change -2-0 gave difference -6 / 0 m (signed changes -3 / +3). Values were read from the
     downloaded sensitivity JSON.
  2. **Zero width (4):** South rate 0.4-0.4 gave both runs `same_as_central`. The plan read "6 perturbations: 4 to
     calculate, 2 equal to the central value" before running.
  3. **Stale results (10):** editing rng-1 high to 2.5 showed "Sensitivity results are out of date", and the results
     were hidden.
  4. **Comparison (6):** a variant was compared on 33 shared rows.
  5. **Weighted summary (8):** equal-point mean of the intervention change, 11.5000 m at 2036, with visible weights.
  6. **Report (11):** downloaded HTML (no script tag; contains the method label, "not a confidence interval", the
     common-time rule, "Equal-point mean", run IDs, revision text and limitations; no local path). Analysis export
     downloaded.
  7. **Missing point (9):** South was removed from the scenario's points and the scenario recalculated. The summary
     showed "Withheld: positive-weight point(s) unavailable: gb-pt-south". The report showed "from an earlier snapshot".
  8. **Replay (12, 13):** the analysis export was imported ("3 range(s), 1 comparison(s) and 1 weighted summary"),
     recalculated and rerun. The sensitivity CSV was **byte-identical** (31,166 bytes).
  9. **Custom workspace without evidence (14):** imported and calculated (cover plus three chemistry scenarios).
  10. **Vegetation (2):** peak change -20-70 points gave low `calculated` and high `domain_error` ("reaches 110 % at the
      peak date"). The status read INCOMPLETE with "5 evaluated, 1 not evaluated", and rng-1 was "not ranked".
  11. **Chemistry (3):** background 10-30 mg/kg gave end values 12.8125 / 32.1875. Half-life 1-4 yr gave 20.078125 /
      34.1421356.
  12. **Incompatible chemistry (7):** dry vs wet was refused with "'mass_basis' differs". Dry f = 0.5 vs dry f = 0.25 was
      compared.
  13. **Evidence Assessment:** opened with no exceptions.
- **Defects found in the browser and fixed:**
  - Analysis sections collapsed when a status message appeared above them on a rerun. They are now keyed,
    state-tracking expanders.
  - The envelope band was not drawn (a shared color encoding with an `order` channel on the area). It is now one
    explicitly coloured band per arm.
  - At 390 px the summary and comparison tables hid their numbers. Columns were reordered, numbers first.
  - An Arrow serialization fallback was logged for the mixed int/text `Position` column. It is now text.
- **Not verified:** real touch input, browsers other than Chromium, the in-app sensitivity-record replay popover (the
  function is unit-tested), and the S3-S5 journeys as separate browser regressions. Their steps are partly covered by
  this journey and fully by AppTest.

**Remaining limitations:**
- One-at-a-time only: no joint, corner or sampled sensitivity, and no interaction effects.
- Summary quantities are at the scenario end date only; envelopes cover every date.
- Ranges vary one point's input; there is no "same range at all points" shortcut.
- Comparisons and summaries are computed live from current central results. They are frozen only inside a prepared
  report.
- Aggregation is within one scenario. Comparison text matching for chemistry metadata is exact, so "PAH" and "PAHs"
  differ.
- Plus the S5 limitations below, and the deferred adapter and annotation items.

## S5 endpoint decisions

- **Schema:** `shoreline-scenario-workspace/1` with optional, written-only-when-present `endpoint_metadata`,
  `intervention.peak_date` and an empty `end_date` for instantaneous events. Every earlier document and identity is
  unchanged, and a test reproduces the pre-S5 retreat calculation ID `6e2c12769e9065d5`.
- **Contracts:**
  - Parameter domains (`lo`, `hi`, open bounds) and metadata-gated parameters (`half_life` only under
    `first_order_half_life`) live in `equations.py`.
  - `soil_contaminant_concentration` is a new generic endpoint. The catalogue's Bay Jimmy `soil_tpah` stays planned, and
    the planned-endpoint tests now use it.
- **Vegetation:** reuses `projections.cover.difference` unchanged, because the semantics match. Domain checks happen at
  the event boundaries, and a violation gives the per-scenario status `domain_error`.
- **Chemistry:** a new minimal function, because `projections.pah` reduces the total concentration with a zero
  background. The reduction applies to the excess above background, and the event date has `pre` and `post` rows.
- **Runner:** dispatch by equation, with each equation's own runner version. Retreat keeps its version, so its IDs are
  unchanged.
- **Metadata:** missing chemistry metadata gives `missing_inputs` per scenario, not a workspace error. Changing the
  concentration unit clears values instead of converting them.
- **UI:**
  - The endpoint chooser and the endpoint switch never carry values across endpoints.
  - Scenario-level widgets carry a scenario revision, extending the S4 browser-state fix.
  - Results tables are grouped by endpoint and unit.
- **Threshold wording:** the Grand Bay 100 m on-site threshold is now documented as an operational UI matching
  convention, not a validated transfer threshold.

## S4 evidence decisions

- **Candidates:**
  - Grand Bay rates are one per (site, cutoff, target) from `pairs.csv` rule C. There is no site default and nothing is
    preselected.
  - A record is available from its target date, because the transect selection depends on the target survey.
  - Anchors are study-context coordinates (NAD83 / UTM 16N converted to WGS84, about 1 m difference).
  - Rule A, rule B, two-survey pairs and site errors are context only.
- **Compatibility:**
  - Hard blocks: endpoint, equation, unit, sign, value, metadata.
  - Explicit-transfer codes: `temporal_before_availability`, `spatial_offsite` (> 100 m), `habitat_mismatch`,
    `different_location`.
- **Contract:** an optional `adoption` record on inputs and coordinate provenance, written only when present, so S1-S3
  identities are unchanged. `as_adopted` requires the unchanged value and origin `evidence_adopted`; `user_modified`
  requires `user_assumption` (or `user_placed`).
- **Other locations:** Guadalete and the international and Bay Jimmy cases are context only. GV-1.0 map-edition stability
  is never offered as a rate. Custom locations have no adapter.
- **Browser-found defect (fixed):** deleting a widget's session state does not reset the browser's widget. Input and
  coordinate widgets now carry a revision in their key, so adoption, clearing and origin changes redraw them. The map
  key includes the selected point, and a map pick reruns once so highlights agree.
- **Deferred (not done):**
  - an adapter for Bay Jimmy's observed Zengel rates;
  - Evidence Assessment exclusion and harm annotations next to assumed interventions;
  - optional `pyproj` cross-checks in production. The tests do them when `pyproj` is installed.

## S3 page decisions

- **Page:** id `studio`, label "Scenario Studio", second in the navigation. "scenario" already names legacy and Bay
  Jimmy features. `tests/test_ui_stage3.py` pins the page registry and was updated deliberately; no existing page id,
  label or title changed.
- **Layers:** `editor.py` is pure editing and `ui_scenario_studio.py` is presentation only. `retreat.run` is the only
  calculation. The new `retreat.run_csv_text` and `retreat.compare_record` are additive.
- **State:**
  - Widget keys combine a generation counter with stable IDs.
  - Keyed widgets whose draft value can change elsewhere (point and scenario selectors, and the scenario point
    multiselect) are synced from the draft before rendering.
  - Removing a point purges its keys.
  - Results carry their `input_sha256`; a mismatch hides them and downloads stay tied to their snapshot.
- **Selection:** map-click selection is implemented with `pydeck` `on_select`. It was browser-verified in S4 at both
  widths, by clicking the computed canvas position of a point.

## S2 calculation decisions

- `retreat.py` reuses `projection.additional_retreat`, `projection.sample_dates` and
  `recovery_trajectories.decimal_year` unchanged.
- `whatif.two_arms` is not reused. It needs a Bay Jimmy anchor and is called after screening.
  It also refuses negative treated rates, which this contract treats as assumed advance.
- Execution is per scenario; an invalid workspace raises `WorkspaceError`. Every request gets one of:
  `calculated`, `missing_inputs`, `endpoint_not_implemented`, `unknown_scenario` or
  `calculation_error`. Only `calculated` has rows, and only complete rows.
- Rows are ordered by scenario, point, date, then arm, and carry no display names. Intervention
  start and end dates are added to the grid when they fall strictly inside the horizon.
- `calculation_id` covers the runner version, the equation and `scenario_input_sha256`, a new
  additive function in `workspace.py`. Workspace input identities are unchanged. Runtime
  provenance is a separate block of `result_record`.

## S1 contract and architecture decisions

- Schema `shoreline-scenario-workspace/1`; export envelope `shoreline-scenario-workspace-export/1`;
  identity policy `scenario-workspace-input-identity/1`; first equation `retreat_piecewise_rate/1`.
- New package `src/shoreline_remediation/scenario_studio/`, not `projections/`. The reason:
  `runner.CODE_FILES` globs every `projections/*.py` into `code_sha256`, so a module there would
  change the code identity recorded by every v1/v2 run. The package reuses `projections.catalogue`
  (endpoint names, cadences, evidence IDs) and `projections.spec.Unsupported`. It reads study
  points from `benchmark_evidence`/`intl_cases` and habitats from `habitat.py`.
- Invalid input raises `WorkspaceError`, listing all problems with paths. A well-formed but
  incomplete or not-yet-implemented request is reported by `readiness()` (`missing_inputs` /
  `endpoint_not_implemented`). Null with `missing_reason` is never zero.
- Origins are `observed`, `derived`, `evidence_adopted`, `user_assumption` and
  `demonstration_fixture`. Observed values are allowed only at `observed_station` points.
  Intervention effects must be assumptions. Centroids cannot be stations.
- Input identity excludes display text and order, so rename/reorder is invariant. Document
  digest and runtime provenance are separate. Import is JSON-only, with limits, duplicate-key
  and NaN rejection, and inert URLs/locators.

## Open implementation register

| Item | State | Next action / dependency |
| --- | --- | --- |
| S1 Contract | **Implemented and tested** (uncommitted) | Owner review |
| S2 Retreat runner | **Implemented and tested** (uncommitted) | Owner review |
| S3 Multi-point workspace | **Implemented, tested, browser-checked at 1440 and 390 px** (uncommitted) | Owner review; map click browser-verified in S4 |
| S4 Evidence adapters | **Implemented, tested, browser-checked at 1440 and 390 px** (uncommitted) | Owner review; deferred items listed under S4 decisions |
| S5 Cover and chemistry | **Implemented, tested, browser-checked at 1440 and 390 px** (uncommitted) | Owner review |
| S6 Sensitivity/reporting | **Implemented, tested, browser-checked at 1440 and 390 px** (uncommitted) | Owner review; S7 review fixes applied |
| Deferred: Bay Jimmy observation adapter | Not started | Needs its own adapter audit (Zengel field positions and aerial rates); not part of S5 |
| Deferred: Evidence Assessment exclusion and harm annotations | Not started | Next task after owner review. Until then the page and report state that assumed interventions are not screened (S7) |
| S7 Integration/review | **Implemented, tested, browser-verified at 1440 and 390 px; browser downloads replayed and verified by the CLI** (uncommitted) | **Ready for owner review**; commit only on authorisation |
| Deferred: joint sensitivity, spatial coupling | Not planned | Needs an explicit design decision; one-at-a-time ranges and independent points only |
| Deferred: real-device, touch, non-Chromium and screen-reader checks | Not done | Only headless Chromium at two viewport sizes was used |
| External: NOAA source verification and expert review | Open in the V5.5 register | Not affected by Scenario Studio; still block the corresponding scientific claims |

Legacy scientific and QA tasks remain in the
[V5.5 register](./V5_5_UPGRADE_HANDOFF.md#open-task-register), not duplicated here.
CWV metadata access is still blocked; this is not a blocker for hypothetical calculations.

## S5 session record (27 Nov 2026)

**Startup and preservation.** Branch `model_v5_5`, HEAD `5dc500e`. Instruction and roadmap changes and the S1-S4 work
were preserved. Nothing was staged, committed or pushed. `git diff HEAD -- results data models` is empty, and no
protocol, registry or frozen artifact changed.

**Created:**
- `src/shoreline_remediation/scenario_studio/cover.py`
- `src/shoreline_remediation/scenario_studio/concentration.py`
- `tests/test_scenario_endpoints.py` (37 tests)

**Modified:**
- `scenario_studio/equations.py`: parameter domains, metadata fields, intervention-date sets and runner versions; the
  cover and concentration contracts; `soil_tpah` kept as planned.
- `scenario_studio/workspace.py`:
  - optional `endpoint_metadata`, `peak_date` and an empty `end_date`;
  - domain checks, metadata parsing and the background ≤ initial check;
  - serialisation and identity of the new fields only when present;
  - endpoint-aware readiness.
- `scenario_studio/retreat.py`: equation dispatch, `domain_error`, per-equation runner version, and metadata in the
  record.
- `scenario_studio/editor.py`: endpoint-aware new scenarios, plus `set_endpoint`, `set_metadata`, generic
  interventions and metadata guidance.
- `scenario_studio/evidence.py`: the 100 m wording only.
- `ui_scenario_studio.py`:
  - endpoint chooser and switch, endpoint-specific editors and metadata form;
  - results grouped by endpoint and unit, endpoint charts;
  - rate evidence for retreat only;
  - revisioned scenario-level keys.
- `tests/test_scenario_workspace.py`, `tests/test_scenario_retreat.py`, `tests/test_scenario_studio_ui.py`: the three
  planned-endpoint examples moved from vegetation to `soil_tpah`; the endpoint-name test allows the new generic soil
  endpoint; revision-aware key helpers; 7 S5 page tests.
- Docs: this handoff, `docs/SCENARIO_STUDIO_WORKSPACE.md`, `docs/SCENARIO_STUDIO_ROADMAP.md`, `README.md`,
  `docs/ROADMAP_STATUS.md` and `CHANGELOG.md`.

**Tests:**
- `python -m pytest -q tests/test_scenario_studio_ui.py tests/test_scenario_endpoints.py tests/test_scenario_workspace.py
  tests/test_scenario_retreat.py tests/test_scenario_editor.py tests/test_scenario_evidence.py tests/test_ui_stage3.py
  tests/test_v54_shell.py -p no:cacheprovider`: 288 passed, 0 failed, 0 skipped.
- Full suite in PowerShell, `python -m pytest -q tests --tb=line -p no:cacheprovider -rs`: **1,485 executed, 1,483
  passed, 0 failed, 2 skipped** (494.80 s). The skips are the two NOAA PDF-transcription checks, as in the baseline.

**Decision baseline** (`python -W ignore scripts/capture_projection_baseline.py --out <scratchpad>/baseline_s5`):
- The four reports differ from `results/projection_baseline` only in the three reviewed provenance fields.
- The summary differs only in the derived hashes and the pre-existing "Explore future scenarios" expander.

**Browser verification.**
- Tool: headless Chromium via Playwright against `streamlit run … --server.port 8768`.
- S5 journey at **1440×900** and **390×844** on the final code: 10 screenshots per width, all with page overflow 0 and 0
  exception elements. Screenshots were inspected.
- Values were read back from the CSV and manifest downloaded from the running app:
  1. **Retreat:** 10.000 / 8.500 / −1.500 m, unchanged.
  2. **Vegetation, three points:** 40, 70 and 20 % with +10, −20 and 0 points. Each was back at its reference at the
     horizon; the chart shows the temporary dip to 50 % at the peak line.
  3. **Invalid trajectory:** 20 % + 90 points gave the status "Outside the equation's domain" with "reaches 110 % at the
     peak date". The retreat scenario still calculated.
  4. **Chemistry:** total PAH (43 compounds), marsh soil, 0-10 cm, dry, mg/kg, background 20, half-life 2 years.
     - Event rows 76.5685 (pre) and 48.2843 (post, f = 0.5).
     - End values 22.5, 21.25 (f = 0.5), 20 (f = 1) and 22.5 (f = 0).
     - The chart shows a vertical step on the event date.
  5. **No-decay variant:** end values 100, 60, 20 and 100.
  6. **Endpoint switch:** switching the variant to cover left empty cover fields, no concentration fields and an
     out-of-date notice. The other chemistry scenario kept 100 mg/kg.
  7. **Replay:** the manifest carries the analyte, matrix, depth, basis, unit and decay. After import and
     recalculation the CSV was byte-identical and the manifest check matched.
  8. **Evidence:** Grand Bay rate adoption still works in retreat. A cover scenario offers only coordinates.
  9. **Custom location:** with no evidence, a cover scenario calculated (55 %).
  10. **Navigation:** Evidence Assessment opened with no exceptions.
- The S3 journey was rerun as a regression check at both widths: 14 + 14 screenshots, all clean, replay identical.
- The server log showed only the existing openpyxl warnings.
- Status rows render on a canvas, so the domain-error status was confirmed from the screenshot.
- **Fixed after the browser check:** the chemistry y-axis title was clipped at 390 px. It is now "Concentration (mg/kg,
  dry)", and the analyte, matrix and depth moved into the heading.

**Remaining limitations:**
- One intervention per scenario.
- No vegetation growth or succession, persistent effects, concentration increases or other chemistry processes.
- No sensitivity ranges, aggregation, report, CLI or saved runs.
- Deferred and not done: the Bay Jimmy observation adapter, and Evidence Assessment exclusion and harm annotations.

## S4 session record (27 Nov 2026)

**Startup and preservation.** Branch `model_v5_5`, HEAD `5dc500e`. The owner's instruction and roadmap changes and the
S1-S3 work were preserved. Nothing was staged, committed or pushed. No raw data was downloaded, and no frozen
artifact changed: `git diff HEAD -- results data models` is empty.

**Created:**
- `src/shoreline_remediation/scenario_studio/evidence.py`
- `tests/test_scenario_evidence.py` (32 tests)

**Modified (all untracked S1-S3 files except the docs):**
- `scenario_studio/workspace.py`: an optional `Adoption` record on `Input` and `CoordinateProvenance`, with validation,
  serialisation and identity.
- `scenario_studio/editor.py`: adoption-aware `set_input` and `move_point`, plus `study_locations`,
  `study_workspace`, `preview_rate`, `adopt_rate`, `adopt_coordinates`, `adopted_items` and `reverify`.
- `ui_scenario_studio.py`:
  - the "Study location" start option and the "Evidence (optional)" section;
  - revisioned keys for input and coordinate widgets;
  - the map key and rerun after a map pick.
- `tests/test_scenario_studio_ui.py`: 5 S4 tests, plus revision-aware key helpers.
- Docs: this handoff, `docs/SCENARIO_STUDIO_WORKSPACE.md` (S4 section), `docs/SCENARIO_STUDIO_ROADMAP.md`, `README.md`,
  `docs/ROADMAP_STATUS.md` and `CHANGELOG.md`.

**Tests:**
- `python -m pytest -q tests/test_scenario_evidence.py -p no:cacheprovider`: 32 passed.
- `python -m pytest -q tests/test_scenario_studio_ui.py -p no:cacheprovider`: 19 passed (14 S3 + 5 S4).
- `python -m pytest -q tests/test_scenario_workspace.py tests/test_scenario_retreat.py tests/test_scenario_editor.py -p
  no:cacheprovider`: 108 passed. The S1-S3 identities are unchanged.
- Full suite in PowerShell, `python -m pytest -q tests --tb=line -p no:cacheprovider -rs`: **1,441 executed, 1,439
  passed, 0 failed, 2 skipped** (501.31 s). The skips are the two NOAA PDF-transcription checks (`pdftotext` not
  installed), as in the baseline.

**Decision baseline.**
- Command: `python -W ignore scripts/capture_projection_baseline.py --out <scratchpad>/baseline_s4`.
- The four reports differ from `results/projection_baseline` only in the three reviewed provenance fields.
- The summary differs only in the derived report hashes and the pre-existing "Explore future scenarios" expander.

**Browser verification.**
- Tool: headless Chromium via Playwright against `streamlit run … --server.port 8767`. Scripts and screenshots are
  temporary, in the session scratchpad.
- S4 journey at **1440×900** and **390×844** on the final code: 10 screenshots per width, page overflow 0 and 0 exception
  elements. Screenshots were inspected.
- Steps checked:
  1. The Grand Bay demo opened.
  2. Site BHM, cutoff 2015-06-11 and record target 2016-11-07 were inspected. The preview shows the fitting window
     (2015-02-24 to 2015-06-11), availability (2016-11-07), the source digest and the exact change.
  3. The record needed a transfer, since the point is 1,724 m from BHM. Adopt stayed disabled until the transfer box was
     ticked, then the rate was adopted into north.
  4. West (2.5) and south (0.4) were unchanged.
  5. After recalculation the end value was 13.198 m (1.319758 × 10), with "Adopted from cited evidence".
  6. Editing the value to 1.5 changed the origin to "User assumption" and showed "edited after adoption".
  7. Anchor BHM-0009 coordinates were adopted separately. The point became study-context; its rate was unchanged.
  8. The workspace was downloaded (adoption record present), imported and recalculated. The CSV was byte-identical and
     the manifest check matched. Re-verification gave "matches" for both records.
  9. Guadalete opened with context only and no adopt controls.
  10. A custom workspace with no evidence calculated (7.000 m = 0.7 × 10).
  11. Map click selected the west point at both widths.
- The S3 journey was rerun as a regression check at both widths: 14 + 14 screenshots, all clean, replay identical.
- A separate browser check confirmed that "Mark as not entered" stays cleared after a later rerun.
- The server log showed only the existing openpyxl warnings.
- Some text read-backs in the log were blank because Streamlit renders dataframes on a canvas and my selectbox helper did
  not read values. Those steps were verified from the screenshots.

**Defects found in the browser and fixed:**
- **Adopted value lost (most important):** the adopted value was overwritten by the browser's stale number-input value.
  AppTest could not show this. Input and coordinate keys now carry revisions.
- **Map:** the marker highlight lagged one run behind a map click.
- **Map:** pydeck kept a second highlight on the previously clicked marker.

**Not verified:** real touch input, browsers other than Chromium, and a source that changes between sessions in the live
app. The changed-source case is unit-tested on a temporary copy.

## S3 session record (27 Nov 2026)

**Startup and preservation.** Branch `model_v5_5`, HEAD `5dc500e`. The owner's uncommitted instruction and roadmap
changes and the S1/S2 work were preserved. Nothing was staged, committed or pushed. No frozen result, source data or
registry was modified, and no raw data was downloaded.

**Created:**
- `src/shoreline_remediation/scenario_studio/editor.py`
- `src/shoreline_remediation/ui_scenario_studio.py`
- `tests/test_scenario_editor.py` (14 tests)
- `tests/test_scenario_studio_ui.py` (14 AppTest tests)

**Modified:**
- Tracked:
  - `src/shoreline_remediation/ui_nav.py`: the `studio` page entry and title.
  - `src/shoreline_remediation/dashboard.py`: the route and docstring.
  - `tests/test_ui_stage3.py` and `tests/test_v54_shell.py`: the deliberate page-registry update.
  - `README.md`, `CHANGELOG.md` and `docs/ROADMAP_STATUS.md`: status lines and a changelog entry.
- Untracked:
  - `src/shoreline_remediation/scenario_studio/retreat.py`: additive `run_csv_text`, `compare_record`,
    `MAX_RECORD_BYTES`.
  - This handoff, `docs/SCENARIO_STUDIO_ROADMAP.md` and `docs/SCENARIO_STUDIO_WORKSPACE.md` (the S3 section).

**Tests:**
- `python -m pytest -q tests/test_scenario_studio_ui.py tests/test_scenario_editor.py tests/test_scenario_retreat.py
  tests/test_scenario_workspace.py tests/test_ui_stage3.py -p no:cacheprovider --tb=short`: 188 passed, 0 failed,
  0 skipped.
- `python -m pytest -q tests/test_v54_shell.py -p no:cacheprovider --tb=short`: 19 passed.
- Full suite in PowerShell (the documented environment), `python -m pytest -q tests --tb=line -p no:cacheprovider -rs`:
  **1,404 executed, 1,402 passed, 0 failed, 2 skipped** (490.72 s).
  - The skips are the two NOAA PDF-transcription checks (`pdftotext` not installed), as in the recorded baseline.
  - A first run from Git Bash before the `test_v54_shell.py` update gave 1,401 passed and 3 failed:
    - the page pin in `test_v54_shell.py`, since fixed;
    - the two NOAA PDF tests. Git Bash's xpdf 4.06 `pdftotext` makes them run and fail. This environment discrepancy is
      documented in `docs/V5_5_UPGRADE_HANDOFF.md` and is not caused by S3.

**Decision baseline.**
- Command: `python -W ignore scripts/capture_projection_baseline.py --out <scratchpad>/baseline_s3`.
- All four reports differ from the frozen `results/projection_baseline` only by the reviewed `version.source_tree`,
  `version.source_tree_changes` and `version.source_tree_scope` fields. Classes, outcomes, scope and evidence are
  identical, with 0 app exceptions.
- `summary.json` differs in the normalized report hashes (a consequence of those fields) and in the pre-existing
  "Explore future scenarios" expander (commit `6842911`, documented in the V5.5 handoff).
- The reference baseline was not regenerated.

**Browser verification (real browser).**
- Tool: headless Chromium via Playwright against `streamlit run … --server.port 8766`. Scripts and screenshots are
  temporary, in the session scratchpad.
- Viewports: 1440×900 and 390×844. All 13 journey steps passed at both widths on the final code, with 14 screenshots per
  width, page overflow 0 and 0 exception elements. Each screenshot was inspected.
- Steps checked:
  1. Studio opens.
  2. The Grand Bay demo loads.
  3. Each of the three points was selected and its name and rate read back.
  4. The west rate was changed to 3.0 and the scenarios calculated.
  5. North and south kept 1.0 and 0.4.
  6. A variant was created.
  7. A negative rate showed the advance note; a zero effect showed coinciding arms.
  8. The workspace JSON, CSV, manifest and snapshot were downloaded and their contents checked; the snapshot equals the
     current workspace download.
  9. The downloaded snapshot was imported.
  10. After recalculation the CSV was byte-identical, and the in-app manifest check reported a match.
  11. A custom location was created.
  12. Missing-input guidance appeared, and the new point showed in the scenario's point selection.
  13. "Open Evidence Assessment" loaded `?page=site` with no exceptions.
- The server console showed only the pre-existing openpyxl header/footer warnings.

**Defects found in the browser and fixed:**
- **Stale scenario point selection:** a keyed multiselect kept its earlier empty value after a point was added. An
  AppTest regression check was added after the fix.
- **Duplicate input labels:** the add-point form and point details shared labels.
- **Chart:** the title was clipped and dark on dark, the legend truncated, and the y-axis title was cut at 390 px.
- **Comparison table:** its numbers were off-screen at 390 px. The columns were reordered and the point column pinned.

**Not verified:**
- Map-click point selection (canvas clicks were not exercised).
- Real touch input; only the viewport was emulated.
- Browsers other than Chromium.

**Remaining limitations:**
- Workspaces live only in the browser session.
- No replay CLI and no saved run directory.
- No evidence adoption (S4), vegetation or chemistry (S5), or sensitivity ranges (S6).
- One intervention per scenario and a constant reference rate.
- With the sidebar open (Assessment page) the six-item navigation wraps to two lines at 1440 px.

## S2 session record (27 Nov 2026)

Startup: branch `model_v5_5`, HEAD `5dc500e`. The working tree held the owner's uncommitted
instruction/roadmap changes plus the uncommitted S1 work. All were preserved; nothing was
staged, committed or pushed.

Created:
- `src/shoreline_remediation/scenario_studio/retreat.py`
- `tests/test_scenario_retreat.py`

Modified (all files are untracked S1 work, apart from the last three):
- `src/shoreline_remediation/scenario_studio/workspace.py`: additive `scenario_input_sha256()`
  and a readiness docstring.
- `src/shoreline_remediation/scenario_studio/equations.py`: the `implemented_by` text and
  docstring. No hashed field changed.
- `docs/SCENARIO_STUDIO_WORKSPACE.md`: the S2 section and status.
- This handoff, and `docs/SCENARIO_STUDIO_ROADMAP.md`: S2 status.
- `README.md`, `docs/ROADMAP_STATUS.md` and `CHANGELOG.md`: status lines and one changelog entry.

Not modified: `projections/`, the v1/v2 examples, the S1 fixtures, `results/`, data, registry
and frozen artifacts.

Tests:
- `python -m pytest -q tests/test_scenario_retreat.py tests/test_scenario_workspace.py -p no:cacheprovider`:
  94 executed (30 S2 + 64 S1), 94 passed, 0 failed, 0 skipped.
- Combined run, after the doc edits: the two Scenario Studio test files plus the same 15
  projection/replay/provenance/docs files as the S1 record below (`--tb=line -p no:cacheprovider -rs`).
  370 executed, 370 passed, 0 failed, 0 skipped, 4 min 21 s; openpyxl header/footer warnings only.

Compatibility findings:
- v1 example run IDs and the fixed v2 ID `cb0b3f83db00eb27` are unchanged (asserted in
  `tests/test_scenario_workspace.py`).
- `runner.CODE_FILES` and the projection modules are untouched. S1 workspace input identities are
  unchanged: the fixtures have the same `input_id`.
- The calculation path loads none of `decision_pipeline`, `assessment_screening`, `inventory`,
  `whatif`, Streamlit or `ui_*` (subprocess check).
- The full suite was not rerun: no module outside the untracked `scenario_studio/` package
  changed. Targeted coverage is the S1/S2 tests, the projection/replay/provenance suites and the
  docs tests.

Remaining limitations: constant reference rate; one intervention per scenario; no aggregation,
sensitivity ranges, CLI replay, saved run directory or UI; points are independent (no spatial
coupling).

## S1 session record (27 Nov 2026)

Startup: branch `model_v5_5`, HEAD `5dc500e`. The owner's uncommitted instruction and roadmap
changes were preserved unmodified, apart from the status lines named below: `AGENTS.md`,
`CLAUDE.md`, `CHANGELOG.md`, `README.md`, the `docs/` roadmap and architecture files, and both
Scenario Studio documents. `.vscode/`, `shoreline-iv21.bundle` and
`results/projection_baseline_session6/` were untouched.

Created:
- `src/shoreline_remediation/scenario_studio/__init__.py`, `workspace.py`, `equations.py`
- `examples/scenario_studio/grand_bay_three_hypothetical_points.json` and
  `custom_location_no_evidence.json` (labelled demonstration fixtures with `demonstration: true`;
  coordinates and values are illustrative, not measurements)
- `tests/test_scenario_workspace.py`
- `docs/SCENARIO_STUDIO_WORKSPACE.md`

Modified (status lines and one changelog entry): this handoff, `docs/SCENARIO_STUDIO_ROADMAP.md`, `README.md`,
`docs/ROADMAP_STATUS.md` and `CHANGELOG.md`.

Not modified: `projections/` modules, `examples/projections/` specs, `results/`, data,
registry, protocols and frozen artifacts.

Tests:
- `python -m pytest -q tests/test_scenario_workspace.py -p no:cacheprovider`: 64 executed,
  64 passed, 0 failed, 0 skipped.
- Existing projection, replay, provenance and docs tests (276 executed, 276 passed, 0 failed,
  0 skipped, 4 min 16 s):
  `python -m pytest -q tests/test_projections.py tests/test_projections_evaluation.py
  tests/test_projections_evidence.py tests/test_projections_exposure.py tests/test_projections_pah_sources.py
  tests/test_projections_rate.py tests/test_projections_review_fixes.py tests/test_retreat_whatif.py
  tests/test_whatif_replay.py tests/test_cover_replay.py tests/test_tpah_replay.py tests/test_cover_whatif.py
  tests/test_tpah_whatif.py tests/test_provenance.py tests/test_current_status_docs.py --tb=line -p no:cacheprovider -rs`
  (openpyxl header/footer warnings only).
- The full suite was not run: no shared module changed. No benchmark was run, no browser was
  used and no UI exists.

Compatibility findings:
- All nine v1 example run IDs are unchanged and match `tests/test_whatif_replay.py::V1_RUN_IDS`.
- A fixed v2 retreat what-if keeps run ID `cb0b3f83db00eb27`, recorded with `projections/` unmodified.
- v2 still requires its screening context. Rocky v1 still returns `habitat_unsupported`.
- `runner.CODE_FILES` excludes the new package. Each parser refuses the other's files with a clear message.

Remaining issues:
- The F4 replay-provenance gap for v1/v2 is not addressed; it is intentionally out of S1 scope.
- Piecewise reference rates, several interventions and antimeridian bboxes are unsupported in v1.
- Habitat validation accepts any alias in `habitat.csv`. Evidence-Assessment exclusion annotations
  are deferred to S4.
- The parent package import still loads the legacy model (pre-existing).

## Documentation session record

Modified: `AGENTS.md` (pre-existing untracked file, intentionally updated at owner request),
`CLAUDE.md`, `README.md`, `CHANGELOG.md`, `docs/ROADMAP.md`, `docs/ROADMAP_STATUS.md`,
`docs/ARCHITECTURE_FOUNDATION.md`, `docs/V5_5_UPGRADE_HANDOFF.md`.
Created: `docs/SCENARIO_STUDIO_ROADMAP.md`, `docs/SCENARIO_STUDIO_HANDOFF.md`.
No application, test, data, registry, result or protocol file changed. No commit or push.
Other untracked items `.vscode/`, `shoreline-iv21.bundle` and
`results/projection_baseline_session6/` are preserved.

Verification:
- `python -m pytest -q tests/test_current_status_docs.py -p no:cacheprovider`: 27 executed,
  27 passed, 0 failed, 0 skipped.
- Python relative-link checks on both instruction files, both new documents and the architecture
  pointer passed. AGENTS/CLAUDE instructions match except their file/agent names.
- `git diff --check`: passed (Git line-ending conversion warnings only).
- Full suite not rerun for this documentation-only change. Historical full-suite baseline:
1,278 passed, 0 failed, 2 skipped before this documentation change; not a fresh run.
No browser verification was needed or performed in this documentation session.
