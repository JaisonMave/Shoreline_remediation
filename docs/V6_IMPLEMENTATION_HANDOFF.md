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
| **Session 1** | Unified Map & Scenario Studio shell + `?page=studio` URL/nav aliasing | **Complete; committed on `model_v6` (`f5d2a6a` docs, `77641f5` code; not pushed)** | `ui_nav.py`, `ui_landing.py`, `ui_intl_cases.py`, `ui_scenario_studio.py`, `ui_theme.py`; record below |
| **Session 2** | Visible provenance badges, identical-starter banner, workspace curve-shape selector & screening exclusion/harm annotations | **Complete; committed on `model_v6` (`77641f5`; not pushed)** | `scenario_studio/{badges,screening,workspace,editor,quick,report,replay}.py`, `technique_screening.json`, `scripts/build_technique_screening.py`, `ui_scenario_*.py`; record below |
| **Session 3** | Bay Jimmy observation adapter (`Zengel 2015/2022`) + paired treatment schema / `OR&R 42` crosswalk validator & readiness matrix | **Complete; committed on `model_v6` (`7353a5d`)** | `scenario_studio/evidence.py`, `treatment_records.py`, `validation/treatment_data_readiness.py`, `results/ml_benchmarks/treatment_data_readiness.*`; record below |
| **Session 4** | Process model v3 (`adr_shoreline_transport_v1_2` erosion/burial/depth-operator ablations + per-fold empirical `k` refit) | **Complete; committed on `model_v6` (`3ff8f41`). Gate FAIL: v3 stays experimental** | `shoreline_transport.py`, `validation/f5_process_v3.py`, `results/f5_process_v3/`, `models/process_model_v3.json`, `tests/test_f5_process_v3.py`; record below |
| **Session 5** | Multi-model ML & GP residual benchmark Part A: Marsh-edge loss (`ML-T1` LOBO + block GP + monotone L1/quantile boosting/GAM) & sand-beach diagnostic (`ML-T3`) | **Complete; committed on `model_v6` (`bdfefcf`). No candidate for promotion; registry unchanged** | `ml_benchmark.py`, `validation/ml_edge_loss_benchmark.py`, `tests/test_ml_benchmark.py`, `results/ml_benchmarks/{edge_loss_*,beach_loso_diagnostic.csv}`; record below |
| **Session 6** | Multi-model ML & Hybrid Process+GP benchmark Part B: Soil PAH (`ML-T2` exact station GP on process/empirical OOF residuals) + `Models` page readout & synthesis report | **Complete; committed on `model_v6` (`a4614d0`). No candidate for promotion; registry unchanged. IV-2.0 CRLF fix committed as `32f0bb8`** | `validation/ml_pah_hybrid_benchmark.py`, `ml_benchmark.py` (`ExactGP`), `model_validation_data.py`, `ui_models.py`, `tests/test_ml_pah_hybrid.py`, `docs/V6_ML_AND_PROCESS_FINDINGS.md`, `results/ml_benchmarks/pah_*`; record below |
| **Session 7** | Unified three-outcome scenario card/report (Phase A/B), gated coupling check (Phase C), full regression + Chromium journeys at `1440×900` & `390×844` | **Complete; committed on `model_v6`. Coupling gate FAIL: outcomes stay uncoupled; registry unchanged** | `scenario_studio/bundle.py`, `replay.py`, `ui_scenario_bundle.py`, `validation/coupling_check.py`, `results/ml_benchmarks/coupling_*`, `tests/test_scenario_bundle.py`, `tests/test_coupling_check.py`; record below |
| **V6.1** | Pre-specified refinement study: A class geometry (process), B leave-one-training-basin-out stack (ML-T1), C class-bias-centred monotone boosting (ML-T2) | **Complete; committed on `model_v6`. C registered by owner decision as experimental card `pah_hgbr_l1_mono_v1` (not validated, no adapter, outside `run_decision()` and Scenario Studio); A and B fail gates; shared wider-band follow-up deferred to backlog** | `docs/V6_1_REFINEMENT_PROTOCOL.md`, `docs/V6_1_REFINEMENT_RESULTS.md`, `validation/v6_1_refinement_experiments.py`, `results/v6_1_refinements/`, `models/pah_hgbr_l1_mono_v1.json`, `tests/test_v6_1_refinements.py`; record below |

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

## Session 3 Record: Bay Jimmy Adapter and Treatment-Data Readiness (complete, uncommitted)

**Branch and starting point.**
- Branch `model_v6` was created from `f4a65dc` with the owner's authorisation and has two local commits (not pushed):
  - `f5d2a6a`: the V6 plan and documentation setup;
  - `77641f5`: the Sessions 1 and 2 code.
- `git status` was clean before Session 3 started. All Session 3 work is **uncommitted** for owner review.

**Files.**
- New:
  - `src/shoreline_remediation/treatment_records.py`
  - `validation/treatment_data_readiness.py`
  - `tests/test_treatment_records.py`
  - `results/ml_benchmarks/treatment_data_readiness.json` (sha256 `40d1f8f4d3709a96…`)
  - `results/ml_benchmarks/treatment_data_readiness.csv` (sha256 `5f88a5822c4ec0e5…`)
- Modified:
  - `scenario_studio/evidence.py`: the Bay Jimmy adapter.
  - `scenario_studio/editor.py`: `preview_value` and `adopt_value`; `adopt_coordinates` and `reverify` generalised to both adapters.
  - `scenario_studio/workspace.py`: three new transfer codes.
  - `ui_scenario_studio.py`: the Bay Jimmy panel.
  - `ui_intl_cases.py`: the "Open in Scenario Studio" caption and docstrings now say that Bay Jimmy plot-group records can be adopted there, but never as the NAIP edge cell.
  - `tests/test_scenario_evidence.py` and `tests/test_scenario_studio_ui.py`; both were also normalised to CRLF, as they had mixed line endings.
  - `docs/SCENARIO_STUDIO_WORKSPACE.md`, `docs/F6_TREATMENT_RECORDS.md` and this ledger.
- Not touched:
  - `decision_pipeline.py`, `models/registry.json` and every frozen `results/` directory;
  - the CWV protocol and qualification matrix;
  - the EVTHD/Refugio records.
- The only new results path is `results/ml_benchmarks/`.

**Bay Jimmy adapter (`evidence.bay_jimmy()`, adapter `bay-jimmy-zengel/1`, location `LOCAL-BAYJIMMY`).** It is read-only. It reads three files, and their sha256 digests are recorded on every candidate:
- the GRIIDC erosion workbook (`data/external/zengel2022/zengel2022_griidc_erosion.xlsx`, doi:10.7266/VF524143);
- the GRIIDC vegetation workbook (`data/external/zengel2022_meta/dataset_compiled_for_GRIIDC.xlsx`, doi:10.7266/n7-cn03-z792);
- the Zengel 2015 S1 group means (`data/external/zengel2015/zengel2015_group_means.csv`).

What it provides:
- **Records are plot-group means.**
  - Groups: `untreated_heavy`, manual, mechanical and `unoiled_reference`.
  - Endpoints:
    - retreat rate (m/yr) at each survey cutoff, measured from the common origin `2010-12-04`;
    - total vegetation cover (%) by year;
    - 0–10 cm tPAH (43–45 compounds).
  - Plot-transect anchors are available for adopting coordinates.
- **Consistency check.** The untreated rate at the last cutoff (`2016-10-05`) is **2.193348 m/yr**. This equals GB-1.0 rule B, which the test checks against the independent loaders.
- **Three modes.**
  - Own group (untreated) adopts directly.
  - Another plot group needs the `group_condition` transfer.
  - The reference group fills only condition inputs: a decaying `background_rate`, a logistic `target_cover` or a concentration `background`. Its spatial check uses every anchor.
- **The manual-group rate is context only**, never an adoptable fill.
- **Hard blocks:** these cannot be overridden with a transfer.
  - A point identified with the 100 m NAIP edge cell: `BJ_NAIP_CELL = 8018_32612`, or any `ix_iy` cell pattern in station_id, transect_id, name or note.
  - A point identified with an observed station.
  - tPAH whose analyte is not the 43–45 PAH sum or has no stated compound count.
  - tPAH whose matrix is not soil or sediment.
  - tPAH whose depth is not 0–10 cm (0–0.1 m is accepted).
- **Transfers.** These are soft: the value can be adopted only after the transfer is explicitly accepted. The new codes in `workspace.TRANSFER_CODES` are:
  - `group_condition`;
  - `basis_unverified`, which is always set for tPAH because the dry or wet basis is not recorded;
  - `observation_date_differs`, set when the scenario starts more than 31 days after the observation.

  Location, date and habitat transfers reuse the existing codes.
- **Provenance and checks.**
  - Adoption sets origin `evidence_adopted`, so the Session 2 badges show "Adopted from cited evidence".
  - Adoption records the source digest, and `reverify` reports changed or unavailable sources.
  - Adoption loads no Assessment, screening or Streamlit module, and a test checks this.

**UI.** The editor gains "Inspect and adopt Bay Jimmy records" for each point. It has three tabs:
- plot-transect coordinates;
- retreat rates;
- cover and tPAH.

Each value is previewed with its compatibility verdict, then adopted one input at a time. Transfer adoptions need the acceptance checkbox.

**Treatment records (`treatment_records.py`, schema `treatment-records/1`).** It contains validators only; nothing is fitted or scored.
- **Status values:**
  - `untreated` needs a documented set-aside, control or no-treatment basis;
  - `treated` needs a technique code plus dates, intensity, equipment, repeat visits and trampling mitigation. Each may be `not_recorded`, but none may be blank;
  - `treatment_unknown` needs a reason.
- **Labels.** `status_from_label` never maps a blank, NaN or "Unknown" label to `untreated`. It raises on a label it does not recognise, for example "Reference".
- **OR&R 42 contract** (F6 §5):
  - `validate_zone`:
    - figures 35/36/39/40 on pages 58/62/68/70, with each class drawn from its own figure;
    - the tool code fits the class;
    - manual or mechanical removal is allowed only with the page whose text names the method, otherwise `treated_unspecified`;
    - a potential zone is `treatment_unknown`.
  - `validate_georef`: 8–12 control points, and an RMSE of at most 100 m unless a reason is given.
  - `join_cells`:
    - 50 m buffer around the 100 m `ix_iy` cells in EPSG:32615;
    - majority by length, with a conflict flag;
    - a tie is `treatment_unknown`;
    - the planting overlay never outvotes the treatment shoreline;
    - an unreached cell is `treatment_unknown`.
  - `qa_sample` / `qa_result`: seed 42, 20 per group, pass at 18.
  - `overlap_audit`: lists the SCAT segments, NAIP cells and DIVER stations within each class's buffer.

**Readiness record (`python -W ignore validation/treatment_data_readiness.py`).** It has 16 rows. **0 of 16 are ready beyond description.**

| Source / group | Rows | Readiness |
| --- | --- | --- |
| Bay Jimmy untreated (comparator: unoiled reference) | retreat (9 plots, 63 visits, 7 surveys, 2010-12-04 to 2016-10-05); cover (9 plots, 6 years 2011–2016); tPAH (n 9, 2011–2012) | `descriptive_only` |
| Bay Jimmy manual removal (comparator: untreated) | retreat (5 plots, 35 visits, 7 surveys); cover (2 years); tPAH (2 years) | `descriptive_only` |
| Bay Jimmy mechanical removal | retreat (6 plots, 24 visits, starting 2011-11-13, not from the common origin) | `not_observed_since_origin` |
| Bay Jimmy mechanical removal | cover (9 plots, 6 years); tPAH (2012 only, n 5) | `descriptive_only` |
| OR&R 42 (manual, mechanical, treated_unspecified, set-aside) | 4 | `not_ingested`: the PDF is absent locally, and the NOAA IR download returned HTTP 403 |
| EVTHD; Refugio | 1 each | `closed` |
| CWV-1.0 | 1 | `no_go` |

- The JSON also records:
  - the input digests (erosion `e1615f13…`, vegetation `bb2b4891…`, tPAH `335ba128…`, EVTHD record `ed4b73f9…`, Refugio record `1eee773c…`);
  - the schema;
  - the four Bay Jimmy `TreatmentRecord`s;
  - the OR&R 42 contract constants;
  - the gate states `{CWV-1.0: NO-GO, EVTHD: closed, Refugio: closed, OR&R 42: not_ingested}`.
- Output is deterministic: two runs gave identical hashes, and a test regenerates both files byte for byte.

**Tests (Python 3.11, Streamlit 1.67.0, Windows).**
- `tests/test_treatment_records.py`: **22 passed**.
- `tests/test_scenario_evidence.py`: **42 passed**. This includes 7 new Bay Jimmy test functions, one of them parametrised over 4 analyte/depth cases.
- The new AppTest `test_bay_jimmy_records_are_adopted_one_input_at_a_time` in `tests/test_scenario_studio_ui.py` passed.
- Targeted run across `test_scenario_evidence.py`, `test_scenario_studio_ui.py`, `test_treatment_records.py`, the V5.4 shell tests and `test_scenario_workspace.py`: **198 passed** (173 s).
- Full suite, `python -m pytest -q -p no:cacheprovider --tb=short`: **1 failed, 1,713 passed, 5 skipped** (1,387.34 s).
  - That is the 1,680 from Session 2 plus 33 new tests.
  - The single failure is the same pre-existing, unrelated CRLF protocol-hash test, `tests/test_external_retreat.py::test_protocol_sections_1_to_8_are_unchanged_since_the_freeze`.

**Decision-report parity.** `scripts/capture_projection_baseline.py --out <dir>` was run on the working tree and compared with a clean `git archive HEAD` (`77641f5`) extract.
- All four cases (`bay_jimmy_mapped`, `typed_marsh`, `rocky_esi_1A`, `mangrove`) differ only in `version.source_tree`, `source_tree_changes` and `source_tree_note`.
- `summary.json` differs only in the four `report_sha256_normalized` values.
- Every number, class, outcome and option is identical.

