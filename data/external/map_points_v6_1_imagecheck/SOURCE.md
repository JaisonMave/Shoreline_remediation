# Visual image check of the V6.1 external map points

**What this is.** A blind visual check of a stratified random sample of the derived map points around the six external
study locations (`data/external/map_points_v6_1/points_inputs.csv`). It asks one question per point: does the point's
100 m cell sit on a vegetated salt-marsh edge? The answers are compared with the WorldCover-based `marsh_edge` flag
that decides whether the map shows a retreat forecast at that point.

**Who labelled it.** The labels are an **AI visual interpretation by a Claude subagent**, made from image chips on screen.
They are **not** expert review, field verification or a reference dataset. Treat them as a screening check of the
WorldCover proxy, not as ground truth.

## Method (`scripts/build_map_point_image_check.py`)

1. **Sample** (`sample.csv`). Seed 20261208. Per location, up to 7 points with `marsh_edge` True and 3 with `marsh_edge`
   False. That gives 59 points; Wild Harbor has only 6 marsh-edge points. Each point has a random anonymous chip id.
2. **Chips** (`chips.csv`; sheets in `results/map_points_v6_1_imagecheck/sheets/`). Each chip shows the point's 100 m
   cell as a yellow square, with a red crosshair at its centre.
   - US locations (Grand Bay, Wild Harbor, Ram Island): NAIP 1 m true colour, chips 300 m across. The acquisition
     nearest mid-2021 was used (September to November 2021).
   - Spain, France, Korea: Sentinel-2 L2A 10 m true-colour (TCI) asset, from the least-cloudy scene of May to September
     2021 (July to September 2021). These chips are 900 m across, because 300 m is only 30 pixels at 10 m. The width
     was changed after viewing the first sheet, before any label was joined to the flags.
3. **Blind labels** (`labels_input.csv`). Sheets are shown in chip-id order. The labeller did not see the flags or the
   sampling strata. Vocabulary: `marsh_edge`, `marsh_interior`, `open_water`, `tidal_flat_or_beach`, `upland_or_built`,
   `unclear`. Each label has a confidence and a reason.
4. **Join and score** (`labels.csv`, `agreement.json`). The rule was fixed before labelling:
   - the visual marsh-edge call is `label == marsh_edge`;
   - `unclear` chips are excluded;
   - agreement is the share of the remaining chips where the visual call equals the WorldCover flag;
   - the 95% interval uses the Wilson score method.

## Result (55 labelled chips; 4 unclear)

| | Visual: marsh edge | Visual: not marsh edge |
|---|---|---|
| WorldCover `marsh_edge` True | 15 | 23 |
| WorldCover `marsh_edge` False | 1 | 16 |

- **Agreement:** 31/55 = 0.56 (Wilson 95% 0.43 to 0.69).
- **WorldCover marsh-edge points confirmed visually:** 15/38 = 0.39.
- **By location** (share of WorldCover marsh-edge points confirmed):

| Location | Confirmed |
|---|---|
| Grand Bay | 6/7 |
| Wild Harbor | 4/6 |
| Ram Island | 4/7 |
| Guadalete | 1/6 |
| Ile Grande | 0/6 |
| Taean | 0/6 |

- **What the rejected WorldCover marsh-edge points showed instead:**

| Visual label | Points |
|---|---|
| Upland, built, paddy, aquaculture, salt pan or dike | 10 |
| Open water (including freshwater ponds) | 7 |
| Tidal flat, beach or rocky islet | 6 |

**Reading.** At the three US locations (NAIP, 1 m), most WorldCover marsh-edge points sit on visible marsh edges. At
Guadalete, Ile Grande and Taean (Sentinel-2, 10 m), most do not. WorldCover's herbaceous-wetland class there takes in
paddies, salt pans, reclaimed land and dikes. That supports treating forecasts at those three locations with extra
caution. The difference also partly reflects image resolution: 10 m chips are harder to read than 1 m chips.

## Limits

- **Sample size:** about 10 points per location. Intervals are wide; per-location figures are indicative only.
- **Resolution:** chip resolution limits what can be seen, especially at 10 m. There is no field check.
- **Tide stage:** the stage at acquisition is unknown. A high tide can make a marsh edge look like open water, and a
  low tide can make a flat look like marsh or beach.
- **Image dates:** imagery is from 2021, matching WorldCover 2021. It does not test the 2013-2015 or 2020-2022 Landsat
  trend inputs.
- **Labeller:** one labeller and no second opinion; the labels are AI interpretation.

## Licences

- NAIP imagery: USDA Farm Production and Conservation, public domain.
- Sentinel-2 L2A: contains modified Copernicus Sentinel data (2021), under the Copernicus open data licence.
- Both were accessed through Microsoft Planetary Computer.
- The contact sheets in `results/map_points_v6_1_imagecheck/sheets/` are derived from these images.

`SHA256SUMS.txt` lists digests of the files here and of the sheets. The raw chips are in the Git-ignored
`data/raw/map_points_v6_1_imagecheck/`.
