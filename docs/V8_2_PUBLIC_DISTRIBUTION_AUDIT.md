# V8.2 public distribution audit (WP18: deployment and licensing)

Date: 10 December 2026. Branch `model_v8.1`. Read-only audit; nothing was committed, moved or deleted. This is a licensing triage by an
automated agent, not legal advice and not a human rights review. Every "yes" below is only as strong as its cited evidence; entries
marked unknown are unverified. The per-file manifest is `results/v8_2_distribution/pdf_manifest.csv` (48 rows, with an `evidence` column).

## 1. PDF summary (48 tracked PDFs, 175.3 MiB)

| Recommendation | Files | Size |
|---|---|---|
| keep_in_public_snapshot | 33 | 129.5 MiB |
| replace_with_citation_and_download_link | 14 | 45.0 MiB |
| exclude | 1 | 0.7 MiB |

Basis for "keep" (33): 9 carry an open licence verified in the PDF text (CC0: Beland 2017, Michel 2013, Zengel 2015; CC BY 4.0: Bociu 2019,
Geng 2016, Geng 2017, Zengel 2022; CC BY 3.0: McClenachan 2013; CC BY: Michel 2017), plus the Zengel 2022 SI inheriting its parent article
(SI file has no licence text; verify). NOAA TM OR&R 42 is CC0 per the NOAA repository landing page quoted in `data/external/dwh_treatment/SOURCE.md`
(not re-fetched here). Of the remaining keeps, 20 NOAA/EPA/NRT/EVOSTC publications (including NOAA TM NOS ORCA 67/73/82/91, OR&R 1, NCCOS 232, NOAA 1992/2013/2017
manuals, the Shoreline Assessment Manual, Mangrove 2014, EPA 2004/2001, EPA NCP schedule, Lindeberg 2018) and 2 generated project reports rest on the project's own
`docs/reference/REFERENCE_INDEX.csv` ("US federal government work") plus the agency title page. That index is not independent verification and some
of these have university or contractor co-authors; they are marked "yes (verify)" in the manifest. Lindeberg 2018 (EVOSTC) is kept on the basis of NOAA-employee authorship.

Replace with citation and link (14): Bouchard 120 (terms unclear; `SOURCE.md` and `docs/DATA_CATALOGUE.md` EXT-INTL-CASES disagree about whether it is redistributed), 2 EVOS SOPs,
4 Alaska DEC / Geosyntec draft documents (licence not stated), TROPICS40 (contractor report, disclaimer only), Turner 2016 (CC BY-NC-ND: verbatim non-commercial only),
UBC thesis (author copyright), Lee/EPA St Lawrence paper and Sergy 1997 (non-US authorship), Michel and Bambach 2020 (contractor-prepared), Mendelssohn 2000 (scanned, title unverifiable).
Exclude (1): `docs/reference/DHI_OilSpill_Model.pdf` (publisher copyright, "(c) DHI A/S" on every page; the index says "in repository before V4").

Runtime need: no PDF is opened by `src/` or `apps/` at run time. `src/` only names `manual_shore_assess_aug2013.pdf` in a UI caption and `scenario_runner.py` writes
`scenario_comparison_report.pdf`. Validation-time readers: `validation/paper_dataset.py` (UBC thesis Appendix C, PyPDF2; its extracted CSV `data/mohammadiun_appendixC_dataset.csv`
is tracked) and `validation/noaa_rating_source_check.py` (NOAA 2017 habitats guide, skipped if absent). Replacing the UBC thesis therefore needs a documented download step for that one script.
Re-download scripts already exist for the EVOS files (`scripts/download_evos_lingering_oil.sh`).

Already handled by the project: 14 further all-rights-reserved papers sit in the git-ignored `docs/reference/restricted/` (`.gitignore`) and none is tracked (`git ls-files | grep restricted` is empty).

## 2. Dataset licence findings (`data/`, 406 tracked files, 163 MB)

Note: `data/meta/catalogue.csv` has no licence column (columns: file, dataset_id, sha256, bytes, rows, columns). Licences were taken from `docs/DATA_CATALOGUE.md` per-dataset "Licence:" lines
and `data/schema/source.csv`. Many are recorded as "per landing-page JSON-LD" or "not checked"; those are unverified.

