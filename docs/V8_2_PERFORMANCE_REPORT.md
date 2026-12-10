# V8.2 Performance report (WP17)

Measured 10 December 2026 in the cloud container (Python 3.13, Streamlit 1.68.0, Playwright Chromium), one machine,
before (`dcbcbc7`, the V8.2 starting commit, in a separate checkout) and after (V8.2 working tree) **with the same
scripts, alternating runs**. Raw data: `results/v8_2_perf/browser_runs.txt` (3 runs per server) and
`results/v8_2_perf/engine.json`. Scripts: `scripts/v8_2_perf.js` (browser) and `scripts/v8_2_perf.py` (in-process).

## Browser (time from navigation until the app has content and no run indicator; no fixed settle wait)

| Page | Before, median warm (s) | After, median warm (s) |
|---|---|---|
| Overview | 1.06 | 0.96 |
| Explore shorelines (landing) | 0.74 | 0.73 |
| Remediation Advisor (site) | 1.06 | 1.13 |
| Evidence & Confidence | 1.08 | 1.06 |
| 4 concurrent sessions, wall time | 2.22 | 1.96 |

- First load after a fresh server start (cold, single run): overview 2.45 s before, 2.33 s after; other pages 0.7–1.0 s.
- Server healthy after launch: 0.52 s before, 0.55 s after.
- Server peak RSS after the cold + warm + concurrent sequence: 430,592 kB before, 451,820 kB after (+5 %: the
  Model performance tab, multi-site and report modules are imported).
- Differences between before and after are within run-to-run noise (about ±0.1–0.2 s); **no speed-up or slow-down is
  claimed.**

## Engine (in-process, median of 5; `results/v8_2_perf/engine.json`)

| Step | Time |
|---|---|
| Cold import of the dashboard module (fresh process) | 2.6 s |
| `run_decision` salt marsh, first call / warm | 0.43 s / 0.18 s |
| `run_decision` mangrove, warm | 0.14 s |
| Assessment record bundle + ZIP (WP16) | 3 ms |
| Research map layer / coordinate lookup (WP04) | 4 ms / 4 ms |
| Multi-site comparison, 50 sites (WP05) | 0.07 s |
| Peak RSS of the benchmark process | 286 MB |

## Investigation and decisions
- Repeated calculation: the Advisor builds the assessment ZIP on every rerun; at 3 ms it is not worth caching (no change).
- Shared caching: research layers and site tables are already `lru_cache`/`st.cache_data`; no new cache was added, so
  session isolation is unchanged.
- Multi-site batch runs of the decision engine are capped at 25 per request (about 0.5 s each) and sites at 200, which
  bounds a single request to roughly 15 s of engine time.
- The largest remaining cost is the cold import (2.6 s, dominated by the scientific stack); lazy imports were already
  used for the new V8.2 views. No optimisation was made because none of the measured paths is slow enough to justify
  the risk of changing it.
- Not measured: hosted deployment (none performed), more than 4 concurrent sessions, mobile network conditions.
