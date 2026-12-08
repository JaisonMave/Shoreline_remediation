# Track C — Phase 1 qualification (metadata only)

**Gate:** Phase 1 only. **NO-GO for confirmatory scoring in this run due to protocol contamination.** EVOS, Brazil, and Galeta are quarantined from confirmatory scoring. No scoring or fitting was performed.

| Source | Metadata / schema reviewed | Licence and access | Phase 1 qualification |
|---|---|---|---|
| Local EVOS lingering-oil records: DOI `10.24431/rw1k1h` and `10.24431/rw1kaio` | Local listing; CSV headers only; local data dictionary and ISO metadata | Local provenance record says no licence was stated. Second record is described locally as draft. Existing files only; unchanged. | **Candidate comparator, hold** pending rights and status resolution. Metadata alone does not qualify a mangrove endpoint or transfer claim. |
| IBAMA 2019 Brazil bulletins | Official landing-page metadata and archive-section links only; exact bulletin schema not established | Landing page accessible; legacy host returned 403. No explicit licence found on inspected landing page. No files acquired. | **Provisional source lead; not admitted** pending accessible file-level schema and rights metadata. |
| PANGAEA 964110 | Landing-page citation, dates, scope, and parameter descriptions | CC BY 4.0 stated on record. Landing page only; no data table acquired. | **Exclude from 2019 cohort**: metadata describes a 2022 tar-ball/rafting-organism dataset. |
| NCEI 9400033, Bahia Las Minas/Galeta | NCEI public landing-page metadata: collection period 1986-05-01–1991-10-31; originator format described as digital tables; no file-level schema inspected | `accessLevel: public`; citation required and use/liability terms given. No explicit dataset licence identified on the landing page. Direct download was not used because rights are ambiguous. | **Metadata catalogued; data-use hold** pending licence/rights clarification and a suitable data dictionary. |

## Source, rights, and provenance record

- EVOS provenance details are recorded in `data\external\evos_lingering_oil\SOURCE.md`; this Phase 1 note records only headers/schema and metadata. No EVOS raw file was modified.
- IBAMA: <https://www.gov.br/ibama/pt-br/assuntos/fiscalizacao-e-protecao-ambiental/emergencias-ambientais/manchasdeoleo/manchas-de-oleo>.
- PANGAEA: <https://doi.pangaea.de/10.1594/PANGAEA.964110>.
- NCEI: <https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.nodc:9400033>. The catalog describes public access but supplies no explicit licence on the inspected landing page; no download was attempted.

## Claim scope and protocol readiness

This gate establishes only that metadata records exist and records access, licence, date, and schema limitations. It establishes no beach persistence interval, recovery, mangrove response, causal effect, model performance, or transferability. Metadata is sufficient to draft a **gated protocol** that specifies rights checks, cohort matching, and schema admission; it is **not sufficient to admit the Brazil 2019 or Galeta outcomes**, or to authorize scoring.

## Access-event disclosure and run disposition

During Phase 1, an unintended access deviation occurred while locating guardrails: result-bearing content in existing documents `docs\INTERNATIONAL_VALIDATION_PROTOCOL.md` and `docs\GALETA_MANGROVE_DESCRIPTION.md` was opened; `docs\DATA_ACQUISITION.md` was also opened. Separately, search-result excerpts surfaced outcome summaries for Brazil 2019, and the EVOS ISO metadata abstract included an aggregate status summary. No such content was used or reproduced in this qualification. Raw target-cohort data rows and EVOS data rows were not opened, and no model residuals were accessed. Because a Galeta-derived result document was exposed, **do not claim that all target-cohort outcomes remained wholly uninspected**. Phase 2 must disclose this event, quarantine all exposed result content, and proceed only without relying on it; if that cannot be assured, stop the target-cohort evaluation.

**Disposition for this run:** quarantine EVOS, Brazil, and Galeta from confirmatory scoring. The preregistered validation is **NO-GO** because outcome-bearing material was surfaced before preregistration. Do not use any surfaced material to set hypotheses, eligibility, exclusions, thresholds, or interpretation. No confirmatory scoring may proceed for these cohorts in this run.

## Acquisition and hashes

No external dataset or separate source-metadata file was downloaded in Phase 1. Therefore there are **no acquired openly licensed metadata files to hash**. Hashes of the three locally created Phase 1 notes are reported in the completion message; they identify generated summaries, not source data.

No Phase 2/3 work was performed.
