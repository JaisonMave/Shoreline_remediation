# V6.2 treatment-data acquisition scan (metadata only)

Session 4, Task B. Date checked: 2026-12-09. Branch `model_v6.2`.
Companion table: `results/v6_2_treatment/acquisition_candidates.csv` (29 rows, 34 columns, built by a scratch script, not committed).

## Statement of what was and was not done

- Nothing was downloaded. No data file, PDF, tar, xlsx or CSV was fetched from the web.
- Nothing was requested. No email, web form, sign-up, access request or message was sent to any custodian (GRIIDC, DataONE, NOAA, EVOSTC, authors, publishers).
- The NOAA OR&R 42 PDF was not fetched. Only its public landing page was read (it exists, CC0, 16.89 MB PDF listed).
- No existing repo file was modified. EVTHD, Refugio, CWV and GRIIDC held data were not opened.
- Only public search results, HTML landing pages, metadata records and abstracts were read. One open-access HTML article (Zengel 2015, PMC) was read as text. Paywalled pages were not bypassed (a Nature link redirected to a login and was not followed).

## Method

Repo context read first: SOURCE/PHASE1 files under `data/external/` (bouchard_120, evos_bioremediation_pilot, evos_lingering_oil, wakashio, brazil_2019_beaches, edi_shoreline_enclosures, griidc_al_marsh_mesocosm, dwh_treatment, zengel2022, zengel2022_meta, intl_cases), `data/knowledge/TREATMENT_EVIDENCE_NOTES.md`, `data/knowledge/literature_sources.csv` (header and first columns), `docs/F6_TREATMENT_RECORDS.md` (head), `src/shoreline_remediation/treatment_records.py` (statuses), and `results/ml_benchmarks/treatment_data_readiness.json` (head). `docs/V6_2_TREATMENT_FEASIBILITY_PROTOCOL.md` and `results/v6_2_treatment/feasibility_protocol_freeze.txt` already existed (another task) and were not read or changed.

Tools: web search (about 20 queries, standard mode, US-only index) and page fetches (about 17). Search queries covered: DWH marsh cleanup/planting/fertilizer and GRIIDC; Exxon Valdez bioremediation, hot-water washing, Mearns/Houghton, lingering-oil DataONE; Bouchard B-120; Amoco Cadiz; Hebei Spirit; Gulf War 1991; Delaware Bay/Nipisi bioremediation; Chalk Point; Arthur Kill; Sea Empress/Erika/Prestige; Galeta/Ixtoc mangrove; Dryad/Zenodo/PANGAEA shoreline treatment; Gulf beach cleanup. Repositories reached: GRIIDC (one dataset page read; the GRIIDC search page returned only site chrome), NOAA Institutional Repository, OSTI, PMC, DataONE (via repo files only), Dryad/Zenodo/PANGAEA (search only), EDI (repo record only). NOAA DIVER/IR were not searched beyond repo records.

Limits of this scan: search snippets are summaries by a search tool and are marked "search snippet only" in the CSV `evidence_read` column. Any number that came from a snippet is labelled as such and is not verified. Fields not seen are `unverified`. Search coverage is shallow for Nakhodka, Metula, Ixtoc, Prestige and Sea Empress; "not found" means not found here, not that nothing exists.

## Candidate summary

29 rows. By spill: Deepwater Horizon 9 (C01-C08, C10 incl. held items), Exxon Valdez 5 (C12-C16), experimental/mesocosm 4 (C09, C11, C20, C27), one each for Bouchard B-120, Amoco Cadiz, Hebei Spirit, Chalk Point, Arthur Kill, Gulf War 1991, TROPICS/Galeta, Wakashio, Brazil 2019, Agia Zoni II, and one pooled row for Sea Empress/Erika/Prestige/Nakhodka/Metula/Ixtoc.

By access status (first phrase of the CSV field): landing page only 9; open download visible 8 (5 already held in the repo); paywalled article only 8 (incl. variants such as accepted manuscript or article open but no data); not found 3 (incl. 'not found as data'); request required 1. "Open download visible" does not mean the licence permits redistribution.

