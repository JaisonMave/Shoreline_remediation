# Regional shoreline-model expansion: candidate screen and handoff

**Status:** a field-transect protocol is frozen and source qualification remains pending. No new site model has been fitted, validated, registered, or added to the production decision pathway.

## Purpose and claim boundary

Identify a second salt-marsh location with traceable public data that could support an assessment comparable in rigor to Bay Jimmy. The current lead is a **same-spill geographic-transfer candidate**, not an independent-spill validation. Do not describe it as proof of cross-spill generalisation or operational validation.

Published aggregate results from the candidate study were encountered during this screen. A later analysis using its source data cannot be presented as blind or preregistered confirmation. Any future benchmark must disclose this prior exposure and remain exploratory unless an independent, unseen validation dataset is obtained.

## Candidate screen

### Lead: Mississippi and Alabama Coastal Wetland Vegetation sites

Silliman et al. (2016) describe the Deepwater Horizon Coastal Wetland Vegetation survey across 103 mainland herbaceous salt-marsh sites: 77 Louisiana sites and 26 additional Mississippi/Alabama sites. The latter were added in spring 2011. The published methods describe a spring 2011 reference measurement for these sites and repeat marsh-edge measurements in fall 2011, fall 2012, and fall 2013. Four of the Mississippi/Alabama sites were missing fall 2011 data. Teams measured the distance from an inland stake to the current marsh edge along a transect perpendicular to the shoreline. Site-level completeness, stable identifiers, exact state allocation, and record-level units remain to be verified in the underlying source.

Primary sources:

