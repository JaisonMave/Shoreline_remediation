# Bouchard 120 shoreline injury report — F7 partial

Downloaded 14 November 2026.

- **File:** `shoreline_injury_assessment.pdf` (1,303,719 bytes)
- **SHA-256:** b05e274a32d2285e7fd175e2a624f1a6a995ce5cccce569e82b44112e63041b3
- **URL (HTTP 200):** https://pub-data.diver.orr.noaa.gov/admin-record/6406/shoreline_injury_assessment.pdf
- **Title on search snippet:** Shoreline Injury Assessment Part I: Exposure
  Characterization, Bouchard 120 Oil Spill, Buzzards Bay, Massachusetts and
  Rhode Island (Research Planning, Inc. for the Trustees).
- **Licence:** NOAA DIVER public administrative-record PDF; no CC identifier on
  the response headers.
- **What it is:** a report using SCAT oiling to estimate miles impacted and
  discussing cleanup. Not a shapefile/CSV of treatment method per segment with
  outcome over time.
- **NOAA incident page guessed URL:**
  https://response.restoration.noaa.gov/oil-and-chemical-spills/significant-incidents/bouchard-barge-120-oil-spill
  returned HTTP 404 on 14 Nov 2026.
- **Verdict:** partial (oiling characterisation in a PDF; treatment/outcome
  tables not found as open GIS).

## Shoreline injury report (draft final, 23 June 2008): added 25 November 2026

- **File:** `b120_shoreline_injury_report_2008.pdf` (5,387,591 bytes). It is **not in this folder and not committed**.
  - **Why:** redistribution terms are unclear. It is a joint federal/state Trustee draft with contractor authors and no licence
    statement.
  - **Where it is kept:** locally at `data/raw/bouchard_120/` (gitignored).
  - **How to fetch it:** `python scripts/transcribe_b120_stakes.py --download`, which verifies the SHA-256 below.
  - The Part I report above, committed in an earlier session, has not been re-reviewed against this standard.
- **SHA-256:** 4236f3b838b02dcde278cd308bed1b45f87d595995b8a2f315936e8f415f97b2
- **URL (HTTP 200):** https://pub-data.diver.orr.noaa.gov/admin-record/6406/B-120_ShorelineInjury%20Report_06_23_08%20Draft%20Final.pdf
- **What it is:** the Trustees' shoreline injury report. Appendix H, the Ram Island erosion study, includes Table H-3 with raw
  stake values. Appendix I describes the methods for oiled and eroding marshes.
- **Used by:** `scripts/transcribe_b120_stakes.py` → `data/external/intl_cases/b120_stakes.csv`. See
  `data/external/intl_cases/SOURCE.md` for the checks and the source inconsistencies.
