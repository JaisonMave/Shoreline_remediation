# V8.1 resume protocol (read first in every new V8.1 session)

Programme: V8.1 scientific validation and research deployment (owner brief of 9 December 2026). Branch
`model_v8.1`, created from `model_v6.3` at `31ce711` (verified remote tip). GitHub is the only authoritative state.
The V6.3–V8 record in `docs/autonomous/` is historical and must not change (`autonomous_guard.py protected` checks it).

All guard commands in this programme use `AUTONOMOUS_DIR=docs/autonomous_v8_1`.

## 1. Sync and lock
```bash
git fetch origin model_v8.1
git checkout model_v8.1 2>/dev/null || git checkout -b model_v8.1 origin/model_v8.1
git status --short             # must be clean; never reset/clean user changes
git merge --ff-only origin/model_v8.1
pip install -q -r requirements-analysis.txt
export AUTONOMOUS_DIR=docs/autonomous_v8_1
python scripts/autonomous_guard.py state && python scripts/autonomous_guard.py protected
```
Read `STATE.json`, `HANDOFF.md`, then open rows of `TASK_REGISTER.csv`.

**Stop conditions:**
- `programme_status` COMPLETE → no changes; a scheduled run disables its own schedule (trigger id in STATE.json).
- `programme_status` BLOCKED and `BLOCKERS.md` lists no independent executable task → report, disable schedule, stop.
- `lock.holder_session` is another session and `lock.heartbeat_utc` is younger than `stale_after_hours` → stop.

**Take the lock:** `python scripts/autonomous_guard.py write-state 'lock={"holder_session":"<id>","heartbeat_utc":"<UTC>","stale_after_hours":3}'`,
commit "V8.1: take lock", push. If the push is rejected, fetch, re-read STATE.json, re-apply the stop conditions.

## 2. Work loop
Same as the V6.3–V8 loop (`docs/autonomous/RESUME.md` §2) with this directory and branch: first eligible task,
preregister any experiment before outcome access, implement, targeted tests, checkpoint (registers, STATE.json,
HANDOFF.md, guard, `git diff --check`, explicit staging, push to `origin model_v8.1`, `git ls-remote`).
Run the full suite per file (`scripts/run_suite_per_file.sh`) or in one process at the end.

## 3. Ending a session
Leave STATE.json `next_action` precise, a HANDOFF.md entry, and the lock released (`holder_session: null`).

## 4. Governance (never)
Force push, other branches, merge, reset/clean, protected outcomes (`docs/autonomous/PROTECTED_ASSETS.md`), the Texas
post-2018 hold-out without explicit owner authorisation, EVTHD/Refugio/CWV/HT-1.0, lowering gates, promoting models,
artificial human labels, labelling automated checks as human verification, sending external correspondence,
purchases, external publication, bypassing usage limits.
