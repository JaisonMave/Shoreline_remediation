# External open-data validation — Run V2

**Date:** 2026-12-07  
**Disposition:** V2 protocols frozen; TXY stopped at its frozen 2015-imagery gate; chemistry remained gated; the EVOS 2015 survey received non-blinded exploratory description only. No production model or status changed.

## Executive summary

Run V2 kept separate protocol, result, and raw-data paths. The 87-file protected baseline remained unchanged. TXY prefeatures were completed before outcome access, but a post-freeze metadata-only query found no 2015 NAIP scenes for the fixed footprint, so no outcome image or score was produced. Chemistry candidates were handled under frozen exclusions/pending gates without concentration access. The only post-freeze outcome analysis was descriptive and limited to the five 2015 EVOS survey CSVs; no confirmatory or causal conclusion is supported.

The TXY work is a physical ESI 10A marsh-retreat transfer design, not an oil-effect study. The beach work is explicitly non-blinded. All production model cards remain unchanged.

## V2 protocol freezes

| Track | Frozen protocol | SHA-256 (UTF-8; CRLF normalized to LF) | Outcome disposition |
|---|---|---|---|
| TXY | [TXY-2.0](../docs/EXTERNAL_RETREAT_PROTOCOL_V2.md) | `02ec91729eb7b3629c6518c8486790d0bc1ec5bcd2984429b232f94f0ae1d612` | No score: required 2015 NAIP endpoint was unavailable in the queried catalog. |
| Chemistry | [CHEM-2.0](../docs/EXTERNAL_CHEMISTRY_BENCHMARK_PROTOCOL_V2.md) | `3cfb6a1e8eacc0ef47c9174160f5967e61446d360183df9872197ecc98d3cd10` | No concentration access or score; all candidates remain excluded or pending. |
| Beach/mangrove | [BEACH-MANGROVE-2.0](../docs/EXTERNAL_BEACH_MANGROVE_PROTOCOL_V2.md) | `db4f48be3ea519f83b6123a58895cc469e24f57ab4fe359dc08a27ba9d41268b` | Non-blinded exploratory descriptions of 2015 EVOS survey records only. |

Freeze records are in [TXY results](../results/txy_edge_v2/protocol_freeze.txt), [chemistry results](../results/external_chem_v2/protocol_freeze.txt), and [beach results](../results/external_beach_v2_exploratory/protocol_freeze.txt). The protocols are separate from and do not amend V1.

## Integrity and red-team checks

- Recomputed all **87** protected baseline hashes: **0 missing, 0 dirty**.
- Rechecked the active V1 protocol documents against their freeze records: TXY-1.0 `b5e7ccc9b3e860471c5530fb2cce28b2145938b386d3fa7b464bb598714f7799`; CHEM-1.1 `1edcf0bcba44e30d54e6486206bb7e4d7cf6d8a87f12f92704e8300ff92548b8`; BEACH-MANGROVE-1.0 `95d3dc82a80ccca3b3e0b03811b88923eab8538046362fc0b17f1292a474ae67`. All matched.
- Recomputed the three V2 protocol hashes against their freeze records; all matched.
- TXY's pre-freeze record states only 2012 NAIP and pre-spill Landsat A/B were requested/read. It records no post-spill outcomes. The 2015 NAIP follow-up was a catalog metadata query after freeze; it returned zero scenes and opened no imagery asset.
- The GRIIDC ZIP remains unopened and unextracted. The raw chemistry folder contains the archive and metadata artifacts only; its checksum mismatch is documented below.
- EVTHD PAH and aromatic-alkane tables were inspected header-only during metadata qualification; no concentration rows or values were accessed. No new DIVER or Piles Creek query was made.
- TXY's raw 2012 raster remains in the Git-ignored raw path. Its 11-entry derived-file checksum list was verified without mismatches.

## Track A — Texas marsh retreat

The corrected prefeature workflow selected 350 deterministic 100 m cells from 1,920 NOAA ESIL line-intersecting cells with `ESI` containing literal `10A`. The predeclared coverage/agreement gate retained 279 cells and excluded 71. Each retained row has non-null values for `water_1km_t0`, `water_250m_t0`, `log_fetch`, and `pre_rate`; the 1 km feature uses the existing 16 m circular-disk convention, and fetch uses 16 directions capped at 10 km. Provenance and methods are recorded in [TXY SOURCE.md](../data/external/txy_marsh_v2/SOURCE.md); the detailed extraction record is [prefreeze_report.json](../data/external/txy_marsh_v2/prefreeze_report.json).

After TXY-2.0 was frozen, the date-bounded Planetary Computer NAIP metadata query returned **0** items for calendar year 2015 and **54** for 2012. No 2015 asset was opened or downloaded. The frozen protocol requires a verified 2015 endpoint and prohibits switching years or endpoints after viewing outcome coverage. Therefore TXY stopped before outcome access: no retreat target, M1/M0 metrics, or incident-proximity summary was calculated. See the [post-freeze disposition](../results/txy_edge_v2/phase3_disposition.md).