**Browser verification** (Playwright headless Chromium, same set-up as Session 2; server on port 8771, stopped afterwards). The journey ran at **1440×900** and **390×844**:
1. Workspace editor, Bay Jimmy study location, add point "Edge A" (29.44, −89.89). The Bay Jimmy expander appears.
2. The panel opens, showing "Read-only plot-group records" and "Plot transect coordinates".
3. Coordinates tab, untreated group, anchor `3_L`: the preview says "study-context point linked to transect 3_L".
4. Adopting it reports "Only its coordinates changed".
5. Retreat tab, reference retreat, unoiled group, 2016-10-05: the "assumes the point is in that condition" transfer is shown. "Adopt as a transfer assumption" stays disabled until the transfer is accepted.
6. Untreated group, 2016-10-05: the preview shows "Compatible: same endpoint and unit" and 2.19335.
7. Adopting it reports "Adopted 2.19335 m/yr from bj-rate:untreated_heavy:2016-10-05".
8. With an initial offset of 0, "Calculate all scenarios" gives no missing inputs and shows "Input provenance at this point".

- **Result: 8/8 steps at both sizes.** At every step: 0 page errors, 0 console errors, 0 document horizontal overflow and 0 clipped buttons.
- The harness (`v6s3_browser.py`) and screenshots stay in the session scratch folder.

**Scientific and design limitations (kept as-is).**
- **Records are plot-group means, not site-specific predictions.**
  - Adopting one to a point is an explicit user assumption, recorded with its transfers.
  - Plot transects are never equated with the 100 m NAIP edge cell.
- **Mechanical-group retreat starts on 2011-11-13**, not the common origin. Its rates are therefore not comparable since oiling, and the readiness record marks it `not_observed_since_origin`.
- **tPAH has no verified basis.** The dry or wet basis is not recorded in the Zengel 2015 group means, so `basis_unverified` is always required.
- **No treatment contrast is estimated.** The groups are few and confounded with position, so the record is description only. No treatment effect, model or ranking follows from it.
- **OR&R 42 is not ingested and no zone has been digitised.** The validators define the contract for when the PDF is obtained by hand (F6 §5).
- CWV-1.0 remains NO-GO pending Q1–Q7. EVTHD and Refugio remain closed and were only referenced by record digest.

---

## Session 4 Record: Process Model v3 and Leak-Free F5 Retest (complete, committed `3ff8f41`)

**Starting state.**
- Branch `model_v6`, `HEAD` `7353a5d` (Session 3), then `77641f5`, `f5d2a6a`, `f4a65dc`; not pushed.
- `git status` was clean before Session 4 started.
- Session 4 was left uncommitted for owner review. The owner then authorised one local commit of exactly its six paths: `3ff8f41` "Add process model v3 and the leak-free F5 retest", not pushed.

**Gate verdict: FAIL.**
- `process_model_v3` (`P_v3c_burial`, calibrated) beats its own prior but **not** the leak-free empirical baseline `B_emp_fold` on the core set:
  - station MAE **0.7925** vs **0.7635** (difference +0.0290, 90% CI −0.0036 to +0.0624).
- The card stays `status: "experimental"`, `label: "illustrative"`, `decision_path: false`.
- Nothing was wired into `decision_pipeline`, the registry or the UI.

**Files.**

| File | Change |
| --- | --- |
| `src/shoreline_remediation/shoreline_transport.py` | Modified. Adds `process_options=None` to `simulate_transect()`. `None` runs the unchanged `adr_shoreline_transport_v1_1` path; any dict (even `{}`) runs the new opt-in `simulate_transect_v1_2()` (`adr_shoreline_transport_v1_2`). The shared set-up is factored into `_coefficients()`, `_dispersion_operator()` and `_summary_row()` with the v1_1 arithmetic verbatim. Adds `validate_process_options()`, `band_average()`, `sampled_band_m()`. `PARAMETER_TABLE` is unchanged (19 names). |
| `validation/f5_process_v3.py` | New. Pre-specified ablation and gate (module docstring, fixed before the gated run); parallel engine runs; run-once guard; `--out/--n` smoke mode that cannot write the gated files or card. |
| `tests/test_f5_process_v3.py` | New: 20 tests. |
| `results/f5_process_v3/` | New: `ablation_cv.csv`, `station_predictions.csv`, `posterior_v3.csv`, `mass_balance_check.json`, `summary.txt`. |
| `models/process_model_v3.json` | New card: experimental, `decision_path: false`, engine `adr_shoreline_transport_v1_2`. |

**Engine v1_2 (opt-in; `process_options` keys).**
- **State.** Five per-cell pools (surface labile/recalcitrant, subsurface labile/recalcitrant, **buried**) plus five integrated cumulative sinks (evaporated, biodegraded, exported, treatment-removed, **eroded**). Mass balance is exact by construction and is reported per row as `mass_balance_error_kg`.
- **`retreat_rate_m_per_yr`** (marsh types only; rejected elsewhere).
  - The grid is in the frame of the moving marsh edge.
  - Every pool is advected toward cell 0 at u = r/365.25 m/day (first-order upwind; clean marsh enters at the landward boundary).
  - The flux through cell 0 is `eroded_oil_kg`. Zone properties stay attached to the edge.
- **`burial_rate_cm_per_yr`.** Moves surface oil out of the 0–5 cm surface horizon at k_b = (a/365.25)/5 per day into the buried pool.
  - ASSUMED: buried oil is anoxic and isolated (no degradation or upwelling) but is lost if the edge erodes it.
  - `residual_oil_kg` stays surface + subsurface; `buried_oil_kg` is reported separately.
- **`seasonal_start_date`** (+ optional `seasonal_amplitude_c` 8, `seasonal_peak_day_of_year` 201, `seasonal_mean_c` = run temperature; all ASSUMED).
  - T(t) = mean + A·cos(2π(doy − peak)/365.25) scales both biodegradation rates by Q10^((T − T_run)/10). Evaporation is not forced.
  - `survey_date` becomes the calendar date (start + day).
- **Sampled-horizon observation operator.**
  - `sampled_pah_0_2cm_kg_m2` is the mean surface-recalcitrant density over the original oiled band, in the edge frame, with fractional cell overlap. A fully eroded band is read at the current edge (next 0.5 m).
  - `sampled_pah_deeper_kg_m2` adds the subsurface recalcitrant pool.
  - Rationale: the recalcitrant pool carries the PAH, because DIVER PAH/hopane in heavy marsh shows no decline (k = +0.018/yr, 90% CI −0.047 to +0.077). PAH loss is therefore physical.
- **Extra unrounded v1_2 columns:** `initial_oil_kg`, the six sink/burial columns, `mass_balance_error_kg`, `edge_retreat_m`, `temperature_c`, the two `sampled_pah_*` columns.
- Validation of options: unknown keys, negative or non-finite rates, seasonal keys without a start date, and a peak day outside [1, 366] all raise `ValueError`.

**Default path: byte-identical.**
- 792 comparisons against the `HEAD` (`7353a5d`) module. Full frames (CSV bytes, excluding `survey_date`, which uses `date.today()`) and profiles matched exactly. The grid covered:
  - 7 shoreline types × 4 oil categories × 3 treatments × 9 argument variants (thickness, penetration, season, every `parameter_overrides` key, `return_profiles`, multi-year survey days);
  - every treatment × 3 wave exposures with profiles.
- `tests/test_f5_process.py`, `tests/test_impact_models.py` and `tests/test_v5_1_governance.py` pass unchanged (59 passed, 1 skipped).

**Mass balance** (`mass_balance_check.json`). Identity: surface + subsurface + evaporated + biodegraded + exported + treatment-removed + eroded + buried = initial.
- All 13,500 v1_2 calibration runs (3 modes × 3 classes × 1,500 draws): max relative error **4.41 × 10⁻⁸**.
- Four stress cases, max relative error by case:
  - prior upper bounds, retreat 6 m/yr, burial 4 cm/yr: 3.9 × 10⁻¹⁰;
  - prior lower bounds: 9.4 × 10⁻⁹;
  - `manual_removal` with all mechanisms: 1.9 × 10⁻¹⁰;
  - sand beach `low_pressure_flushing` with burial and 12 °C seasonal amplitude: 2.5 × 10⁻⁸.
- Overall max **4.41 × 10⁻⁸** < 10⁻⁶: **pass**.
- v1_2 with no mechanism vs v1_1 (median draw): residual differs by at most 0.001 kg (one output rounding unit; relative 4.3 × 10⁻⁸ heavy, 3.5 × 10⁻⁷ moderate). The difference comes from the solver tracking the extra sink states.

**Design (pre-specified in the `validation/f5_process_v3.py` docstring).**
- **Targets.**
  - Core (gated): `process_uncertainty.load_targets()`, i.e. **130 cells / 61 heavy + moderate stations**, all 0–2 cm. The core set is asserted identical to F5 v2.
  - Extended (not gated): light + moderate + heavy, **188 cells / 85 stations**. Of the 88 oiled stations, 3 have no later campaign.
  - Folds: whole stations, 5-fold, `station_folds(seed=20261114)` over each set's own stations.
- **Modes**, all sharing the frozen v2 base draws (`default_rng(20261114).random((1500, 4))`: `labile_fraction`, `k_up`, `v_out_scale`, `evap`):
  - `P_v2_repro`: v1_1 bulk operator (F5 v2 verbatim).
  - `P_v3a_obs`: v1_2, no mechanism, sampled operator.
  - `P_v3b_erosion`: + retreat.
  - `P_v3c_burial`: + burial + seasonal forcing (gated).
- **New priors** (independent unit streams `SEED+101`, `SEED+102`):
  - `retreat_rate_m_per_yr`: lognormal, median 1.657 m/yr (geometric mean of Bay Jimmy unoiled 1.2513 and untreated heavy 2.1933 m/yr to 2016-10-05; Zengel et al. 2022, GRIIDC doi:10.7266/VF524143), σ_ln 0.75, bounds [0.1, 6].
  - `burial_rate_cm_per_yr`: lognormal, median 0.95 cm/yr (coastal Louisiana vertical accretion median 9.5 mm/yr, n = 274; Jankowski et al. 2017, Nat Commun 8:14792, doi:10.1038/ncomms14792), σ_ln 0.75, bounds [0.1, 4].
- **Light scenario** (extended only, ASSUMED): coverage 20%, thickness 2 mm, otherwise `marsh_case`.
- **Calibration** as F5 v2: Gaussian σ 0.75; station-mean log-likelihood on training stations only; held-out weighted median.
- **Baselines.**
  - `B_emp_full`: published full-sample k (leaks; historical).
  - `B_emp_fold`: `validation.pah_decline.fit_m1` refit inside each fold on every DIVER PAH cell except that fold's test stations.
  - `fit_m1` on all cells reproduces the published k exactly: light 0.242231, moderate 0.377980, heavy 0.430162.
- **Gate** (`P_v3c_burial` calibrated, core): all four must hold.
  1. MAE < own prior.
  2. MAE < `B_emp_fold`.
  3. |bias| ≤ |bias(`B_emp_fold`)| + 0.05.
  4. Max mass-balance relative error < 10⁻⁶.

**Core results** (61 stations, 130 cells; held-out station MAE of ln(PAH/first PAH); bias = mean station mean(pred − obs), positive means too little decline).

| Model | MAE | Bias | MAE − `B_emp_fold` [90% CI] | MAE heavy | MAE moderate | ESS full / fold min |
| --- | --- | --- | --- | --- | --- | --- |
| `B_emp_full` (historical, leaks) | 0.7499 | +0.0374 | −0.0137 [−0.0235, −0.0033] | 0.7123 | 0.8040 | – |
| **`B_emp_fold`** | **0.7635** | +0.0260 | 0 | 0.7215 | 0.8240 | – |
| `P_v2_repro` prior | 0.7946 | +0.2269 | +0.0311 [−0.0113, +0.0727] | 0.7852 | 0.8081 | – |
| `P_v2_repro` calibrated | 0.7748 | +0.0849 | +0.0113 [−0.0094, +0.0340] | 0.7429 | 0.8207 | 361.8 / 276.2 |
| `P_v3a_obs` prior | 0.7981 | +0.0297 | +0.0346 [−0.0040, +0.0729] | 0.7497 | 0.8678 | – |
| `P_v3a_obs` calibrated | 0.7995 | +0.0328 | +0.0360 [−0.0014, +0.0730] | 0.7487 | 0.8727 | 1372.8 / 936.7 |
| `P_v3b_erosion` prior | 0.8728 | −0.2651 | +0.1093 [+0.0346, +0.1879] | 0.7079 | 1.1102 | – |
| `P_v3b_erosion` calibrated | 0.8039 | +0.0011 | +0.0403 [+0.0028, +0.0781] | 0.7330 | 0.9059 | 267.3 / 155.0 |
| `P_v3c_burial` prior | 0.9644 | −0.5362 | +0.2008 [+0.0894, +0.3146] | 0.7433 | 1.2827 | – |
| **`P_v3c_burial` calibrated (gated)** | **0.7925** | −0.0342 | +0.0290 [−0.0036, +0.0624] | **0.7188** | 0.8986 | 71.8 / 43.4 |

- Per-fold ESS for `P_v3c_burial`: 43.4, 177.8, 81.5, 85.3, 112.3.
- **Gate checks:** beats own prior **True** (0.7925 < 0.9644); beats `B_emp_fold` **False**; bias within margin **True** (|−0.0342| ≤ 0.0260 + 0.05); mass balance **True**. **GATE: FAIL.**
- **F5 v2 reproduced exactly:**
  - prior 0.7945791912, calibrated 0.7747745241, ESS 361.75 (all equal to the frozen v2 card);
  - historical full-sample empirical **0.7499** (0.7498628337).
- **Extended set** (85 stations, 188 cells; not gated):
  - `B_emp_fold` 0.7220, `B_emp_full` 0.7158;
  - `P_v2_repro` calibrated 0.7430; `P_v3a_obs` 0.7744; `P_v3b_erosion` 0.7749; `P_v3c_burial` 0.7746 (+0.0526, 90% CI +0.0122 to +0.0934; ESS 11.2).
  - Every process mode is significantly worse than `B_emp_fold` on the extended set.

