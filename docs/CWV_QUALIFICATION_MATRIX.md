# CWV-1.0 metadata qualification matrix

Status on 27 November 2026 (V5.5 upgrade Stage 4). This is the single current record of the CWV-1.0 qualification
gate. It supersedes the scattered evidence tables and the draft request in the
[regional expansion handoff](./REGIONAL_EXPANSION_HANDOFF.md), which remain as dated session history.

**Decision: NO-GO for outcome access. The gate is blocked on missing metadata, not on a failed criterion.**
- Nine of the protocol's data prerequisites (R1-R9) are unresolved. Redistribution terms and local archive
  availability are also unresolved. None has failed.
- The gate can be rerun only after the minimum material in section 4 is obtained.
- Nothing here says the CWV data are scientifically unsuitable.

The frozen protocol is [CWV_FIELD_TRANSECT_PROTOCOL.md](./CWV_FIELD_TRANSECT_PROTOCOL.md), version CWV-1.0. It was
not changed; its SHA-256 `765833a8…5d6e5` still matches [the checksum file](./CWV_FIELD_TRANSECT_PROTOCOL.sha256).

**Boundaries kept this session:**
- No archive was downloaded or restored.
- No observation row, data-table header, populated form, photograph or sample file was opened.
- Nothing was fitted or scored, and no message was sent.

## 1. Current conclusions versus superseded next steps

| Recorded item (regional handoff) | Current status |
| --- | --- |
| Gate decision "STOP before outcome access" (25 Nov) | **Current**, restated here with an explicit dependency list. |
| Draft custodian request (25 Nov); owner approved sending a metadata-only request, unsent because no email tool was available | **Superseded by the refined text in section 5.** Still unsent. The owner should confirm the refined wording before it is sent. |
| "Send the approved request using an available email client" | Still open (register task 2). Sending is not authorised in this stage. |
| Grand Bay and other alternatives "promising for a separate study" | **Completed elsewhere:** GB-1.0 and GV-1.0 were frozen and scored. Neither is CWV-1.0 eligible, and that is unchanged. |
| Owner tolerance "before any scoring" | Still required (register task 6). It is not reached while the gate is blocked. |
| Upgrade handoff wording, Stages 2-3: "work from the committed manifests `CWV_*_ArchivePackageContents.txt`" | **Corrected.** Those committed manifests belong to a different workplan (section 2). They cannot qualify CWV-1.0. |

## 2. Inventory of available metadata evidence

Paths are repository-relative. "Recorded finding" means evidence described in an earlier session record whose source
file is not available to re-check in this checkout.

### 2a. Available in this checkout

