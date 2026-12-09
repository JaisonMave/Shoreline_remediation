# V6.4 transfer-shift audit: edge_loss_v1 Louisiana training versus external regions

Compiled by an AI documentation agent; facts cited to repository files; not independent review.

This read-only audit lists, for each external region that `edge_loss_v1` has been scored on, how the data differ from the Louisiana training set on ten dimensions (habitat, method, imagery, outcome period, datums, edge definition, sample size, oiling, and outcome status). It also restates the V6.2 benchmark numbers as the sources give them. The largest shifts are in the Texas outcome distribution and exposure-feature signal (Texas), the measurement method and observed loss level (Grand Bay), and the estimand itself (Guadalete, where `edge_loss_v1` was not scored at all). Texas Tier 2 imagery (after 2018) remains protected and unspent. Texas 2012-2018 and Grand Bay and Guadalete outcomes are already opened, so none of them can serve as a blind test. Eligibility for pooling is stated per region in section 4. Numbers that conflict between sources are listed in section 5 rather than reconciled.

## 0. Source key

| Key | File |
| --- | --- |
| DIAG | `docs/V6_2_REGIONAL_DIAGNOSTIC.md` |
| PLAN | `docs/V6_2_REGIONAL_MODEL_RESEARCH_PLAN.md` |
| LIM | `docs/V6_2_SCIENTIFIC_LIMITATIONS.md` |
| TXY1 | `docs/GALVESTON_TXY_EDGE_PROTOCOL.md` (TXY-1.0, stopped) |
| GBP | `docs/GRAND_BAY_GPS_PROTOCOL.md` (GB-1.0) |
| GBR | `docs/GRAND_BAY_GPS_RESULTS.md` |
| GVP | `docs/GUADALETE_GV_1_0_PROTOCOL.md` |
| GVR | `docs/GUADALETE_GV_1_0_RESULTS.md` |
| HT | `docs/HIERARCHICAL_TRANSFER_PROTOCOL_DRAFT.md` (HT-1.0, not frozen) |
| NAIP | `docs/NAIP_EDGE_LOSS_PLAN.md` |
| CARD | `models/p5_edge_loss_v1.json` |
| BENCH | `results/v6_2_regional/benchmarks/summary.csv` (31 lines; read in full for the columns used) |

The TXY-3.0 protocol and `results/txy_edge_v3/` are not among the listed sources. Texas numbers therefore come from DIAG, HT, and BENCH, which quote them.

## 1. Louisiana training reference (used for every shift below)

| Dimension | Louisiana training value | Source |
| --- | --- | --- |
| Habitat | Salt-marsh 100 m cells crossing SCAT-surveyed shoreline, Barataria box; 12,696 in-scope cells; 11,828 `not_edge_2010` ESI 10A cells have no outcome | NAIP Data; DIAG section 4 |
| Method | NAIP NDVI, land = Otsu threshold per tile (2010); logistic classifier for later years (held-out accuracy 0.92-0.96) | NAIP Measurement, Amendments 1 |
| Imagery and resolution | NAIP 2010 (flown 10 May-31 Jul 2010), 4 bands, common 2 m UTM 15N grid, 16 m overviews for thresholds; trend from Landsat 5 SWIR1, 1999.55-2008.55 | NAIP Data; DIAG section 5 |
| Outcome period | NAIP 2010-2015, 4.8 years (card target) | CARD `target`; DIAG section 5 |
| Horizontal datum / CRS | "UTM 15N" grid as stated; datum not stated | NAIP Measurement 1 |
| Vertical datum | Not stated (Louisiana lidar values are the reference for the Texas offset, see section 2) | HT section "Revision 3" limits |
| Edge definition | Vegetated-marsh land fraction; cell kept if 0.1 <= f2010 <= 0.9; loss = (f2010 - fyear) x 100 m / years | NAIP Measurement 3-4; DIAG section 2 |
| Sample size, independent units | 12,696 cells; 575 2 km blocks; 3 basins; effective n about 1,590 (approximate, design effect 8.0) | DIAG section 6; CARD `training_cells` |
| Oiling | Deepwater Horizon SCAT classes; heavy-oil cells under-predicted; cleanup status per cell unknown | NAIP Known limits; DIAG section 1 |
| Outcome status | Fully used for training and development (leave-one-basin-out, HT Tier 0) | PLAN section 2 |

