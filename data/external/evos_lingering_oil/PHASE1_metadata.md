# Track C Phase 1 — local EVOS metadata

Metadata-only inventory. No EVOS CSV data rows were read, no raw files were changed, and no data were copied.

## Provenance and access

- Dataset DOI `10.24431/rw1k1h`: *Lingering Oil Measurements, Site, Sample, and Photographic Data from Prince William Sound, 2015, Gulf Watch Alaska Lingering Oil Component*. Local provenance note identifies DataONE as the retrieval route and says the source record did not state a licence. The ISO record describes the 2015 survey and CSV tables for sites, samples, chain of custody, gravimetric oiling, and analyte composition.
- Dataset DOI `10.24431/rw1kaio`: *Lingering Oil Assessment Methodology for Prince William Sound Beach Segments, 2015–2025*, version dated 2026-06-11 in the local record. The record identifies the package as draft agency analysis and does not state a licence. No additional acquisition was attempted.
- Existing files are under `2015_survey\` and `synthesis_2015_2025\`. Local `SOURCE.md` records provenance and prior checksums; those checksums were not recomputed here.

## Schema check (headers and data dictionary only)

Header-only CSV inspection found:

- `2015_survey\2015_LingeringOil_ChainOfCustody_samples.csv`: sample/project, collection, location, matrix, and custody fields.
- `2015_survey\2015_LingeringOil_Gravimetric_Data_final.csv`: site/pit, mass, oil proportion, type, and total-PAH fields.
- `2015_survey\2015_LingeringOil_OilComposition-MDLfiltered.csv`: sample metadata and analyte columns.
- `2015_survey\2015_LingeringOil_Site-Info.csv`: site/location, oiling-history, shore-type, and sampling-summary fields.
- `2015_survey\2015_LingeringOil_Survey_Data_final.csv`: site/date, column/depth, distance, and notes fields.
- `synthesis_2015_2025\EVOS_2026_Lingering_Oil_Status.csv`: assessment-unit identifiers, categories/parameters, tier-status and reason fields, and geometry measures. `Data_Dictionary_rw1kaio.xml` is the available feature dictionary.

The schema supports considering the 2015 survey as a potential Prince William Sound lingering-oil comparator, subject to licence and draft-status resolution. It does not by itself establish an eligible mangrove endpoint or a transfer claim. No persistence interval, recovery value, status value, or other observation was inspected.

## Qualification

**Candidate, metadata-only; not admitted for analysis.** Licence is unstated in the local provenance record; the 2026 synthesis is identified as draft. Resolve reuse terms and version/status before any later authorized use. Phase 1 only.
