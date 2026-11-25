# Refugio qualification for an external test of the DWH soil PAH decline model

Metadata-only qualification, 25 November 2026. Reproduce with `python -m validation.refugio_qualification`. Outputs are in
`results/refugio_qualification/`: `attrition.csv`, `field_audit.csv`, `panel_by_sample.csv`, `qualification_record.json`
and `summary.txt`. The `Analysis_Result` column was never read. Detection limits and TOC were checked for presence only.
Nothing was fitted or scored, and no registry state changed.

This follows the Alaska closure (`docs/EVTHD_PAH_QUALIFICATION.md`: A and B not eligible), as the fallback named in
`reports/Public data for shoreline transfer.md`.

**Decision: not eligible.** Neither the full frozen model (A) nor a frozen class-rate forecast against persistence (B) can
be evaluated. **The chemistry transfer track stops here** with a recorded data gap.

## Source

- **Publisher:** NOAA DIVER Explorer export, *Refugio State Beach - American Pipeline*, NRDA laboratory results. The query
  was generated on 2020-04-21 and the dataset updated on 2020-04-15, per the README.
- **Retrieval:** anonymous HTTPS, HTTP 200, no redirect, 25 Nov 2026 16:31 UTC.
- **URL:** https://www.diver.orr.noaa.gov/documents/20233/228209/DIVER_Explorer_Refugio_DARP_All_NRDA_Chemistry_Analysis_Results_2020_04.zip/df1a4d25-ff33-26da-2d2d-5ca1a845faa3
- **Bytes:** 959,957, matching Content-Length. Server Last-Modified: 24 Apr 2020.
- **SHA-256:** `96e3628231ae08f70ceaf33bf98dca09e043dc5f4ef18bc60a7301d540f0834c`. All ZIP CRCs pass.
- **Storage:** the raw ZIP and `retrieval_log.json` are kept in gitignored `data/raw/refugio_diver/`.
- **Contents:** one 34 MB CSV (38,077 rows, 70 columns, the same DIVER schema as the DWH training files), ISO 19115
  metadata, an InPort record and a qualifier-code workbook.

## Attrition (unit: sample; station = `Station-Site`; visit = station × date)

| Step | Samples | Stations | Stations with ≥2 visits | Removed (incompatible) | Unknown |
| --- | ---: | ---: | ---: | ---: | ---: |
| Samples with PAH results | 504 | 163 | 26 | — | — |
| Sediment, not oil | 25 | 11 | 1 | 479 (tissue, water, oil) | 0 |
| Salt-marsh habitat | 5 | 3 | 0 | 20 (Beach 17, Subtidal 3) | 5 (`Not Defined`) |
| Dry basis, ppb | 5 | 3 | 0 | 0 | 0 |
| Dates in DWH support (0.969-3.644 yr = 2016-05-08 to 2019-01-08) | **0** | 0 | 0 | 5 (all May-June 2015) | 0 |

The strict cohort (unknowns removed) is empty from the habitat step onward.

**Provisional check, ignoring habitat and oiling class altogether:** 11 in-support sediment samples (all labelled
"Beach") at 6 stations, with **0** stations visited twice.

## What is compatible, and what is not

**Compatible with the DWH inputs:**
- persistent `Station-Site` ids;
- dry-weight µg/kg for all sediment PAH;
- `Qualifier_Code` and `Detection_Limit` for censoring;
- a TOC column;
- sample depth intervals in cm;
- the full 58-compound panel, reported for all 25 sediment samples.

**Incompatible:**
- **Habitat:** no salt-marsh soil. PAH samples are beach, subtidal, rocky intertidal, surf-zone or undefined sediment,
  tissue, water and oil, and no sample uses the Soil collection matrix.
- **Time:** no sediment station has an anchor and a later visit inside the model's time support.

**Unknown:** SCAT oiling class; the export has no oiling field.

## Decisions

- **A, full frozen model: no.** 0 stations, 0 repeat visits. Blocked by:
  - habitat outside scope;
  - no repeat visits in support;
  - no oiling class;
  - the DWH non-detect imputation, which cannot be replayed at an unseen campaign (see the EVTHD record).
- **B, frozen class rate against persistence: no.** 0 stations, 0 repeat visits. Blocked by:
  - habitat outside scope;
  - no defensible class k without an oiling class;
  - no anchor-and-later-visit pair inside the time support. This holds even if habitat and class were ignored.
- **C, blocking fields:** `Habitat_Type` (incompatible), `Date` per `Station-Site` (no in-support repeats) and the missing
  oiling class.

## Reuse and independence

- **Model development:** none. `pah-decline-v1` uses only DWH DIVER files.
- **Literature evidence:** no Refugio, Plains or Line 901 source in `data/knowledge`, `src`, `models` or `validation`.
