# Track B Wave 1 — Phase 2 pre-freeze qualification

**Date:** 2026-12-07  
**Disposition:** **B1 quarantined** (archive checksum mismatch); **B2 metadata-qualified only** (100 provisional station groups; excluded from the requested frozen-model score on compatibility grounds); **B3 pending** (manual drop absent). No CHEM-2.0 draft/freeze, scoring, or concentration inspection.

## Scope and separation

This is a V2-only, metadata-only qualification. The user's V2 ruling is treated as a narrow exception to the standing AGENTS.md closure for EVTHD/Refugio: it authorizes qualification of local `data\external\evthd_goa` and a possible isolated benchmark only after V2 freeze and at least 10 eligible stations. `AGENTS.md`, every V1 file, `results\external_chem_v1\`, frozen CHEM-1.1, and production status were not changed. No DIVER or Piles Creek query was made.

## B1 — GRIIDC

Direct endpoints fetched into `data\raw\chem_v2\`:

| Artifact | Direct endpoint | Bytes | SHA-256 |
|---|---|---:|---|
| `griidc_terms_conditions.html` | `https://www.griidc.org/terms-and-conditions/` | 20,769 | `7c7b925211c8e60b6fe3e9384bbd291b8f23abac6fcb0d1eec5de7f6c2eeeac7` |
| `cc0_1.0.html` | `https://creativecommons.org/publicdomain/zero/1.0/` | 31,006 | `377a0571c14fea4b79e2f483897f7ebc7811c8274f0ac5c5687fb4aae3dba291` |
| `griidc_Y1.x114.000_0003_ISO19115.xml` | `https://data.griidc.org/data/Y1.x114.000:0003/metadata` | 23,590 | `01d375e8dee8dd5d59c98f32e3b047e00631afc027345cda6267e8ed1e9e64fb` |
| `griidc_archive_descriptor_1697.json` | `https://data.griidc.org/download/1697` | 281 | `3c60f44aeee339aa7bc4fe88bcee7bc98b450ab96e9d1fa786cf2c9b2e8911e2` |
| `griidc_Y1.x114.000_0003.zip` | `https://data.griidc.org/download/dataset/1697` | 25,153 | `a2d62a849c8b6e381e544342542e81d7c09a9b315101882c04d05f8fe58ce359` |

The archive descriptor identifies `Y1.x114.000.0003.zip`, expected size 25,105 bytes, expected SHA-256 `5e7ab74d1c35efeffca2b8bf80869f7c29f488a7a5a1ee65e69ef50482c0db2b`. The downloaded archive is 48 bytes larger and its digest does not match. **Stopped immediately: ZIP was not opened, extracted, or inspected; no workbook sheet names or row-1 headers were read.**

Rights evidence: the ISO XML states `licenceUnrestricted` and CC0 1.0 Universal. The Terms page says downloads are public domain through CC0, but its displayed CC0 hyperlink resolves to CC BY 4.0 (`https://creativecommons.org/licenses/by/4.0/deed.en`), an internal link/text inconsistency; the direct CC0 1.0 page was fetched. Record this as a rights-document caveat; the checksum failure independently blocks further qualification.

## B2 — local EVTHD metadata

`data\external\evthd_goa\SOURCE.md` SHA-256: `6b1eb335c7ef2fe97c6dc880a6beefa2b2eb40900fc564cd671172e65f5b6bd0d`. All six allowlisted source files below re-matched their manifest SHA-256s (6/6). The station funnel used only `Sample.csv`, `CollectionMethods.csv`, `Non-EVOS_SINs.csv`, and `metadata_EML.xml`. `PAH.csv` and `Total_Aromatic_Alkanes_PWS.csv` were read with `pandas.read_csv(nrows=0)` for headers only (72 and 34 columns); no data rows or concentration values were read. `Alkane.csv` was not opened during this continuation.

