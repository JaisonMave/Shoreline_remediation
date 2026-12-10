# V8.2 WP12: audit of free public environmental features

Branch `model_v8.1`, 10 December 2026. Desk audit only. No data were downloaded, nothing was fitted, and the Texas
post-2018 hold-out was not touched. Machine-readable register: `results/v8_2_features/candidate_register.csv`
(14 candidates). Metadata queries made on 10 December 2026: Planetary Computer STAC collection records (ERA5, C-CAP,
3DEP, Landsat C2, Sentinel-2), NOAA CO-OPS station metadata, USGS NWIS site metadata, IBTrACS file header. Everything
else in the register (resolution of WW3/WIS/CoNED/NHDPlus, licence wording for CRMS and WIS, SSC series gaps) comes
from general knowledge and is marked "not queried"; it must be confirmed before any use.

## 1. What the models use and what the repository already knows

| Item | Fact | Source |
| --- | --- | --- |
| `edge_loss_v1` predictors | `water_1km_2010`, `water_250m_2010`, `fetch_mean_m` (log, offset 16 m), `pre_rate`; OLS; 12,696 cells; LOBO MAE 1.296 vs 1.416 m/yr with no predictor | `models/p5_edge_loss_v1.json` |
| `edge_loss_v1` outcome | NAIP marsh-edge loss rate 2010-2015, m/yr (the "2010-2021" in the brief spans the map-point recent-trend period, not the training outcome) | `models/p5_edge_loss_v1.json`; `docs/V6_3_FEATURE_DICTIONARY.md` |
| Louisiana `pre_rate` window | 1999.55 to 2008.55 (map points elsewhere: 2014 to 2021, i.e. overlaps outcomes) | `docs/V6_3_FEATURE_DICTIONARY.md` |
| `pah_decline_v1` | Tobit decline of ln(PAH sum) with time, TOC, campaign, per oiling class; 200 DWH stations, spring 2011 to fall 2013, whole-station hold-out; ln-MAE 0.592 vs 0.631 | `models/pah_decline_v1.json` |
| Documented gaps | tides, gridded wind/currents/cell-scale waves, oiled-edge sediment, edge length, datum-relative elevation | `docs/V6_3_FEATURE_DICTIONARY.md`; `docs/V8_SCIENTIFIC_LIMITATIONS.md` sec. 5 |
| Already tested, null | Wind-weighted fetch (CO-OPS Grand Isle wind 2005-2009) and within-site lidar elevation: beat revision 2 in 1 of 3 basins, all differences under 0.01 m/yr; development stopped | `docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md` sec. 10; `results/hier_transfer_v1/rev3_summary.txt` |
| Model form is not the limit | Non-linear and L1 learners on the same four predictors gain up to 0.054 m/yr but fail the interval/heavy-bias gates | `results/ml_benchmarks/edge_loss_summary.txt` |
| PAH process model | Frozen F5/v3 has no gridded wind input (erosion export is a fitted rate) | `results/f5_process_v3/summary.txt`; `docs/PROJECTION_EXPOSURE_DATA_GAP.md` |

## 2. Candidate table (summary; full fields in the CSV)

| ID | Dataset | New vs duplicate | Varies within a basin? | Leakage-safe window | Recommendation |
| --- | --- | --- | --- | --- | --- |
| C01 | ERA5 wind, pressure, waves (0.25 deg, hourly, from 1940/1979) | Partly new; wind already in repo (CO-OPS) and tested | Barely (a few grid cells per basin) | 1999-2009 climatology | Not for edge loss; only inside conditional E2 |
| C02 | ERA5-Land (0.1 deg, land only) | Duplicate of C01, wrong surface | No | as C01 | Reject |
| C03 | WaveWatch III / WIS hindcast | Not resolved at marsh edge | No (basin-level) | 1999-2009 climatology | Reject / defer |
| C04 | CO-OPS water level, tide, datums (6 min, point stations) | New but station-level | No | pre-2010 data / NTDE | Not a predictor; monitoring use only |
| C05 | IBTrACS / HURDAT2 storm tracks | New (event forcing), smooth over tens of km | No | pre-2010 climatology only | Reject as predictor |
| C06 | USGS 3DEP DEM | Duplicate of tested lidar elevation | Yes | tiles flown before 2010 | Reject (null already) |
| C07 | CoNED topobathy | New (nearshore depth) | Yes | tiles surveyed before 2010 | Defer (vintage unknown) |
| C08 | Landsat C2 L2 | Duplicate in part (`pre_rate`) | Yes | 1999-2009 | Defer (marginal, tide-confounded) |
| C09 | Sentinel-2 L2A (from mid-2015) | New sensor, no pre-outcome data | Yes | none exists | Reject for development |
| C10 | CRMS hydrology/accretion/soil | Duplicate of repo CRMS, interior sites | Sparse | pre-2010 records | Reject |
| C11 | C-CAP / WorldCover | Duplicate (habitat cross-check) | Categorical | 1996-2010 epochs | Reject as predictor |
| C12 | USGS suspended sediment | New, river-level | No | mean 1999-2009 per basin | Reject as predictor |
| C13 | NHDPlus HR hydrography (distance to channel) | New within-basin variable | Yes | earliest edition / pre-2010 features | **Experiment E1** |
| C14 | Mississippi / Atchafalaya discharge | New, time series per river | No | 1999-2009 mean hydrograph | Reject as predictor |

