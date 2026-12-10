# V8.3 handoff

## 2026-12-10 session 1
- Programme initialised (16 packages). Baseline suite at d3e0757's parent tree: 145 files, 2,426 passed, 0 failed, 3 skipped (clean worktree at 22be480; V8.2 integration review §6).
- WP10 gates pre-registered (`ACCEPTANCE_GATES.md`) before any V8.3 result.
- B11/B12 doc fixes (README, CHANGELOG, V8.2 RESUME) + `docs/V8_3_ERRATA.md`.
- Scheduled continuation could not be created (permission classifier denied create_trigger); resume manually from RESUME.md.
- WP00 done. Note on B2: the 791/2,336 probe measured 1.2 km from the cell-mean block location, not the square centre; the defect (radius instead of square) was real, its count overstated. The fix computes the UTM 15N 2 km block id (`research_layers.block_id_of`).
- WP3 vegetation reconstructed exactly (all frozen MAEs to 1e-6); held-out R2 of every model <= 0.03 (study-weighted).
