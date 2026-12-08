# Habitat and edge check of the rebuilt inventory

Built by `python scripts/check_map_point_habitat.py --inventory tidal_marsh`, with the same sources, rules and
parameters as `data/external/map_points_v6_1_habitat/` (see its SOURCE.md): NOAA C-CAP 2016 (US locations), JRC Global
Surface Water 1984-2020, and Global tidal marshes 2020 v2.6.

Columns:
- `inventory_marsh` is the rebuilt inventory's marsh flag (from the tidal-marsh map).
- `worldcover_marsh` (WorldCover class 90) is kept for comparison.
- `agreement` compares `inventory_marsh` with C-CAP.
- `tm_agreement` is near-circular: the same map, with a slightly different land mask.

## Result

| Location | Marsh points | Confirmed by C-CAP | C-CAP marsh not in the inventory | On a GSW edge |
|---|---|---|---|---|
| Grand Bay (GB-1.0) | 60 | 59 | 19 | 56 |
| Ram Island (B-120) | 16 | 8 | 0 | 16 |
| Wild Harbor | 11 | 5 | 2 | 9 |
| Guadalete (GV-1.0) | 39 | no C-CAP | | 31 |
| Ile Grande (Amoco) | 13 | no C-CAP | | 10 |
| Taean (Hebei) | 7 | no C-CAP | | 7 |

In Massachusetts, C-CAP 2016 calls 14 of the 27 marsh points something else:
- Bare Land: 10;
- Low Intensity Developed: 2;
- Unconsolidated Shore: 1;
- Palustrine Forested Wetland: 1.

On this coast, C-CAP "bare land" at the shoreline is often beach or sand flat. The blind visual check
(`map_points_v6_1_tm_imagecheck/`) is the other independent look. C-CAP is 2016 and 30 m; the tidal-marsh map is 2020
and 10 m.

Licences: C-CAP public domain; JRC GSW free use with attribution (Pekel et al. 2016); tidal-marsh map CC BY 4.0.
