# V6.1 map points: independent habitat and edge check

Built by `scripts/check_map_point_habitat.py` on 2026-12-08. It checks the habitat class (from ESA WorldCover 2021) and
the shoreline-edge placement of the 288 external points in `data/external/map_points_v6_1/points_inputs.csv`. Nothing
here changes a point, an input, a forecast or a grade. This is a data-quality check, not model validation.

## Sources

| Source | Version / years | Resolution | Locations | Access | Licence / terms |
|---|---|---|---|---|---|
| NOAA Coastal Change Analysis Program (C-CAP) land cover | CONUS 2016 (`conus_2016_ccap_landcover_20200311`), the latest C-CAP year on Planetary Computer | 30 m | GB-1.0, Ram Island (B-120), Wild Harbor | Microsoft Planetary Computer STAC `noaa-c-cap`, blob host `ai4edataeuwest.blob.core.windows.net` | US Government work (NOAA Office for Coastal Management); public domain in the US. Cite NOAA C-CAP. |
| JRC Global Surface Water v1.3, occurrence | March 1984 to December 2020 | 30 m (0.00025°) | All six locations | Planetary Computer STAC `jrc-gsw`, same blob host | EC JRC / Google; free use with attribution: Pekel, Cottam, Gorelick & Belward (2016), *Nature* 540, 418-422. |

Not reachable:
- The global tidal-marsh extent map (Worthington et al. 2024) is on `zenodo.org`, which the environment's proxy refused
  (HTTP 403).
- No dedicated saltmarsh layer for France (Ile Grande), Spain (Guadalete) or Korea (Taean) is on an allowed host.
- Those three locations therefore have no independent habitat source (`agreement = no_independent_source`). Only the
  surface-water edge check covers them.

## Method (fixed parameters)

- Each point is the 100 m UTM cell (`ix`, `iy`, `crs`) of `points_inputs.csv`. Both rasters are resampled
  (nearest-neighbour) onto a 10 m grid in that CRS.
- **C-CAP habitat** (`ccap_class`, `ccap_marsh`):
  - Within the 100 m cell, take the majority class of the land pixels. Classes 0 (background), 1 (unclassified),
    21 (open water), 22 and 23 (aquatic beds) are not land.
  - `ccap_marsh` is true when that class is 18, *Estuarine Emergent Wetland*. Palustrine (freshwater) emergent wetland
    is not salt marsh.
  - `ccap_marsh_share` is the share of land pixels in class 18.
- **Surface-water edge** (`gsw_occurrence`, `gsw_water_share`, `gsw_edge`):
  - `gsw_occurrence` is the mean occurrence (%) in the 100 m cell.
  - `gsw_water_share` is the share of pixels with occurrence ≥ 50% in a 200 m box (the cell plus 50 m).
  - `gsw_edge` is true when that share is between 0.10 and 0.90, so the box holds both land and water.
  - It is blank when GSW has no data for most of the box.
- **`agreement`** compares only the habitat:
  - `agree` when WorldCover marsh (`marsh_edge`) equals `ccap_marsh`;
  - `disagree` when they differ;
  - `no_independent_source` where C-CAP does not cover the location.

## Results (`location_summary.csv`)

| Location | Points | WorldCover marsh | Confirmed by C-CAP | C-CAP marsh that WorldCover missed | Habitat agreement | On a GSW edge (all / marsh) |
|---|---|---|---|---|---|---|
| GB-1.0 | 73 | 60 | 59 | 12 | 0.822 | 66 / 54 |
| Ram Island (B-120) | 29 | 11 | 6 | 7 | 0.586 | 28 / 10 |
| Wild Harbor | 26 | 6 | 4 | 3 | 0.808 | 23 / 4 |
| Guadalete (GV-1.0) | 80 | 60 | n/a | n/a | n/a | 52 / 43 |
| Ile Grande (Amoco) | 49 | 29 | n/a | n/a | n/a | 46 / 26 |
| Taean (Hebei) | 31 | 11 | n/a | n/a | n/a | 19 / 8 |

Over the three US locations, 98 of 128 points agree (0.766), and 69 of the 77 WorldCover-marsh points are C-CAP salt
marsh (0.896).

The disagreements run both ways:
- **WorldCover missed marsh** at 22 points (GB 12, Ram Island 7, Wild Harbor 3). C-CAP calls them estuarine emergent
  wetland, but WorldCover gave another class, so the map shows them with no forecast.
- **WorldCover marsh is not C-CAP marsh** at 8 points:
  - Ram Island 5 (4 bare land, 1 unconsolidated shore);
  - Wild Harbor 2 (developed);
  - GB 1 (palustrine emergent).

Across all six locations, 234 of 288 points (0.81) and 145 of 177 WorldCover-marsh points (0.82) sit on a GSW land/water
edge.

## Known problems

- C-CAP 2016 is five years older than WorldCover 2021, and 30 m pixels give only about 11 pixels per 100 m cell. Some
  disagreement is time, resolution or mixed-pixel effect, not error.
- GSW measures open water seen by Landsat. Vegetated intertidal marsh that floods under the canopy is read as land, and
  1984-2020 occurrence mixes past and present shorelines. A point that GSW shows off the edge may still be a fringing
  marsh edge narrower than 30 m.
- No independent habitat source covers Guadalete, Ile Grande or Taean, and their WorldCover habitat is unchecked.
- The check does not change which points get a forecast. Every forecast outside Louisiana stays an extrapolation.