## 3. Leakage and identifiability audit

1. **Concurrent drivers are not predictors.** Wind, waves, storms, tides, discharge and sediment load vary mainly in
   time. For 2010-2015 their window is the outcome period itself (Hurricane Isaac 2012, the 2011 flood). Using them to
   explain the training outcome is not forecast-capable, because a forecast needs the future value as a scenario
   input, and any time-matched fit can absorb outcome-period noise. Only pre-2010 climatologies are leakage-safe
   (1999-01-01 to 2009-12-31, the same bound as the existing Louisiana `pre_rate` window).
2. **Basin-constant variables cannot be learned under leave-one-basin-out.** C01 to C05, C12 and C14 take essentially
   one value per basin (ERA5 and WW3 grids are 0.25 deg or coarser; a basin spans about 1 deg). With three basins,
   every LOBO fold trains on two distinct values per variable. That is a regression on two points; it cannot be
   distinguished from basin identity, and cannot support transfer. These variables could only be used within a basin
   or across many more basins, neither of which is the validated scope.
3. **Within-basin variation is where a new variable can help.** Only static geometry or fine rasters vary across
   100 m cells: C06 (tested, null), C07, C08, C13.
4. **Static layers are not automatically safe.** NHDPlus, CoNED and 3DEP editions mix survey years. A layer digitised
   or surveyed after 2010 can encode the outcome (a channel cut, a shoreline already retreated). Per-feature vintage
   must be recorded and cells with later or unknown vintage dropped.
5. **Map-point `pre_rate` outside Louisiana (2014 to 2021)** and **Zengel wave power (2010-2012, 2012-2018)** are
   existing leaks, listed in `docs/V6_3_FEATURE_DICTIONARY.md`; none of the candidates here should be combined with
   them.
6. **Protected assets:** Texas post-2018 hold-out, `results/p2_basin_holdout/`, `results/pah_decline/`,
   `results/f5_process*/` and `models/*.json` stay untouched; outputs would go to new `results/v8_2_features/` paths.

Honest prior: the revision-3 null (wind fetch and lidar elevation, under 0.01 m/yr) and the V6 benchmark (model form
exhausted at about 0.05 m/yr) suggest most of the residual variance is not environmental at this support. A further
null is the expected outcome. E1 is justified only because it is cheap, within-basin and genuinely different from
water shares, fetch and elevation.

## 4. Draft protocol E1 (recommended): channel proximity for edge loss

Status: draft, not run. Pre-registration must be committed before any feature is computed.

- **Hypothesis (H1):** adding log distance from each edge cell to the nearest mapped channel or canal reduces
  leave-one-basin-out MAE of the `edge_loss_v1` specification. Rationale: hydrologic connectivity and sediment supply
  differ within a basin and are not carried by `water_1km_2010`, `water_250m_2010` or fetch. The sign is not
  pre-specified (canals increase exposure and salinity; distributaries supply sediment); the decision rule therefore
  requires sign stability.
- **Data:** the 12,696 in-scope Louisiana training cells (cell IDs and basins as in `data/external/p2/la_cells_basins.csv`);
  NHDPlus HR flowlines and canals, earliest available edition. New feature `d_chan = log(distance_m + 16)`. Optional
  sensitivity only, not decisive: CoNED mean depth within 500 m for cells with pre-2010 vintage (C07).
- **Leakage-safe window:** static geometry; only features whose source date is before 2010-01-01 (edition date
  recorded per feature; cells whose nearest feature has later or unknown vintage are reported separately and excluded
  from the decision). No ERA5, storm, tide, discharge or post-2010 imagery input.
