# MPX-1.0 results: external check of map-point retreat forecasts

Protocol: `docs/MAP_POINT_EXTERNAL_CHECK_PROTOCOL.md`, committed in `5f0cf58` before scoring. SHA-256
`008d64083728e4da94e08f466d7a79ee9bf8b5c500eb956dd8a4aa5783a329ef`, checked by the scorer at start.
Scorer: `validation/map_point_external_check.py` (SHA-256 `18203ade…d63906` at the scoring run).
Outputs: `results/map_point_external_check_v1/`. Software checks: `tests/test_map_point_external_check.py`.

**This is a descriptive external check, not a promotion test.** No registry entry, model state, scope tier or decision
path changed. A pass supports only a *proposed* scope note for the named location, which needs owner sign-off.

## Outcome per location

Rates are in m/yr, and positive means landward retreat. Error = forecast − observed. The intervals are the models' own
90% intervals.

| Location | Units scored | Model | MAE | Median signed error | 90% coverage | MAE − no change (90% CI) | Verdict |
| --- | ---: | --- | ---: | ---: | ---: | --- | --- |
| Grand Bay, MS (GB-1.0) | 11 | no change | 2.009 | −2.043 | – | – | reference |
| | | `edge_loss_v1` | **0.751** | −0.403 | 1.00 (11/11) | −1.258 (−1.507 to −0.994) | **beats no change** |
| | | HT-1.0 rev. 2 (uncalibrated) | **0.843** | −0.591 | 1.00 (11/11) | −1.166 (−1.344 to −0.989) | **beats no change** |
| Guadalete, Spain (GV-1.0) | 0 | all | – | – | – | – | **not assessed**: all 52 eligible units had pre-window inputs below 90% valid (`CELL_VALID_LT_90PCT`); 6 units had < 3 transects |
| Wild Harbor, MA | 0 | all | – | – | – | – | **not assessed**: only 2 salt-marsh transects with 1994 and 2009 shorelines, so no unit reached 3 transects |
| Ram Island, MA (B-120) | 1 | no change | 0.002 | 0.002 | – | – | **not assessed (n < 8)** |
| | | `edge_loss_v1` | 1.459 | 1.459 | 1/1 | +1.457 | not assessed (n < 8) |
| | | HT-1.0 rev. 2 (uncalibrated) | 1.107 | 1.107 | 1/1 | +1.106 | not assessed (n < 8) |
| Ile Grande (Amoco Cadiz), Taean (Hebei Spirit) | – | – | – | – | – | – | **not tested**: no observed edge-position series in the repository |

**Pooled.** It is the equal-weight mean over assessed locations, and Grand Bay is the only assessed location, so the
pooled figures are the Grand Bay figures. It is descriptive only.

## What this does and does not show

- **Grand Bay.** Both models beat no change by the pre-registered rule: at least 10% lower MAE, with the bootstrap 90% CI
  of the difference below 0. They are about 63% and 58% lower.
  - **Weak baseline.** The observed retreat there is large: the unit median is 2.04 m/yr, and no unit gained. "No change" is
    therefore a weak baseline at this location.
  - **Under-prediction.** Both models under-predict: the median signed errors are −0.40 and −0.59 m/yr.
  - **Wide intervals.** The 90% intervals cover all 11 units. Full coverage reflects wide intervals, and HT-1.0's
    uncalibrated interval spans about 6 m/yr; it is not evidence of good calibration.
- **Grand Bay limits.** The result rests on 11 spatially correlated 300 m units in one reserve and one 5-7-year window
  (2013/2015 to 2020). Inputs are 30 m Landsat 5, not the 1 m NAIP `edge_loss_v1` was trained on. It does not establish
  transfer to other Gulf marshes, and it does not validate HT-1.0, which remains a development model, not ready.
- **Elsewhere.** Three of the four tested locations could not be assessed. Nothing here says the models work or fail at
  Guadalete, Wild Harbor or Ram Island. The single Ram Island unit (both models over-predict by more than 1 m/yr) is
  reported for completeness only.

## Attrition

From `results/map_point_external_check_v1/attrition.csv`:

| Location | Transects with both window ends | 300 m units | Excluded | Identical set |
| --- | ---: | ---: | --- | ---: |
| GB-1.0 | 141 | 15 | 4 `FEWER_THAN_3_TRANSECTS` | 11 |
| GV-1.0 | 988 | 58 | 52 `CELL_VALID_LT_90PCT`, 6 `FEWER_THAN_3_TRANSECTS` | 0 |
| Wild Harbor | 2 | 1 | 1 `FEWER_THAN_3_TRANSECTS` | 0 |
| Ram Island | 5 | 1 | – | 1 |

Landsat 5 scenes used (cap 15 per epoch, as in the protocol):

| Location | E1 used | E2 used |
| --- | --- | --- |
| GB | 14/15 | 15/15 |
| GV | 4/15 | 9/15 |
| Ram Island | 15/15 | 14/15 |

The GV E1 scenes mostly failed the endmember step (fewer than 200 clear interior land or water pixels). With 4 usable
scenes, no pixel reached the 5-scene minimum of the `build_map_points` procedure. GV is therefore excluded and was not
moved to a concurrent check; protocol section 4 step 6 allows that only when no usable scene exists at all.

## Deviations and implementation notes

1. **Month filter.** The scene search keeps April-October acquisitions only, as `build_map_points.landsat_epoch` does.
   The protocol's epoch windows are written as April-October spans, and its section 4 adopts that procedure.
2. **No-data share bug, fixed before scoring.** The first input build inverted the 1 km no-data share, which excluded
   every GB and Ram Island unit as `NODATA_1KM_GT_10PCT`. This was an implementation error, not a rule change, and it
   was found before any observed rate or forecast was computed. The code was fixed, and the GB and Ram Island inputs
   were rebuilt with the same scenes. The superseded cache is kept in the Git-ignored
   `data/raw/map_point_external_check_v1/superseded_nodata_bug/`.
3. **Scorer crash on the first call.**
   - **What happened:** the first `score()` call stopped on a dtype mismatch, because MA transect ids are strings.
   - **What had been written:** the GB and GV transect-rate files, but no forecast, error, metric or evaluation record.
     Those files were not viewed.
   - **Fix and rerun:** the id type was fixed and the scorer was run again to completion. That second call is the
     single scored run; there was no rerun after any score was seen.
4. **GB coordinate system.** GB-1.0 anchors are UTM zone 16N eastings and northings. They were read as NAD83 / UTM 16N
   (EPSG:26916) and reprojected to WGS 84 / UTM 16N, which is a shift of under 2 m and does not matter at the 300 m
   unit scale.
5. **Ram Island bootstrap.** With one unit, the bootstrap CI is degenerate, a single value. That location is "not
   assessed" by the n ≥ 8 rule in any case.

## Governance

- **Unchanged:** CWV-1.0 stays NO-GO, and the EVTHD and Refugio PAH tracks stay closed.
- **HT-1.0:** it stays stopped at revision 2. There was no freeze, no Tier 2 spend and no refit; the uncalibrated prior
  was used at every unit.
- **Imagery:** no Texas NAIP after 2018 was requested.
- **Protected paths:** no frozen path was written. `results/grand_bay_gps/` and `results/guadalete_gv/` were read only.
- **Next step, if the owner wishes:** a proposed scope note for Grand Bay, limited to this window and these units.