**Findings.**
1. **The leak-free empirical baseline is the bar.** Refitting k inside each fold raises the empirical MAE from the historical 0.7499 to **0.7635**. The frozen F5 v2 comparison against 0.7499 was therefore slightly unfair to the process model. Even so, the v2 process model (0.7748) and v3 (0.7925) still lose to it.
2. **The sampled-horizon operator alone does not help** (`P_v3a_obs` 0.7995 vs `P_v2_repro` 0.7748). It splits the two classes in opposite directions:
   - too little decline for heavy (station bias +0.149);
   - too much for moderate (−0.134).

   Observed moderate stations decline *less* than heavy (median ln ratio −0.34 vs −0.57). The model's narrower, thinner moderate band (8 m, 10 mm vs 13 m, 25 mm) loses its recalcitrant oil faster to edge export and dispersion.
3. **Erosion and burial over-remove at their literature priors** (prior bias −0.27 and −0.54). The data pull both down:
   - retreat posterior median **0.77 m/yr** (90% 0.27–1.97) vs prior 1.62;
   - burial **0.46 cm/yr** (90% 0.23–1.31) vs prior 0.95;
   - `v_out_scale` shrinks to 0.17 (90% 0.10–0.50; shrink 0.92).
4. **Heavy and moderate want different physics.**
   - `P_v3c_burial` beats `B_emp_fold` on **heavy** stations (0.7188 vs 0.7215; bias +0.053 vs −0.016).
   - It loses badly on **moderate** stations (0.8986 vs 0.8240; bias −0.160, too much decline). One parameter set is shared across classes, and the moderate band is depleted faster by edge processes.
   - A class-specific band/thickness or retreat term is the obvious next hypothesis. It was **not** tested here, to avoid post-hoc tuning.
5. **Unidentifiable parameters.** Under the recalcitrant operator, `labile_fraction` and `evap` do not affect the prediction. `posterior_v3.csv` flags them `affects_prediction = False`, and their "posteriors" are prior noise.
6. **ESS falls as mechanisms are added** (1373 → 267 → 72 full-data; fold minimum 43). The importance sampler is still adequate but near its limit for v3c.

**Out-of-fold predictions for Session 6** (`station_predictions.csv`).
- One row per target cell for `set` ∈ {core, extended}, with columns:
  - `station`, `oil_class`, `state`, `fold`, `depth_class`, `t0`, `t`, `obs`;
  - `B_emp_full`, `B_emp_fold`;
  - `<mode>_prior` and `<mode>_calibrated` for all four modes;
  - `P_v3c_burial_calibrated_p05/_p95`.
- Calibrated predictions are strictly out-of-fold; the folds are the same as F5 v2.
- A test recomputes the gated MAE from this file to 1e-12.

**Tests** (`tests/test_f5_process_v3.py`, 20):
- default path is v1_1 with no v1_2 columns;
- mass closure in 5 option sets plus a treated beach;
- all-off ≈ v1_1;
- erosion and burial each lower the sampled index;
- calendar seasonal forcing;
- 6 option-validation cases;
- band operator;
- **leakage test**: corrupting fold-0 test stations' own PAH data leaves their `B_emp_fold` predictions unchanged to 1e-12, and changes other folds;
- output consistency (exact v2 reproduction, OOF MAE recomputation, mass pass, card experimental/`decision_path: false`, summary ↔ card gate);
- the v3 card is absent from `registry.json` and `decision_pipeline.py`.

**Verification.**
- Targeted: `tests/test_f5_process.py` + `tests/test_f5_process_v3.py` + `tests/test_current_status_docs.py`: **50 passed**.
- Full suite: **1 failed, 1733 passed, 5 skipped in 1272.77s** (the Session 3 baseline was 1 failed, 1713 passed, 5 skipped; +20 = the new `tests/test_f5_process_v3.py`). The single failure is the pre-existing `tests/test_external_retreat.py::test_protocol_sections_1_to_8_are_unchanged_since_the_freeze` (CRLF checkout changes the frozen protocol hash; unrelated to V6).
- **Decision-report parity** vs a clean `git archive HEAD` (`7353a5d`) extract with `scripts/capture_projection_baseline.py`:
  - all four cases (`bay_jimmy_mapped`, `typed_marsh`, `rocky_esi_1A`, `mangrove`) differ only in `version.source_tree`, `source_tree_changes`, `source_tree_note`;
  - `summary.json` differs only in the four `report_sha256_normalized` values.
- `git diff` is empty for `results/f5_process/`, `models/process_model_v2.json`, `models/registry.json`, `decision_pipeline.py`, `process_uncertainty.py`, `process_model.py` and every tracked `results/` file.
- No UI file changed, so no browser check was needed.
- CWV-1.0 remains NO-GO; EVTHD and Refugio remain closed and untouched.

**Limitations (kept as-is).**
- Seasonal forcing parameters, the light-class scenario and buried-oil isolation are ASSUMED.
- One parameter set is shared across oiling classes.
- Cleanup is unrecorded at DIVER stations.
- The Jankowski accretion median was read from the published Table 1 summary (via a search snippet), not re-derived from the station data.
- The retreat prior transfers Bay Jimmy plot-group means to all Barataria stations.

---

## Session 5 Record: Multi-Model ML and GP Benchmark, Part A (complete, committed `bdfefcf`)

**Starting state.**
- Branch `model_v6`. Step 1 committed Session 4 as `3ff8f41`, local and not pushed; log `3ff8f41`, `7353a5d`, `77641f5`, `f5d2a6a`, `f4a65dc`.
- `git status` was clean before Session 5 started.
- All Session 5 work is **uncommitted** for owner review.

**Verdict: no candidate for promotion.**
- **ML-T1.** Eleven challengers beat `OLS_M1` on cross-basin point MAE, and in each the paired 2 km-block bootstrap 90% CI lies wholly below 0. Every one of them fails the interval gates: pooled cross-conformal Winkler (c) and basin-by-class coverage (d).
- **ML-T3.** Nothing beats the 4-category Turnbull baseline on pooled IBS.
- Nothing was wired into `decision_pipeline`, the registry, the UI or any model card.

**Files.**

| File | Change |
| --- | --- |
| `src/shoreline_remediation/ml_benchmark.py` | New. Reusable leakage-safe benchmark library. <ul><li>**Interface:** `TaskSpec`, then `Model.fit(train, spec)` / `predict(X without target)` / `predict_interval` / `artifacts()` / `describe()`.</li><li>**Models:** `MeanModel`, `OLSModel`, `LinearModel` (Ridge/Huber, standardised or B-spline basis, penalty tuned by inner grouped CV), `QuantileLinear` (L1/pinball, optional spline, native q05/q95), `HGBRModel` and `XGBModel` (monotone L1 or multi-quantile), `ForestModel`, `BlockGP`, `NystroemGP`, `ResidualHybrid`, `ConvexStack`.</li><li>**Inner-CV helpers:** `grouped_folds`, `oof_predictions`, `select_by_inner_cv`.</li><li>**Conformal:** `conformal_offsets`, `class_offsets`, `apply_offsets`, and `nested_residuals` (cross = leave-one-training-basin-out, else block `GroupKFold`; split = 25% of training blocks).</li><li>**Runner:** `run_outer_cv` (joblib, order-stable) and `collect_predictions`.</li><li>**Scoring:** `point_metrics`, `interval_metrics`, `winkler`, `group_coverage`, `block_bootstrap_mae_diff`.</li></ul> |
| `validation/ml_edge_loss_benchmark.py` | New. Pre-specified design and verdict rules in the module docstring. Runs ML-T1 (LOBO, gated subset, quarantined within-basin diagnostic) and ML-T3 (LOSO). The `--models/--out/--skip-*` smoke mode refuses to write `results/ml_benchmarks/`. |
| `tests/test_ml_benchmark.py` | New: 48 tests. |
| `results/ml_benchmarks/` | New: `edge_loss_leaderboard.csv`, `edge_loss_per_basin.csv`, `edge_loss_intervals.csv`, `edge_loss_within_basin_diagnostic.csv`, `beach_loso_diagnostic.csv`, `edge_loss_summary.txt`. The Session 3 `treatment_data_readiness.*` files are untouched. |

**Leakage contract** (enforced by tests).
- **Outer split.** Every model is fitted only on outer-training rows. Test rows reach `predict` with the target column dropped; a test model asserts this inside outer, OOF, hybrid and stack calls.
- **Inner tuning.** Penalties, spline-L1 α and the Nyström ridge, plus hybrid OOF residuals and the convex weight `w` with its candidate, all come from an inner `GroupKFold(5)` over 2 km blocks (`basin|cell_2km`, 575 blocks) inside the training rows.
- **Conformal offsets.** These come from nested residuals of training rows only:
  - cross-conformal: leave-one-training-basin-out;
  - split-conformal: `GroupShuffleSplit` of 25% of training blocks.
  - Both use the V5 Phase 0.2 rule: per-class rank-corrected offsets, falling back to all classes when a class has fewer than 100 calibration cells.
- **No dense cell-level kernel.**
  - The exact GP is fitted on 2 km block means only: blocks with at least 5 training cells, 287–347 rows per fold. `BlockGP` refuses more than 2,000 rows.
  - Nyström landmarks (400) are drawn from training rows.
  - No 12,696 × 12,696 kernel is ever built.

**Pre-specified settings** (ASSUMED, fixed in the docstring before the gated run).
- **Splines:** cubic B-splines, 5 quantile knots, constant extrapolation.
- **Trees:** depth 3, minimum leaf / child weight 50, L2 1, learning rate 0.05, 300 rounds; XGB subsample 0.8.
- **Monotone constraints:** + on `log_fetch` and `pre_rate`.
- **Forests:** depth 6, minimum leaf 50.
- **Block GP:** `C·Matern(ν=1.5, ARD) + White`, `normalize_y`, 2 restarts.
- **Stack:** `w` in {0, 0.05, …, 1}. Candidates: `Quantile_L1`, `Huber`, `Spline_GAM_Huber`, `HGBR_L1_Mono`, `XGB_L1_Mono`, `GP_Block_Exact` and both hybrids.
- **Bootstrap:** B = 2000, seed 20261114.
- **Heavy-bias tolerance:** 0.10 m/yr (ASSUMED).
- **Disclosed grid change.** One ML-T3 change was made after a smoke run and before the gated run. `PE_Ridge_CountyTuned` (λ = 100) and `Logistic_Horizon_CountyTuned` (C = 0.01) chose the edge of their grids, so each grid was widened by one decade: λ up to 1000, C down to 0.001. Inner CV then chose interior values (λ = 100; C = 0.01–0.1). No ML-T1 setting was changed after seeing outer results.

**Verdict rule** (ML-T1). A model is `candidate_for_owner_promotion_review` only if all four hold:
- **(a) Point accuracy.** Either it beats OLS in both gated folds, or its pooled 3-basin MAE is below OLS with at least 2 of 3 basins better and a worst-basin MAE no worse. In addition, the 90% paired block-bootstrap upper bound of the pooled MAE difference must be below 0.
- **(b) Heavy bias.** |heavy-cell bias| ≤ |OLS heavy-cell bias| + 0.10.
- **(c) Winkler.** Pooled cross-conformal Winkler ≤ OLS.
- **(d) Group coverage.** Every basin-by-class group with n ≥ 100 has cross-conformal coverage in [0.80, 0.97].

**Exact reproductions.**

| Check | Result |
| --- | --- |
| `OLS_M1` LOBO MAE vs the `edge_loss_v1` card | 1.2955798504036 (card 1.2955798504035527; difference below 1e-12) |
| `M0` vs the card | 1.4164885444260 |
| P2 gated M1: pooled / Barataria / Breton | 1.3297 / 1.3065 / 1.3687 |
| `OLS_M1` cross-conformal pooled (= V5 P0 gated method): coverage / width / Winkler | **0.901 / 6.33 / 11.30** |
| Per-basin Winkler: Barataria / Breton / Terrebonne | 12.101 / 11.276 / 10.262, equal to V5 P0 |
| ML-T3 pooled IBS: baseline / PE / XGB AFT | 0.2156 / 0.2837 / 0.3174, equal to V5 |

**ML-T1 leaderboard** (outer LOBO, 12,696 cells, m/yr).
- Δ is the pooled MAE difference against `OLS_M1`, with its paired 2 km-block bootstrap 90% CI.
- Coverage and Winkler are pooled cross-conformal at 90%.
- "Groups" counts basin-by-class groups with n ≥ 100 that are in band.
- Gated = Barataria + Breton.