## 2. Shift tables by region

### 2a. Texas (TXY-3.0 outcomes 2012-2016 and 2012-2018; "Texas Upper Coast")

| Dimension | Texas value | Shift from Louisiana | Source |
| --- | --- | --- | --- |
| Habitat | Marsh-edge cells in the Texas Upper Coast footprint; no separate habitat definition stated; 111 of 279 cells fall outside the 0.1-0.9 land-fraction band (67 water-only, 44 land-only) | Band membership fails for 40% of cells (LA: only in-scope cells scored) | DIAG section 2; HT section 5 |
| Method | Per-tile Otsu on 16 m overview; no logistic classifier stated; no tide, season, or classifier-agreement test available | Method family matches; no Texas classifier check | DIAG section 2 and section 9; NAIP Measurement 2 |
| Imagery and resolution | NAIP 2012 (first-valid fill, 16 m), NAIP 2016 and 2018; Landsat 5 trend 2001-2010 | Imagery years differ; trend window about 2 years later; 2 m grid not used | DIAG sections 2 and 5 |
| Outcome period | 2012-2016 (4 years, n = 279) and 2012-2018 (stated as 6.5 years, n = 278; calendar span 2012-2018 is 6 years) | 4 to 6.5 years vs 4.8 years in training | DIAG section 5; HT section 2 |
| Horizontal datum / CRS | Not stated | Not comparable | DIAG (no datum reported) |
| Vertical datum | Texas lidar has a vertical offset of about 27 m against Louisiana values; only within-site relative elevation was used | Large vertical-reference shift | HT section "Revision 3" limits |
| Edge / shoreline proxy | Same land-fraction rule as Louisiana; edge status changes between products for 28-36% of cells (Louisiana 11-28%) | Same definition, less stable classification | DIAG section 5 |
| Sample size, independent units | 278 (2018) or 279 (2016) cells; 53 blocks; effective n about 126 (design effect 2.2) | About 46 times fewer cells; one state and one footprint vs three basins | DIAG section 6 |
| Oiling | HT states "no oiling term; Texas is a physical transfer test". TXY1 records the Kirby 27706 incident (2014-03-22) as a candidate event only and says exposure labels are not established. Whether any Texas cell was oiled is not stated | Oiling status unknown, vs Louisiana oiling-conditioned | HT section 8; TXY1 Status table |
| Outcome distribution | Observed mean -0.94 m/yr (net gain), median 0.00, SD 3.23; 18.7% of cells exactly 0; Louisiana mean +0.57, SD 2.29 | Target distribution shifted to gain or zero | DIAG section 2 |
| Outcome status | 2012-2016 and 2012-2018 rates opened in TXY-3.0 and used for HT Tier 1 calibration only; post-2018 NAIP (Tier 2) unspent and protected | Opened; not a test | PLAN section 2; HT section 6; LIM section 4 |

### 2b. Grand Bay, Mississippi (GB-1.0 sites; MPX-1.0 units scored with `edge_loss_v1`)

