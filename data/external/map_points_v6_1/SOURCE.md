> **Superseded on the map (2026-12-08).** The comprehensive map now uses the rebuilt inventory in
> `data/external/map_points_v6_1_tm/`, whose marsh points come from the global tidal-marsh map. This WorldCover-only
> build is kept unchanged as the record that `map_points_v6_1_habitat/`, `_naip/` and `_imagecheck/` describe.

# V6.1 comprehensive map: derived shoreline points and forecast inputs around external study locations

- Files: `points_inputs.csv` (288 points: Grand Bay 73, Guadalete 80, Ile Grande 49, Taean 31, Ram Island 29, Wild Harbor 26),
  `landsat_scene_inventory.csv` (316 Landsat 8 scenes considered, 297 used), `SHA256SUMS.txt`.
- Built 8 December 2026 by `python scripts/build_map_points.py` (owner request: points around each study location with
  forecast inputs from global land cover). Raw cache in `data/raw/map_points_v6_1/` (Git-ignored).
- **Derived points, not observations.** A point is a 100 m cell whose 2021 land share is 0.15-0.85 within the location's
  radius (Grand Bay and Guadalete 5 km, Ile Grande 4 km, Ram Island and Wild Harbor 3 km, Taean 10 km), spaced at least
  300 m apart, seeded (20261208). No measurement is read or implied at any point.

## Sources

| Input | Source | Rights as recorded |
| --- | --- | --- |
| Land/water and habitat | ESA WorldCover 10 m 2021 v200, Microsoft Planetary Computer collection `esa-worldcover` | CC BY 4.0 (ESA WorldCover project 2021 / contains modified Copernicus Sentinel data) |
| Edge-loss trend | Landsat 8 Collection 2 Level-2 (SWIR1, QA_PIXEL), Planetary Computer `landsat-c2-l2`; epochs 2013-04..2015-10 and 2020-04..2022-10, April-October, cloud < 30%, at most 30 clearest scenes per epoch | Public domain (USGS) |

## Method

- Land = every WorldCover class except 80 (permanent water); missing tiles are open sea. 8 m class grid on the local UTM
  zone, averaged to a 16 m land fraction.
- Habitat = majority WorldCover class of the land pixels in the cell. Only class 90 (herbaceous wetland) counts as the
  salt-marsh edge the retreat models represent (`marsh_edge`); 177 of 288 points. Other points (grassland 57, tree
  cover 27, bare/sparse 19, cropland 4, built-up 4) get no forecast.
- `water_1km_t0`, `water_250m_t0`, `fetch_mean_m`: `scripts/run_txy_edge_v2.exposure_features` on the 16 m WorldCover map.
- `pre_rate = (land_fraction_A - land_fraction_B) * 100 m / 7 yr`, from the TXY-3.0 endmember procedure (WorldCover
  interior land and water as endmembers; median of scene fractions; at least 5 scenes per pixel; 90% valid pixels per cell).

## Known problems

- The models were fitted on NAIP 2010 (1 m) land maps and a Landsat 5 1999-2008 trend. These inputs come from another
  sensor, resolution and period, so every forecast at these points is an extrapolation.
- WorldCover herbaceous wetland is not the same as ESI 10A salt marsh: freshwater or brackish marsh can be included, and
  European salt marsh classed as grassland is excluded.
- The trend uses WorldCover 2021 interiors as endmembers for the 2014 epoch too; the TXY procedure did the same with 2012.
- Not checked against any field shoreline at these points.