| # | Model | MAE 3-basin | MAE gated | Barataria | Breton | Terrebonne | RMSE | Heavy bias | Δ vs OLS [90% CI] | Cov | Winkler | Groups | Verdict (fails) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `Spline_GAM_L1` | **1.2420** | **1.3045** | 1.2837 | 1.3396 | 1.1111 | 2.1654 | −0.437 | −0.0536 [−0.0657, −0.0418] | 0.895 | 11.306 | 9/12 | point gain, fails gates (c, d) |
| 2 | `Quantile_L1` | 1.2494 | 1.3104 | 1.2903 | 1.3441 | 1.1218 | 2.1743 | −0.480 | −0.0462 [−0.0568, −0.0362] | 0.895 | 11.385 | 9/12 | point gain (c, d) |
| 3 | `Spline_GAM_Huber` | 1.2510 | 1.3111 | 1.2884 | 1.3493 | 1.1250 | 2.1702 | −0.444 | −0.0446 [−0.0561, −0.0338] | 0.897 | 11.335 | 8/12 | point gain (c, d) |
| 4 | `Huber` | 1.2522 | 1.3126 | 1.2913 | 1.3485 | 1.1257 | 2.1743 | −0.464 | −0.0434 [−0.0532, −0.0342] | 0.896 | 11.368 | 9/12 | point gain (c, d) |
| 5 | `Convex_Stack` | 1.2637 | 1.3186 | 1.3027 | 1.3453 | 1.1488 | 2.1734 | −0.492 | −0.0319 [−0.0423, −0.0215] | 0.897 | 11.312 | 9/12 | point gain (c, d) |
| 6 | `HGBR_L1_Mono` | 1.2662 | 1.3230 | 1.3088 | 1.3469 | 1.1474 | 2.1781 | −0.490 | −0.0294 [−0.0408, −0.0179] | 0.897 | 11.350 | 9/12 | point gain (c, d) |
| 7 | `HGBR_Quantile_Mono` | 1.2662 | 1.3230 | 1.3088 | 1.3469 | 1.1474 | 2.1781 | −0.490 | −0.0294 [−0.0408, −0.0179] | 0.897 | 11.350 | 9/12 | point gain (c, d) |
| 8 | `XGB_L1_Mono` | 1.2684 | 1.3280 | 1.3143 | 1.3509 | 1.1438 | 2.1762 | −0.503 | −0.0272 [−0.0390, −0.0155] | 0.897 | 11.335 | 9/12 | point gain (c, d) |
| 9 | `XGB_Quantile_Mono` | 1.2685 | 1.3285 | 1.3155 | 1.3503 | 1.1429 | 2.1764 | −0.497 | −0.0271 [−0.0392, −0.0152] | 0.896 | 11.317 | 9/12 | point gain (c, d) |
| 10 | `GP_Nystroem` | 1.2781 | 1.3149 | 1.2985 | 1.3425 | 1.2010 | 2.1931 | −0.436 | −0.0175 [−0.0271, −0.0085] | 0.898 | 11.355 | 9/12 | point gain (c, d) |
| 11 | `Ridge` | 1.2813 | 1.3199 | 1.2987 | 1.3555 | 1.2006 | 2.1853 | −0.451 | −0.0142 [−0.0176, −0.0108] | 0.898 | 11.334 | 9/12 | point gain (c, d) |
| 12 | `Spline_GAM_Ridge` | 1.2848 | 1.3282 | 1.3052 | 1.3669 | 1.1940 | 2.1917 | −0.457 | −0.0107 [−0.0233, +0.0012] | 0.899 | 11.376 | 9/12 | not better (a, c, d) |
| 13 | **`OLS_M1`** | 1.2956 | 1.3297 | 1.3065 | 1.3687 | 1.2241 | 2.1888 | −0.446 | 0 | 0.901 | **11.298** | 9/12 | reference |
| 14 | `Hybrid_OLS_Plus_HGBR_Mono` | 1.2959 | 1.3490 | 1.3340 | 1.3742 | 1.1846 | 2.1854 | −0.435 | +0.0003 [−0.0083, +0.0090] | 0.901 | 11.297 | 10/12 | not better (a, d) |
| 15 | `ExtraTrees` | 1.2961 | 1.3179 | 1.3067 | 1.3366 | 1.2506 | 2.1879 | −0.355 | +0.0005 [−0.0102, +0.0111] | 0.899 | 11.266 | 9/12 | not better (a, d) |
| 16 | `RandomForest` | 1.3074 | 1.3332 | 1.3077 | 1.3762 | 1.2534 | 2.2012 | −0.451 | +0.0118 [+0.0005, +0.0230] | 0.897 | 11.365 | 9/12 | not better (a, c, d) |
| 17 | `M0` | 1.4165 | 1.4715 | 1.4993 | 1.4247 | 1.3013 | 2.3009 | −0.410 | +0.1209 [+0.0923, +0.1473] | 0.896 | 11.687 | 9/12 | reference |
| 18 | `Hybrid_OLS_Plus_BlockGP` | 1.4275 | 1.4836 | 1.4034 | 1.6183 | 1.3099 | 2.2882 | −0.432 | +0.1319 [+0.1048, +0.1599] | 0.904 | 11.585 | 9/12 | not better (a, c, d) |
| 19 | `GP_Block_Exact` | 1.4896 | 1.5463 | 1.4745 | 1.6669 | 1.3708 | 2.3712 | −0.555 | +0.1940 [+0.1644, +0.2258] | 0.897 | 11.964 | 9/12 | not better (a, b, c, d) |

- Gated-subset MAE difference for the leader `Spline_GAM_L1`: −0.0252 [−0.0351, −0.0158].
- Tuned values (inner CV, per outer fold):
  - `Huber` penalty 100;
  - `Ridge` 1000;
  - `GP_Nystroem` ridge 100 (γ ≈ 0.084–0.090);
  - `Spline_GAM_L1` α 1e-3 / 1e-3 / 1e-4;
  - `Convex_Stack`: Terrebonne w = 0.95 `HGBR_L1_Mono`, Barataria w = 0.80 `XGB_L1_Mono`, Breton w = 0.90 `HGBR_L1_Mono`.

**ML-T1 intervals** (90%; `edge_loss_intervals.csv` has every model × type × scope × basin-by-class row).
- **Cross-conformal** (leave-one-training-basin-out; primary): pooled coverage 0.895–0.904; Winkler 11.27 (`ExtraTrees`) to 11.96 (`GP_Block_Exact`); OLS 11.298.
  - Per-basin Winkler (OLS → `Spline_GAM_L1`): Barataria 12.101 → 12.224, Breton 11.276 → 11.189, Terrebonne 10.262 → 10.193.
- **Group failures are shared by every model** (the V5 P0 pattern):
  - Breton Very_Light over-covers (0.98–0.99);
  - Terrebonne Very_Light under-covers (0.70–0.79);
  - Terrebonne Light under-covers (0.71–0.80; only `Hybrid_OLS_Plus_HGBR_Mono` reaches 0.80+).
  - `Spline_GAM_Huber` also has Barataria Light at 0.972.
- **Split-conformal** (25% of training blocks) under-covers for every model: 0.866–0.885, width 5.29–6.08, Winkler 11.28–12.11.
- **Native intervals:**
  - `Quantile_L1` 0.884 / 5.84 / 11.45;
  - `HGBR_Quantile_Mono` 0.865 / 5.33 / 11.19;
  - `XGB_Quantile_Mono` 0.864 / 5.43 / 11.24;
  - `GP_Block_Exact` (GP σ + within-block variance) 0.922 / 7.61 / 11.77.

**Within-basin diagnostic.** Labelled in every row `WITHIN-BASIN INTERPOLATION DIAGNOSTIC - NOT CROSS-BASIN TRANSFER`: `GroupKFold(5)` by 2 km block inside each basin, point metrics only.

| Model | MAE | RMSE | Bias | Heavy bias |
| --- | --- | --- | --- | --- |
| `HGBR_L1_Mono` | 1.2105 | 2.1132 | +0.063 | −0.319 |
| `XGB_L1_Mono` | 1.2125 | 2.1135 | +0.064 | −0.309 |
| `Spline_GAM_Huber` | 1.2155 | 2.1194 | +0.067 | −0.295 |
| `Quantile_L1` | 1.2294 | 2.1468 | +0.052 | −0.463 |
| `Huber` | 1.2305 | 2.1445 | +0.047 | −0.454 |
| `GP_Nystroem` | 1.2388 | 2.1186 | −0.007 | −0.397 |
| `Hybrid_OLS_Plus_HGBR_Mono` | 1.2433 | 2.1234 | +0.061 | −0.273 |
| `RandomForest` | 1.2435 | 2.1045 | −0.006 | −0.307 |
| `OLS_M1` | 1.2712 | 2.1370 | −0.007 | −0.363 |
| `Hybrid_OLS_Plus_SpatialBlockGP` (ix, iy) | 1.2938 | **2.1005** | +0.028 | **−0.045** |
| `M0` | 1.3888 | 2.2845 | 0.000 | −0.700 |
| `Hybrid_OLS_Plus_BlockGP` | 1.3923 | 2.2387 | −0.062 | −0.547 |
| `GP_Block_Spatial` (ix, iy) | 1.4028 | 2.2393 | +0.129 | −0.333 |
| `GP_Block_Exact` | 1.4316 | 2.2867 | −0.074 | −0.797 |

**ML-T3 sand-beach LOSO diagnostic.** 1,007 series; inner county `GroupKFold(5)`; IBS over 90/180/365/730 d on known-status rows.

| Model | AL | MS | FL | Pooled IBS | Brier 365 | 365-d \|pred − Turnbull\| (pp, state mean) | Quintile calibration MAE 365 (pp) | Tuned (AL/MS/FL) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **`Baseline_Turnbull_4cat`** | 0.2555 | **0.2277** | **0.1896** | **0.2156** | 0.2155 | **14.1** | 23.7 | – |
| `PE_Survival` (V5) | 0.3061 | 0.2702 | 0.2800 | 0.2837 | 0.2854 | 20.2 | 27.7 | – |
| `XGB_AFT_secondary` (V5) | 0.2941 | 0.2997 | 0.3377 | 0.3174 | 0.3132 | 23.1 | 30.2 | – |
| `PE_Ridge_CountyTuned` | 0.2751 | 0.2806 | 0.2388 | 0.2587 | 0.2601 | 22.6 | 25.6 | λ 100/100/100 |
| `Convex_Baseline_PE` | 0.2689 | 0.2367 | 0.1957 | 0.2242 | 0.2247 | 15.1 | **20.1** | w 0.5/0.4/0.1 |
| `Logistic_Horizon_CountyTuned` | 0.2696 | 0.2622 | 0.2350 | 0.2506 | 0.2537 | 19.6 | 23.4 | C 0.01/0.1/0.01 |
| `HGBC_Mono_Horizon` | **0.2408** | 0.2909 | 0.2470 | 0.2572 | 0.2619 | 18.5 | 21.5 | iterations 150/50/150 |

- Observed 365-d Turnbull persistence: AL 0.550, MS 0.541, FL 0.219.
- Every learner under-predicts MS (0.17–0.38) and over-predicts FL (0.41–0.54).
- Diagnostic verdicts: every challenger is `diagnostic_not_better_than_baseline`. `HGBC_Mono_Horizon` wins in AL only (1/3).

**Scientific takeaways.**
1. **The loss function matters more than flexibility.** Every L1 or robust linear model beats OLS on cross-basin MAE, in all three basins, with block-bootstrap CIs wholly below 0 (`Spline_GAM_L1` −0.054, i.e. −4.1%; `Quantile_L1` −0.046; `Huber` −0.043). But RMSE barely moves (2.165–2.174 vs 2.189), and pooled bias shifts from +0.009 to +0.05–0.08. These models estimate the **conditional median** of a heavy-tailed retreat rate, not the mean. Whether the decision quantity should be a median or a mean rate is an owner question; under a mean-loss framing OLS stays appropriate.
2. **Extra flexibility adds little across basins.**
   - Splines add only −0.007 over linear L1.
   - Monotone shallow L1 boosting (gated 1.323) fixes P2's unconstrained L2 HGBR failure (gated 1.4118) but trails linear L1. Forests do not beat OLS.
   - Inner block-CV inside the training basins rewards flexibility: `Convex_Stack` chose boosting with w 0.80–0.95, yet its outer gain (−0.032) is below that of plain `Quantile_L1`. Inner folds that mimic the outer grouping (leave-one-training-basin-out) are the obvious refinement. It was not tested here, to avoid post-hoc tuning.
3. **Environmental-space GPs do not transfer.**
   - The exact block-mean GP is worse than `M0` (1.490). Block means discard cell-level exposure variation, and the unseen basin's blocks lie off the training manifold.
   - The OLS + block-GP residual hybrid degrades OLS (1.428). Its fitted residual length-scales are short (≈0.09–0.8 standardised units), so it learns basin-specific residual structure.
   - Only the cell-level Nyström GP mean helps a little (1.278).
4. **Interval failure is structural, not model-specific.**
   - No model passes the basin-by-class coverage gate. All share V5 P0's Terrebonne Light/Very_Light under-coverage and Breton Very_Light over-coverage, a basin shift in residual scale that per-class conformal cannot absorb.
   - Within-training-basin split-conformal is optimistic for a new basin (0.866–0.885), so leave-one-training-basin-out cross-conformal is the right calibration.
   - Pooled Winkler differences between models are small (11.27–11.96).
5. **Heavy-oiled cells are under-predicted by every model** (heavy bias −0.36 to −0.56 m/yr). The exposure features do not carry the oiling effect, so ML on these features cannot close the D32-type gap.
6. **Within a basin, interpolation is easier and rewards flexibility** (boosting 1.211 vs OLS 1.271). A spatial (ix, iy) block-GP residual removes almost all heavy-cell bias (−0.045) and gives the lowest RMSE. This shows spatially autocorrelated, oiling-linked loss that does **not** transfer across basins. It is quarantined and is not evidence for cross-basin use.
7. **ML-T3.** The 4-category Turnbull baseline remains best. County-tuned shrinkage substantially repairs the parametric PE model (0.2837 → 0.2587 at λ = 100), confirming that its covariates overfit across states. The baseline–PE convex blend is closest (0.2242) and best calibrated by quintile (20.1 pp). State shift (FL persistence 0.22 vs AL/MS 0.55) dominates every learner.

**Tests** (`tests/test_ml_benchmark.py`, 48).
- **Target corruption** of outer-test rows (×11 model types: tuned Ridge, spline Huber, spline L1 with quantiles, HGBR and XGB quantile, RF, block GP, Nyström, both hybrids, stack) leaves unchanged every artifact, the predictions, cross and split conformal offsets and residuals, and the tuned values:
  - artifacts: scalers, spline knots, kernel θ and GP training set, landmarks and γ, penalties, quantile coefficients, OOF residuals, `w` and the training-row prediction fingerprint;
  - checks are exact equality.
- **Feature corruption** of outer-test rows leaves every fitted artifact unchanged (×11).
- **Non-vacuity:** corrupting training-row targets changes the fit (×11).
- Named inner artifacts are exposed.
- No model's predict sees the target.
- Hybrid residuals equal the inner OOF residuals and differ from in-sample residuals.
- `ConvexStack` keeps w within [0, 1], gives w = 0 for an identical candidate, and gives w > 0.5 for OLS against the mean.
- Nyström landmarks are training rows.
- Exact GP refuses more than 2,000 rows.
- Conformal, class-offset and Winkler helpers equal `validation/v5_p0_common.py` exactly.
- Serial and parallel runs are identical.
- The block bootstrap is paired and deterministic.
- **Real data:**
  - exact `OLS_M1`/`M0` card reproduction (< 1e-12), the P2 gated values and the V5 P0 interval triple;
  - a cheap-model rerun (`M0`, `OLS_M1`, `Huber`, `Quantile_L1`) reproduces the committed per-basin, interval and leaderboard rows exactly;
  - partial runs cannot overwrite `results/ml_benchmarks/`;
  - the committed leaderboard is complete with allowed verdicts, and within-basin rows carry the quarantine label;
  - beach reproductions are exact, and the λ = 0.01 ridge wrapper equals `fit_model`;
  - nothing is wired into `decision_pipeline.py` or `registry.json`.

