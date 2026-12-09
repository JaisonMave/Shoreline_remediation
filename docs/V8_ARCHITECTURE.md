# V8 architecture

Branch `model_v6.3`, 9 December 2026. Programme V6.3 to V8 (`docs/MASTER_PLAN_V6_3_TO_V8.md`). This document
describes what V8 adds to the V6.2 architecture (`docs/ARCHITECTURE_FOUNDATION.md`). Source changes since the V6.2
baseline `07dd524`: 5 files, +578 / −8 lines in `src/`. The programme was mostly verification, labelling and
research, not new engines.

## Unchanged core

```
dashboard.py → site_view.py → ui_pipeline.py → decision_pipeline.run_decision()   (single decision engine)
                                   │                     │
                                   │                     ├── registry.py (models/registry.json; 2 validated, 9 experimental: 4 with adapters, 5 card-only)
                                   │                     └── evidence_catalog.py (389 traceable records)
                                   └── scenario_studio/ (hypothetical arithmetic; replayable exports)
```

The call-graph lock (`tests/test_v7_0_trace.py`) asserts that `run_decision()` is called only from
`decision_pipeline`, `ui_pipeline`, `assessment_screening` and `evidence_catalog`, and that `CATEGORY_LABELS` is
defined once. No competing engine exists.

## Added in V6.3 to V8 (pure functions, no Streamlit)

| Module | Role | Wired into |
| --- | --- | --- |
| `applicability.py` | One applicability status per model and query: `validated_in_scope` / `experimental_in_scope` / `extrapolation` / `abstain`. Covers habitat, geography (boxes from model data), horizon, input grade, analyte/matrix/depth/basis, treatment-effect availability; plus `site_profile()` | `decision_pipeline` (station and SCAT boxes), V7.0 case tests, V7.5 batch |
| `trajectory_categories.py` | Five display categories (observed, validated, experimental, empirical, hypothetical); an extrapolation is never "validated" | tests; available to UI |
| `multi_endpoint.py` | Unordered Pareto set; weighted score only with user weights; refuses mixed categories and missing values | intentionally **not** wired (no comparable treatment effects) |
| `assimilation.py` | Same-quantity conjugate-normal update; original forecast preserved; status never upgraded | intentionally **not** wired (no same-quantity field observations in the repository) |

Changes to `decision_pipeline.py` affect labels only: PAH, vegetation, mangrove and beach rows carry outside-scope
labels and extrapolation notes; missing SCAT oiling is stated as an assumption. Numerical values are unchanged
(`tests/test_v8_integration.py::test_values_do_not_depend_on_the_scope_label`).

## Research code (outside the runtime)

`validation/v6_4_*.py` (preregistered NO-GO experiments), `validation/v7_5_batch_applicability.py`,
`validation/v7_5_priorities.py` and `validation/v7_5_monitoring_pilot.py` write to new versioned `results/v6_4_*`
and `results/v7_5_*` paths. Frozen artifacts listed in `docs/autonomous/PROTECTED_ASSETS.md` are checked by
`scripts/autonomous_guard.py protected` before every commit.

## Programme state

`docs/autonomous/` holds `STATE.json` (atomic writes, session lock), `TASK_REGISTER.csv` (43 packages),
`EXPERIMENT_REGISTER.csv`, `DATA_REGISTER.csv`, `DECISION_LOG.md`, `BLOCKERS.md`, `HANDOFF.md` and `RESUME.md`.
Continuation runs as a Claude Code scheduled task; each run starts from `RESUME.md`.

## Dependencies

No new runtime dependency was added. The monitoring pilot uses `pystac-client`, `planetary-computer` and `rasterio`,
which are already listed in `requirements-analysis.txt` and needed only for that research script.
