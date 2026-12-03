# V6 Implementation Handoff Ledger

Authoritative plan: [CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md](./CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md)
Instructions and governance: [CLAUDE.md](../CLAUDE.md) and [AGENTS.md](../AGENTS.md)
Prior delivered baselines: [SCENARIO_STUDIO_HANDOFF.md](./SCENARIO_STUDIO_HANDOFF.md) (S1–S8.2, committed through `f4a65dc`) and [V5_5_UPGRADE_HANDOFF.md](./V5_5_UPGRADE_HANDOFF.md) (`5dc500e`)

---

## Baseline State Before Session 1

- **Active branch:** `model_v5_5` (synced with `origin/model_v5_5` at `f4a65dc` before V6 documentation setup).
- **Delivered software already in tree:**
  - Platform V5.5: Windows/Linux hashing policy (`integrity.py`, `docs/HASH_POLICY.md`), international study-location explorer, research benchmark evidence panels (`GB-1.0` Grand Bay, `GV-1.0` Guadalete), `CWV-1.0` qualification matrix (`NO-GO` before outcome access), closed `EVTHD`/`Refugio` PAH qualification tracks, and report working-tree provenance.
  - Scenario Studio Stages S1–S8.2: `shoreline-scenario-workspace/1`, multi-point retreat/cover/concentration runners, recovery-shaped equations (`retreat_decaying_excess/1`, `cover_logistic_recovery/1`), Grand Bay evidence adoption, one-at-a-time sensitivity (`shoreline-scenario-analysis/1`), compatible comparisons, weighted summaries, standalone HTML report, offline CLI replay & verification (`python -m src.shoreline_remediation.scenario_studio`), and the click-anywhere quick view (`ui_scenario_quick.py`, `ui_click_map.py`).
- **Scientific validation baseline (unchanged):**
  - Only `edge_loss_v1` (NAIP 100 m salt-marsh edge cells in Terrebonne, Barataria, Breton; LOBO MAE `1.296` vs `1.416 m/yr`) and `pah_decline_v1` (DWH marsh-soil 58-PAH sum across 200 DIVER stations; station hold-out ln-MAE `0.592` vs `0.631`) are `validated`, within Deepwater Horizon scope only.
  - `process_model_v2` (`0.7748` vs `0.7499`), `composer_natural_recovery_v1` (D32 bias `+0.330 m/yr`), `oil_excess_oos_v1`, `edge_loss_v2`, `veg_recovery_v1`, `mangrove_damage_v1`, and `beach_sand_persistence_v1` remain experimental or illustrative.

---

## Protected Artifacts and Hard Stops (Check Every Session)

1. **Do not modify frozen benchmark or validation outputs:**
   - `results/projection_baseline/`
   - `results/f5_process/` and `models/process_model_v2.json`
   - `results/p2_basin_holdout/`, `results/pah_decline/`, `results/v5_p0/`, `results/v5_beach/`
   - `results/intl_validation*/`, `results/grand_bay_gps/`, `results/guadalete_gv/`
   - `results/evthd_qualification/`, `results/refugio_qualification/`
   - `docs/CWV_FIELD_TRANSECT_PROTOCOL.md` and `docs/CWV_FIELD_TRANSECT_PROTOCOL.sha256`
2. **Data qualification gates:**
   - Do **not** read CWV site-level observation archives (`CWV-1.0` remains blocked on custodian answers Q1–Q7 in [CWV_QUALIFICATION_MATRIX.md](./CWV_QUALIFICATION_MATRIX.md)).
   - Do **not** fit or score `pah_decline_v1` on `EVTHD` or `Refugio` concentrations (tracks closed).
3. **Decision pathway & model registry:**
   - Keep `decision_pipeline.run_decision()` authoritative and isolated from hypothetical scenario math and experimental ML models.
   - Do **not** promote any new model in `models/registry.json` to `validated` without meeting all pre-specified gates and obtaining explicit owner sign-off.

---

## V6 Session Register