**Verification.**
- Benchmark run: `python -W ignore validation/ml_edge_loss_benchmark.py --n-jobs 15`, 434 s on 16 CPUs. Determinism rests on:
  - fixed seeds;
  - order-stable joblib collection;
  - a serial vs parallel identity test;
  - the cheap-model rerun test, which reproduces the committed CSV rows exactly.
- Targeted: `tests/test_ml_benchmark.py` + `tests/test_current_status_docs.py`: **75 passed**.
- Full suite: **1 failed, 1781 passed, 5 skipped** (1955 s). Session 4 had 1733 passed; Session 5 adds 48. The single failure is the pre-existing `tests/test_external_retreat.py::test_protocol_sections_1_to_8_are_unchanged_since_the_freeze`: the CRLF working-copy hash of `docs/EXTERNAL_RETREAT_PROTOCOL.md`, unrelated and unchanged since Session 2.
- **Decision-report parity** vs a clean `git archive HEAD` (`3ff8f41`) extract with `scripts/capture_projection_baseline.py`:
  - all four cases differ only in `version.source_tree`, `source_tree_changes` and `source_tree_note`;
  - `summary.json` differs only in the four `report_sha256_normalized` values.
- `git status`: no tracked file modified, only the 9 new untracked Session 5 paths. Therefore `decision_pipeline.py`, `models/registry.json`, `models/process_model_v*.json`, `results/f5_process*/`, `results/p2_basin_holdout/`, `results/v5_p0/` and `results/v5_beach/` have zero diff.
- No UI file changed. CWV-1.0 remains NO-GO; EVTHD and Refugio remain closed and untouched.

**Limitations.**
- Tree, spline, GP and stack settings and the heavy-bias tolerance are ASSUMED.
- ML-T3 monotone directions (+ on `sodistro`, `log_tb`) are ASSUMED.
- The edge-loss target is cell-level NAIP retreat with the known `edge_loss_v1` measurement noise.
- Within-basin numbers are interpolation diagnostics only.
- The gated subset reuses the same LOBO fits as the 3-basin run, so it is not an independent test.

---

## Session 6 Record: ML-T2 Soil PAH Multi-Model, Exact GP and Process Hybrids, Synthesis and Models Page (complete, committed `a4614d0`)

Started from `model_v6` at `bdfefcf` (Session 5 commit, preceded by `3ff8f41`, `7353a5d`, `77641f5`, `f5d2a6a`; not pushed).

**Step 1 (before Session 6).**
- In the Session 5 record of this ledger, 150 literal `?` placeholders were replaced with their UTF-8 symbols (`Nyström`, `−`, `–`, `×`, `α`, `λ`, `ν`, `σ`, `≤`, `≥`, `Δ`, `…`); LF preserved.
- The Session 5 files were committed as `bdfefcf` (not pushed), and `git status` was clean before Session 6 began.

**Files.**

| Path | Change |
| --- | --- |
| `validation/ml_pah_hybrid_benchmark.py` | New ML-T2 runner. Its docstring pre-specifies the design, models and gates before the first full run. It writes only to `results/ml_benchmarks/pah_*`. A partial run (`--models`, `--skip-loso`) is refused unless `--out` points elsewhere. |
| `src/shoreline_remediation/ml_benchmark.py` | Additive library changes: `ExactGP` (ARD `ConstantKernel × Matern(ν=1.5) + WhiteKernel`, cell level, refuses more than `MAX_EXACT_GP_ROWS`, native mean ± 1.645·sd interval); `_Basis(linear_idx=)`, which keeps chosen columns linear and standardised next to the spline basis; `ResidualHybrid(native_from_residual=)`, which places a GP residual's posterior interval on top of the base prediction. The Session 5 behaviour is unchanged, and `tests/test_ml_benchmark.py` passes unchanged. |
| `src/shoreline_remediation/model_validation_data.py` | Read-only V6 loaders: `process_v3_gate`, `ml_edge_loss`, `ml_pah`, `ml_beach`, plus `V6_FINDINGS_DOC` and `V6_NOTE`. A missing file gives a `missing` entry, never an exception. `import json` moved to module top. |
| `src/shoreline_remediation/ui_models.py` | Fourth tab on the `Models` page, **"V6 process & ML benchmark"**. It holds process v3 (Experimental + Gate failed badges, gate table), ML-T1 (leaderboard, "no candidates"), ML-T2 (core leaderboard; extended and leave-one-state-out in expanders, both marked diagnostic) and ML-T3 (diagnostic badge), each with an `_unavailable` fallback. |
| `tests/test_ml_pah_hybrid.py` | New: 33 tests (below). |
| `tests/test_ui_stage3.py` | The tab-count assertion is now per page (evidence 3, models 4), because of the new V6 tab. |
| `docs/V6_ML_AND_PROCESS_FINDINGS.md` | New synthesis of Sessions 4–6, with every number read from committed or deterministic artifacts. |
| `results/ml_benchmarks/` | New: `pah_hybrid_leaderboard.csv`, `pah_intervals.csv`, `pah_loso_state_diagnostic.csv`, `pah_summary.txt`. The Session 3 and Session 5 files are untouched. |

`decision_pipeline.py`, `models/registry.json`, `models/process_model_v*.json`, `results/f5_process*/`, `results/p2_basin_holdout/`, `results/pah_decline/`, `results/v5_p0/`, `results/v5_beach/`, CWV-1.0 and EVTHD/Refugio are untouched.

**Design (pre-specified).**
- **Target and score.** The target is ln(PAH_sum(t)/PAH_sum(t0)) at 0–2 cm. MAE and bias are station-weighted (the F5 convention), with a paired 90% station bootstrap of the difference against `B_emp_fold` (2,000 resamples).
- **Sets.**
  - **Core (gated):** heavy + moderate, 61 stations / 130 cells.
  - **Extended (diagnostic):** adds light, 85 stations / 188 cells.
  - Both use the precomputed whole-station `fold` column of `results/f5_process_v3/station_predictions.csv`. It is asserted, never recomputed.
  - **Leave-one-state-out (diagnostic):** 196 stations / 482 cells, outer folds LA / MS / AL / FL, with an `oil_unknown` indicator. `P_v3c` is not applicable outside LA.
- **Features.** `elapsed, t0, ln_pah0, est_share0, d_scat_m, oil_ord, lat, lon`, plus `elapsed × oil_ord` for linear models only. Monotone trees use −1 on `elapsed`.
- **Inner CV.** Whole-station `GroupKFold(4)` on outer-training stations only, for:
  - tuning;
  - inner out-of-fold base residuals;
  - convex stack weights `w ∈ [0, 1]`;
  - whole-station cross-conformal offsets (90%, pooled over oiling classes, finite-sample rank correction).
- **How the inner base residuals are formed.**
  - **`B_emp_fold`.** `BempModel` refits `pah_decline.fit_m1` on the DIVER station × campaign cells, excluding every evaluation station that is not in the current training frame.
    - At the outer level this equals F5 exactly (max |diff| 2.2 × 10⁻¹⁶).
    - Inside an inner fold it also excludes the inner-validation stations, so inner OOF residuals never see the inner-validation or outer-test stations.
  - **`P_v3c_burial_calibrated`.** `ProcessModel` holds the 1,500 gated-mode engine draws per class. They are the prior and use no targets (cached at `%TEMP%\ml_pah_hybrid_cache`). The draws are re-weighted by the station log-likelihood of the current training rows only.
    - This equals `f5_process_v3.calibrate` fold by fold (tested).
    - Inner OOF residuals use weights computed from inner-training rows only.
- **Models (19).**
  - References: `M0_zero`, `B_emp_fold`, `P_v3c_burial_calibrated`.
  - Linear and spline: `Quantile_L1` (q 0.5, plus q 0.05 / 0.95), `Huber`, `Ridge`, `Spline_GAM_L1`, `Spline_GAM_Ridge`.
  - Trees: `HGBR_L1_Mono`, `HGBR_Quantile_Mono`, `XGB_L1_Mono`, `XGB_Quantile_Mono` (depth 2, min leaf / min child weight 10, L2 1, 200 iterations), `RandomForest`, `ExtraTrees` (depth 4, min leaf 10).
  - GP: `GP_Exact` (2 optimizer restarts, `normalize_y`).
  - Hybrids and stack: `Hybrid_Pv3_Plus_ExactGP`, `Hybrid_Pv3_Plus_HGBR_Mono`, `Hybrid_Bemp_Plus_ExactGP`, and `Convex_Stack` (base `B_emp_fold`; candidates `P_v3c`, `GP_Exact`, `Quantile_L1`, `HGBR_L1_Mono`, `Hybrid_Pv3_Plus_ExactGP`; inner-CV choice of candidate and w on a 0.05 grid).
- **Core gates.**
  - (a) MAE < `B_emp_fold`, 90% upper bound < 0, and better in ≥ 3/5 folds.
  - (b) |bias| overall, heavy and moderate each ≤ the `B_emp_fold` value + 0.05.
  - (c) Cross-conformal Winkler ≤ that of `B_emp_fold`.
  - (d) Heavy and moderate cross-conformal coverage in [0.80, 0.97] (each class n ≥ 50 cells).
  - Passing all four makes a model only a *candidate for owner review*; nothing is promoted automatically.

**Reproduction.**
- `B_emp_fold` 0.7635 core / 0.7220 extended and `P_v3c_burial_calibrated` 0.7925 / 0.7746 are reproduced inside `run_outer_cv`, including the native p05/p95.
- Max |diff| to the F5 v3 columns is 2.2 × 10⁻¹⁶.

**ML-T2 core leaderboard (gated; station-weighted ln MAE).**

| Model | MAE | Bias | Δ vs B_emp [90%] | Folds better | MAE heavy / moderate | Bias heavy / moderate | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `HGBR_L1_Mono` (= `HGBR_Quantile_Mono`) | 0.6759 | −0.014 | −0.088 [−0.152, −0.021] | 5 | 0.698 / 0.644 | −0.100 / +0.109 | point gain, fails (b) |
| `XGB_L1_Mono` | 0.6802 | −0.026 | −0.083 [−0.159, −0.007] | 4 | 0.706 / 0.643 | −0.087 / +0.063 | point gain, fails (b) |
| `XGB_Quantile_Mono` | 0.6920 | −0.008 | −0.072 [−0.147, +0.006] | 4 | 0.723 / 0.648 | −0.082 / +0.100 | not better |
| `ExtraTrees` | 0.7004 | −0.025 | −0.063 [−0.122, −0.004] | 4 | 0.682 / 0.727 | −0.073 / +0.043 | point gain, fails (b) |
| `Quantile_L1` | 0.7039 | −0.068 | −0.060 [−0.141, +0.022] | 4 | 0.762 / 0.621 | −0.122 / +0.010 | not better |
| `Ridge` | 0.7130 | −0.027 | −0.051 [−0.123, +0.024] | 4 | 0.751 / 0.659 | −0.078 / +0.047 | not better |
| `RandomForest` | 0.7138 | −0.005 | −0.050 [−0.123, +0.025] | 3 | 0.707 / 0.723 | −0.100 / +0.133 | not better |
| `Hybrid_Pv3_Plus_HGBR_Mono` | 0.7279 | +0.054 | −0.036 [−0.103, +0.032] | 4 | 0.723 / 0.736 | +0.020 / +0.103 | not better |
| `Spline_GAM_Ridge` | 0.7355 | −0.003 | −0.028 [−0.104, +0.051] | 3 | 0.763 / 0.696 | +0.019 / −0.035 | not better |
| `Huber` | 0.7409 | −0.011 | −0.023 [−0.110, +0.066] | 3 | 0.801 / 0.655 | −0.053 / +0.050 | not better |
| `Convex_Stack` | 0.7457 | −0.031 | −0.018 [−0.089, +0.055] | 3 | 0.776 / 0.702 | −0.121 / +0.100 | not better |
| `Spline_GAM_L1` | 0.7510 | −0.036 | −0.013 [−0.075, +0.053] | 3 | 0.770 / 0.724 | −0.102 / +0.059 | not better |
| **`B_emp_fold`** | **0.7635** | +0.026 | reference | – | 0.722 / 0.824 | −0.016 / +0.087 | reference |
| `GP_Exact` | 0.7776 | +0.116 | +0.014 [−0.067, +0.089] | 1 | 0.797 / 0.750 | +0.083 / +0.164 | not better |
| **`P_v3c_burial_calibrated`** | **0.7925** | −0.034 | +0.029 [−0.004, +0.062] | 1 | 0.719 / 0.899 | +0.053 / −0.160 | reference |
| `Hybrid_Pv3_Plus_ExactGP` | 0.8210 | +0.087 | +0.057 [−0.018, +0.138] | 2 | 0.818 / 0.825 | +0.106 / +0.061 | not better |
| `Hybrid_Bemp_Plus_ExactGP` | 0.8487 | +0.081 | +0.085 [+0.011, +0.165] | 1 | 0.852 / 0.843 | +0.005 / +0.189 | not better; fails (d), heavy coverage 0.973 |
| `M0_zero` | 0.8809 | +0.499 | +0.117 [+0.036, +0.195] | 0 | 0.876 / 0.888 | +0.473 / +0.537 | reference |

**Candidates for owner promotion review: none.**
- Gate (a) is passed by `HGBR_L1_Mono` / `HGBR_Quantile_Mono`, `XGB_L1_Mono` and `ExtraTrees`. All four fail gate (b) because their heavy-class bias (−0.073 to −0.100) exceeds |−0.016| + 0.05.
- `HGBR_Quantile_Mono` (q 0.5) gives the same point prediction as `HGBR_L1_Mono` (absolute loss), by construction.

**Inner-CV selections (core, per outer fold).**
- `Quantile_L1` α: 0.01 / 0.03 / 0.03 / 0.03 / 0.03.
- `Ridge` penalty: 10 / 10 / 100 / 10 / 100.
- `Convex_Stack`: w = 1 / 1 / 0.55 / 0.75 / 0.9, with candidates `HGBR_L1_Mono` / `Quantile_L1` / `GP_Exact` / `GP_Exact` / `HGBR_L1_Mono`.
- `P_v3c` effective sample size: 43–178.

