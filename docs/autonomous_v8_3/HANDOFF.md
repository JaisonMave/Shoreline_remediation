# V8.3 handoff

## 2026-12-10 session 1
- Programme initialised (16 packages). Baseline suite at d3e0757's parent tree: 145 files, 2,426 passed, 0 failed, 3 skipped (clean worktree at 22be480; V8.2 integration review §6).
- WP10 gates pre-registered (`ACCEPTANCE_GATES.md`) before any V8.3 result.
- B11/B12 doc fixes (README, CHANGELOG, V8.2 RESUME) + `docs/V8_3_ERRATA.md`.
- Scheduled continuation could not be created (permission classifier denied create_trigger); resume manually from RESUME.md.
- WP00 done. Note on B2: the 791/2,336 probe measured 1.2 km from the cell-mean block location, not the square centre; the defect (radius instead of square) was real, its count overstated. The fix computes the UTM 15N 2 km block id (`research_layers.block_id_of`).
- WP3 vegetation reconstructed exactly (all frozen MAEs to 1e-6); held-out R2 of every model <= 0.03 (study-weighted).

## 2026-12-10 session 2 (after context compaction)
- WP3 erosion and PAH reconstructions committed (a17c1ad and earlier). WP4 X-P0 and the P-BENCH gate run (E2 OLS fails GP3) and WP6 X-B0 (GB1 and GB2 fail) committed; documents PHYSICAL, BIOLOGICAL and DATA_INVENTORY written.
- WP5 X-C0 (bc776fa): C3/C6 pass GC1–GC3 as written, but the post hoc later-interval check (D5) shows R² ≈ 0 for every model once the t0 measurement is removed from the target, i.e. regression to the mean. Not put forward. C2 fails GC4. Doc: V8_3_CHEMICAL_MODEL.md.
- WP9 X-D0 diagnostics (03d2d87): semivariogram, Moran's I, learning curve, breakdowns, VIF.
- WP1, WP7 and WP8 docs (f4bd620); WP13 VALIDATION_REPORT, MODEL_COMPARISON, LIMITATIONS and training-fit (c0197fc).
- WP11 validation dashboard delegated to a Sonnet agent (files ui_v8_3_validation.py, v8_3_validation_data.py, tests/test_v8_3_validation_view.py, ui_nav/dashboard wiring); verify before committing.
- Remaining: verify and commit WP11; README / ROADMAP_STATUS / CHANGELOG entries (models/ is protected, so registry and card notes go into the docs, not the cards); WP14 full suite per file; WP15 RELEASE_REPORT; STATE COMPLETE.

## 2026-12-10 session 2 close (session limit; owner asked to stop after priority items)
- WP11 verified: 24 view tests and 4 nav/shell test files pass, and the dashboard was rendered in headless Chromium with
  no exceptions. Study-weighted vegetation metrics were added to the view (fc591fa).
- WP13: the 10 V8_3 docs are present (AUDIT, PHYSICAL, CHEMICAL, BIOLOGICAL, INTEGRATED_FRAMEWORK, DATA_INVENTORY,
  VALIDATION_REPORT, MODEL_COMPARISON, LIMITATIONS, RELEASE_REPORT), plus README, ROADMAP_STATUS and CHANGELOG
  entries. `models/` is protected, so registry and model cards are unchanged; the V8.3 results are recorded in the
  docs instead.
- WP14 full suite per file at 1b9af23: 149 files, 2,499 passed, 1 failed, 3 skipped. Summary:
  results/v8_3_verification/suite_summary_1b9af23.tsv.
  - The failure was test_data_catalogue: the new data/external/v8_3_* files were uncatalogued.
  - Fixed with DER-V83-PHYSICAL and DER-V83-CRMS entries in scripts/build_catalogue.py, then a catalogue rebuild.
    That file passes on its own: 58 passed.
- **NEXT (exact):**
  1. `bash scripts/run_suite_per_file.sh /tmp/suite_v83b`. Expect 0 failures, then record the counts in
     V8_3_RELEASE_REPORT §13 and remove the "not re-run" note.
  2. Set WP14 and WP15 to VERIFIED with the guard. Set STATE.json programme_status to COMPLETE (no trigger exists).
  3. Final push; verify with `git ls-remote`.
- Open, non-blocking items:
  - Release report §14 lists commits by hand.
  - Spatial error maps and temporal plots are not in the dashboard (stated in §12).

## 2026-12-10 session 2, owner-requested R² programme (target 0.7)
- The full suite passed after the catalogue fix: 149 files, 2,500 passed, 0 failed, 3 skipped (55e069e). WP14 VERIFIED.
- Pre-registered (61d3582, be9f145) and run:
  - X-C1 (ed35cbc): negative.
  - WP18 survey (cf5f88c).
  - X-P1, X-S1 and X-I1 (9d9d829): negative.
  - X-T1 (this commit): cell rates are not repeatable between periods.