| Area | Finding | Evidence | Action |
|---|---|---|---|
| ODbL derived labels (`data/external/map_points_v6_2_reference/`) | OpenStreetMap-derived reference labels may carry ODbL share-alike and attribution; no licence wording in repo | `docs/V6_2_DATASET_PROVENANCE.md` line 64; DATA_CATALOGUE DER-MAP-POINTS-V62-REFERENCE | Owner decision: attribute and note ODbL, or exclude |
| EVTHD CSVs (`data/external/evthd_goa/`, 8 files) | Licence "see metadata_EML.xml (not interpreted)". The `CLAUDE.md` track is closed for fitting | `data/external/evthd_goa/SOURCE.md` | Verify EML rights text or replace with download script |
| EVOS lingering oil tables (`data/external/evos_lingering_oil/`, 17 files) | Licence not stated on DataONE records; DRAFT state agency analysis | `SOURCE.md` line 4 | Unknown; link only unless confirmed |
| Huettel 2018 (`huettel2018`), `crms_soil`, `soil_layers` | Licence "not found" / "not checked" / GRIIDC terms not fetched | DATA_CATALOGUE EXT-HUETTEL2018, EXT-CRMS-SOIL, DER-SOIL-LAYERS | Unknown; verify before release |
| CRMS (`data/external/crms/`) | MIT per repo LICENSE file in that folder; other CRMS soil data licence assumed | `data/external/crms/LICENSE`; DATA_CATALOGUE | Keep with LICENSE file |
| Texas TXY (`txy_marsh_v2`) and NAIP/Landsat derivatives | Planetary Computer wrapper label "proprietary"; owner ruled underlying USDA/USGS data public domain. That ruling is an owner decision, not licence text | `data/external/txy_marsh_v2/SOURCE.md`; `docs/V6_2_GEOSPATIAL_DATA_AUDIT.md` line 101 | Owner to re-confirm for public release |
| WorldCover, tidal-marsh map (map_points_v6_1*, hq11_sample) | CC BY 4.0, attribution required; "Copernicus Sentinel" and JRC GSW terms named only, verify | DATA_CATALOGUE DER-MAP-POINTS-V61*, V62-HABITAT | Keep with attribution file |
| GRIIDC (Zengel 2021/2022, Turner 2016, Chandeleur) | CC0 from landing-page JSON-LD; visible wording not found | DATA_CATALOGUE; `chandeleur_shoreline/SOURCE.md` | Likely fine; low risk |
| Grand Bay GPS, MA shoreline change | US Government; acknowledgement requested | DATA_CATALOGUE EXT-GB-GPS, EXT-MA-SHORELINE | Keep with credit |
| B-120 transcription (`intl_cases`) | Transcribed values only; PDF and Springer supplement stated as not redistributed | DATA_CATALOGUE EXT-INTL-CASES | Conflicts with the tracked B-120 PDF; resolve |
| `data/mohammadiun_appendixC_dataset.csv` | Parsed from copyrighted thesis; catalogue licence "see source" | DATA_CATALOGUE REF-MOHAMMADIUN | Unknown; consider excluding with the thesis |
| `data/knowledge/literature_effects/` | AI-extracted facts from cited sources, not human-checked | DATA_CATALOGUE REF-LITERATURE-EFFECTS | Keep; label status |
| `data/external/evos_bioremediation_pilot` | Metadata only; underlying tables access-controlled | DATA_CATALOGUE EXT-EVOS-BIOREM | Keep metadata only |

No tracked dataset was found to be marked proprietary or no-redistribution by its own record, apart from the unclear and unknown cases above.

## 3. Secrets and confidentiality scan

Method: `git grep` over all tracked text files plus tracked-filename checks; PDFs searched via `pdftotext` (first 3 pages).