| Dimension | Grand Bay value | Shift from Louisiana | Source |
| --- | --- | --- | --- |
| Habitat | 11 salt-marsh shoreline sites (*Spartina alterniflora*, *Juncus roemerianus*) in one reserve; transect anchor must lie within or 20 m of an NWI E2EM polygon | Field-described marsh sites, not NAIP land-fraction cells | GBP section 4; GBR section "Qualification" |
| Method | RTK-GPS vegetation-water boundary, from the GBNERR staff programme only (USGS 2017 lines excluded) | Ground survey, not imagery classification | GBP sections 1 and 3 |
| Imagery and resolution | No imagery in the outcome. Lines connect points 5-10 m apart. MPX inputs: WorldCover 2021 (10 m to 8 m to 16 m) and Landsat 8 (2014 and 2021) | Sensors differ from NAIP and Landsat 5; 48 of 259 external points outside training `water_1km` range | GBP section 3; DIAG sections 3 and 5 |
| Outcome period | Survey dates 2013-09-19 to 2020-11-13; leads 1.00-3.97 years; unit windows 4.6-7.2 years | 1-4 years (or 4.6-7.2) vs 4.8 years in training | GBR section "Qualification"; DIAG section 3 |
| Horizontal datum / CRS | NAD83 UTM zone 16N (m) | Louisiana grid is UTM 15N (datum not stated) | GBP section 2; NAIP Measurement 1 |
| Vertical datum | Not stated | Not comparable | GBP (no vertical datum reported) |
| Edge / shoreline proxy | Scarp top (vegetation-water boundary); dense-vegetation shoreline where no scarp; delta = R(t) - R(c) along fixed transects, landward positive. Publisher accuracy 5 m per survey (aerial value); RTK instrument about 1 cm | Measured boundary vs cell-level land-fraction loss; survey uncertainty of 5 m per survey | GBP sections 3 and 9 |
| Sample size, independent units | 11 units (300 m; 136 transects in DIAG, 155 transects used in GBR); 10 site groups in BENCH; all within about 8 km of one reserve | 11 units, not thousands of cells; effective n not stated | DIAG section 3; GBR; BENCH `n_groups` |
| Oiling | Not established by the source. The results state "not spill-specific" and "DWH exposure at these reaches is not established" | Unknown oiling vs heavy oiling in training | GBP section 1; GBR "What it does not support" |
| Observed loss level | Observed mean 2.01 m/yr (median 2.04); edge_loss_v1 mean 1.48 | Observed mean 3.5 times the Louisiana mean (0.57) | DIAG section 3 |
| Outcome status | GB-1.0 scored once on 25 Nov 2026 (opened); MPX-1.0 units opened as external check. No surveys after 2020 are stated. Releases doi:10.5066/P1HZES2R and P13VT3ET were not used (possible duplicate campaigns) | Opened; further surveys would be prospective only | GBR header; PLAN section 2 and section 5, condition 4; GBP section 2 |

### 2c. Guadalete estuary, Cadiz Bay, Spain (GV-1.0; international)

| Dimension | Guadalete value | Shift from Louisiana | Source |
| --- | --- | --- | --- |
| Habitat | Outer, river-facing boundary of combined low and medium marsh in publisher habitat polygons | Different habitat unit and boundary | GVP sections 1 and 4; GVR header |
| Method | Publisher habitat-polygon maps; raw imagery not used by the study | Map-based, not classified imagery | GVP section 2 |
| Imagery and resolution | Map years 1956, 1978, 1990, 2004, 2008, 2010, 2013, 2016, 2019, 2022; cell resolution not stated | Not comparable with NAIP 2 m grid | GVP section 2 |
| Outcome period | Five pairs: 2008 to 2010, 2010 to 2013, 2013 to 2016, 2016 to 2019, 2019 to 2022 (2-3 years each); years only, nominal 1 July | 2-3 years vs 4.8 years | GVP sections 2 and 6 |
| Horizontal datum / CRS | EPSG:25829 (ETRS89 / UTM 29N, metres) | Different CRS | GVP section 2 |
| Vertical datum | Not stated | Not comparable | GVP (none stated) |
| Edge / shoreline proxy | Outer edge; transects of 50 m half-length, sampled at 0.25 m; displacement = o(t) - o(c), landward positive. Positional uncertainty 3.19 m (1956), 3.07 m (1978), 5.03 m (2022), unknown for 2008-2019 | Polygon edge vs cell land-fraction loss; survey error unknown for most pairs | GVP sections 5, 6 and 9 |
| Sample size, independent units | 1,025 to 1,138 valid units per pair (AB set; 1,133, 1,025, 1,090, 1,089, 1,138); one estuary; transects not independent | More units than Grand Bay, but one estuary and no cell-rate outcome | GVP section 1; GVR table |
| Oiling | No oiling documented; no spill; no treatment design | Unoiled vs heavily oiled Louisiana | GVP section 1; GVR "Not supported" |
| Observed change level | Mean mapped displacement near zero (-0.38 to +0.24 m per pair); median transect displacement exactly 0 m at every pair; 49-65% of transects show no change | Observed rate near zero vs Louisiana mean +0.57 | GVR "Results" and "Post-scoring diagnostic" |
| Outcome status | All five outcomes scored 26 Nov 2026 (opened). Pre-2008 layers were used only as cutoff inputs for rule C | Opened | GVR header; GVP section 11 |

