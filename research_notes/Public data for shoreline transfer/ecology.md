# Ecology, intervention and visible oil

## Which public archive merits a download?

### Takeaway
Brazil's 2019 spill has small, dated, machine-readable government workbooks. A 25 November anonymous HTTP range request to the October 16 workbook returned 206, four requested bytes, and the Excel MIME type. The workbook body was discarded. [Direct workbook](https://www.gov.br/ibama/pt-br/assuntos/fiscalizacao-e-protecao-ambiental/emergencias-ambientais/manchasdeoleo/arquivos/2019/2019-10-16_LOCALIDADES_AFETADAS.xlsx)

### Cited Findings
- IBAMA describes fields for locality, state, municipality, coordinates, first oil sighting, revisit date and current status. It lists the October 16 file at 15 KB. The historical summary page's old download path returned 404 during verification. Use the archive's current path above. [Field descriptions and dated file sizes](https://www.gov.br/ibama/pt-br/assuntos/fiscalizacao-e-protecao-ambiental/emergencias-ambientais/manchasdeoleo/localidades-atingidas)
- The agency lists multiple dated XLSX snapshots. Record and probe each chosen asset, since confirming one does not establish the entire series. [Archive](https://www.gov.br/ibama/pt-br/assuntos/fiscalizacao-e-protecao-ambiental/emergencias-ambientais/manchasdeoleo/arquivos/2019)

### Inferences
- Candidate for a distinct visible-oil-under-response endpoint. Use visit date and explicit status. Deduplicate successive bulletins that carry forward the same visit. Allow re-oiling. Document missing revisits and interval censoring. Only compare the frozen DWH sand reference if fine-to-medium sand, a documented oiling-class crosswalk, matching observation definition and forecast horizon are supportable. Otherwise publish a descriptive site history or abstention. Affected-locality reporting selects on having observed oil.

### Gaps
- Reuse terms at asset level, independent stable site IDs, substrate, actual treatment, follow-up completeness and compatible first-oiling classes are unverified. Search-index snippets displayed contextual examples, so disclose prior exposure to published context. No workbook outcomes were inspected.

## Does an accessible study distinguish natural recovery from cleanup?

### Takeaway
NOAA records actual cleaned, oiled-uncleaned and unoiled groups in Prince William Sound. A direct underlying machine-readable link for this particular survey series was not established. [NOAA monitoring design](https://response.restoration.noaa.gov/oil-and-chemical-spills/significant-incidents/exxon-valdez-oil-spill/our-monitoring-study.html)

### Cited Findings
- NOAA describes about 20 sites monitored annually for intertidal flora/fauna in 1990–2000. A Zenodo record titled August Shoreline Assessment Program explicitly holds descriptive metadata only and describes data access restrictions. [NOAA monitoring design](https://response.restoration.noaa.gov/oil-and-chemical-spills/significant-incidents/exxon-valdez-oil-spill/our-monitoring-study.html) · [Metadata-only archive](https://zenodo.org/records/23628762)
- Gulf Watch Alaska's later rocky-intertidal community series starts in 2006–2020 depending on the study block. [Trustee data inventory](https://evostc.state.ak.us/media/7971/21120114-h_nearshore-fy17-21-final-report.pdf)

### Inferences
- Park the original NOAA series unless a direct anonymous raw file with group identifiers is found. Later community surveys, repeated quadrats and regional oil exposure are insufficient to reconstruct original cleanup effects. Rocky intertidal community response requires a separate endpoint.

### Gaps
- No matching independent raw salt-marsh cleanup-versus-untreated comparison was verified in this search.

## What looks relevant but fails endpoint or independence checks?

### Takeaway
Open data may document an exposure while leaving the necessary recovery comparison unobserved.

### Cited Findings
- The 2020 GRIIDC salt-marsh planting release concerns the northern Barataria treatment experiments and explicitly cites the Zengel 2015 comparison used by the project. [GRIIDC dataset](https://data.griidc.org/data/R6.x813.000%3A0006)
- The Mauritius Wakashio CC BY 4.0 dataset samples intertidal hydrocarbon concentrations at five sites, on one date at different depths. [Mendeley Data methods](https://data.mendeley.com/datasets/3g4vxvn95f/1)

### Inferences
- Mark the new GRIIDC accession as suspected shared plots pending IDs. The Mauritius study cannot estimate a temporal decline rate or measure mangrove recovery from a single chemical survey.

### Gaps
- This screen did not verify an independent downloadable mangrove treatment-outcome dataset with comparable untreated sites and repeat assessments. Search coverage is finite.
