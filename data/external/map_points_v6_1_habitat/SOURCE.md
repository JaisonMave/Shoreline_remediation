# V6.1 map points: independent habitat and edge check

Built by `scripts/check_map_point_habitat.py` on 2026-12-08. It checks the habitat class (from ESA WorldCover 2021) and
the shoreline-edge placement of the 288 external points in `data/external/map_points_v6_1/points_inputs.csv`. Nothing
here changes a point, an input, a forecast or a grade. This is a data-quality check, not model validation.

## Sources

| Source | Version / years | Resolution | Locations | Access | Licence / terms |
|---|---|---|---|---|---|
| NOAA Coastal Change Analysis Program (C-CAP) land cover | CONUS 2016 (`conus_2016_ccap_landcover_20200311`), the latest C-CAP year on Planetary Computer | 30 m | GB-1.0, Ram Island (B-120), Wild Harbor | Microsoft Planetary Computer STAC `noaa-c-cap`, blob host `ai4edataeuwest.blob.core.windows.net` | US Government work (NOAA Office for Coastal Management); public domain in the US. Cite NOAA C-CAP. |
| Global tidal marshes 2020 (Worthington et al. 2024) | v2.6, 2020; Zenodo record 8420753 (doi:10.5281/zenodo.8420753), archive `tidal_marsh_v2_6.zip` MD5 `1bab179f7506b3525d2e9a2c28e27001` | 10 m (0.0000898°), 10° tiles, 1 = tidal marsh, 0 = anything else or not mapped | All six locations | `zenodo.org` (allowed by the owner on 2026-12-08) | CC BY 4.0. Cite: Worthington, T. A., Spalding, M., Landis, E., Maxwell, T. L., Navarro, A., Smart, L. S. & Murray, N. J., *Global tidal marshes 2020 dataset* v2.6, Zenodo, doi:10.5281/zenodo.8420753; method preprint doi:10.1101/2023.05.26.542433. |
| JRC Global Surface Water v1.3, occurrence | March 1984 to December 2020 | 30 m (0.00025°) | All six locations | Planetary Computer STAC `jrc-gsw`, same blob host | EC JRC / Google; free use with attribution: Pekel, Cottam, Gorelick & Belward (2016), *Nature* 540, 418-422. |

History: the first build (commit `bc785ea`) could not reach `zenodo.org` (HTTP 403), so France, Spain and Korea had no
independent habitat source. The owner allowed the host on 2026-12-08 and the tidal-marsh map was added. The C-CAP and
GSW columns of that first build are unchanged (checked column by column); only the `tm_*` columns and the notes are new.
No national saltmarsh inventory for France, Spain or Korea was used.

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
- **Tidal-marsh habitat** (`tm_marsh_share`, `tm_marsh`, `tm_agreement`), declared before any tidal-marsh value was
  looked at:
  - Land pixels are those of the 10 m grid with GSW occurrence < 50% inside the 100 m cell.
  - `tm_marsh_share` is the share of those land pixels that the map calls tidal marsh; `tm_marsh` is true when it is at
    least 0.5. This is the same majority-of-land rule as C-CAP. With no land pixel, the share is blank and `tm_marsh`
    is false.
  - `tm_agreement` is `agree` when WorldCover marsh equals `tm_marsh`, else `disagree`, at every location.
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

**Global tidal-marsh map** (all six locations):

| Location | WorldCover marsh | Confirmed by the tidal-marsh map | Tidal marsh that WorldCover missed | Agreement |
|---|---|---|---|---|
| GB-1.0 | 60 | 46 | 4 | 0.753 |
| Ram Island (B-120) | 11 | 9 | 7 | 0.690 |
| Wild Harbor | 6 | 4 | 3 | 0.808 |
| Guadalete (GV-1.0) | 60 | 12 | 0 | 0.400 |
| Ile Grande (Amoco) | 29 | 12 | 0 | 0.653 |
| Taean (Hebei) | 11 | 1 | 0 | 0.677 |

Outside the US, the tidal-marsh map confirms only 25 of 100 WorldCover-marsh points (Guadalete 12/60, Ile Grande 12/29,
Taean 1/11). That agrees with the blind visual check (1 of 18 sampled points). At the US locations it confirms 59 of 77.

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
- The tidal-marsh map is a separate random-forest classification of 2020 Earth-observation data, with its own reference
  set (overall accuracy 0.852, as published). It is independent of the WorldCover labels used here, but whether any
  WorldCover layer was among its covariates was not checked. Its 0 value also covers areas outside its coastal mapping
  mask, so "not tidal marsh" can mean "not mapped".
- The tidal-marsh map is 2020; WorldCover is 2021.
