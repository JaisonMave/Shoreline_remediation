# V8.1 handoff (newest first)

## Session 1 — 2026-12-09 (session_01MX3A3Szd5zYxfyHf3Ucofi)

**Git.** `model_v6.3` remote tip `31ce711` verified (= local, clean). `model_v8.1` created from it and pushed.
Push permission to `model_v8.1` verified (ls-remote = `31ce711`).

**Set-up.** `docs/autonomous_v8_1/` (STATE, TASK_REGISTER with 10 packages, RESUME, HANDOFF, BLOCKERS,
DECISION_LOG). `scripts/autonomous_guard.py` takes `AUTONOMOUS_DIR` and `expected_packages`, and `protected` now
also fails if the V6.3–V8 completion record differs from `31ce711`.

**Next action:** see STATE.json.

## Session 1 (continued) — W81-4..W81-7

- W81-4 `docs/V8_1_TREATMENT_DATA_SEARCH.md`, `results/v8_1_treatment_search/candidates.csv`: no gate cell reaches M3/M4.
- W81-5 `docs/V8_1_COLLABORATION_DRAFTS.md`: R1 CWV Q1–Q7, R2–R5 data requests. Not sent.
- W81-6 `docs/V8_1_TEXAS_HOLDOUT_READINESS.md`: recommend keeping the hold-out unspent.
- W81-7 `docs/V8_1_PAH_INDEPENDENT_VALIDATION_READINESS.md`: independent validation not feasible now; transfer-test template.
- New blockers B-06, B-07. Next: W81-8 dashboard integration with real browser checks.

- W81-8 done: Research layers tab, tide-stage investigation, real-browser checks (docs/V8_1_DASHBOARD_INTEGRATION.md). W81-2/3 now VERIFIED after the browser check.
- W81-9 `docs/V8_1_RESEARCH_DEPLOYMENT.md` and W81-10 `docs/V8_1_MANUSCRIPT_OUTLINE.md` done.
- Full suite: 2323 passed, 2 failed, 3 skipped. Both failures came from new V8.1 data files and were fixed: a catalogue
  entry `DER-HQ11-SAMPLE`, the CO-OPS cache excluded from the catalogue, and an independence-audit role for
  `hq11_sample`. The two files now pass.
- The owner asked for a one-shot continuation at 04:11 IST. Today's time had passed when the request was handled, so it
  is set for 2026-12-11 04:11 IST (trig_01BJnhJAcWPsmcKHwAGhwkdD). The recurring trigger trig_01H26qY84fdfPqdJQRLGoAqH
  is still enabled.
- Remaining: final release report, README/ROADMAP/CHANGELOG, STATE COMPLETE, disable both triggers.

## Completion (2026-12-10)

- `docs/V8_1_RELEASE_REPORT.md` written; README, ROADMAP_STATUS and CHANGELOG updated.
- STATE COMPLETE; lock released; both scheduled tasks disabled.
- Remaining items are human or owner actions only (BLOCKERS.md).