- Conclusion recorded in V8_3_PHYSICAL_MODEL §8–9 and RELEASE_REPORT §11b: 0.7 is not attainable for the
  short-interval cell retreat target. A new repeatable target would have to be defined as a new benchmark.
- Remaining:
  - WP15: set STATE to COMPLETE once the owner accepts.
  - Optional new benchmark, owner decision needed: multi-decadal or segment-scale retreat target from NAIP 2010–2023
    (about hundreds of tiles; data reachable).

## 2026-12-10 session 3: X-LT1 / X-LT2 (owner: "improve process representation … reach 0.7")
- Pre-registered X-LT1 (2010–2023 retreat at cell, segment and 1 km scale) and X-LT2 (wave-power laws PM1–PM3) were run
  by a Sonnet agent. Files: validation/v8_3_long_term.py, tests/test_v8_3_long_term.py (6 passed),
  results/v8_3_experiments/long_term/ (9 MB).
- The orchestrator independently recomputed R² from the held-out predictions with sklearn r2_score and confirmed that
  each basin was predicted by a model that excluded it. The values match.
- Result: best leave-one-basin-out R² is 0.161 (LT-cell, E2 HGBR) vs 0.101 for E0 OLS.
  - Segment 0.074 and 1 km 0.087.
  - The wave-power laws alone are worse than E0 OLS.
  - Repeatability between 2010–15 and 2015–23 is Pearson 0.09 / 0.13 / 0.22 (cell / segment / 1 km).
  - No milestone of 0.25 or above is reached. Gates fail at the registered 0.10 QC; they pass at 0.20 QC only because
    the bias shifts, which is recorded as QC-threshold sensitivity.
- Docs: PHYSICAL_MODEL §10 and RELEASE_REPORT §11b. EXPERIMENT_REGISTER X-LT1/X-LT2 are COMPLETE. WP20 is VERIFIED.
- Conclusion for the owner: a held-out R² of 0.7 is not attainable for marsh-edge retreat with these data. The binding
  limit is that the target does not repeat between periods; the models are not the limit.
  - Remaining routes need new data: repeat-survey shoreline positions with error estimates, and measured nearshore
    waves (WIS was blocked).
  - Or they need an owner-authorised use of the Texas post-2018 hold-out, which stays untouched.

## 2026-12-11 session 3: X-LT3 (owner: strategy toward R² 0.7)
- Pre-registered (432c405; D10, D11) before extraction. Process features committed in 245b1b9 and NAIP epochs in
  1ad63dc. Modelling: validation/v8_3_x_lt3.py, tests/test_v8_3_x_lt3.py (13 passed), results/v8_3_experiments/x_lt3/.
- Verified by the orchestrator:
  - split-half rho recomputed from the raw epoch files: 0.653 on the common cohort, consistent with 0.670 on the full
    cohort;
  - LOBO R² from the held-out predictions matches.
- Result:
  - reliability ceiling about 0.67;
  - best transfer R² 0.147 (cell);
  - interpolation 0.33;
  - hindcast and process-domain models add nothing under transfer;
  - temporal stability about 0.
- The bottleneck is now the predictors of episodic loss, not target noise. Physical model doc §11.
- Gate review for the owner, given in chat:
  - gates do not limit accuracy;
  - between-basin offsets are only 0.5% of target variance (oracle intercept correction 0.161 → 0.19);
  - GP4 flags that the best X-LT1 model is worse on heavily oiled cells.
  - Proposed X-LT4 (oiling inputs and heavy-cell weighting) awaits the owner's answer and is not registered.

## 2026-12-11 session 3: X-LT4 (owner-approved)
- Pre-registered in 03ea06c (D12). Run by a Sonnet agent. Files: validation/v8_3_x_lt4.py, tests/test_v8_3_x_lt4.py
  (7 passed), results/v8_3_experiments/x_lt4/.
- The orchestrator recomputed R² and heavy MAE with sklearn, using the heavy flag taken from the panel. The values match.
- Result: weighting heavy cells cuts heavy MAE from 1.009 to 0.792 under transfer, and R² rises from 0.161 to 0.181.
  GP3 bias still fails narrowly on the primary cohort. The E6/T3 variants pass all gate analogues. Physical model doc §12.
- Next: none registered. Promotion requires an owner decision, independent human review and an independent hold-out.
  The Texas post-2018 hold-out is untouched.

## 2026-12-11 session 3: X-LT6 and WP23 close
- **Extra basins:** committed in 0fc9be9 and cf871dd (catalogue entry DER-V83-EXTRA-BASINS). Calcasieu-Sabine was not
  built.
- **Design:** pre-registered in 40e0857 (D14), with families EP and EPH.
- **Run:** a Sonnet agent ran it. The run was interrupted by a usage limit and rerun from scratch. Files:
  - scripts/v8_3_extra_basins_history.py
  - data/external/v8_3_extra_basins/<basin>/cell_history_features.csv
  - validation/v8_3_x_lt6.py
  - tests/test_v8_3_x_lt6.py
  - results/v8_3_experiments/x_lt6/