**Intervals (core, cell level, nominal 90%).**

| Model | Native coverage / width / Winkler | Cross-conformal coverage / width / Winkler | Cross heavy / moderate coverage |
| --- | --- | --- | --- |
| `GP_Exact` (mean ± 1.645 sd) | 0.762 / 2.44 / 5.01 | 0.877 / 3.04 / 4.58 | 0.890 / 0.860 |
| `Hybrid_Pv3_Plus_ExactGP` | 0.800 / 2.74 / 4.86 | 0.931 / 3.47 / 4.82 | 0.945 / 0.912 |
| `Hybrid_Bemp_Plus_ExactGP` | 0.746 / 2.79 / 5.41 | 0.931 / 3.64 / 4.93 | 0.973 / 0.877 |
| `Quantile_L1` (q05 / q95) | 0.862 / 2.81 / 4.30 | 0.908 / 3.26 / **4.17** | 0.890 / 0.930 |
| `HGBR_Quantile_Mono` | 0.715 / 1.88 / 5.38 | 0.931 / 3.28 / 4.55 | 0.945 / 0.912 |
| `XGB_Quantile_Mono` | 0.746 / 2.04 / 5.28 | 0.931 / 3.26 / 4.53 | 0.932 / 0.930 |
| `P_v3c_burial_calibrated` (draw 5–95%) | 0.139 / 0.31 / 13.47 | 0.900 / 3.46 / 4.63 | 0.918 / 0.877 |
| `B_emp_fold` | – | 0.908 / 3.53 / 5.03 | 0.932 / 0.877 |

- Extended native: `GP_Exact` 0.840 / 2.29 / **3.89**, which is the best native Winkler and slightly better than its own cross-conformal 3.99. `Quantile_L1` 0.894 / 2.97 / 4.13. `P_v3c` 0.101 / 0.21 / 13.88.
- Native GP and quantile-boosting intervals under-cover with about 100 training cells. The `P_v3c` draw spread is parameter uncertainty only. Whole-station cross-conformal intervals hold 0.88–0.95 for every model.

**Does an exact GP correct `P_v3c`'s moderate over-depletion?** Partly.
- `Hybrid_Pv3_Plus_ExactGP` moves the moderate bias from −0.160 to +0.061 and the moderate MAE from 0.899 to 0.825, with no post-hoc physics edit.
- But it degrades heavy stations, with MAE 0.719 → 0.818 and bias +0.053 → +0.106. Overall it is worse (0.8210).
- The monotone-boosting residual hybrid is the better physics + ML combination (0.7279, passes bias gate (b)). It still does not beat `B_emp_fold`.

**Extended set (diagnostic).**
- Point gains with upper bound < 0 and 5/5 folds better:
  - `XGB_L1_Mono` 0.6223 and `HGBR_L1_Mono` 0.6264;
  - `XGB_Quantile_Mono` 0.6358 (4/5 folds);
  - `Quantile_L1` 0.6420, `ExtraTrees` 0.6438, `Hybrid_Pv3_Plus_HGBR_Mono` 0.6512 and `Convex_Stack` 0.6527.
- All of these are `diagnostic:point_gain_fails_gates`: heavy bias −0.06 to −0.15 and light bias +0.07 to +0.26.
- `GP_Exact` 0.6746 (upper bound +0.028); `B_emp_fold` 0.7220; `Hybrid_Pv3_Plus_ExactGP` 0.7317; `P_v3c` 0.7746 (light bias −0.318).

**Leave-one-state-out (diagnostic; pooled station-weighted MAE).**
- `Convex_Stack` 0.6017, `ExtraTrees` 0.6227, `B_emp_fold` 0.6229.
- `XGB_Quantile_Mono` 0.6270, `RandomForest` 0.6272, `HGBR_L1_Mono` 0.6277, `XGB_L1_Mono` 0.6283, `M0_zero` 0.6306.
- `Hybrid_Bemp_Plus_ExactGP` 0.6813, `GP_Exact` 0.6828.
- Linear and spline models break down when LA is held out (LA MAE 1.75–2.58, pooled 1.52–2.19, cross-conformal coverage 0.39–0.50).
- No CI was computed; diagnostic only.

**Scientific takeaways.** Full discussion in [V6_ML_AND_PROCESS_FINDINGS.md](./V6_ML_AND_PROCESS_FINDINGS.md).
1. Shallow monotone L1 boosting beats the empirical curve on point error in every core fold. It does so by biasing heavy stations low, and heavy stations are the decision-relevant class, so the pre-specified bias gate blocks it.
2. A station-level exact GP behaves differently from Session 5's cross-basin GP:
   - It is close to the baseline within LA and has the best native calibration on the extended set.
   - It does not beat `B_emp_fold`, and it degrades across states.
   - As a `P_v3c` residual learner it fixes the moderate class at the expense of heavy stations.
3. Physics + monotone-boosting residuals is the most promising hybrid direction (0.7925 → 0.7279), but it is still not better than `B_emp_fold`.
4. Only group-aware cross-conformal intervals are reliable. Native process, GP and quantile intervals under-cover.
5. Linear extrapolation across states is unsafe; trees and the stack saturate gracefully.

**Tests** (`tests/test_ml_pah_hybrid.py`, 33, about 165 s).
- **Target corruption** of the outer-test stations covers both their evaluation rows and every DIVER station × campaign cell that `B_emp_fold` reads. It runs for 8 models: `B_emp_fold`, `P_v3c`, `GP_Exact`, the three hybrids, `Quantile_L1` and `Convex_Stack`. Every artifact, prediction, native bound, OOF residual, cross-conformal offset and residual, and inner-CV info (w, candidate, penalties, ESS) stays bit-identical.
- **Non-vacuity:** corrupting training stations changes the fit (×8).
- Named inner artifacts exist.
- Inner OOF base residuals never use the inner-validation station.
- `BempModel` excludes every universe station outside training and equals `fit_m1`.
- `ProcessModel` equals `f5_process_v3.calibrate` fold by fold.
- The `ExactGP` native interval is mean ± 1.645 sd, and the model refuses more than the row limit.
- The `_Basis` linear columns stay standardised and unsplined.
- Committed artifacts:
  - the leaderboard reproduces F5 and is complete;
  - verdicts follow the gates and nothing is a candidate;
  - a cheap rerun (`M0_zero`, `B_emp_fold`, `Quantile_L1`, `Huber`, no engine) reproduces the committed core rows exactly;
  - partial runs cannot overwrite `results/ml_benchmarks/`;
  - nothing is wired into `decision_pipeline.py` or `registry.json`;
  - registry counts are unchanged ({validated 2, experimental 7}).
- Loaders read the committed results and report missing files, and the PAH loader survives a missing leave-one-state-out file.
- Two `Models`-page AppTests: the V6 tab shows Experimental and Gate failed badges plus the leaderboards, and it falls back cleanly when the results are missing.

**Verification.**
- **Benchmark run:** `python -W ignore validation/ml_pah_hybrid_benchmark.py`, exit 0.
  - Core 95 fold fits in 31 s, extended 35 s, leave-one-state-out 148 s, with the engine-draw cache; 16 CPUs.
  - A second run into a temporary `--out` was **byte-identical** for all four `pah_*` files (SHA-256 equal).
- **Targeted:** `tests/test_ml_pah_hybrid.py`, `test_ml_benchmark.py`, `test_current_status_docs.py`, `test_v52_pages.py` and `test_v52_model_validation.py`: **135 passed** (275 s).
- **Full suite:** first run **2 failed, 1813 passed, 5 skipped** (2062 s). One failure was caused by Session 6: `tests/test_ui_stage3.py::test_evidence_and_models_pages_are_real_pages_since_v52[models]` asserted that the `Models` page had 3 tabs. The test now uses a per-page count (evidence 3, models 4). After that change, `tests/test_ui_stage3.py` passed in full (65 passed). The other failure is the pre-existing `tests/test_external_retreat.py::test_protocol_sections_1_to_8_are_unchanged_since_the_freeze` (CRLF working-copy hash). The expected baseline is therefore **1 failed (pre-existing), 1814 passed, 5 skipped**. The full suite was not re-run after the one-line test change.
- **Decision-report parity** vs a clean `git archive HEAD` (`bdfefcf`) extract with `scripts/capture_projection_baseline.py`:
  - all four case reports differ only in `version.source_tree`, `source_tree_changes` and `source_tree_note`;
  - `summary.json` differs only in the four `report_sha256_normalized` values;
  - SHA-256 of each report with those provenance keys removed is identical in both trees.
- **Browser:** Playwright 1.65 headless Chromium (`chromium-headless-shell` 1255, from Session 1); server `streamlit run src/shoreline_remediation/dashboard.py --server.port 8771 --server.headless true`, stopped afterwards.
  - Journey: `?page=models`, then the **V6 process & ML benchmark** tab (aria-selected), then both V6 expanders opened.
  - At **1440×900** and **390×844**:
    - 0 console or page errors and 0 `stException`;
    - document `scrollWidth == clientWidth` (1440 / 390) and main `scrollWidth == clientWidth`, so 0 horizontal overflow;
    - all four section headings, the Experimental and Gate failed badges, and 9 dataframes are present;
    - 0 "unavailable" fallbacks.
  - Wide tables scroll inside their dataframe frames.
- **Promotion:** no tracked protected file modified, and `models/registry.json` is unchanged. CWV-1.0 remains NO-GO; EVTHD and Refugio remain closed and untouched.

**Limitations.**
- Tree depth and leaf size, GP kernel bounds, the stack candidate list and the +0.05 bias tolerance are ASSUMED. The small-n tree settings (min leaf 10) differ from the plan's ≥ 50, because 50 would be half the roughly 100 training cells per core fold.
- `P_v3c` is not applicable outside LA, so the leave-one-state-out comparison of physics is limited to LA.
- Leave-one-state-out results have no bootstrap CI.
- With 61 core stations, fold-level verdicts are noisy, and every ML-T2 CI is wide (about ±0.07).
- Engine draws are cached in `%TEMP%`. A cold run rebuilds 4,500 engine runs, which is slower but gives identical results.

---

## Session 7 Record: Three Outcomes Side by Side, Phase C Coupling Check and Full V6 Acceptance (complete, uncommitted)

Started from `model_v6` at `a4614d0`. The owner authorized one local commit for Session 6 (`a4614d0`) and one for the
IV-2.0 line-ending fix (`32f0bb8`). That fix adds `results/intl_validation_iv2/protocol_IV-2.0_frozen.md -text` to
`.gitattributes` and restores the exact `HEAD` LF blob. No frozen blob, freeze record or test changed:
`tests/test_external_retreat.py` and `tests/test_hash_policy.py` pass, and `git diff -- results/intl_validation_iv2/` is
empty. The tree was clean before Session 7. Session 7 itself is **uncommitted** for owner release review. Nothing was
pushed.