| Session | Deliverable | Status | Output / Evidence Path |
| --- | --- | --- | --- |
| **Session 1** | Unified Map & Scenario Studio shell + `?page=studio` URL/nav aliasing | **Complete (uncommitted, awaiting owner commit authorization)** | `ui_nav.py`, `ui_landing.py`, `ui_intl_cases.py`, `ui_scenario_studio.py`, `ui_theme.py`; record below |
| **Session 2** | Visible provenance badges, identical-starter banner, workspace curve-shape selector & screening exclusion/harm annotations | **Complete (uncommitted, awaiting owner commit authorization)** | `scenario_studio/{badges,screening,workspace,editor,quick,report,replay}.py`, `technique_screening.json`, `scripts/build_technique_screening.py`, `ui_scenario_*.py`; record below |
| **Session 3** | Bay Jimmy observation adapter (`Zengel 2015/2022`) + paired treatment schema / `OR&R 42` crosswalk validator & readiness matrix | **Not started (next)** | `scenario_studio/evidence.py`, `treatment_records.py`, `results/ml_benchmarks/treatment_data_readiness.*` |
| **Session 4** | Process model v3 (`adr_shoreline_transport_v1_2` erosion/burial/depth-operator ablations + per-fold empirical `k` refit) | Not started | `shoreline_transport.py`, `validation/f5_process_v3.py`, `results/f5_process_v3/`, `models/process_model_v3.json` |
| **Session 5** | Multi-model ML & GP residual benchmark Part A: Marsh-edge loss (`ML-T1` LOBO + block GP + monotone L1/quantile boosting/GAM) & sand-beach diagnostic (`ML-T3`) | Not started | `ml_benchmark.py`, `validation/ml_edge_loss_benchmark.py`, `results/ml_benchmarks/edge_loss_*` |
| **Session 6** | Multi-model ML & Hybrid Process+GP benchmark Part B: Soil PAH (`ML-T2` exact station GP on process/empirical OOF residuals) + `Models` page readout & synthesis report | Not started | `validation/ml_pah_hybrid_benchmark.py`, `ui_models.py`, `docs/V6_ML_AND_PROCESS_FINDINGS.md`, `results/ml_benchmarks/pah_*` |
| **Session 7** | Unified three-outcome scenario card/report (Phase A/B), gated coupling check (Phase C), full regression + Chromium journeys at `1440×900` & `390×844` | Not started | `scenario_studio/`, `README.md`, `CHANGELOG.md`, `docs/ROADMAP_STATUS.md` |

---

## Session 1 Record — Unified Map & Scenario Studio Shell (complete, uncommitted)

Started from `model_v5_5` at `f4a65dc`, synced with origin. The owner's uncommitted edits were preserved untouched:
`AGENTS.md`, `CLAUDE.md`, `docs/ROADMAP.md`, `docs/ROADMAP_STATUS.md`, `docs/SCENARIO_STUDIO_HANDOFF.md`,
`docs/SCENARIO_STUDIO_ROADMAP.md`, plus the untracked `docs/CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md` and this ledger.
`README.md` already had owner edits; this session changed only its Scenario Studio navigation sentence.
`decision_pipeline.py`, `models/registry.json` and every `results/` directory were not modified. Nothing was staged or committed.

**What changed (behaviour).**
- The navigation has five pages: **Map & Studio** (`landing`), Assessment, Evidence, Models, Research. The separate
  "Scenario Studio" entry is gone.
- The map page's existing `home_view` switch, now labelled **Map mode**, has three modes:
  - *Mapped Louisiana marsh*: the default, with the NAIP cells and Bay Jimmy.
  - *Study & benchmark locations*: the international explorer and the `GB-1.0`/`GV-1.0` panels.
  - *Any shoreline point (Scenario Studio)*: the S8 quick view and the multi-point workspace editor, unchanged.
- `studio` is an alias, `ui_nav.PAGE_ALIASES = {"studio": ("landing", "studio")}`:
  - `ui_nav.go("studio")` sets `page="landing"` and `home_view="studio"`.
  - An inbound `?page=studio` (with or without `qlat`/`qlon`/`qshore`) opens the same state, and the S8.1 link restores the exact point and habitat.
  - A stale `page="studio"` in session state resolves to the same state.
  - While the mode is shown, the address bar keeps `?page=studio` (`ui_nav.url_page`), so `_write_link` share links are byte-compatible.
