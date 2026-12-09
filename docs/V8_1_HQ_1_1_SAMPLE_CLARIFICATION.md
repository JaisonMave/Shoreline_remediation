# HQ-1.1 evaluation sample: how the frozen protocol is applied (V8.1 W81-2)

Written and committed **before** the sample is drawn and before any HQ-1.1 label exists (`results/v6_3_hq11/
protocol_freeze.txt`: `labels_existing_at_freeze none`; no label has been collected since). The frozen protocol
(`docs/V6_3_HQ_1_1_PROTOCOL.md` §3) and annotation guide are unchanged; their hashes are checked by the guard. This note
fixes the details §3 leaves open. It changes no gate, metric or candidate. The one change it makes is a tightening.

| Protocol §3 wording | Applied as | Why |
| --- | --- | --- |
| "Global Tidal Marsh 2020 candidate cells at the six HQ-1.0 locations" | 100 m UTM cells within the location radius of `scripts/build_map_points.py` `LOCATIONS`, passing the map-point edge rule (WorldCover 2021 land share 0.15–0.85) and with **any** Global Tidal Marshes 2020 v2.6 marsh pixel on their WorldCover land (`tm_share_land > 0`) | Same cell population as the map points that C0 and C1 screen, but including cells below the C0 majority threshold, so the sample holds both flagged and unflagged cells and precision is not tested only on flagged cells |
| "plus Louisiana (Barataria)" | Location `LA-BARATARIA`, centre 29.445 N, 89.895 W (Bay Jimmy, northern Barataria Bay), radius 5 km, same rules | Bay Jimmy is the platform's primary demonstration site |
| "and Texas (Galveston, imagery ≤ 2018 only)" | **Texas is not sampled** (tightening, deviation D-HQ11-1) | WorldCover 2021 and Global Tidal Marshes 2020, which define the candidate cells, are post-2018 products. Using them in Texas would read post-2018 land and water state at Galveston, which is part of the unspent Texas hold-out (`docs/autonomous/PROTECTED_ASSETS.md`). Leaving Texas out keeps the hold-out untouched. US precision is then reported without Texas |
| "excluding every 2 km block used in HQ-1.0" | Every block in `results/v6_2_habitat_eval/split.csv` (development, evaluation and guard sets) at its location; block id = `ix // 20` `_` `iy // 20` on the location's UTM 100 m grid (the HQ-1.0 convention, checked against the file) | As written |
| "Target: 400 cells … stratified by location" | 7 locations; 58 cells at the first location in sorted order, 57 at the others (400 in total), drawn uniformly without replacement, seed 20261209. Where a location has fewer eligible cells, all are taken and the shortfall is reported | As written, with seven locations |
| "2 km spatial blocks assigned to development 40%, calibration 20%, evaluation 40%, per location" | Per location, the blocks holding sampled cells are shuffled (seed 20261209) and the first 40% (rounded) go to development, the next 20% to calibration and the rest to evaluation | As written |
| Chips (guide §2: "100 m cell outlined on a 300 m chip, using the imagery date printed on the chip") | US locations: NAIP 1 m, the acquisition nearest mid-2021 (2018–2024), 300 m chip. Other locations: Sentinel-2 L2A true-colour, clearest scene May–September 2021, **900 m** chip with the 100 m cell outlined, because 300 m is only 30 Sentinel-2 pixels (the convention of `scripts/build_map_point_image_check.py`). Image source, date and scene id are printed on the chip. Chips are made for the **evaluation** cells, which need human labels | Matches the HQ-1.0 image-check conventions; the wider S2 chip is recorded as deviation D-HQ11-2 (the guide's 300 m chip cannot be met at 10 m resolution) |
| Blinding | Chip ids are random (`H-001` …, shuffled with seed 20261209). Chips show no location name, coordinates, model output, NWI, C-CAP or OSM. The cell-to-chip key is kept in the sample file, which reviewers do not see in the app | Guide §4 |

After drawing, `results/v8_1_hq11/protocol_freeze.txt` records the SHA-256 of the sample file, the chip manifest and
every chip. The guard checks these hashes at every commit, so the sample cannot change silently.

## Amendment A1 (2026-12-09, before any label, before freezing)

The first draw under the rules above used the map-point radius of each location (3–10 km). Excluding the HQ-1.0
blocks left only 68 drawable cells. Eligible cells per location were: Grand Bay 2, Guadalete 6, Ile Grande 0, Ram Island
3, Wild Harbor 0, Taean 0, and Bay Jimmy 418. HQ-1.0 had sampled points across the whole map-point disc, so its 2 km
blocks cover almost every candidate there. That draw was discarded without being committed or frozen. It holds no
labels and no feature or model output was computed for it. Only the counts above were read.

**Applied instead:** cells within **location radius + 5 km** of the location centre, with all other rules unchanged.
This is inside the WorldCover and tidal-marsh grids already cached for the map points (radius + 11 km). The counts
seen before choosing were:

| Extension | GB | GV | Ile Grande | Ram Island | Wild Harbor | Taean | Bay Jimmy | Drawable of 400 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| + 0 km | 2 | 6 | 0 | 3 | 0 | 0 | 418 | 68 |
| + 5 km | 719 | 607 | 60 | 153 | 393 | 69 | 2,080 | 399–400 |
| + 10 km | 488 | 796 | 56 | 263 | 295 | 64 | 2,781 | 398 |

The smallest extension that makes every location drawable was chosen. The + 10 km counts are lower at some locations
because cells near the grid border have incomplete land-fraction support.

The change is a feasibility parameter (sampling area). It does not change any gate, metric, candidate, label definition
or split rule. Cells drawn in the wider area lie up to 5 km beyond the map-point discs, so HQ-1.1 precision describes
tidal-marsh edge cells in the wider surroundings of each location.

## Amendment A2 (2026-12-09, before any label, before freezing): correction of the A1 count table

The + 5 km and + 10 km counts in the A1 table are **wrong**. The pre-check widened the location radius, which also
changes the raster grid, but reused WorldCover rasters cached for the original grid, so the two were misaligned. The draw
script widens only the cell search radius and keeps the cached grid (radius + 11 km), which is correct. Recomputed with
the draw script's own code, as eligible cells after excluding HQ-1.0 blocks (all candidates in brackets):

| Extension | GB | GV | Ile Grande | Ram Island | Wild Harbor | Taean | Bay Jimmy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| + 0 km | 2 (710) | 6 (187) | 0 (52) | 3 (58) | 0 (46) | 0 (35) | 418 (418) |
| + 5 km | 265 (1,096) | 156 (340) | 0 (52) | 250 (328) | 147 (227) | 49 (84) | 3,290 (3,290) |
| + 10 km | 720 (1,551) | 515 (699) | 8 (60) | 376 (454) | 693 (773) | 128 (163) | 8,276 (8,276) |

The A1 statement that "+ 5 km makes every location drawable" is therefore false. Ile Grande has almost no Global Tidal
Marshes 2020 edge cells outside the HQ-1.0 blocks at any extension tested. **Decision:** keep + 5 km, the rule committed
before the draw, rather than choose again after seeing counts. Shortfalls are reported, not filled from other locations.

**Drawn sample (frozen below):** 335 cells, not 400. Ile Grande 0 and Taean 49; the other five locations 57–58 each.
Sets: development 170, calibration 73, evaluation 92. No cell is drawn twice and none lies in any HQ-1.0 block.

**Consequence for the evaluation.** With 92 evaluation cells, gate G1's Wilson lower bound (≥ 0.70, or ≥ 0.80 for
"demonstrated") can only be met with high precision on a reasonable number of positive calls. Imprecise results are
reported as such; the gates are not changed. Ile Grande (France) contributes no cell, so non-US precision rests on
Guadalete (Spain) and Taean (Korea). A later top-up draw would need its own pre-registered note.
