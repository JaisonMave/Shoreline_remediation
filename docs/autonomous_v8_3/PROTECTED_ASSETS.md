# V8.3 protected assets

Checked by `AUTONOMOUS_DIR=docs/autonomous_v8_3 python scripts/autonomous_guard.py protected`:
1. All V6.2-baseline protected paths (frozen results, `models/`, frozen protocols).
2. Every `protocol_freeze.txt` under `results/v6_3*` … `results/v8_*`.
3. The V8 (`31ce711`), V8.1 (`dcbcbc7`) and V8.2 (`docs/autonomous_v8_2`, V8.2 release report) records.

Closed or reserved: Texas post-2018 hold-out (unspent); EVTHD and Refugio PAH (closed); CWV-1.0 (NO-GO); HT-1.0 Tier 2.
V8.3 writes only to new paths: `results/v8_3_*`, `docs/V8_3_*`, new modules and scripts. Model registry status changes
need the promotion requirements of CLAUDE.md §4; agents do not promote.