- Every study or benchmark location panel gets an **Open in Scenario Studio workspace** button
  (`ui_intl_cases.studio_action` → `ui_scenario_studio.open_study_location`). It replaces the draft with an empty
  workspace at the study-area marker and switches to Studio mode with the Workspace editor.
  - Captions state that the marker is not a sampling station.
  - Only Grand Bay records are adoptable there; other locations show context only.
  - The button warns when it would replace an open draft.
  - Nothing is calculated or adopted by the click.
- The "Louisiana detail view" wording became "Mapped Louisiana marsh view", including the back button.
- At 390 px the three-mode switch wraps onto separate rows. This needed one CSS rule in `ui_theme.py`; without it,
  Streamlit's `overflow-x:auto` segmented control hid the Studio mode off-screen even though page overflow was 0.

**Modified files (this session).**
- Source (`src/shoreline_remediation/`):
  - `ui_nav.py`: pages, titles, `MAP_VIEW_KEY`, `STUDIO_VIEW`, `PAGE_ALIASES`, alias-aware `go`/`current_page`, `url_page`, inbound alias in `render_nav`.
  - `ui_landing.py`: per-mode coverage line; Studio mode renders `render_studio`.
  - `ui_intl_cases.py`: three-mode labels and help, `studio_action`, wording.
  - `ui_scenario_studio.py`: `_open_study_draft`, `open_study_location`.
  - `dashboard.py`: `studio` route removed; `STUDIO_MODE` keep-alive retained.
  - `ui_scenario_quick.py`: docstring only.
  - `ui_theme.py`: one wrap rule for `.st-key-home_view`.
- Tests:
  - `tests/test_v54_shell.py`: page ids and labels, plus 4 new tests covering the three modes rendering, the `?page=studio&qlat..` restore, a stale `studio` value, and the study-location → workspace hand-off.
  - `tests/test_ui_stage3.py`: page ids, labels and titles, plus a new `go("studio")` alias test.
  - `tests/test_scenario_studio_ui.py`: reaches Studio through the map mode; the navigation round-trip test was renamed; the share-link test also asserts `page=landing` and URL `page=studio`.
  - `tests/test_stage5_journey.py`: new Studio round trip that keeps the Bay Jimmy assessment unchanged.
- Docs: this ledger, `README.md` (Scenario Studio navigation sentence only), `docs/SCENARIO_STUDIO_WORKSPACE.md` (§ Scenario Studio page).

**Tests (Python 3.11, Streamlit 1.67.0, Windows).**
- `python -m pytest -q tests/test_v54_shell.py tests/test_ui_stage3.py tests/test_stage5_journey.py -p no:cacheprovider --tb=short`:
  **92 passed** (96.54 s).
- `python -m pytest -q tests/test_scenario_studio_ui.py tests/test_scenario_quick.py tests/test_intl_explorer.py tests/test_benchmark_evidence.py tests/test_map_sites.py tests/test_stage3_links.py -p no:cacheprovider --tb=short`:
  **191 passed** (202.40 s).
- Full suite, `python -m pytest -q -p no:cacheprovider --tb=short`, run after every code change including the CSS rule:
  **1 failed, 1,644 passed, 5 skipped** (1,764.78 s). The single failure is unrelated and pre-existing:
  `tests/test_external_retreat.py::test_protocol_sections_1_to_8_are_unchanged_since_the_freeze`.
  - The frozen `results/intl_validation_iv2/protocol_IV-2.0_frozen.md` (git-clean, last written 25 Nov) hashes to `56c0e8…` as checked out (CRLF, system `core.autocrlf=true`).
  - The committed LF blob hashes to `c6858b…`.
  - Neither matches the `622d56…` recorded in `protocol_freeze.txt`.
  - It is a file-hash check that no Session 1 code touches. The frozen artifact was left as is; see the hash policy in `docs/HASH_POLICY.md`.
