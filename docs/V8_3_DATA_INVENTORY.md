# V8.3 data inventory and governance (WP12)

**Scope:** data that V8.3 acquired, derived or evaluated, and data it needed but could not use.
**Existing model datasets:** listed in `docs/V8_3_MODEL_INVENTORY.md` §6.
**Rules applied:**
- Raw caches stay in git-ignored `data/raw/`.
- Derived predictor tables are committed with a `SOURCE.md` and their sha256.
- No credentials are used or stored.
- Synthetic data appear only in labelled software tests.

## 1. Acquired or derived in V8.3

| Dataset | Organisation and access | Accessed | Licence | Resolution, CRS, period | Used for | Committed as |
|---|---|---|---|---|---|---|
| NAIP 2010 4-band imagery → land/water mosaic | USDA FSA NAIP via Microsoft Planetary Computer STAC `naip` | 2026-12-10 | US public domain | 1 m source → 16 m; EPSG:32615; flown 2010-05-10 to 2010-07-31 | Directional fetch, shoreline orientation, land fraction, edge density, fragmentation | Features: `data/external/v8_3_physical/cell_physical_features.csv` (sha256 `2ccc289f…3e4`). Mosaics: in `data/raw/v8_3_physical_cache/`, not committed. |
| Hourly wind 2005–2009 | NOAA CO-OPS Data API, `wind`, stations 8761724 (Grand Isle) and 8760922 (Pilots Station East) | 2026-12-10 | US public domain | Points; 6-min aggregated to hourly | Fetch-limited wave climatology | Raw files in cache only. |
| HURDAT2 Atlantic best track | NOAA NHC, `hurdat2-1851-2025-092326.txt` | 2026-12-10 | US public domain | 6-hourly | Pre-2010 storm exposure; retrospective 2010–2015 storms | Distances in the physical features file. |
| CRMS soil properties | CPRA Louisiana CIMS full-table export (acquired 2026-11-12, V8.1) | (existing) | No licence text; CRMS disclaimer requests credit (ASSUMED public) | 382 sites with pre-2010 cores; 0–24 cm | Sediment predictors (IDW ≤ 10 km) | `data/external/v8_3_crms_features/cell_crms_features.csv`. Licence status recorded as unverified. |
| CRMS site-year vegetation and hydrology | Copy of a CPRA-derived public repository (MIT) | (existing) | MIT (derived from public CRMS, MOD13Q1) | Site-year 2006–2009 | NDVI, cover, flooding, water level, salinity predictors | Same file. |
| SSURGO map units and horizons | USDA NRCS Soil Data Access | 2026-12-10 | Not verified here | Map unit at cell point | Quasi-static soil (not used in gated runs) | Caches in `data/external/v8_3_crms_features/`. |
| SoilGrids v2.0 bdod, soc | ISRIC | 2026-12-10 | CC BY 4.0 (not verified here) | 250 m; covers 12% of cells (marsh masked) | Not usable coastwide | Cache committed (1.2 MB). |

## 2. Re-used repository datasets (unchanged)
- NAIP edge-cell panels: `data/external/p2/`, `data/demo/p5_sites.csv`, sha256 recorded in
  `docs/EXTERNAL_RETREAT_PROTOCOL_V2.md`.
- PAH station table: `results/pah_decline/station_campaign.csv`; the F5 v3 station folds.
- Vegetation units: `results/veg_recovery/units.csv`, from the Zengel 2022 GRIIDC compilation.

## 3. Investigated but not acquired

| Dataset | Reason | What it would add |
|---|---|---|
| ERA5 / ERA5-Land wind and waves | ERA5 needs a CDS account token (none in this environment; no credentials requested). The 0.25–0.5° grid puts the three basins in about 4–6 cells. | A longer, gap-free wind climatology. The two-station CO-OPS record has gaps in 2006–2008. |
| WAVEWATCH III / USACE WIS hindcast | Not downloaded in this session (time); WIS nodes are offshore. | Nearshore wave forcing at about 50 km nodes; still needs a transfer to the marsh edge. |
| USGS 3DEP / CoNED topobathymetry | Not acquired. Tile vintages must be checked (pre-2010 only), and the volume is large. | Scarp height and bank elevation: missing geomorphic predictors. |
| Sentinel-2 | No data before 2015; outcomes after 2015 touch the protected Texas hold-out. | Post-2015 vegetation and edge monitoring only. |
| Landsat time series (vegetation) | V8.2 indicators exist but are tide-confounded in 2 of 6 blocks. NDVI-to-cover calibration plots are not available. | Calibrated cover series after field calibration. |
| DIVER raw PAH samples (`cwvp_*_samples.csv`) | Not in this checkout (git-ignored, never committed). | Re-derivation of the station table; detection-limit flags per sample. |
| Field erodibility / shear strength at the edge | No public coastwide dataset found. | The key missing sediment process. |
| Unit-level oiling, PAH and treatment for vegetation units | Not in the compiled vegetation panel. | Initial-damage covariates (biological pillar). |

## 4. Quality controls performed
- **Physical features:**
  - 16-direction fetch against the existing `fetch_mean_m`: r = 0.9999.
  - 1 − `land_frac_250m` against `water_250m_2010`: r = 1.000.
  - Cell-centre convention checked against lat/lon (< 1 m).
  - No NaN in any column.
- **CRMS features:**
  - Date cut-off ≤ 2009-12-31.
  - Post-2015 variables isolated in `post_` columns.
  - Cross-basin donor shares reported: Breton 24%.
- **Leakage:** no feature builder reads the outcome.
- **Reconstructions:** reproduction of the frozen MAEs is reported per model (`reconstruction_check.json`,
  `pah_reproduction_check.csv`).

## 5. Citations requiring verification
- Young, I. R. and Verhagen, L. A. (1996), *Coastal Engineering* 29: the fetch-limited growth coefficients used in
  `scripts/v8_3_physical_features.py` were entered from memory and are marked "to verify".
- Marani et al. (2011, *GRL*) and Leonardi, Ganju and Fagherazzi (2016, *PNAS*): cited as motivation for an
  erosion–wave-power relation, marked "to verify".

No result in V8.3 depends on the exact coefficients beyond the wave-power feature, which correlates 0.95 with fetch.