Note. Massachusetts IV-2 (4 sites, 12-15 years) and the Massachusetts MPX units (Ram Island n = 1, Wild Harbor n = 0) were scored with the Bay Jimmy rate, not `edge_loss_v1`, and have no usable cell units (PLAN section 2; DIAG section 3; GVR "Results").

## 3. V6.2 benchmark numbers as stated

Interval columns in BENCH are named `lo95`/`hi95`. DIAG and LIM describe some intervals at 90% (block bootstrap) and others as 95% (group bootstrap). Each interval below is reported under the method its source states.

| Region and set | Scored model | Units (groups) | MAE, edge_loss_v1 (interval) | No-change MAE (interval) | Skill vs no change (interval) | Skill vs local trend | Coverage / mean width | In-sample? | Source |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| LA P2 leave-one-basin-out | edge_loss_v1 (P2 refit) | 8,592 cells (412 blocks; 3 basins) | 1.330 (1.228, 1.444) | 1.501 (1.389, 1.624) | +0.114 (0.084, 0.145) | +0.147 (0.121, 0.173); local-trend MAE 1.559 | 0.894 / 6.04 | No | BENCH LA_P2; LIM section 1 |
| LA leave-one-basin-out, ML benchmark | OLS_M1 (= edge_loss_v1) | 12,696 cells (3 basins) | 1.296 | 1.489 | diff -0.193 (-0.226, -0.161) m/yr, 90% block CI | local trend 1.496 | per-class 0.758-0.990 | No | DIAG section 1 and section 8 |
| Texas 2012-2018 | edge_loss_v1 (stored M1, no refit) | 278 (53 blocks) | 2.129 (1.616, 2.653) | 1.946 (1.436, 2.471) | -0.094 (-0.164, -0.049) | +0.047 (-0.028, 0.116) | 0.766 / 6.04 | No (post-hoc on opened data) | BENCH TX_TXY3_2018; LIM section 1; DIAG section 2 (difference +0.183, 90% CI +0.115 to +0.264) |
| Texas 2012-2016 | edge_loss_v1 | 279 (53 blocks) | 2.242 (1.711, 2.823) | 2.130 (1.602, 2.696) | -0.053 (-0.105, -0.013) | +0.067 (0.010, 0.123) | 0.759 / 6.04 | No | BENCH TX_TXY3_2016; DIAG section 2 (quotes 2.243 and +0.112, 90% CI +0.041 to +0.191) |
| Texas, HT-1.0 rev. 2 (not edge_loss_v1) | HT-1.0 rev. 2 | 265-278 cells | Tier 1 cross-fitted skill -0.007 (-0.011, -0.004); in-sample site term MAE 1.952, skill -0.003 (-0.005, -0.002) | 1.946 | as left | n/a | n/a | Tier 1 cross-fitted; BENCH row IN-SAMPLE | HT section 9 decision 5; BENCH TX_TXY3_2018 HT-1.0r2_site |
| Grand Bay MPX-1.0 units | edge_loss_v1 (Louisiana fit, extrapolation) | 11 units (10 groups) | 0.751 (0.421, 1.064) | 2.009 (1.350, 2.562) | +0.626 (0.561, 0.724) | +0.271 (0.026, 0.480); local-trend MAE 1.031 | 1.00 / 6.04 | No (stored forecast) | BENCH GB1_MPX_units; DIAG section 3 (difference -1.51 to -0.99 at 90%) |
| Grand Bay GB-1.0 (rule B, not edge_loss_v1) | Bay Jimmy rate 2.19 m/yr | 11 sites, identical set | B site-balanced MAE 2.42 m (bias +0.67) vs persistence 4.45 m (-4.09) and local rate 3.90 m (-2.72) | persistence 4.45 | n/a (metres, not m/yr skill) | n/a | n/a | No | GBR "Results" |
| Guadalete GV-1.0 (rule B, not edge_loss_v1) | Bay Jimmy rate 2.19 m/yr | 1,025-1,138 units per pair, 5 pairs | pooled equal-pair MAE 6.30 m (bias +6.30) | persistence 0.26 m (+0.16) | n/a | n/a | n/a | No | GVR "Results" |
| Massachusetts IV-2 | Bay Jimmy rate (not edge_loss_v1) | 4 sites | no edge_loss_v1 number stated | n/a | n/a | n/a | n/a | No | PLAN section 2; GVR |

