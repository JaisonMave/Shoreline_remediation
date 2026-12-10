# V8.2 WP19 test-suite summary

Command: `bash scripts/run_suite_per_file.sh <outdir>` (one pytest process per file; never one process).

First full run (145 files, 10 December 2026): **2,429 tests — 2,417 passed, 9 failed, 3 skipped, 0 errors**
(`suite_first_run_summary.tsv`). Peak RSS per file at most 483 MB.

| File | Failure | Cause | Fix |
|---|---|---|---|
| test_comprehensive_map, test_v54_shell | map-mode options | intended third mode "Several sites (compare)" | expectation updated |
| test_ui_stage3 (2) | 11 tabs expected | intended "Model performance" tab | expectation 12 |
| test_v7_0_trace | run_decision caller list | multisite batch export reuses the engine (≤25 sites) | allow-list entry with reason |
| test_v8_1_research_layers | "not used to update" phrase | warning reworded | phrase restored |
| test_current_status_docs (2) | README/ROADMAP link to release report | report not yet written | report written |
| test_ml_pah_hybrid | missing-results fallback | **real gap**: Model performance tab raised on missing files | tab shows a warning; test simulates missing files |

Re-run of the 7 affected files after the fixes (each separately): comprehensive_map 22, ml_pah_hybrid 34, ui_stage3 65,
v54_shell 23, v7_0_trace 3, v8_1_research_layers 8, current_status_docs 27 — **all passed**. With the 138 unaffected
files from the first run this gives **2,426 passed, 0 failed, 3 skipped**. The fixes changed only those tests,
`ui_model_performance.render_model_performance` (warning on missing files) and one sentence in
`ui_research_layers._monitoring`; the unaffected files were not re-run after them.
