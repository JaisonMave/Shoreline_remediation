# Texas cells with no forecast on the comprehensive map (V6.1 QC)

Source: `data/external/txy_marsh_v2/prefeatures.csv` (TXY-3.0 footprint, 350 cells). Gate:
`scripts/run_txy_edge_v2.py::apply_prefeature_gates`, declared before any outcome was scored. Per-cell detail:
`texas_no_number_reasons.csv`, written on 2026-12-08 from the committed prefeatures file. No input or gate
was changed.

The gate needs all four conditions to pass:
- Landsat epoch A valid coverage >= 0.90.
- Landsat epoch B valid coverage >= 0.90.
- NAIP 2012 valid coverage >= 0.90.
- |NAIP 2012 land share - Landsat epoch B land share| <= 0.40.

| Reason | Cells |
|---|---|
| NAIP 2012 and Landsat epoch B land shares disagree by more than 0.40 | 71 |
| Coverage below 0.90 (any of the three) | 0 |
| Missing input value | 0 |

- **Size of the disagreement:** median 0.52, range 0.40 to 0.99.
- **Direction:** in 69 of the 71 cells, NAIP shows more land than Landsat.
- **Likely cause:** the 30 m Landsat land/water unmixing reads narrow or wet marsh as water. NAIP is 1 m, so it
  resolves that marsh as land. The gate is doing its job here: in these cells the Landsat-based trend (`pre_rate`)
  cannot be trusted, so neither model is given a number.
- **Pipeline check:** this is not a bug in the map pipeline. `atlas_points._texas` reads `prefeature_eligible`
  unchanged. Relaxing the gate would need a new pre-declared protocol, and it was not done.