- **Evaluation:** grouped leave-one-basin-out (Barataria, Terrebonne, Breton), the same protocol as the model card.
  Features, scalers and coefficients fitted strictly on the two training basins. Compared on identical cells:
  (a) `edge_loss_v1` as stored (reproduction check: MAE 1.2956); (b) the no-predictor baseline M0 (1.4165);
  (c) `edge_loss_v1` terms refitted on the same cells; (d) (c) plus `d_chan`. Same learner (OLS) throughout so the
  difference isolates the new variable.
- **Metric:** pooled and per-basin MAE (m/yr), 90% interval of the pooled difference (d) minus (c) by block bootstrap
  over 2 km blocks. Cross-conformal 90% coverage reported for (d).
- **Decision rule (fixed in advance):** E1 is called a candidate for further development only if all hold:
  1. pooled MAE of (d) is lower than (c) by at least 0.03 m/yr (about half the best L1/GAM gain and three times the
     rev3 differences), with the 90% interval excluding 0;
  2. (d) beats (c) in at least 2 of 3 basins and worsens none by more than 0.02 m/yr;
  3. the `d_chan` coefficient has the same sign in all three LOBO training pairs;
  4. cross-conformal coverage stays between 0.88 and 0.92.
  Otherwise the result is "no gain" and the candidate is closed. Meeting the rule only licenses a documented
  development candidate; it does not change the registry or promote anything. The Texas hold-out stays unspent. If
  per-basin NHD completeness is clearly uneven (checked from feature counts only, without outcomes), E1 is abandoned
  as "not testable".
- **Not permitted:** tuning the feature form or distance cap after seeing results; using protected hold-outs;
  reporting as validated.

## 5. Draft protocol E2 (conditional, lower priority): climatological wind-wave exposure for PAH decline

Run only if its pre-check passes. Draft, not run.

- **Hypothesis (H2, one-sided):** stations with higher climatological wind-wave exposure show faster decline of
  ln(PAH sum), because the sum falls by erosion and removal rather than shown degradation
  (`models/pah_decline_v1.json` wording note).
- **Data:** the 200 DWH stations in `results/pah_decline/station_campaign.csv` (latitude, longitude). Exposure index
  per station = ERA5 hourly 10 m wind speed squared by compass sector (C01) over 2000-01-01 to 2009-12-31, weighted by
  the station's directional fetch from `scripts/exposure_metrics.py` on the 2010 NAIP land map.
- **Leakage-safe window:** 2000 to 2009, ending before the 20 April 2010 spill. A concurrent 2011-2013 index would be
  reported as a secondary diagnostic only, never used in the decision rule (forecast-unavailable and overlaps the
  outcome).
- **Pre-check (no outcomes read):** count distinct ERA5 grid cells among the stations. Proceed only if at least 15
  cells carry stations and the within-cell spread of the fetch component is nonzero; otherwise the index is basically
  site-constant and the experiment is "not testable".
- **Evaluation:** the existing whole-station hold-out protocol (196 of 200 held out), refitting M1 and
  M1 plus exposure inside training folds; baselines M0 (no change, ln-MAE 0.631) and M1 without exposure (0.592).
  The grouped unit is station, and also state for a secondary leave-one-state-out diagnostic (basin-like transfer).
- **Metric and rule:** ln-MAE. Candidate only if M1 plus exposure lowers station-weighted ln-MAE by at least 0.02
  versus M1, the 90% station-bootstrap interval excludes 0, the exposure coefficient on decline rate is positive in a
  majority of folds, and 90% interval coverage stays within 0.85 to 0.93. Otherwise no gain.
- **Caveats:** stations cluster in a few sites; ERA5 is 0.25 deg; effective sample is small, so power is low and a
  null cannot distinguish absence of effect from lack of resolution. Output paths are new; `results/pah_decline/` and
  F5/v3 are not touched. The `EVTHD`/`Refugio` tracks remain closed.

## 6. Conclusion

- Of 14 candidates, 11 are basin-constant, duplicates of repository covariates, post-outcome or already tested null, and are rejected
  as edge-loss predictors. Two (C07, C08) are deferred on vintage and marginality grounds.
- E1 is the only experiment I would recommend running; E2 is optional and gated by a count-only pre-check.
- "None justified" remains a defensible orchestrator decision: prior evidence says environmental covariates at this
  support add under 0.01 m/yr, and a result under 0.03 m/yr would not be actionable.
- Gaps that stay open and need different data, not these candidates: tide-stage control for imagery (CO-OPS is
  usable for monitoring only), oiled-edge sediment, engineered edges.

Agent desk work; not independent scientific review; no model status changes.
