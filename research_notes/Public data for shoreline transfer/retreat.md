# Public physical marsh-edge datasets

## Which regional sources have easy downloads?

### Takeaway
Start with a single small GPS shoreline file. On November 25, anonymous curl HEAD requests returned HTTP 200 and ZIP content type for all three assets below. No observations or ZIP bodies were retrieved.

### Cited Findings
- Grand Bay GPS-survey-derived marsh-edge lines 2013–2020 have a dedicated 228,058-byte ZIP, including vector lines and the associated survey date attribute. The published data are distinct from satellite and aerial imagery products. [USGS metadata](https://cmgds.marine.usgs.gov/catalog/spcmsc/Shorelines_GPS_2013_2020_metadata.html) · [exact file](https://coastal.er.usgs.gov/data-release/doi-P9W8TNQM/data/Shorelines_GPS_2013_2020.zip)
- The comprehensive Point Aux Chenes/Grand Bay shoreline-change package is 13,839,586 bytes. The file with `_1848_2023` in the URL from the metadata returned HTTP 404. The release page's shorter filename works. It includes transects and derivative rates that use observations through the end of the record, so select source layers only. [Release](https://coastal.er.usgs.gov/data-release/doi-P1HZES2R/) · [working ZIP](https://coastal.er.usgs.gov/data-release/doi-P1HZES2R/data/Shoreline_change_analysis.zip)
- A 146,841-byte Grand Bay five-site GPS CSV package covers October 2020–January 2023. Features include top and bottom of scarp, shoreline, sedimentation plots and sensors. Check repeat location, date and feature definition in the schema. [Metadata](https://cmgds.marine.usgs.gov/catalog/spcmsc/GB_Elevation_2020_2023_Metadata.html) · [ZIP](https://coastal.er.usgs.gov/data-release/doi-P13VT3ET/data/GB_Elevation_Data_2020_2023.zip)

### Inferences
- The three products can contain the same marsh reaches/surveys. Group by geographical site, survey campaign and underlying source, irrespective of DOI. Start with one feature measured using one method in the small GPS file. A Mississippi/Alabama GPS-edge test targets additional mapped retreat. A separate benchmark would be needed for a Louisiana NAIP 100 m edge-loss rate. Verify oiling, treatment and disturbance histories before any spill-relative interpretation.

### Gaps
- Uninspected outcomes, actual temporal coverage per site, per-position uncertainty and eligibility for 1–4-year leads. Disturbance histories and information available at the forecast cutoff require qualification.

## Is an international file actually reachable?

### Takeaway
The Guadalete estuary in Spain offers a small international mapped-shoreline candidate. Check dates and geometric inputs before deciding whether it can supply an eligible temporal comparison.

### Cited Findings
- The Zenodo API lists a DSAS ZIP, 602,458 bytes, md5 `b6da86df765a6b86f1934949f484f9d8`. An anonymous HEAD returned 200, length 602,458. The release lists processed GIS layers (233,254,481 bytes) and raw data (3,042,242,283 bytes), so the raw archive need not be the starting point. The repository handoff records release-level CC BY 4.0 and potential third-party imagery constraints. [Release metadata](https://zenodo.org/api/records/24279815) · [DSAS ZIP](https://zenodo.org/api/records/24279815/files/03_DSAS_Analysis_north_GuadaleteRiver.zip/content)

### Inferences
- Treat it as a distinct estuary and proxy edge. Derivative rates alone cannot score a frozen forecast against future positions. Confirm dates, units, repeated transects and observation error before selecting an interval. No independent spill or remediation comparison has been established.

### Gaps
- The small archive's specific position fields, actual matched leads and individual source-image rights were not examined.

## Which near matches merit exclusion or deferral?

### Takeaway
An archive rich in wetland or erosion observations can still measure the wrong quantity. Check metadata before downloading.

### Cited Findings
- UK salt-marsh CBESS records vertical elevation and sedimentation, while the Netherlands/Belgium/UK synchronized marsh–mudflat data measure bed-level change. Neither variable supplies horizontal movement of the marsh edge. [EIDC](https://catalogue.ceh.ac.uk/documents/b71f1244-3bc2-4b52-bf64-f3e479860e28) · [Multisite dataset authors](https://essd.copernicus.org/articles/13/405/2021/)
- Virginia's NFWF Wachapreague pin catalogue describes marsh-edge position at restoration locations. Its public API returned HTML rather than a resource JSON during this check. [NFWF catalogue](https://resiliencedata.nfwf.org/dataset/erosion-pins)
- Great Marsh researchers collected RTK-GPS edge surveys. Resolving the NCEI 0276236 downloads was unsuccessful in this check. [Great Marsh study](https://www.nature.com/articles/s41598-023-30042-y)

### Inferences
- Defer sites lacking a verified download route. An engineered oyster reef site would also require structure/treatment history for a natural-retreat test.

### Gaps
- Public raw-position access for the Massachusetts and Virginia candidates remains unresolved here.