- [Silliman et al. 2016, open article](https://pmc.ncbi.nlm.nih.gov/articles/PMC5040145/), DOI [10.1038/srep32520](https://doi.org/10.1038/srep32520).
- [NOAA repository record](https://repository.library.noaa.gov/view/noaa/27618).
- [NOAA DIVER DWH data page](https://www.diver.orr.noaa.gov/deepwater-horizon-nrda-data/), which describes public query and download access.
- [NCEI DWH shoreline archive index](https://www.ncei.noaa.gov/data/deepwater-horizon-diver-system/archive/Shoreline/), which lists CWV and topographic data packages, including the [Coastal Wetland Vegetation Plan](https://www.ncei.noaa.gov/data/deepwater-horizon-diver-system/archive/Shoreline/CoastalWetlandVegetationPlan/) and [RTK Topographic Data](https://www.ncei.noaa.gov/data/deepwater-horizon-diver-system/archive/Shoreline/RTKTopographicData/) directories.
- [NCEI accession 0163814 metadata](https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.nodc:0163814) describes DWH shoreline/ERMA data and coastal-wetland vegetation sites for 2010–2015.

**Qualification is not complete.** The paper's supplementary file provides summary tables, not confirmed site-level observations. The DIVER page establishes public access, but not a clear open redistribution licence. The initial screen did not confirm that an available file contains repeated marsh-edge distances with stable site IDs, state, dates, and a usable reference/datum. The later user-authorized acquisition and protocol stage is documented below; redistribution rights remain unresolved.

### Other screened leads

- **Sea Empress, Milford Haven, Wales:** Natural Resources Wales metadata describes a salt-marsh survey and vegetation mapping, but the screen found no repeat marsh-edge series or direct data download; access is conditional and requires an NRW licence. It is not currently a qualifying open-data alternative. Source: [NRW record NRW_DS109884](https://metadata.naturalresources.wales/geonetwork/srv/api/records/NRW_DS109884).
- **1991 Gulf War spill, Saudi Arabian Gulf coast:** literature describes repeated intertidal surveys, but no open site-level marsh-edge dataset or reuse terms were confirmed.
- **Erika and Prestige:** literature leads exist, but the screen did not verify downloadable, site-level, repeat marsh-edge data.
- The existing Ram Island, Amoco Cadiz, and Hebei Spirit cases remain unsuitable as a substitute: their documented endpoint, training-overlap, or data-access limitations remain in [the international validation handoff](./INTERNATIONAL_VALIDATION_HANDOFF.md).

## Compatibility and independence findings

- `edge_loss_v1` predicts NAIP-derived land loss for a **100 m marsh-edge cell** within its Louisiana/DWH scope. The candidate paper measures field-transect displacement in metres. These are different spatial supports and must not be pooled or scored as if they were the same endpoint. A direct validation claim requires a defensible mapping protocol or a separate field-transect model.
- `pah_decline_v1` uses DWH soil chemistry from 200 stations across the northern Gulf, including Mississippi and Alabama. A DWH subset cannot be called independent for that model until station/source overlap is audited.
- The vegetation-recovery evidence includes DWH studies, including Silliman-linked evidence. Reusing the same source does not constitute independent validation of that evidence.
- The repository already cites Silliman et al. 2016 in [`literature_sources.csv`](../data/knowledge/literature_sources.csv) and literature-effect records E015/E016 in [`literature_effects.csv`](../data/knowledge/literature_effects.csv). The dataset is therefore not a blind, wholly unseen source for the platform.
- A same-spill Mississippi/Alabama test could support only a carefully scoped **within-DWH geographic transfer** or an explicitly exploratory local model. It cannot establish independent-spill performance. No treatment-effect model is admissible without documented comparable treated and untreated groups and treatment histories.

## Initial screen decision and next task (historical)

**Current decision: no-go for data fitting, model validation, or registry promotion.** The Mississippi/Alabama CWV programme is the strongest candidate lead, but its site-level marsh-edge records and rights of reuse have not been verified. This is a data-qualification stop, not evidence that the site is scientifically unsuitable.

Next:

1. Inspect the NOAA DIVER Explorer export schema and the NCEI archive metadata/package manifests for the CWV source. Verify whether the field observations contain repeated marsh-edge distances, stable transect/site IDs, state/location, survey dates, units/reference position, and quality flags. Use metadata only until a protocol is frozen.
2. Read the NCEI/DIVER use constraints and determine whether derived values and any source files may be redistributed. If the records or rights are unavailable, send a documented data request to NOAA/NRDA custodians or the study authors; do not claim the dataset is open.
3. If suitable records are available, draft and freeze a versioned protocol before opening site-level outcomes. Declare the prior publication exposure; define the target as field-transect retreat, keep it separate from NAIP cell loss, and predefine site-held-out comparisons with persistence and any defensible local-rate baseline. Obtain owner agreement on useful error/bias thresholds before scoring.
4. Proceed to a local experimental model only if independent sites, comparability, and data volume support it. Otherwise report an evidence gap/abstention. Any future registry promotion requires an independent validation set and the existing governance gates.

## Metadata and reuse gate: 25 November 2026

**Decision at that gate: NO-GO / data request.** The seasonal archives are discoverable, and a 2012
field-form description supports the proposed measurement concept, but the actual package
schema, stable crosswalk and applicable reuse/redistribution terms remain unverified. This
is a qualification stop, not proof that the data or rights do not exist. Do not access
site-level outcomes. No protocol has been drafted or frozen in this stage.

### Evidence table

| Required item | Status and evidence |
| --- | --- |
| Site/transect IDs and crosswalk | **Not verified.** The [plan manifest](https://www.ncei.noaa.gov/data/deepwater-horizon-diver-system/archive/Shoreline/CoastalWetlandVegetationPlan/DWH_DIVER_Shoreline_CoastalWetlandVegetationPlan_ArchivePackageContents_c20181114.txt) names seasonal `about/` metadata, field-definition and valid-values files and a fall-2012 `...herbaceoussitesetupfall2012.csv` feed, but names alone do not establish keys or cross-season joins. These embedded artifacts were not retrieved. |
| Repeat dates and frequency | **Published design verified; record dates not verified.** [Silliman et al., field methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC5040145/) describes a spring 2011 MS/AL datum and follow-up in fall 2011, fall 2012 and fall 2013. Exact site/transect dates and frequency in the package are unknown. |
| Edge distance, units and reference | **Published measurement verified; package field unverified.** The [paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC5040145/) describes a shoreline-perpendicular line and distance from the inland stake to the current edge. Search-indexed excerpts of the official [fall-2012 CWV protocol and blank field forms](https://www.fws.gov/doiddata/dwh-ar-documents/912/DWH-AR0015637.pdf) identify `Distance from Inland Stake to Marsh Edge` and say to record it in meters; only excerpts were inspected, not the complete protocol. This does not establish a DIVER column, unit consistency in other seasons, sign convention, stake replacement/datum continuity or measurement precision. |
| Geographic coverage | **Published coverage verified; package coverage unverified.** The [paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC5040145/) describes 26 additional Mississippi/Alabama mainland herbaceous marsh sites; their state allocation, locations and linkage to archive records are not verified. |
| Missingness and quality | **Published missingness verified; package QA not verified.** The [paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC5040145/) reports four MS/AL sites missing fall 2011 measurements. Quality flags, missing-value codes, survey-level completeness, stake-loss handling and QA documentation were not found in an accessible package dictionary. |
| Archive availability | **Indexes verified; contents and delivery not verified.** NCEI lists seasonal field-observation tar files and manifests for [spring 2011](https://www.ncei.noaa.gov/data/deepwater-horizon-diver-system/archive/Shoreline/CoastalWetlandVegetationPlanSpring2011/), [fall 2011](https://www.ncei.noaa.gov/data/deepwater-horizon-diver-system/archive/Shoreline/CoastalWetlandVegetationPlanFall2011/), [fall 2012](https://www.ncei.noaa.gov/data/deepwater-horizon-diver-system/archive/Shoreline/CoastalWetlandVegetationPlanFall2012/) and [fall 2013](https://www.ncei.noaa.gov/data/deepwater-horizon-diver-system/archive/Shoreline/CoastalWetlandVegetationPlanFall2013/). Filenames are not proof of actual survey dates or edge-distance content; notably the fall-2012 field-observation filename ends in `e20251009`, despite a `c20171128` creation token. The packages were not downloaded or opened. |
| Explicit use/reuse terms | **Unresolved.** [DIVER collection metadata C02070](https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.ncdc:C02070) says “All data is publicly available,” specifies a subset citation, and disclaims warranties. It does not explicitly state permission or a licence for redistribution, modification, derived products or commercial use in the reviewed text; absence of a found statement is not a prohibition. Its offline-only access notice conflicts with the browsable indexes; ask NCEI to clarify. The [ERMA accession 0163814](https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.nodc:0163814) is related but not established as the field-observation package's rights record. The article's licence does not establish data rights. |
| Prior-publication exposure | **Verified.** The [published analysis](https://pmc.ncbi.nlm.nih.gov/articles/PMC5040145/) uses CWV data, and aggregate outcomes were encountered during the earlier screen. A future study of this source is not blind or preregistered confirmation; it is at most exploratory within-DWH geographic transfer, not independent-spill validation. |

NOAA's current [DIVER data overview](https://www.diver.orr.noaa.gov/data-overview)
describes field observations and shared date and coordinate fields, and links a 2025
data specification. This is general DIVER documentation, not verification of the
2011–2013 CWV package schema or the completeness of those fields in its records.
The [plan-level manifest](https://www.ncei.noaa.gov/data/deepwater-horizon-diver-system/archive/Shoreline/CoastalWetlandVegetationPlan/DWH_DIVER_Shoreline_CoastalWetlandVegetationPlan_ArchivePackageContents_c20181114.txt)
also names `Appendix1B-FieldInfobyDataCategory_FieldObservations.csv`,
`Appendix2-ValidValues2017-09-14_ValidValues.csv`, `DIVERDataSpecs_wApps_09_2017.pdf`,
and package metadata and feature-catalogue XMLs. Their names are evidence of possible
documentation, not verified field definitions or a licence. No mixed data/schema file
was opened.

**Comparability prerequisites:** obtain metadata-only documentation for stable site
and transect identifiers and crosswalks, individual survey dates, edge field and units,
sign convention, original and replacement stake reference, coordinate reference,
precision, flags and missing-value codes. Establish how the 2011 MS/AL baseline and
missing fall-2011 visits would be handled before any outcome access. Field-transect
retreat is not interchangeable with `edge_loss_v1`'s NAIP-derived 100 m-cell land-loss
target. The separate DWH overlap concerns for `pah_decline_v1` and vegetation evidence,
and the treatment/control and treatment-history restrictions above, remain unchanged.

### Draft request — not sent

**To:** NCEI Customer Engagement Branch, `ncei.orders@noaa.gov`, or
[NCEI contact form](https://www.ncei.noaa.gov/contact), requesting referral to
NOAA OR&R/NRDA CWV custodians if appropriate. Contact details and ordering route are
from [C02070](https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.ncdc:C02070).

**Subject:** DWH CWV 2011–2013 marsh-edge metadata and data rights

Please provide metadata-only documentation and demonstrably blank field forms for
the spring 2011 and fall 2011–2013 Mississippi/Alabama mainland herbaceous CWV
field-observation packages. Please identify:

1. The exact archive feed, field or analysis identifier for the distance from the
   inland reference stake to the current marsh edge, its units, sign, reference
   position and measurement precision in each season.
2. The stable site and transect identifiers, state and habitat, and a documented
   cross-season DIVER-to-study crosswalk, including whether there is exactly one
   persistent transect per site. Supply exact visit dates and their documented
   fields or metadata-only date crosswalk.
3. Original and replacement inland-stake procedures, relocation records and
   evidence of reference continuity for each comparison; field-specific missing
   codes, quality flags, their meanings and any processing or QA procedures.
4. Available metadata-only site and interval histories of treatment, restoration,
   cleanup, construction and other disturbance, including how unknown or absent
   histories are distinguished.
5. Applicable use terms, attribution and third-party restrictions, including
   whether local analysis and redistribution of source files or derived results
   are permitted. Please clarify the seasonal archive links versus the collection's
   offline-access notice.

Please confirm whether the packages contain the repeated measurements and provide
document titles or version identifiers and relevant page or field references.
Do not send observation rows, populated forms or source data at this stage.

**Next precise task:** obtain the owner's approval before sending this request; review
the response and rerun the metadata/rights gate without accessing outcomes. Only if the
prerequisites are satisfied should protocol drafting and freezing be proposed as a
separately approved stage.

**Session record:** modified only this handoff; pre-existing README and changelog
changes were preserved. No observations, data files, model code, registry or frozen
protocol were changed. No software tests were relevant to this documentation-only
metadata gate. `git diff --check` passed; `git diff --no-index --check -- NUL docs\REGIONAL_EXPANSION_HANDOFF.md`
reported no whitespace errors (exit 1 for a nonempty comparison). The earlier
full-suite baseline remains as recorded below and was not rerun.

## User-authorized acquisition and protocol: 25 November 2026

The user authorized local acquisition despite unresolved reuse/redistribution terms,
selected **all listed packages** for spring 2011 and fall 2011–2013 (including
photographs, samples and related files), and selected **protocol first** before
opening site-level outcomes. Local acquisition is not a licence: do not redistribute
the archives or derived outputs unless applicable terms are established. Known
restrictions must be honored. Published aggregate outcomes had already been seen.

The four official seasonal indexes list 20 files totalling 55,132,076,225 bytes
(51.35 GiB). The user initially selected a background download of all packages,
but subsequently requested only the datasets needed for this work. The transfer
was stopped and all four photograph archives were marked intentionally skipped.
The four manifests, four field-observation archives and four related-file archives
(potential documentation sources) are complete by HTTP content-length check. Four
sample archives were also downloaded before the scope change and have been retained;
they are not required for the field-transect endpoint. A partial spring 2011
photograph archive was retained, not deleted. No download is running.

At the user's request, the 16 complete archives and manifests, including the
previously downloaded samples, were moved to the local Git-ignored
[`data/external/diver_dwh/cwv_2011_2013/`](../data/external/diver_dwh/cwv_2011_2013/)
directory with `download_inventory.json`. The partial, skipped photograph archive
and download logs remain in the session's `files/CWV_2011_2013_20261125/` storage;
the downloader is in its parent `files/` directory. The downloader honors
`skipped_by_user` and the recorded storage locations if restarted. SHA-256 was
compared before and after each move; this establishes move consistency, not
authenticity against a NOAA-provided checksum. The downloader does not open the
archives.

The new [CWV-1.0 field-transect protocol](./CWV_FIELD_TRANSECT_PROTOCOL.md)
was frozen before site-level outcome access; its exact-byte SHA-256 is recorded in
[the checksum file](./CWV_FIELD_TRANSECT_PROTOCOL.sha256). It defines the separate
field-transect target, sign, eligibility, missingness, persistence, Bay Jimmy transfer
and local-history comparisons. It does not authorize promotion or treatment-effect
claims. Operational error and bias limits remain pending owner agreement before
scoring. A site-held-out learned comparison requires a separately frozen addendum
with disclosure of any outcomes previously seen.

**New metadata-only evidence:** the spring 2011 `FieldObservations` archive's
`about/Appendix1B-FieldInfobyDataCategory_FieldObservations.csv` defines generic
`Station/Site`, `Date`, `State`, `Analysis`, `Analysis Result`, `Analysis Result
Unit`, `Review Status` and `Analysis-Qualifier Code` fields. Its
`about/..._origMD_feature_catalogue.xml` also describes `Station/Site`, `Date` and
`Analysis Result Unit`. The `about/..._metadata.xml` for each of the four seasonal
field archives describes unique records as the combination `Study Name`, `Station`,
`Date`, `Measurement ID`, `Replicate`, and `Analysis`. That is not evidence that
station or transect keys remain stable across seasons. These are generic DIVER
definitions, not proof that the CWV
edge-distance field exists, that records are complete, or that IDs persist across
seasons. The spring package's `about/..._metadata.xml` states `accessLevel: Public`,
provides a dataset-specific citation and says NOAA does not represent that use
would not infringe privately owned rights; it does not establish explicit
redistribution permission. Only metadata artifacts and archive member names were
read; no site-level outcomes were opened. The four seasonal feature catalogues
inspected did not identify a marsh-edge-distance field or a cross-season transect
crosswalk; this is a documented evidence gap, not proof of absence.

**Next qualification gate:** obtain or identify metadata-only CWV-specific field
definitions and blank protocols for the actual edge field, stable crosswalk, dates,
units/reference, stake continuity, missingness, QA and disturbance history. Stop
without outcome analysis if these are not established.
Unresolved redistribution terms alone do not block the user-authorized local work;
they do block redistribution pending clarification. Do not send the draft request
without permission. Report the package-download inventory and any incomplete
transfers separately from scientific qualification.

**Verification:** protocol SHA-256 matched its checksum; `git diff --check` passed
for tracked files, and `git diff --no-index --check -- NUL` reported no whitespace
findings for each of the three untracked documentation files. No software tests
were relevant to this documentation and data-acquisition stage; the earlier
full-suite baseline was not rerun. No site-level outcomes were inspected and no
model was fitted, scored, validated or registered.

## Metadata-only data qualification: 25 November 2026

**Decision: not qualified for outcome analysis.** The downloaded packages are
available locally, but the CWV-specific measurement schema, cross-season
site/transect crosswalk and reference continuity have not been established. These
are evidence gaps, not confirmed absence of the required fields or observations.
Unresolved redistribution rights are not by themselves blocking the user's
authorized local work, but remain a restriction on sharing pending clarification.

| Requirement | Evidence and qualification status |
| --- | --- |
| Seasonal candidate feeds | **Verified by filename only.** The four local `ArchivePackageContents_c20181114.txt` manifests in the [ignored CWV directory](../data/external/diver_dwh/cwv_2011_2013/) list herbaceous `feeds.shoreline_obsshorelineherbaceoussitesetup2011.csv`, `...sitesetupfall2011.csv`, `...sitesetupfall2012.csv` and `...sitesetupfall2013.csv`, respectively, within the field-observation archives. Filename presence does not establish a measurement column, population or valid join. These mixed observation tables were not opened. |
| Site/transect IDs and state | **Not qualified.** The fall-2012 `about/Appendix1B-FieldInfobyDataCategory_FieldObservations.csv` defines generic `Station/Site`, `State`, `Date` and `Measurement ID` fields; the archive metadata describes a composite record key as recorded above. Search-indexed excerpts of the official [fall-2012 CWV protocol](https://www.fws.gov/doiddata/dwh-ar-documents/912/DWH-AR0015637.pdf) say `Site ID` is assigned by NRDA Field Ops and referenced on datasheets and samples. Neither source demonstrates a stable cross-season DIVER-to-study or site-to-transect crosswalk, nor which sites are in each state. |
| Edge field, units and reference | **Published method partially verified; package schema not qualified.** The [paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC5040145/) describes measuring inland-stake-to-current-edge distance. Indexed excerpts of the [fall-2012 protocol](https://www.fws.gov/doiddata/dwh-ar-documents/912/DWH-AR0015637.pdf) label `Distance from Inland Stake to Marsh Edge` and direct recording in meters. The four `about/Appendix1B-FieldInfobyDataCategory_FieldObservations.csv` dictionaries contain no rows matching `edge`, `erosion`, `retreat`, `stake`, `transect`, `datum` or `shoreline`; this targeted search does not prove that the package lacks the endpoint. No CWV-specific edge column or cross-season unit documentation was found. |
| Dates and repeat frequency | **Published schedule verified; package-level joins and exact site dates not qualified.** [Silliman et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC5040145/) describes an MS/AL spring-2011 reference and fall visits in 2011–2013. The generic DIVER dictionary defines a day-level `Date` field; it does not establish completeness, actual dates or repeat measurements in the candidate feeds. |
| Stake continuity | **Not qualified.** Indexed [fall-2012 protocol](https://www.fws.gov/doiddata/dwh-ar-documents/912/DWH-AR0015637.pdf) excerpts instruct teams to record stake presence and replacement and describe conditions for replacing stakes. They do not establish, for these records, whether any reference was lost or restored consistently. Other seasons' procedures and precision remain unverified. Only search-indexed excerpts, not the full PDF, were reviewed. |
| Missingness and QA | **Not qualified.** The [paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC5040145/) reports four MS/AL sites missing fall 2011. The generic fall-2012 dictionary describes `Review Status` as the extent of quality review and `Analysis-Qualifier Code` as a result qualifier; `about/Appendix2-ValidValues2017-09-14_ValidValues.csv` lists review-status labels including `Not Defined`, `Not Validated`, `Reviewed` and `Validated`. These are DIVER-wide allowed labels, not evidence that these CWV records carry particular flags or meet the protocol's quality criteria. Missing codes, precision and treatment/disturbance histories remain unverified. |
| Availability and use | **Local acquisition verified; redistribution unresolved.** All four seasonal field-observation and related-file archives and manifests are present in the ignored directory. The spring package's `about/..._metadata.xml` supplies a citation, states public availability and disclaims guarantees regarding privately owned rights. No specific permission to redistribute source or derived files was established. |
| Exposure and endpoint | **Known limitation.** Published aggregate outcomes were seen before this protocol. Any future CWV work is exploratory within-DWH geographic transfer, not blind or independent-spill confirmation. The field-transect endpoint is not `edge_loss_v1`'s 100 m-cell NAIP loss target. |

The inspection used the four seasonal manifest filenames, the four field archives'
metadata-only `about/Appendix1B-FieldInfobyDataCategory_FieldObservations.csv` and
`about/Appendix2-ValidValues2017-09-14_ValidValues.csv` dictionaries, and the
previously reviewed metadata XMLs. A filename search for standalone protocol,
workplan, template, blank form, instruction, guidance, procedure or QA documents
in the four seasonal manifests found no matching document names; it does not
establish that no documentation exists elsewhere. No data-table headers or
site-level outcomes were opened.

**Next precise task:** with the owner's permission, send or otherwise use the draft
custodian request above to obtain metadata-only CWV-specific edge-field definitions,
the site/transect crosswalk, all-season datum/replacement procedures, missing-value
and QA rules, and treatment/disturbance histories. Reassess the CWV-1.0 gate before
opening outcomes. Obtain owner agreement on useful error/bias thresholds before
any scoring. No model fitting, scoring, validation or promotion is authorized by
this qualification result.

**Session record:** modified only this handoff; pre-existing worktree changes were
preserved. A metadata-only inventory check confirmed 12 of 12 required/supporting
files at their expected sizes and Git-ignored. The frozen protocol's SHA-256 matched
its checksum. `git diff --check` passed; `git diff --no-index --check -- NUL docs\REGIONAL_EXPANSION_HANDOFF.md`
reported no whitespace findings (exit 1 for a nonempty comparison). No software
tests were relevant to this metadata-only work, and the full suite was not rerun.

## Additional CWV metadata acquisition: 25 November 2026

The user selected CWV metadata, field definitions and crosswalks as the next
acquisition. Three publicly accessible source documents were obtained into the
local Git-ignored [CWV directory](../data/external/diver_dwh/cwv_2011_2013/):

- `DWH-AR0013385.pdf`: [2011 CWV sampling and monitoring plan](https://www.fws.gov/doiddata/dwh-ar-documents/912/DWH-AR0013385.pdf),
  101 pages.
- `DWH-AR0015637.pdf`: [fall-2012 CWV protocol addendum](https://www.fws.gov/doiddata/dwh-ar-documents/912/DWH-AR0015637.pdf),
  42 pages.
- `DWH_DIVER_Shoreline_CoastalWetlandVegetationPlan_ArchivePackageContents_c20181114.txt`:
  the [plan-level package manifest](https://www.ncei.noaa.gov/data/deepwater-horizon-diver-system/archive/Shoreline/CoastalWetlandVegetationPlan/DWH_DIVER_Shoreline_CoastalWetlandVegetationPlan_ArchivePackageContents_c20181114.txt).

The PDFs' first pages and indexed protocol excerpts establish their titles and
document type; the complete PDFs have not been screened for observation content.
The metadata-only plan manifest names `DataProcessingProceduresforCWV.docx` and
`DataProcessingProceduresforCWV.pdf` inside the [plan-level related-files package](https://www.ncei.noaa.gov/data/deepwater-horizon-diver-system/archive/Shoreline/CoastalWetlandVegetationPlan/).
Their contents, relevance to 2011–2013, and whether they mix documentation with
observations remain unverified; the package and documents were not opened.
`metadata_sources_20261125.json` records source URLs, expected byte lengths and
local SHA-256 fingerprints. These fingerprints are not publisher-supplied checksums.

**Status: partial acquisition; qualification still blocked.** A CWV-specific
DIVER edge-field dictionary and a stable site/transect crosswalk were not found.
Do not open outcome rows or proceed to scoring. The draft custodian request remains
unsent; obtain the owner's permission before contacting NOAA/NRDA. If the missing
metadata are obtained, reassess the existing protocol's qualification gate.
No redistribution permission was established.

**Session record:** modified this handoff and added the three ignored documents and
their ignored provenance inventory; existing worktree changes were preserved.
The three downloads passed length and local SHA-256 checks and were confirmed
Git-ignored. The frozen protocol checksum matched. `git diff --check` passed;
`git diff --no-index --check -- NUL docs\REGIONAL_EXPANSION_HANDOFF.md` reported
no whitespace findings (exit 1 for a nonempty comparison). No software tests
were relevant; no observation rows were accessed.

## Qualification of acquired CWV plans: 25 November 2026

**Decision: not qualified for outcome analysis.** Direct inspection of the
identified narrative and blank-form pages adds method evidence but does not
establish the DIVER field mapping, cross-season keys or actual site-level
reference continuity. Missing documentation is not proof that the data lack
these properties.

| Qualification item | Evidence from the acquired documents | Status |
| --- | --- | --- |
| Study scope and treatment history | The [fall-2012 addendum](https://www.fws.gov/doiddata/dwh-ar-documents/912/DWH-AR0015637.pdf), PDF page 3, distinguishes the Mississippi/Alabama addendum from a separate response-cleanup-sites addendum; page 4 describes post-Hurricane Isaac reconnaissance. The record-level site and treatment histories are not identified by these pages. | **Not qualified** for untreated or treatment-effect comparisons. |
| Field ID and survey date | The same addendum, PDF page 12, is a blank herbaceous site-setup verification form with `Site ID` and `Date`. The form is not a DIVER-to-paper site/transect crosswalk and does not establish exact record dates or cross-season ID stability. | **Method/form verified; archive joins unverified.** |
| Edge measurement and units | PDF page 12 labels `Distance from inland Stake to Marsh Edge` in `meters` and asks for transect length and bearing. The field-form label is not a verified DIVER column, nor evidence of unit consistency across all seasons. | **2012 form verified; archive mapping unverified.** |
| Datum and replacement | PDF page 12 asks whether initial shoreline, initial inland and fall-2012 marsh-edge stakes are present or absent and includes replacement responses. Page 4 says forward teams place a fall-2012 edge marker. Neither page proves that an individual inland datum remained fixed or was accurately restored across visits. | **Reference continuity unverified.** |
| Missingness and QA | The page-12 form instructs use of `NA` only when a plot was never established for certain **plot-stake** fields. This is not a general missing-value rule for edge distance or DIVER exports. No site-level QA flags, precision, or field-specific missing codes were established. | **Not qualified.** |
| Other seasons and schema | The [2011 plan](https://www.fws.gov/doiddata/dwh-ar-documents/912/DWH-AR0013385.pdf), PDF pages 3–4, lists survey procedures, a QA plan and spring-2011 datasheets; those datasheets have not been independently qualified here. The plan-level manifest names CWV processing documents but does not expose their contents or establish relevance to the four seasonal feeds. | **Not qualified.** |

This check read only selected plan narrative/table-of-contents pages, the identified
blank 2012 form, archive metadata and manifest filenames. No populated field forms,
data-table headers, site-level outcomes, model fitting or scoring were accessed.
The documents support a potential field-transect endpoint; they do not establish
equivalence with the 100 m-cell NAIP target or independent-spill validation.
The draft custodian request remains unsent. The next precise task is to obtain a
metadata-only CWV-specific schema and documented cross-season crosswalk, datum,
missingness/QA and disturbance histories, then rerun the gate.

**Session record:** modified only this handoff and preserved pre-existing worktree
changes. All three acquired-document local fingerprints and the frozen protocol
checksum matched. `git diff --check` passed; `git diff --no-index --check -- NUL docs\REGIONAL_EXPANSION_HANDOFF.md`
reported no whitespace findings (exit 1 for a nonempty comparison). No software
tests were relevant to this document-only qualification; no full suite was run.

## Metadata-only continuation and stop gate: 25 November 2026

**Decision: STOP before outcome access.** The current evidence does not establish
the CWV-specific archive mapping, persistent cross-season transect identity,
individual survey dates, inland-reference continuity or interval eligibility.
These are **not found or not verified**, not confirmed absent. No threshold,
data-preparation, fitting, scoring or promotion stage was reached.

| Source and scope | New or clarified evidence | Limitation |
| --- | --- | --- |
| [2011 sampling plan](https://www.fws.gov/doiddata/dwh-ar-documents/912/DWH-AR0013385.pdf), PDF pages 3–4 | The introduction identifies fall 2010, spring 2011 and fall 2011 as initial monitoring events; the contents list the transect-establishment and spring-2011 datasheet sections. A search-indexed method excerpt says one transect should be established at each site and describes stakes at transect ends. | The indexed excerpt's precise page and application to the target MS/AL records were not independently verified. A planned transect per site is not proof of persistent IDs, successful repeat surveys or datum continuity. The contents do not identify page ranges; no additional form was assumed blank. |
| [NOAA DIVER overview](https://www.diver.orr.noaa.gov/data-overview) and search-indexed excerpts of its [August 2025 environmental data specification](https://www.diver.orr.noaa.gov/documents/20233/52749/DIVER_Data_Specs.pdf/81f741f4-32b2-eb78-4476-4e7a5c03bc0c) | The overview describes generic core and category-specific fields. The indexed specification describes a generic field-observations key and warns that a station/site identifier may be standardized to database requirements. | This later generic specification does not establish the archived CWV edge field, a site-to-transect crosswalk or stability across seasons. It must not be used to replace the composite record key documented in the seasonal archive metadata. |
| [Plan-level archive index](https://www.ncei.noaa.gov/data/deepwater-horizon-diver-system/archive/Shoreline/CoastalWetlandVegetationPlan/) and its local manifest | The index lists a plan-level related-files archive; the manifest names `DataProcessingProceduresforCWV.docx` and `.pdf` within it. | Titles and archive paths do not establish that the documents are metadata-only, applicable to these seasons, or free of observations. Neither file nor the plan-level archive was opened or downloaded. |
| [NOAA field forms and guidance page](https://www.diver.orr.noaa.gov/field-forms-and-templates) | NOAA describes a general catalogue of field forms and guidance. | This page alone does not establish a CWV-specific 2011–2013 form or crosswalk; a current general template cannot be substituted for the historical package documentation. |

The draft request above now asks for field- and season-specific definitions,
crosswalks, visit dates, datum continuity, QA, precision, disturbance histories
and reuse terms without requesting observations. It remains **unsent**. The next
precise task is to obtain owner approval before contacting the custodians, obtain
the missing metadata-only evidence and rerun CWV-1.0's stop gate. Owner agreement
on useful error and bias thresholds is separately required before any scoring.

**Session record:** updated only `docs/REGIONAL_EXPANSION_HANDOFF.md`; the
pre-existing README, changelog and untracked protocol and checksum were preserved.
The branch was `model_v5_5`, latest commit `84f840d`. The 2011 plan review read
only its narrative contents and introduction; targeted public search results,
the NOAA overview, the forms overview and plan-level archive index were also
reviewed. No observation tables, populated forms, site-level outcomes or mixed
schema/observation files were opened. No new code or data was produced. This is
a metadata qualification stop, not scientific validation.

**Verification:** `git --no-pager diff --check` passed;
`git --no-pager diff --no-index --check -- NUL docs\REGIONAL_EXPANSION_HANDOFF.md`
reported no whitespace findings (exit 1 for a nonempty comparison);
`Get-FileHash -Algorithm SHA256 docs\CWV_FIELD_TRANSECT_PROTOCOL.md` matched the
recorded checksum. No software tests were run: 0 executed, 0 passed, 0 failed,
0 skipped; this was documentation-only work. The previous full-suite baseline
was not rerun.

## Alternative dataset discovery: 25 November 2026

This is a metadata-level candidate screen, not data qualification or scientific
validation. No candidate observation files were downloaded or opened. The CWV-1.0
gate remains blocked, and none of these datasets automatically satisfies that
protocol or authorizes use of its frozen baseline rules.

| Candidate | Potential use and evidence | Gaps and restrictions |
| --- | --- | --- |
| [Point Aux Chenes and Grand Bay, Mississippi/Alabama](https://doi.org/10.5066/P1HZES2R) | USGS supplies dated apparent shorelines, shorepoints and mapped transects for 1848–2023. Its [shoreline metadata](https://coastal.er.usgs.gov/data-release/doi-P1HZES2R/data/Shoreline_change_analysis_1848_2023_metadata.txt) describes repeat RTK-GPS shoreline surveys at 11 locations during 2013–2023, as well as imagery-derived shorelines. Strongest nearby candidate for a separate, regional shoreline-position study. | Not the fixed-stake CWV endpoint or automatically the `edge_loss_v1` 100 m-cell target. Coverage and dates vary; GPS points are interpolated between observations, and some historical products are restricted to the published transects. Audit DWH exposure and source/site overlap before any independence claim. The metadata requests USGS acknowledgement and notes WorldView imagery is subject to a Maxar special-use agreement; do not assume rights to that imagery. |
| Great Marsh, Massachusetts, NOAA NCEI accession 0276236 | The [published study's indexed methods](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9938853/) describe repeated RTK-GPS marsh-edge surveys at 12 sites during 2015–2020. A [data catalogue search](https://catalog.data.gov/dataset/salt-marsh-retreat-rates-and-hydrodynamic-data-for-the-great-marsh-in-massachusetts-which-compr) describes derived shoreline-retreat rates and model-estimated hydrodynamics. This is a geographically distinct candidate for a separately specified marsh-edge study. | The catalogue link returned 404 and the NCEI metadata endpoint timed out during this check, so a direct package download and applicable terms are not verified. Confirm dated positions rather than rates alone, site-level joins, uncertainty and treatment or disturbance history. It is not evidence of an independent oil spill. Search results exposed published aggregate model relationships, so any future use is not blind. |
| [Guadalete River, Spain](https://doi.org/10.5281/zenodo.24279815) | An open Zenodo release describes mapped marsh edges, transects and DSAS shoreline-change analyses for 1956–2022, plus GIS layers and source metadata. The [record metadata](https://zenodo.org/api/records/24279815) specifies CC BY 4.0. | The endpoint is mapped historical shoreline change, not field-stake retreat. It is not an oil-spill validation dataset on the evidence reviewed, and one estuary does not imply independent sites. Assess image dates, positional uncertainty and source-image rights before reuse; release-level licensing is not proof of third-party imagery rights. |
| [Sea Empress shoreline clean-up impacts, Wales](https://metadata.naturalresources.wales/geonetwork/srv/api/records/NRW_DS110342) | NRW describes a distinct 1996 spill, 23 surveyed sites, ecological observations and, at detailed sites, time-series photographs and cleanup dates/types. The metadata permits reuse with accurate source and copyright acknowledgement. | A PDF report is described, but a direct data download, repeated marsh-edge distances and comparable treatment/control groups were not confirmed. This is a potential ecological-evidence lead, not a qualifying retreat benchmark or demonstrated treatment-effect dataset. |
| [NFWF shoreline change data](https://resiliencedata.nfwf.org/dataset/erosion-pins) | Search-indexed metadata describes approximately one year of marsh-edge erosion-pin observations at locations with and without oyster reefs. It could be closer to a physical edge-distance endpoint than mapped rates. | The catalogue returned HTTP 403; location, data access, units, actual control comparability, treatment histories and rights remain unverified. Presence or absence of reefs alone does not establish a treatment-effect design. |

**Next precise task:** qualify the USGS Grand Bay source metadata and independently
dated GPS positions for a separately scoped regional analysis, while retaining the
CWV stop and seeking the approved CWV custodian request. Great Marsh is the
strongest geographically distinct retreat lead, subject to establishing accessible
source files and rights. A new endpoint and protocol must be defined before any
scoring; published results already encountered must be disclosed.

**Session record:** updated only this handoff. The branch was `model_v5_5`, latest
commit `84f840d`; pre-existing worktree changes and the frozen CWV files were
preserved. The discovery used public source metadata and indexed descriptions,
not source observation files. No code, data, model or registry was changed.
No software tests were run: 0 executed, 0 passed, 0 failed, 0 skipped. The prior
full-suite baseline was not rerun. `git --no-pager diff --check` passed;
`git --no-pager diff --no-index --check -- NUL docs\REGIONAL_EXPANSION_HANDOFF.md`
reported no whitespace findings (exit 1 for a nonempty comparison);
`Get-FileHash -Algorithm SHA256 docs\CWV_FIELD_TRANSECT_PROTOCOL.md` matched the
recorded checksum.

## Alternative datasets against CWV-1.0: metadata qualification

**Decision: none is qualified under CWV-1.0.** This is a comparison of documented
methods and eligibility, **not scientific validation or an outcome comparison**.
The frozen protocol specifies CWV mainland herbaceous sites in Mississippi/Alabama,
a spring-2011 origin and repeated distance along a fixed transect from the same
inland stake to the current marsh edge. The original CWV schema, joins, dates,
reference continuity and disturbance histories remain unqualified. A different
population or measured/mapped endpoint requires a separate protocol; similarity
in metres alone does not establish equivalence. No CWV or alternative observation
rows were accessed during this screen.

| Candidate | Scope, endpoint and reference | IDs, dates and QA | Disturbance, rights and decision |
| --- | --- | --- | --- |
| [Grand Bay / Point Aux Chenes](https://coastal.er.usgs.gov/data-release/doi-P1HZES2R/data/Shoreline_change_analysis_1848_2023_metadata.txt) | MS/AL geographic region is documented, but these are not documented CWV transects. RTK-GPS surveyed vegetation-water boundaries or scarps, not CWV stake-to-edge distances; mapped transects are generated later with AMBUR. The 2013–2023 GPS series does not establish a spring-2011 CWV origin. | Metadata describes 11 GPS locations, generated transects and dates, but does not establish a CWV site/transect crosswalk or every comparison's exact survey date. `Date_` uses a placeholder time of 3 p.m. AMBUR used all dated shorelines to generate baselines and transects and retained the first of multiple intersections; these choices are not automatically cutoff-safe for a forecast. GPS instrument specifications and the separate shoreline `Accuracy` field do not establish full edge-detection error; coverage is incomplete. Field-specific missing codes and QA flags remain unresolved. | Site-level treatment/restoration histories and CWV overlap are unresolved. USGS requests acknowledgement; source WorldView imagery has a Maxar special-use agreement. **Not CWV-1.0 eligible; promising only for a separately specified mapped-shoreline analysis.** |
| Great Marsh, Massachusetts, accession 0276236 | The [indexed catalogue metadata](https://catalog.data.gov/dataset/salt-marsh-retreat-rates-and-hydrodynamic-data-for-the-great-marsh-in-massachusetts-which-compr) describes repeated GPS shorelines and derived DSAS retreat rates, not a documented fixed-stake CWV measurement. Massachusetts and 2015–2020 are outside CWV's population and origin. | The description reports 12 sites, but stable measurement keys, exact visit dates, raw positions, units/sign, field-specific precision, missing codes and QA were not established. The catalogue link returned 404 and the NCEI metadata endpoint timed out in the preceding screen. | Disturbance and redistribution terms remain unverified. A [published article's indexed data-availability statement](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9938853/) cites accession 0210237, while [NCEI's 0210237 record](https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.nodc:0210237) describes ice-rafted sediment; resolve the discrepancy rather than treating it as the retreat package. Published aggregate results have been seen. **Outside CWV-1.0; separate study only after source qualification.** |
| [Guadalete, Spain](https://zenodo.org/api/records/24279815) | An image-derived, mapped marsh-edge/DSAS dataset, not a documented inland-stake field measurement; the Spanish population and 1956–2022 periods are outside CWV-1.0. | The record describes transects, projected coordinates and positional-uncertainty tables. It does not by itself establish cross-visit site IDs, exact observation dates, field precision, missing codes or CWV datum continuity. | Metadata describes a human-modified estuary, but interval-specific disturbances were not qualified. Zenodo lists CC BY 4.0; verify underlying third-party imagery terms separately. **Outside CWV-1.0; separate mapped-edge protocol required.** |
| [Sea Empress, Wales](https://metadata.naturalresources.wales/geonetwork/srv/api/records/NRW_DS110342) | A different 1996 spill and population. NRW documents ecological observations, photographs and invertebrate measurements, not a verified repeat inland-stake-to-marsh-edge series. Absence of such a series from the metadata is not proof of absence from the underlying report. | Metadata describes 23 surveyed sites and a 1996–1997 overall period, but not CWV-style transect IDs, exact repeated measurement dates, datum, precision, missing codes or QA. | Detailed sites include cleanup dates and types, but comparable treated/control groups and interval histories are not established. NRW permits accurate reuse with acknowledgement; direct report access was not verified. **Outside CWV-1.0; ecological-evidence lead, not a qualified retreat benchmark.** |
| [NFWF erosion pins](https://resiliencedata.nfwf.org/dataset/erosion-pins) | Search-indexed catalogue metadata identifies a Wachapreague, Virginia oyster-reef project and approximately one year of pin measurements. Physical pins are potentially relevant to edge movement, but stake reference, direction, sign, units and continuity are not documented in the accessible description; Virginia is outside CWV-1.0. | Site/transect crosswalk, exact visits, precision, missing codes and QA remain unverified. The catalogue returned HTTP 403, so the indexed description could not be checked directly. | The indexed record mentions locations with and without reefs and says `No License Provided`; that does not prove a prohibition or establish permission. Reef histories and control comparability are unverified. Published aggregate findings appeared in search results, so future work is not blind. **Outside CWV-1.0; only a separate exploratory candidate after access and design qualification.** |

For any future comparison, first resolve the original CWV stop gate and obtain
applicable permissions; then define and freeze a separate versioned endpoint and
comparison protocol before fitting or scoring. Document any defensible measurement
mapping, cutoff-safe geometry, error propagation, site independence, source overlap
and known outcome exposure. Obtain owner agreement on useful error/bias thresholds
before scoring. Neither generic mapped-shoreline rates nor these candidate datasets
are automatically equivalent to `edge_loss_v1`'s 100 m-cell target, and no
independent-spill or treatment-effect validation has been established.

**Next precise task:** obtain the missing CWV metadata using the approved, still
unsent custodian request; separately obtain a metadata-only USGS AMBUR attribute
dictionary and source survey documentation if a distinct mapped-shoreline protocol
is desired. The owner approved the metadata-only request to NCEI in the preceding
interaction; it remains unsent because no email-sending tool was available.

**Session record:** modified only `docs/REGIONAL_EXPANSION_HANDOFF.md`. Branch
`model_v5_5`, latest commit `84f840d`; pre-existing worktree changes and frozen
protocol/checksum preserved. Reviewed only public catalogue descriptions, indexed
documentation and source metadata, not observations. No data downloads, code,
model fitting, scoring or registry changes. Documentation-only: 0 software tests
executed, 0 passed, 0 failed, 0 skipped; the prior full-suite baseline was not
rerun. `git --no-pager diff --check` passed;
`git --no-pager diff --no-index --check -- NUL docs\REGIONAL_EXPANSION_HANDOFF.md`
reported no whitespace findings (exit 1 for a nonempty comparison);
`Get-FileHash -Algorithm SHA256 docs\CWV_FIELD_TRANSECT_PROTOCOL.md` matched the
recorded checksum.

## Documentation and publication preparation: 25 November 2026

The owner requested documentation updates, a commit and a push to the active
`model_v5_5` branch. Updated the README, changelog, roadmap status and V5.1
handoff to point to the current regional qualification and preserve historical
context. Added a narrow Git attribute for the frozen CWV-1.0 protocol so Git
preserves its exact bytes across checkouts; the protocol and its checksum were
not edited. No ignored CWV source or derived files are included.

**Modified files:** `.gitattributes`, `README.md`, `CHANGELOG.md`,
`docs/ROADMAP_STATUS.md`, `docs/V5_1_HANDOFF.md` and this handoff. The frozen
`docs/CWV_FIELD_TRANSECT_PROTOCOL.md` and its `.sha256` were already untracked
and are included without editing their contents. No code, data, model or
registry changes were made. No software tests were run for this documentation
and Git-attribute update; the previous full-suite baseline remains unchanged.

**Verification:** `git --no-pager diff --cached --check` passed after configuring
the frozen protocol's CRLF as acceptable for that file only. A `python -` check
used `git ls-files --stage`, `git cat-file blob` and `git checkout-index` into a
temporary directory: the worktree, staged blob and fresh checkout all matched
the recorded SHA-256. `git check-ignore -v` confirmed the local CWV directory
is ignored. Before the commit, `git fetch origin` succeeded and
`git rev-list --left-right --count HEAD...@{u}` returned `0 0`.

**Next precise task:** send the approved metadata-only CWV request using an
available email client and rerun the frozen gate when the response arrives.
For a separate Grand Bay study, qualify the source metadata and freeze a new
mapped-shoreline protocol before opening outcomes or scoring.

## Work completed in the initial screen

- Starting state: branch `model_v5_5`, commit `84f840d`; worktree was clean before this screen's documentation updates.
- Used three bounded regional discovery workstreams and a separate source/model-scope review.
- Confirmed a plausible repeated-measure salt-marsh study and the existence of public NOAA archive indexes; did not download or inspect site-level candidate observations.
- No production code, model card, registry status, or external dataset was changed.
- Full-suite regression baseline: `python -m pytest -q tests` — 1,093 passed, 3 failed, 2 skipped (1,117.46 s; 2,916 warnings). The failures are `test_every_data_file_is_catalogued_and_unchanged`, `test_protocol_sections_1_to_8_are_unchanged_since_the_freeze`, and `test_model_card_has_provenance`. This Windows checkout has `core.autocrlf=true`, consistent with the CRLF-sensitive hash mismatches; no data, frozen protocol, or model hashes were changed to mask them. Two PDF transcription tests skip because `pdftotext`/the NOAA PDF is unavailable. These are software/environment results, not model validation.
- Focused confirmation: `python -m pytest -q -rs tests/test_habitat.py::test_transcription_matches_the_pdf_text tests/test_v5_1_governance.py::test_noaa_transcription_matches_the_source_pdf_text` — 2 skipped for the stated PDF/tooling reasons.
