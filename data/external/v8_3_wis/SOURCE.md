# v8_3_wis: WIS wave-climate features for pre-registered experiment X-LT7 (decision D15)

Access date: 2026-12-11. Built by `scripts/v8_3_wis_features.py`. Source: USACE ERDC Coastal and Hydraulics Laboratory, Wave
Information Studies (WIS) Gulf of Mexico hindcast, 365 save points, hourly 1980-01-01 to 2026-01-01, via THREDDS OPeNDAP
(`https://chlthredds.erdc.dren.mil/thredds/dodsC/wis/GulfOfMexico/ST<id>/ST<id>.ncml`). Variables used: `waveHs`,
`waveTpPeak`, `waveMeanDirection` (direction the waves come FROM, deg from true north), `time`. The raw per-node downloads
(25 nodes, about 14 MB each as compressed npz) are in the git-ignored `data/raw/v8_3_wis/`; rerun the script to recreate them
(needs `netCDF4`, not in requirements).

Files: `cell_wis_features.csv.gz` (30,102 cells: the 12,696-cell X-LT5 panel and the three extra training basins; nearest
valid node, distance, W-pre and W-hind features), `cell_interval_wis.csv.gz` (original-panel cells x 7 consecutive NAIP epoch
intervals; interval W features and day indices), `wis_nodes.csv` (the 25 nodes used with valid-hour fractions and years),
`wis_nodes_rejected_invalid.csv` (nodes rejected by the validity rule; empty).

Definitions were fixed before any model was scored (see also `validation/v8_3_x_lt7.py` DEVIATIONS D1-D5):
valid hour = Hs, Tp, direction finite and Hs > 0; P = rho g^2 Hs^2 Te / (64 pi) with Te = 0.9 Tp (approximation: no Tm-1,0
downloaded); onshore weight = max(cos(shore_normal_deg - wave_from_direction), 0) with `shore_normal_deg` from the existing E2
physical features (bearing of the shore normal toward open water); 1-degree direction bins; W-pre = t < 2010-01-01 (the
stamp 2010-01-01 00:00 is hindcast), W-hind = 2010-01-01 <= t < 2026-01-01; storm threshold = the node's W-pre P95 of Hs
for both windows; storm-onshore hours per year counts hours above it with a positive onshore component.

Limits: WIS is an offshore model hindcast, not an observation at the marsh edge; the nearest save points (depth 5-23 m) are 4.6
to 127 km from the cells (median 49 km; Pontchartrain cells 66-113 km), many cells share a node, and nodes are not
sheltered-water wave climates. Pre-2010 features are climatology of the node, so they vary between cells only through the node
and the shore normal. No Texas data are used.
