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
| **Session 3** | Bay Jimmy observation adapter (`Zengel 2015/2022`) + paired treatment schema / `OR&R 42` crosswalk validator & readiness matrix | **Complete; committed on `model_v6` (`7353a5d`; not pushed)** | `scenario_studio/evidence.py`, `treatment_records.py`, `validation/treatment_data_readiness.py`, `results/ml_benchmarks/treatment_data_readiness.*`; record below |
| **Session 4** | Process model v3 (`adr_shoreline_transport_v1_2` erosion/burial/depth-operator ablations + per-fold empirical `k` refit) | **Complete (uncommitted on `model_v6` atop `7353a5d`, awaiting owner review). Gate FAIL: v3 stays experimental** | `shoreline_transport.py`, `validation/f5_process_v3.py`, `results/f5_process_v3/`, `models/process_model_v3.json`, `tests/test_f5_process_v3.py`; record below |
| **Session 5** | Multi-model ML & GP residual benchmark Part A: Marsh-edge loss (`ML-T1` LOBO + block GP + monotone L1/quantile boosting/GAM) & sand-beach diagnostic (`ML-T3`) | Not started (next) | `ml_benchmark.py`, `validation/ml_edge_loss_benchmark.py`, `results/ml_benchmarks/edge_loss_*` |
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

## Session 4 Record: Process Model v3 and Leak-Free F5 Retest (complete, uncommitted)

**Starting state.**
- Branch `model_v6`, `HEAD` `7353a5d` (Session 3), then `77641f5`, `f5d2a6a`, `f4a65dc`; not pushed.
- `git status` was clean before Session 4 started.
- All Session 4 work is **uncommitted** for owner review.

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

## Next Precise Task (Session 5)

Implement **Session 5** from [CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md](./CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md): multi-model ML and GP benchmark Part A, covering marsh-edge loss (`ML-T1`) and the sand-beach diagnostic (`ML-T3`).

Starting state:
- Branch `model_v6`, `HEAD` `7353a5d` (Session 3), preceded by `77641f5`, `f5d2a6a` from `f4a65dc`; not pushed.
- Session 4 is **uncommitted** in the working tree, awaiting owner review:
  - modified: `src/shoreline_remediation/shoreline_transport.py`;
  - new: `validation/f5_process_v3.py`, `tests/test_f5_process_v3.py`, `results/f5_process_v3/`, `models/process_model_v3.json`.

  Commit it (or have the owner commit it) before Session 5 starts, so that Session 5's parity and diff checks have a clean base.
- Expected full-suite baseline after Session 4: **1 failed, 1733 passed, 5 skipped**. The only failure is the pre-existing external_retreat CRLF protocol-hash test.
- `process_model_v3` is **experimental, gate FAIL**. Do not use it in any decision path.
- Session 6 can train exact station GP residual hybrids directly from `results/f5_process_v3/station_predictions.csv`. Use `B_emp_fold` and `P_v3c_burial_calibrated` out-of-fold columns with the same `fold` column; do not recompute folds.

Scope (plan, Session 5):
- **Utilities.** Write `src/shoreline_remediation/ml_benchmark.py` with zero-leakage nested grouped-CV and split/cross-conformal utilities. Inner scalers, kernels, quantiles and conformal offsets must see zero test-group rows.
- **`ML-T1`.** 12,696 NAIP cells: LOBO across all 3 basins, a gated 2-basin subset, and a quarantined within-basin `cell_2km` block-CV diagnostic.
- **`ML-T3`.** LOSO sand-beach diagnostic.
- **Models to compare:**
  - `M0`, `OLS_M1`, `Quantile_L1`, `Huber`/`Ridge`, `Spline_GAM`;
  - monotone L1/quantile `HistGradientBoosting` and `XGBoost`;
  - regularized `RandomForest`/`ExtraTrees`;
  - environmental-space block-level exact GP and Nyström GP;
  - `OLS + GP_residual`, `OLS + HGBR_Mono_residual`, inner-CV `Convex_Stack`.
- **Files.** `src/shoreline_remediation/ml_benchmark.py`, `validation/ml_edge_loss_benchmark.py`, `tests/test_ml_benchmark.py`, `results/ml_benchmarks/edge_loss_*`.
- **Exit gate.**
  - Leakage tests pass.
  - No dense 12,696 × 12,696 kernel.
  - Leaderboard with MAE, RMSE, heavy-cell bias, per-group 90% coverage and Winkler score.
- Keep `run_decision()`, `models/registry.json`, CWV-1.0 (NO-GO), EVTHD/Refugio (closed), `results/f5_process*/`, `models/process_model_v*.json` and the frozen `results/` checksums untouched.
- Re-verify with targeted and full pytest and capture-baseline parity.