The prefeature cohort remains an eligible pre-outcome candidate, not a scored sample. No causal oil effect, cleanup effect, or spill-level generalization is claimed.

## Track B — Chemistry

- **GRIIDC B1:** quarantined. The downloaded ZIP is 25,153 bytes with SHA-256 `a2d62a849c8b6e381e544342542e81d7c09a9b315101882c04d05f8fe58ce359`, versus descriptor values of 25,105 bytes and `5e7ab74d1c35efeffca2b8bf80869f7c29f488a7a5a1ee65e69ef50482c0db2b`. The archive was not opened, extracted, or re-downloaded; terms/dictionary gates also remain unresolved.
- **EVTHD B2:** 100 provisional repeated station groups passed the metadata-only funnel, but the station key is inferred and recorded depth does not establish a consistent sediment-core interval. The requested log-time equation is not frozen `pah_decline_v1` (linear elapsed time with class-specific `k_per_year`), and there is no verified oiling-class mapping. It is excluded from that frozen-model score; concentration files remain unopened.
- **EDI B3:** pending; `data/raw/manual_drop/` is absent.
- **Piles Creek:** scope-gated exclusion because homogenized 0-10 to 0-20 cm cores do not support the frozen 0-2 cm target. No re-query.
- **DIVER:** no V2 query; the prior V1 incident record remains unchanged.

No chemistry endpoint, slope, concentration summary, or score was calculated. Details are in the [chemistry qualification record](../results/external_chem_v2/phase2_qualification.md).

## Track C — 2015 EVOS beach survey

The analysis is **non-blinded and exploratory**. It used the five 2015 survey CSVs only; the 2026 draft synthesis, Brazil, and Galeta materials were excluded. Source rights are unstated, so raw records were not redistributed and the results remain internal. The [metadata qualification](../results/external_beach_v2_exploratory/metadata_qualification.md) records the pre-freeze header-only checks.

| File | Rows | Notes |
|---|---:|---|
| Chain of custody | 103 | 103 unique SINs |
| Gravimetric | 38 | 38 unique SINs; 38 matched the chain-of-custody SINs |
| Oil composition | 39 | 39 unique SINs; 39 matched the chain-of-custody SINs |
| Site information | 9 | 9 nonempty shore-segment records |
| Survey | 400 | 9 sites; 400 unique site/column/MVD/pit keys |

All 9 survey site names matched site-information shore-segment names exactly. Exact gravimetric `location` to shore-segment matching covered 36 of 38 records; the 2 non-exact records were excluded from shore-type summaries rather than fuzzy-matched. The gravimetric file's recorded `type` categories were MOR (18), LOR (10), HOR (8), and Clean (2). The field SOP describes a subsurface-oil survey but does not establish a separate surface class or an auditable binary presence threshold for these records; no surface/subsurface or binary occurrence rate was calculated.

For the 36 exact-joined gravimetric records, two named dimensionless ratios were summarized separately by the recorded `Shore type prone to persistent oil` field. No significance tests or between-group claims were made; most categories represent one site, and the measurements are nested within sites.

| Recorded shore type | Sites | n | Median `oil/(o+sed)` | Median `oil/sed` |
|---|---:|---:|---:|---:|
| armored | 1 | 6 | 0.000504 | 0.000504 |
| armored, slope | 1 | 4 | 0.004870 | 0.004900 |
| breakwater | 2 | 10 | 0.000364 | 0.000364 |
| rubble accumulation | 1 | 15 | 0.002420 | 0.002426 |
| rubble, slope | 1 | 1 | 0.000601 | 0.000601 |

Quartiles and ranges are in [descriptive_by_shore_type.csv](../results/external_beach_v2_exploratory/descriptive_by_shore_type.csv). TPAH was not summarized because its units and mass basis were not established in the inspected 2015 documentation. The shore-type field was not converted into a binary armoring variable, and no platform-retention warning field or defensible mapping was available. These records do not support a mangrove response, causal, persistence, or model-validation claim.

## Validation and final status

- `python -m py_compile scripts/run_txy_edge_v2.py`: passed.
- `python -m pytest tests/test_p5_demo.py tests/test_v5_p0.py`: **30 passed** (92 pre-existing dependency warnings).
- TXY prefeature check: 279 unique eligible cells, all four M1 predictors present and non-null.
- No production model, model card, or status was modified. No V1 artifact was changed.

Run V2 is complete with explicit no-go/pending dispositions for TXY outcome scoring and chemistry, and a bounded exploratory-only beach description. The report does not support operational, causal, or confirmatory validation claims.
