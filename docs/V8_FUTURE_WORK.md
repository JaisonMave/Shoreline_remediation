# V8 future work

Branch `model_v6.3`, 9 December 2026. Ordered by what each item would unblock. None of these items can be completed
by agents alone: each needs a human decision, human labour or new field data.

| # | Item | Unblocks | Needs | Blocker |
| --- | --- | --- | --- | --- |
| 1 | Two independent human labellers annotate the frozen HQ-1.1 sample (`docs/V6_3_HQ_1_1_ANNOTATION_GUIDE.md`) | V63-3: habitat-qualification evaluation | People; protocol already frozen | B-01 |
| 2 | Owner decision on spending the Texas post-2018 hold-out for a preregistered transfer test | V64-3 regional transfer | Owner approval | B-03 |
| 3 | Human row-level verification of the 318-row treatment review package | Credibility of the treatment table | Domain reviewer | — |
| 4 | Multi-site treated-vs-untreated marsh data (≥ 5 independent studies per cell, frozen M3/M4) | V6.5 effect estimation | New field studies or data releases | B-02 |
| 5 | Independent soil-PAH stations from another spill (0–2 cm, PAH sum, repeated campaigns) | External PAH validation; contaminant transfer | Data owners | V64-4 |
| 6 | Co-located time series of vegetation cover, edge position and soil PAH at sites not used before | Endpoint coupling (V80-5) and joint uncertainty | Field programme | V80-5 |
| 7 | CWV-1.0 custodian answers Q1–Q7 | CWV-1.0 qualification | Owner correspondence | B-04 |
| 8 | Field edge-position transects for mapped cells | Use of `assimilation.py` (same-quantity updating) | Field data | — |
| 9 | Tide-controlled satellite monitoring (tide-gauge matching or tide-stage filtering) | Interpretable water-fraction change | Tide data | — |
| 10 | Wind/wave and storm features (feature-audit gaps) | Better physical retreat drivers | Public reanalysis products; preregistered test | — |
| 11 | Browser verification of the dashboard at desktop and mobile sizes | UX sign-off | Manual run | — |

Science items 4–6 are the only routes to new validated capability. Software work alone cannot raise any status.
