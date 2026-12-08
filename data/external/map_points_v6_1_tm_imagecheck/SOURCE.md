# Visual image check of the rebuilt (tidal-marsh) V6.1 external map points

**What this is.** A blind visual check of a stratified random sample of the rebuilt map points around the six external
study locations (`data/external/map_points_v6_1_tm/points_inputs.csv`). In this inventory a point is marsh when the
Global tidal marshes 2020 map covers at least half of its cell's land pixels. The check asks one question per point:
does the point's 100 m cell sit on a vegetated salt-marsh edge? Each answer is compared with the inventory's
`marsh_edge` flag, which decides whether the map shows a retreat forecast at that point.

It repeats, for the rebuilt inventory, the check made of the first (WorldCover-only) build in
`data/external/map_points_v6_1_imagecheck/`, which is kept unchanged as the record.

**Who labelled it.** The labels are an **AI visual interpretation by a fresh Claude subagent**. It had no conversation
context and was allowed to look only at the five contact sheets. It did not see the flags, the sampling strata, the
tidal-marsh map or the earlier labels. This is **not** expert review, field verification or a reference dataset. Treat
the result as a screening check of the inventory, not as ground truth.

## Method (`scripts/build_map_point_image_check.py --inventory tidal_marsh`)

1. **Sample** (`sample.csv`). Seed 20261208. Per location, 7 points with `marsh_edge` True and 3 with `marsh_edge`
   False, giving 60 points. Each point gets a random anonymous chip id, C01 to C60.
2. **Chips** (`chips.csv`; sheets in `results/map_points_v6_1_tm_imagecheck/sheets/`). Each chip shows the point's 100 m
   cell as a yellow square, with a red crosshair at its centre. The method is the same as for the first build.
   - **US locations, NAIP 1 m true colour, chips 300 m across:**
     - Grand Bay: 2021-11-13.
     - Wild Harbor and Ram Island: 2021-09-04.
   - **Spain, France and Korea, Sentinel-2 L2A 10 m true-colour (TCI) asset, chips 900 m across:**
     - Guadalete: 2021-09-18.
     - Ile Grande: 2021-07-18.
     - Taean: 2021-08-15.
3. **Blind labels** (`labels_input.csv`). The vocabulary is `marsh_edge`, `marsh_interior`, `open_water`,
   `tidal_flat_or_beach`, `upland_or_built` and `unclear`. Each label carries a confidence and a reason.
4. **Join and score** (`labels.csv`, `agreement.json`). The rule is unchanged from the first build and was fixed before
   labelling:
   - the visual marsh-edge call is `label == marsh_edge`;
   - `unclear` chips are excluded;
   - agreement is the share of the remaining chips where the visual call equals the inventory flag;
   - the 95% interval uses the Wilson score method.

   In `agreement.json`, the keys that begin `wc_edge` keep the first build's names but refer to the inventory flag.

## Result (54 labelled chips; 6 unclear, all at Guadalete and Ile Grande)

| | Visual: marsh edge | Visual: not marsh edge |
|---|---|---|
| Inventory `marsh_edge` True | 14 | 25 |
| Inventory `marsh_edge` False | 4 | 11 |

- **Agreement:** 25/54 = 0.46 (Wilson 95% 0.34 to 0.59). The first build had 31/55 = 0.56.
- **Inventory marsh-edge points confirmed visually:** 14/39 = 0.36. The first build had 15/38 = 0.39.

**By location** (inventory marsh-edge points confirmed, with unclear chips excluded):

| Location | Rebuilt (tidal-marsh map) | First build (WorldCover) |
|---|---|---|
| Grand Bay | 7/7 | 6/7 |
| Wild Harbor | 3/7 | 4/6 |
| Ram Island | 2/7 | 4/7 |
| Guadalete | 2/6 | 1/6 |
| Ile Grande | 0/5 | 0/6 |
| Taean | 0/7 | 0/6 |

**What the rejected inventory marsh-edge points showed instead** (25 points):

| Visual label | Points |
|---|---|
| Upland or built, including aquaculture ponds, dikes and fields | 14 |
| Open water | 10 |
| Tidal flat or beach | 1 |

**Reading.** Rebuilding the points from the tidal-marsh map did not make them look more like marsh edges in this check.
Grand Bay stays confirmed. Elsewhere confirmation stays low, and at the two Massachusetts sites it is lower than for
the first build. The two samples are different random draws of about 7 marsh-edge points per location, so the
per-location differences are within sampling noise.

At Taean, all seven tidal-marsh points (the whole inventory there) were labelled upland or built land on 10 m imagery.
Five reasons name aquaculture ponds or dikes. Either the 2020 map's marsh class takes in reclaimed land there, or 10 m chips cannot show the
difference; this check cannot tell which.

## Limits

- **Sample size:** 10 points per location, with wide intervals. Per-location figures are indicative only.
- **Resolution:**
  - Chip resolution limits what can be seen. Most low-confidence and unclear labels are on 10 m Sentinel-2 chips.
  - There is no field check.
- **Tide stage:** the stage at acquisition is unknown. A high tide can make a marsh edge look like open water.
- **Image dates:** the imagery is from 2021. The tidal-marsh map is for 2020 and WorldCover for 2021.
- **Labeller:**
  - There was one labeller and no second opinion; the labels are AI interpretation.
  - The labeller of the first build was a different subagent, so the comparison between the two builds also mixes
    two labellers.

## Licences

- NAIP imagery: USDA Farm Production and Conservation, public domain.
- Sentinel-2 L2A: contains modified Copernicus Sentinel data (2021), under the Copernicus open data licence.
- Both were accessed through Microsoft Planetary Computer.
- The contact sheets in `results/map_points_v6_1_tm_imagecheck/sheets/` are derived from these images.
