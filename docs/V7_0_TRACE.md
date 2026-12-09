# V7.0 trace: dashboard → authoritative decision pipeline (WP 7.0-1)

Verified by AST in `tests/test_v7_0_trace.py` (not by text search). There is **one decision engine**.

```
dashboard.py ─ site_view / ui_site_panel / ui_results / ui_decision_board / advisor_view
      └─ ui_pipeline.py ── run_decision()  (decision_pipeline.py: the only place recommendation categories are assigned)
ui_evidence_explorer ─ evidence_catalog.pipeline_context() ── run_decision()   (re-shapes the report; read-only)
scenario_studio/screening, ui_scenario_quick ─ assessment_screening.py ── run_decision()   (read-only annotations)
decision_pipeline.run_case() ── run_decision()   (historical case replay)
registry.py → model adapters (predictions with state/scope) ← decision_pipeline._reference_rows
applicability.py → scope/abstention labels only (no forecast, no category)
Scenario Studio (scenario_studio/*) → hypothetical equations; never requires run_decision() (CLAUDE.md §3)
Exports → ui_results / scenario_studio report (status, source, model version, assumptions, uncertainty)
```

| Check | Result |
| --- | --- |
| Modules calling `run_decision()` | exactly `decision_pipeline`, `ui_pipeline`, `assessment_screening`, `evidence_catalog` |
| Modules defining `CATEGORY_LABELS` | only `decision_pipeline` |
| Competing engine | none found |
| `applicability.py` | computes no forecast and no category |
