# V6.2 audit of the experimental PAH model `pah_hgbr_l1_mono_v1`

Session 3, Task E, 2026-12-09. Read-only audit. Nothing was refitted, tuned, retrained or re-scored; no registry, card or
decision-path change. Numbers are read from the files cited. No external catalogue or web page was consulted (see section 4).

## 1. Frozen specification

Source: `models/pah_hgbr_l1_mono_v1.json` (card, built 2026-12-04), registry entry in `models/registry.json` (lines ~305-359),
code `validation/v6_1_refinement_experiments.py` (`ClassBiasCentered`, ~lines 562-600) and
`validation/ml_pah_hybrid_benchmark.py` (features, small-n settings).

| Item | Value |
| --- | --- |
| Status | `experimental`; `decision_path: false`; `scenario_studio: false`; no adapter |
| Benchmark arm | `HGBR_L1_Mono_ClassMean` |
| Target | ln(PAH_sum(t) / PAH_sum(t0)), 0-2 cm soil, station x campaign cells; t0 = station's first positive campaign (dimensionless log-ratio) |
| Base learner | sklearn `HistGradientBoostingRegressor`, loss `absolute_error` (L1) |
| Hyperparameters | max_depth 2, min_samples_leaf 10, l2 1.0, learning_rate 0.05, max_iter 200 (declared "ASSUMED small-n settings", not re-tuned) |
| Features (8) | elapsed, t0, ln_pah0, est_share0, d_scat_m, oil_ord, **lat, lon** |
| Monotone constraint | elapsed: -1 (non-increasing). No other feature constrained |
| Class-mean component | `ClassBiasCentered(stat='mean', class_col='oil_class')`: offset[class] = station-weighted mean of inner out-of-fold (base - observed) per oiling class, from inner station GroupKFold(4) on training rows; prediction = base - offset; unseen class uses pooled offset |
| Intervals | whole-station cross-conformal 90%, whole wrapper refitted in each nested fold |
| Training data | DIVER Deepwater Horizon (DWH) marsh soil PAH: 61 core stations / 130 cells (36 heavy, 25 moderate; all Louisiana); extended diagnostic 85 stations / 188 cells (adds light) |
| Version | v1; plan `docs/V6_1_REFINEMENT_PROTOCOL.md` (portable-text-v1 sha256 0a4e780e...335ee per `results/v6_1_refinements/summary.txt`) |
| Fitted artefact | **None exists.** The card is a description plus metrics; no pickled or serialised model is stored in `models/`. Predictions exist only inside outer-CV runs. "Frozen" therefore applies to the specification, not to a deployable weight file |

Digests (sha256, raw bytes, computed 2026-12-09):
- `models/pah_hgbr_l1_mono_v1.json`: `0bb33bae13d7abbc1fc06e7a6986d5294320933f99f72deba9744ea753f633d1`
- `models/pah_decline_v1.json` (comparison model, validated, different): `b77390b494258f33987814454470b50b8151cf7f0d94596e270f7db3cf4fa131`
- Fitted artefact: none.

Related but different: `pah_decline_v1` (validated within DWH only) is a class-rate Tobit decline; `pah_hgbr_l1_mono_v1` is a separate
research benchmark and is not used by `run_decision()`.

## 2. Where the 10.5% comes from

- Derived figure: (0.7635194 - 0.6834190) / 0.7635194 = **10.49%**, the `improvement_pct` rule in
  `src/shoreline_remediation/model_scorecard.py` (`improvement_pct`, line ~71; `_pah_hgbr`, lines 352-385). The percentage itself is not stored in
  any results file; it is computed for display from the card's `core_metrics`.
