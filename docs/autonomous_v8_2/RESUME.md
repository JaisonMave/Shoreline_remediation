# V8.2 resume protocol (read first in every V8.2 session)

Programme: V8.2 Enhanced Shoreline Intelligence Platform (`MASTER_PLAN.md`, the owner prompt of 10 December 2026).
Branch `model_v8.1` (no new branch). Baseline `dcbcbc7` (V8.1 complete). GitHub is the only authoritative state.
The V6.3–V8 record (`docs/autonomous/`) and the V8.1 record (`docs/autonomous_v8_1/` and the V8_1 reports) are
historical and guarded.

## 1. Sync and lock
```bash
git fetch origin model_v8.1 && git checkout model_v8.1 && git merge --ff-only origin/model_v8.1
git status --short                      # never reset or clean another writer's changes
export AUTONOMOUS_DIR=docs/autonomous_v8_2
python scripts/autonomous_guard.py state && python scripts/autonomous_guard.py protected
```
Stop conditions (make no changes):
- `programme_status` COMPLETE: disable the scheduled task named in `STATE.json` `continuation.trigger_id` and stop.
- `lock.holder_session` is another session and `lock.heartbeat_utc` is younger than `stale_after_hours`.

To take the lock, write your session id and the UTC time into `STATE.json` `lock`, then commit and push. If the push is
rejected, fetch and re-check.

## 2. Work loop
1. Pick the first `TASK_REGISTER.csv` package that is not terminal and whose dependencies are terminal.
2. Pre-register an experiment in `EXPERIMENT_REGISTER.csv`, with a protocol commit, before any outcome comparison.
3. Implement, then run targeted tests.
4. Checkpoint: update the register, STATE.json and HANDOFF.md; run the guard and `git diff --check`; stage files
   explicitly; push to `origin model_v8.1`; verify with `git ls-remote`.

Run the full suite per file only (`bash scripts/run_suite_per_file.sh OUTDIR`), never in one process (CLAUDE.md §14;
corrected in V8.3, `docs/V8_3_ERRATA.md`).

## 3. End of session
Set a precise `next_action`, add a HANDOFF entry, and release the lock (`holder_session: null`).

## 4. Never
- Force push, other branches, merges, reset or clean.
- Change protected assets (`PROTECTED_ASSETS.md`) or touch the Texas post-2018 hold-out.
- Reopen EVTHD, Refugio, CWV or HT-1.0; lower gates; promote models.
- Create artificial human labels or call an automated check human verification.
- Send correspondence, publish, deploy publicly, pay for anything, or choose the final licence.
