# Public chemistry data for transfer testing

## Which external chemistry archive is easiest to use?

### Takeaway
Start with the Gulf of Alaska 1989–2014 Exxon Valdez Trustee Hydrocarbon Database CSV export already present in the repository. Its measured target, matrix and support still require qualification. [NOAA database record](https://www.fisheries.noaa.gov/inport/item/17283)

### Cited Findings
- The repo has source checksums and a replayable anonymous DataONE downloader. PAH.csv is 5,525,560 bytes and Sample.csv is 1,500,015 bytes as published. Metadata, collection-method and non-EVOS exclusion files exist. Use local verified files first. [Acquisition manifest](../../data/external/evthd_goa/SOURCE.md) · [PAH CSV resolver](https://cn.dataone.org/cn/v2/resolve/urn%3Auuid%3A5cde46ff-2e8e-4f40-97a1-eb4c4851f22f) · [Sample CSV resolver](https://cn.dataone.org/cn/v2/resolve/urn%3Auuid%3A5f57c5d3-65f2-4d46-83f5-67f8104c62dd)
- The source includes sediment, seawater and tissue. The DWH model concerns oiling-class-specific decline of the soil PAH sum in marshes, held out by station within one spill. [NOAA](https://www.fisheries.noaa.gov/inport/item/17283) · [Model card](../../models/pah_decline_v1.json)

### Inferences
- Metadata-only audit should identify persistent station IDs, known habitat, sediment depth, dates since spill, comparable analytes including alkyl homologues, dry-weight units, detection limits, laboratory flags, treatment history, oil source, class crosswalk and original input availability. Alaska samples from gravel shores or subtidal sediments support a separately labelled sensitivity experiment at most. Freeze censoring, repeated-station holdouts, baseline and eligibility rules before accessing concentrations. Preserve the model's temporal support and covariate assumptions. A baseline anchored at first measured concentration and a fixed class decay rate tests a rate-transfer rule only.

### Gaps
- No contemporary file download test was made for the Alaska URLs. Reuse terms, qualifying station counts and habitats are unresolved. No outcome values were read.

## Which new source supplies a public package for another spill?

### Takeaway
Refugio Beach, California, has a machine-downloadable NOAA ZIP. Give its all-chemistry package a low-cost schema check only if practical. [NOAA Refugio index](https://www.diver.orr.noaa.gov/web/guest/refugio-beach)

### Cited Findings
- The publisher lists direct ZIPs alongside explorer queries. The all-results asset returned an application/zip content-type response to the browsing tool, which does not support binary rendering. The page lists specific subsets for porewater and tissue. [All-chemistry record](https://www.fisheries.noaa.gov/inport/item/59291) · [Direct ZIP](https://www.diver.orr.noaa.gov/documents/20233/228209/DIVER_Explorer_Refugio_DARP_All_NRDA_Chemistry_Analysis_Results_2020_04.zip/df1a4d25-ff33-26da-2d2d-5ca1a845faa3)

### Inferences
- Park the source if its archive lacks appropriately repeated, comparable marsh-soil observations. Neither porewater concentration nor animal tissue concentration can substitute for dry-weight soil mass concentration.

### Gaps
- ZIP byte size, integrity and qualifying station coverage unverified.

## Which apparent alternatives should be screened out?

### Takeaway
Several easy assets describe the wrong endpoint or offer pooled rather than station-level records.

### Cited Findings
- The EVOS 2015 survey has 26,680-byte oil-composition CSV and pit/location information with recorded MD5 checks, but this release covers one survey. Segment-status summaries in the separate 2015–2025 synthesis use a different endpoint. [Survey DOI](https://doi.org/10.24431/rw1k1h) · [Synthesis DOI](https://doi.org/10.24431/rw1kaio) · [Repository acquisition notes](../../data/external/evos_lingering_oil/SOURCE.md)
- The repository documented HTTP 401 for 11 EVOS gravel-beach bioremediation CSVs, and IV-1 documented that the Hebei Spirit tables pool stations and habitats. [Pilot metadata](https://cn.dataone.org/cn/v2/resolve/df35f.14.20) · [Prior access tests](../../data/external/evos_bioremediation_pilot/SOURCE.md) · [IV-1 determination](../../docs/INTERNATIONAL_VALIDATION_PROTOCOL.md)

### Inferences
- No email-dependent acquisitions. Do not count overlapping EVOS releases as independent spills. The Alaska database is an alternative spill to DWH for qualifying endpoints, not a basis for a general cross-spill performance claim after one test.

### Gaps
- No immediately usable independent treatment-effect or marsh PAH cohort proven by this search. Search engine snippets included published aggregate chemistry findings. Mark such sources as previously seen at aggregate level when applicable.
