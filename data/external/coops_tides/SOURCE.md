# NOAA CO-OPS water levels (cache, not committed)

- Source: NOAA Center for Operational Oceanographic Products and Services (CO-OPS) Data API,
  https://api.tidesandcurrents.noaa.gov/api/prod/datagetter — product `water_level` (verified 6-minute), datum MLLW,
  units metric, time zone GMT. Station list: CO-OPS metadata API (`stations.json?type=waterlevels`).
- Licence: US government work, public domain; cite "NOAA CO-OPS" as the source.
- Retrieved: 2026-12-09 by `validation/v8_1_dashboard_layers.py` (±60 min around each Landsat scene used by the V7.5
  monitoring pilot). The raw JSON responses (~800 files) are cached here and are git-ignored. The committed,
  reproducible result is `results/v8_1_dashboard/scene_tide_stage.csv` (one interpolated level per scene).