## 4. Eligible for partial pooling?

Eligibility here means only that data exist that could be used for fitting without touching protected outcomes. It does not mean that fitting is justified. PLAN section 4 concludes that new development "cannot be justified by the available authorised data", and HT is stopped at revision 2.

- **Louisiana (12,696 cells, 3 basins).** Already used for training and for HT Tier 0 shared structure (PLAN section 2; HT section 6). Further pooling across the same three basins would re-select on basins already held out (PLAN section 3, finding 1). Not protected. Eligible only for development.
- **Texas 2012-2016 and 2012-2018.** Eligible for calibration only, as HT Tier 1 already does (HT section 2 and section 6, "Done"). Not eligible as a test or for skill claims: these outcomes were opened in TXY-3.0 and HT Tier 1 skill was -0.007 against no change. The protocol says Tier 1 results may not choose the model (HT section 6, rule 3). A pass on Tier 1 would be a necessary condition only.
- **Texas NAIP after 2018 (Tier 2).** Protected and unspent. Not eligible for any fitting or calibration. HT section 9 decision 5 states that no Texas imagery after 2018 is to be requested or opened until a revision meets the readiness gate, which it does not.
- **Grand Bay (11 units, 10 groups).** Outcomes opened. The GB-1.0 pairs may enter HT only as a site-level prior term (HT section 2), not as cell-level calibration or a test. No post-2020 surveys are documented, so no unopened outcome exists in the sources. Further surveys would be a prospective test of `edge_loss_v1` only (PLAN section 5, condition 4).
- **Guadalete (GV-1.0).** All five pairs are opened. HT excludes GV-1.0 from tests and allows it only as a prior sensitivity site (HT section 2). It has no cell-rate units for `edge_loss_v1` (PLAN section 2: "0 usable cell units"). Not eligible for pooling into a cell-rate model.
- **Massachusetts IV-2.** Excluded from cell-rate models (PLAN section 2). Not eligible.

## 5. Conflicts and gaps in the sources (not reconciled here)

