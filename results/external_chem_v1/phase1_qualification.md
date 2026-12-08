# Track B chemistry/remediation candidates — Phase 1 only

**Boundary:** Metadata, schema descriptors, and landing-page/package descriptions only. No sample/outcome rows were requested or inspected. No PAH concentrations, decay slopes, treatment effects, or model residuals were extracted or calculated. No scoring, fitting, or Phase 2/3 work was performed.

**Execution guardrails:** Read repository `AGENTS.md` and `docs/HASH_POLICY.md`. No separate guardrail-named file was found. Existing repository instructions and the user's Phase 1 boundary were followed; raw metadata hashes use exact downloaded bytes.

## Qualification table

| Candidate | Phase 1 status | Metadata-level design / coverage | Variables and units disclosed by metadata | Depth / sample design | Rights and schema overlap | Limitation / exact gate |
|---|---|---|---|---|---|---|
| GRIIDC `Y1.x114.000:0003` | **Metadata-qualified** (study-design and parameter-family fit only) | Alabama `Juncus roemerianus` salt-marsh mesocosms; six trials with two or three mesocosms per trial; two and ten weeks after oil exposure; July/October sampling rounds. No exact calendar-year coverage range in the reviewed page. | Soil total petroleum hydrocarbons (mg/kg); PAH analytes (µg/kg as described); PAH:hopane ratio (unit not specified); live stem count; oil dose (L/m²); sampling month. | Three 2 cm × 10 cm cores per mesocosm; core compositing and depth reference/basis not stated in landing-page metadata. | A single Excel file is advertised. No license identifier/clear reuse terms or column dictionary was visible. Conceptual overlap with NOAA includes analyte results, matrix, time, depth and sample identifiers, but no field-level crosswalk is available. | Underlying file and license/dictionary not examined; no data-use clearance. Metadata fit does not qualify measurements or support any effect/decay claim. |
| EDI `edi.2258.1` | **Pending** | Public search summary identifies FOReSt, IISD Experimental Lakes Area, 2021–2022; freshwater shoreline enclosures. | Summary identifies polycyclic aromatic compounds in water/sediment, water quality/nutrients, enclosure metrics and treatment key; individual column names/units unavailable. | Package page/dictionary was inaccessible; exact depth, sample schedule, replication and coverage cannot be confirmed. | Package/license metadata unavailable. Chemistry concepts overlap at a high level only; freshwater/enclosure context is not direct salt-marsh equivalence. | EDI page showed a human-verification screen; PASTA EML request returned HTTP 403. Stopped without attempting to bypass. |
| EDI `edi.2024.1` | **Pending** | Study title, domain, and date coverage could not be established from accessible package metadata. | Not available. | Not available. | No schema or license information available. | Same EDI human-verification block; PASTA EML request returned HTTP 403. No circumvention or entity access. |
| NOAA DIVER ERDDAP Northeast `cubes_fact_samples_northeast` | **Pending** | Metadata title/summary identify “Samples, Northeast”; no global time bounds, sample count, or candidate-specific study coverage in metadata. | 179 metadata-described columns. Key fields: `Analysis`/`ChemCode`, `analysis_result`, `Analysis_Result_Unit`, `Measurement_Basis`, `Analysis_Method`, qualifier, detection/reporting limits, matrix, date, location and station/sample IDs. Result units and sample depth units are record fields, not fixed column units. Date and trip dates are epoch seconds; coordinates are degrees north/east. | `Sample_Upper_Depth`, `Sample_Lower_Depth`, `Sample_Depth_Unit`, `Collection_Matrix`, `Analysis_Matrix`, `Sample_Type`, `Lab_Replicate`, `Number_in_Composite` are described. The endpoint metadata does not establish which records are shoreline sediment/soil, depth coverage, repeated site visits, or a marsh/oil cohort. | Metadata states free use and redistribution with a no-warranty/no-legal-use disclaimer; no standard open-license identifier. Schema overlaps with GRIIDC conceptually on analyte/result/unit, sample time, matrix, depth, station and QA fields; analyte equivalence remains unverified. | Broad regional samples table, diverse matrices/taxa and no metadata-only evidence of a relevant shoreline cohort or usable temporal replication. Requires a separate metadata-only cohort identification step before any rows are considered. |
| NOAA DIVER ERDDAP Great Lakes `cubes_fact_samples_greatlakes` | **Pending** | Metadata title/summary identify “Samples, Great Lakes”; no global time bounds, sample count, or candidate-specific study coverage in metadata. | Same 179 columns, names and order as the Northeast endpoint. Result and sample-depth units are record fields; date and trip dates are epoch seconds; coordinates are degrees north/east. | Same descriptor fields as Northeast. No metadata proof of the particular matrices, repeated sampling, or shoreline treatment subset. | Same free-use/no-warranty/no-legal-use wording, with no standard open-license identifier. Metadata schema is identical to Northeast; cross-region observations are not evidence of independent cohorts or harmonised study designs. | Broad mixed-sample table; direct oil-spill shoreline relevance and temporal support not established by descriptors. Further metadata-only cohort scoping is required. |