- `python -m pytest -q tests/test_current_status_docs.py -p no:cacheprovider` after the documentation edits: **27 passed**.

**Decision-report parity.**
- Commands:
  - `python -W ignore scripts/capture_projection_baseline.py --out %TEMP%\baseline_v6s1` on the working tree.
  - The same command from a clean `git archive HEAD` export (`--out %TEMP%\baseline_v6s1_head`), in the same environment.
- All four cases (`bay_jimmy_mapped`, `typed_marsh`, `rocky_esi_1A`, `mangrove`) have the same outcome, scope and classes
  as `results/projection_baseline`, with 0 exceptions.
- **Working tree vs `HEAD`:** the reports differ only in the provenance fields `version.source_tree`,
  `version.source_tree_changes` and `version.source_tree_note`. That third field is present only in the export without
  git. Every number, class, outcome and option is identical, so the session changes nothing in the decision payload.
- **Both vs the frozen `results/projection_baseline`:**
  - `typed_marsh`, `rocky_esi_1A` and `mangrove` differ only in version and provenance fields.
  - `bay_jimmy_mapped` also differs in 66 Monte Carlo band and series values, with a maximum relative difference of
    `1.5e-14`. That is last-bit floating-point drift, because this shared machine now runs numpy `2.4.2`, pandas `3.0.1`
    and Python `3.11.17`, while the frozen capture recorded `2.4.6`, `3.1.1` and `3.11.9`. `HEAD` shows the same drift,
    so it is environmental. Earlier S-sessions saw only provenance differences because they ran on the recorded versions.
  - The `summary.json` expander list also includes the pre-existing "Explore future scenarios" expander (already seen in S8).
- The frozen baseline was not regenerated or modified.

**Browser verification.**
- Setup: Playwright 1.x headless Chromium (`chromium-headless-shell` build 1255, Chrome 159).
  - The Chrome-for-Testing download first failed with `SELF_SIGNED_CERT_IN_CHAIN` (corporate TLS inspection). It
    succeeded once `NODE_EXTRA_CA_CERTS` pointed at the Windows trusted root store, with TLS verification still on.
  - Headless Microsoft Edge was not usable: the managed Edge profile policies close automation-launched sessions after about 5 s.
  - Server: `streamlit run src/shoreline_remediation/dashboard.py --server.port 8771 --server.headless true`, restarted after the CSS change.
- Journey, run at **1440×900** and **390×844**:
  1. `?page=landing`: nav = Map & Studio, Assessment, Evidence, Models, Research; three modes; Louisiana map.
  2. Study & benchmark locations → Grand Bay → **Open in Scenario Studio workspace** (one widget; the Grand Bay adoption caption is visible).
  3. The workspace opens at Grand Bay, Mississippi, with the Studio mode and Workspace editor active and the URL at `?page=studio`.
  4. Mapped Louisiana marsh (URL back to `?page=landing`) → Use Bay Jimmy → **Run assessment** lands on `?page=site`.
  5. `?page=studio&qlat=29.4&qlon=-89.9&qshore=marsh` restores the Studio mode and the Quick scenario: hypothetical point 29.4000, -89.9000, Salt marsh (ESI 10A); the URL stays `page=studio` with normalized coordinates.
  6. Bare `?page=studio` → Studio mode → Workspace editor shows "Start a workspace".
  7. Models page reachable.
- **Result: 7/7 steps passed at both sizes.** At every step: 0 page errors, 0 console errors, 0 `stException`
  elements, 0 document horizontal overflow and 0 buttons clipped beyond the viewport.
- The harness and screenshots were kept in the session scratch folder, not in the repo.
- Note: Streamlit renders a hidden twin `<button>` inside some keyed button containers, so browser selectors should use accessible roles.

**Known limitations kept as-is.**
- Leaving the Studio mode keeps any `qlat`/`qlon`/`qshore` parameters in the address bar. This is pre-existing S8.1
  behaviour; `_apply_link` runs only once per session, so they do not re-place a point.
- `CHANGELOG.md` and `docs/ROADMAP_STATUS.md` were not updated in this session, to avoid mixing with the owner's
  uncommitted roadmap edits. The Session 7 documentation pass owns them.

