# V8.1 W81-8: dashboard integration of qualified capabilities

Status: implemented and tested. Checked in a real browser (Chromium via Playwright) at desktop 1440×900 and on iPhone 13
emulation on 2026-12-09. No model was changed and nothing was promoted.

## What was added

A **Research layers** tab in *Evidence & Confidence → Go deeper* (`?page=evidence` or `?page=models`, then the third
tab). The page ids and navigation are unchanged. Presentation lives in `src/shoreline_remediation/ui_research_layers.py`.
The data logic, with no Streamlit, lives in `src/shoreline_remediation/research_layers.py`. The data are committed and
checksummed in `results/v8_1_dashboard/`, produced by `validation/v8_1_dashboard_layers.py`.

| Section | Source | Status shown |
| --- | --- | --- |
| Spatial applicability map (2 km blocks, choice of model) | V7.5 batch logic re-run with the V8.1 audit rules (A1–A4) | Scope only, no number. 1,168 blocks, 45,404 cells. PAH validated 31,501; edge-loss validated 12,696 |
| Trajectory categories | `trajectory_categories.py` (V7.0-5) | Vocabulary plus "abstain" |
| Landsat monitoring | `results/v7_5_monitoring/` (E-V75-3a) | Descriptive. 534 cells, 6 blocks. Tide not controlled |
| Tide-stage check (new investigation) | NOAA CO-OPS verified water level at each scene time | Descriptive. Not frozen. Not used to update any forecast |
| Data availability and uncertainty | Layer counts | Counts, not probabilities |
| Monitoring and data priorities | `v7_5_priorities.action_of` | Order = cell count (display convention); no value of information |
| Observation updating | `assimilation.update` (V7.5-4) | Same quantity and unit only. Every value is user-entered. Applicability is unchanged. A missing source is refused |

**Not connected, by design** (`research_layers.DISCONNECTED`, stated on the tab and checked by a test): treatment
rankings, treatment-effect predictions and coupled cross-endpoint predictions.

## Tide-controlled satellite monitoring: investigation

Question: the V7.5 Landsat water-fraction indicators are tide-uncontrolled. Does the tide stage at image time drift
over the years, which would bias a water-fraction trend?

Method: for each of the 1,154 scenes used by the monitoring pilot, I took the verified 6-minute water level (MLLW) from
the nearest NOAA CO-OPS water-level station with data. The search covered LA and MS stations within 60 km, up to 4
candidates. The level was linearly interpolated to the scene time. 1,153 of 1,154 scenes have a level.

| Block | Gauge (km) | Median level m | Trend m/yr | Spearman ρ (year) | p |
| --- | --- | --- | --- | --- | --- |
| 351_1616 | Eugene Island (48.9) | 0.59 | +0.020 | 0.28 | 0.010 |
| 365_1619 | Port Fourchon (44.4) | 0.37 | +0.020 | 0.35 | 0.001 |
| 405_1631 | Grand Isle (26.9) | 0.32 | +0.017 | 0.32 | 3e-7 |
| 406_1624 | Grand Isle (18.9) | 0.31 | +0.016 | 0.32 | 2e-7 |
| 415_1633 | Shell Beach (42.9) | 0.50 | +0.013 | 0.23 | 2e-4 |
| 417_1630 | Pilottown (39.8) | 0.15 | +0.006 | 0.07 | 0.30 |

Finding: in five of the six blocks, the water level at Landsat acquisition time rose by about 1.3–2.0 cm per year over
2014–2024. That is roughly 0.15–0.2 m over the decade, comparable with the within-block interquartile range of 0.20–0.29 m.
MLLW is a fixed datum, so relative sea-level rise is part of this trend. A positive water-fraction trend in these blocks
can therefore partly reflect water level at image time rather than marsh loss. The V7.5 rank correlation (ρ = 0.27 with
2010s edge loss) stays descriptive.

Feasibility of a tide-controlled indicator: keeping scenes within ±0.15 m of each block's median level retains 42–160
scenes per block, and every block keeps at least one scene in 10–11 of its 11 years. A banded indicator is therefore
feasible in principle. Limits:

- the gauges are 19–49 km from the blocks, so the local tide phase and amplitude differ;
- a fixed band cannot separate relative sea-level rise (a real driver of marsh loss) from sampling bias;
- the band is not pre-registered.

Recommendation: pre-register a banded or regression-adjusted indicator, with gauge choice and band frozen, before
computing any tide-controlled trend. It was not computed here.

## Browser verification (real, not AppTest)

Script: `scripts/v8_1_browser_check.js` (Node Playwright with the preinstalled Chromium). The three apps ran locally on
ports 8601–8603:

```
streamlit run src/shoreline_remediation/dashboard.py --server.port 8601 --server.headless true
HQ11_LABEL_DIR=<tmp> streamlit run apps/hq11_annotation_app.py --server.port 8602 --server.headless true
TREATMENT_REVIEW_DIR=<tmp> streamlit run apps/treatment_review_app.py --server.port 8603 --server.headless true
node scripts/v8_1_browser_check.js <outdir>
```

| Check | Desktop 1440×900 | iPhone 13 |
| --- | --- | --- |
| Dashboard, Research layers tab: Streamlit exceptions / page errors | 0 / 0 | 0 / 0 |
| Applicability map draws (deck.gl canvas), legend and tables | yes | yes |
| HQ-1.1 app: registration, then chip with yellow cell outline and label form | yes | yes |
| Treatment review app: declaration, then AI-extracted row 1 with source, values and status | yes | yes |

Screenshots: `docs/v8_1_screenshots/` (7 files).

Defect found and fixed in the browser check: both review apps printed a stray `None` under the page. Streamlit "magic"
displayed the value of the bare expression `a() if page == … else b()`. It is now an `if` statement. The check
re-confirmed 0 occurrences.

The HQ-1.1 check used a throwaway label directory outside the repository. It registered a reviewer id `browsercheck`
there, and saved no label. Ticking the reviewer declaration was a software check only; the check produced no
annotation, and the frozen sample is unchanged (guard PASS).

Known UI limitation: on a phone, the third tab title is cut off at the right edge of the tab strip (standard Streamlit
tab scrolling). It can be scrolled and selected.

## Tests

`tests/test_v8_1_research_layers.py` (8 tests) covers:

- the layer checksums;
- block counts summing to 45,404 and matching the V8.1 audit;
- tie-breaking towards caution, and refusal of unknown models and actions;
- priority order;
- tide-layer coverage;
- no treatment or coupling code in the modules;
- the tab rendering, refusing an update without a source, and keeping applicability after an update.

`tests/test_ui_stage3.py` now expects 11 tabs on the evidence and models pages (previously 10).
