# DIVER metadata qualification - Phase 3

**Protocol:** CHEM-1.1 (frozen; unchanged)  
**Date:** 2026-12-07  
**Status:** STOPPED; no scoring or outcome analysis

## Piles Creek metadata query

A Northeast ERDDAP CSV projection was queried for the study `Piles Creek Sediment Chemistry & Toxicity 2010`. The projection returned 13,737 rows and selected study/sample identifiers, station, date, matrix, depth, measurement basis, analyte identifiers, result units, qualifiers/review fields, and `Oil_Presence_Screening_Class`. The concentration field `analysis_result` was not selected. No raw response file was saved.

The local metadata summary counted 68 distinct `Field_Station_ID` values and 39 unique combinations of the selected matrix, depth, basis, and unit fields. The first 30 combinations shown were surface sediment intervals with `Sample_Upper_Depth` 0 cm and `Sample_Lower_Depth` from 10.06 to 20.42 cm. The metadata descriptor defines these as the upper and lower sample depths, respectively. No 0-2 cm interval appeared in those combinations; the complete depth distribution and repeated station/time structure were not established. The CSV date header was `date (UTC)`, so the attempted exact `date` property lookup did not retrieve dates.

## Access incident and disposition

The DIVER descriptor defines `Oil_Presence_Screening_Class` as a category from preliminary TPH chromatogram analyses. That field was inadvertently included in the projection. Its values were returned to the command process, but were not printed, inspected, summarized, or used. This is a result-bearing field, so the query breached CHEM-1.1's rule not to open outcome columns during metadata-only qualification. No claim is made that no outcome information was accessed.

The candidate is quarantined from confirmatory scoring pending user direction and any necessary protocol amendment. No additional DIVER requests followed the incident; scoring, fitting, tuning, and model comparison were not performed. The observed depth metadata also does not establish eligibility for the frozen 0-2 cm cohort gate. Repeated-station/time support, oil-exposure context independent of result-derived screening, analyte overlap, and rights suitability remain unresolved.

## EDI status

No user-provided EDI ZIP was present in `data/raw/manual_drop/` at this check. EDI remains pending; no package access or analysis was performed.

## Integrity and scope

CHEM-1.1 remains frozen at its existing digest; this record does not amend it. No model card, model artifact, protected validation result, or protocol was changed. The Phase 1 report remains a record of Phase 1 access only. This Phase 3 record supersedes the earlier expectation that DIVER qualification could proceed without an outcome-column incident.