---

## Session 2 Record — Provenance Badges, Curve-Shape Selector & Screening Annotations (complete, uncommitted)

Started from `model_v5_5` at `f4a65dc`, with the Session 1 changes and the owner's documentation edits uncommitted. All
of them were preserved and built on in place. `decision_pipeline.py` (including `run_decision()`), `models/registry.json`,
CWV-1.0, EVTHD/Refugio and every `results/` directory were not modified (`git status --short -- src/shoreline_remediation/decision_pipeline.py models/registry.json results` is empty).
No ML, GP or process-model work belongs to this session, so nothing was written to `results/f5_process_v3/`,
`results/ml_benchmarks/` or `models/process_model_v3.json`. Nothing was staged or committed.

**Design decision: an offline screening catalogue.** Scenario Studio must not import the Evidence Assessment: an AST
test forbids `decision_pipeline`, `scenario_runner`, `ui_*`, `streamlit` and others, even inside functions, and the CLI
runs in a fresh process without them. So the read-only annotations come from a deterministic JSON catalogue:
- `scripts/build_technique_screening.py` runs `decision_pipeline.run_decision()` read-only over every habitat-level input
  combination the Assessment pages offer.
  - Grid: oil category × oiling class, plus wave exposure for beaches and rocky shores, at the site-default season, `n_draws` 3000 and `dp.DEFAULT_SEED`.
  - Combinations: 10A has 20, 10D has 1, and 3A, 4, 5, 6A, 1A and 8A have 80 each.
  - It records the pipeline version (`f9-v3`) and the knowledge-table checksums.
- The output is `scenario_studio/technique_screening.json` (`shoreline-technique-screening/1`): 15 techniques, 8 habitats, 221,812 bytes, LF, sha256 `e13bd9443dcd8ab2…`. The build took 383 s.
- The UI, the HTML report and the CLI read the same file, so `verify` stays reproducible.
- `replay.code_identity()` hashes only `*.py`, so the catalogue sha256 is recorded explicitly, under `portable-text-v1`, in the report and the manifest.

**What changed (behaviour).**
- **Provenance badges** (`scenario_studio/badges.py`, pills via `ui_components.origin_badge_html` + `.sr-badge` CSS):
  - The badges are Observed, Derived, Adopted from cited evidence, Illustrative starter, User assumption, Demonstration value and Unavailable.
  - Each is derived from the saved `origin`, the note and the value; nothing new is stored.
  - Shown on:
    - every workspace input container and the workspace trajectory ("Input provenance at this point");
    - the quick view's assumption list, and a provenance caption under each quick tab's end-of-horizon metrics;
    - a "Provenance" column in the report's and the quick summary HTML's input tables.
- **Identical-starter banner** (`badges.coinciding_starter_groups`, exact plan wording):
  - It appears when two or more scenarios have all-untouched starter effects and otherwise identical calculation inputs.
  - It is shown once above the quick view's tabs, in the workspace results with the coinciding scenarios listed, in the report, and in the quick summary HTML.
  - Entering any technique-specific effect removes it.
- **Curve-shape selector** (workspace editor "Curve shape" popover next to "Change endpoint"):
  - It lists the endpoint's equation versions.
  - By default it clears every input, as in the pre-existing S8.2 behaviour.
  - With "Keep compatible inputs", `editor.set_equation(..., keep_compatible=True)` keeps only `editor.compatible_inputs` (same role, name and unit) and the intervention's name, dates, basis and technique code. Values are never converted.
  - The flash message states what was kept. A shape that needs a `peak_date` is flagged by validation instead of being given an invented date.
- **Optional explicit `technique_code`** (`workspace.Intervention.technique_code`, `editor.set_technique`):
  - It must be one of the 15 Assessment option codes (`DEFAULT_OPTIONS` minus natural recovery), set by the workspace selector "Evidence Assessment technique (optional, for screening only)" or by a quick-view treatment arm.
  - It is never inferred from a name or basis.
  - It is omitted from the document when empty, so existing files serialise byte-identically.
  - It is in no identity: `input_sha256`, `scenario_input_sha256`, `point_input_sha256` and `calculation_id` are unchanged with a code (tested).
