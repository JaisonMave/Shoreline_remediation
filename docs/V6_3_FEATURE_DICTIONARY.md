# V6.3 environmental feature dictionary and audit (WP 6.3-4)

Machine-readable inventory: `results/v6_3/feature_audit.csv` (67 rows: feature, theme, units, spatial support,
temporal coverage, source, licence/provenance, models using it, regions, uncertainty, temporal-leakage risk, status).
Compiled by an AI documentation agent from repository files; orchestrator spot-checked the leakage and gap claims below
against `docs/V6_2_GEOSPATIAL_DATA_AUDIT.md`, `docs/PROJECTION_EXPOSURE_DATA_GAP.md` and `validation/coupling_check.py`.

| Status | Features |
| --- | --- |
| available and used by a model | 22 |
| available, unused | 35 |
| documented gap | 6 |
| searched, not found | 4 |

## Core model features (edge_loss_v1 / HT-1.0)
`water_1km_2010`, `water_250m_2010` (water fraction within radius; 2010 NAIP), `fetch_mean_m` (m, mean fetch over
directions; offset 16 m in log), `pre_rate` (m/yr, pre-period land-change trend). Spatial support: 100 m edge cell.

## Temporal-leakage findings
| Feature | Finding | Consequence |
| --- | --- | --- |
| `pre_rate` at external map points | Landsat 8 epochs with mid-points 2014.0 and 2021.0 (geospatial audit §3), **not** a pre-spill trend despite its name; Louisiana uses 1999.55–2008.55 and Texas 2001.0–2010.0 | Not comparable across regions; at map points it overlaps any post-2014 outcome. Must be labelled "recent trend" when used there |
| `WE_WM` (Zengel plot wave power) | Lumped 2010–2012 and 2012–2018 periods contain the annual outcome periods | High leakage for any plot-level erosion model; usable only as a period-matched descriptor |
| WorldCover 2021 inputs at map points | Post-date the Louisiana and Texas outcome windows | Fine for present-day screening; leaks if used to explain past change |

## Gaps (themes the plan names)
| Theme | Status | Source |
| --- | --- | --- |
| Tides / tidal stage at image time | Documented gap: no tide stage in any source; imagery and SCAT placement uncontrolled for tide | Geospatial audit §2; input-uncertainty report §8 |
| Gridded wind, currents, cell-scale wave exposure | Documented gap (fetch only) | `PROJECTION_EXPOSURE_DATA_GAP.md` |
| Sediment at oiled edges | Documented gap (CRMS interior stations, SoilGrids only) | `data/meta/planned_variables.csv` |
| Shoreline edge length / sinuosity | Documented gap (no shoreline line extracted) | Geospatial audit §2 |
| Engineered edges (bulkheads, levees) | Not found anywhere | — |
| Datum-relative elevation / inundation | Not available at cell scale for the model domain | feature_audit.csv |
Candidate source for wave energy: Beland et al. 2026 (Barataria reaches, CC-BY-4.0; DATA_REGISTER D-V63-BELAND2026),
usable as a descriptor only — same basin and period as the training outcomes.