**Phase A/B: three outcomes side by side** (`scenario_studio/bundle.py`, `shoreline-scenario-bundle/1`; export record
`shoreline-scenario-outcomes/1`; contract in [SCENARIO_STUDIO_WORKSPACE.md](./SCENARIO_STUDIO_WORKSPACE.md#three-outcomes-side-by-side-v6-session-7)).
- **A derived, read-only view.** It is built on an ordinary `shoreline-scenario-workspace/1` workspace, with no schema field,
  input or identity change. Workspace input identities, scenario digests and calculation IDs are unchanged, and the module is
  pure: no Streamlit, dashboard or `ui_` import.
- **Builder.** `BundleSpec` and `add_to_draft` take the shared points, start date, horizon and one named intervention
  schedule (with an optional `technique_code`) once, and write one ordinary, editable `/1` scenario per applicable outcome
  through the editor API.
  - Cover is written only for salt-marsh and mangrove points.
  - Inputs stay not entered (never zero) unless the labelled `quick-starter` values are requested.
  - An invalid request raises `BundleError` and changes nothing.
- **View.** `bundle_of(ws)` and `from_draft(draft)` group scenarios into arms by (intervention name, technique code) plus a
  reference-only arm. Each (point, arm, outcome) cell has exactly one status: `calculated`, `missing_inputs`,
  `domain_error`, `calculation_error`, `endpoint_not_implemented`, `not_applicable`, `not_configured`, `invalid_input` or
  `ambiguous`.
  - **Strict per-outcome independence:** one outcome's problem never blocks, changes or fills in another.
  - **Checkpoints:** the start date, each 1 January inside the horizon and the end date, with no interpolation or
    extrapolation.
  - **Ledger:** one row per input with its provenance badge, origin, source and missing reason, the concentration metadata,
    and each arm's screening annotation.
  - **Coupling:** none ("Uncoupled", Phase C gate FAIL).
- **Exports.** `outcomes.json`, `outcomes.csv` (`CSV_COLUMNS`, one wide row per point, arm and checkpoint) and
  `outcomes.html` (standalone, no script).
  - `replay.artifacts` writes them only when a workspace has scenarios of at least two outcomes, so single-outcome run
    folders keep their exact file set.
  - The manifest gains a `bundle` block outside `identities` and `versions`.
  - `verify` compares the CSV exactly and the JSON/HTML without their runtime blocks.
- **Page.**
  - The quick view and the workspace editor show a "Three outcomes side by side" section: a status table, three bordered
    panels on one time axis, a checkpoint table, the ledger expander and three downloads ("Three outcomes (HTML)",
    "Three outcomes (CSV)", "Three outcomes and ledger (JSON)").
  - The editor adds the "Add one schedule for all three outcomes" expander (`ui_scenario_bundle.py`).
  - Quick-view downloads use the stem `quick_scenario`, matching `quick_scenario_workspace.json`.
  - No `st.metric`, V6 ML/GP model, `process_model_v3` or `run_decision()` call was added.

**Phase C: gated coupling check** (`validation/coupling_check.py`, SEED 20260807, 2,000 paired bootstraps, writes
`results/ml_benchmarks/coupling_summary.txt` and `coupling_check.json`; details in
[V6_ML_AND_PROCESS_FINDINGS.md §7](./V6_ML_AND_PROCESS_FINDINGS.md#7-phase-c-cross-endpoint-coupling-check-session-7)).

(a) **Cover → marsh-edge retreat.**
- **Data.** Zengel 2022 DSAS annual retreat at Bay Jimmy (33 plots), paired with Zengel 2015 total vegetation cover, which
  exists only as treatment-group means (2011, 2012). Planted plots are excluded. CRMS has 6,439 site-years of cover but no
  retreat variable, so it gives 0 eligible pairs.
- **Leak-free rule.** Cover year < period start, with a lag of at most 1 year. This gives 28 plots and 56 cells.
- **Primary result** (leave-one-plot-out OLS):

  | Model | MAE (m/yr) | Bias |
  | --- | --- | --- |
  | `M0` exposure/baseline | 0.816 | −0.040 |
  | `M1` = `M0` + cover | 0.827 | −0.022 |

  Δ = +0.011 [−0.038, +0.062]. The per-period mean scores 0.790.
- **Sensitivities.** Same-season cover: Δ +0.004. Any lag: Δ +0.008.
- **Verdict:** FAIL.

(b) **Retreat → soil PAH.** Session 4's ablation was reproduced to 1e-9.

| Set | `P_v3b_erosion` | `P_v3a_obs` | v3b − v3a | v3b − `B_emp_fold` |
| --- | --- | --- | --- | --- |
| Core | 0.8039 | 0.7995 | +0.0043 [−0.0077, +0.0171] | +0.0403 [+0.0028, +0.0781] |
| Extended | 0.7749 | 0.7744 | +0.0005 [−0.0039, +0.0049] | +0.0529 [+0.0132, +0.0930] |

Verdict: NOT SUPPORTED.

**Overall:** `coupling_gate` = `fail`, so the Scenario Studio default stays `uncoupled`. No coupled research equation was
added.

**Files (all uncommitted).**
- New:
  - `src/shoreline_remediation/scenario_studio/bundle.py`
  - `src/shoreline_remediation/ui_scenario_bundle.py`
  - `validation/coupling_check.py`
  - `results/ml_benchmarks/coupling_summary.txt` and `coupling_check.json`
  - `tests/test_scenario_bundle.py` (21 tests: builder, statuses, independence, identity preservation, CLI run/verify,
    single-endpoint run folders unchanged, AppTests for quick view and editor)
  - `tests/test_coupling_check.py` (6 tests: fresh run equals committed results, leak-free cover rule, held-out plots never
    seen in training, gate logic, verdicts and the Session 4 cross-reference, Scenario Studio stays uncoupled)
- Modified:
  - `scenario_studio/replay.py` (outcomes artifacts, manifest `bundle` block, verification)
  - `scenario_studio/__init__.py` and `__main__.py` (docstrings)
  - `ui_scenario_quick.py` (three-outcome section)
  - `ui_scenario_studio.py` (editor panel, report downloads)
  - `README.md`, `CHANGELOG.md`, `docs/ROADMAP_STATUS.md`, `docs/SCENARIO_STUDIO_WORKSPACE.md`,
    `docs/V6_ML_AND_PROCESS_FINDINGS.md` and this ledger
- Unchanged: `decision_pipeline.py`, `models/registry.json`, every frozen `results/` directory and every pre-existing
  `results/ml_benchmarks/` file.

**Verification.**
- **Full suite** (`python -m pytest -q -p no:cacheprovider --tb=short`): **1842 passed, 5 skipped, 0 failed** (1,602 s). This equals the Session 6 baseline of 1814 passed, plus the IV-2.0 test now passing, plus the 27 new tests.
- **Decision-report parity** against a clean `git archive HEAD` (`32f0bb8`) extract, using
  `python -W ignore scripts/capture_projection_baseline.py --out <temp>`:
  - the same 5 files are produced;
  - with `version.source_tree*` and `report_sha256_normalized` removed, all 5 files are byte-identical by SHA-256, so
    decision and evidence payload parity is 100 %.
  - Against the committed V5 `results/projection_baseline/`, the differences are pre-existing and the same for clean
    `HEAD`: last-digit floats and library versions (numpy 2.4.2 vs 2.4.6), and a decision-page expander count of 27 vs 26.
    The case outcomes and classes are identical.
- **Browser.**
  - Set-up: Playwright 1.65 headless Chromium (`chromium-headless-shell` 1255), with the server at
    `python -m streamlit run src/shoreline_remediation/dashboard.py --server.port 8771 --server.headless true`, stopped
    afterwards.
  - The harness (`v6s7_browser.py`) stays in the session scratch folder.
  - **17 steps at 1440×900 and at 390×844, 17/17 passed at both sizes:**
    1. Landing nav and the three Map & Studio modes.
    2. Grand Bay study-location panel.
    3. "Open in Scenario Studio workspace" (`?page=studio`, editor mode).
    4. Bay Jimmy "Run assessment" handoff (`?page=site`).
    5. `?page=studio&qlat=29.4&qlon=-89.9&qshore=marsh` share link.
    6. Provenance pills (13 "Illustrative starter").
    7. Identical-starter banner.
    8. Quick-view three outcomes (status table, three panels, "Uncoupled").
    9. Ledger with screening annotations.
    10. The four quick-view downloads (`quick_scenario__outcomes.{html,csv,json}` and `quick_scenario_workspace.json`)
        replayed with `python -m src.shoreline_remediation.scenario_studio run` (all three "matches") and `verify`
        (`"status": "matches"`), both exit 0.
    11. Excluded-technique warning ("Evidence Assessment screening: Excluded.").
    12. Three outcomes in the editor.
    13. Grand Bay adoption: an off-site BHM record, disabled until the transfer is accepted, then "Adopted 1.31976 m/yr …
        as an explicit transfer assumption".
    14. Builder adds 3 scenarios, one per outcome, with downloads.
    15. Builder ledger shows the Excluded annotation.
    16. Bay Jimmy anchor `3_L` and untreated-rate adoption (2.19335 m/yr).
    17. `Models` V6 benchmark tab (aria-selected, "Gate failed").
  - **Every step at both sizes:** 0 page errors, 0 console errors, 0 `stException`, 0 document or main horizontal
    overflow, and 0 badge overflow.
  - **Native controls not counted as clipped.** These sit inside their own scroll containers:
    - the remove (×) icons of point tags in the demo scenario's existing points multiselect;
    - a dataframe's hover toolbar on the 390 px `Models` page.
- **Promotion:** none. `models/registry.json` and `run_decision()` are unchanged. CWV-1.0 remains NO-GO; EVTHD and Refugio
  remain closed and untouched.

**Limitations.**
- Phase C (a) uses group-level cover at one site (4 groups × 2 years). It has little power to detect a plot-level damping
  effect, and a fair test needs plot-level cover paired with retreat at more sites.
- The bundle shows one point and arm at a time in the panels. The status table and the CSV cover every point and arm.
- Arms are matched by intervention name and technique code. Two scenarios of the same outcome in one arm are shown as
  `ambiguous`, never merged.

---

## Next Precise Task (post-V6 owner review and optional follow-ups)

V6 Sessions 1–7 are complete, committed and published on `origin/model_v6`. Recommended next steps:
1. **Interactive review & PR against `model_v5_5` / release branch:** exercise the live dashboard on `model_v6` and open a pull request when ready to merge.
2. **Confirm the scientific status in any stakeholder communication:**
   - `process_model_v3` and every V6 ML/GP learner or hybrid stay experimental and diagnostic-only;
   - the cross-endpoint coupling gate failed, so the three outcomes stay uncoupled;
   - the validated set is still `edge_loss_v1` and `pah_decline_v1` (DWH scope).
3. **Optional scientific & data follow-ups** (not started):
   - collect plot-level vegetation cover paired with marsh-edge retreat at more sites, then re-run
     `validation/coupling_check.py` under a new pre-specified protocol;
   - obtain the `NOAA OR&R 42` PDF / send custodian metadata requests (`CWV-1.0` Q1–Q7, Massachusetts marshes) to advance `results/ml_benchmarks/treatment_data_readiness.*`;
   - refresh `results/projection_baseline/` only through the documented owner-approved procedure, if the V5 snapshot
     should track the current environment.

## V6.1 Refinement Study (complete; diagnostic; C registered as an experimental card by owner decision)

- Protocol: `docs/V6_1_REFINEMENT_PROTOCOL.md`. Runner: `validation/v6_1_refinement_experiments.py`. Outputs:
  `results/v6_1_refinements/`. Results: `docs/V6_1_REFINEMENT_RESULTS.md`. Tests: `tests/test_v6_1_refinements.py`.
- Verdicts:
  - A `P_v4_class_geometry`: `bottleneck_reduced_fails_gates`.
  - B `Stack_LOTBO_9`: H_B supported, but `point_gain_fails_gates`.
  - C `HGBR_L1_Mono_ClassMean`: `candidate_for_owner_promotion_review`.
    - Core MAE 0.6834 against 0.7635 for `B_emp_fold`, better in 5/5 folds.
    - Heavy bias +0.0251, moderate bias −0.0004.
    - Winkler 4.4536 against 5.0285.
- The study run did not modify `results/f5_process_v3/`, `results/ml_benchmarks/`, `models/registry.json` or `decision_pipeline.py`.
- Owner decisions after review:
  1. **C registered as experimental, not validated.**
     - Card: `models/pah_hgbr_l1_mono_v1.json`.
     - Registry: `pah_hgbr_l1_mono_v1` under `cards_without_adapter`, with `declared_state: "experimental"` and complete governance.
     - Gates: `V6.1-C-a` to `V6.1-C-d` passed. `independent-spill-or-prospective-holdout` is not passed and blocks promotion.
     - Registry counts: validated 2 (`edge_loss_v1`, `pah_decline_v1`), experimental 8.
     - It has no adapter and is not wired into `run_decision()` or Scenario Studio.
     - The count tests (`test_ml_pah_hybrid.py`, `test_v52_model_validation.py`, `test_f9_pipeline.py`) and the V6.1 registry guard were updated intentionally.
     - The Models page "V6 process & ML benchmark" tab now has a "V6.1 Refinements" section showing A, B and C.
  2. **Shared wider `coverage -> band` `P_v4` follow-up deferred.** It is recorded in the backlog of
     `docs/V6_1_REFINEMENT_RESULTS.md`. Running it would need a new pre-specified protocol with a band grid beyond 15 cells, and either a correction for re-testing on the same 61 stations or an independent hold-out.
- Backlog:
  - the shared wider-band process test (above);
  - an independent-spill or prospective DWH hold-out for `pah_hgbr_l1_mono_v1`, which is the only route past its blocking gate.

## Post-V6.1 maintenance (2026-12-08; uncommitted at the time of writing)

- Commits reviewed: `80e09ac` (multi-point workspace editor UI removed; quick view, `?page=studio`, the
  `scenario_studio` package and CLI replay kept) and `4c13d75` (external open-data runs V1–V3; index in
  `reports/EXTERNAL_OPEN_DATA_VALIDATION_INDEX.md`).
- Fixes:
  - `src/shoreline_remediation/ml_benchmark.py`: `grouped_folds` implements the pre-1.9 scikit-learn `GroupKFold` tie
    order itself (scikit-learn 1.9 changed it and moved stations between folds); `_tie_key` (12 decimals) in
    `select_by_inner_cv` and `ConvexStack`. Committed V6/V6.1 numbers reproduce again.
  - `validation/coupling_check.py`: `plots_tied` (|difference| < `TIE_TOL` = 1e-9); `results/ml_benchmarks/coupling_check.json`
    tie counts updated, all other values unchanged; gate still FAIL.
  - `scripts/build_catalogue.py` (+ regenerated `data/meta/catalogue.csv`, `docs/DATA_CATALOGUE.md`): `DER-TXY-MARSH`,
    `QUAL-PHASE1-NOTES`.
  - `.gitattributes`: `data/external/txy_marsh_v2/** text eol=crlf` so the CRLF-byte checksums verify on Linux/macOS.
  - Tests: `tests/test_external_open_data.py` (new), `tests/test_ml_benchmark.py`, `tests/test_coupling_check.py`.
  - Docs: `CLAUDE.md`, `AGENTS.md`, `CHANGELOG.md`, `docs/ROADMAP_STATUS.md`, `docs/V6_ML_AND_PROCESS_FINDINGS.md`,
    `docs/SCENARIO_STUDIO_WORKSPACE.md`, `docs/SCENARIO_STUDIO_HANDOFF.md`, this ledger.
- Not changeable in code (owner or data actions): `NOAA OR&R 42` acquisition; `CWV-1.0` custodian Q1–Q7 (stays NO-GO);
  an independent-spill or prospective hold-out for `pah_hgbr_l1_mono_v1`; any edge-cell-only Texas test (needs its own
  frozen protocol); GRIIDC stays held because its blinding lapsed.

## Owner decision: forecast outside the training range (2026-12-08; uncommitted at the time of writing)

- Decision: do not decline a forecast automatically because a site is outside the training range or validated scope. Compute
  it whenever the model's inputs are present and valid for its habitat, and label it as an extrapolation. Recorded in
  `CLAUDE.md`/`AGENTS.md` ("Scientific abstention").
- Code:
  - `site_evidence.py`: `Flags.forecastable` and `validated_scope`, `input_problems`, `OUTSIDE_SCOPE_FORECAST_NOTE`,
    `STATUS_TEXT["user_entered"]`. Range and region checks now run for out-of-scope sites with inputs too.
  - `decision_pipeline.py`: `_forecastable`, `_outside_fields`, the `extrapolated_forecast` abstention, labelled
    `plots["cumulative_edge_loss"]`.
  - `ui_evidence.reference_grade`: grade capped outside `in range`.
  - `recovery_view.py`, `recovery_trajectories.py`, `ui_results.py`, `ui_compare.py`, `ui_decision_board.py`.
  - `site_view.py`: typed-place input toggle, `run_site_row`.
- Tests: `tests/test_outside_scope_forecast.py` (new); `tests/test_recovery_view.py` and
  `tests/test_recovery_trajectories.py` updated intentionally.
- Not changed: `in_scope` meaning, scope tiers, recommendation categories, model files, registry, frozen artifacts.
- Next: owner review of the draft protocol `docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md` (section 9 decisions). Check NAIP
  2020/2022 metadata coverage of the TXY footprint, then freeze it before any test imagery is requested.

## HT-1.0 shared-physics model: development build (2026-12-08; uncommitted at the time of writing)

- Owner request: build the shared-physics model now, then restructure the protocol's test hierarchy so the build does not
  compromise the later test.
- Code: `src/shoreline_remediation/hier_transfer.py` (new), `validation/hier_transfer_dev.py` (new runner),
  `results/hier_transfer_v1/` (new development outputs), `tests/test_hier_transfer.py` (new, 12 tests).
- Protocol: `docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md`, section 6 "Test hierarchy" (Tier 0 development, Tier 1
  calibration, Tier 2 frozen blind test), section 3 revised to the as-built L1 fit, period-role table in section 2.
- Findings (diagnostic only): Tier 0 beats `edge_loss_v1` held-out in each Louisiana basin; Tier 1 Texas 2012-2018 MAE
  2.039 against no change 1.946 and `edge_loss_v1` 2.129 (bias +0.75 m/yr, coverage 0.90).
- Not changed: registry, `models/`, `run_decision()`, dashboard, frozen artifacts.
- Next: owner decisions in protocol section 9, in particular whether to freeze the model as built (Tier 1 suggests the pass
  rule is unlikely to be met) or revise it first; then NAIP 2020/2022 metadata check and freeze. Do not open test imagery
  before the freeze.

## Typed-site oiling fix and HT-1.0 revision 2 with a readiness gate (2026-12-08; uncommitted at the time of writing)

- Typed-site oiling: one control (the place form's `new_oil`); the scenario form shows it read-only
  (`scenario_form(oiling_from_place=True)`), and `marsh_run_request` follows the scenario's class for typed places.
  Files: `src/shoreline_remediation/site_view.py`, `tests/test_outside_scope_forecast.py`.
- HT-1.0 revision 2: local structure weight `gamma`, prior-implied shrinkage target, Landsat trend in every tier.
  Tier 1 MAE 1.960 against no change 1.946 (skill -0.007). Files: `src/shoreline_remediation/hier_transfer.py`,
  `validation/hier_transfer_dev.py`, `results/hier_transfer_v1/`, `tests/test_hier_transfer.py` (21 tests).
- Freeze: readiness gate (protocol section 6, rule 6) and `scripts/freeze_hier_transfer.py` (new); `verify_freeze()` for
  the future Tier 2 scorer. The gate is not met, so no freeze record was written.
- Next: owner decisions in protocol section 9 (items 5 to 7). The recommended route is to keep the Tier 2 data unspent
  until a model with Texas-relevant covariates meets the gate. Do not run the freeze script without them.

## HT-1.0 owner decisions (2026-12-08; uncommitted at the time of writing)

- Decided: Tier 2 test data stay unspent (no readiness override); pass-rule bias is the median signed error.
- Checked and not adopted: the starting land share as a revision 3 covariate (sign differs between Louisiana and Texas).
- Next precise task, if the owner wants to continue the model: a pre-cutoff elevation source (lidar before 2010 in the
  Louisiana basins and before 2012 on the TXY footprint), or a wind-weighted directional fetch for both regions. Either
  needs a source and rights ruling first, and its own Tier 0/1 diagnostic and section 10 record. Do not open Texas
  imagery after 2018.

## HT-1.0 revision 3: new source data, pre-registered test, not adopted (2026-12-08; uncommitted at the time of writing)

- Downloaded (owner request): CO-OPS wind for 8761724 (2005-2009) and 8771013 (2006-2011); 170 Louisiana Statewide
  Lidar DEM quarter-quads (LSU Atlas); 15 USGS 3DEP TX_Galveston_2006 DTM items; NAIP 2010/2012 land maps. Raw files are
  in `data/raw/ht_rev3/` (Git-ignored); derived files in `data/external/ht_rev3/`. The environment network allowlist
  was extended for these hosts.
- Result: `C3` (wind-weighted fetch plus relative elevation) beat revision 2 in 1 of 3 basins, so it was not adopted.
  Tier 1: MAE 1.907 vs no change 1.893. Revision 2 remains; the readiness gate is not met; Tier 2 data stay unspent.
- Files: `scripts/ht_rev3_covariates.py`, `validation/hier_transfer_rev3.py`, `src/shoreline_remediation/hier_transfer.py`
  (`with_rev3_covariates`, `REV3_SLOPES`), `data/external/ht_rev3/*`, `results/hier_transfer_v1/rev3_*`,
  `scripts/build_catalogue.py` (`DER-HT-REV3`), protocol section 10, `tests/test_hier_transfer.py` (27 tests).
- Next precise task: no further covariate is queued. Both checked candidates moved Tier 0 by under 0.01 m/yr, so the
  shared structure adds almost nothing on top of the local terms. Owner options:
  - stop HT-1.0 development at revision 2 and record it as not ready;
  - authorise a different calibration design (more than one calibration period at the target site);
  - override the readiness gate and spend the Tier 2 data.

## HT-1.0 stopped at revision 2 (owner decision, 2026-12-08)

- Owner chose to stop HT-1.0 at revision 2 and record it as not ready. No freeze, no gate override, Tier 2 data unspent.
- Do not resume HT-1.0 work, request Texas imagery after 2018, or run `scripts/freeze_hier_transfer.py` without a new
  owner decision. The code, results and protocol stay in the repository as a development record.

## V6.1 comprehensive map and model display (2026-12-08; branch `model_v6.1`)

- Owner decisions, 8 Dec 2026:
  - Merge the map modes and add Texas.
  - Add points around each study location, with inputs from global land cover.
  - Show `edge_loss_v1` and HT-1.0 side by side, with HT-1.0 registered as an experimental card only.
  - Keep the no-number rule for habitats the models do not represent.
  - Use HT-1.0 in Scenario Studio.
  - Create branch `model_v6.1`, keeping `model_v6`.
- New files:
  - `src/shoreline_remediation/atlas_points.py`, `point_forecasts.py`, `ui_atlas.py`;
  - `scripts/build_map_points.py`, `scripts/build_ht_card.py`;
  - `models/hier_transfer_v1.json`;
  - `data/external/map_points_v6_1/*`;
  - `tests/test_comprehensive_map.py`.
- Changed files:
  - `ui_landing.py`, `ui_intl_cases.py` (view constants; WORLD is an alias), `ui_scenario_quick.py` (model reference block);
  - `scenario_studio/quick.py` (`model_reference`);
  - `site_evidence.py` (two `STATUS_TEXT` keys);
  - `models/registry.json` (card entry);
  - `scripts/build_catalogue.py`;
  - UI tests.
- The environment network allowlist gained `ai4edataeuwest.blob.core.windows.net` (WorldCover) and
  `landsateuwest.blob.core.windows.net` (Landsat).
- Limits:
  - WorldCover herbaceous wetland is not ESI 10A.
  - The external inputs come from another sensor, so every forecast there is an extrapolation.
  - HT-1.0 is uncalibrated outside Louisiana and Texas.
  - No browser check was done; only headless AppTest.

## V6.1 follow-up: map-point quality checks and MPX-1.0 (2026-12-08; branch `model_v6.1`)

- Done:
  - item 1: credits, Texas reasons, the hypothetical-only Studio hand-off and three UI fixes from a real browser check;
  - item 2: C-CAP/JRC habitat check, blind visual check, NAIP second trend, and per-location habitat warnings;
  - item 3: MPX-1.0 protocol committed before scoring; Grand Bay scored; three locations not assessed.
  See the CHANGELOG entry for the numbers.
- Files:
  - code: `src/shoreline_remediation/{atlas_habitat,atlas_naip}.py`, `ui_atlas.py`, `atlas_points.py`;
  - scripts and validation: `scripts/{check_map_point_habitat,build_map_points_naip,build_map_point_image_check}.py`,
    `validation/map_point_external_check.py`, `validation/intl_independence_audit.py` (roles);
  - data and results: `data/external/map_points_v6_1_{habitat,naip,imagecheck}/`,
    `results/map_points_v6_1_{qc,imagecheck}/`, `results/map_point_external_check_v1/`;
  - docs: `docs/MAP_POINT_EXTERNAL_CHECK_{PROTOCOL,RESULTS}.md`;
  - tests: `tests/test_map_point_{habitat,image_check,external_check}.py`, `tests/test_map_points_naip.py`,
    `tests/test_comprehensive_map.py`.
- Not changed: registry states, `run_decision()`, frozen artifacts, the HT-1.0 stop decision, Texas Tier 2 data
  (unopened).
- Open:
  - The habitat at Guadalete, Ile Grande and Taean is mostly not marsh edge. The global tidal-marsh map (added
    2026-12-08, `zenodo.org` allowed) confirms only 25 of their 100 WorldCover marsh points. Replacing the WorldCover
    point selection with the tidal-marsh map there would change the point inventory: it needs an owner decision and a
    rebuild of `data/external/map_points_v6_1/`.
  - The trend input is uncertain by about ±1 m/yr, and no model interval includes this.
  - The Grand Bay MPX-1.0 pass supports only a proposed scope note, which needs owner sign-off.
  - No basemap in the sandbox browser check; the selected-point ring sits off-centre in headless Chromium.
- Next precise task (owner choice):
  - (a) decide whether to record a Grand Bay scope note;
  - (b) done: zenodo.org allowed and the tidal-marsh map added. Next would be whether to rebuild the point inventory
    from it (an owner decision);
  - (c) pre-register MPX-1.1 with a longer Landsat 5 window or a lower scene minimum for Guadalete (a new protocol
    version, never a rerun of MPX-1.0).

## V6.1 map points rebuilt from the global tidal-marsh map (2026-12-08; branch `model_v6.1`, owner request)

- **Done:** the external map-point inventory was rebuilt so that marsh points come from Global tidal marshes 2020 v2.6.
  - Rule: tidal-marsh share of the cell's WorldCover land pixels >= 0.5.
  - Result: 259 points, 146 marsh.
  - The checks were rerun on the new inventory: C-CAP, JRC GSW, NAIP second trend and a blind visual check by a fresh
    subagent.
  - The map now reads the new inventory, and the first build is kept as the record. Numbers are in the CHANGELOG entry.
- **Result:**
  - Grand Bay is "largely confirmed".
  - Guadalete, Ile Grande, Ram Island, Wild Harbor and Taean are "Habitat unreliable here". The visual confirmation
    there is 0/5 to 3/7, and C-CAP gives Ram Island 8/16 and Wild Harbor 5/11.
  - The rebuild did not improve habitat reliability over the first build. The differences are within sampling noise.
- **Files:**
  - Scripts: `scripts/{build_map_points,check_map_point_habitat,build_map_points_naip,build_map_point_image_check,build_catalogue}.py`.
  - Code: `src/shoreline_remediation/{atlas_points,atlas_naip,atlas_habitat,ui_atlas,ui_landing,site_evidence}.py`.
  - Validation: `validation/intl_independence_audit.py`.
  - Data: `data/external/map_points_v6_1_tm{,_habitat,_naip,_imagecheck}/` and
    `results/map_points_v6_1_tm_imagecheck/sheets/`.
  - Tests: `tests/test_map_points_tm.py` (new); `tests/test_{comprehensive_map,map_point_habitat,map_points_naip,intl_cases}.py`.
- **Tests:** `python -m pytest -q -p no:cacheprovider` gave 1982 passed, 3 skipped and 0 failed (22 min).
- **Not changed:** registry, scope tiers, `run_decision()`, MPX-1.0, frozen artifacts, HT-1.0 stop decision, and the
  Texas Tier 2 data (unopened).
- **Open (owner choice):**
  - (a) Keep the rebuilt inventory on the map, or switch the map back to the first build (one line:
    `atlas_points.EXT_PATH` and the three check paths).
  - (b) Restrict the external map to locations with a confirmed habitat (today Grand Bay only), or keep all six with
    warnings.
  - (c) Get a second, independent labeller (expert or field) for the non-US sample before drawing firmer conclusions.

## V6.1 Models page: "Models at a glance" (2026-12-08; branch `model_v6.1`, owner request)

- **Done:** a new first tab on the Models page explains every model worked on so far in plain words: what it
  predicts, the data used to train it, how it was tested, its held-out error against its simplest baseline, the gain
  as % lower error with a 90% interval, 90% range coverage, a verdict and the source file. It includes a headline
  row, an improvement chart grouped by registry state, a wrapped models table (plus a sortable table and a CSV), one
  card per model with a breakdown chart, and the V6 ML/GP leaderboards as improvement charts.
- **Data layer:** `model_scorecard.py` reads only frozen results and model cards. There is one reader per model, and
  a missing source becomes a warning. Status comes from `models/registry.json` only; `process_model_v3` is shown
  as "Research model (not registered)" and MPX-1.0 as "External check (not a validation)".
- **Checked:**
  - An independent subagent checked every number and sentence against the sources. Its 16 corrections were applied
    (see the CHANGELOG).
  - Headless Chromium screenshots of the page and all 17 cards were inspected; no exceptions or console errors.
- **Files:**
  - New: `src/shoreline_remediation/{model_scorecard,ui_model_overview}.py` and `tests/test_model_scorecard.py`.
  - Changed: `src/shoreline_remediation/ui_models.py` and `tests/test_ui_stage3.py`.
- **Tests:** `python -m pytest -q -p no:cacheprovider` gave 2000 passed, 3 skipped and 0 failed (20 min).
- **Not changed by the tab:** registry, statuses, scope tiers, `run_decision()`, frozen artifacts and the map points.
- **Follow-up (owner request, same day):** HT-1.0's registry habitat scope now reads "Salt marsh edge only: ESI 10A in
  Louisiana; elsewhere a WorldCover edge cell at least half of whose land the Global tidal marshes 2020 map (v2.6)
  classes as tidal marsh" (was "ESI 10A, or WorldCover herbaceous wetland edge"). The same text is in
  `scripts/build_ht_card.py`. The card `models/hier_transfer_v1.json` was rebuilt from it: only the builder's
  recorded hash changed, and every fitted number is identical. The model's state, gates and geographic scope
  are unchanged.