- **Screening annotations** (`scenario_studio/screening.py`):
  - States per habitat, most severe first: Excluded, Excluded under some conditions (with the explaining condition), Harm warning, Not screened, Not excluded (not a recommendation).
  - Widgets: `st.error` for exclusions, `st.warning` for harm and not-screened, `st.info` for not-excluded.
  - Reasons cite the Assessment rule IDs and combination counts.
  - Every annotation carries the non-permissive caveat: an assumed effect does not make an excluded technique admissible.
  - Unmapped interventions keep "Not screened … may be excluded there". Habitats without an Assessment entry (9A tidal flat, 8E, 10E) are "Not screened" (unknown, not absent).
- **Report and run folder:**
  - The report adds a screening block per scenario, a trajectory-provenance line, and the section "Evidence Assessment screening and provenance" (caveat, catalogue version, sha256 and pipeline, identical-starter flag, badge legend).
  - `LIMITATIONS` and `UNAVAILABLE` were updated; the "planned annotation" wording is gone.
  - `manifest.json` gains `"screening"` (`shoreline-scenario-screening/1`) and `versions.screening_record`.

**Sanity facts from the catalogue (ESI 10A salt- to brackish-water marsh):**
- Mechanical removal, vegetation cutting, sediment relocation, sediment mixing and high-pressure (heated) washing are excluded in 20/20 combinations.
- Solidifiers are excluded in 10/20 (light or medium oil).
- Manual removal is not excluded.
- On 3A sand beach, vegetation cutting is harm-flagged in 80/80.
- These match live `run_decision` on 8 sampled combinations (drift test).

**Files.**
- New:
  - `src/shoreline_remediation/scenario_studio/badges.py` (125 lines) and `screening.py` (188 lines)
  - `src/shoreline_remediation/scenario_studio/technique_screening.json` (generated)
  - `scripts/build_technique_screening.py` (196 lines; `--check` compares without writing)
  - `tests/test_scenario_screening.py` (33 tests)
- Modified, Session 2 parts:
  - `scenario_studio/workspace.py`: `technique_code` and its validator.
  - `scenario_studio/editor.py`: `compatible_inputs`, `set_equation(keep_compatible)`, `set_technique`.
  - `scenario_studio/quick.py`: arms set `technique_code`; `summary_html` provenance column, provenance line and banner.
  - `scenario_studio/report.py`: provenance column, screening blocks and section, limitations.
  - `scenario_studio/replay.py`: manifest `screening` block and version.
  - `ui_components.py`: `origin_badge_html`.
  - `ui_theme.py`: `.sr-badge` styles.
  - `ui_scenario_quick.py`: banner, provenance caption, assumption badges.
  - `ui_scenario_studio.py`: curve-shape popover, technique selector and notice, input badges, results banner, trajectory provenance.
  - `tests/test_scenario_studio_ui.py`: 3 new AppTests.
  - `docs/SCENARIO_STUDIO_WORKSPACE.md`: new § Provenance badges and screening annotations, Intervention row, status lines, not-yet-implemented list.
  - This ledger.

**Tests (Python 3.11, Streamlit 1.67.0, Windows).**
- `python -m pytest -q -p no:cacheprovider --tb=short tests/test_scenario_screening.py`: **33 passed**.
  - Covers identities, the byte-identical document without a code, quick arms, invalid codes, the curve-shape keep/clear and peak-date flag, every badge origin, and the banner, including the HTML summary.
  - Wording covered: excluded, partial, harm, clear, not mapped and not screened.
  - Report and manifest content; CLI `run --reference` + `verify` exit 0 on a bundle with a code.
  - Catalogue completeness, determinism and grid parity, plus 8 live `run_decision` drift samples.
- Existing non-UI scenario suites (all `tests/test_scenario_*.py` except the UI and screening files), run before the UI work: **344 passed**.
- The 3 new AppTests in `tests/test_scenario_studio_ui.py`:
  - the identical-starter banner and provenance badges, with the quick arms' codes travelling into the editor;
  - mapping `mechanical_removal` shows the Excluded error with no identity change and no `run_decision` call;
  - the curve-shape switch keeps compatible inputs only when asked.