- **Orchestrator checks:**
  - The scored units and targets are identical to X-LT5 (max |Δy| = 0).
  - The held-out basin is asserted absent from training.
  - Every pooled R² matches sklearn.
- **Result:** the best T3-cell transfer R² is 0.203 (EPH HGBR, with the extra basins); the comparator without them is
  0.151. Details are in physical model doc §14.
- **WP23 complete:**
  - X-LT5: COMPLETE.
  - X-LT6: COMPLETE.
  - X-C2: COMPLETE (no gain).
  - X-B1: BLOCKED_EXTERNAL (site coordinates need human verification).
- **0.7 not reached:**
  - Erosion is at about 31% of its ceiling, ρ ≈ 0.65.
  - Chemistry has no later-interval skill.
  - Vegetation is blocked.
- **Next, owner decisions only:**
  - Human-verified vegetation site coordinates.
  - Calcasieu-Sabine as an optional extra basin.
  - Any promotion requires an independent hold-out and human review. The Texas post-2018 hold-out is untouched.
- Full per-file suite at a8af2b6: 162 files, 2,616 passed, 0 failed, 3 skipped (results/v8_3_verification/suite_summary_a8af2b6.tsv).

## 2026-12-11 session 3: WP24 (owner-approved follow-up)
- **Registration:** pre-registered in 85f1c61 (D15). Three Sonnet agents ran in parallel. The orchestrator recomputed
  every headline R² with sklearn.
- **X-C3 (82e3b3e).** Hierarchical PAH decay.
  - Later-interval R²: H0r 0.040 against C1 at 0.016. No arm passes GC1.
  - The skill above C0 is noise or shrinkage correction only, and features on the slope hurt (chemistry doc §9).
- **X-B2 (7439c4b).** New CRMS vegetation benchmark: 6,011 pairs from 335 sites.
  - Leave-one-basin-out R²: 0.185–0.189, against mean reversion at 0.143 (ΔR² +0.04, CI excludes 0).
  - Plot reliability is 0.855 (biological doc §7).
- **X-LT7.** WIS wave climate.
  - No gain: T3-cell ΔR² is within ±0.005, and the 1 km scale is worse.
  - Interval panel R² is about 0 (physical doc §15).
- **Next, owner decisions only:**
  - Human-verified vegetation site coordinates.
  - Nearshore wave transformation or a higher-precision erosion target.
  - More PAH stations or analyte data.
- Full per-file suite at 03587fe: 165 files, 2,649 passed, 0 failed, 3 skipped (results/v8_3_verification/suite_summary_03587fe.tsv).

## 2026-12-11 session 3: WP25 coupled mechanistic simulation (owner: simulate all three as process outcomes, no training)
- **Registration:** D16, committed in 494f5d3, was redesigned by D17 (e9515db) before any comparison.
- **Agents:** two Sonnet agents.
  - One wrote the vegetation, PAH and coupling parameters plus the scoring harnesses (X-PM2).
  - The other wrote the simulator and ran the erosion and three-endpoint runs (X-PM1, X-PM3).
- **Orchestrator checks:**
  - Every erosion R² recomputed with sklearn.
  - The CRMS R² recomputed.
  - The C-BENCH H0r value checked at 0.040 in the saved file. The agent's report quoted 0.018, which was a slip in
    the report only.
- **Results:** in docs/V8_3_PROCESS_SIMULATION.md.
  - Erosion R² −0.25 to 0.07 (Spearman about 0.45).
  - Vegetation −8.3.
  - PAH −1.41.
  - Frozen v3 −0.033.
- **Next, owner decisions only:** local parameters for MEM, edge erosion and PAH degradation; vegetation site
  coordinates.

## 2026-12-11 session 3: WP26 simulator improvement (X-PM4) and calibration (X-PM5)
- **Registration:** D18, D19 and D20 were recorded before each stage.
- **X-PM4 (28e2e39).** No fitting.
  - The registered PM-L2 regresses: the CPRA intercept gives a bias of +2 m/yr.
  - The Valentine-law alternative reaches T3-cell 0.155.
  - Vegetation still fails, because the North Inlet MEM does not transfer.
- **X-PM5.** Calibration on independent periods.
  - Erosion is at about the E0 OLS level at best.
  - Vegetation stays strongly negative.
  - PAH reaches C1 parity, with all parameters at their bounds.
- **Checks:** the orchestrator recomputed the key R² with sklearn.
- **Owner was asked:** to supply the Atlas 2015, Evans 2017 and Zengel 2022 appendix PDFs, which publishers blocked.
- Full per-file suite at 1bb4161: 169 files, 2,704 passed, 0 failed, 3 skipped (results/v8_3_verification/suite_summary_1bb4161.tsv).
