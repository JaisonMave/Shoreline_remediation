# V7.5-1: spatial units

Branch `model_v6.3`, 9 December 2026. Package V75-1 of `docs/MASTER_PLAN_V6_3_TO_V8.md`.

Rule: each endpoint is assessed on the unit its model was built and validated on. Results are aggregated to coarser units
only with an explicit rule (count or share of cells by status), never by averaging forecasts across statuses, and never
filled where the native unit has no record.

## Units in the repository (counts from the data)

| Unit | Source | Count | Resolution / support | Used by |
| --- | --- | --- | --- | --- |
| NAIP edge cell | `data/demo/p5_sites.csv` | 45,404 cells (12,696 `in_scope`) | 100 m cell (`docs/EXTERNAL_RETREAT_PROTOCOL_V2.md`); NAIP 2010 land/water and Landsat 5 pre-spill trend | `edge_loss_v1` (native), composer, map |
| `cell_2km` block | column of the same table | 1,160 blocks (573 contain in-scope cells; median 17 in-scope cells per block) | about 2 km x 2 km | grouped CV, block residual GP (CLAUDE.md §4), V7.5 aggregation |
| SCAT segment | `segment` column | 1,175 segments | shoreline segment of variable length | oiling class (`max_oiling`, `first_oil`) |
| Basin | `basin` column | 4 (Barataria 16,914; Breton 13,591; Terrebonne 8,733; Birdfoot 6,166 cells) | hydrological basin | leave-one-basin-out validation; reporting |
| DWH soil-PAH station | `results/pah_decline/station_campaign.csv` | 200 stations, 684 station-campaigns | point; 0-2 cm soil | `pah_decline_v1` (native) |
| TXY cell (Texas) | `results/txy_edge_v3/cell_results.csv` | 279 cells | 100 m cell, NAIP 2012 | external test only (protected; no fitting) |
| SCAT beach segment series | `results/v5_beach/` | 1,007 series (FL 499, MS 269, AL 239) | segment | `beach_sand_persistence_v1` baseline |

## Decision

1. **Retreat (edge loss):** the 100 m NAIP cell is the assessment unit. It is the unit the model was fitted and validated
   on (leave-one-basin-out). Single-cell values are noisy (V6.4 retreat benchmark), so maps and summaries aggregate to
   the `cell_2km` block as counts of cells by applicability status. A block-level mean forecast is not reported
   because blocks mix in-scope and out-of-scope cells.
2. **Soil contamination (PAH):** the station is the validated unit. A cell or block may be labelled as lying inside the
   DWH station area, but no PAH value is interpolated between stations. Spatial PAH maps are not produced, because no
   interpolation was validated.
3. **Vegetation:** no spatial unit is validated. `veg_recovery_v1` is experimental and has study-level support only, so
   it is reported per site query and never mapped.
4. **Sand beaches:** the SCAT segment series. The curves are by oiling group, not by place, so they are not mapped either.
5. **Reporting units:** basin, then `cell_2km` block. Transects and polygons were considered and rejected. No validated
   transect dataset exists in the repository, and polygons would imply coverage that the cells do not have.

## Consequences for V7.5

- V7.5-2 batch assessment: per cell, aggregated to basin and block (`results/v7_5_batch/`).
- V7.5-3 monitoring: any satellite product is summarised on the same 100 m cells or 2 km blocks. A product with coarser
  pixels than the unit (for example Landsat 30 m in a 100 m cell: about 11 pixels) must report its pixel count.
- Areas with no cell (most of the world, and Louisiana shoreline outside the mapped edge cells) are shown as not
  covered, never as zero or low risk.