1. **Texas 2012 NAIP provenance.** TXY1 (Image dates) says a 2012 NAIP candidate "is not verified in the reviewed metadata" and "do not infer 2012 ... baseline coverage". DIAG, HT and PLAN use NAIP 2012 as the Texas starting imagery. The TXY-3.0 protocol that resolves this is not in the listed sources.
2. **Texas outcome span.** DIAG gives the 2012-2018 period as 6.5 years; the calendar span is 6 years. The source does not state the acquisition dates.
3. **Texas 2012-2016 MAE.** DIAG quotes 2.243 and a difference of +0.112; BENCH gives 2.242.
4. **Louisiana LOBO benchmark.** Two different stored benchmarks: P2 refit (8,592 cells, MAE 1.330) and ML benchmark (12,696 cells, MAE 1.296). Both are quoted in DIAG or BENCH; they are not the same estimand.
5. **Texas HT skill.** Cross-fitted Tier 1 skill is -0.007 (HT); the in-sample BENCH row is -0.003. The rev. 3 diagnostic uses 265 cells, against 278 elsewhere.
6. **Grand Bay counts.** 136 transects (DIAG) vs 155 used (GBR); 11 sites (GBR) vs 10 site groups (BENCH, LIM).
7. **Grand Bay models.** GB-1.0 scores the Bay Jimmy rate (rule B) in metres, not `edge_loss_v1` in m/yr. Do not compare the GB-1.0 site-balanced MAE (2.42 m) directly with the MPX-1.0 `edge_loss_v1` MAE (0.751 m/yr).
8. **Interval methods.** BENCH intervals (lo95/hi95), DIAG 90% block CIs and LIM 95% group bootstrap CIs are different procedures for the same Texas quantity. Not reconciled.
9. **Texas oiling.** The sources state no oiling term but do not say whether the Texas footprint overlaps the 2014 Kirby incident. The 2012-2018 outcome window spans 2014 (TXY1 gives the incident date).
10. **Louisiana outcome period.** NAIP plan amendment 3 changed the primary period from 2010-2013 to 2010-2015 and excluded 2013 imagery; CARD reports 2010-2015.

## 6. Largest shifts per region (summary)

- **Texas:** (1) outcome distribution, mean -0.94 m/yr with 18.7% zeros vs Louisiana +0.57; (2) exposure-feature rank signal collapses (fetch Spearman -0.02 vs 0.43); (3) imagery and trend window, NAIP 2012-2018 at 16 m and Landsat 5 2001-2010 vs 2010 NAIP at 2 m and 1999-2008; a large vertical-reference offset (about 27 m) also applies.
- **Grand Bay:** (1) measurement method, RTK-GPS scarp-top boundary with 5 m per-survey uncertainty vs NAIP land-fraction cells; (2) observed loss level, mean 2.01 m/yr vs 0.57 (under-prediction, calibration slope 2.3, SD ratio 0.29); (3) sensors and datum, WorldCover 2021 and Landsat 8 inputs on NAD83 UTM 16N, with 48 of 259 points outside the training range.
- **Guadalete:** (1) estimand, polygon-edge displacement over 2-3 years, not a cell land-fraction rate; (2) observed change near zero (median transect displacement 0 m) vs Louisiana +0.57; (3) measurement, map-based boundaries with positional uncertainty unknown for 2008-2019.

## 7. Protected and unspent items (unchanged)

- Texas NAIP after 2018 (Tier 2): protected and unspent (HT section 6; LIM section 4).
- CWV-1.0, EVTHD and Refugio PAH, and GRIIDC data: closed per LIM section 4. These are outside this audit's scope and were not read.

No file was modified and no git state was changed.

## Orchestrator verification (9 December 2026)
Spot-checked against `docs/V6_2_REGIONAL_DIAGNOSTIC.md`: the Texas distribution shift (mean −0.94, 18.7% zeros),
the feature-signal collapse (fetch Spearman −0.02 vs 0.43) and the Grand Bay level shift (2.01 m/yr) are as cited.
**Correction:** the statement in section 5 that Grand Bay has no `edge_loss_v1` number conflicts with DIAG §3, which
reports `edge_loss_v1` on the 11 Grand Bay units (MAE 0.75 vs no change 2.01; mean prediction 1.48). The DIAG figure
stands. **Disposition of WP 6.4-3:** no region offers new data eligible for fitting without touching protected
outcomes; partial pooling is not justified; E-V64-2a candidates failed in Louisiana, so no transfer scoring was run.
Texas Tier 2 needs owner approval (B-03).
