# External open-data validation: Run V3

**Date:** 2026-12-07. **Disposition:** TXY-3.0 scored as a physical
target-period transfer test; CHEM-3.0 EVTHD yielded only one usable
station-follow-up; GRIIDC held after a pre-freeze blinding error. Results do
not change production model status and do not establish causal oil effects,
cleanup efficacy, degradation, or generalization across spills.

## Freeze and access record

The following new protocols were frozen before any 2016/2018 NAIP query or
EVTHD concentration-row access. Digests normalize CRLF to LF.

| Protocol | SHA-256 |
|---|---|
| [TXY-3.0](../docs/EXTERNAL_RETREAT_PROTOCOL_V3.md) | `c62f6f0ecc55de07cdd56726275a60af6d8e15eb230f80d8a779775da81f73ef` |
| [CHEM-3.0](../docs/EXTERNAL_CHEMISTRY_BENCHMARK_PROTOCOL_V3.md) | `4ab0ca3f47c12c1f708f52efb998357bd3f77210742a4031accb8c3c469b2670` |

Freeze records are [TXY](../results/txy_edge_v3/protocol_freeze.txt) and
[chemistry](../results/external_chem_v3/protocol_freeze.txt). Before outcome
access the 87 protected baseline files, the three V2 protocol digests and
the 11 TXY prefeature checksums matched; a broader 150-file raw-byte snapshot
was then verified after both freezes. The three unsuffixed V1 protocol
documents were inadvertently omitted from that pre-outcome snapshot and
were not rechecked before outcome access, contrary to the requested
sequence. Their normalized hashes were checked against their existing
freeze records afterward and all three matched. Final integrity checks are recorded in
[the V3 integrity manifest](../results/txy_edge_v3/final_integrity.json).

**GRIIDC disclosure:** Before freeze, a web search inadvertently displayed a
published aggregate PAH outcome range. No workbook outcome rows were opened.
The user chose to hold GRIIDC; it is not blind, was not scored and cannot be
presented as an uncontaminated prospective test. Header-only inspection
showed per-analyte PAH-to-hopane ratios, not a direct total-ratio or hopane
column; the displayed trial summaries do not by themselves establish
individual-core pairing or a total washout partition. The ZIP wrapper and
inner workbook matched the supplied sizes and hashes; the public GRIIDC
manifest verified the inner filename and size, not the inner SHA-256. These
checks do not restore blinding.

## TXY: frozen marsh-edge model

The exact 279 prequalified cells and their unchanged predictors were used
with the frozen M1 card. The 2012 16 m classification was replayed using
the source inventory order and thresholds; all 279 cells reproduced their
saved baseline samples and had a single attributable flight date. The 2018
primary endpoint retained **278 cells in 53 blocks**; one cell was excluded
because its valid pixels had mixed endpoint dates. The 2016 sensitivity
retained **279 cells in 53 blocks**. Date spans were 2,377-2,387 days
(2018) and 1,580-1,590 days (2016). No cells were replaced.

Observed land-fraction change uses the prespecified 16 m NDVI/NIR Otsu rule,
the same 10 by 10 sample positions and the actual per-cell flight dates.
The comparison is 2012-2018 or 2012-2016, not the model card's exact
2010-2015 target. Changes in season, tidal state, imagery and
classification may affect apparent land change. M1 and the two fixed
comparators use the same complete cases.

### Cell-level scores

Errors are m/yr, signed error is prediction minus observation, and rho is
Spearman. Constant comparators have undefined rho.

| Endpoint | Model | n | MAE | RMSE | Bias | rho | R² |
|---|---|---:|---:|---:|---:|---:|---:|
| 2018 primary | M1 | 278 | 2.129 | 3.417 | 0.973 | 0.052 | -0.121 |
| 2018 primary | M0 DWH mean | 278 | 2.197 | 3.563 | 1.509 | — | -0.218 |
| 2018 primary | Zero | 278 | 1.946 | 3.362 | 0.937 | — | -0.084 |
| 2016 sensitivity | M1 | 279 | 2.242 | 3.668 | 0.246 | 0.134 | 0.001 |
| 2016 sensitivity | M0 DWH mean | 279 | 2.280 | 3.751 | 0.779 | — | -0.045 |
| 2016 sensitivity | Zero | 279 | 2.130 | 3.675 | 0.207 | — | -0.003 |

### Unweighted 2 km-block-mean scores

| Endpoint | Model | Blocks | MAE | RMSE | Bias | rho | R² |
|---|---|---:|---:|---:|---:|---:|---:|
| 2018 primary | M1 | 53 | 1.542 | 2.461 | 0.520 | -0.027 | -0.137 |
| 2018 primary | M0 | 53 | 1.655 | 2.496 | 0.951 | — | -0.170 |
| 2018 primary | Zero | 53 | 1.409 | 2.339 | 0.380 | — | -0.027 |
| 2016 sensitivity | M1 | 53 | 1.550 | 2.679 | -0.018 | 0.184 | -0.028 |
| 2016 sensitivity | M0 | 53 | 1.666 | 2.675 | 0.412 | — | -0.024 |
| 2016 sensitivity | Zero | 53 | 1.449 | 2.648 | -0.159 | — | -0.004 |

### Skill, interval coverage and clustered uncertainty

