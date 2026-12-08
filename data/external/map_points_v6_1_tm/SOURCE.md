# V6.1 map points, rebuilt with the global tidal-marsh map (the inventory the comprehensive map uses)

Built on 2026-12-08 at the owner's request by `python scripts/build_map_points.py --habitat tidal_marsh` (one location
per process, then `--merge-only`). It replaces the first, WorldCover-only build (`data/external/map_points_v6_1/`) on the
map. That build is kept unchanged as the record its habitat checks describe.

## What changed and what did not

- **Marsh points:** a 100 m edge cell is a marsh point when the *Global tidal marshes 2020* v2.6 map (Worthington et al.,
  Zenodo 8420753, CC BY 4.0, 10 m) covers at least half of the cell's WorldCover land pixels (`tm_share_land >= 0.5`).
  This is the majority-of-land rule of the habitat check. Marsh points have `habitat = tidal marsh`.
- **Unchanged:**
  - WorldCover 2021 still defines land and water, and the edge cells (land share 0.15-0.85).
  - Exposure inputs come from the same functions: water within 1 km and 250 m, and 16-direction fetch.
  - The Landsat 8 trend uses the same 2013-2015 and 2020-2022 epochs, with the same endmember procedure.
  - Caps (60 marsh, 20 other per location), the 300 m spacing and the seed (20261208) are the same.
- **Other points:** non-marsh points keep their majority WorldCover class as the habitat, and get no forecast.

## Result

| Location | Points | Marsh points | Marsh points that are WorldCover class 90 | Same cells as the first build |
|---|---|---|---|---|
| Grand Bay (GB-1.0) | 80 | 60 | 58 | 6 |
| Guadalete (GV-1.0) | 59 | 39 | 37 | 7 |
| Ram Island (B-120) | 29 | 16 | 8 | 10 |
| Wild Harbor | 31 | 11 | 3 | 7 |
| Ile Grande (Amoco) | 33 | 13 | 13 | 10 |
| Taean (Hebei) | 27 | 7 | 2 | 1 |
| **Total** | **259** | **146** | 121 | 41 |

All 146 marsh points have valid inputs. Every forecast made from them is an extrapolation, as before: the inputs are not
the NAIP 2010 / Landsat 5 inputs the models were fitted on.

The first build had 288 points, 177 of them marsh. The rebuild has fewer marsh points where the tidal-marsh map finds
little marsh: Guadalete, Ile Grande and Taean. It has more in Massachusetts, where WorldCover missed marsh.

## Checks of this inventory

- `data/external/map_points_v6_1_tm_habitat/`: NOAA C-CAP 2016 at the US locations, and JRC surface-water edge.
- `data/external/map_points_v6_1_tm_naip/`: a second 1 m NAIP trend at the US locations.
- `data/external/map_points_v6_1_tm_imagecheck/`: a new blind visual check.

The tidal-marsh map defines the marsh points here, so it is not an independent check of them.

## Licences

- Global tidal marshes 2020: CC BY 4.0. Worthington, Spalding, Landis, Maxwell, Navarro, Smart & Murray,
  doi:10.5281/zenodo.8420753.
- ESA WorldCover 2021: CC BY 4.0 (© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021)
  processed by ESA WorldCover consortium).
- Landsat: public domain (USGS).

## Known problems

- The tidal-marsh map's 0 means "not tidal marsh or not mapped".
- Its land rule here uses WorldCover land. The habitat check uses JRC surface-water land, so the check's tidal-marsh
  share differs slightly: e.g. it confirms 4 of the 7 Taean marsh points.
- The Landsat trend input is uncertain by about ±1 m/yr; see the NAIP comparison.
