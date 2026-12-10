# V8.2 performance baseline (before any V8.2 change)

Measured on 2026-12-09 at `41c4bbb` (dashboard code identical to the V8.2 baseline `dcbcbc7`; later commits changed
docs and data catalogue only). Cloud container, Python 3.13.18, Streamlit 1.68.0, Chromium (Playwright), one session.

| Measure | Value | Method |
| --- | --- | --- |
| Server healthy after launch | 0.59 s | `streamlit run` until `/_stcore/health` answers |
| Home page to idle | 3.1–3.2 s | Playwright: goto, wait for app, 2.5 s settle, wait for no running indicator |
| `?page=site` to idle | 2.6–2.9 s | same |
| `?page=evidence` to idle | 3.0 s | same |
| `?page=landing` to idle | 2.6–2.7 s | same |
| Peak RSS, one session, four pages | 423,212 kB (VmHWM) | `/proc/<pid>/status` |

The page timings include the fixed 2.5 s settle wait, so they are upper bounds and only compare like with like.
WP17 re-measures with `scripts/v8_2_perf.js` (a cold/warm split and no fixed wait) before and after any change.
