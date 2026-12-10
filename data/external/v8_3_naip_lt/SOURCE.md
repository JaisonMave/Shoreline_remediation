# v8_3_naip_lt: NAIP land fractions for experiment X-LT1 (end year Y = 2023)

- Organisation: USDA Farm Production and Conservation Business Center, Geospatial Enterprise Operations (NAIP programme), distributed via Microsoft Planetary Computer.
- URL: https://planetarycomputer.microsoft.com/api/stac/v1 (collection `naip`); imagery COGs at https://naipeuwest.blob.core.windows.net/naip/ (read as windows, signed with `planetary_computer`).
- Access date: 2026-12-10.
- Licence: the STAC collection `license` field reads exactly "proprietary" (no licence link in the collection). No public-domain statement was seen from the provider in the API response; none is asserted here. Confirm the NAIP/Planetary Computer terms of use before redistributing derived data.
- End year choice (coverage only): 2023 gives P-BENCH valid_fraction>=0.9 coverage of 98.76% (Terrebonne), 99.15% (Barataria), 97.79% (Breton), all >= 90%, so 2023 (the first candidate) was chosen; 2021 and 2019 were not extracted.
- Processing: `scripts/v8_3_naip_lt_extract.py` imports the classification functions of `scripts/naip_edge_extract.py` unchanged (2010 Otsu NDVI/NIR per tile; later years per-tile logistic classifier trained on deep 2010 land/water; 2 m UTM 15N grid; 100 m cells in 1 km blocks) with the same STAC search order. Reproduces `scripts/run_p2_measurements.sh` (`naip_edge_extract.py <cells.gpkg> <dir> --years 2010,2015`); cells come from `data/external/p2/<basin>/cells_10A.csv`, restricted to 1 km blocks containing P-BENCH cells. `scripts/v8_3_naip_lt_assemble.py` assembles outputs. Only land fractions, valid fractions and flight dates are produced.
- Tile-year QC: drop if |tile land share - 2010 land share| > 0.10 (primary, `cell_land_by_year_2023.csv`); sensitivity at 0.20 in `cell_land_by_year_2023_qc020.csv`. Tile QC logs: `<basin>/tile_qc_log_2023.csv` (columns usable_010, usable_020, qc_note; tile with no classifier = no 2010 base tile or <200 training pixels).
- Files per basin: `cell_land_by_year_2023.csv`, `cell_land_by_year_2023_qc020.csv` (P-BENCH cells only, year 2010, 2015 and 2023 rows), `tile_qc_log_2023.csv`, and `cell_land_by_year_{2010,2015}_recomputed.csv` (identity checks; identical to data/external/p2 values for the same cells: max |diff| land_fraction 0.0 and valid_fraction 0.0, flight dates identical).
- QC counts (tiles used/dropped, 0.10 | 0.20): 
  - Terrebonne 2015: 68/11 | 75/4; 2023: 64/15 | 74/5
  - Barataria 2015: 117/18 | 131/4; 2023: 109/26 | 132/3
  - Breton 2015: 203/29 | 224/8; 2023: 197/68 | 223/42
- Flight dates 2023: Terrebonne 2023-04-22..04-30, Barataria 2023-04-30..05-01, Breton 2023-04-30..05-04.
- Raw cache (block results, classifiers, logs): data/raw/v8_3_naip_lt_cache/ (git-ignored via `data/raw/`). No rasters stored.

## SHA-256
```
637625779c786584bfc80d58b4e7db8dd5b39406354e9e0def70aacbb4766cdb  barataria/cell_land_by_year_2010_recomputed.csv
0dcbc187fe42f4da4e093d17102dfcacf716569475c1b58110cf077ee8cfdd2a  barataria/cell_land_by_year_2015_recomputed.csv
63f22192af43f523b3540243af4fdc867aa9feaaa1083a00cb73d8c1a7ce59d4  barataria/cell_land_by_year_2023.csv
81120709b343938b9cadc85ea492e7bedc4fe1f4c82e1c01ab3a8dcac79c541f  barataria/cell_land_by_year_2023_qc020.csv
3848dafbf22404720712c685d88e48b8a08093765ef215b900d372710f7f9ff1  barataria/tile_qc_log_2023.csv
0c84acd999874def004d45ef405264498f7dd58b8122026fa8a157d08d4ac3b5  breton/cell_land_by_year_2010_recomputed.csv
0c921cc7c34c106ae9e56a17a11f8ec0696dddf4ec8d79db7defcac9ac60eee9  breton/cell_land_by_year_2015_recomputed.csv
1123fee7ef8be90774329c85705ce31bc3076108d654b13290a87b9de141b1a7  breton/cell_land_by_year_2023.csv
ed3cc34bb9cd9e796ea7c959dca11184722d79aa1d548bd1a3c0c4af3734aef3  breton/cell_land_by_year_2023_qc020.csv
294decf609c1753afa4c661ffb079552f58195fe8f0c3a119f029d74461cf3f3  breton/tile_qc_log_2023.csv
1c78aff45832eb0c6ae7fb09058a6e3e1a6965b9bcb81bda81048acbbb8c6722  terrebonne/cell_land_by_year_2010_recomputed.csv
16d3dcedf685f668bd3466a60c5daa9808d2c55ddb322262d233458fa0ec4cc3  terrebonne/cell_land_by_year_2015_recomputed.csv
05d9aaa5a78f946c32c6204c44d0ed67ec030290addbd659efd1eb3297de5536  terrebonne/cell_land_by_year_2023.csv
2c95e5cefe6a88319092c62c572602a0c32bf1be15a9dc6c10ddce3bd11b68de  terrebonne/cell_land_by_year_2023_qc020.csv
43ace2812463169b2e2a679d97830c9b86d5f27a9872df5ecf032c13552e81ec  terrebonne/tile_qc_log_2023.csv
```
