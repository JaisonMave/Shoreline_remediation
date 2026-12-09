# R4 blind visual check (AI image interpretation)

**Status:** the labels are an AI interpretation of aerial imagery (Claude), not expert ground truth or field data.
The labeller was blind to all other references and classifications (inventory flags, earlier image-check labels,
habitat-evaluation outputs); only point id, location id, lat/lon, crs and cell indices were read from the inventory.

## Method
- 46 points (100 m x 100 m UTM cells, centre = lat/lon). Chips built by `scripts/build_r4_visual_check_v6_2.py`,
  reusing the helpers of `scripts/build_map_point_image_check.py`.
- Imagery: USDA NAIP 1 m via Planetary Computer, acquisition nearest mid-2021. Chip 300 m across (shown at 480 px),
  100 m cell outlined in yellow, red crosshair at the centre.
- Chips shuffled with seed 20261209 and given neutral ids R4-001..R4-046; labelled in that order from 2x2 contact sheets.
  Chips and `chips_map.csv` are in `data/raw/v6_2_habitat_reference/r4_chips/` (git-ignored).
- One label per centre cell, with confidence and a short visual reason. No chip was judged `unclear`.
  Glint, turbid water and tidal state make some water vs marsh-edge calls medium confidence.

## Label definitions
- marsh_edge: vegetated tidal/salt marsh meets open water or tidal channel/creek/pond inside the cell
- marsh_interior: marsh fills the cell with no water edge
- open_water: cell (almost) entirely water
- upland_or_built: trees, lawn, fields, roads, buildings, docks, dikes dominate the marsh-water contact or cell
- flat_or_beach: bare sand/mud/beach is the shoreline, no marsh vegetation at the water
- unclear: cannot be judged

## Imagery dates (NAIP 1 m)
| location_id | image_date | n |
|---|---|---|
| GB-1.0 | 2021-11-13 | 21 |
| GB-1.0 | 2021-11-14 | 14 |
| INTL-B120-RAMISLAND | 2021-09-04 | 9 |
| INTL-FLORIDA-WILDHARBOR | 2021-09-04 | 2 |

## Counts by label and location
| location_id | flat_or_beach | marsh_edge | open_water | upland_or_built |
|---|---|---|---|---|
| GB-1.0 | 1 | 26 | 7 | 1 |
| INTL-B120-RAMISLAND | 3 | 0 | 3 | 3 |
| INTL-FLORIDA-WILDHARBOR | 0 | 1 | 0 | 1 |
| ALL | 4 | 27 | 10 | 5 |

Output: `visual_check_r4.csv` (point_id, chip_id, location_id, image_source, image_date, label, confidence, reason).