- Metric: **station-weighted MAE of the ln relative PAH sum** (mean over stations of each station's mean absolute cell error; F5 convention). Log units, not
  linear concentration. Cell-level MAE (unweighted) is 0.6498 in `exp_c_pah_class_bias_leaderboard.csv`.
- Comparator: `B_emp_fold`, the empirical class-rate decline curve (`validation.pah_decline.fit_m1`) refitted inside each outer fold, MAE 0.7635. Other
  reference rows (core): M0 no-change 0.8809; P_v3c process model 0.7925.
- Hold-out design: **whole-station 5-fold** (`process_uncertainty.station_folds`, seed 20261114; `validation/f5_process_v3.py` line 12/180), about 12 stations per fold. Not spatial-basin, not temporal, not
  spill-level. All stations are in Louisiana DWH marsh.
- Independent units: **61 stations** (130 cells; cells within a station are correlated). Folds: 5. Spills: 1. Sites/basins: not used as a grouping unit.
- Interval of the improvement: paired station bootstrap 90% on the MAE difference, -0.0801 (-0.1468, -0.0143), i.e. an improvement of about 1.9% to 19.2% of the baseline MAE
  (scorecard rescaling; my arithmetic). Lower end is close to zero. Model better in 5/5 folds. Extended diagnostic: -0.0708 (-0.1420, -0.0025), 4/5 folds.
- Leakage inside folds: the protocol and the anti-leakage test (`tests/test_v6_1_refinements.py`, per card) show base fit, class offsets, inner OOF residuals and conformal offsets
  use outer-training rows only; reproduction checks (30) matched Session 6 rows to 1e-6. I did not rerun them. No fold-level leakage was found in the specification.
  **Design-level selection is not leak-free:**
  1. 19 models were scored on the same 61 stations in Session 6 (`results/ml_benchmarks/pah_hybrid_leaderboard.csv`); HGBR_L1_Mono ranked first but failed the heavy-bias gate (-0.100).
  2. The class-mean centring was proposed after seeing that failure and tested on the same stations (card `limits`: "partly in-sample with respect to model design"). Experiment C then compared 8 arms; the ClassMedian arm did not pass.
  3. Uncentred HGBR_L1_Mono has lower MAE (0.6759) than the ClassMean arm (0.6834); the centring was adopted to pass the bias gate, not to improve MAE. The 10.5% is therefore for a post-hoc-chosen arm with no multiplicity correction.
- Is it internal? Yes: entirely within DWH DIVER Louisiana marsh data, the same 61 stations that informed the design, against a baseline fit on the same pool.

What it shows: on these 61 stations, with whole stations withheld, this boosted model predicted the log decline with about 10% lower station-weighted MAE than a refitted class-rate curve, with a bootstrap interval excluding zero, and
interval coverage near nominal (heavy 0.945, moderate 0.912) after gates a-d.
What it does not show: skill at new spills, regions, basins, time periods beyond the data, depths other than 0-2 cm, other oil types, or treated sites; calibrated probability of a given improvement;
any effect of remediation (no treatment variable); degradation (the target is the PAH sum, including physical loss). Software gate passage is not validation.
Further context: the leave-one-state diagnostic (`results/ml_benchmarks/pah_loso_state_diagnostic.csv`, uncentred HGBR_L1_Mono, 196 stations) pooled MAE 0.6277 vs B_emp_fold 0.6229 (diff +0.0049), so no gain was seen across states for the uncentred arm; the ClassMean arm was not run there ("not assessed").

## 3. Risks

1. **lat/lon features.** Coordinates in a boosted-tree model allow region-specific memorisation. Under CLAUDE.md they are within-region interpolation only, and whole-station folds do not test transfer
   between locations (neighbouring stations sit in the training folds). The card's `limits` still do not state this (V6_2_BASELINE_AUDIT finding F8, medium). No ablation without lat/lon was found in the files read ("not assessed").
2. **Class-mean leakage / fragility.** Fold-level leakage not found. But offsets rest on 17-32 stations per class; the moderate offset ranges from -0.114 to +0.232 across folds (`exp_c_class_offsets.csv`), a sign change. Offsets are
   effectively a data-derived correction tuned to pass a bias gate. Oil class comes from SCAT (needed at prediction time) and `unseen class` falls back to a pooled offset not tested here.
3. **Monotone constraint.** Justified physically (PAH sum should not rise with elapsed time under natural attenuation) and prevents non-physical extrapolation, but it constrains only `elapsed`; rises seen in re-sampling or re-oiling are forced to non-increasing. It is not evidence of mechanism.
4. **Extrapolation limits.** Geography: Louisiana only (core). Period: campaigns about 1-3.6 years after the spill (spring 2011 to fall 2013); tree models are flat outside this range. Depth: 0-2 cm only. Oil: DWH Macondo only. Oiling: heavy and moderate (light diagnostic).
   Needs SCAT class and distance to SCAT zone, est_share0, a first-campaign anchor; none exist for most other spills (see EVTHD/Refugio qualification records).
5. **Statistical.** 61 stations, 5 folds, one spill; interval lower bound near zero; baseline is itself fitted on the same pool; multiple arms tried (above).
6. **Governance.** Scorecard text should keep "same stations it was developed on". Do not state "10.5% improvement" without these qualifiers.

## 4. Metadata-only scan of independent PAH datasets

Method: repository records only (`data/external/*/SOURCE.md` and Phase 1 notes, `docs/EVTHD_PAH_QUALIFICATION.md`, `results/refugio_qualification/summary.txt`, `results/external_chem_v1/v2`
qualification notes, `reports/EXTERNAL_OPEN_DATA_VALIDATION_INDEX.md`). **I did not visit any web catalogue** and read no outcome file; this avoids the V3 GRIIDC outcome-exposure lesson. Anything not already
recorded in the repo is "unverified". I did not open `results/external_chem_v3/evthd_results.json`.

| Candidate | Status | Compatibility / independence / access (from repo records) |
| --- | --- | --- |
| Exxon Valdez EVTHD (`data/external/evthd_goa`) | **Closed** | Qualification (25 Nov 2026): 0 eligible stations. No dry basis stated, no salt-marsh habitat in the DWH time window, no SCAT class, no persistent station id, 42 of 58 DWH compounds have a name counterpart (16 absent). Closed for fitting, scoring, promotion and validation claims; CHEM-3.0 single-station owner check is descriptive only (one scoreable station pair) |
| Refugio (DIVER NRDA) | **Closed** | 0 eligible stations: no salt-marsh soil, no SCAT class, no station with two in-support sediment visits; Tobit step not replayable |
| GRIIDC `Y1.x114.000:0003` (Anderson, Weeks Bay AL mesocosm PAH) | **Held** | Mesocosm, not field; 2 and 10 weeks only; archive checksum mismatch (V2); licence text inconsistent; GRIIDC aggregate PAH range was seen via web search before the V3 freeze, so it cannot be blind |
| DIVER Piles Creek Sediment Chemistry 2010 (DWH, NRDA) | **Quarantined** | Same spill (not independent of DWH-trained model); depth 0 to 10-20 cm, not 0-2 cm; outcome-bearing field returned in a V1 query. Not scored |
| EVOS 2015 lingering-oil survey and 2015-2025 synthesis (Gulf Watch Alaska) | Candidate, not admitted | Prince William Sound gravel/cobble beaches, pit sampling, MDL-filtered composition; marsh soil and repeat first-campaign anchor not shown; licence not stated; synthesis is draft. Compatibility with the 58-compound sum: unverified |
| EVOS bioremediation pilot (df35f.14.20) | Not obtained | Data tables returned HTTP 401; field trial on gravel beaches. Treated sites, not natural decline |
| Wakashio 2021 (Mendeley 3g4vxvn95f) | Not usable | 5 sites, one sampling date; no decline series; files not retrievable |
| Chandeleur Islands oil residue (GRIIDC R4.x262.000:0042) | Not usable | Categorical results; no concentrations in the CSV; DWH region (not independent spill) |
| Huettel 2018 (Pensacola/St George, GRIIDC R5.x278) | Not suitable | DWH beach sand, buried oil; not marsh soil; same spill |
| Bouchard 120, TROPICS 40 | Not suitable | PDF reports; Bouchard is shoreline oiling extent; TROPICS has 3 experimental mangrove sites |
| EDI FOReSt (edi.2258.1, freshwater) | Unverified | Freshwater enclosure study; package metadata not accessible (human verification page) |
| IBAMA Brazil 2019 | Unverified / not qualified | No file-level schema or licence verified; not a PAH decline series from the records |
| Other spill monitoring series (e.g. NOAA NCEI/DIVER holdings, non-DWH marsh spills, later DWH resampling) | **Unverified** | Not recorded in the repo; not searched here. A later DWH resampling (after 2013) would be a "prospective hold-out" only if collected after 2026-12-04 registration, per the card's own gate; older later-year DWH data would be same-spill and partly temporal, not independent-spill |

No candidate is verified as compatible and independent from repo records alone. Common blockers: matrix (marsh soil 0-2 cm, dry basis), analyte panel (58-compound sum vs total PAH 43/50 or subsets), SCAT-like oiling class, non-detect
handling, first-campaign anchor at 1-3 years, depth interval, station identity.

Protocol needs for any future independent test: freeze the protocol and hash it before opening any outcome; metadata-only qualification with scripts that cannot read outcome columns; fix analyte panel mapping and
unit/basis rules in advance; state estimand (ln relative PAH sum, anchor definition); apply the frozen specification unchanged (including the lat/lon question, decided before scoring, e.g. a prespecified no-coordinate variant);
compare against B_emp_fold and M0 persistence; whole-station or whole-site units, minimum stations (EVTHD precedent used 10) with a power statement; bias and coverage gates as in the card; avoid web searches about
candidate results until after the freeze; require licence clearance.

## 5. Recommendation

- Status stays **experimental**. No promotion. Gate `independent-spill-or-prospective-holdout` remains not passed.
- The same 61 stations are spent for V6.1-C (V6_2_BASELINE_AUDIT); retesting there needs a multiplicity correction or is descriptive.
- Suggested wording fix (owner decision; no change made here): add to card `limits` and the scorecard that lat/lon are features and the model is within-region only; always pair "10.5%" with
  "internal, 61 stations, one spill, post-hoc arm, interval 1.9-19.2%".

Owner decisions needed:
1. Approve wording changes to the card/scorecard (lat/lon within-region, post-hoc selection, 10.5% qualifier).
2. Whether to commission a prespecified no-lat/lon variant as a frozen-protocol test (not run here).
3. Which independent route to pursue: custodian request for EVOS/other marsh soil data, or a prospective DWH-area resample after registration.
4. Whether any web catalogue metadata scan (metadata fields only) is authorised, and who runs it.
5. Whether GRIIDC and Piles Creek stay held/quarantined permanently for this model.
6. Whether the unseen-class pooled offset and the state-level behaviour of the ClassMean arm should be examined in a new protocol.
