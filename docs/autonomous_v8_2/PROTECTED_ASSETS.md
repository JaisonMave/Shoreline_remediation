# V8.2 protected assets

Checked by `AUTONOMOUS_DIR=docs/autonomous_v8_2 python scripts/autonomous_guard.py protected`:

1. All V6.2-baseline protected paths (`scripts/autonomous_guard.py` PROTECTED; the list is in
   `docs/autonomous/PROTECTED_ASSETS.md`): frozen results, `models/`, and the frozen protocols.
2. Every `protocol_freeze.txt` under `results/v6_3*`, `v6_4*`, `v6_5*`, `v7_*` and `v8_*`, including the HQ-1.1 sample
   (335 cells) and the 92 chips (`results/v8_1_hq11/protocol_freeze.txt`).
3. The V8 record (unchanged against `31ce711`) and the V8.1 record (unchanged against `dcbcbc7`): `docs/autonomous_v8_1/`,
   the V8_1 reports named in the guard, and `results/v8_1_*`.

Closed or reserved tracks:
- Texas post-2018 hold-out: unspent; owner authorisation required.
- EVTHD and Refugio PAH: closed.
- CWV-1.0: NO-GO until the custodian answers Q1–Q7.
- HT-1.0 Tier 2: unspent.
- Frozen treatment gates M1–M5 and HQ-1.1 gates G1–G6: never lowered.

V8.2 outputs go to new paths (`results/v8_2_*`, `docs/V8_2_*`).
