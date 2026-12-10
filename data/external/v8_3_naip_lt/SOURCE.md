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

## X-LT3 additional epochs (added 2026-12-10)

- Purpose: epochs required by pre-registered experiment X-LT3 (2013, 2017, 2019, 2021, 2022, 2025; 2010, 2015, 2023 already present). Extraction and QC only; no rates or outcome statistics.
- Processing: `scripts/v8_3_naip_epochs.py` (thin wrapper) calls `v8_3_naip_lt_extract.main` and `v8_3_naip_lt_assemble.table` unchanged (same classifier, grid, STAC search order, QC thresholds 0.10 primary / 0.20 sensitivity, 4 threads). Per basin and year it writes `cell_land_by_year_<Y>.csv`, `cell_land_by_year_<Y>_qc020.csv` (same schema as the 2023 files) and `tile_qc_log_<Y>.csv`.
- 2022: the NAIP STAC collection has no items intersecting any of the three basins in 2022 (extraction ran; all-NaN block caches only); no 2022 files were written. X-LT3 therefore has 8 epochs with data (2010, 2013, 2015, 2017, 2019, 2021, 2023, 2025).
- Consistency check: recomputed 2015 (cache of the earlier run) equals data/external/p2/<basin>/cell_land_by_year.csv exactly for all three basins (max |dLand| = 0, max |dValid| = 0, flight dates identical).
- GSD is read from the item path (`_030cm_`, `_060cm_`, `_100cm_`); the classifier resamples to the 2 m grid as before. Season varies: 2013/2017 Aug-Oct, 2019 Jul-Sep, 2021 mid-Nov to Jan (leaf-off), 2025 May-Sep.
- A tile with no classifier (no 2010 base tile or <200 training pixels) counts as dropped at both QC levels: Breton 2021: 37 and Breton 2025: 38 tiles (quarter-quads without 2010 base tile); all other basin-years 2-4 tiles.

| epoch | basin | flight dates | GSD | tiles used 0.10 | dropped 0.10 | used 0.20 | dropped 0.20 | P-BENCH valid>=0.9 (0.10) | (0.20) |
|---|---|---|---|---|---|---|---|---|---|
| 2013 | terrebonne | 2013-09-26..2013-10-07 | 1 m | 64 | 15 | 74 | 5 | 0.9591 | 1.0000 |
| 2013 | barataria | 2013-08-29..2013-10-07 | 1 m | 107 | 28 | 131 | 4 | 0.9332 | 1.0000 |
| 2013 | breton | 2013-08-29..2013-10-07 | 1 m | 193 | 39 | 222 | 10 | 0.9888 | 1.0000 |
| 2017 | terrebonne | 2017-09-10..2017-09-11 | 1 m | 66 | 13 | 74 | 5 | 0.9330 | 1.0000 |
| 2017 | barataria | 2017-09-08..2017-09-12 | 1 m | 113 | 22 | 131 | 4 | 0.9877 | 1.0000 |
| 2017 | breton | 2017-09-08..2017-09-12 | 1 m | 203 | 29 | 226 | 6 | 1.0000 | 1.0000 |
| 2019 | terrebonne | 2019-07-07..2019-08-31 | 0.6 m | 67 | 12 | 73 | 6 | 0.9435 | 0.9942 |
| 2019 | barataria | 2019-07-07..2019-09-07 | 0.6 m | 114 | 21 | 132 | 3 | 0.9842 | 1.0000 |
| 2019 | breton | 2019-07-07..2019-09-07 | 0.6 m | 192 | 40 | 222 | 10 | 0.9994 | 1.0000 |
| 2021 | terrebonne | 2021-11-30..2022-01-23 | 0.3 m | 64 | 15 | 74 | 5 | 0.9357 | 1.0000 |
| 2021 | barataria | 2021-11-15..2022-01-30 | 0.3 m | 112 | 23 | 133 | 2 | 0.9378 | 1.0000 |
| 2021 | breton | 2021-11-14..2022-01-30 | 0.3 m | 195 | 70 | 221 | 44 | 0.9972 | 1.0000 |
| 2025 | terrebonne | 2025-05-13..2025-09-04 | 0.6 m | 60 | 19 | 72 | 7 | 0.9354 | 1.0000 |
| 2025 | barataria | 2025-05-13..2025-09-08 | 0.6 m | 102 | 31 | 127 | 6 | 0.9614 | 0.9961 |
| 2025 | breton | 2025-05-13..2025-09-08 | 0.3 m/0.6 m | 185 | 80 | 221 | 44 | 0.9713 | 1.0000 |