- UI and navigation suites, `python -m pytest -q -p no:cacheprovider --tb=short tests/test_dashboard_v5.py tests/test_intl_cases.py tests/test_intl_explorer.py tests/test_scenario_quick.py tests/test_scenario_screening.py tests/test_scenario_studio_ui.py tests/test_ui_stage2.py tests/test_ui_stage3.py tests/test_ui_stage4.py tests/test_ui_theme.py`:
  **349 passed** (354.72 s).
- Full suite, `python -m pytest -q -p no:cacheprovider --tb=short`: **1 failed, 1,680 passed, 5 skipped** (1,306.91 s).
  - The 1,644 passing in Session 1 plus 36 new tests.
  - The single failure is the same pre-existing, unrelated `tests/test_external_retreat.py::test_protocol_sections_1_to_8_are_unchanged_since_the_freeze`. It is a CRLF hash of a frozen protocol; see the Session 1 record.
- After the full run, `quick.summary_html` gained the provenance column and banner, and one test was extended. All 11 `tests/test_scenario_*.py` files: **423 passed** (191.15 s).
- Full suite re-run on the final tree, same command: **1 failed, 1,680 passed, 5 skipped** (1,280.98 s). The only failure is the same pre-existing external_retreat protocol-hash test.
- `python -m pytest -q -p no:cacheprovider tests/test_current_status_docs.py` after the documentation edits: **27 passed**.

**CLI run and verify (manual, beyond the test).**
- Setup: the Grand Bay example with `editor.set_technique(d, "gb-retreat-temporary-change", "mechanical_removal")`, written to `%TEMP%\v6s2_cli\ws_code.json`.
- `python -m src.shoreline_remediation.scenario_studio run --input …\ws_code.json --output …\run1` exited 0.
  - `manifest.json`: status `completed`, `versions.screening_record = shoreline-scenario-screening/1`, catalogue sha256 `e13bd9443dcd8ab2…`, pipeline `f9-v3`.
  - Annotation: `gb-retreat-temporary-change` / `mechanical_removal` / `excluded`.
  - `report.html` contains the screening section.
- `run --output …\run2 --reference report.html results.csv results_manifest.json` (copied from run1) exited 0, and `verify --run …\run2 --reference …` exited 0, with `verification.json` status `matches`. Only runtime fields differed (`exported_at`, the report runtime block).

**Decision-report parity.**
- `python -W ignore scripts/capture_projection_baseline.py --out %TEMP%\baseline_v6s2` on the working tree was compared field by field with the Session 1 clean `git archive HEAD` capture (`%TEMP%\baseline_v6s1_head`; `HEAD` is still `f4a65dc`).
- All four cases (`bay_jimmy_mapped`, `typed_marsh`, `rocky_esi_1A`, `mangrove`) have the same outcome, scope and classes, with 0 exceptions.
- Each report differs only in `version.source_tree`, `version.source_tree_changes` and `version.source_tree_note`. `summary.json` differs only in the four `report_sha256_normalized` values, which follow from those provenance fields.
- Every number, class, outcome and option is identical. The frozen `results/projection_baseline` was not touched (environment drift vs frozen: see Session 1).

**Browser verification** (Playwright headless Chromium, the `chromium-headless-shell` set up in Session 1; server `streamlit run src/shoreline_remediation/dashboard.py --server.port 8771 --server.headless true`, stopped afterwards).
- Journey, run at **1440×900** and **390×844**:
  1. `?page=studio&qlat=29.4&qlon=-89.9&qshore=marsh`: the quick view shows the "Input provenance" caption with "illustrative starter", and no banner for one generic intervention.
  2. The assumptions expander shows "Illustrative starter" pills.
  3. Choosing Manual removal + Low pressure flushing gives exactly one identical-starter banner.
  4. "Open in the workspace editor" shows the technique selector carrying the arm's code and an "Evidence Assessment screening:" notice.
  5. Selecting Mechanical removal shows the red "Evidence Assessment screening: Excluded." notice with "does not make this technique admissible", the 10A rule reason (`marsh_aggressive_inelig`, 20 of 20 combinations) and the caveat.
  6. The "Curve shape" popover shows "New curve shape" and "Keep compatible inputs". At 390 px it stays within the viewport.
  7. "Calculate all scenarios" makes the results show the banner with "Coinciding scenarios".
  8. The trajectory shows "Input provenance at this point" with badge pills and the screening line.
