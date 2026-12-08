# Second 1 m NAIP trend at the US points of the rebuilt inventory

Built by `python scripts/build_map_points_naip.py --inventory tidal_marsh`, with the same NAIP years, classification and
drift check as `data/external/map_points_v6_1_naip/` (see its SOURCE.md for the method). The points are those of
`data/external/map_points_v6_1_tm/` at Grand Bay, Ram Island and Wild Harbor. NAIP: public domain (USDA FPAC-BC), via
Microsoft Planetary Computer. It is shown beside the Landsat trend and feeds no forecast or model fit.

## Result

139 of 140 points have both trends (m/yr, positive = retreat):

| Trend | Median | IQR |
|---|---|---|
| NAIP | −0.57 | −1.27 to −0.11 |
| Landsat | +0.25 | −0.07 to +0.60 |

- Spearman correlation: −0.07.
- Median absolute difference: 0.94 m/yr.
- Same sign at 39% of points.
- For the 87 marsh points: Spearman 0.00, median absolute difference 0.94.

As in the first build, the two trends do not agree: the trend input is uncertain by about ±1 m/yr. The likely causes
(tide stage, season, and the classifier change between years) are listed in the first build's SOURCE.md.
