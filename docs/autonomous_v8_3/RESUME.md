# V8.3 resume protocol (read first in every V8.3 session)

Programme: V8.3 Scientific Model Enhancement and Integrated Shoreline Recovery Framework (`MASTER_PLAN.md`, owner
prompt of 10 December 2026). Branch `model_v8.1` (no new branch). Baseline `d3e0757` (V8.2 complete + integration
review). GitHub is the only authoritative state. The V8, V8.1 and V8.2 records are historical and guarded.

## 1. Sync and lock
```bash
git fetch origin model_v8.1 && git checkout model_v8.1 && git merge --ff-only origin/model_v8.1
git status --short                      # never reset or clean another writer's changes
export AUTONOMOUS_DIR=docs/autonomous_v8_3
python scripts/autonomous_guard.py state && python scripts/autonomous_guard.py protected
```
Stop (no changes) if `programme_status` is COMPLETE (then disable `continuation.trigger_id`), or if another session
holds the lock with a heartbeat younger than `stale_after_hours`.

## 2. Work loop
1. Pick the first non-terminal package in `TASK_REGISTER.csv` whose dependencies are terminal.
2. Pre-register every model comparison in `EXPERIMENT_REGISTER.csv` and check `ACCEPTANCE_GATES.md` before results.
3. Implement; run targeted tests.
4. Checkpoint: register, STATE.json, HANDOFF.md; guard + `git diff --check`; stage files explicitly; push to
   `origin model_v8.1`; verify with `git ls-remote`.

Run the full suite per file only: `bash scripts/run_suite_per_file.sh OUTDIR` (never one process; CLAUDE.md §14).

## 3. Never
- Force push, other branches, merges, reset or clean.
- Change protected assets (`PROTECTED_ASSETS.md`) or spend the Texas post-2018 hold-out.
- Reopen EVTHD, Refugio, CWV or HT-1.0; lower gates after results; promote models by agent decision.
- Change folds, targets, resolution or samples to inflate R²; substitute squared correlation for R².
- Create artificial human labels or call automated checks human verification; send correspondence; publish.
