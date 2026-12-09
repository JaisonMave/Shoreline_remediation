# Resume protocol (read this first in every new session)

This file makes a single message — "Continue" — or a scheduled run sufficient to resume the V6.3–V8 programme.
GitHub branch `origin/model_v6.3` is the only authoritative state. Never rely on chat memory.

## 1. Sync and lock (always)
```bash
cd <repo>                      # JaisonMave/Shoreline_remediation
git fetch origin model_v6.3
git checkout model_v6.3 2>/dev/null || git checkout -b model_v6.3 origin/model_v6.3
git status --short             # must be clean; if not, inspect — never reset/clean user changes
git merge --ff-only origin/model_v6.3
pip install -q -r requirements-analysis.txt
python scripts/autonomous_guard.py state && python scripts/autonomous_guard.py protected
```
Read `STATE.json`, then `HANDOFF.md`, then the open rows of `TASK_REGISTER.csv`.

**Stop conditions (check before any work):**
- `programme_status` is `COMPLETE` → do nothing except report; a scheduled run should disable its own schedule.
- `programme_status` is `BLOCKED` and BLOCKERS.md shows no independent executable task → report and stop.
- `lock.heartbeat_utc` is younger than `lock.stale_after_hours` and `lock.holder_session` is another session →
  another session is active: do not write; report and stop.

**Take the lock:** set `lock.holder_session` to this session and `lock.heartbeat_utc` to now with
`python scripts/autonomous_guard.py write-state 'lock={"holder_session":"<id>","heartbeat_utc":"<UTC>","stale_after_hours":3}'`,
commit "Autonomous: take lock", push. If the push is rejected (someone else pushed), fetch, re-read STATE.json and
re-apply the stop conditions. Refresh the heartbeat at every checkpoint commit.

## 2. Work loop
1. Choose the first task in TASK_REGISTER.csv whose status is READY/IN_PROGRESS/FAILED_RETRYABLE and whose
   dependencies are terminal (VERIFIED, COMPLETE, BLOCKED_EXTERNAL, NO_GO_SCIENTIFIC, SUPERSEDED, NOT_APPLICABLE).
   Blocked dependencies do not block independent work: tasks may proceed on the parts that do not need them.
2. Inspect outputs of any IN_PROGRESS task before assuming an interrupted command succeeded.
3. Preregister experiments in EXPERIMENT_REGISTER.csv and commit **before** reading outcomes.
4. Implement, test (targeted), review against SCIENTIFIC_ACCEPTANCE_GATES.md.
5. Checkpoint: update TASK_REGISTER.csv (status, result, commit), STATE.json (atomic write via guard), HANDOFF.md;
   run guard checks and `git diff --check`; stage explicit files; commit; `git push origin model_v6.3`;
   verify with `git ls-remote origin model_v6.3`; record the SHA in STATE.json `last_verified_remote_sha` at the
   next checkpoint.
6. Repeat. At a milestone, run the per-file full suite (`bash scripts/run_suite_per_file.sh <dir>`) and write the
   milestone report.

## 3. Ending a session (usage limit or context)
Always leave: STATE.json `next_action` precise; HANDOFF.md session entry; lock released (`holder_session: null`).

## 4. Governance (never)
Force push, other branches, merge to main, reset/clean, opening protected outcomes (PROTECTED_ASSETS.md), lowering
gates after results, promoting models, sending external correspondence, paid services, bypassing usage limits.