### SHA-256 (X-LT3 epochs)
```
1a99fb22eaec9f097be00919fbd40aa81d31e20ed868117c8b6ffd85b4f63f45  barataria/cell_land_by_year_2013.csv
488e0f6e65880cb5e1fc828f34c0e734eef714a5908fafcbe43212cc419d5ebc  barataria/cell_land_by_year_2013_qc020.csv
178ca65d47f5341a21970941f0572c3669423061167441c7a60590e5bff2423a  barataria/tile_qc_log_2013.csv
2a2417eef040409ba7ee3bcf534a40248489bf699eb0fa4e0f7efed7f8123dac  breton/cell_land_by_year_2013.csv
1f8dd572ced35ccb1f875c9b2d93e6eb23d171d064ee2a58f4468c7995604fb4  breton/cell_land_by_year_2013_qc020.csv
fd335779384974a40ec32e016955a0888befd2bbc84c242df0a3f09f5807e5d9  breton/tile_qc_log_2013.csv
5e42922c6fa56957b25b90239c845a8ddd8d194fa70d2a182b800c57aa581f6e  terrebonne/cell_land_by_year_2013.csv
4e593e6d3e0d009c026e23f0772d30d2d6b80900e764bd968144d6670e9af6f2  terrebonne/cell_land_by_year_2013_qc020.csv
bd644eed46bb6600f073c4131f16085813252a26bc369498f815d20377b58448  terrebonne/tile_qc_log_2013.csv
3859453360bfe48f144343a1bf5ed9ae18e0a9a18b1fade9f4d0b4718e81e3fc  barataria/cell_land_by_year_2017.csv
01df964981f2a59a1792c666f230cb6595be3a1157a7f1c96ff8b8dcb1e370b5  barataria/cell_land_by_year_2017_qc020.csv
35092000e2ded1405f408dc2443b4c3fe3fad284f690f80445eb4333d3a03a89  barataria/tile_qc_log_2017.csv
1f05dde4520df72c05d5b4a8e1cffac73eaabac46f1096e83a16ed4bc9eaacc1  breton/cell_land_by_year_2017.csv
e70414f8578e621f98ed6241a580e4b6572cad39c4c77172d35388b50e5a1f06  breton/cell_land_by_year_2017_qc020.csv
1e4ec5b477ab3068c3534da99341aeb3222fc5588e37825c9d9bab3a39ca0fde  breton/tile_qc_log_2017.csv
ea3c70a1e43b1222386d7c27f133e52593f347d5753cc56bc1fc4e806c1ebc10  terrebonne/cell_land_by_year_2017.csv
4e4fd276d6fa27dea4e9c989f499438ae2e48c887131dfc7b4c2d13af9efff76  terrebonne/cell_land_by_year_2017_qc020.csv
eb7ccb93211e81df1392c34f32ccf1e74ae40cd490f0e161f8d1c82dd2895422  terrebonne/tile_qc_log_2017.csv
f23331790dd5ca104010c5541f1f728dd5c933cbe31a346ccd7d64b054647c89  barataria/cell_land_by_year_2019.csv
57f306ae991d15bd4a8e90b150cb52201788c1e71b422bcd53daaea936b2de16  barataria/cell_land_by_year_2019_qc020.csv
5df029d0cea485c2874226675eb5e6bf2cef0c98b04af73a38f7a894b8323e66  barataria/tile_qc_log_2019.csv
30a6dd8cdd6a074ee75841330b96c2773a3246b12458c7c7f184882eae9d413f  breton/cell_land_by_year_2019.csv
25f9811b894ce8860d34dc38e522d73468be99d219332c8b13ef5d9475d4ddc2  breton/cell_land_by_year_2019_qc020.csv
0cb0a76d964e040d9215bf9d54e15262423e0e77772aca7b99d911b1de52482c  breton/tile_qc_log_2019.csv
25652529d0bb590d5d058518cb7e3a33265ad37126fa55350db7082832009192  terrebonne/cell_land_by_year_2019.csv
4bb0a57d96e7a35af4992be1382cf8ba45fec688c830acfda68820cfb2d2eacd  terrebonne/cell_land_by_year_2019_qc020.csv
bb2c732ed679898f8982897d7e3127acd557dacc1d606775fc8fa4d3e57e079b  terrebonne/tile_qc_log_2019.csv
c8f3b2f3139c7b1cc07a7ca896288676e9db9ebd910b8400f2a325dfb5e2eca3  barataria/cell_land_by_year_2021.csv
70e0fe0d3cc402d512d0acc4f3356554e17897e24ec60c6287f45d6c4f289fce  barataria/cell_land_by_year_2021_qc020.csv
ca3594ebbce5a9a352a19b492c9905434e7257ddbbc77b7cddd4503b4dbdb755  barataria/tile_qc_log_2021.csv
db188702b3cb771073c62016dbc4c3e91f54c06b3e1095bc4d9f6924ee18ddfd  breton/cell_land_by_year_2021.csv
2b1d1fef0792e6c35c2a07984720400243f6fe4ffe5455bf9ab0b6bc16e6d702  breton/cell_land_by_year_2021_qc020.csv
873352b3c77ae4598ba1974d46467d6e2b08e03e2206c8723729b00e371d14de  breton/tile_qc_log_2021.csv
2bded0130c79cea71f42a68cba74bb582c7312ad56d63f8a9077ea73eca4a813  terrebonne/cell_land_by_year_2021.csv
b206ea5a3c8979b3d575216cbff5f7b26c6ab1712fbd44c1063a087247d315e2  terrebonne/cell_land_by_year_2021_qc020.csv
886b43abc1526c0104f7cc672cfed59e50ce74c35908c75ae5b3e9aac3b42f6c  terrebonne/tile_qc_log_2021.csv
870a1ceaaa1577dc0e162b32f2592727492db699fd994eea0deb39d55f727fa8  barataria/cell_land_by_year_2025.csv
7513ad6091b45cd979eff79e1457aca988085b3e16d0e70dc162b5240bec3c56  barataria/cell_land_by_year_2025_qc020.csv
aa40b3d9b2dae362cb5fbcca2143b4b098e02abcf619aee29bd6fdd91cb28b0f  barataria/tile_qc_log_2025.csv
8d4c35aa1072e34f6f222ec3b613f5ef40d38dcc0bb194897cc58a5310a98809  breton/cell_land_by_year_2025.csv
0f114f01da6bf09650b513ac0a217b09aa5bbcb1ae9bfd204dd5369d5ab55187  breton/cell_land_by_year_2025_qc020.csv
81cbfff650882d1b604d0101200b5fe83bbb040d0679cf4ddad20561b7d81ff7  breton/tile_qc_log_2025.csv
42ca59bf83b932dcb7c2368233c94f5f7f76393b106d74f262268b809192e714  terrebonne/cell_land_by_year_2025.csv
fcf7ea6232c27f95eb5347bdb4847042256828fd1847e558d4e56820a9764d7d  terrebonne/cell_land_by_year_2025_qc020.csv
1e2c0e47d668ce24ea779a2f52271c09a209a0fa76ad329e28c39b868deeccc6  terrebonne/tile_qc_log_2025.csv
```
