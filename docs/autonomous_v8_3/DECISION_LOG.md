# V8.3 decision log

- D1 (2026-12-10): V8.1 release report is a guarded record; the Grand Bay overstatement (B11) is corrected in README/CHANGELOG and an errata note, not by editing the record.
- D2: Erosion R² reconstructed from pooled RMSE is cross-checked only; WP3 recomputes from prediction-level outputs.
- D3 (2026-12-10): E6 out-of-fold physical residuals use grouped 5-fold over 2 km blocks inside the training rows (inner leave-one-basin-out fails when conformal calibration refits on one basin). Decided before any E6 result.
- D4 (2026-12-10): X-C0 C5 uses oiling-class empirical-Bayes shrinkage, not station shrinkage, because a held-out station has no fitted station effect (station shrinkage reduces to the pooled k at prediction time). Recorded after the run; disclosed as a deviation. The gate reference is B_emp_fold as registered; the refit C1r is a diagnostic.
- D5 (2026-12-10): The regression-to-the-mean diagnostic and later-interval scoring were added after C3 passed GC1–GC3 (post hoc). Because every model scores R² ≈ 0 on later intervals that exclude the t0 measurement, the C3/C6 gate passes are not treated as evidence of improved process representation; no chemical candidate is put forward. Gates were not changed.