- Secrets: no matches for AWS, GitHub (`ghp_`, `github_pat_`), OpenAI-style (`sk-`), Slack, Google API keys or PEM private-key headers; no quoted `api_key/secret/token/password = "..."` assignments of 16 or more characters. No tracked `.env`, `.pem`, `.key`, `id_rsa`, credentials, `.netrc` or `settings.local*` files. No secret found. This is a pattern scan, not proof of absence.
- Confidential words ("confidential", "proprietary", "internal use only", "do not distribute"): hits are benign. `data/external/evthd_goa/metadata_EML.xml` (describes a "proprietary" database structure), `data/external/txy_marsh_v2/SOURCE.md`, `docs/GALVESTON_TXY_EDGE_PROTOCOL.md`, `docs/V6_2_GEOSPATIAL_DATA_AUDIT.md`, `scripts/run_txy_edge_v2.py`, `results/txy_edge_v1/phase1_qualification.md`, `data/external/txy_marsh_v2/prefreeze_report.json` (Planetary Computer "proprietary" licence label), `results/f6_f7/pages/mendeley_wakashio.html` (saved web page), and `docs/autonomous_v8_1/TASK_REGISTER.csv` and `docs/autonomous_v8_2/MASTER_PLAN.md` (task wording). PDF hit: `docs/reference/literature/DeLorenzo_2017_ShorelineCleanersSaltMarsh.pdf` ("proprietary product" disclaimer). None indicates confidential third-party material.
- Employer signal: git commit metadata (not file content) contains an employer-domain author address on 12 commits, alongside a personal address (25 commits) and `noreply@anthropic.com` (57); the addresses are deliberately not reproduced here. No tracked file names an employer or an operator. The owner should decide whether the repository, which concerns oil-spill remediation, needs employer permission or IP clearance before publication. This audit cannot determine employment IP terms.
- Contact email addresses of third parties appear in `docs/EXTERNAL_RETREAT_DATA_REQUESTS.md`, `docs/CWV_QUALIFICATION_MATRIX.md`, `docs/REGIONAL_EXPANSION_HANDOFF.md` and `docs/V8_1_COLLABORATION_DRAFTS.md` (draft correspondence to public agency/academic contacts). Consider removing drafts from a public snapshot.
- There is no `LICENSE` file at the repository root; only `data/external/crms/LICENSE` exists.

## 4. Public distribution strategy

1. Do not make this repository public. Its Git history still contains every PDF listed above (including those recommended for exclusion), and rewriting history is out of scope and would still leave forks, clones and prior pushes unchanged.
2. Build a new repository from a filtered snapshot, created later by the owner: check out the release commit, copy the tree with `git archive` (or `git ls-files` minus the exclusion list) into an empty directory, run `git init` there and make a single initial commit, then push to a new remote. Use a fresh, non-employer author identity if the owner so decides.
3. Drive the filter from a reviewed manifest: start from `pdf_manifest.csv` (recommendation = keep) and the section 5 list; add a `THIRD_PARTY_NOTICES.md` with citation, DOI/URL, licence and attribution for every kept and replaced item; add a download script or table for replaced PDFs (the EVOS script is an existing model).
4. Re-run the guard, secrets scan and test suite on the snapshot; the validation scripts that read excluded PDFs (`validation/paper_dataset.py`) must degrade gracefully or document the download step.
5. Keep the dated owner approval for items in the "verify" category (US-government claims, Planetary Computer ruling, CC0 landing-page JSON-LD) in the notices file.

## 5. Licence options (owner decides; none is selected here)

Code (`src/`, `apps/`, `scripts/`, `validation/`, `tests/`):

| Option | Pros | Cons |
|---|---|---|
| MIT | Short, widely understood, maximum reuse; matches CRMS folder licence | No patent grant; no copyleft; minimal attribution |
| Apache-2.0 | Explicit patent grant and contributor terms; NOTICE mechanism suits third-party attribution | Longer; attribution/NOTICE obligations; incompatible with GPL-2.0-only |
| BSD-3-Clause | Permissive, short; non-endorsement clause protects names (relevant to agency/author names) | No patent grant |
| GPL-3.0 | Keeps derivatives open | Blocks inclusion in permissive or proprietary tools; may deter agency/industry adoption; interacts with dependency licences (check `requirements*.txt`) |

Documentation and derived data (`docs/`, project-authored CSV/JSON in `results/`, `data/knowledge`):

| Option | Pros | Cons |
|---|---|---|
| CC BY 4.0 | Requires credit; fits scientific reuse; compatible with CC BY inputs (WorldCover, tidal-marsh map) | Not suited to code; cannot relicense third-party content; share-alike data (OSM ODbL) needs separate handling |
| CC0 | Maximum reuse, no attribution burden | No credit requirement; cannot be applied to material the owner does not own; AI-extracted tables unreviewed by humans would be waived without review |

Whichever is chosen, third-party files keep their own licences, and the `CLAUDE.md` rules on validation status, disclaimers and protected assets remain separate from licensing. The final choice belongs to the owner (and any employer or co-author whose rights apply).

## 6. Paths to exclude from the public snapshot

Exclude (confirmed restrictive or unknown, 15 PDFs):