| Allowlisted file | SHA-256 | Manifest match |
|---|---|---|
| `CollectionMethods.csv` | `2fd451faa78d28f946a85fc1c9519be93be623dcb8691e3f1c930d6a0a66dae6` | Yes |
| `metadata_EML.xml` | `5f64169982f3e8bc25dbdeb24a299354c7f50ec42e2d1be261a01b3b2223eb8a` | Yes |
| `Non-EVOS_SINs.csv` | `ffca9fd68a4a8b5da9d7d54341653a0d751445a3f64a5a90667ec18e6e6420fe` | Yes |
| `PAH.csv` (hash only; header read) | `a6f196677cabda1ec9e01c31efff56cebb4bb79745f0d0f6b3e201c149a989c6` | Yes |
| `Sample.csv` | `ee96b552ebe0258b46e7f82c2b2f05a43ff662f7478c23b8593cb7d3448a8412` | Yes |
| `Total_Aromatic_Alkanes_PWS.csv` (hash only; header read) | `1d97f62873e075b4884f22f6fdd7bfc25941ce0214336a83873324c22b5922e6` | Yes |

The EML dictionary has 180 attributes. It defines `depth` as optional depth in metres relative to MLLW, `location` as a general area, `LAT`/`LONG` as decimal coordinates, and `invest` as an identifier assigned to a sample; there is no dedicated station column. Accordingly, the primary metadata station key is the recorded `location` plus exact `LAT`/`LONG`; `invest` was not treated as a station identifier.

| Funnel step | Count / rule |
|---|---:|
| `Sample.csv` records / unique SINs | 12,730 / 12,730 |
| Valid collection dates | 12,606 (124 missing or unparsable) |
| Records in the 0.1–10 year window | 10,103; dates are day-resolution, so the conservative accepted dates are 1989-04-30 through 1999-03-24 inclusive |
| Sediment records within that window | 4,084 |
| Non-EVOS SIN list / exact overlap with `Sample.SIN` | 392 / 0; no sample rows matched for exclusion |
| Rows with nonblank `location`, `LAT`, and `LONG` | 3,978; 106 sediment-window rows lacked a usable station key |
| Inferred `location` + coordinate station groups | 875 |
| Groups with at least two distinct eligible dates | 209 |
| Groups with >=2 dates, sediment matrix, one observed consistent depth, and no missing depth | **100** |

The 100 candidate groups each have 2–7 distinct eligible dates. As a sensitivity check on the inferred station key, exact coordinate pairs alone yielded 96 qualifying groups; `location` + `invest` yielded 77. All three metadata-only definitions exceed the 10-station threshold. Because no explicit station identifier exists and the Non-EVOS list has no exact SIN overlap with `Sample.csv`, these are provisional metadata qualification counts, not a frozen cohort. **B2 metadata disposition:** 100 provisional station groups meet the recorded repeat-date, sediment-matrix, and stable-depth-field criteria. The depth field's MLLW reference does not establish a sediment core interval, so this is not evidence of a consistent sediment horizon.

### Frozen-model compatibility gate

The requested EVTHD equation, `y_hat(t) = y(t0) + beta_ln_t * (ln(t) - ln(t0))`, is not the frozen `pah_decline_v1` model. The card specifies decline in `ln(PAH sum)` against elapsed time since spill with `k_per_year` by oiling class; `validation/pah_decline.py` uses linear `t` and predicts `anchor_y - k * (t - anchor_t)`. The card and implementation contain no `beta_ln_t`. The EVTHD metadata also does not establish a DWH SCAT/oiling-class mapping for selecting a class-specific `k`.

No unregistered log-time transformation, refit, or post hoc class selection will be substituted for the frozen model. Therefore B2 remains metadata-qualified but is excluded from this requested frozen-model score; the EVTHD concentration files stay unopened. This compatibility review accessed only the frozen model specification and implementation code. Historical card summary fields were visible but were not used to change any cohort gate or scoring rule.

## B3 — EDI/manual drop

`data\raw\manual_drop\` is **absent**. No access-control bypass was attempted. EDI remains **pending**.

## Gate and files

No concentration values were accessed or calculated. GRIIDC B1 remains **quarantined** pending resolution of the downloaded ZIP digest mismatch; it was not re-downloaded, opened, extracted, or inspected during continuation. EVTHD B2 is **metadata-qualified only** (100 provisional station groups) but **excluded from the requested frozen-model score** because the requested log-time equation and oiling-class requirement do not match the frozen model specification. EDI B3 is **pending** because the manual drop is absent. No CHEM-2.0 draft/freeze, scoring, or benchmark was performed. All changes remain in the V2 raw-data and report paths; V1 artifacts and production status are unchanged.