| Item | Provenance | What it establishes | What it cannot establish |
| --- | --- | --- | --- |
| `docs/CWV_FIELD_TRANSECT_PROTOCOL.md` and `.sha256` | Frozen 25 Nov 2026 before outcome access; raw-byte SHA-256, `-text` in `.gitattributes` | The required endpoint, keys, sign, exclusions and gates | Anything about the source data |
| `data/external/dwh_treatment/CWV_Feb2011_ArchivePackageContents.txt`, `CWV_Spring2011_…`, `CWV_Fall2011_…` | NCEI DIVER archive (F6 search, 14 Nov 2026; SHA-256 in that folder's `SOURCE.md` and `data/meta/catalogue.csv`) | That the **`CWV-MarshResponseCleanupAreas`** February, Spring and Fall 2011 packages exist, and how DIVER packages them: an `about/` folder with the generic Appendix 1B dictionaries, valid values, `DIVERDataSpecs_wApps_09_2017.pdf`, metadata and feature-catalogue XMLs, and `feeds.shoreline_obsshorelineherbaceous…` tables, including `sitesetup2011` and `sitesetupfall2011` | **Not the CWV-1.0 target.** These are Louisiana response-cleanup-area packages, not the Mississippi/Alabama `CoastalWetlandVegetationPlan` seasonal packages. None of the three mentions Mississippi or Alabama. A matching feed name does not show the same columns, population or keys. |
| `data/external/dwh_treatment/CWV_Feb2011_FieldObservations.tar` | Same F6 download | F6 recorded 14 Bay Jimmy NRDA plot IDs with oiling and cover columns and no treatment-method column (`SOURCE.md`) | Not the target population. It is an observation archive and was not opened this session. |
| `results/f6_f7/cwv_feb2011.html`, `cwv_spring2011.html`, `cwv_fall2011.html` | Saved NCEI index pages (commit `c3f0071`) | The archive folder listings for the three CleanupAreas packages | Nothing about the MS/AL plan packages |
| Recorded findings in `docs/REGIONAL_EXPANSION_HANDOFF.md`, sections dated 25 Nov 2026 | Earlier sessions with page or field references | See the matrix in section 3 | Re-verification: the underlying local files are absent (2b). The public URLs are recorded but were not re-fetched this session. |

### 2b. Referenced but absent: an explicit dependency

The Git-ignored local store `data/external/diver_dwh/cwv_2011_2013/` **does not exist in this checkout** (checked
27 Nov 2026; no copy elsewhere in the repository). The link test in `tests/test_current_status_docs.py` skips links to
Git-ignored paths, but that does **not** establish that this store exists. Recorded contents:
- the four MS/AL seasonal manifests `…CoastalWetlandVegetationPlan{Spring2011,Fall2011,Fall2012,Fall2013}…ArchivePackageContents_c20181114.txt`;
- the four seasonal `FieldObservations` archives and four `RelatedFiles` archives;
- four sample archives and a partial spring-2011 photograph archive (kept outside the store);
- `DWH-AR0013385.pdf` (2011 CWV sampling and monitoring plan, 101 pp.);
- `DWH-AR0015637.pdf` (fall-2012 MS/AL protocol addendum, 42 pp.);
- the plan-level manifest `DWH_DIVER_Shoreline_CoastalWetlandVegetationPlan_ArchivePackageContents_c20181114.txt`;
- `download_inventory.json` and `metadata_sources_20261125.json`, with local SHA-256 fingerprints, not
  publisher checksums.

Every CWV-specific finding in section 3 therefore rests on recorded findings that cannot be re-verified here.

## 3. Qualification matrix

Status words:
- **Satisfied:** the evidence meets the requirement.
- **Unresolved:** the required evidence was not found or not verified. This is not proof of absence.
- **Failed:** the evidence shows the requirement is not met.

| # | Requirement (CWV-1.0 §) | Required evidence | Available evidence and source | Status | Consequence | Next action |
| --- | --- | --- | --- | --- | --- | --- |
| R1 | Marsh-edge field and units (§3) | Field or analysis identifier for inland-stake-to-current-edge distance in each seasonal feed, with its unit | Recorded: the paper describes the measurement ([Silliman et al. 2016](https://pmc.ncbi.nlm.nih.gov/articles/PMC5040145/)). The blank fall-2012 site-setup form labels "Distance from inland Stake to Marsh Edge" in meters (DWH-AR0015637, PDF p. 12). The four generic Appendix 1B dictionaries had no edge, stake or transect rows, and the feature catalogues named no edge field | Unresolved | Blocks outcome access (`UNIT_UNRESOLVED` and unknown target field) | Custodian question Q1; or restore the store and read the spring-2011 blank datasheet section of DWH-AR0013385 (unit for 2011 only) |
| R2 | Population: MS/AL mainland herbaceous sites and state (§3) | Metadata assigning each site to a state and habitat, with a CWV-to-study crosswalk | Recorded: the paper reports 26 MS/AL sites added in spring 2011. Generic `State` field only; no site list | Unresolved | `SCOPE_UNRESOLVED` for every site | Q2 |
| R3 | Stable site and transect identifiers (§3) | A documented key, and whether there is exactly one persistent transect per site | Recorded: the composite record key in the seasonal metadata XML is Study Name, Station, Date, Measurement ID, Replicate and Analysis. The 2011 plan excerpt says one transect per site (search-indexed; page unverified). The fall-2012 form has `Site ID` | Unresolved | `ID_UNRESOLVED` | Q2 |
| R4 | Cross-season joins (§3) | Documented crosswalk linking each transect across spring 2011 and fall 2011-2013 | None found. Generic DIVER guidance warns station IDs may be standardised across releases | Unresolved | No pair can be formed | Q2 |
| R5 | Exact survey dates (§3) | Visit date per site and season from documentation or a metadata-only date crosswalk | Recorded: the published schedule only (spring 2011; fall 2011-2013). Generic day-level `Date` field. Dates in the site-visit feeds are inside mixed observation tables, so the protocol requires a metadata-only alternative | Unresolved | `DATE_UNRESOLVED`; no lead times | Q3 |
| R6 | Original and replacement stake continuity (§3, §4) | Procedure for every season, plus per-site evidence that baseline and follow-up share the same reference | Recorded: the fall-2012 form asks whether the initial shoreline, initial inland and fall-2012 edge stakes are present, with replacement responses (p. 12); forward teams place an edge marker (p. 4). The spring-2011 establishment procedure is in DWH-AR0013385 but was not read | Unresolved | `DATUM_UNRESOLVED`; continuity is a stop condition (§7.3) | Q4; restoring the store would allow the procedure pages to be read, but per-site continuity still needs Q4 |
| R7 | Sign convention and measurement precision (§3, §6) | Measurement direction, whether negative or "edge beyond stake" values are possible, and the recording resolution | The protocol fixes the analysis sign (R = D(o) − D(t)). Source direction is implied by the form label only. No precision statement found | Unresolved | Sign errors could invert results. Precision limits how results may be interpreted (§6) | Q1 |
| R8 | Missing-value codes and QA flags (§4) | Field-specific missing codes, the meaning of review status and qualifiers for the edge field, and the QA procedure | Recorded: DIVER-wide review-status labels (Not Defined, Not Validated, Reviewed, Validated). The form's `NA` rule covers plot-stake fields only. The 2011 plan contents list a QA plan section, which was not read | Unresolved | Needed for interpretation (§4); comparisons whose eligibility cannot be established would be excluded | Q5; restoring the store would allow the QA plan section to be read |
| R9 | Treatment, restoration, construction and disturbance histories (§4) | Per-site, per-interval history, with unknown kept separate from absent | Recorded: the fall-2012 addendum separates MS/AL sites from a response-cleanup-sites addendum (p. 3) and describes post-Hurricane Isaac (Aug 2012) reconnaissance (p. 4). No record-level history. **Missing records do not mean untreated** | Unresolved | `DISTURBANCE_UNKNOWN` excludes every comparison until histories are documented. Whether a storm counts as "disturbance" under §4 is not defined; settling that needs a versioned protocol clarification before outcomes, not an ad hoc ruling | Q6. If storm handling must be decided, owner decision plus CWV-1.1 written before outcome access |
| R10 | Source overlap and independence (§1, §6) | Disclosure of prior exposure and known overlaps | Recorded: published aggregate outcomes were seen; Silliman et al. 2016 is cited in `data/knowledge/literature_sources.csv` (effects E015 and E016). `pah_decline_v1` uses DWH stations including MS/AL, and that overlap has not been audited. The CleanupAreas packages contain Bay Jimmy plots (`SOURCE.md`) but are outside this population | Satisfied as a disclosure. Any blind, independent-spill or confirmatory claim fails, and CWV-1.0 already rules those out | Results could be only exploratory within-DWH geographic transfer | Keep the disclosure. Audit station overlap only if CWV results are ever set beside PAH or vegetation evidence |
| R11 | Local use (§2, §7.3) | (a) The owner's authorisation for local exploratory work. (b) Separately, the source's own use terms | (a) The owner authorised local exploratory use on 25 Nov; this is a project decision, **not** a source licence or permission. (b) Recorded: DIVER collection C02070 says "All data is publicly available", asks for a citation and disclaims warranty; the spring-2011 package metadata says `accessLevel: Public` and disclaims third-party rights. No explicit licence and no prohibiting term were found | (a) Documented. (b) Unresolved: no licence or explicit permission is established | Under CWV-1.0 §2 and §7.3 the owner-authorised local work is not blocked by unresolved rights, so the gate is unchanged. This is not a conclusion that use is licensed. Identified restrictions (citation, no redistribution until terms are established) apply | Q7 asks for use terms; keep the citation and no-redistribution restriction |
| R12 | Redistribution of sources or derived outputs (§2) | Explicit licence or written permission | DIVER collection C02070: "All data is publicly available", a citation requirement and no warranty. No explicit redistribution licence | Unresolved | Blocks sharing source files or derived outputs, not local analysis | Q7 |
| R13 | Target archive availability in this checkout | The target manifests, dictionaries and plan PDFs present locally | Absent (2b) | Unresolved (dependency) | Recorded findings cannot be re-verified. R1, R6 and R8 partly depend on it | Owner restores the store, or accepts recorded findings until custodian answers arrive |

No requirement failed. R10 is satisfied as a disclosure only. R11 is split: the owner's authorisation is documented,
but source-use permission is unresolved. The other eleven items are unresolved (nine data requirements plus
redistribution and archive availability).

## 4. Minimum material needed to unblock

Observation rows are not needed for any item. Metadata is sufficient throughout.

| Need | Minimum material | Would restoring the local store resolve it? | Needs a custodian? |
| --- | --- | --- | --- |
| R1, R7 | A column dictionary, header list or schema for the four `…herbaceoussitesetup{2011,fall2011,fall2012,fall2013}.csv` feeds in the `CoastalWetlandVegetationPlan` seasonal packages, giving the edge field, unit, direction and resolution. Alternatively, blank spring-2011 and fall-2011/2013 datasheets | Partly. DWH-AR0013385's datasheet section could give the 2011 unit and label. It cannot map a form field to a DIVER column | Yes, for the column mapping (Q1) |
| R2-R4 | A site list with state, habitat and a cross-season site and transect crosswalk, metadata only | No: not found in any dictionary or metadata already inspected | Yes (Q2) |
| R5 | A metadata-only table of visit dates per site and season | No (dates sit inside mixed observation tables) | Yes (Q3) |
| R6 | The stake-establishment and replacement procedure for each season, plus per-site continuity notes or relocation records | Partly: the 2011 procedure pages | Yes, for per-site continuity (Q4) |
| R8 | Field-specific missing codes, qualifier meanings for the edge field, and the CWV QA plan or processing procedures | Partly: the QA plan section of DWH-AR0013385. `DataProcessingProceduresforCWV.pdf` (plan-level RelatedFiles) was never downloaded, and whether it holds observations is unknown | Yes, to confirm it applies and is metadata-only (Q5) |
| R9 | Per-site, per-interval treatment, restoration, construction and storm-damage notes, distinguishing unknown from none | No | Yes (Q6) |
| R12 | A written statement of redistribution terms | No | Yes (Q7) |

A header-only read of the mixed feed CSVs is **not** used. The protocol requires a metadata-only alternative when a table
mixes metadata and observations. Any such shortcut would need an explicit owner decision recorded before it is used.

## 5. Custodian request (refined; supersedes the 25 Nov draft; NOT SENT)

The owner approved sending a metadata-only request on 25 Nov 2026. The wording below refines that draft. The owner
should confirm it before sending. Sending is outside this stage.

**To:** NCEI Customer Engagement Branch, `ncei.orders@noaa.gov` (or the [NCEI contact form](https://www.ncei.noaa.gov/contact)),
asking for referral to the NOAA OR&R/NRDA Coastal Wetland Vegetation data custodians if appropriate.

**Subject:** Metadata request: DWH Coastal Wetland Vegetation MS/AL 2011-2013 marsh-edge measurements

> Hello,
>
> I am requesting documentation only, not data, for the Deepwater Horizon NRDA Coastal Wetland Vegetation (CWV) plan
> seasonal packages in the NCEI DIVER archive: `Shoreline/CoastalWetlandVegetationPlanSpring2011`, `…Fall2011`,
> `…Fall2012` and `…Fall2013`. The request concerns the Mississippi and Alabama mainland herbaceous marsh sites (not the
> `CWV-MarshResponseCleanupAreas` packages).
>
> Could you provide, or point me to, the following?
>
> 1. **Q1 Edge field.** The field or analysis name in the `herbaceoussitesetup` feeds that records the distance from the
>    inland reference stake to the marsh edge in each season, with its unit, direction of measurement (and whether
>    values beyond the stake are possible), and recording precision. A column list or blank datasheet is sufficient.
> 2. **Q2 Sites.** A list of the MS/AL site identifiers with state and habitat, whether each site has exactly one
>    persistent transect, and a crosswalk linking each site/transect identifier across the four seasons.
> 3. **Q3 Dates.** The visit date for each site in each season, as a metadata table without measurements.
> 4. **Q4 Stakes.** The inland-stake establishment and replacement procedures for each season, and any site-level notes
>    on lost, replaced or relocated reference stakes.
> 5. **Q5 Quality.** Missing-value codes and the meaning of review-status and qualifier codes for that field, and whether
>    `DataProcessingProceduresforCWV.pdf` (plan-level related files) applies to these seasons and contains documentation
>    only.
> 6. **Q6 Site histories.** Any site- or interval-level records of treatment, cleanup, restoration, construction or storm
>    damage (for example after Hurricane Isaac in 2012), and how "unknown" is distinguished from "none".
> 7. **Q7 Terms.** The terms for local analysis and for redistributing source files or derived results, and the required
>    citation.
>
> Please do not send populated field forms, observation rows, photographs, sample results or other measurement data.
> Document titles, version identifiers and page or field references are ideal.
>
> Thank you.

## 6. Decision and next action

- **Decision:** CWV-1.0 remains blocked before outcome access.
  - Prerequisites R1-R9 are unresolved, and R13 is an explicit dependency.
  - No criterion failed. The owner's local-use authorisation (R11a) is documented, but source-use permission (R11b)
    and redistribution (R12) are unresolved. Under the protocol they do not block owner-authorised local work; they limit
    sharing and any claim that use is licensed.
- **To unblock:**
  1. The owner confirms the refined wording and sends the section 5 request (register task 2).
  2. Optionally, the owner restores `data/external/diver_dwh/cwv_2011_2013/` so the blank-form, procedure and QA-plan
     pages for R1, R6 and R8 can be read.
  3. Rerun this matrix from the response. Outcomes are never opened before then.
  4. If every R1-R9 item is satisfied, obtain an owner-agreed error and bias tolerance before any scoring.
- **Not authorised by this record:** fitting, scoring, promotion, treatment-effect claims, or any change to CWV-1.0.
