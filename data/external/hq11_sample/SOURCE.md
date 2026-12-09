# HQ-1.1 sample and evaluation chips (V8.1 W81-2)

Drawn on 2026-12-09 by `python scripts/draw_hq11_sample.py sample|chips|freeze`, following
`docs/V6_3_HQ_1_1_PROTOCOL.md` (frozen) as applied in `docs/V8_1_HQ_1_1_SAMPLE_CLARIFICATION.md` (amendments A1, A2).
Hashes: `results/v8_1_hq11/protocol_freeze.txt` (checked by `scripts/autonomous_guard.py protected` and by the app).
No label exists for any cell. Agents may not add labels; human labels go to `data/labels_hq11_human/` after collection.

| File | Content |
| --- | --- |
| `sample.csv` | 335 cells: location, UTM cell, centre, 2 km block, set (development 170, calibration 73, evaluation 92), chip id for evaluation cells, candidate attributes (WorldCover land share, tidal-marsh share), eligibility counts |
| `chips_manifest.csv` | Per evaluation chip: image source, acquisition date, scene id, chip width |
| `chips/H-###.png` | 92 chips, 480 px, 100 m cell outlined in yellow; source and date printed. Reviewers see chip ids only |

Candidate attributes in `sample.csv` (land share, tidal-marsh share) must not be shown to reviewers (blinding); the app
does not read them.

## Sources and licences
- NAIP (USDA FSA), via Microsoft Planetary Computer: public domain. US locations (Grand Bay, Ram Island, Wild Harbor,
  Bay Jimmy).
- Sentinel-2 L2A true-colour (Copernicus), via Microsoft Planetary Computer: Copernicus Sentinel data 2021, free and open
  licence. Guadalete and Taean.
- ESA WorldCover 2021 (CC BY 4.0) and Global Tidal Marshes 2020 v2.6 (Worthington et al., doi:10.5281/zenodo.8420753,
  CC BY 4.0): used only to define candidate cells.