## Schema overlap (metadata only)

The two ERDDAP endpoints have identical 179-column schemas. Their descriptors provide sample/station identifiers, dates and coordinates, matrix and measurement-basis fields, analyte/result/unit fields, method, qualifier, detection/reporting-limit and review/validation fields, plus depth, replicate and composite descriptors. GRIIDC’s landing page independently describes PAH, soil TPH, PAH:hopane, dose, stems and sampling month. This is conceptual overlap only: the GRIIDC column dictionary was not available, ERDDAP’s reported unit/depth-unit values are per-record fields, and no chemical-name/unit/depth crosswalk was verified. EDI schema overlap cannot be determined from the blocked package metadata.

## Integrity and file inventory

Only two compact ERDDAP metadata-descriptor JSON files were acquired under `data/raw/`. Both came from ERDDAP `/info/{dataset}/index.json` endpoints, which expose dataset and column descriptors rather than observation rows:

| File | SHA-256 (raw bytes) | Content |
|---|---|---|
| `data/raw/noaa_diver_erddap_cubes_fact_samples_northeast_info.json` | `28fe7bfae92d7d521e5368704afb182d486fb81eda199f9503684968df49bff4` | Northeast dataset metadata and 179 column descriptors |
| `data/raw/noaa_diver_erddap_cubes_fact_samples_greatlakes_info.json` | `3aa61ed0291497e80678d226fa25161b5816cef050429bc28043ee0e5c9008a9` | Great Lakes dataset metadata and 179 column descriptors |

No GRIIDC or EDI package/data/dictionary file was acquired. No other candidate files were written to `data/raw`.

## Claim limits and stop

These are metadata/schema qualifications only. They do not establish that any candidate contains eligible repeated shoreline observations, comparable PAH analytes, a harmonisable dry-weight basis, verified station coverage, or independently usable treatment/control contrasts. Do not infer concentrations, trends, treatment effects, transfer performance, or prediction skill. Stop here; no Phase 2/3 advancement is authorized by this report.

## Access-event disclosure for any later phase

Before the strict-gate reminder, this agent opened `docs/DATA_ACQUISITION.md`, `research_notes/Public data for shoreline transfer/chemistry.md`, and selected source-catalogue descriptions. Those materials included summaries of analyses/results for unrelated cohorts. No such values are quoted or used here, and they provide no qualification evidence. No target-candidate outcome rows or values were accessed. The separately reported earlier orchestrator access event must also be transparently disclosed in Phase 2; neither access event may be used as evidence.

## Source/provenance record

- GRIIDC landing page: <https://data.griidc.org/data/Y1.x114.000:0003>; DOI <https://doi.org/10.7266/N7W66HRW>; landing-page metadata only.
- EDI package pages: <https://portal.edirepository.org/nis/mapbrowse?packageid=edi.2258.1> and <https://portal.edirepository.org/nis/mapbrowse?packageid=edi.2024.1>; portal presented a human-verification screen. PASTA metadata requests returned HTTP 403. No bypass attempted.
- NOAA Northeast descriptors: <https://pub-data.diver.orr.noaa.gov/erddap/info/cubes_fact_samples_northeast/index.json>.
- NOAA Great Lakes descriptors: <https://pub-data.diver.orr.noaa.gov/erddap/info/cubes_fact_samples_greatlakes/index.json>.
- ERDDAP metadata retrieval date: 2026-12-07. Descriptor files hashed as exact raw bytes after acquisition.
