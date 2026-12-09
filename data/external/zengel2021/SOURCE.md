# Zengel et al. (2021) Bay Jimmy planting analysis dataset

- File: `zengel2021_planting_analysis.xlsx`. Its name as served inside the zip was
  "planting analysis dataset_09282020.xlsx"; the bytes are unchanged.
- Dataset: "Planting after Shoreline Cleanup Treatment Improves Salt Marsh Vegetation Recovery Following the
  Deepwater Horizon Oil Spill".
  - GRIIDC UDI R6.x813.000:0006, doi:10.7266/R47H21AC, published 2020-10-12; author Scott Zengel and others.
  - Landing page: https://data.griidc.org/data/R6.x813.000:0006
- Paper: Zengel et al. (2021) Ecological Engineering 169:106288, doi:10.1016/j.ecoleng.2021.106288.
- Downloaded 2026-12-09 from https://data.griidc.org/download/dataset/4724 (zip, 16,745 bytes; SHA-256
  38b592f2529471c5b833b69823f119652bf60fb8d28987adfebc5da84dc8f291). This was a plain public download, approved by
  the project owner on 9 December 2026.
- SHA-256 of the xlsx: db8508f340684eb343e7f2a87e05d82ff168d4835c428edd8a54150eaee79bf6.
- Licence: CC0.
  - Source 1: the landing-page JSON-LD `license` field.
  - Source 2: the GRIIDC Terms & Conditions, Data Sharing Policy ("available in the public domain through a CC0
    license"), read 2026-12-09.
  - GRIIDC encourages contacting the originating investigator and giving credit.
- Contents:
  - Sheet "site coordinates": 20 sites with treatment and coordinates.
  - Sheet "planting analysis dataset": 60 site-year rows, 2013–2015. Columns: oil cover (%), tPAH (mg/kg), total,
    Spartina, Juncus and Paspalum cover (%), and vegetation height (cm).
- **Independence:** the SiteIDs (3, 8, ...) are the Bay Jimmy plot IDs used in Zengel 2015 and 2022 (see
  `docs/V6_2_TREATMENT_SOURCE_INVENTORY.md`, DG-01/DG-02). This is the same plot network, not an independent study.
- Status: primary field measurements as published by the authors.
