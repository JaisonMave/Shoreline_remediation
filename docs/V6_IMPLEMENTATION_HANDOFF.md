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
| **Session 1** | Unified Map & Scenario Studio shell + `?page=studio` URL/nav aliasing | **Not started (next)** | `ui_nav.py`, `dashboard.py`, `ui_landing.py`, `ui_scenario_studio.py`, `ui_scenario_quick.py` |
| **Session 2** | Visible provenance badges, identical-starter banner, workspace curve-shape selector & screening exclusion/harm annotations | Not started | `scenario_studio/{editor,report,replay,workspace}.py`, `ui_scenario_quick.py`, `ui_scenario_studio.py`, `ui_components.py` |
| **Session 3** | Bay Jimmy observation adapter (`Zengel 2015/2022`) + paired treatment schema / `OR&R 42` crosswalk validator & readiness matrix | Not started | `scenario_studio/evidence.py`, `treatment_records.py`, `results/ml_benchmarks/treatment_data_readiness.*` |
| **Session 4** | Process model v3 (`adr_shoreline_transport_v1_2` erosion/burial/depth-operator ablations + per-fold empirical `k` refit) | Not started | `shoreline_transport.py`, `validation/f5_process_v3.py`, `results/f5_process_v3/`, `models/process_model_v3.json` |
| **Session 5** | Multi-model ML & GP residual benchmark Part A: Marsh-edge loss (`ML-T1` LOBO + block GP + monotone L1/quantile boosting/GAM) & sand-beach diagnostic (`ML-T3`) | Not started | `ml_benchmark.py`, `validation/ml_edge_loss_benchmark.py`, `results/ml_benchmarks/edge_loss_*` |
| **Session 6** | Multi-model ML & Hybrid Process+GP benchmark Part B: Soil PAH (`ML-T2` exact station GP on process/empirical OOF residuals) + `Models` page readout & synthesis report | Not started | `validation/ml_pah_hybrid_benchmark.py`, `ui_models.py`, `docs/V6_ML_AND_PROCESS_FINDINGS.md`, `results/ml_benchmarks/pah_*` |
| **Session 7** | Unified three-outcome scenario card/report (Phase A/B), gated coupling check (Phase C), full regression + Chromium journeys at `1440×900` & `390×844` | Not started | `scenario_studio/`, `README.md`, `CHANGELOG.md`, `docs/ROADMAP_STATUS.md` |

---

## Next Precise Task (Session 1)

Implement **Session 1** from [CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md](./CLAUDE_V6_UNIFIED_MAP_AND_ML_PLAN.md): the unified
Map & Scenario Studio shell with lossless `?page=studio` and `ui_nav.go("studio")` aliases.
