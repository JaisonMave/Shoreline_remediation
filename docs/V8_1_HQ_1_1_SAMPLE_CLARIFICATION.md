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