| ID | Spill / site | Habitat | Comparator | Access | Held in repo |
|---|---|---|---|---|---|
| C01 | DWH Bay Jimmy, GRIIDC R6.x813.000:0006 (Zengel 2021) | Salt marsh | Documented untreated + reference | Open download visible | No |
| C02 | DWH Zengel 2015 | Salt marsh | Documented untreated + reference | Open (group means) | Yes |
| C03 | DWH NOAA OR&R 42 | Salt marsh | Set-asides (figures) | Landing page only | Landing only |
| C04 | DWH CWV archive | Salt marsh | None | Open but closed by governance | Yes (closed) |
| C05, C06 | DWH Zengel 2022 erosion; 2022 synthesis | Salt marsh | Untreated / oiling gradient | Open | Yes |
| C07 | DWH Johnson 2018 planting x fertilizer | Salt marsh | Unplanted/unfertilised | Landing (403) | No |
| C08 | DWH Michel 2017 sand beach injury | Sand beach | None | Article open, no data | No |
| C09 | Diesel marsh mesocosm, Pennington 2024 | Marsh mesocosm | Untreated oiled tanks | Abstract only | No |
| C10 | DWH Lin 2016 | Salt marsh | Unoiled reference only | Not found | No |
| C11 | Weeks Bay Juncus mesocosm | Marsh mesocosm | Dose gradient | Landing only | Metadata |
| C12 | EVOS bioremediation pilot 2010-11 | Gravel beach | Not described | Request required (401) | Metadata |
| C13 | EVOS Inipol/Customblen, Bragg 1994 | Gravel beach | Untreated plots (unverified design) | Paywalled | No |
| C14 | EVOS NOAA ORCA 67 / Houghton 1993 | Rocky/gravel | Oiled-uncleaned + unoiled (per summary) | Landing page (PDF public domain) | No |
| C15 | EVOS Fucus, DeVogelaere & Foster 1994 | Rocky | Unoiled + lighter cleaning | Paywalled | No |
| C16 | EVOS lingering oil 2015 | Beach | None | Open | Yes |
| C17 | Bouchard B-120 Ram Island | Salt marsh | Before-after / trampling | Open (PDFs held) | Yes |
| C18 | Amoco Cadiz Ile Grande | Salt marsh | Untreated vs treated (secondary) | Not found as data | Windows only |
| C19 | Hebei Spirit Taean | Sand/mud | None | Paywalled | Summary only |
| C20 | Delaware Bay Fowler Beach 1994 | Sand beach | Untreated control, randomised block | Paywalled (OSTI abstract) | No |
| C21 | Chalk Point / Swanson Creek | Salt marsh | Unverified | Landing (archived PDFs) | No |
| C22 | Arthur Kill (Bergen 2000) | Salt marsh | Unplanted reference | Paywalled | No |
| C23 | Gulf War 1991 | Marsh/mangrove | None | Paywalled / not found | No |
| C24 | TROPICS / Galeta | Mangrove | Oil-only (dispersant contrast) | PDF held | Yes |
| C25-C29 | Wakashio, Brazil 2019, FOReSt freshwater, pooled European/other spills, Agia Zoni II | various | None or unverified | Landing / not found | Metadata |

Key facts read (not guessed): Zengel 2015 (PMC full text, first 100,000 of 130,579 characters) reports 5 manual, 5 mechanical, 9 no-treatment and 5 reference plots, means +/- SE, tPAH as a 43-45 PAH sum from a 15 cm core to 10 cm depth. GRIIDC R6.x813.000:0006 lists 4 groups x 5 sites sampled 2013-2015 (reference, oiled control, mechanical, mechanical + planted) with surface oil %, soil tPAH mg/kg, cover %, height cm and plot coordinates. The GRIIDC page shows no licence. The Zengel 2021 article is CC BY 4.0 on the NOAA record, a different object.

## Scoring criteria

Each criterion 0-3, equal weight, total 21. Scores are judgement from the evidence read and are shown per row in the CSV (`s_*` columns). They rank acquisition value, not scientific quality, and they are not a ranking of treatments.

1. Comparator: 3 documented untreated control; 2 reference or secondary control; 1 before-after or unverified; 0 none.
2. Endpoint fit: platform endpoints are retreat, vegetation cover, soil/sediment PAH.
3. Replication and reported uncertainty.
4. Open access and licence (3 open with licence; 2 open or public landing but terms unclear; 1 paywall or unverified; 0 blocked).
5. Habitat: salt marsh 3, sand beach 2, rocky or mangrove 1, non-marine 0 (mesocosm scored 1 as not field).
6. Independence from Bay Jimmy plots (0 same plots likely).
7. Governance cost (3 none; 1 EVOS needs new protocol; 0 closed track).

Ranked only if not already held, comparator score above 0 and governance above 0. Held items, closed tracks and rows with no treatment arm are not ranked.

## Acquisition priority list