- **Result: 8/8 steps passed at both sizes.** At every step: 0 page errors, 0 console errors, 0 `stException`, 0 document horizontal overflow, 0 clipped buttons and 0 badges past the viewport edge.
- The harness (`v6s2_browser.py`) and screenshots were kept in the session scratch folder, not in the repo.
- Harness notes: Streamlit multiselect dropdowns stay open after Enter, so click outside them. Popovers on mobile close by clicking their button again, not with Escape. Excluded techniques are not offered in the quick multiselect.

**Scientific and design limitations (kept as-is).**
- The screening is **habitat-level only**. Scenario Studio knows no point-level oil category, oiling class, wave exposure or season, so the annotation reports combination counts and conditions; it is not site-specific screening. The quick view's live, condition-specific Assessment status per technique is unchanged and remains the authoritative per-run view.
- **The catalogue must be regenerated** (`python -W ignore scripts/build_technique_screening.py`, about 6.5 min) whenever the knowledge tables, screening rules or `DEFAULT_OPTIONS` change. Its pipeline version and knowledge checksums are recorded. The 8-sample drift test catches most, not all, divergence; `--check` compares in full.
- 9A tidal flat, 8E and 10E have no Assessment entry and are reported as **Not screened** (unknown, not absent).
- "Not excluded" is never a recommendation or an efficacy claim. Assumed effects remain user arithmetic whatever technique is mapped.
- A quick-view arm gets a `technique_code` only when its option is in the catalogue (all 15 current options are). The free-text basis written by the quick view names the arm's original technique; if the user re-maps the code in the editor, the basis text is not rewritten.
- The curve-shape switch keeps only inputs with identical role, name and unit. No value is ever converted between shapes.

---

## Next Precise Task (Session 3)

Implement **Session 3** from [CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md](./CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md): the read-only
Bay Jimmy plot-group observation adapter and treatment-data readiness / OR&R 42 contract.

Starting state:
- Sessions 1 and 2 are uncommitted on `model_v5_5`, still on top of `f4a65dc`. Commit them when the owner authorizes, or build on them in place.
- Where each Session 3 item goes:
  - **Bay Jimmy adapter:** `scenario_studio/evidence.py`. Zengel 2015/2022 retreat, cover and 0–10 cm tPAH, with support and depth compatibility checks.
    - Adoption must set origin `evidence_adopted`, which the Session 2 badges already show as "Adopted from cited evidence".
    - Block equating plot transects with the 100 m NAIP cell, and block incompatible analyte or depth metadata.
    - The observed Zengel rates already sit in the `projections` catalogue. Scenario Studio may import `projections.catalogue` but none of the forbidden modules; see `tests/test_scenario_workspace.py`.
  - **Treatment records:** a new `src/shoreline_remediation/treatment_records.py` with the `untreated` / `treated` / `treatment_unknown` schema and the OR&R 42 georeferenced crosswalk validator. Then `validation/treatment_data_readiness.py` writing `results/ml_benchmarks/treatment_data_readiness.{json,csv}` (a new versioned path only).
  - Tests: `tests/test_scenario_evidence.py` and a new `tests/test_treatment_records.py`.
- Keep CWV-1.0 (NO-GO), EVTHD/Refugio (closed), `run_decision()`, `models/registry.json` and the frozen `results/` checksums untouched.
- Re-verify as in Sessions 1–2:
  - targeted plus full pytest (expect only the pre-existing external_retreat protocol-hash failure);
  - capture-baseline parity against a clean `HEAD` capture;
  - headless Chromium at `1440×900` and `390×844` if the UI changes (adoption panels).