```
docs/reference/DHI_OilSpill_Model.pdf
docs/reference/Turner_2016_MPB_oiled_islands_erosion.pdf
docs/reference/UBC_2023_november_mohammadiun_saeed.pdf.pdf
docs/reference/literature/Lee_EPA_StLawrenceHabitat.pdf
docs/reference/literature/Mendelssohn_2000_NISTMarshBurnReport.pdf
docs/reference/literature/Michel_Bambach_2020_NOAA_SunkenOilMats_ResponseGuide.pdf
docs/reference/literature/Sergy_1997_SvalbardFieldTrials.pdf
data/external/bouchard_120/shoreline_injury_assessment.pdf
data/external/tropics/TROPICS40_final.pdf
data/external/evos_lingering_oil/2015_survey/Analysis_of_Petroleum_Hydrocarbons_SOP_May_2016.pdf
data/external/evos_lingering_oil/2015_survey/Lingering_oil_survey_SOP_January_2017.pdf
data/external/evos_lingering_oil/synthesis_2015_2025/EVOS_GIS_Package_Description.pdf
data/external/evos_lingering_oil/synthesis_2015_2025/Listing_Methodology_Lingering_Oil_June_2025.pdf
data/external/evos_lingering_oil/synthesis_2015_2025/Public-Notice-Version-26IR-cat-4b-EVOS.pdf
data/external/evos_lingering_oil/synthesis_2015_2025/Technical_Approach_Lingering_Oil_June_2025.pdf
```

Also exclude or decide before release (data and drafts, not PDFs):

```
data/mohammadiun_appendixC_dataset.csv      (derived from the copyrighted thesis)
data/external/map_points_v6_2_reference/    (OSM ODbL-derived labels, unless attributed)
data/external/evthd_goa/                    (licence not interpreted)
data/external/huettel2018/                  (licence not found)
docs/EXTERNAL_RETREAT_DATA_REQUESTS.md
docs/CWV_QUALIFICATION_MATRIX.md
docs/REGIONAL_EXPANSION_HANDOFF.md
docs/V8_1_COLLABORATION_DRAFTS.md           (draft correspondence with named third parties)
results/f6_f7/pages/mendeley_wakashio.html  (saved third-party web page)
docs/reference/restricted/                  (already git-ignored; keep ignored)
```

## 7. Short summary

48 PDFs: 33 keep, 14 replace with citation and link, 1 exclude. No secrets found. No confidential markers in content. One employer-related signal: an employer-domain author address in commit metadata on 12 commits, which is a further reason not to publish this history. No LICENSE file exists at the repository root. Many "public domain" claims rest on the project's own index or landing-page JSON-LD and are not independently verified.

## 8. WP18 addendum: snapshot manifest, secrets scan, dependencies (10 December 2026)

Added without changing sections 1-7. Script: `scripts/v8_2_public_snapshot_manifest.py` (deterministic for a fixed tree; writes only inside `results/v8_2_distribution/`). Outputs: `results/v8_2_distribution/public_snapshot_manifest.csv` (path, size, sha256, decision, reason) and `public_snapshot_summary.json`. Test: `tests/test_v8_2_public_snapshot.py`.

- Tracked files classified: 1765. Decisions: 1725 include, 14 replace_with_citation (the 14 PDFs of the audit), 26 exclude (1 PDF plus the data, draft and cache paths listed in section 6). Included size about 0.35 GB.
- PDF decisions follow `pdf_manifest.csv` exactly (33 keep, 14 replace, 1 exclude). Section 6 above lists 15 PDFs under "exclude"; that list combines the 14 replace-with-citation PDFs and the 1 excluded PDF.
- Secrets scan (regex for AWS keys, GitHub/Slack/Google/API tokens, private-key blocks, password and secret assignments over text files under 5 MB): 0 findings. Pattern hits would be recorded as path, line and pattern name only. A regex scan is not proof of absence; PDFs and binaries were not scanned.
- Dependency licences (offline, importlib.metadata) are listed in the summary JSON; several packages report free-text licence fields (for example matplotlib, scipy) that need human reading. No copyleft licence was identified among the direct requirements, but transitive dependencies were not audited.
- Employer-owned IP: only the commit-metadata signal in section 7; no confidential markers in content. Determining ownership is an owner and employer matter, not an agent finding.
- Deployment and licence options: `docs/V8_2_DEPLOYMENT_GUIDE.md` (options only, owner decision pending).