Percentile CIs use 1,000 whole-block draws, seed 20261207. Skill is
`1 - MAE(M1)/MAE(comparator)`. Coverage uses the card's fixed M1 offsets;
coverage on block means is only a descriptive diagnostic, not a calibrated
block prediction interval.

| Endpoint / level | Skill vs M0 (90% CI) | Skill vs Zero (90% CI) | M1 coverage (90% CI) |
|---|---:|---:|---:|
| 2018 cell | 0.031 (-0.014, 0.067) | -0.094 (-0.149, -0.057) | 0.766 (0.714, 0.821) |
| 2018 block | 0.068 (-0.028, 0.162) | -0.094 (-0.188, -0.014) | 0.868 (0.792, 0.943) |
| 2016 cell | 0.016 (-0.032, 0.073) | -0.053 (-0.090, -0.017) | 0.760 (0.699, 0.821) |
| 2016 block | 0.070 (-0.020, 0.169) | -0.069 (-0.167, 0.012) | 0.887 (0.811, 0.943) |

M1's primary cell-level MAE was 2.129 (90% block-bootstrap CI 1.708-2.556).
M1 was worse than Zero on cell MAE at both endpoints; the M0 skill intervals
include zero. Full model, block and cell statistics and CIs are in
[txy_results.json](../results/txy_edge_v3/txy_results.json), with cell
records in [cell_results.csv](../results/txy_edge_v3/cell_results.csv) and
scene provenance in [scene_inventory.json](../results/txy_edge_v3/scene_inventory.json).
For stable ties, values are rounded to 12 decimal places before rank
calculation; constant-model rho is undefined.

Among the 279 prequalified cells, outside-card min/max counts were 0 for
1 km water, 6 for 250 m water, 0 for fetch and 0 for pre-rate; outside
card p01-p99 counts were respectively 36, 41, 18 and 14. Predictions were
not clipped.

Exploratory distance-to-incident residual summaries use the user-supplied
coordinate only, without classifying exposure. For 2018, cells within
0-10 km had n=109 and mean signed residual 0.659 m/yr; 10-25 km had n=169
and mean residual 1.175 m/yr. For 2016 the corresponding figures were
n=109, 0.115 and n=170, 0.330. No cells were in more distant bins. These
are descriptive and not evidence of an incident effect.

## EVTHD: cross-spill anchored rate transfer

The metadata-only funnel reproduced exactly 100 provisional station groups
and 766 qualified metadata records. Two SINs with ambiguous result joins
were excluded. Of the 766, 685 had an unambiguous aromatic result: **675
had blank reported units/basis**, and only 10 stated `ng/g wet`; the
remaining 81 lacked an unambiguous result. An additional check of the
original PAH table likewise found units blank for 676 qualified records,
10 explicitly wet and 80 missing/ambiguous. The EML specifies ng/g for
`TtlAromatic` but does not establish a consistent wet/dry basis for blank
records. The frozen protocol therefore does not assume these are dry weight.

Only two groups had a positive earliest-visit value with explicit basis,
and only **one** had a compatible later visit. Its visits were 1989-05-07
and 1990-08-07, 1.251 years apart. This is not a 100-station validation.
For this one station-date, pooled M1 ln-MAE/ln-RMSE/bias were all 0.352;
M0 values were all 0.536; paired ln-MAE difference was -0.184. All 1,000
station-bootstrap draws repeat the same station, giving degenerate
intervals; they provide **no useful uncertainty estimate or evidence of
general predictive performance**. Secondary class-rate values are an
unmapped envelope, not selected EVOS classes. Full counts, scores and
degenerate intervals are in [evthd_results.json](../results/external_chem_v3/evthd_results.json).

The inferred station key and MLLW depth do not establish a stable sediment
core horizon; `TtlAromatic` MDL correction is unverified. Units and rights
for broader redistribution have not been independently resolved; keep
derived record-level output internal. This EVOS sediment test is not a
replication of the DWH 0-2 cm marsh model, and it cannot distinguish
physical loss from degradation.

## Prior beach exploration and excluded tracks

The V2 2015 EVOS beach survey analysis remains non-blinded and exploratory:
36 exact-joined gravimetric records were summarized by recorded shore type,
without inferential or causal claims. See the unchanged
[V2 report](EXTERNAL_OPEN_DATA_VALIDATION_V1.md) and
[descriptive table](../results/external_beach_v2_exploratory/descriptive_by_shore_type.csv).
The V2 report says TPAH was not summarized; for transparency, a post-freeze
QA command had incidentally surfaced value counts from all columns, including
TPAH, but those values were not interpreted or used in the beach results.
The units/basis remained unverified. Surface/subsurface occurrence,
armoring mapping and platform warning remained unsupported.

EDI remains pending; Piles Creek is excluded on core-depth scope. No new
DIVER query was made. No production model or card was modified.

## Software verification

The V3 scripts passed their focused self-tests. Independent calculations
reproduced the 279 frozen M1 predictions and all reported TXY annualized
rates to floating-point tolerance. Pylance found no syntax errors in the
two V3 scripts. `python -B -m pytest -p no:cacheprovider
tests/test_p5_demo.py tests/test_v5_p0.py` passed **30 tests** with 92
existing dependency warnings.