| Rank | ID | Score (comp/end/rep/acc/hab/ind/gov) | Why | Action needed |
|---|---|---|---|---|
| 1 | C01 Zengel 2021 GRIIDC dataset | 16 (3/3/2/2/3/0/3) | Only open item with plot-level untreated control, mechanical and planted arms and all of cover, surface oil and soil tPAH, 2013-2015. Weak on independence: probably the same Bay Jimmy plots as C02 (plot IDs unverified). | Owner approves downloading the single open xlsx (16.7 KB) after reading GRIIDC Terms; licence unresolved. No data request needed. |
| 2 | C22 Arthur Kill replanting | 15 (2/2/1/1/3/3/3) | Independent northeast salt-marsh spill; planted vs unvegetated reference; cover/biomass. Planting only, no cleanup contrast. | Owner approves access to the article (library or purchase). |
| 3 | C21 Chalk Point / Swanson Creek | 15 (1/2/1/2/3/3/3) | Independent marsh; public monitoring reports to 2008 with sediment TPAH and nutrient-treated stations. Untreated comparison stations not confirmed; treatment applied to heaviest-oiled stations (selection bias). | Owner approves downloading the public DARRP reports (archived PDFs) to check for untreated stations. |
| 4 | C20 Delaware Bay Fowler Beach | 14 (3/1/1/1/2/3/3) | Best-documented untreated control (randomised block) but an experimental release on sand, hopane-normalised, not comparable to tPAH. | Owner approves fetching a free copy if the NRT/EPA PDF is open (unverified); otherwise article purchase. |
| 5 | C09 Diesel mesocosm replanting | 14 (3/1/2/1/1/3/3) | Clean untreated control, but mesocosm and diesel, so not field shoreline evidence. | Optional: owner approves reading the open manuscript. Must not be pooled with field records. |
| 6 | C14 EVOS ORCA 67 / Houghton | 12 (3/0/2/2/1/3/1) | Treated (hot-water wash) vs uncleaned vs unoiled intertidal design, but biota endpoints, not platform endpoints. | Needs a new owner-approved EVOS protocol, then owner approves download of the public-domain PDF. |
| 7 | C18 Amoco Cadiz | 12 (2/1/0/0/3/3/3) | Salt marsh, untreated vs intensively treated per repo secondary rows; primary records unavailable. | Owner decides on interlibrary loan or purchase of the 1980s primary papers. |
| 8 | C03 NOAA OR&R 42 | 12 (2/1/1/2/3/1/2) | Set-aside and treatment history for Barataria, but map figures only. Strategically important for linking treatment to cells. | Owner approves a manual browser download of the CC0 PDF (scripted download was blocked in November). A figure-georeferencing protocol is needed before use. |

Lower: C07 Johnson 2018 (11, invertebrate endpoints), C27 FOReSt freshwater (10, blocked), C15, C13, C12 EVOS items (9 each).

C12 (EVOS bioremediation pilot) is the only treated/before-after sand-gravel dataset with sediment PAH, but its CSVs returned HTTP 401 and any use needs a new EVOS protocol first; a data request to EVOSTC or the authors would then be the owner's decision (draft text can be prepared; none was sent).

## Actions that need owner approval

1. Download the open GRIIDC xlsx for C01 (after reading GRIIDC Terms).
2. Manual browser download of the CC0 OR&R 42 PDF (C03).
3. Download or purchase literature for C21, C22, C20 (and optionally C09).
4. New EVOS protocol (C12-C15) before any EVOS use; this does not reopen EVTHD.
5. Optional custodian requests (none sent): EVOSTC/GoA portal for C12 only after item 4.
6. Settle licence for any GRIIDC file before storing it in the repo.

## Overlap and independence notes

C01, C02, C03, C05, C06 and the Bay Jimmy development plots probably share plots; none should be treated as independent validation of one another. C14 and C15 share Prince William Sound sites. C13 and C12 are the same sound in different decades. C18 is already represented by secondary recovery windows in `data/external/intl_cases/amoco_recovery_windows.csv`.

## Screened out (seen in search, not suitable)

- USGS runnel marsh restoration BACI dataset, Buzzards Bay (doi:10.5066/P13XSEIU): hydrologic restoration, not oil.
- PANGAEA Dutch North Sea experimental spill (doi:10.1594/PANGAEA.902297): offshore, not shoreline cleanup.
- Zenodo Baffin Island backshore spill (record 7374153): oiling without a cleanup arm.
- Dryad Spartina genetics after DWH: genetics only.

## Evidence-kind and status notes

All rows are `literature_summary` or `primary_measurement (not obtained)` except items already in the repo. Nothing here is a validated forecast input. No treatment is ranked or recommended. Treatment status mapping in the CSV follows `treatment_records.STATUSES`: documented controls map to `untreated`; anything without a documented basis is `treatment_unknown` or left `unverified`.


## Update 9 December 2026: C01 and C03 obtained

- **C01 (Zengel 2021, GRIIDC R6.x813.000:0006): obtained 2026-12-09, owner-approved.** `data/external/zengel2021/zengel2021_planting_analysis.xlsx`
  (CC0; `SOURCE.md` and `SHA256SUMS.txt` beside it). Licence question resolved for this file (CC0 per the landing-page JSON-LD and the GRIIDC Data Sharing
  Policy). Ingested as 420 rows of treatment-response table v2. As expected, it is the same plot network as C02/C05/C06 (all 20 SiteIDs resolve to
  Zengel 2022 plot IDs with matching treatments), so it did not add an independent study. Action 1 above is done.
- **C03 (NOAA OR&R 42): obtained 2026-12-09, owner-approved.** `data/external/dwh_treatment/NOAA_TM_NOS_ORR_42.pdf`. Present only: **not ingested and not
  georeferenced**; a figure-georeferencing protocol is still required (action 2 is half done: download yes, protocol no).
- The rest of the priority list and the actions needing approval (3-6) are unchanged.
